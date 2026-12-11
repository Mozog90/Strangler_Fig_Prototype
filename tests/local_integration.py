"""Local integration test using Python and Nginx; does not require Docker."""
from pathlib import Path
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def fetch(port, path):
    try:
        with urlopen(f'http://127.0.0.1:{port}{path}', timeout=4) as response:
            return response.status, json.loads(response.read()), dict(response.headers)
    except HTTPError as error:
        return error.code, json.loads(error.read()), dict(error.headers)


def wait_http(port, path='/health', timeout=8):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            status, payload, _ = fetch(port, path)
            if status == 200:
                return payload
        except (OSError, URLError):
            pass
        time.sleep(.1)
    raise AssertionError(f'service did not start: port {port} path {path}')


@unittest.skipUnless(shutil.which('nginx'), 'Nginx binary required for this local integration test')
class GatewayIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory()
        cls.temp = Path(cls.work.name)
        cls.gateway_port, cls.legacy_port, cls.modern_port = free_port(), free_port(), free_port()
        cls.legacy = cls._launch('legacy', cls.legacy_port)
        cls.modern = cls._launch('modern', cls.modern_port)
        wait_http(cls.legacy_port)
        wait_http(cls.modern_port)
        migration = subprocess.run([sys.executable,str(ROOT/'scripts'/'snapshot_inventory.py'),
                                   str(cls.temp/'legacy.db'),str(cls.temp/'modern.db')],
                                   capture_output=True,text=True)
        assert migration.returncode == 0, migration.stderr
        cls.config = cls.temp / 'nginx.conf'
        cls._write_config('legacy')
        result = subprocess.run(['nginx','-t','-c',str(cls.config),'-p',str(cls.temp)], capture_output=True,text=True)
        if result.returncode != 0:
            raise AssertionError(result.stderr)
        cls.nginx = subprocess.Popen(['nginx','-c',str(cls.config),'-p',str(cls.temp),'-g','daemon off;'], stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        wait_http(cls.gateway_port)

    @classmethod
    def _launch(cls, name, port):
        env = dict(os.environ)
        env['DB_PATH'] = str(cls.temp / (name+'.db'))
        env['PORT'] = str(port)
        return subprocess.Popen([sys.executable,str(ROOT / name / 'app.py')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

    @classmethod
    def _write_config(cls, inventory_route):
        contents = (ROOT/'gateway'/(inventory_route+'.conf')).read_text()
        contents = contents.replace('listen 80;',f'listen 127.0.0.1:{cls.gateway_port};')
        contents = contents.replace('http://legacy:8000', f'http://127.0.0.1:{cls.legacy_port}')
        contents = contents.replace('http://modern:8000', f'http://127.0.0.1:{cls.modern_port}')
        contents = contents.replace('root /usr/share/nginx/html;', 'root '+str(ROOT/'dashboard')+';')
        config = f'''worker_processes 1;
pid {cls.temp}/nginx.pid;
events {{ worker_connections 128; }}
http {{
  access_log off;
  error_log {cls.temp}/error.log info;
  {contents}
}}
'''
        cls.config.write_text(config)

    @classmethod
    def _reload(cls):
        result = subprocess.run(['nginx','-t','-c',str(cls.config),'-p',str(cls.temp)],capture_output=True,text=True)
        assert result.returncode == 0, result.stderr
        result = subprocess.run(['nginx','-s','reload','-c',str(cls.config),'-p',str(cls.temp)],capture_output=True,text=True)
        assert result.returncode == 0, result.stderr

    def test_01_gateway_routes_original_endpoints(self):
        for path in ['/api/users', '/api/orders', '/api/inventory']:
            status, body, headers = fetch(self.gateway_port,path)
            self.assertEqual(200,status)
            self.assertEqual('Legacy Monolith',body['served_by'])
            self.assertEqual('Legacy Monolith',headers['X-Served-By'])
        status,body,_=fetch(self.gateway_port,'/api/routing')
        self.assertEqual('legacy',body['inventory_route'])
        self.assertEqual(200,status)

    def test_02_gateway_cutover_without_restart(self):
        self._write_config('modern')
        self._reload()
        end = time.monotonic()+5
        while time.monotonic()<end:
            status,body,_=fetch(self.gateway_port,'/api/routing')
            if body['inventory_route']=='modern': break
            time.sleep(.1)
        self.assertEqual('modern',body['inventory_route'])
        status,body,headers = fetch(self.gateway_port,'/api/inventory')
        self.assertEqual(200,status)
        self.assertEqual('Modernized Microservice',body['served_by'])
        self.assertEqual(2,body['schema_version'])
        self.assertIn('quantity_available',body['items'][0])
        status,body,_=fetch(self.gateway_port,'/api/users')
        self.assertEqual('Legacy Monolith',body['served_by'])
        self.assertEqual(200,status)

    def test_03_legacy_shutdown_isolated(self):
        self.legacy.terminate()
        self.legacy.wait(timeout=5)
        status,body,_=fetch(self.gateway_port,'/api/users')
        self.assertEqual(502,status)
        self.assertEqual('upstream_unavailable',body['error'])
        status,body,_=fetch(self.gateway_port,'/api/inventory')
        self.assertEqual(200,status)
        self.assertEqual('Modernized Microservice',body['served_by'])

    def test_04_public_dashboard_and_unknown_route(self):
        with urlopen(f'http://127.0.0.1:{self.gateway_port}/',timeout=3) as response:
            data=response.read().decode()
            self.assertIn('Strangler Fig Migration Monitor',data)
        status,body,_=fetch(self.gateway_port,'/api/not-found')
        self.assertEqual(404,status)

    @classmethod
    def tearDownClass(cls):
        for attr in ('nginx','legacy','modern'):
            proc=getattr(cls,attr,None)
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=4)
                except subprocess.TimeoutExpired: proc.kill();proc.wait()
        if hasattr(cls,'work'):
            cls.work.cleanup()


if __name__=='__main__':
    unittest.main(verbosity=2)

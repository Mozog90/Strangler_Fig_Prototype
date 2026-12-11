"""Modern extracted inventory domain, with its own database and v2 response contract."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import sqlite3
import time
from urllib.parse import urlsplit

DB_PATH = os.environ.get("DB_PATH", "/app/data/modern.db")
PORT = int(os.environ.get("PORT", "8000"))


def connect():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize():
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS inventory_v2 (
            sku TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            quantity_available INTEGER NOT NULL CHECK (quantity_available >= 0)
        );
        """)
        # Inventory starts empty: snapshot migration loads it before cutover.
        # No data is read directly from the legacy database at request time.


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        start = time.perf_counter()
        path = urlsplit(self.path).path
        try:
            with connect() as db:
                if path == '/health':
                    result = {'status': 'ok', 'service': 'Modernized Microservice'}
                elif path == '/api/inventory':
                    rows = db.execute('SELECT sku, display_name, quantity_available FROM inventory_v2 ORDER BY sku')
                    result = {
                        'served_by': 'Modernized Microservice', 'schema_version': 2,
                        'items': [{**dict(row), 'in_stock': row['quantity_available'] > 0} for row in rows]
                    }
                else:
                    return self.reply(404, {'error': 'not_found'})
            result['duration_ms'] = round((time.perf_counter() - start) * 1000, 2)
            self.reply(200, result)
        except sqlite3.Error:
            self.reply(500, {'error': 'database_failure'})

    def reply(self, status, body):
        payload = json.dumps(body).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('X-Served-By', 'Modernized Microservice')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):
        print('modern:', fmt % args, flush=True)


if __name__ == '__main__':
    initialize()
    print(f'Modern inventory service listening on {PORT}', flush=True)
    ThreadingHTTPServer(('0.0.0.0', PORT), Handler).serve_forever()

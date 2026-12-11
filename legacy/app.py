"""Simulated legacy monolith: users, orders, and original inventory format."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import sqlite3
import time
from urllib.parse import urlsplit

DB_PATH = os.environ.get("DB_PATH", "/app/data/legacy.db")
PORT = int(os.environ.get("PORT", "8000"))


def connect():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize():
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, total REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS inventory (sku TEXT PRIMARY KEY, name TEXT NOT NULL, stock_count INTEGER NOT NULL);
        INSERT OR IGNORE INTO users VALUES (1, 'Alex Rivera'), (2, 'Sam Lee');
        INSERT OR IGNORE INTO orders VALUES (101, 1, 49.99), (102, 2, 15.50);
        INSERT OR IGNORE INTO inventory VALUES ('SKU-101', 'Notebook', 22), ('SKU-102', 'Pen set', 8);
        """)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        start = time.perf_counter()
        path = urlsplit(self.path).path
        try:
            with connect() as db:
                if path == '/health':
                    result = {'status': 'ok', 'service': 'Legacy Monolith'}
                elif path == '/api/users':
                    result = {'served_by': 'Legacy Monolith', 'schema_version': 1,
                              'users': [dict(row) for row in db.execute('SELECT id, name FROM users ORDER BY id')]}
                elif path == '/api/orders':
                    result = {'served_by': 'Legacy Monolith', 'schema_version': 1,
                              'orders': [dict(row) for row in db.execute('SELECT id, user_id, total FROM orders ORDER BY id')]}
                elif path == '/api/inventory':
                    result = {'served_by': 'Legacy Monolith', 'schema_version': 1,
                              'items': [dict(row) for row in db.execute('SELECT sku, name, stock_count FROM inventory ORDER BY sku')]}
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
        self.send_header('X-Served-By', 'Legacy Monolith')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):
        print('legacy:', fmt % args, flush=True)


if __name__ == '__main__':
    initialize()
    print(f'Legacy monolith listening on {PORT}', flush=True)
    ThreadingHTTPServer(('0.0.0.0', PORT), Handler).serve_forever()

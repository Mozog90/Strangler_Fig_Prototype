"""One-time inventory snapshot: maps legacy SQLite rows into modern-owned schema.

This is a local demonstration of schema transformation and ownership transfer.
It is NOT CDC and cannot synchronize writes made after the snapshot.
"""
import sqlite3
import sys

SOURCE = sys.argv[1] if len(sys.argv) > 1 else '/source/legacy.db'
TARGET = sys.argv[2] if len(sys.argv) > 2 else '/target/modern.db'

with sqlite3.connect(f'file:{SOURCE}?mode=ro', uri=True) as old_db:
    source = old_db.execute('SELECT sku, name, stock_count FROM inventory ORDER BY sku').fetchall()

with sqlite3.connect(f'file:{TARGET}?mode=rw', uri=True) as new_db:
    if not source:
        raise RuntimeError('Legacy inventory has no rows; refusing empty migration')
    new_db.executemany('''INSERT INTO inventory_v2 (sku, display_name, quantity_available)
        VALUES (?, ?, ?) ON CONFLICT(sku) DO UPDATE SET
        display_name=excluded.display_name,
        quantity_available=excluded.quantity_available''', source)
    count = new_db.execute('SELECT COUNT(*) FROM inventory_v2').fetchone()[0]
    if count != len(source):
        raise RuntimeError(f'Row count mismatch: source={len(source)} target={count}')
    print(f'Snapshot copied and validated {count} inventory rows; no live CDC configured.')

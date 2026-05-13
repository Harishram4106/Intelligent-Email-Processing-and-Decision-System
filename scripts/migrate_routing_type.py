"""
One-time migration: add routing_type column to emails table.
Run once after updating to the routing_type schema:

    venv\\Scripts\\activate
    python scripts/migrate_routing_type.py
"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "app.db")

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

cur.execute("SELECT name FROM pragma_table_info('emails') WHERE name='routing_type'")
if cur.fetchone():
    print("[migrate] routing_type column already exists — nothing to do.")
else:
    conn.execute("ALTER TABLE emails ADD COLUMN routing_type VARCHAR(50)")
    conn.commit()
    print("[migrate] routing_type column added successfully.")

conn.close()

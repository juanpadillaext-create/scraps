import sqlite3
import json

conn = sqlite3.connect("salida_superzoo/superzoo.sqlite")
c = conn.cursor()
c.execute("SELECT sku, datos FROM productos")
rows = c.fetchall()

db_by_sku = {}
db_by_gtin = {}
for r in rows:
    sku = str(r[0]).strip()
    d = json.loads(r[1]) if r[1] else {}
    gtin = str(d.get("gtin") or "").strip().replace(".0", "").lstrip("0")
    db_by_sku[sku] = d
    if gtin:
        db_by_gtin[gtin] = d

print(f"Total rows in DB: {len(db_by_sku)}")
print(f"Total with GTIN: {len(db_by_gtin)}")
print(f"Master _m SKUs in DB: {sum(1 for s in db_by_sku if '_m' in s)}")

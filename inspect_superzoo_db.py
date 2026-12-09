import sqlite3

conn = sqlite3.connect("salida_superzoo/superzoo.sqlite")
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = cursor.fetchall()
print("Tables in superzoo.sqlite:", tables)
for t in tables:
    cursor.execute(f"SELECT count(*) FROM {t[0]}")
    print(f"Row count in {t[0]}: {cursor.fetchone()[0]}")

# Ver estructura de productos
cursor.execute("PRAGMA table_info(productos);")
cols = cursor.fetchall()
print("\nColumns in productos:")
for c in cols:
    print(" ", c[1], c[2])

# Ver conteo con GTIN
cursor.execute("SELECT count(*) FROM productos WHERE gtin IS NOT NULL AND gtin != '';")
print("\nCon GTIN:", cursor.fetchone()[0])

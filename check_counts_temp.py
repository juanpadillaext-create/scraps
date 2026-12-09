import csv, sqlite3

for path in ["salida_superzoo/superzoo_20261202_135331.csv", "salida_superzoo/superzoo_completo_con_variantes.csv", "solo_superzoo.csv"]:
    try:
        rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
        print(f"{path}: {len(rows)} rows")
    except Exception as e:
        print(f"{path}: Error {e}")

try:
    conn = sqlite3.connect("salida_superzoo/superzoo.sqlite")
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM productos")
    print("superzoo.sqlite productos count:", c.fetchone()[0])
except Exception as e:
    print("sqlite error:", e)

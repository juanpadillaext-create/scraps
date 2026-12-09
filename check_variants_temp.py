import csv

sz_csv = list(csv.DictReader(open("salida_superzoo/superzoo_completo_con_variantes.csv", encoding="utf-8-sig")))
print("Total rows in superzoo_completo_con_variantes.csv:", len(sz_csv))

# Let's inspect Acana in sz_csv
acana_rows = [r for r in sz_csv if "acana" in r.get("nombre", "").lower()]
print(f"Acana rows in csv: {len(acana_rows)}")
for r in acana_rows[:10]:
    print(r.get("sku"), "|", r.get("gtin"), "|", r.get("nombre"), "|", r.get("precio_clp"))

# Let's inspect Purina One
pone_rows = [r for r in sz_csv if "purina one" in r.get("nombre", "").lower() or "one" in r.get("marca", "").lower()]
print(f"\nPurina One rows in csv: {len(pone_rows)}")
for r in pone_rows:
    print(r.get("sku"), "|", r.get("gtin"), "|", r.get("nombre"), "|", r.get("precio_clp"))

# Let's check how many _m SKUs exist in sz_csv
m_skus = [r for r in sz_csv if "_m" in r.get("sku", "")]
print(f"\n_m SKUs in csv: {len(m_skus)}")
for r in m_skus[:10]:
    print(r.get("sku"), "|", r.get("nombre"))

import openpyxl
import csv
import json
from pathlib import Path

# 1. Cargar SuperZoo desde Excel
wb = openpyxl.load_workbook("alimentos_arenas_competencia.xlsx", read_only=True)
ws = wb["SuperZoo"]
excel_items = {}
for row in ws.iter_rows(min_row=2, values_only=True):
    sku = str(row[0] or "").strip()
    if sku:
        excel_items[sku] = {
            "sku": sku,
            "marca": str(row[1] or "").strip(),
            "animal": str(row[2] or "").strip(),
            "categoria": str(row[3] or "").strip(),
            "subcategoria": str(row[4] or "").strip(),
            "producto": str(row[5] or "").strip(),
            "peso_kg": row[6],
            "precio_original": row[7],
            "precio_actual": row[8],
            "descuento": row[9],
            "promocion": str(row[10] or "").strip(),
            "precio_kg": row[11],
            "enlace": str(row[13] or "").strip()
        }

print(f"SuperZoo en Excel: {len(excel_items)} SKUs")

# 2. Cargar SuperZoo desde CSV para enriquecer con GTIN
csv_path = Path("salida_superzoo/superzoo_20261202_135331.csv")
csv_items = {}
if csv_path.exists():
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            sku = r.get("\ufeffsku", "").strip() or r.get("sku", "").strip()
            if sku:
                csv_items[sku] = r

print(f"SuperZoo en CSV: {len(csv_items)} SKUs")

# Combinar
all_sz = {}
for sku, it in excel_items.items():
    gtin = ""
    if sku in csv_items:
        gtin = csv_items[sku].get("gtin", "").strip()
    all_sz[sku] = {**it, "gtin": gtin}

for sku, it in csv_items.items():
    if sku not in all_sz:
        all_sz[sku] = {
            "sku": sku,
            "marca": it.get("marca", ""),
            "animal": it.get("especie", ""),
            "categoria": it.get("categoria", ""),
            "subcategoria": it.get("subcategoria", ""),
            "producto": it.get("nombre", ""),
            "peso_kg": "",
            "precio_original": it.get("precio_lista_clp", ""),
            "precio_actual": it.get("precio_clp", ""),
            "descuento": "",
            "promocion": it.get("promocion", ""),
            "precio_kg": "",
            "enlace": it.get("url", ""),
            "gtin": it.get("gtin", "").strip()
        }

print(f"Total SuperZoo consolidado único: {len(all_sz)} SKUs")
con_gtin = sum(1 for v in all_sz.values() if v.get("gtin"))
print(f"Total con GTIN / EAN: {con_gtin}")

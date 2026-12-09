import subprocess
import json
import csv
from pathlib import Path

# 1. Ejecutar query de los SKUs
sql = open("query_all_512_dmart.sql", "r", encoding="utf-8").read()
print("Extrayendo catálogo de D-Mart Mascotas con precios vigentes y darkstores activas desde BigQuery...")

res = subprocess.run(
    ["bq.cmd", "query", "--project_id=peya-food-and-groceries", "--max_rows=1000", "--use_legacy_sql=false", "--format=prettyjson"],
    input=sql,
    text=True,
    capture_output=True,
    shell=True
)

if res.returncode != 0:
    print("Error:", res.stderr)
    exit(1)

items_dm = json.loads(res.stdout)
print(f"Total productos extraídos: {len(items_dm)}")

# Reordenar columnas de forma estándar (manteniendo compatibilidad total)
cols_ordered = [
    "EAN", "SKU_DMart", "Producto", "Marca", "Animal", "Categoria",
    "Peso_Kg", "Precio_DMart", "Precio_Regular", "Catalogo_Activo",
    "Darkstores_Activas", "Unidades_14d",
    "Unidades_Vendidas_Total", "Ordenes_Total", "Primera_Venta", "Ultima_Venta"
]

rows_clean = []
for it in items_dm:
    row = {
        "EAN": it.get("EAN") or "",
        "SKU_DMart": str(it.get("SKU_DMart") or ""),
        "Producto": it.get("Producto") or "",
        "Marca": it.get("Marca") or "Otras Marcas",
        "Animal": it.get("Animal") or "Mascotas",
        "Categoria": it.get("Categoria") or "Seco",
        "Peso_Kg": float(it["Peso_Kg"]) if it.get("Peso_Kg") and it["Peso_Kg"] != "" else "",
        "Precio_DMart": int(float(it["Precio_DMart"])) if it.get("Precio_DMart") else 0,
        "Precio_Regular": int(float(it["Precio_Regular"])) if it.get("Precio_Regular") else 0,
        "Catalogo_Activo": "SI" if it.get("Catalogo_Activo") in [True, "true", "True"] else "NO",
        "Darkstores_Activas": int(it.get("Darkstores_Activas", 0)),
        "Unidades_14d": int(it.get("Unidades_14d", 0)),
        "Unidades_Vendidas_Total": int(it.get("Unidades_Vendidas_Total", 0)),
        "Ordenes_Total": int(it.get("Ordenes_Total", 0)),
        "Primera_Venta": it.get("Primera_Venta") or "",
        "Ultima_Venta": it.get("Ultima_Venta") or ""
    }
    rows_clean.append(row)

# Guardar en catalogo_dmart_pets.csv
with open("catalogo_dmart_pets.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=cols_ordered)
    writer.writeheader()
    writer.writerows(rows_clean)

print("✅ catalogo_dmart_pets.csv actualizado exitosamente!")

import subprocess
import json
import csv
from pathlib import Path

# 1. Obtener catálogo D-Mart desde BigQuery
sql_path = Path("dmart_catalog_query.sql")
sql = sql_path.read_text(encoding="utf-8")

print("Consultando BigQuery: peya-food-and-groceries.automated_tables_reports.qc_pets_order_sku...")
res = subprocess.run(
    ["bq.cmd", "query", "--max_rows=1000", "--use_legacy_sql=false", "--format=prettyjson"],
    input=sql,
    text=True,
    capture_output=True,
    shell=True
)

if res.returncode != 0:
    print("Error en BQ:", res.stderr)
    exit(1)

dm_data = json.loads(res.stdout)
print(f"Total productos D-Mart obtenidos: {len(dm_data)}")

# Guardar catálogo D-Mart a CSV
csv_out = Path("catalogo_dmart_pets.csv")
with open(csv_out, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(dm_data[0].keys()))
    writer.writeheader()
    writer.writerows(dm_data)
print(f"Catálogo D-Mart guardado en: {csv_out.resolve()}")

# 2. Cargar SuperZoo CSV
sz_by_ean = {}
sz_csv = Path("salida_superzoo/superzoo_20261202_135331.csv")
if sz_csv.exists():
    with open(sz_csv, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            gtin = r.get("gtin", "").strip()
            ean_clean = gtin.replace(".0", "").lstrip("0")
            if len(ean_clean) >= 7:
                sz_by_ean[ean_clean] = r

print(f"Total SuperZoo con EAN indexados: {len(sz_by_ean)}")

# 3. Matching por EAN exacto
matches = []
sin_match = []

for dm in dm_data:
    ean_clean = dm["EAN"].replace(".0", "").lstrip("0")
    if ean_clean in sz_by_ean:
        sz = sz_by_ean[ean_clean]
        p_dm = round(float(dm["Precio_DMart"])) if dm.get("Precio_DMart") else 0
        p_sz = round(float(sz["precio_clp"])) if sz.get("precio_clp") else 0
        dif = p_dm - p_sz
        gap = (dif / p_sz) if p_sz > 0 else 0
        pi = (p_dm / p_sz * 100) if p_sz > 0 else 100
        matches.append({
            "EAN": dm["EAN"],
            "Producto_DM": dm["Producto"],
            "Producto_SZ": sz["nombre"],
            "Marca": dm["Marca"],
            "Animal": dm["Animal"],
            "Categoria": dm["Categoria"],
            "Peso_Kg": dm["Peso_Kg"],
            "Precio_DM": p_dm,
            "Precio_SZ": p_sz,
            "Diferencia": dif,
            "Gap_Pct": round(gap * 100, 1),
            "Price_Index": round(pi, 1),
            "Promocion_SZ": sz.get("promocion", ""),
            "URL_SZ": sz.get("url", ""),
            "Unidades_Vendidas_60d": int(dm.get("Unidades_Vendidas_60d", 0))
        })
    else:
        sin_match.append(dm)

print(f"\n==========================================")
print(f"RESULTADOS DEL MATCHING EXACTO POR EAN")
print(f"==========================================")
print(f"• Total SKUs D-Mart: {len(dm_data)}")
print(f"• Coincidencia EAN con SuperZoo: {len(matches)} ({len(matches)/len(dm_data)*100:.1f}%)")
print(f"• Sin coincidencia directa en SuperZoo: {len(sin_match)}")

if matches:
    mas_barato = [m for m in matches if m["Diferencia"] < -50]
    mas_caro = [m for m in matches if m["Diferencia"] > 50]
    empate = [m for m in matches if abs(m["Diferencia"]) <= 50]
    avg_pi = sum(m["Price_Index"] for m in matches) / len(matches)

    print(f"\nCOMPETITIVIDAD DE PRECIOS:")
    print(f"• D-Mart Más Barato: {len(mas_barato)} ({len(mas_barato)/len(matches)*100:.1f}%)")
    print(f"• D-Mart Más Caro: {len(mas_caro)} ({len(mas_caro)/len(matches)*100:.1f}%)")
    print(f"• Empate / Precio Alineado: {len(empate)} ({len(empate)/len(matches)*100:.1f}%)")
    print(f"• Price Index Promedio: {avg_pi:.1f} (SZ = 100)")

    print("\nTOP 10 PRODUCTOS POR VOLUMEN EN D-MART:")
    for i, m in enumerate(matches[:10], 1):
        pos = "DMart MAS BARATO" if m["Diferencia"] < -50 else ("DMart MAS CARO" if m["Diferencia"] > 50 else "EMPATE")
        print(f"{i}. [{m['Marca']}] {m['Producto_DM'][:35]} | DM: ${m['Precio_DM']} vs SZ: ${m['Precio_SZ']} | Dif: ${m['Diferencia']} ({m['Gap_Pct']}%) | {pos} | Ventas: {m['Unidades_Vendidas_60d']}u")

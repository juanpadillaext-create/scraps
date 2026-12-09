import json
import csv
import re
from pathlib import Path

# Cargar D-Mart
with open("catalogo_dmart_pets.csv", "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    dm_items = list(reader)

# Cargar SuperZoo desde el Excel alimentos_arenas_competencia.xlsx y CSV
import openpyxl
wb = openpyxl.load_workbook("alimentos_arenas_competencia.xlsx", read_only=True)
ws = wb["SuperZoo"]
sz_excel_items = []
for row in ws.iter_rows(min_row=2, values_only=True):
    sz_excel_items.append({
        "sku": str(row[0] or ""),
        "marca": str(row[1] or ""),
        "animal": str(row[2] or ""),
        "categoria": str(row[3] or ""),
        "subcategoria": str(row[4] or ""),
        "producto": str(row[5] or ""),
        "peso_kg": row[6],
        "precio_original": row[7],
        "precio_actual": row[8],
        "descuento": row[9],
        "promocion": str(row[10] or ""),
        "precio_kg": row[11],
        "enlace": str(row[13] or "")
    })

print(f"SuperZoo Excel items: {len(sz_excel_items)}")

# Cargar GTINs de CSV
sz_csv_gtin = {}
sz_csv = Path("salida_superzoo/superzoo_20261202_135331.csv")
if sz_csv.exists():
    with open(sz_csv, "r", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            g = row.get("gtin", "").strip().replace(".0", "").lstrip("0")
            if len(g) >= 7:
                sz_csv_gtin[g] = row

print(f"SuperZoo CSV items con GTIN: {len(sz_csv_gtin)}")

# Normalizadores
def norm_text(t):
    if not t: return ""
    import unicodedata
    t = unicodedata.normalize("NFD", str(t)).encode("ascii", "ignore").decode("utf-8")
    return re.sub(r"[^a-z0-9\s]", " ", t.lower()).strip()

stop_words = {"para", "de", "con", "en", "el", "la", "los", "las", "un", "una", "y", "o", "a",
              "alimento", "alimentos", "comida", "seco", "seca", "humedo", "humeda", "kg", "kgs",
              "kilo", "kilos", "gr", "gramos", "g", "l", "lt", "perro", "perros", "canino",
              "gato", "gatos", "felino", "mascota", "sabor", "pack", "lata", "sobre", "pouch"}

def get_tokens(t):
    clean = norm_text(t)
    return set(w for w in clean.split() if len(w) > 2 and w not in stop_words)

# Indexar SuperZoo
sz_by_brand_weight = {}
for s in sz_excel_items:
    b = norm_text(s["marca"])
    p = round(float(s["peso_kg"]), 2) if s["peso_kg"] else None
    if b and p:
        k = f"{b}_{p}"
        sz_by_brand_weight.setdefault(k, []).append(s)

# Matching
results = []
count_ean = 0
count_fuzzy = 0
count_none = 0

for dm in dm_items:
    ean_clean = dm["EAN"].replace(".0", "").lstrip("0")
    dm_brand = norm_text(dm["Marca"])
    dm_peso = round(float(dm["Peso_Kg"]), 2) if dm.get("Peso_Kg") and dm["Peso_Kg"] != "" else None
    dm_tokens = get_tokens(dm["Producto"])
    dm_price = round(float(dm["Precio_DMart"])) if dm.get("Precio_DMart") else 0

    match_sz = None
    tipo_match = "Sin Match"

    # 1. EAN match
    if ean_clean in sz_csv_gtin:
        c = sz_csv_gtin[ean_clean]
        p_sz = round(float(c.get("precio_clp", 0)))
        match_sz = {
            "nombre": c["nombre"],
            "marca": c["marca"],
            "precio_actual": p_sz,
            "promocion": c.get("promocion", ""),
            "url": c.get("url", "")
        }
        tipo_match = "Match EAN (Exacto)"
        count_ean += 1

    # 2. Fuzzy match por Marca + Peso
    if not match_sz and dm_brand and dm_brand != "otras marcas" and dm_peso:
        k = f"{dm_brand}_{dm_peso}"
        candidates = sz_by_brand_weight.get(k, [])
        best_cand = None
        best_score = 0
        for cand in candidates:
            c_tokens = get_tokens(cand["producto"])
            union = len(dm_tokens | c_tokens)
            score = len(dm_tokens & c_tokens) / union if union > 0 else 0
            if score > best_score:
                best_score = score
                best_cand = cand
        if best_score >= 0.35 and best_cand:
            p_sz = round(float(best_cand["precio_actual"])) if best_cand["precio_actual"] else 0
            match_sz = {
                "nombre": best_cand["producto"],
                "marca": best_cand["marca"],
                "precio_actual": p_sz,
                "promocion": best_cand.get("promocion", ""),
                "url": best_cand.get("enlace", "")
            }
            tipo_match = f"Similitud ({int(best_score*100)}%)"
            count_fuzzy += 1

    if match_sz and dm_price > 0 and match_sz["precio_actual"] > 0:
        dif = dm_price - match_sz["precio_actual"]
        gap = dif / match_sz["precio_actual"]
        pi = dm_price / match_sz["precio_actual"] * 100
        pos = "🟢 DMart Más Barato" if dif < -50 else ("🔴 DMart Más Caro" if dif > 50 else "🟡 Empate")
        results.append({
            "EAN": dm["EAN"],
            "SKU_DM": dm["SKU_DMart"],
            "Marca": dm["Marca"],
            "Producto_DM": dm["Producto"],
            "Producto_SZ": match_sz["nombre"],
            "Peso_Kg": dm["Peso_Kg"],
            "Precio_DM": dm_price,
            "Precio_SZ": match_sz["precio_actual"],
            "Diferencia": dif,
            "Gap_Pct": round(gap * 100, 1),
            "Price_Index": round(pi, 1),
            "Posicion": pos,
            "Promocion_SZ": match_sz["promocion"],
            "Tipo_Match": tipo_match,
            "Ventas_DM": int(dm.get("Unidades_Vendidas_60d", 0))
        })
    else:
        count_none += 1

print(f"Total Matches: {len(results)} (EAN: {count_ean}, Fuzzy: {count_fuzzy})")
print(f"Sin match: {count_none}")
mas_barato = sum(1 for r in results if "Más Barato" in r["Posicion"])
mas_caro = sum(1 for r in results if "Más Caro" in r["Posicion"])
empate = sum(1 for r in results if "Empate" in r["Posicion"])
print(f"D-Mart Más Barato: {mas_barato} ({mas_barato/len(results)*100:.1f}%)")
print(f"D-Mart Más Caro: {mas_caro} ({mas_caro/len(results)*100:.1f}%)")
print(f"Empate: {empate} ({empate/len(results)*100:.1f}%)")
print(f"Price Index Promedio: {sum(r['Price_Index'] for r in results)/len(results):.1f}")

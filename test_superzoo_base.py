import openpyxl
import csv
import json
import re
from pathlib import Path

# Cargar D-Mart (512 SKUs)
with open("catalogo_dmart_pets.csv", "r", encoding="utf-8") as f:
    dm_items = list(csv.DictReader(f))

# Normalización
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

# Indexar D-Mart
dm_by_ean = {}
dm_by_brand_weight = {}

for dm in dm_items:
    ean_clean = dm["EAN"].replace(".0", "").lstrip("0")
    if len(ean_clean) >= 7:
        dm_by_ean[ean_clean] = dm
    
    b = norm_text(dm["Marca"])
    p = round(float(dm["Peso_Kg"]), 2) if dm.get("Peso_Kg") and dm["Peso_Kg"] != "" else None
    if b and b != "otras marcas" and p:
        dm_by_brand_weight.setdefault(f"{b}_{p}", []).append(dm)

# Cargar SuperZoo
wb = openpyxl.load_workbook("alimentos_arenas_competencia.xlsx", read_only=True)
ws = wb["SuperZoo"]
sz_items = []
for row in ws.iter_rows(min_row=2, values_only=True):
    sku = str(row[0] or "").strip()
    if sku:
        sz_items.append({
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
        })

# Cargar GTINs de CSV
csv_path = Path("salida_superzoo/superzoo_20261202_135331.csv")
if csv_path.exists():
    with open(csv_path, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            sku = r.get("\ufeffsku", "").strip() or r.get("sku", "").strip()
            g = r.get("gtin", "").strip().replace(".0", "").lstrip("0")
            for it in sz_items:
                if it["sku"] == sku and g:
                    it["gtin"] = g
                    break

# Matching SuperZoo -> D-Mart
sz_matches = []
sz_sin_match = []

for sz in sz_items:
    gtin = sz.get("gtin", "").replace(".0", "").lstrip("0")
    sz_brand = norm_text(sz["marca"])
    sz_peso = round(float(sz["peso_kg"]), 2) if sz.get("peso_kg") else None
    sz_tokens = get_tokens(sz["producto"])
    
    p_sz = 0
    if sz.get("precio_actual"):
        try:
            p_sz = round(float(str(sz["precio_actual"]).replace("$", "").replace(".", "").replace(",", ".")))
        except:
            p_sz = 0

    match_dm = None
    tipo_match = "Sin Match"

    # 1. Match Exacto por EAN
    if gtin and gtin in dm_by_ean:
        match_dm = dm_by_ean[gtin]
        tipo_match = "Match EAN (Exacto)"

    # 2. Match Atributos (Marca + Peso + Similitud)
    if not match_dm and sz_brand and sz_peso:
        candidates = dm_by_brand_weight.get(f"{sz_brand}_{sz_peso}", [])
        best_cand, best_score = None, 0
        for cand in candidates:
            c_tokens = get_tokens(cand["Producto"])
            union = len(sz_tokens | c_tokens)
            score = len(sz_tokens & c_tokens) / union if union > 0 else 0
            if score > best_score:
                best_score, best_cand = score, cand
        if best_score >= 0.35 and best_cand:
            match_dm = best_cand
            tipo_match = f"Similitud ({int(best_score*100)}%)"

    if match_dm and p_sz > 0:
        p_dm = int(float(match_dm["Precio_DMart"])) if match_dm.get("Precio_DMart") else 0
        if p_dm > 0:
            dif = p_dm - p_sz
            gap = dif / p_sz
            pi = p_dm / p_sz * 100
            pos = "🟢 DMart Más Barato" if dif < -50 else ("🔴 DMart Más Caro" if dif > 50 else "🟡 Empate")
            sz_matches.append({
                "SKU_SZ": sz["sku"],
                "EAN": gtin or match_dm["EAN"],
                "Marca": sz["marca"],
                "Producto_SZ": sz["producto"],
                "Producto_DM": match_dm["Producto"],
                "Animal": sz["animal"],
                "Categoria": sz["categoria"],
                "Peso_Kg": sz["peso_kg"],
                "Precio_SZ": p_sz,
                "Precio_DM": p_dm,
                "Diferencia": dif,
                "Gap_Pct": gap,
                "Price_Index": pi,
                "Posicion": pos,
                "Promocion_SZ": sz["promocion"],
                "Tipo_Match": tipo_match,
                "Ventas_DM": int(match_dm.get("Unidades_Vendidas_Total", 0))
            })
            continue

    sz_sin_match.append({
        "SKU_SZ": sz["sku"],
        "EAN": gtin,
        "Marca": sz["marca"],
        "Producto_SZ": sz["producto"],
        "Producto_DM": "",
        "Animal": sz["animal"],
        "Categoria": sz["categoria"],
        "Peso_Kg": sz["peso_kg"],
        "Precio_SZ": p_sz,
        "Precio_DM": "",
        "Diferencia": "",
        "Gap_Pct": "",
        "Price_Index": "",
        "Posicion": "⚪ Oportunidad de Surtido (No está en D-Mart)",
        "Promocion_SZ": sz["promocion"],
        "Tipo_Match": "Sin Match",
        "Ventas_DM": ""
    })

print(f"\n==========================================")
print(f"BENCHMARK BASE SUPERZOO (SUPERZOO -> DMART)")
print(f"==========================================")
print(f"• Total Catálogo SuperZoo: {len(sz_items)} SKUs")
print(f"• Matcheados en D-Mart: {len(sz_matches)} ({len(sz_matches)/len(sz_items)*100:.1f}%)")
print(f"• Oportunidades de Surtido (Solo en SuperZoo): {len(sz_sin_match)} ({len(sz_sin_match)/len(sz_items)*100:.1f}%)")

if sz_matches:
    mb = sum(1 for m in sz_matches if "Más Barato" in m["Posicion"])
    mc = sum(1 for m in sz_matches if "Más Caro" in m["Posicion"])
    em = sum(1 for m in sz_matches if "Empate" in m["Posicion"])
    avg_pi = sum(m["Price_Index"] for m in sz_matches) / len(sz_matches)
    print(f"• D-Mart Más Barato: {mb} ({mb/len(sz_matches)*100:.1f}%)")
    print(f"• D-Mart Más Caro: {mc} ({mc/len(sz_matches)*100:.1f}%)")
    print(f"• Empate: {em} ({em/len(sz_matches)*100:.1f}%)")
    print(f"• Price Index Promedio: {avg_pi:.1f}")

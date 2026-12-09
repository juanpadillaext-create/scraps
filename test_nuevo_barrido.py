import openpyxl
import csv
import re
import unicodedata
from collections import defaultdict

# 1. Cargar D-Mart
with open("catalogo_dmart_pets.csv", "r", encoding="utf-8") as f:
    dm_items = list(csv.DictReader(f))

# 2. Cargar SuperZoo Activos + Excluidos (Snacks/Churu)
wb = openpyxl.load_workbook("alimentos_arenas_competencia.xlsx", read_only=True)
ws_sz = wb["SuperZoo"]
sz_all = []

# Activos
for r in ws_sz.iter_rows(min_row=2, values_only=True):
    if r[0]:
        sz_all.append({
            "sku": str(r[0]).strip(),
            "marca": str(r[1] or "").strip(),
            "animal": str(r[2] or "").strip(),
            "categoria": str(r[3] or "").strip(),
            "subcategoria": str(r[4] or "").strip(),
            "producto": str(r[5] or "").strip(),
            "peso_kg": r[6],
            "precio_actual": r[8],
            "promocion": str(r[10] or "").strip(),
            "enlace": str(r[13] or "").strip(),
            "origen": "SuperZoo Activo",
            "gtin": ""
        })

# Excluidos (donde están los 51 Churus, Vitakraft, Wanpy, etc.)
ws_ex = wb["Excluidos"]
for r in ws_ex.iter_rows(min_row=2, values_only=True):
    if r[0] == "SuperZoo":
        prod = str(r[2] or "").strip()
        p_act = r[4]
        # Determinar marca
        m = prod.split()[0] if prod else "Otras"
        if "churu" in prod.lower(): m = "Churu"
        elif "vitakraft" in prod.lower(): m = "Vitakraft"
        elif "naturalistic" in prod.lower(): m = "Naturalistic"
        elif "wanpy" in prod.lower(): m = "Wanpy"
        elif "fit formula" in prod.lower(): m = "Fit Formula"

        sz_all.append({
            "sku": str(r[1] or "").strip(),
            "marca": m,
            "animal": "Gatos" if any(w in prod.lower() for w in ["gato", "cat", "churu", "kitten", "felin"]) else "Perros",
            "categoria": "Snacks",
            "subcategoria": "Snacks / Premios",
            "producto": prod,
            "peso_kg": None,
            "precio_actual": p_act,
            "promocion": "",
            "enlace": "",
            "origen": "SuperZoo Snacks / Excluidos",
            "gtin": ""
        })

# Cargar GTINs de CSV
try:
    with open("salida_superzoo/superzoo_20261202_135331.csv", "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            sku = r.get("\ufeffsku", "").strip() or r.get("sku", "").strip()
            g = r.get("gtin", "").strip().replace(".0", "").lstrip("0")
            for it in sz_all:
                if it["sku"] == sku and g:
                    it["gtin"] = g
                    break
except:
    pass

print(f"Total SuperZoo consolidado (Activos + Snacks): {len(sz_all)} SKUs")

# Normalizadores
def norm_txt(t):
    if not t: return ""
    t = unicodedata.normalize("NFD", str(t)).encode("ascii", "ignore").decode("utf-8")
    return re.sub(r"[^a-z0-9\s]", " ", t.lower()).strip()

def extraer_peso(txt, peso_def=None):
    if peso_def and str(peso_def).strip():
        try:
            return round(float(str(peso_def).replace(",", ".")), 2)
        except:
            pass
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(kgs?|kilos?|kg|g|gr|gramos?|l|lt|litros?)\b", str(txt), re.I)
    if m:
        val = float(m.group(1).replace(",", "."))
        u = m.group(2).lower()
        if u in ["g", "gr", "gramos"]:
            val = val / 1000.0
        return round(val, 2)
    return None

def extraer_especie(txt):
    t = norm_txt(txt)
    es_gato = bool(re.search(r"\b(gato|gatos|gatito|gatitos|kitten|cat|cats|felin[oa]s?)\b", t))
    es_perro = bool(re.search(r"\b(perro|perros|cachorro|cachorros|puppy|dog|dogs|canin[oa]s?)\b", t))
    if es_gato and not es_perro: return "Gatos"
    if es_perro and not es_gato: return "Perros"
    return "Ambos / Neutro"

stop_words = {
    "para", "de", "con", "en", "el", "la", "los", "las", "un", "una", "y", "o", "a", "del", "al",
    "alimento", "alimentos", "comida", "seco", "seca", "humedo", "humeda", "kg", "kgs",
    "kilo", "kilos", "gr", "gramos", "g", "l", "lt", "perro", "perros", "canino",
    "gato", "gatos", "felino", "mascota", "sabor", "pack", "lata", "sobre", "pouch",
    "receta", "recipe", "formula", "croqueta", "croquetas", "snack", "snacks", "trocitos", "jugosos"
}

def get_tokens(txt):
    clean = norm_txt(txt)
    return set(w for w in clean.split() if len(w) > 2 and w not in stop_words)

# Indexación y Normalización de SuperZoo
for s in sz_all:
    s["peso_norm"] = extraer_peso(s["producto"], s["peso_kg"])
    s["especie_norm"] = extraer_especie(s["producto"]) if s["animal"] not in ["Perros", "Gatos"] else s["animal"]
    s["tokens"] = get_tokens(s["producto"])
    s["marca_norm"] = norm_txt(s["marca"])
    
    # Limpiar precio
    p = 0
    if s["precio_actual"]:
        try:
            p = round(float(str(s["precio_actual"]).replace("$", "").replace(".", "").replace(",", ".")))
        except:
            p = 0
    s["precio_clp"] = p

# BARRIDO INTELIGENTE
matches = []
sin_match = []

for dm in dm_items:
    ean_dm = dm["EAN"].replace(".0", "").lstrip("0")
    dm_prod = dm["Producto"]
    dm_brand = norm_txt(dm["Marca"])
    dm_peso = extraer_peso(dm_prod, dm.get("Peso_Kg"))
    dm_especie = extraer_especie(dm_prod)
    dm_tokens = get_tokens(dm_prod)
    dm_price = round(float(dm["Precio_DMart"])) if dm.get("Precio_DMart") else 0

    best_match = None
    best_tipo = "Sin Match"
    best_score = 0

    # NIVEL 1: EAN EXACTO
    if len(ean_dm) >= 7:
        for s in sz_all:
            if s.get("gtin") and s["gtin"].replace(".0", "").lstrip("0") == ean_dm:
                best_match = s
                best_tipo = "Match EAN (Exacto)"
                break

    # NIVEL 2: BARRIDO POR NOMBRE Y ATRIBUTOS
    if not best_match:
        for s in sz_all:
            # Regla de oro 1: Especie incompatible -> descartar
            if dm_especie != "Ambos / Neutro" and s["especie_norm"] != "Ambos / Neutro":
                if dm_especie != s["especie_norm"]:
                    continue

            # Regla de oro 2: Peso incompatible -> si ambos tienen peso, diferencia máxima de 15%
            if dm_peso and s["peso_norm"]:
                if abs(dm_peso - s["peso_norm"]) / max(dm_peso, s["peso_norm"]) > 0.15:
                    continue

            # Evaluar similitud de Marca
            marca_match = False
            if dm_brand and s["marca_norm"] and dm_brand != "otras marcas":
                if dm_brand in s["marca_norm"] or s["marca_norm"] in dm_brand or dm_brand in norm_txt(s["producto"]):
                    marca_match = True
            elif dm_brand == "otras marcas":
                # Ver si el nombre de D-Mart contiene la marca de SuperZoo
                if s["marca_norm"] and len(s["marca_norm"]) > 3 and s["marca_norm"] in norm_txt(dm_prod):
                    marca_match = True

            # Si no coincide la marca de ninguna forma, omitir
            if not marca_match:
                continue

            # Similitud de tokens del título
            union = len(dm_tokens | s["tokens"])
            inter = len(dm_tokens & s["tokens"])
            score_tokens = inter / union if union > 0 else 0

            # Bonus si coincide peso
            if dm_peso and s["peso_norm"] and abs(dm_peso - s["peso_norm"]) <= 0.05:
                score_tokens += 0.20

            if score_tokens > best_score:
                best_score = score_tokens
                best_match = s

        if best_score >= 0.35 and best_match:
            best_tipo = f"Barrido Nombre ({int(best_score*100)}%)"
        else:
            best_match = None

    if best_match and dm_price > 0 and best_match["precio_clp"] > 0:
        dif = dm_price - best_match["precio_clp"]
        gap = dif / best_match["precio_clp"]
        pi = dm_price / best_match["precio_clp"] * 100
        pos = "🟢 DMart Más Barato" if dif < -50 else ("🔴 DMart Más Caro" if dif > 50 else "🟡 Empate")
        matches.append({
            "Producto_DM": dm_prod,
            "Producto_SZ": best_match["producto"],
            "Marca": best_match["marca"],
            "Peso_DM": dm_peso,
            "Peso_SZ": best_match["peso_norm"],
            "Precio_DM": dm_price,
            "Precio_SZ": best_match["precio_clp"],
            "Dif": dif,
            "Gap_Pct": round(gap * 100, 1),
            "Price_Index": round(pi, 1),
            "Posicion": pos,
            "Tipo": best_tipo,
            "Origen_SZ": best_match["origen"],
            "Ventas_DM": int(dm.get("Unidades_Vendidas_Total", 0))
        })
    else:
        sin_match.append(dm)

matches.sort(key=lambda x: x["Ventas_DM"], reverse=True)

print(f"\n==========================================")
print(f"RESULTADOS DEL NUEVO BARRIDO POR NOMBRE")
print(f"==========================================")
print(f"• Total SKUs D-Mart: {len(dm_items)}")
print(f"• Total Matches encontrados: {len(matches)} (antes eran 41!)")
print(f"• Sin Match: {len(sin_match)}")

mb = sum(1 for m in matches if "Más Barato" in m["Posicion"])
mc = sum(1 for m in matches if "Más Caro" in m["Posicion"])
em = sum(1 for m in matches if "Empate" in m["Posicion"])
avg_pi = sum(m["Price_Index"] for m in matches) / len(matches) if matches else 0

print(f"\nCOMPETITIVIDAD:")
print(f"• D-Mart Más Barato: {mb} ({mb/len(matches)*100:.1f}%)")
print(f"• D-Mart Más Caro: {mc} ({mc/len(matches)*100:.1f}%)")
print(f"• Empate: {em} ({em/len(matches)*100:.1f}%)")
print(f"• Price Index Promedio: {avg_pi:.1f}")

print("\n--- NUEVOS PRODUCTOS IDENTIFICADOS EN EL BARRIDO (TOP VENTAS) ---")
for m in matches[:15]:
    print(f"  [{m['Tipo']}] {m['Producto_DM'][:35]} -> {m['Producto_SZ'][:35]} | DM: ${m['Precio_DM']} vs SZ: ${m['Precio_SZ']} ({m['Posicion']}) | Ventas: {m['Ventas_DM']}u")

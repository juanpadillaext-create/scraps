import csv
import re
import unicodedata
from collections import Counter

def norm_txt(t):
    if not t: return ""
    t = unicodedata.normalize("NFD", str(t)).encode("ascii", "ignore").decode("utf-8")
    return re.sub(r"[^a-z0-9\s]", " ", t.lower()).strip()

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

# Cargar DMart (513 SKUs)
dm_items = list(csv.DictReader(open("catalogo_dmart_pets.csv", encoding="utf-8-sig")))
for d in dm_items:
    d["peso_num"] = float(d["Peso_Kg"]) if d.get("Peso_Kg") else None
    d["ean_clean"] = d["EAN"].replace(".0", "").lstrip("0")
    d["tokens"] = get_tokens(d["Producto"])
    d["marca_norm"] = norm_txt(d.get("Marca", ""))
    d["especie_norm"] = d["Animal"]
    d["tipo_norm"] = d["Categoria"]

# Cargar SuperZoo nuevo (1394 variantes)
sz_items = list(csv.DictReader(open("salida_superzoo/superzoo_catalogo_completo_variantes.csv", encoding="utf-8-sig")))
sz_by_ean = {}
for s in sz_items:
    s["peso_num"] = float(s["peso_kg"]) if s.get("peso_kg") else None
    g = s.get("gtin", "").replace(".0", "").lstrip("0")
    s["ean_clean"] = g
    s["tokens"] = get_tokens(s["nombre"])
    s["marca_norm"] = norm_txt(s.get("marca", ""))
    s["especie_norm"] = s["animal"]
    s["tipo_norm"] = s["subcategoria"]
    if g and len(g) >= 7:
        sz_by_ean[g] = s

print(f"Total DMart: {len(dm_items)}")
print(f"Total SuperZoo Variantes: {len(sz_items)}")
print(f"SuperZoo EANs indexados: {len(sz_by_ean)}")

# 1. Match DMart -> SuperZoo
matches_dm = []
for d in dm_items:
    match_sz = None
    tipo = "Sin Match"
    
    # 1. Exact EAN
    if d["ean_clean"] and d["ean_clean"] in sz_by_ean:
        match_sz = sz_by_ean[d["ean_clean"]]
        tipo = "Match EAN (Exacto)"
    
    # 2. Semantic Match with Brand, Animal, Subcategory, Weight and tokens
    if not match_sz:
        best_score = 0
        for s in sz_items:
            # Animal check
            if d["especie_norm"] != "Mascotas" and s["especie_norm"] != d["especie_norm"]:
                continue
            # Subcategory check (Seco, Húmedo, Snacks, Arena)
            if d["tipo_norm"] != s["tipo_norm"]:
                continue
            # Weight check: must be very close (within 10%)
            if d["peso_num"] and s["peso_num"]:
                diff_peso = abs(d["peso_num"] - s["peso_num"])
                max_peso = max(d["peso_num"], s["peso_num"])
                if diff_peso / max_peso > 0.12:
                    continue
            elif d["peso_num"] != s["peso_num"]:
                continue
                
            # Brand check
            marca_ok = False
            if d["marca_norm"] and s["marca_norm"] and d["marca_norm"] != "otras marcas":
                if d["marca_norm"] in s["marca_norm"] or s["marca_norm"] in d["marca_norm"] or d["marca_norm"] in norm_txt(s["nombre"]):
                    marca_ok = True
            elif d["marca_norm"] == "otras marcas" and s["marca_norm"] and len(s["marca_norm"]) > 3 and s["marca_norm"] in norm_txt(d["Producto"]):
                marca_ok = True
                
            if not marca_ok:
                continue
                
            union = len(d["tokens"] | s["tokens"])
            inter = len(d["tokens"] & s["tokens"])
            score = inter / union if union > 0 else 0
            if d["peso_num"] and s["peso_num"] and abs(d["peso_num"] - s["peso_num"]) <= 0.02:
                score += 0.25
                
            if score > best_score:
                best_score = score
                match_sz = s
                
        if best_score >= 0.35 and match_sz:
            tipo = f"Barrido Semántico ({int(best_score*100)}%)"
        else:
            match_sz = None
            
    if match_sz:
        matches_dm.append((d, match_sz, tipo))

print(f"\nResultados Cruce Base D-Mart (513 productos):")
print(f"  • Total Matches encontrados: {len(matches_dm)} ({len(matches_dm)/len(dm_items)*100:.1f}%)")
by_type = Counter(m[2].split()[0] for m in matches_dm)
print(f"  • Por tipo: {by_type}")

# Sample matches across weights
print("\nMuestras de cruce por variantes de peso:")
for d, s, t in matches_dm[:15]:
    p_dm = int(float(d['Precio_DMart']))
    p_sz = int(float(s['precio_actual']))
    dif = p_dm - p_sz
    print(f"  DM: [{d['peso_num']} kg] {d['Producto']} (${p_dm:,})")
    print(f"  SZ: [{s['peso_num']} kg] {s['nombre']} (${p_sz:,}) | {t} | Dif: ${dif:,}\n")

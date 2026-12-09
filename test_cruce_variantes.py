import csv
import re
import unicodedata
from pathlib import Path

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

def extraer_tipo_alimento(txt, subcat=""):
    t = norm_txt(f"{txt} {subcat}")
    if any(w in t for w in ["snack", "snacks", "churu", "premio", "premios", "galleta", "golosina"]):
        return "Snack"
    if any(w in t for w in ["arena", "bentonita", "silice", "sanitaria"]):
        return "Arena"
    if any(w in t for w in ["humed", "lata", "latas", "sobre", "sobres", "pouch", "pate", "sopa", "tartare", "trocitos"]):
        return "Húmedo"
    if any(w in t for w in ["seco", "croqueta", "croquetas", "pellet"]):
        return "Seco"
    return "Seco"

def extraer_especie(txt):
    t = norm_txt(txt)
    es_gato = bool(re.search(r"\b(gato|gatos|gatito|gatitos|kitten|cat|cats|felin[oa]s?|churu)\b", t))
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

# Cargar DMart
dm_items = list(csv.DictReader(open("catalogo_dmart_pets.csv", encoding="utf-8-sig")))
for d in dm_items:
    d["peso_norm"] = extraer_peso(d["Producto"], d.get("Peso_Kg"))
    d["especie_norm"] = extraer_especie(d["Producto"]) if d.get("Animal") not in ["Perros", "Gatos"] else d.get("Animal")
    d["tipo_norm"] = extraer_tipo_alimento(d["Producto"], d.get("Categoria", ""))
    d["tokens"] = get_tokens(d["Producto"])
    d["marca_norm"] = norm_txt(d.get("Marca", ""))

dm_by_ean = {}
for dm in dm_items:
    e = dm["EAN"].replace(".0", "").lstrip("0")
    if len(e) >= 7:
        dm_by_ean[e] = dm

# Cargar SuperZoo CSV con variantes
sz_items = list(csv.DictReader(open("salida_superzoo/superzoo_completo_con_variantes.csv", encoding="utf-8-sig")))
for s in sz_items:
    s["peso_norm"] = extraer_peso(s["nombre"])
    s["especie_norm"] = extraer_especie(s["nombre"]) if s.get("especie") not in ["perro", "gato"] else ("Perros" if s["especie"] == "perro" else "Gatos")
    s["tipo_norm"] = extraer_tipo_alimento(s["nombre"], s.get("subcategoria", ""))
    s["tokens"] = get_tokens(s["nombre"])
    s["marca_norm"] = norm_txt(s.get("marca", ""))
    try:
        s["precio_clp"] = int(float(s["precio_clp"])) if s.get("precio_clp") else 0
    except:
        s["precio_clp"] = 0

print(f"Total DMart: {len(dm_items)}")
print(f"Total SuperZoo: {len(sz_items)}")

# Cruce
matched_sz = []
for s in sz_items:
    gtin = s.get("gtin", "").replace(".0", "").lstrip("0")
    match_dm = None
    tipo = "Sin Match"
    if gtin and len(gtin) >= 7 and gtin in dm_by_ean:
        match_dm = dm_by_ean[gtin]
        tipo = "EAN"
    else:
        best_score = 0
        for dm in dm_items:
            if s["especie_norm"] != "Ambos / Neutro" and dm["especie_norm"] != "Ambos / Neutro" and s["especie_norm"] != dm["especie_norm"]:
                continue
            if s["tipo_norm"] != dm["tipo_norm"]:
                continue
            if s["peso_norm"] and dm["peso_norm"] and abs(s["peso_norm"] - dm["peso_norm"]) / max(s["peso_norm"], dm["peso_norm"]) > 0.20:
                continue
            if not (s["marca_norm"] in dm["marca_norm"] or dm["marca_norm"] in s["marca_norm"] or s["marca_norm"] in norm_txt(dm["Producto"])):
                continue
            union = len(s["tokens"] | dm["tokens"])
            inter = len(s["tokens"] & dm["tokens"])
            score = inter / union if union > 0 else 0
            if s["peso_norm"] and dm["peso_norm"] and abs(s["peso_norm"] - dm["peso_norm"]) <= 0.05:
                score += 0.25
            if score > best_score:
                best_score = score
                match_dm = dm
        if best_score >= 0.35 and match_dm:
            tipo = f"Semántico ({int(best_score*100)}%)"
        else:
            match_dm = None

    if match_dm:
        matched_sz.append((s, match_dm, tipo))

print(f"Matches encontrados: {len(matched_sz)}")
print("Ejemplos de matches con ambos formatos (2kg y 6kg):")
for s, dm, tipo in matched_sz:
    if any(k in s['nombre'].lower() for k in ['purina one', 'bravery', 'fit formula', 'pro plan']):
        print(f"  • SZ: [{s['peso_norm']} kg] {s['nombre']} (${s['precio_clp']:,})")
        print(f"    DM: [{dm['peso_norm']} kg] {dm['Producto']} (${int(float(dm['Precio_DMart'])):,}) | {tipo}\n")

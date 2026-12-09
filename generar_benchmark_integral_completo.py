import csv
import json
import re
import unicodedata
from pathlib import Path
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

print("🚀 Generando Benchmark Maestro Completo con pestaña 'Solo_SuperZoo'...")

# --- 1. CARGA DE DATOS ---
with open("catalogo_dmart_pets.csv", "r", encoding="utf-8") as f:
    dm_items = list(csv.DictReader(f))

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

# Cargar SuperZoo desde CSV consolidado con variantes completas (2kg, 6kg, etc.)
sz_all = []
skus_agregados = set()

csv_variantes = Path("salida_superzoo/superzoo_completo_con_variantes.csv")
if not csv_variantes.exists():
    csv_variantes = Path("salida_superzoo/superzoo_20261202_135331.csv")

if csv_variantes.exists():
    with open(csv_variantes, "r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            sku = str(row.get("\ufeffsku") or row.get("sku") or "").strip()
            if not sku or sku in skus_agregados:
                continue
            skus_agregados.add(sku)
            
            p_act = 0
            if row.get("precio_clp"):
                try: p_act = round(float(row["precio_clp"]))
                except: p_act = 0
            p_orig = p_act
            if row.get("precio_lista_clp"):
                try: p_orig = round(float(row["precio_lista_clp"]))
                except: p_orig = p_act
            if p_orig < p_act: p_orig = p_act
            desc = round(1 - p_act / p_orig, 2) if (p_orig and p_act and p_orig > p_act) else ""
            
            p_kg = extraer_peso(row["nombre"])
            esp = "Perros" if row.get("especie") == "perro" else ("Gatos" if row.get("especie") == "gato" else extraer_especie(row["nombre"]))
            sub = "Húmedo" if "humed" in row.get("subcategoria", "").lower() else ("Seco" if "seco" in row.get("subcategoria", "").lower() else extraer_tipo_alimento(row["nombre"], row.get("subcategoria", "")))
            cat = "Arena Sanitaria" if "arena" in row.get("subcategoria", "").lower() or sub == "Arena" else "Comida"
            
            sz_all.append({
                "sku": sku,
                "marca": row.get("marca", "").strip(),
                "animal": esp,
                "categoria": cat,
                "subcategoria": sub,
                "producto": row["nombre"].strip(),
                "peso_kg": p_kg,
                "precio_original": p_orig,
                "precio_actual": p_act,
                "descuento": desc,
                "promocion": row.get("promocion", "").strip(),
                "precio_kg": round(p_act / p_kg) if (p_kg and p_act) else "",
                "enlace": row.get("url", "").strip(),
                "origen": "SuperZoo Catálogo",
                "gtin": row.get("gtin", "").replace(".0", "").lstrip("0")
            })

# Cargar productos base de Excel si alguno no estuviese en el CSV
wb_comp = openpyxl.load_workbook("alimentos_arenas_competencia.xlsx", read_only=True)
ws_sz = wb_comp["SuperZoo"]
for row in ws_sz.iter_rows(min_row=2, values_only=True):
    sku = str(row[0] or "").strip()
    if sku and sku not in skus_agregados and not sku.endswith("_m"):
        skus_agregados.add(sku)
        sz_all.append({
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
            "enlace": str(row[13] or "").strip(),
            "origen": "SuperZoo Catálogo",
            "gtin": ""
        })

# Recuperar Snacks de Excluidos
ws_ex = wb_comp["Excluidos"]
for row in ws_ex.iter_rows(min_row=2, values_only=True):
    if row[0] == "SuperZoo":
        prod = str(row[2] or "").strip()
        sku = str(row[1] or "").strip()
        if sku in skus_agregados:
            continue
        skus_agregados.add(sku)
        p_act = row[4]
        m = prod.split()[0] if prod else "Otras"
        if "churu" in prod.lower(): m = "Churu"
        elif "vitakraft" in prod.lower(): m = "Vitakraft"
        elif "naturalistic" in prod.lower(): m = "Naturalistic"
        elif "wanpy" in prod.lower(): m = "Wanpy"
        elif "fit formula" in prod.lower(): m = "Fit Formula"

        sz_all.append({
            "sku": sku,
            "marca": m,
            "animal": "Gatos" if any(w in prod.lower() for w in ["gato", "cat", "churu", "kitten", "felin"]) else "Perros",
            "categoria": "Snacks",
            "subcategoria": "Snacks",
            "producto": prod,
            "peso_kg": None,
            "precio_original": p_act,
            "precio_actual": p_act,
            "descuento": "",
            "promocion": "",
            "precio_kg": "",
            "enlace": "",
            "origen": "SuperZoo Snacks",
            "gtin": ""
        })

print(f"• Total SuperZoo consolidado (con Snacks y Variantes 2kg/6kg): {len(sz_all)} SKUs")

# Preprocesar SuperZoo
for s in sz_all:
    s["peso_norm"] = extraer_peso(s["producto"], s["peso_kg"])
    s["especie_norm"] = extraer_especie(s["producto"]) if s["animal"] not in ["Perros", "Gatos"] else s["animal"]
    s["tipo_norm"] = extraer_tipo_alimento(s["producto"], s["subcategoria"])
    s["tokens"] = get_tokens(s["producto"])
    s["marca_norm"] = norm_txt(s["marca"])
    p = 0
    if s["precio_actual"]:
        try:
            p = round(float(str(s["precio_actual"]).replace("$", "").replace(".", "").replace(",", ".")))
        except:
            p = 0
    s["precio_clp"] = p

# Indexar D-Mart por EAN
dm_by_ean = {}
for dm in dm_items:
    e = dm["EAN"].replace(".0", "").lstrip("0")
    if len(e) >= 7:
        dm_by_ean[e] = dm

# Preprocesar D-Mart
for d in dm_items:
    d["peso_norm"] = extraer_peso(d["Producto"], d["Peso_Kg"])
    d["especie_norm"] = extraer_especie(d["Producto"]) if d["Animal"] not in ["Perros", "Gatos"] else d["Animal"]
    d["tipo_norm"] = extraer_tipo_alimento(d["Producto"], d["Categoria"])
    d["tokens"] = get_tokens(d["Producto"])
    d["marca_norm"] = norm_txt(d["Marca"])

# --- 2. BARRIDO SEMÁNTICO BASE SUPERZOO ---
rows_base_sz = []
count_match = 0
count_mas_barato = 0
count_mas_caro = 0
count_empate = 0
suma_pi = 0

for sz in sz_all:
    gtin = sz.get("gtin", "").replace(".0", "").lstrip("0")
    sz_prod = sz["producto"]
    sz_brand = sz["marca_norm"]
    sz_peso = sz["peso_norm"]
    sz_especie = sz["especie_norm"]
    sz_tipo = sz["tipo_norm"]
    sz_tokens = sz["tokens"]
    p_sz = sz["precio_clp"]

    match_dm = None
    tipo_match = "Sin Match"
    best_score = 0

    # 1. Match Exacto por EAN
    if gtin and gtin in dm_by_ean:
        match_dm = dm_by_ean[gtin]
        tipo_match = "Match EAN (Exacto)"

    # 2. Barrido Semántico
    if not match_dm:
        for dm in dm_items:
            dm_prod = dm["Producto"]
            dm_brand = dm["marca_norm"]
            dm_peso = dm["peso_norm"]
            dm_especie = dm["especie_norm"]
            dm_tipo = dm["tipo_norm"]
            dm_tokens = dm["tokens"]
            p_dm = int(float(dm["Precio_DMart"])) if dm.get("Precio_DMart") else 0

            if sz_especie != "Ambos / Neutro" and dm_especie != "Ambos / Neutro" and sz_especie != dm_especie:
                continue
            if sz_tipo != dm_tipo:
                continue
            if sz_peso and dm_peso and abs(sz_peso - dm_peso) / max(sz_peso, dm_peso) > 0.20:
                continue

            marca_ok = False
            if sz_brand and dm_brand and dm_brand != "otras marcas":
                if sz_brand in dm_brand or dm_brand in sz_brand or sz_brand in norm_txt(dm_prod):
                    marca_ok = True
            elif dm_brand == "otras marcas" and sz_brand and len(sz_brand) > 3 and sz_brand in norm_txt(dm_prod):
                marca_ok = True

            if not marca_ok:
                continue

            if p_sz > 0 and p_dm > 0:
                if max(p_sz, p_dm) / min(p_sz, p_dm) > 2.5:
                    continue

            union = len(sz_tokens | dm_tokens)
            inter = len(sz_tokens & dm_tokens)
            score = inter / union if union > 0 else 0

            if sz_peso and dm_peso and abs(sz_peso - dm_peso) <= 0.05:
                score += 0.25

            if score > best_score:
                best_score = score
                match_dm = dm

        if best_score >= 0.35 and match_dm:
            tipo_match = f"Barrido Semántico ({int(best_score*100)}%)"
        else:
            match_dm = None

    if match_dm and p_sz > 0:
        p_dm = int(float(match_dm["Precio_DMart"])) if match_dm.get("Precio_DMart") else 0
        if p_dm > 0:
            dif = p_dm - p_sz
            gap = dif / p_sz
            pi = p_dm / p_sz * 100
            count_match += 1
            suma_pi += pi

            if dif < -50:
                pos = "🟢 DMart Más Barato"
                count_mas_barato += 1
            elif dif > 50:
                pos = "🔴 DMart Más Caro"
                count_mas_caro += 1
            else:
                pos = "🟡 Empate / Alineado"
                count_empate += 1

            rows_base_sz.append({
                "SKU_SZ": sz["sku"],
                "EAN": gtin or match_dm["EAN"],
                "Marca": sz["marca"],
                "Producto_SZ": sz["producto"],
                "Producto_DM": match_dm["Producto"],
                "Animal": sz["animal"],
                "Categoria": sz["categoria"],
                "Subcategoria": sz["subcategoria"],
                "Peso_Kg": sz["peso_kg"],
                "Precio_SZ": p_sz,
                "Precio_DM": p_dm,
                "Diferencia": dif,
                "Gap_Pct": gap,
                "Price_Index": pi,
                "Posicion": pos,
                "Promocion_SZ": sz["promocion"],
                "Tipo_Match": tipo_match,
                "Ventas_DM": int(match_dm.get("Unidades_Vendidas_Total", 0)),
                "Enlace_SZ": sz["enlace"],
                "raw_sz": sz
            })
            continue

    rows_base_sz.append({
        "SKU_SZ": sz["sku"],
        "EAN": gtin,
        "Marca": sz["marca"],
        "Producto_SZ": sz["producto"],
        "Producto_DM": "",
        "Animal": sz["animal"],
        "Categoria": sz["categoria"],
        "Subcategoria": sz["subcategoria"],
        "Peso_Kg": sz["peso_kg"],
        "Precio_SZ": p_sz,
        "Precio_DM": "",
        "Diferencia": "",
        "Gap_Pct": "",
        "Price_Index": "",
        "Posicion": "⚪ Oportunidad de Surtido (No está en D-Mart)",
        "Promocion_SZ": sz["promocion"],
        "Tipo_Match": "Sin Match",
        "Ventas_DM": "",
        "Enlace_SZ": sz["enlace"],
        "raw_sz": sz
    })

# Lista de solo SuperZoo (exclusivos)
solo_sz_items = [r for r in rows_base_sz if r["Posicion"] == "⚪ Oportunidad de Surtido (No está en D-Mart)"]
solo_sz_items.sort(key=lambda x: (x["Categoria"], x["Marca"], x["Producto_SZ"]))

print(f"• Total Exclusivos SuperZoo (Solo en SuperZoo): {len(solo_sz_items)}")

# --- 3. BARRIDO BASE D-MART (512 SKUs) ---
# Para mantener la perspectiva Base D-Mart cruzada contra SuperZoo
rows_base_dm = []
for dm in dm_items:
    e_dm = dm["EAN"].replace(".0", "").lstrip("0")
    p_dm = int(float(dm["Precio_DMart"])) if dm.get("Precio_DMart") else 0
    ventas = int(dm.get("Unidades_Vendidas_Total", 0))

    match_sz = None
    tipo_match_dm = "Sin Match"

    # Match por EAN
    if len(e_dm) >= 7:
        for s in sz_all:
            g = s.get("gtin", "").replace(".0", "").lstrip("0")
            if g and g == e_dm:
                match_sz = s
                tipo_match_dm = "Match EAN (Exacto)"
                break

    # Match Semántico
    if not match_sz:
        best_score_dm = 0
        for s in sz_all:
            if dm["especie_norm"] != "Ambos / Neutro" and s["especie_norm"] != "Ambos / Neutro" and dm["especie_norm"] != s["especie_norm"]:
                continue
            if dm["tipo_norm"] != s["tipo_norm"]:
                continue
            if dm["peso_norm"] and s["peso_norm"] and abs(dm["peso_norm"] - s["peso_norm"]) / max(dm["peso_norm"], s["peso_norm"]) > 0.20:
                continue

            marca_ok = False
            if dm["marca_norm"] and s["marca_norm"] and dm["marca_norm"] != "otras marcas":
                if dm["marca_norm"] in s["marca_norm"] or s["marca_norm"] in dm["marca_norm"] or s["marca_norm"] in norm_txt(dm["Producto"]):
                    marca_ok = True
            elif dm["marca_norm"] == "otras marcas" and s["marca_norm"] and len(s["marca_norm"]) > 3 and s["marca_norm"] in norm_txt(dm["Producto"]):
                marca_ok = True

            if not marca_ok:
                continue

            union = len(dm["tokens"] | s["tokens"])
            inter = len(dm["tokens"] & s["tokens"])
            sc = inter / union if union > 0 else 0
            if dm["peso_norm"] and s["peso_norm"] and abs(dm["peso_norm"] - s["peso_norm"]) <= 0.05:
                sc += 0.25

            if sc > best_score_dm:
                best_score_dm = sc
                match_sz = s

        if best_score_dm >= 0.35 and match_sz:
            tipo_match_dm = f"Barrido Semántico ({int(best_score_dm*100)}%)"
        else:
            match_sz = None

    if match_sz and p_dm > 0 and match_sz["precio_clp"] > 0:
        p_sz_val = match_sz["precio_clp"]
        dif = p_dm - p_sz_val
        gap = dif / p_sz_val
        pi = p_dm / p_sz_val * 100
        pos = "🟢 DMart Más Barato" if dif < -50 else ("🔴 DMart Más Caro" if dif > 50 else "🟡 Empate / Alineado")
        rows_base_dm.append({
            "EAN": dm["EAN"],
            "SKU_DM": dm["SKU_DMart"],
            "Marca": dm["Marca"],
            "Producto_DM": dm["Producto"],
            "Producto_SZ": match_sz["producto"],
            "Animal": dm["Animal"],
            "Categoria": dm["Categoria"],
            "Peso_Kg": dm["Peso_Kg"],
            "Precio_DM": p_dm,
            "Precio_SZ": p_sz_val,
            "Diferencia": dif,
            "Gap_Pct": gap,
            "Price_Index": pi,
            "Posicion": pos,
            "Promocion_SZ": match_sz["promocion"],
            "Tipo_Match": tipo_match_dm,
            "Ventas_DM": ventas,
            "Enlace_SZ": match_sz["enlace"]
        })
    else:
        rows_base_dm.append({
            "EAN": dm["EAN"],
            "SKU_DM": dm["SKU_DMart"],
            "Marca": dm["Marca"],
            "Producto_DM": dm["Producto"],
            "Producto_SZ": "",
            "Animal": dm["Animal"],
            "Categoria": dm["Categoria"],
            "Peso_Kg": dm["Peso_Kg"],
            "Precio_DM": p_dm,
            "Precio_SZ": "",
            "Diferencia": "",
            "Gap_Pct": "",
            "Price_Index": "",
            "Posicion": "⚪ Solo en D-Mart",
            "Promocion_SZ": "",
            "Tipo_Match": "Sin Match",
            "Ventas_DM": ventas,
            "Enlace_SZ": ""
        })

rows_base_dm.sort(key=lambda x: (0 if "Solo en D-Mart" not in x["Posicion"] else 1, -x["Ventas_DM"]))

# --- 4. CONSTRUCCIÓN DEL LIBRO EXCEL ---
wb = openpyxl.Workbook()

COLOR_HEADER_BG = "EA044E"
COLOR_SUBHEADER_BG = "B70038"
COLOR_NAVY_BG = "1F497D"
COLOR_LIGHT_GRAY = "F8FAFC"
COLOR_VERDE_BG = "E2EFDA"
COLOR_VERDE_TXT = "276A3C"
COLOR_ROJO_BG = "FCE4D6"
COLOR_ROJO_TXT = "C00000"
COLOR_AMARILLO_BG = "FFF2CC"
COLOR_AMARILLO_TXT = "7F6000"
COLOR_PURPLE_BG = "592C82"

font_title = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
font_sub = Font(name="Calibri", size=10, italic=True, color="FFFFFF")
font_th = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
font_bold = Font(name="Calibri", size=11, bold=True)
font_regular = Font(name="Calibri", size=10)

fill_header = PatternFill(start_color=COLOR_HEADER_BG, end_color=COLOR_HEADER_BG, fill_type="solid")
fill_sub = PatternFill(start_color=COLOR_SUBHEADER_BG, end_color=COLOR_SUBHEADER_BG, fill_type="solid")
fill_navy = PatternFill(start_color=COLOR_NAVY_BG, end_color=COLOR_NAVY_BG, fill_type="solid")
fill_purple = PatternFill(start_color=COLOR_PURPLE_BG, end_color=COLOR_PURPLE_BG, fill_type="solid")
fill_card = PatternFill(start_color=COLOR_LIGHT_GRAY, end_color=COLOR_LIGHT_GRAY, fill_type="solid")

align_center = Alignment(horizontal="center", vertical="center")
align_left = Alignment(horizontal="left", vertical="center")
align_right = Alignment(horizontal="right", vertical="center")

# ==============================================================================
# HOJA 1: Solo_SuperZoo (LOS PRODUCTOS SOLAMENTE EN SUPERZOO)
# ==============================================================================
ws_solo = wb.active
ws_solo.title = "Solo_SuperZoo"
ws_solo.views.sheetView[0].showGridLines = True

ws_solo.merge_cells("A1:M1")
ws_solo["A1"] = "CATÁLOGO EXCLUSIVO SUPERZOO: PRODUCTOS NO DISPONIBLES EN D-MART (GAP DE SURTIDO)"
ws_solo["A1"].font = font_title
ws_solo["A1"].fill = fill_purple
ws_solo["A1"].alignment = align_center
ws_solo.row_dimensions[1].height = 36

total_excl = len(solo_sz_items)
comida_cnt = sum(1 for x in solo_sz_items if x["Categoria"] == "Comida")
snacks_cnt = sum(1 for x in solo_sz_items if x["Categoria"] == "Snacks")
arenas_cnt = sum(1 for x in solo_sz_items if x["Categoria"] == "Arena Sanitaria")
perros_cnt = sum(1 for x in solo_sz_items if x["Animal"] == "Perros")
gatos_cnt = sum(1 for x in solo_sz_items if x["Animal"] == "Gatos")

ws_solo.merge_cells("A2:M2")
ws_solo["A2"] = f"Total Oportunidades de Catálogo: {total_excl} SKUs  •  Comida: {comida_cnt}  •  Snacks: {snacks_cnt}  •  Arenas: {arenas_cnt}  •  Perros: {perros_cnt}  •  Gatos: {gatos_cnt}"
ws_solo["A2"].font = font_sub
ws_solo["A2"].fill = PatternFill(start_color="3C1D5A", end_color="3C1D5A", fill_type="solid")
ws_solo["A2"].alignment = align_center
ws_solo.row_dimensions[2].height = 20

cards_solo = [
    ("A4:C4", "A5:C5", f"{total_excl} SKUs", "TOTAL EXCLUSIVOS SUPERZOO"),
    ("D4:E4", "D5:E5", f"{comida_cnt} SKUs", "ALIMENTOS (SECO / HÚMEDO)"),
    ("F4:G4", "F5:G5", f"{snacks_cnt} SKUs", "SNACKS & PREMIOS"),
    ("H4:I4", "H5:I5", f"{arenas_cnt} SKUs", "ARENAS SANITARIAS"),
    ("J4:K4", "J5:K5", f"{perros_cnt} / {gatos_cnt}", "PERROS / GATOS"),
    ("L4:M4", "L5:M5", "Royal Canin (61), Pro Plan (27)", "TOP MARCAS EXCLUSIVAS")
]

for val_range, lbl_range, val, lbl in cards_solo:
    ws_solo.merge_cells(val_range)
    ws_solo.merge_cells(lbl_range)
    c_val = ws_solo[val_range.split(":")[0]]
    c_lbl = ws_solo[lbl_range.split(":")[0]]
    c_val.value = val
    c_val.font = Font(name="Calibri", size=13, bold=True, color="592C82")
    c_val.fill = fill_card
    c_val.alignment = align_center
    c_lbl.value = lbl
    c_lbl.font = Font(name="Calibri", size=9, bold=True, color="555555")
    c_lbl.fill = fill_card
    c_lbl.alignment = align_center

ws_solo.row_dimensions[4].height = 25
ws_solo.row_dimensions[5].height = 18

ws_solo["A7"] = f"DETALLE DE PRODUCTOS DISPONIBLES SOLAMENTE EN SUPERZOO ({total_excl} REFERENCIAS)"
ws_solo["A7"].font = Font(name="Calibri", size=11, bold=True, color="592C82")

headers_solo = [
    "SKU SuperZoo", "EAN / GTIN", "Marca", "Producto SuperZoo", "Animal",
    "Categoría", "Subcategoría", "Peso (Kg)", "Precio SuperZoo", "Promoción SuperZoo",
    "Origen", "Estado D-Mart", "Enlace SuperZoo"
]

for col_idx, h in enumerate(headers_solo, 1):
    c = ws_solo.cell(row=8, column=col_idx, value=h)
    c.font = font_th
    c.fill = fill_purple
    c.alignment = align_center
ws_solo.row_dimensions[8].height = 25

for r_idx, row in enumerate(solo_sz_items, 9):
    raw = row["raw_sz"]
    ws_solo.cell(row=r_idx, column=1, value=str(row["SKU_SZ"])).alignment = align_center
    ws_solo.cell(row=r_idx, column=2, value=str(row["EAN"])).alignment = align_center
    ws_solo.cell(row=r_idx, column=3, value=row["Marca"]).alignment = align_left
    ws_solo.cell(row=r_idx, column=4, value=row["Producto_SZ"]).alignment = align_left
    ws_solo.cell(row=r_idx, column=5, value=row["Animal"]).alignment = align_center
    ws_solo.cell(row=r_idx, column=6, value=row["Categoria"]).alignment = align_center
    ws_solo.cell(row=r_idx, column=7, value=row["Subcategoria"]).alignment = align_center

    c_peso = ws_solo.cell(row=r_idx, column=8, value=float(row["Peso_Kg"]) if row["Peso_Kg"] else "")
    c_peso.number_format = "0.00"
    c_peso.alignment = align_right

    c_psz = ws_solo.cell(row=r_idx, column=9, value=row["Precio_SZ"])
    c_psz.number_format = '"$"#,##0'
    c_psz.alignment = align_right

    ws_solo.cell(row=r_idx, column=10, value=row["Promocion_SZ"]).alignment = align_left
    ws_solo.cell(row=r_idx, column=11, value=raw["origen"]).alignment = align_center

    c_est = ws_solo.cell(row=r_idx, column=12, value="⚪ Solo SuperZoo (Gap)")
    c_est.alignment = align_center
    c_est.font = Font(name="Calibri", size=10, color="555555")

    link = row["Enlace_SZ"]
    c_link = ws_solo.cell(row=r_idx, column=13)
    if link and link.startswith("http"):
        c_link.value = "Ver Producto"
        c_link.hyperlink = link
        c_link.font = Font(name="Calibri", size=10, color="0000FF", underline="single")
    else:
        c_link.value = ""
    c_link.alignment = align_center
    ws_solo.row_dimensions[r_idx].height = 19

ws_solo.column_dimensions["A"].width = 14
ws_solo.column_dimensions["B"].width = 16
ws_solo.column_dimensions["C"].width = 18
ws_solo.column_dimensions["D"].width = 46
ws_solo.column_dimensions["E"].width = 12
ws_solo.column_dimensions["F"].width = 16
ws_solo.column_dimensions["G"].width = 16
ws_solo.column_dimensions["H"].width = 12
ws_solo.column_dimensions["I"].width = 16
ws_solo.column_dimensions["J"].width = 30
ws_solo.column_dimensions["K"].width = 18
ws_solo.column_dimensions["L"].width = 24
ws_solo.column_dimensions["M"].width = 16
ws_solo.freeze_panes = "A9"

# ==============================================================================
# HOJA 2: Benchmark_Base_SuperZoo (758 SKUs)
# ==============================================================================
ws1 = wb.create_sheet("Benchmark_Base_SuperZoo")
ws1.views.sheetView[0].showGridLines = True

ws1.merge_cells("A1:P1")
ws1["A1"] = "BENCHMARK DE CATÁLOGO Y PRECIOS: SUPERZOO vs. D-MART QUICK COMMERCE (BARRIDO INTEGRAL)"
ws1["A1"].font = font_title
ws1["A1"].fill = fill_header
ws1["A1"].alignment = align_center
ws1.row_dimensions[1].height = 36

total_sz = len(rows_base_sz)
cobertura_dm = count_match / total_sz if total_sz else 0
avg_pi = suma_pi / count_match if count_match else 100

ws1.merge_cells("A2:P2")
ws1["A2"] = f"Catálogo Total SuperZoo (con Snacks): {total_sz} SKUs  •  Disponibles en D-Mart: {count_match} SKUs ({cobertura_dm*100:.1f}%)  •  Oportunidades de Surtido: {total_sz - count_match} SKUs"
ws1["A2"].font = font_sub
ws1["A2"].fill = fill_sub
ws1["A2"].alignment = align_center
ws1.row_dimensions[2].height = 20

cards_sz = [
    ("A4:C4", "A5:C5", f"{count_match} / {total_sz} ({cobertura_dm*100:.1f}%)", "COBERTURA EN D-MART"),
    ("D4:F4", "D5:F5", f"{count_mas_barato} ({count_mas_barato/count_match*100:.1f}%)" if count_match else "0", "D-MART MÁS BARATO 🟢"),
    ("G4:I4", "G5:I5", f"{count_mas_caro} ({count_mas_caro/count_match*100:.1f}%)" if count_match else "0", "D-MART MÁS CARO 🔴"),
    ("J4:L4", "J5:L5", f"PI: {avg_pi:.1f}", "PRICE INDEX PROMEDIO (SZ=100)"),
    ("M4:P4", "M5:P5", f"{total_sz - count_match} SKUs", "OPORTUNIDADES DE SURTIDO ⚪")
]

for val_range, lbl_range, val, lbl in cards_sz:
    ws1.merge_cells(val_range)
    ws1.merge_cells(lbl_range)
    c_val = ws1[val_range.split(":")[0]]
    c_lbl = ws1[lbl_range.split(":")[0]]
    c_val.value = val
    c_val.font = Font(name="Calibri", size=14, bold=True, color="1F497D")
    c_val.fill = fill_card
    c_val.alignment = align_center
    c_lbl.value = lbl
    c_lbl.font = Font(name="Calibri", size=9, bold=True, color="555555")
    c_lbl.fill = fill_card
    c_lbl.alignment = align_center

ws1.row_dimensions[4].height = 25
ws1.row_dimensions[5].height = 18

ws1["A7"] = f"1. MATRIZ DE COMPETITIVIDAD ({total_sz} SKUs SUPERZOO AUDITADOS)"
ws1["A7"].font = Font(name="Calibri", size=11, bold=True, color="1F497D")

headers_sz = [
    "SKU SuperZoo", "EAN / GTIN", "Marca", "Producto SuperZoo", "Producto D-Mart",
    "Animal", "Categoría", "Peso (Kg)", "Precio SuperZoo", "Precio D-Mart",
    "Diferencia ($)", "Gap (%)", "Price Index", "Posición Competitiva", "Tipo Match", "Enlace SuperZoo"
]

for col_idx, h in enumerate(headers_sz, 1):
    c = ws1.cell(row=8, column=col_idx, value=h)
    c.font = font_th
    c.fill = fill_navy
    c.alignment = align_center
ws1.row_dimensions[8].height = 25

r_idx = 9
for row in rows_base_sz:
    ws1.cell(row=r_idx, column=1, value=str(row["SKU_SZ"])).alignment = align_center
    ws1.cell(row=r_idx, column=2, value=str(row["EAN"])).alignment = align_center
    ws1.cell(row=r_idx, column=3, value=row["Marca"]).alignment = align_left
    ws1.cell(row=r_idx, column=4, value=row["Producto_SZ"]).alignment = align_left
    ws1.cell(row=r_idx, column=5, value=row["Producto_DM"]).alignment = align_left
    ws1.cell(row=r_idx, column=6, value=row["Animal"]).alignment = align_center
    ws1.cell(row=r_idx, column=7, value=row["Categoria"]).alignment = align_center

    c_peso = ws1.cell(row=r_idx, column=8, value=float(row["Peso_Kg"]) if row["Peso_Kg"] else "")
    c_peso.number_format = "0.00"
    c_peso.alignment = align_right

    c_psz = ws1.cell(row=r_idx, column=9, value=row["Precio_SZ"])
    c_psz.number_format = '"$"#,##0'
    c_psz.alignment = align_right

    c_pdm = ws1.cell(row=r_idx, column=10, value=row["Precio_DM"])
    if row["Precio_DM"] != "":
        c_pdm.number_format = '"$"#,##0'
    c_pdm.alignment = align_right

    c_dif = ws1.cell(row=r_idx, column=11, value=row["Diferencia"])
    if row["Diferencia"] != "":
        c_dif.number_format = '"$"#,##0'
    c_dif.alignment = align_right

    c_gap = ws1.cell(row=r_idx, column=12, value=row["Gap_Pct"])
    if row["Gap_Pct"] != "":
        c_gap.number_format = '0.0%'
    c_gap.alignment = align_right

    c_pi = ws1.cell(row=r_idx, column=13, value=row["Price_Index"])
    if row["Price_Index"] != "":
        c_pi.number_format = '0.0'
    c_pi.alignment = align_right

    c_pos = ws1.cell(row=r_idx, column=14, value=row["Posicion"])
    c_pos.alignment = align_center
    if "Más Barato" in row["Posicion"]:
        c_pos.fill = PatternFill(start_color=COLOR_VERDE_BG, end_color=COLOR_VERDE_BG, fill_type="solid")
        c_pos.font = Font(name="Calibri", size=10, bold=True, color=COLOR_VERDE_TXT)
    elif "Más Caro" in row["Posicion"]:
        c_pos.fill = PatternFill(start_color=COLOR_ROJO_BG, end_color=COLOR_ROJO_BG, fill_type="solid")
        c_pos.font = Font(name="Calibri", size=10, bold=True, color=COLOR_ROJO_TXT)
    elif "Empate" in row["Posicion"]:
        c_pos.fill = PatternFill(start_color=COLOR_AMARILLO_BG, end_color=COLOR_AMARILLO_BG, fill_type="solid")
        c_pos.font = Font(name="Calibri", size=10, bold=True, color=COLOR_AMARILLO_TXT)
    else:
        c_pos.font = Font(name="Calibri", size=10, color="777777")

    ws1.cell(row=r_idx, column=15, value=row["Tipo_Match"]).alignment = align_center

    link = row["Enlace_SZ"]
    c_link = ws1.cell(row=r_idx, column=16)
    if link and link.startswith("http"):
        c_link.value = "Ver Producto"
        c_link.hyperlink = link
        c_link.font = Font(name="Calibri", size=10, color="0000FF", underline="single")
    else:
        c_link.value = ""
    c_link.alignment = align_center

    ws1.row_dimensions[r_idx].height = 19
    r_idx += 1

col_widths_sz = [14, 16, 18, 42, 42, 10, 14, 11, 15, 15, 14, 11, 12, 28, 24, 14]
for i, w in enumerate(col_widths_sz, 1):
    ws1.column_dimensions[get_column_letter(i)].width = w
ws1.freeze_panes = "A9"

# ==============================================================================
# HOJA 3: Benchmark_Base_DMart (512 SKUs)
# ==============================================================================
ws_dm = wb.create_sheet("Benchmark_Base_DMart")
ws_dm.views.sheetView[0].showGridLines = True

ws_dm.merge_cells("A1:P1")
ws_dm["A1"] = "BENCHMARK INTEGRAL DE PRECIOS: D-MART QUICK COMMERCE vs. SUPERZOO (BASE D-MART)"
ws_dm["A1"].font = font_title
ws_dm["A1"].fill = fill_header
ws_dm["A1"].alignment = align_center
ws_dm.row_dimensions[1].height = 36

total_dm = len(rows_base_dm)
matched_dm = [r for r in rows_base_dm if "Solo en D-Mart" not in r["Posicion"]]
dm_mb = sum(1 for r in matched_dm if "Más Barato" in r["Posicion"])
dm_mc = sum(1 for r in matched_dm if "Más Caro" in r["Posicion"])
dm_pi = sum(r["Price_Index"] for r in matched_dm) / len(matched_dm) if matched_dm else 100

ws_dm.merge_cells("A2:P2")
ws_dm["A2"] = f"Catálogo Histórico Completo D-Mart: {total_dm} SKUs  •  Match con SuperZoo: {len(matched_dm)} SKUs ({len(matched_dm)/total_dm*100:.1f}%)  •  Exclusivos D-Mart: {total_dm - len(matched_dm)} SKUs"
ws_dm["A2"].font = font_sub
ws_dm["A2"].fill = fill_sub
ws_dm["A2"].alignment = align_center
ws_dm.row_dimensions[2].height = 20

cards_dm = [
    ("A4:C4", "A5:C5", f"{len(matched_dm)} / {total_dm} ({len(matched_dm)/total_dm*100:.1f}%)", "COBERTURA DE CRUCE"),
    ("D4:F4", "D5:F5", f"{dm_mb} ({dm_mb/len(matched_dm)*100:.1f}%)" if matched_dm else "0", "D-MART MÁS BARATO 🟢"),
    ("G4:I4", "G5:I5", f"{dm_mc} ({dm_mc/len(matched_dm)*100:.1f}%)" if matched_dm else "0", "D-MART MÁS CARO 🔴"),
    ("J4:L4", "J5:L5", f"PI: {dm_pi:.1f}", "PRICE INDEX PROMEDIO (SZ=100)"),
    ("M4:P4", "M5:P5", f"{total_dm - len(matched_dm)} SKUs", "EXCLUSIVOS D-MART ⚪")
]

for val_range, lbl_range, val, lbl in cards_dm:
    ws_dm.merge_cells(val_range)
    ws_dm.merge_cells(lbl_range)
    c_val = ws_dm[val_range.split(":")[0]]
    c_lbl = ws_dm[lbl_range.split(":")[0]]
    c_val.value = val
    c_val.font = Font(name="Calibri", size=14, bold=True, color="1F497D")
    c_val.fill = fill_card
    c_val.alignment = align_center
    c_lbl.value = lbl
    c_lbl.font = Font(name="Calibri", size=9, bold=True, color="555555")
    c_lbl.fill = fill_card
    c_lbl.alignment = align_center

ws_dm.row_dimensions[4].height = 25
ws_dm.row_dimensions[5].height = 18

ws_dm["A7"] = f"1. MATRIZ DE PRECIOS Y DISPONIBILIDAD ({total_dm} SKUs D-MART TOTALES)"
ws_dm["A7"].font = Font(name="Calibri", size=11, bold=True, color="1F497D")

headers_dm_table = [
    "EAN", "SKU DMart", "Marca", "Producto D-Mart (Quick Commerce)", "Producto SuperZoo",
    "Animal", "Categoría", "Peso (Kg)", "Precio D-Mart", "Precio SuperZoo",
    "Diferencia ($)", "Gap (%)", "Price Index", "Posición Competitiva", "Promoción SuperZoo", "Unidades Vendidas"
]

for col_idx, h in enumerate(headers_dm_table, 1):
    c = ws_dm.cell(row=8, column=col_idx, value=h)
    c.font = font_th
    c.fill = fill_navy
    c.alignment = align_center
ws_dm.row_dimensions[8].height = 25

r_idx = 9
for row in rows_base_dm:
    ws_dm.cell(row=r_idx, column=1, value=str(row["EAN"])).alignment = align_center
    ws_dm.cell(row=r_idx, column=2, value=str(row["SKU_DM"])).alignment = align_center
    ws_dm.cell(row=r_idx, column=3, value=row["Marca"]).alignment = align_left
    ws_dm.cell(row=r_idx, column=4, value=row["Producto_DM"]).alignment = align_left
    ws_dm.cell(row=r_idx, column=5, value=row["Producto_SZ"]).alignment = align_left
    ws_dm.cell(row=r_idx, column=6, value=row["Animal"]).alignment = align_center
    ws_dm.cell(row=r_idx, column=7, value=row["Categoria"]).alignment = align_center

    c_peso = ws_dm.cell(row=r_idx, column=8, value=float(row["Peso_Kg"]) if row["Peso_Kg"] else "")
    c_peso.number_format = "0.00"
    c_peso.alignment = align_right

    c_pdm = ws_dm.cell(row=r_idx, column=9, value=row["Precio_DM"])
    c_pdm.number_format = '"$"#,##0'
    c_pdm.alignment = align_right

    c_psz = ws_dm.cell(row=r_idx, column=10, value=row["Precio_SZ"])
    if row["Precio_SZ"] != "":
        c_psz.number_format = '"$"#,##0'
    c_psz.alignment = align_right

    c_dif = ws_dm.cell(row=r_idx, column=11, value=row["Diferencia"])
    if row["Diferencia"] != "":
        c_dif.number_format = '"$"#,##0'
    c_dif.alignment = align_right

    c_gap = ws_dm.cell(row=r_idx, column=12, value=row["Gap_Pct"])
    if row["Gap_Pct"] != "":
        c_gap.number_format = '0.0%'
    c_gap.alignment = align_right

    c_pi = ws_dm.cell(row=r_idx, column=13, value=row["Price_Index"])
    if row["Price_Index"] != "":
        c_pi.number_format = '0.0'
    c_pi.alignment = align_right

    c_pos = ws_dm.cell(row=r_idx, column=14, value=row["Posicion"])
    c_pos.alignment = align_center
    if "Más Barato" in row["Posicion"]:
        c_pos.fill = PatternFill(start_color=COLOR_VERDE_BG, end_color=COLOR_VERDE_BG, fill_type="solid")
        c_pos.font = Font(name="Calibri", size=10, bold=True, color=COLOR_VERDE_TXT)
    elif "Más Caro" in row["Posicion"]:
        c_pos.fill = PatternFill(start_color=COLOR_ROJO_BG, end_color=COLOR_ROJO_BG, fill_type="solid")
        c_pos.font = Font(name="Calibri", size=10, bold=True, color=COLOR_ROJO_TXT)
    elif "Empate" in row["Posicion"]:
        c_pos.fill = PatternFill(start_color=COLOR_AMARILLO_BG, end_color=COLOR_AMARILLO_BG, fill_type="solid")
        c_pos.font = Font(name="Calibri", size=10, bold=True, color=COLOR_AMARILLO_TXT)
    else:
        c_pos.font = Font(name="Calibri", size=10, color="777777")

    ws_dm.cell(row=r_idx, column=15, value=row["Promocion_SZ"]).alignment = align_left

    c_v = ws_dm.cell(row=r_idx, column=16, value=row["Ventas_DM"])
    c_v.number_format = "#,##0"
    c_v.alignment = align_right

    ws_dm.row_dimensions[r_idx].height = 19
    r_idx += 1

col_widths_dm = [16, 12, 18, 42, 42, 10, 14, 11, 15, 15, 14, 11, 12, 26, 26, 16]
for i, w in enumerate(col_widths_dm, 1):
    ws_dm.column_dimensions[get_column_letter(i)].width = w
ws_dm.freeze_panes = "A9"

# ==============================================================================
# HOJA 4: Catalogo_SuperZoo (758 SKUs)
# ==============================================================================
ws2 = wb.create_sheet("Catalogo_SuperZoo")
ws2.views.sheetView[0].showGridLines = True
th_sz_cat = ["SKU", "EAN_GTIN", "Marca", "Animal", "Categoría", "Subcategoría", "Producto", "Peso (Kg)", "Precio Original", "Precio Actual", "Descuento", "Promoción", "Origen", "Enlace"]

for col_idx, h in enumerate(th_sz_cat, 1):
    c = ws2.cell(row=1, column=col_idx, value=h)
    c.font = font_th
    c.fill = fill_header
    c.alignment = align_center
ws2.row_dimensions[1].height = 26

for r_idx, s in enumerate(sz_all, 2):
    ws2.cell(row=r_idx, column=1, value=s["sku"]).alignment = align_center
    ws2.cell(row=r_idx, column=2, value=s["gtin"]).alignment = align_center
    ws2.cell(row=r_idx, column=3, value=s["marca"]).alignment = align_left
    ws2.cell(row=r_idx, column=4, value=s["animal"]).alignment = align_center
    ws2.cell(row=r_idx, column=5, value=s["categoria"]).alignment = align_center
    ws2.cell(row=r_idx, column=6, value=s["subcategoria"]).alignment = align_center
    ws2.cell(row=r_idx, column=7, value=s["producto"]).alignment = align_left

    c_p = ws2.cell(row=r_idx, column=8, value=float(s["peso_kg"]) if s["peso_kg"] else "")
    c_p.number_format = "0.00"
    c_p.alignment = align_right

    c_po = ws2.cell(row=r_idx, column=9, value=s["precio_original"])
    c_po.alignment = align_right

    c_pa = ws2.cell(row=r_idx, column=10, value=s["precio_actual"])
    c_pa.alignment = align_right

    ws2.cell(row=r_idx, column=11, value=s["descuento"]).alignment = align_right
    ws2.cell(row=r_idx, column=12, value=s["promocion"]).alignment = align_left
    ws2.cell(row=r_idx, column=13, value=s["origen"]).alignment = align_center
    ws2.cell(row=r_idx, column=14, value=s["enlace"]).alignment = align_left
    ws2.row_dimensions[r_idx].height = 18

for i in range(1, len(th_sz_cat) + 1):
    ws2.column_dimensions[get_column_letter(i)].width = 16
ws2.column_dimensions["G"].width = 40
ws2.freeze_panes = "A2"

# ==============================================================================
# HOJA 5: Catalogo_DMart (512 SKUs)
# ==============================================================================
ws3 = wb.create_sheet("Catalogo_DMart")
ws3.views.sheetView[0].showGridLines = True
headers_dm = list(dm_items[0].keys())

for col_idx, h in enumerate(headers_dm, 1):
    c = ws3.cell(row=1, column=col_idx, value=h)
    c.font = font_th
    c.fill = fill_navy
    c.alignment = align_center
ws3.row_dimensions[1].height = 26

for r_idx, row in enumerate(dm_items, 2):
    for c_idx, h in enumerate(headers_dm, 1):
        val = row[h]
        cell = ws3.cell(row=r_idx, column=c_idx)
        if h in ["Precio_DMart", "Precio_Regular"]:
            cell.value = float(val) if val else 0
            cell.number_format = '"$"#,##0'
            cell.alignment = align_right
        elif h in ["Unidades_Vendidas_Total", "Ordenes_Total"]:
            cell.value = int(val) if val else 0
            cell.number_format = "#,##0"
            cell.alignment = align_right
        elif h == "Peso_Kg":
            cell.value = float(val) if val else ""
            cell.number_format = "0.00"
            cell.alignment = align_right
        else:
            cell.value = str(val or "")
            cell.alignment = align_left
    ws3.row_dimensions[r_idx].height = 18

for i in range(1, len(headers_dm) + 1):
    ws3.column_dimensions[get_column_letter(i)].width = 18
ws3.column_dimensions["C"].width = 42
ws3.freeze_panes = "A2"

# --- 5. GUARDAR EXCEL Y CSV ---
output_xlsx = Path("Benchmark_DMart_vs_SuperZoo.xlsx")
wb.save(output_xlsx)
print(f"✅ Excel Maestro guardado con éxito: {output_xlsx.resolve()}")

# Exportar CSV de Solo SuperZoo para fácil importación a Google Sheets
csv_solo_path = Path("solo_superzoo.csv")
with open(csv_solo_path, "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.writer(f)
    writer.writerow(headers_solo)
    for r in solo_sz_items:
        writer.writerow([
            r["SKU_SZ"], r["EAN"], r["Marca"], r["Producto_SZ"], r["Animal"],
            r["Categoria"], r["Subcategoria"], r["Peso_Kg"], r["Precio_SZ"],
            r["Promocion_SZ"], r["raw_sz"]["origen"], "Solo SuperZoo", r["Enlace_SZ"]
        ])
print(f"✅ CSV Exclusivos SuperZoo guardado: {csv_solo_path.resolve()}")

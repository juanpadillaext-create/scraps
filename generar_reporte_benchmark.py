import json
import csv
import re
from pathlib import Path
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

print("🚀 Generando Benchmark Completo (512 SKUs): D-Mart Quick Commerce vs. SuperZoo...")

# 1. Cargar D-Mart (512 SKUs)
with open("catalogo_dmart_pets.csv", "r", encoding="utf-8") as f:
    dm_items = list(csv.DictReader(f))

print(f"• Total SKUs D-Mart: {len(dm_items)}")

# 2. Cargar SuperZoo desde Excel y CSV
wb_comp = openpyxl.load_workbook("alimentos_arenas_competencia.xlsx", read_only=True)
ws_sz = wb_comp["SuperZoo"]
sz_items = []
for row in ws_sz.iter_rows(min_row=2, values_only=True):
    sz_items.append({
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

sz_csv_gtin = {}
sz_csv_path = Path("salida_superzoo/superzoo_20261202_135331.csv")
if sz_csv_path.exists():
    with open(sz_csv_path, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            g = r.get("gtin", "").strip().replace(".0", "").lstrip("0")
            if len(g) >= 7:
                sz_csv_gtin[g] = r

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

# Indexación de SuperZoo
sz_by_brand_weight = {}
for s in sz_items:
    b = norm_text(s["marca"])
    p = round(float(s["peso_kg"]), 2) if s["peso_kg"] else None
    if b and p:
        sz_by_brand_weight.setdefault(f"{b}_{p}", []).append(s)

# Matching de los 512 productos
report_rows = []
count_ean = 0
count_fuzzy = 0

for dm in dm_items:
    ean_clean = dm["EAN"].replace(".0", "").lstrip("0")
    dm_brand = norm_text(dm["Marca"])
    dm_peso = round(float(dm["Peso_Kg"]), 2) if dm.get("Peso_Kg") and dm["Peso_Kg"] != "" else None
    dm_tokens = get_tokens(dm["Producto"])
    dm_price = round(float(dm["Precio_DMart"])) if dm.get("Precio_DMart") else 0
    ventas = int(dm.get("Unidades_Vendidas_Total", 0))

    match_sz = None
    tipo_match = "Sin Match"

    # 1. Match Exacto por EAN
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

    # 2. Match Atributos (Marca + Peso + Similitud)
    if not match_sz and dm_brand and dm_brand != "otras marcas" and dm_peso:
        candidates = sz_by_brand_weight.get(f"{dm_brand}_{dm_peso}", [])
        best_cand, best_score = None, 0
        for cand in candidates:
            c_tokens = get_tokens(cand["producto"])
            union = len(dm_tokens | c_tokens)
            score = len(dm_tokens & c_tokens) / union if union > 0 else 0
            if score > best_score:
                best_score, best_cand = score, cand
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
        report_rows.append({
            "EAN": dm["EAN"],
            "SKU_DM": dm["SKU_DMart"],
            "Marca": dm["Marca"],
            "Producto_DM": dm["Producto"],
            "Producto_SZ": match_sz["nombre"],
            "Peso_Kg": dm["Peso_Kg"],
            "Precio_DM": dm_price,
            "Precio_SZ": match_sz["precio_actual"],
            "Diferencia": dif,
            "Gap_Pct": gap,
            "Price_Index": pi,
            "Posicion": pos,
            "Promocion_SZ": match_sz["promocion"],
            "Tipo_Match": tipo_match,
            "Ventas_Total": ventas,
            "Ultima_Venta": dm.get("Ultima_Venta", ""),
            "URL_SZ": match_sz.get("url", "")
        })
    else:
        report_rows.append({
            "EAN": dm["EAN"],
            "SKU_DM": dm["SKU_DMart"],
            "Marca": dm["Marca"],
            "Producto_DM": dm["Producto"],
            "Producto_SZ": "",
            "Peso_Kg": dm["Peso_Kg"],
            "Precio_DM": dm_price,
            "Precio_SZ": "",
            "Diferencia": "",
            "Gap_Pct": "",
            "Price_Index": "",
            "Posicion": "⚪ Solo en DMart",
            "Promocion_SZ": "",
            "Tipo_Match": "Sin Match",
            "Ventas_Total": ventas,
            "Ultima_Venta": dm.get("Ultima_Venta", ""),
            "URL_SZ": ""
        })

# Ordenar: primero los que tienen match (ordenados por ventas), luego los sin match (por ventas)
report_rows.sort(key=lambda x: (0 if x["Posicion"] != "⚪ Solo en DMart" else 1, -x["Ventas_Total"]))

total_matcheados = count_ean + count_fuzzy
print(f"• Total Matcheados: {total_matcheados} (EAN: {count_ean}, Fuzzy: {count_fuzzy})")
print(f"• Solo en DMart (Sin Match): {len(report_rows) - total_matcheados}")

# 3. Crear Libro Excel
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

font_title = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
font_sub = Font(name="Calibri", size=10, italic=True, color="FFFFFF")
font_th = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
font_bold = Font(name="Calibri", size=11, bold=True)
font_regular = Font(name="Calibri", size=10)

fill_header = PatternFill(start_color=COLOR_HEADER_BG, end_color=COLOR_HEADER_BG, fill_type="solid")
fill_sub = PatternFill(start_color=COLOR_SUBHEADER_BG, end_color=COLOR_SUBHEADER_BG, fill_type="solid")
fill_navy = PatternFill(start_color=COLOR_NAVY_BG, end_color=COLOR_NAVY_BG, fill_type="solid")
fill_card = PatternFill(start_color=COLOR_LIGHT_GRAY, end_color=COLOR_LIGHT_GRAY, fill_type="solid")

align_center = Alignment(horizontal="center", vertical="center")
align_left = Alignment(horizontal="left", vertical="center")
align_right = Alignment(horizontal="right", vertical="center")

# HOJA 1: Benchmark_Precios
ws1 = wb.active
ws1.title = "Benchmark_Precios"
ws1.views.sheetView[0].showGridLines = True

# Banner
ws1.merge_cells("A1:O1")
ws1["A1"] = "BENCHMARK INTEGRAL DE PRECIOS: D-MART QUICK COMMERCE vs. SUPERZOO"
ws1["A1"].font = font_title
ws1["A1"].fill = fill_header
ws1["A1"].alignment = align_center
ws1.row_dimensions[1].height = 36

cobertura = total_matcheados / len(report_rows) if report_rows else 0
matched_items = [r for r in report_rows if r["Posicion"] != "⚪ Solo en DMart"]
mas_barato = sum(1 for m in matched_items if "Más Barato" in m["Posicion"])
mas_caro = sum(1 for m in matched_items if "Más Caro" in m["Posicion"])
empate = sum(1 for m in matched_items if "Empate" in m["Posicion"])
avg_pi = sum(m["Price_Index"] for m in matched_items) / len(matched_items) if matched_items else 100

ws1.merge_cells("A2:O2")
ws1["A2"] = f"Catálogo Histórico Completo D-Mart: {len(report_rows)} SKUs  •  Match con SuperZoo: {total_matcheados} SKUs ({cobertura*100:.1f}%)  •  Exclusivos D-Mart: {len(report_rows) - total_matcheados} SKUs"
ws1["A2"].font = font_sub
ws1["A2"].fill = fill_sub
ws1["A2"].alignment = align_center
ws1.row_dimensions[2].height = 20

# Tarjetas KPI
cards = [
    ("A4:C4", "A5:C5", f"{total_matcheados} / {len(report_rows)} ({cobertura*100:.0f}%)", "COBERTURA DE CRUCE"),
    ("D4:F4", "D5:F5", f"{mas_barato} ({mas_barato/len(matched_items)*100:.1f}%)" if matched_items else "0", "D-MART MÁS BARATO 🟢"),
    ("G4:I4", "G5:I5", f"{mas_caro} ({mas_caro/len(matched_items)*100:.1f}%)" if matched_items else "0", "D-MART MÁS CARO 🔴"),
    ("J4:L4", "J5:L5", f"PI: {avg_pi:.1f}", "PRICE INDEX PROMEDIO (SZ=100)")
]

for val_range, lbl_range, val, lbl in cards:
    ws1.merge_cells(val_range)
    ws1.merge_cells(lbl_range)
    c_val = ws1[val_range.split(":")[0]]
    c_lbl = ws1[lbl_range.split(":")[0]]
    c_val.value = val
    c_val.font = Font(name="Calibri", size=15, bold=True, color="1F497D")
    c_val.fill = fill_card
    c_val.alignment = align_center
    c_lbl.value = lbl
    c_lbl.font = Font(name="Calibri", size=9, bold=True, color="555555")
    c_lbl.fill = fill_card
    c_lbl.alignment = align_center

ws1.row_dimensions[4].height = 25
ws1.row_dimensions[5].height = 18

# Tabla de Detalle
ws1["A7"] = f"1. MATRIZ DE PRECIOS Y DISPONIBILIDAD ({len(report_rows)} SKUs D-MART TOTALES)"
ws1["A7"].font = Font(name="Calibri", size=11, bold=True, color="1F497D")

headers_m = [
    "EAN", "SKU DMart", "Marca", "Producto D-Mart (Quick Commerce)", "Producto SuperZoo",
    "Peso (Kg)", "Precio D-Mart", "Precio SuperZoo", "Diferencia ($)", "Gap (%)",
    "Price Index", "Posición Competitiva", "Promoción SuperZoo", "Tipo Match", "Unidades Vendidas Total"
]

for col_idx, h in enumerate(headers_m, 1):
    c = ws1.cell(row=8, column=col_idx, value=h)
    c.font = font_th
    c.fill = fill_navy
    c.alignment = align_center
ws1.row_dimensions[8].height = 25

row_idx = 9
for m in report_rows:
    ws1.cell(row=row_idx, column=1, value=str(m["EAN"])).alignment = align_center
    ws1.cell(row=row_idx, column=2, value=str(m["SKU_DM"])).alignment = align_center
    ws1.cell(row=row_idx, column=3, value=m["Marca"]).alignment = align_left
    ws1.cell(row=row_idx, column=4, value=m["Producto_DM"]).alignment = align_left
    ws1.cell(row=row_idx, column=5, value=m["Producto_SZ"]).alignment = align_left
    
    c_peso = ws1.cell(row=row_idx, column=6, value=float(m["Peso_Kg"]) if m["Peso_Kg"] != "" else "")
    c_peso.number_format = "0.00"
    c_peso.alignment = align_right

    c_pdm = ws1.cell(row=row_idx, column=7, value=m["Precio_DM"])
    c_pdm.number_format = '"$"#,##0'
    c_pdm.alignment = align_right

    c_psz = ws1.cell(row=row_idx, column=8, value=m["Precio_SZ"] if m["Precio_SZ"] != "" else "")
    if m["Precio_SZ"] != "": c_psz.number_format = '"$"#,##0'
    c_psz.alignment = align_right

    c_dif = ws1.cell(row=row_idx, column=9, value=m["Diferencia"] if m["Diferencia"] != "" else "")
    if m["Diferencia"] != "": c_dif.number_format = '"$"#,##0'
    c_dif.alignment = align_right

    c_gap = ws1.cell(row=row_idx, column=10, value=m["Gap_Pct"] if m["Gap_Pct"] != "" else "")
    if m["Gap_Pct"] != "": c_gap.number_format = "0.0%"
    c_gap.alignment = align_right

    c_pi = ws1.cell(row=row_idx, column=11, value=m["Price_Index"] if m["Price_Index"] != "" else "")
    if m["Price_Index"] != "": c_pi.number_format = "0.0"
    c_pi.alignment = align_right

    c_pos = ws1.cell(row=row_idx, column=12, value=m["Posicion"])
    c_pos.alignment = align_center
    if "Más Barato" in m["Posicion"]:
        c_pos.fill = PatternFill(start_color=COLOR_VERDE_BG, end_color=COLOR_VERDE_BG, fill_type="solid")
        c_pos.font = Font(name="Calibri", size=10, bold=True, color=COLOR_VERDE_TXT)
    elif "Más Caro" in m["Posicion"]:
        c_pos.fill = PatternFill(start_color=COLOR_ROJO_BG, end_color=COLOR_ROJO_BG, fill_type="solid")
        c_pos.font = Font(name="Calibri", size=10, bold=True, color=COLOR_ROJO_TXT)
    elif "Empate" in m["Posicion"]:
        c_pos.fill = PatternFill(start_color=COLOR_AMARILLO_BG, end_color=COLOR_AMARILLO_BG, fill_type="solid")
        c_pos.font = Font(name="Calibri", size=10, bold=True, color=COLOR_AMARILLO_TXT)
    else:
        c_pos.fill = PatternFill(start_color="F2F2F2", end_color="F2F2F2", fill_type="solid")
        c_pos.font = Font(name="Calibri", size=10, color="7F7F7F")

    ws1.cell(row=row_idx, column=13, value=m["Promocion_SZ"]).alignment = align_left
    ws1.cell(row=row_idx, column=14, value=m["Tipo_Match"]).alignment = align_center
    
    c_vta = ws1.cell(row=row_idx, column=15, value=m["Ventas_Total"])
    c_vta.number_format = "#,##0"
    c_vta.alignment = align_right

    ws1.row_dimensions[row_idx].height = 20
    row_idx += 1

col_widths = [16, 12, 14, 40, 40, 10, 14, 14, 14, 10, 10, 22, 22, 16, 18]
for i, w in enumerate(col_widths, 1):
    ws1.column_dimensions[get_column_letter(i)].width = w

ws1.freeze_panes = "A9"

# HOJA 2: Catalogo_DMart_512
ws2 = wb.create_sheet("Catalogo_DMart")
ws2.views.sheetView[0].showGridLines = True
headers_dm = list(dm_items[0].keys())

for col_idx, h in enumerate(headers_dm, 1):
    c = ws2.cell(row=1, column=col_idx, value=h)
    c.font = font_th
    c.fill = fill_header
    c.alignment = align_center
ws2.row_dimensions[1].height = 26

for r_idx, row in enumerate(dm_items, 2):
    for c_idx, h in enumerate(headers_dm, 1):
        val = row[h]
        cell = ws2.cell(row=r_idx, column=c_idx)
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
    ws2.row_dimensions[r_idx].height = 18

for i in range(1, len(headers_dm) + 1):
    ws2.column_dimensions[get_column_letter(i)].width = 18
ws2.column_dimensions["C"].width = 42
ws2.freeze_panes = "A2"

output_xlsx = Path("Benchmark_DMart_vs_SuperZoo.xlsx")
wb.save(output_xlsx)
print(f"✅ Excel completo guardado con los 512 SKUs: {output_xlsx.resolve()}")

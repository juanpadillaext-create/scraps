import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
import csv
from pathlib import Path

print("🚀 Actualizando alimentos_arenas_competencia.xlsx con Benchmark_Base_SuperZoo y DMart...")

# Cargar libro original
wb = openpyxl.load_workbook("alimentos_arenas_competencia.xlsx")
print("Hojas existentes:", wb.sheetnames)

# Cargar Benchmark_DMart_vs_SuperZoo.xlsx para transferir las hojas completas
wb_bm = openpyxl.load_workbook("Benchmark_DMart_vs_SuperZoo.xlsx")

# Transferir o actualizar Benchmark_Base_SuperZoo
if "Benchmark_Base_SuperZoo" in wb.sheetnames:
    del wb["Benchmark_Base_SuperZoo"]

ws_src_bm = wb_bm["Benchmark_Base_SuperZoo"]
ws_dst_bm = wb.create_sheet("Benchmark_Base_SuperZoo", 1) # Insertar en la 2da posición (al lado de Resumen)
ws_dst_bm.views.sheetView[0].showGridLines = True

for row in ws_src_bm.iter_rows():
    for cell in row:
        new_c = ws_dst_bm.cell(row=cell.row, column=cell.column, value=cell.value)
        if cell.has_style:
            new_c.font = cell.font.copy()
            new_c.fill = cell.fill.copy()
            new_c.alignment = cell.alignment.copy()
            new_c.number_format = cell.number_format

# Transferir dimensiones de filas y columnas
for col_letter, dim in ws_src_bm.column_dimensions.items():
    ws_dst_bm.column_dimensions[col_letter].width = dim.width
for r_idx, dim in ws_src_bm.row_dimensions.items():
    ws_dst_bm.row_dimensions[r_idx].height = dim.height

for m_range in ws_src_bm.merged_cells.ranges:
    ws_dst_bm.merge_cells(str(m_range))

ws_dst_bm.freeze_panes = "A9"

# Transferir o actualizar DMart (512 SKUs)
if "DMart" in wb.sheetnames:
    del wb["DMart"]

ws_src_dm = wb_bm["Catalogo_DMart"]
ws_dst_dm = wb.create_sheet("DMart")
ws_dst_dm.views.sheetView[0].showGridLines = True

for row in ws_src_dm.iter_rows():
    for cell in row:
        new_c = ws_dst_dm.cell(row=cell.row, column=cell.column, value=cell.value)
        if cell.has_style:
            new_c.font = cell.font.copy()
            new_c.fill = cell.fill.copy()
            new_c.alignment = cell.alignment.copy()
            new_c.number_format = cell.number_format

for col_letter, dim in ws_src_dm.column_dimensions.items():
    ws_dst_dm.column_dimensions[col_letter].width = dim.width
for r_idx, dim in ws_src_dm.row_dimensions.items():
    ws_dst_dm.row_dimensions[r_idx].height = dim.height

ws_dst_dm.freeze_panes = "A2"

# Transferir o actualizar SuperZoo (Catálogo completo con variantes)
if "SuperZoo" in wb.sheetnames:
    del wb["SuperZoo"]

ws_src_sz = wb_bm["Catalogo_SuperZoo"]
ws_dst_sz = wb.create_sheet("SuperZoo", 2)
ws_dst_sz.views.sheetView[0].showGridLines = True

for row in ws_src_sz.iter_rows():
    for cell in row:
        new_c = ws_dst_sz.cell(row=cell.row, column=cell.column, value=cell.value)
        if cell.has_style:
            new_c.font = cell.font.copy()
            new_c.fill = cell.fill.copy()
            new_c.alignment = cell.alignment.copy()
            new_c.number_format = cell.number_format

for col_letter, dim in ws_src_sz.column_dimensions.items():
    ws_dst_sz.column_dimensions[col_letter].width = dim.width
for r_idx, dim in ws_src_sz.row_dimensions.items():
    ws_dst_sz.row_dimensions[r_idx].height = dim.height

ws_dst_sz.freeze_panes = "A2"

wb.save("alimentos_arenas_competencia.xlsx")
print("✅ alimentos_arenas_competencia.xlsx actualizado exitosamente!")
print("Nuevas hojas:", wb.sheetnames)

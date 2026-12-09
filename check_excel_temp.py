import openpyxl

wb = openpyxl.load_workbook("alimentos_arenas_competencia.xlsx", read_only=True)
ws = wb["SuperZoo"]
print("Total rows in SuperZoo sheet:", ws.max_row)
for r in range(1, 25):
    row_vals = [ws.cell(r, c).value for c in range(1, 15)]
    print(f"Row {r}:", row_vals)

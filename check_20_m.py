import openpyxl

wb = openpyxl.load_workbook("alimentos_arenas_competencia.xlsx", read_only=True)
ws = wb["SuperZoo"]
for r in range(2, ws.max_row + 1):
    sku = str(ws.cell(r, 1).value or "")
    if "_m" in sku:
        print(f"Row {r}: SKU={sku} | Brand={ws.cell(r, 3).value} | Name={ws.cell(r, 7).value} | Weight={ws.cell(r, 8).value} | Price={ws.cell(r, 10).value} | URL={ws.cell(r, 14).value}")

import openpyxl

wb = openpyxl.load_workbook('alimentos_arenas_competencia.xlsx', read_only=True)
ws_sz = wb['SuperZoo']

master_skus = []
for r in range(2, ws_sz.max_row + 1):
    sku = str(ws_sz.cell(row=r, column=1).value or '').strip()
    prod = str(ws_sz.cell(row=r, column=6).value or '').strip()
    peso = ws_sz.cell(row=r, column=7).value
    p_act = ws_sz.cell(row=r, column=9).value
    link = ws_sz.cell(row=r, column=14).value
    if '_m' in sku or peso is None or peso == '':
        master_skus.append((sku, prod, peso, p_act))

print(f"Total SuperZoo rows with _m or no peso: {len(master_skus)}")
for s in master_skus[:25]:
    print(s)

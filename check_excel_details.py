import openpyxl

wb = openpyxl.load_workbook("alimentos_arenas_competencia.xlsx", read_only=True)
for sname in ["SuperZoo", "Benchmark_Base_SuperZoo"]:
    if sname not in wb.sheetnames:
        continue
    ws = wb[sname]
    print(f"=== Sheet: {sname} (max_row={ws.max_row}) ===")
    acana = []
    purina_one = []
    m_skus = []
    for r in range(2, ws.max_row + 1):
        sku = str(ws.cell(r, 1).value or "")
        nombre = str(ws.cell(r, 7 if sname == 'SuperZoo' else 6).value or "")
        # print if matches
        if "_m" in sku:
            m_skus.append((sku, nombre))
        if "acana" in nombre.lower() or "acana" in str(ws.cell(r, 3).value or "").lower():
            acana.append((sku, ws.cell(r, 2).value, nombre, ws.cell(r, 8 if sname == 'SuperZoo' else 7).value, ws.cell(r, 10 if sname == 'SuperZoo' else 9).value))
        if "purina one" in nombre.lower() or "one" in str(ws.cell(r, 3).value or "").lower():
            purina_one.append((sku, nombre, ws.cell(r, 8 if sname == 'SuperZoo' else 7).value, ws.cell(r, 10 if sname == 'SuperZoo' else 9).value))
    
    print(f"  _m SKUs count: {len(m_skus)}")
    print(f"  Acana rows count: {len(acana)}")
    for a in acana[:5]:
        print("    Acana:", a)
    print(f"  Purina One rows count: {len(purina_one)}")
    for po in purina_one:
        print("    Purina One:", po)

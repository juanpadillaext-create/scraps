import openpyxl
import sqlite3
import json

conn = sqlite3.connect("salida_superzoo/superzoo.sqlite")
c = conn.cursor()
c.execute("SELECT sku, datos FROM productos")
db_items = {str(r[0]).strip(): json.loads(r[1]) for r in c.fetchall() if r[1]}

wb = openpyxl.load_workbook("alimentos_arenas_competencia.xlsx", read_only=True)
ws = wb["SuperZoo"]

excel_skus = []
for row in ws.iter_rows(min_row=2, values_only=True):
    if row[0]:
        excel_skus.append(str(row[0]).strip())

print(f"Total SuperZoo rows in Excel: {len(excel_skus)}")
in_db = [s for s in excel_skus if s in db_items]
print(f"Excel SKUs directly in DB: {len(in_db)}")
m_in_excel = [s for s in excel_skus if '_m' in s]
print(f"Master _m in Excel: {len(m_in_excel)}")
m_in_db = [s for s in m_in_excel if s in db_items]
print(f"Master _m in DB: {len(m_in_db)}")

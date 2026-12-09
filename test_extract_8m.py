from superzoo_scraper import http_get, extract_products

url = "https://www.superzoo.cl/perro/alimentos/alimentos-seco/royal-canin-cachorro-mini-puppy-alimento-para-perro/8_m.html"
page = http_get(url).decode('utf-8', 'replace')
recs = extract_products(page, url, "2026-11-26")
print(f"Number of records returned: {len(recs)}")
for r in recs:
    print("SKU:", r['sku'], "| Name:", r['nombre'], "| Price:", r['precio_clp'], "| EAN:", r['gtin'])

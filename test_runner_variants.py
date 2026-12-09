import urllib.request
from test_advanced_extract import test_extract_all_variants

urls = [
    "https://www.superzoo.cl/perro/alimentos/alimentos-seco/alimento-seco-para-perros-purina-one-cachorros-sabor-pollo-y-carne/16834_m.html",
    "https://www.superzoo.cl/gato/alimentos/alimento-seco/royal-canin-adulto-fit-alimento-para-gato/53.html",
    "https://www.superzoo.cl/perro/alimentos/alimentos-seco/royal-canin-cachorro-mini-puppy-alimento-para-perro/8_m.html"
]

for url in urls:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    page = urllib.request.urlopen(req).read().decode("utf-8", "ignore")
    res = test_extract_all_variants(page, url)
    print(f"\n=================== {url.split('/')[-1]} ===================")
    print(f"Total variants extracted: {len(res)}")
    for prod, peso, price in res:
        print(f"  [{peso}]: SKU={prod.get('id')}, EAN={prod.get('ean')}, Price={price}, Avail={prod.get('available')}")

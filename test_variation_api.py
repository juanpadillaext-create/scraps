import urllib.request
import ssl
import json

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

url = "https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?dwvar_8546__m_ML_Peso=7%20KG&pid=8546_m&quantity=1"
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)', 'X-Requested-With': 'XMLHttpRequest'})

try:
    with urllib.request.urlopen(req, context=ctx, timeout=15) as resp:
        content = resp.read().decode('utf-8')
        print(f"Variation response length: {len(content)}")
        try:
            data = json.loads(content)
            print("Response is JSON! Keys:", list(data.keys()))
            prod = data.get('product', {})
            print("Product keys:", list(prod.keys()))
            print("Product ID (SKU):", prod.get('id'))
            print("Product Name:", prod.get('productName'))
            print("Price:", prod.get('price'))
            print("EAN/GTIN/UPC:", prod.get('gtin'), prod.get('upc'), prod.get('ean'))
        except Exception as e:
            print("Not direct JSON or parse error:", e)
            print(content[:500])
except Exception as e:
    print("Fetch error:", e)

import urllib.request
import ssl
import json

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

skus = ['5586_m', '1759_m']
for sku in skus:
    url = f"https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid={sku}"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=10) as r:
            data = json.loads(r.read())
        p = data.get('product', {})
        attrs = p.get('variationAttributes', [])
        print(f"=== MASTER {sku}: {p.get('productName')} ===")
        if attrs:
            for val in attrs[0].get('values', []):
                var_url = val['url']
                req2 = urllib.request.Request(var_url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req2, context=ctx, timeout=10) as r2:
                    d2 = json.loads(r2.read())
                    p2 = d2.get('product', {})
                    print(f"  -> Variant {val['displayValue']}: SKU={p2.get('id')}, EAN={p2.get('ean')}, Price={p2.get('price', {}).get('sales', {}).get('value')}, Weight={p2.get('productWeight')}")
    except Exception as e:
        print(f"Error {sku}: {e}")

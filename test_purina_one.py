import urllib.request
import json

urls = [
    "https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid=16832_m",
    "https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid=16834_m",
    "https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid=16837_m",
    "https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid=16841_m",
]

for url in urls:
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'X-Requested-With': 'XMLHttpRequest'})
    with urllib.request.urlopen(req) as resp:
        d = json.loads(resp.read().decode('utf-8'))
        p = d.get('product', {})
        print(f"\nPID: {p.get('id')} | Name: {p.get('productName')}")
        attrs = p.get('variationAttributes', [])
        for attr in attrs:
            for val in attr.get('values', []):
                req2 = urllib.request.Request(val.get('url'), headers={'User-Agent': 'Mozilla/5.0', 'X-Requested-With': 'XMLHttpRequest'})
                with urllib.request.urlopen(req2) as resp2:
                    d2 = json.loads(resp2.read().decode('utf-8'))
                    p2 = d2.get('product', {})
                    price = p2.get('price', {})
                    print(f"  -> {val.get('displayValue')}: SKU={p2.get('id')} | EAN={p2.get('ean')} | Price={price.get('sales', {}).get('value')} | W={p2.get('productWeight')}")

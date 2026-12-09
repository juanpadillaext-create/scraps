import urllib.request
import json

pids = ['6875_m', '2435_m', '2433_m']
for pid in pids:
    url = f"https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid={pid}"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'X-Requested-With': 'XMLHttpRequest'})
    with urllib.request.urlopen(req) as resp:
        d = json.loads(resp.read().decode('utf-8'))
        p = d.get('product', {})
        print(f"\nPID: {pid} | Name: {p.get('productName')}")
        attrs = p.get('variationAttributes', [])
        for attr in attrs:
            for val in attr.get('values', []):
                print(f"  Attr val: {val.get('displayValue')} | url: {val.get('url')}")
                # Fetch variant url
                req2 = urllib.request.Request(val.get('url'), headers={'User-Agent': 'Mozilla/5.0', 'X-Requested-With': 'XMLHttpRequest'})
                with urllib.request.urlopen(req2) as resp2:
                    d2 = json.loads(resp2.read().decode('utf-8'))
                    p2 = d2.get('product', {})
                    price = p2.get('price', {})
                    print(f"    -> ID: {p2.get('id')} | EAN: {p2.get('ean')} | Sales: {price.get('sales')} | Type: {price.get('type')} | W: {p2.get('productWeight')}")

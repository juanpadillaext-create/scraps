import urllib.request
import json

url = "https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid=16834_m"
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'X-Requested-With': 'XMLHttpRequest'})
with urllib.request.urlopen(req) as resp:
    d = json.loads(resp.read().decode('utf-8'))
    p = d.get('product', {})
    print("Product ID:", p.get('id'), "| Name:", p.get('productName'))
    attrs = p.get('variationAttributes', [])
    for attr in attrs:
        print("Attribute:", attr.get('id'), attr.get('displayName'))
        for val in attr.get('values', []):
            print("  Val:", val)

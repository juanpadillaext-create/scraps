import urllib.request
import urllib.parse
import json

url = "https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?dwvar_16834__m_ML_Peso=6%20KG&pid=16834_m&quantity=1"
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'X-Requested-With': 'XMLHttpRequest'})
with urllib.request.urlopen(req) as resp:
    d = json.loads(resp.read().decode('utf-8'))
    p = d.get('product', {})
    print("6 KG Out of Stock Product ID:", p.get('id'))
    print("6 KG EAN:", p.get('ean'))
    print("6 KG Price:", p.get('price'))
    print("6 KG Available:", p.get('available'))

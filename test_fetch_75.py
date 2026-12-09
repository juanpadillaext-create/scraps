import urllib.request
import json

var_url = 'https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?dwvar_47__m_Variation-ML_Peso=7%2C5%20KG&pid=47_m&quantity=1'
req = urllib.request.Request(var_url, headers={'User-Agent': 'Mozilla/5.0', 'X-Requested-With': 'XMLHttpRequest'})
with urllib.request.urlopen(req) as resp:
    v_json = json.loads(resp.read().decode('utf-8'))
    p = v_json.get('product', {})
    print("Product id:", p.get('id'))
    print("Product name:", p.get('productName'))
    print("Product ean:", p.get('ean'))
    print("Product price sales:", p.get('price', {}).get('sales'))
    print("Product weight:", p.get('productWeight'))

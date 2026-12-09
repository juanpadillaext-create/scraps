import urllib.request
import urllib.parse
import json
import re

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Accept': 'application/json',
    'X-Requested-With': 'XMLHttpRequest'
}

test_urls = [
    'https://www.superzoo.cl/gato/alimentos/alimento-seco/taste-of-the-wild-low-land-creek/6471.html',
    'https://www.superzoo.cl/perro/alimentos/alimento-natural/bravery-lamb-adult-large-medium-breeds-alimento-para-perro/8656.html',
    'https://www.superzoo.cl/perro/alimentos/alimento-natural/acana-heritage-free-run-poultry-alimento-para-perro/2054.html',
    'https://www.superzoo.cl/gato/alimentos/alimento-seco/royal-canin-adulto-fit-alimento-para-gato/47_m.html',
    'https://www.superzoo.cl/perro/alimentos/alimentos-seco/alimento-seco-para-perros-purina-one-cachorros-sabor-pollo-y-carne/16834_m.html'
]

def resolve_product(url):
    m = re.search(r'/([^/]+)\.html$', url)
    if not m: return []
    pid = m.group(1)
    
    init_url = f"https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid={pid}"
    req = urllib.request.Request(init_url, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as r:
        data = json.loads(r.read().decode('utf-8'))
        
    p = data.get('product', {})
    attrs = p.get('variationAttributes', [])
    
    if not attrs:
        # Simple product
        p_sales = p.get('price', {}).get('sales', {}).get('value') or 0
        return [{
            'sku': p.get('id', pid),
            'gtin': p.get('ean', ''),
            'name': p.get('productName'),
            'weight': p.get('productWeight'),
            'price': p_sales,
            'available': p.get('available', True)
        }]
        
    variants = []
    # For products with variationAttributes
    for attr in attrs:
        attr_id = attr.get('id')
        for val in attr.get('values', []):
            val_url = val.get('url')
            val_disp = val.get('displayValue') or val.get('value')
            if not val_url and val.get('value'):
                param_key = f"dwvar_{pid.replace('_', '__')}_{attr_id}"
                val_url = f"https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?{param_key}={urllib.parse.quote(val['value'])}&pid={pid}&quantity=1"
                
            try:
                r_val = urllib.request.Request(val_url, headers=headers)
                with urllib.request.urlopen(r_val, timeout=10) as r2:
                    d_val = json.loads(r2.read().decode('utf-8'))
                vp = d_val.get('product', {})
                if vp and vp.get('id'):
                    v_sales = vp.get('price', {}).get('sales', {}).get('value')
                    variants.append({
                        'sku': vp.get('id'),
                        'gtin': vp.get('ean', ''),
                        'name': vp.get('productName'),
                        'weight_disp': val_disp,
                        'weight': vp.get('productWeight'),
                        'price': v_sales,
                        'available': vp.get('available', True)
                    })
            except Exception as e:
                print(f"  Error fetching val {val_disp}: {e}")
                
    return variants

for u in test_urls:
    print(f"\nProcessing {u.split('/')[-1]}:")
    res = resolve_product(u)
    for item in res:
        print(f"  -> SKU: {item.get('sku')} | EAN: {item.get('gtin')} | Weight: {item.get('weight_disp', item.get('weight'))} ({item.get('weight')} kg) | Price: ${item.get('price')} | Avail: {item.get('available')} | {item.get('name')}")

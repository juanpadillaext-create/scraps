import urllib.request
import re
import html
import json

test_urls = [
    'https://www.superzoo.cl/gato/alimentos/alimento-seco/royal-canin-adulto-fit-alimento-para-gato/53.html',
    'https://www.superzoo.cl/perro/alimentos/alimentos-seco/royal-canin-cachorro-mini-puppy-alimento-para-perro/8_m.html',
    'https://www.superzoo.cl/perro/alimentos/alimento-natural/bravery-herring-senior-small-breeds/8546_m.html',
]

def fetch_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'X-Requested-With': 'XMLHttpRequest'})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode('utf-8'))

for url in test_urls:
    print(f"\n=================== TESTING {url.split('/')[-1]} ===================")
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    page = urllib.request.urlopen(req).read().decode('utf-8', 'ignore')
    
    # Try finding any Product-Variation URL in the page
    var_match = re.search(r'["\'](https?://[^"\']*Product-Variation[^"\']*)["\']', page)
    if not var_match:
        # Check relative
        var_match = re.search(r'["\'](/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation[^"\']*)["\']', page)
        if var_match:
            init_url = "https://www.superzoo.cl" + html.unescape(var_match.group(1))
        else:
            sku_m = re.search(r'/([^/]+)\.html$', url)
            init_url = f"https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid={sku_m.group(1)}"
    else:
        init_url = html.unescape(var_match.group(1))
        
    print("Initial Variation URL:", init_url)
    try:
        data = fetch_json(init_url)
        prod = data.get('product', {})
        var_attrs = prod.get('variationAttributes', [])
        print(f"Variation Attributes count: {len(var_attrs)}")
        for attr in var_attrs:
            print(f"Attribute: {attr.get('displayName')} ({attr.get('id')})")
            for val in attr.get('values', []):
                val_url = val.get('url')
                val_disp = val.get('displayValue')
                if val_url:
                    v_data = fetch_json(val_url)
                    vp = v_data.get('product', {})
                    v_sales = vp.get('price', {}).get('sales', {})
                    print(f"   -> [{val_disp}]: SKU={vp.get('id')}, Price={v_sales.get('value')}, EAN={vp.get('ean')}, W={vp.get('productWeight')}")
    except Exception as e:
        print("Error:", e)

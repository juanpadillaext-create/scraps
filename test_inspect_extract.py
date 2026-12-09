from superzoo_scraper import http_get
import re
import html
import urllib.request
import json

url = "https://www.superzoo.cl/gato/alimentos/alimento-seco/royal-canin-adulto-fit-alimento-para-gato/53.html"
page = http_get(url).decode('utf-8', 'replace')
var_options = re.findall(r'<option[^>]*value="([^"]*Product-Variation[^"]*)"[^>]*data-attr-value="([^"]+)"', page, re.I)
for var_url, peso_val in var_options:
    var_url = html.unescape(var_url).strip()
    req = urllib.request.Request(var_url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json", "X-Requested-With": "XMLHttpRequest"})
    with urllib.request.urlopen(req) as r:
        v_json = json.loads(r.read().decode('utf-8'))
    vp = v_json.get('product', {})
    
    # If vp is master / unselected range (price is None or type == 'range'), resolve true variant from variationAttributes
    if not vp.get('price', {}).get('sales') or vp.get('price', {}).get('type') == 'range':
        for attr in vp.get('variationAttributes', []):
            for val in attr.get('values', []):
                if val.get('displayValue', '').strip().lower() == peso_val.strip().lower() and val.get('url'):
                    true_url = val.get('url')
                    req2 = urllib.request.Request(true_url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json", "X-Requested-With": "XMLHttpRequest"})
                    with urllib.request.urlopen(req2) as r2:
                        vp = json.loads(r2.read().decode('utf-8')).get('product', {})
                    break

    print("peso_val:", peso_val, "SKU:", vp.get('id'), "Price:", vp.get('price', {}).get('sales'), "EAN:", vp.get('ean'))

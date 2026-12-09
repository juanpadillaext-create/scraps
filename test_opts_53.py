import urllib.request
import re
import html
import json

url = 'https://www.superzoo.cl/gato/alimentos/alimento-seco/royal-canin-adulto-fit-alimento-para-gato/53.html'
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
page = urllib.request.urlopen(req).read().decode('utf-8', 'ignore')
opts = re.findall(r'<option[^>]*value="([^"]*Product-Variation[^"]*)"[^>]*data-attr-value="([^"]+)"', page, re.I)
for o in opts:
    if '7' in o[1]:
        var_url = html.unescape(o[0])
        print("URL for 7,5 KG:", var_url)
        req2 = urllib.request.Request(var_url, headers={'User-Agent': 'Mozilla/5.0', 'X-Requested-With': 'XMLHttpRequest'})
        with urllib.request.urlopen(req2) as resp:
            v_json = json.loads(resp.read().decode('utf-8'))
            print("Keys:", v_json.keys())
            p = v_json.get('product', {})
            print("Product id:", p.get('id'))
            print("Product price:", p.get('price'))
            print("Product renderedPrice:", p.get('renderedPrice'))
            print("Product variationAttributes:", p.get('variationAttributes'))

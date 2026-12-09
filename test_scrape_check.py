import urllib.request
import re

url = 'https://www.superzoo.cl/perro/alimentos/alimentos-seco/royal-canin-cachorro-mini-puppy-alimento-para-perro/8_m.html'
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
try:
    with urllib.request.urlopen(req, timeout=15) as resp:
        html = resp.read().decode('utf-8', 'ignore')
        
    opts1 = re.findall(r'<option[^>]*value="([^"]*Product-Variation[^"]*)"[^>]*data-attr-value="([^"]+)"', html, re.I)
    opts2 = re.findall(r'<input[^>]*value="([^"]*Product-Variation[^"]*)"[^>]*data-attr-value="([^"]+)"', html, re.I)
    print("opts1:", len(opts1), opts1)
    print("opts2:", len(opts2), opts2)
    any_var = re.findall(r'Product-Variation[^\s"\'<>]*', html)
    print("any_var:", len(set(any_var)), list(set(any_var))[:5])
    
    # Check what HTML tags contain Product-Variation
    for m in re.finditer(r'<[^>]*Product-Variation[^>]*>', html):
        print("TAG:", m.group(0)[:150])
except Exception as e:
    print("Error:", e)

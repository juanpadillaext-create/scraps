import urllib.request
import re

url = "https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Search-UpdateGrid?cgid=alimentos-gato&start=0&sz=12"
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
try:
    with urllib.request.urlopen(req, timeout=15) as resp:
        html = resp.read().decode('utf-8', 'ignore')
        
    pids = re.findall(r'<div class="product" data-pid="([^"]+)"', html)
    print("Found PIDs in Search-UpdateGrid:", pids)
    
    # Check if cards have swatch or multiple weights / prices
    cards = html.split('<div class="product" data-pid="')[1:]
    for c in cards[:4]:
        pid = c.split('"')[0]
        title_m = re.search(r'<h2[^>]*>([\s\S]*?)</h2>', c)
        title = title_m.group(1).strip() if title_m else ""
        price_sales = re.findall(r'class="sales"[\s\S]*?class="value"[^>]*content="(\d+)"', c)
        swatches = re.findall(r'data-attr-value="([^"]+)"', c)
        range_m = re.search(r'class="price"[\s\S]*?class="range"', c)
        print(f"PID: {pid} | Title: {title[:40]} | Range: {bool(range_m)} | Sales prices: {price_sales} | Swatches: {swatches}")
except Exception as e:
    print("Error:", e)

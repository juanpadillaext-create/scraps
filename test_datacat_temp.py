import urllib.request, re

url = 'https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Search-UpdateGrid?cgid=alimentos-perro&start=0&sz=48'
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
with urllib.request.urlopen(req) as resp:
    html = resp.read().decode('utf-8')
    tarjetas = html.split('<div class="product" data-pid="')[1:]
    for t in tarjetas[:5]:
        pid = t.split('"')[0]
        catMatch = re.search(r'data-cat="([^"]+)"', t)
        titleMatch = re.search(r'<h2[^>]*>([\s\S]*?)</h2>', t)
        title = re.sub(r'<[^>]+>', '', titleMatch.group(1)).strip() if titleMatch else ""
        cat = catMatch.group(1) if catMatch else ""
        print(f"PID: {pid} | data-cat: '{cat}' | Title: '{title}'")

import urllib.request, re

url = 'https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Search-UpdateGrid?cgid=alimentos-gato&start=336&sz=48'
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
with urllib.request.urlopen(req) as resp:
    html = resp.read().decode('utf-8')
    tarjetas = html.split('<div class="product" data-pid="')[1:]
    for t in tarjetas:
        pid = t.split('"')[0]
        if '5586' in pid or '9513' in pid:
            print("--- PID:", pid)
            catMatch = re.search(r'data-cat="([^"]+)"', t)
            titleMatch = re.search(r'<h2[^>]*>([\s\S]*?)</h2>', t)
            brandMatch = re.search(r'class="product-brand[^"]*">([^<]+)</span>', t)
            priceMatch = re.search(r'class="sales"[\s\S]*?class="value"[^>]*content="(\d+)"', t)
            print("  catMatch:", catMatch.group(1) if catMatch else None)
            print("  titleMatch:", titleMatch.group(1) if titleMatch else None)
            print("  brandMatch:", brandMatch.group(1) if brandMatch else None)
            print("  priceMatch:", priceMatch.group(1) if priceMatch else None)
            print("  RAW HTML snippet:\n", t[:400])

import urllib.request
import re

categories = [
    'alimentos-perro',
    'alimentos-gato',
    'arena-para-gato',
    'alimentos-seco',
    'alimentos-humedos',
    'alimento-seco',
]

for cat in categories:
    url = f"https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Search-UpdateGrid?cgid={cat}&start=0&sz=1"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req) as resp:
            content = resp.read().decode('utf-8')
            m = re.search(r'data-result-count="(\d+)"', content)
            if not m:
                m = re.search(r'(\d+)\s*Resultados', content, re.I)
            if not m:
                m = re.search(r'class="result-count"[^>]*>[\s\n]*(\d+)', content)
            print(f"{cat}: {m.group(1) if m else 'N/A'}")
    except Exception as e:
        print(f"{cat}: error {e}")

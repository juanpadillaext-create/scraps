import urllib.request
import re

for start in range(0, 480, 48):
    url = f'https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Search-UpdateGrid?cgid=alimentos-gato&start={start}&sz=48'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req) as resp:
            html = resp.read().decode('utf-8')
            pids = re.findall(r'<div class="product" data-pid="([^"]+)"', html)
            for p in pids:
                if '5586' in p or '9513' in p or '9512' in p:
                    print(f"Start {start} -> MATCH PID: {p}")
    except Exception as e:
        print("Error at start", start, e)
        break

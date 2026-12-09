import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter

req = urllib.request.Request('https://www.superzoo.cl/sitemap_0.xml', headers={'User-Agent': 'Mozilla/5.0'})
with urllib.request.urlopen(req) as resp:
    root = ET.fromstring(resp.read())
ns = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
urls = [u.findtext('s:loc', default='', namespaces=ns).strip() for u in root.findall('s:url', ns)]

cats = Counter()
for u in urls:
    p = u.replace('https://www.superzoo.cl/', '').split('/')
    if len(p) >= 3:
        cats[f"{p[0]}/{p[1]}/{p[2]}"] += 1
    elif len(p) >= 2:
        cats[f"{p[0]}/{p[1]}"] += 1
    else:
        cats[p[0]] += 1

for c, count in cats.most_common(50):
    print(f"{c:50s} : {count}")

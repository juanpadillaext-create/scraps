import urllib.request
import xml.etree.ElementTree as ET
import re

req = urllib.request.Request('https://www.superzoo.cl/sitemap_0.xml', headers={'User-Agent': 'Mozilla/5.0'})
root = ET.fromstring(urllib.request.urlopen(req).read())
ns = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
urls = [u.findtext('s:loc', default='', namespaces=ns).strip() for u in root.findall('s:url', ns)]

candidate_urls = []
for u in urls:
    path = u.replace('https://www.superzoo.cl/', '')
    # Check if dog/cat food, snack, or cat litter
    is_food = any(k in path for k in [
        'perro/alimentos/',
        'gato/alimentos/',
        'gato/arena-y-accesorios/arena-para-gato',
        'gato/arena-y-accesorios/accesorios-para-arena',
        'promociones/dias-sin-iva/'
    ])
    if is_food and u.endswith('.html'):
        candidate_urls.append(u)

print(f"Total candidate URLs to scrape: {len(candidate_urls)}")
for sample in candidate_urls[:10]:
    print(" ", sample)

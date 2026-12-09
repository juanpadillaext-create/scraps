from superzoo_scraper import sitemap_entries
from urllib.parse import urlparse
import re

pat_alimentos = re.compile(r"^(perro|gato)/alimentos/|^(gato|perro)/arena-y-accesorios/arena-para-gato", re.I)

total = 0
with_m = 0
urls_with_m = []
all_alimentos_urls = []

for loc, lm in sitemap_entries():
    p = urlparse(loc).path.strip("/")
    if pat_alimentos.search(p):
        total += 1
        all_alimentos_urls.append((loc, lm))
        if "_m" in loc:
            with_m += 1
            urls_with_m.append((loc, lm))

print(f"Total Alimentos & Arenas URLs: {total}")
print(f"URLs with '_m': {with_m}")

from superzoo_scraper import sitemap_entries, categoria_de
import re

total_entries = 0
cat_entries = []
masters = []

for loc, lm in sitemap_entries():
    total_entries += 1
    path, ok = categoria_de(loc)
    if ok:
        cat_entries.append((loc, lm))
        if "_m" in loc:
            masters.append((loc, lm))

print(f"Total sitemap entries: {total_entries}")
print(f"Entries matching INCLUDE regex in superzoo_scraper: {len(cat_entries)}")
print(f"Entries with _m in URL: {len(masters)}")

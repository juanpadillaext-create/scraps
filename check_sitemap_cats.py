from superzoo_scraper import sitemap_entries
from urllib.parse import urlparse
from collections import Counter

counts = Counter()
samples = {}

for loc, lm in sitemap_entries():
    p = urlparse(loc).path.strip("/").split("/")
    if len(p) >= 3:
        cat_key = f"{p[0]}/{p[1]}/{p[2]}"
    elif len(p) == 2:
        cat_key = f"{p[0]}/{p[1]}"
    else:
        cat_key = p[0] if p else "root"
    counts[cat_key] += 1
    if cat_key not in samples:
        samples[cat_key] = loc

print("Top category paths in sitemap:")
for k, count in counts.most_common(30):
    print(f"  {k}: {count} URLs (e.g. {samples[k]})")

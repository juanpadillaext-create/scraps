import urllib.request
import ssl
import re

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

url = 'https://www.superzoo.cl/perro/alimentos/alimento-natural/bravery-herring-senior-small-breeds/8546_m.html'
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})

with urllib.request.urlopen(req, context=ctx, timeout=15) as resp:
    html = resp.read().decode('utf-8', errors='ignore')

# Search for variations, attributes, buttons, swatch, select, radio, etc.
# In Demandware / Salesforce, there is usually an attribute like 'size', 'talla', 'peso', or variation-value
matches = re.findall(r'<div[^>]*class=["\'][^"\']*attribute[^"\']*["\'][^>]*>([\s\S]*?)</div>\s*</div>', html)
print(f"Attribute blocks: {len(matches)}")
for m in matches:
    print("ATTRIBUTE BLOCK:", m[:400])

# Look for data-attr-value or variation-value
vals = re.findall(r'data-attr-value=["\']([^"\']+)["\']', html)
print("data-attr-value found:", set(vals))

# Search for any json inside script tags
scripts = re.findall(r'<script[^>]*>([\s\S]*?)</script>', html)
for s in scripts:
    if 'variation' in s.lower() or 'pricing' in s.lower() or 'product' in s.lower() and '61990' in s:
        print("FOUND SCRIPT WITH 61990:")
        print(s[:500])

# Let's search specifically around '61990' and '26990'
for pos in [html.find('61990'), html.find('61.990')]:
    if pos != -1:
        print("--- CONTEXT AROUND 61990 ---")
        print(html[max(0, pos-300):min(len(html), pos+300)])

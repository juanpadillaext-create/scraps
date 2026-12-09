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

# Extract select ML_Peso
m = re.search(r'<select[^>]*select-ML_Peso[^>]*>([\s\S]*?)</select>', html)
if m:
    print("SELECT ML_PESO OPTIONS:")
    print(m.group(1))

# Also search for swatch or buttons for ML_Peso
m_swatch = re.search(r'data-attr="ML_Peso"[\s\S]*?</div>\s*</div>', html)
if m_swatch:
    print("SWATCH ML_PESO:")
    print(m_swatch.group(0)[:1500])

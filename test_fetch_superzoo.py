import urllib.request
import ssl
import json
import re

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

url = 'https://www.superzoo.cl/perro/alimentos/alimento-natural/bravery-herring-senior-small-breeds/8546_m.html'
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})

try:
    with urllib.request.urlopen(req, context=ctx, timeout=15) as resp:
        html = resp.read().decode('utf-8', errors='ignore')
        print(f"HTML Length: {len(html)}")
        
        # Look for skuJson or product data in HTML
        matches = re.findall(r'window\.dataLayer\s*=\s*\[(.*?)\];', html, re.DOTALL)
        if matches:
            print("Found dataLayer")
            
        # Look for JSON-LD
        for m in re.finditer(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.DOTALL):
            content = m.group(1).strip()
            try:
                data = json.loads(content)
                print("JSON-LD type:", data.get('@type'))
                if data.get('@type') == 'Product' or 'offers' in data:
                    print(json.dumps(data, indent=2)[:600])
            except:
                pass
                
        # Look for variant prices / weights
        # often VTEX or Salesforce Commerce Cloud or Shopify
        skus = re.findall(r'"sku"\s*:\s*["\']?(\d+)', html)
        print("SKUs found:", set(skus))

        # Check for price and weights in HTML text
        lines = [line.strip() for line in html.splitlines() if any(w in line.lower() for w in ['61.990', '61990', '29.990', '29990', '26.990', '26990', ' 2 kg', ' 7 kg', 'variedad', 'variacion'])]
        print(f"Interesting lines count: {len(lines)}")
        for l in lines[:10]:
            print("  ", l[:120])
except Exception as e:
    print("Fetch error:", e)

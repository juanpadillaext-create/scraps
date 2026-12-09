import urllib.request
import urllib.parse
import json
import re
import html
from datetime import datetime, timezone

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
BASE = "https://www.superzoo.cl"
TIMEOUT = 15

def limpiar_nombre_producto(nombre: str, peso_str: str = "") -> str:
    if not nombre:
        return ""
    t = html.unescape(nombre)
    t = t.replace("\xa0", " ").replace("\u200b", " ").replace("\ufeff", "")
    t = re.sub(r"[®™©¡!¿?*#~•|]", " ", t)
    t = re.sub(r'[""«»“”]', '"', t)
    t = re.sub(r"[''‘’´`]", "'", t)
    t = re.sub(r"[–—]", "-", t)
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s*-\s*$", "", t).strip()

    if peso_str:
        p_clean = peso_str.strip().lower().replace(",", ".")
        patron_p = re.escape(p_clean).replace(r"\.", r"[.,]")
        patron_p_compacto = patron_p.replace(r"\ ", r"\s*")
        if not re.search(r"\b" + patron_p_compacto + r"\b", t.lower().replace(",", ".")):
            p_fmt = p_clean.replace("kgs", "kg").replace("kilos", "kg").replace("kilo", "kg")
            p_fmt = re.sub(r"(\d+(?:\.\d+)?)\s*kg", r"\1 kg", p_fmt)
            p_fmt = re.sub(r"(\d+)\s*g", r"\1 g", p_fmt)
            t = f"{t} {p_fmt}"

    t = re.sub(r"\s+", " ", t).strip()
    return t

def test_extract_all_variants(page: str, url: str):
    # JSON-LD
    d = {}
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        try:
            parsed = json.loads(block)
            if isinstance(parsed, dict) and parsed.get("@type") == "Product":
                d = parsed
                break
        except:
            continue
            
    base_sku = str(d.get("sku", "")).strip()
    base_nombre = d.get("name", "").strip()
    offers = d.get("offers") or {}
    if isinstance(offers, list):
        offers = offers[0] if offers else {}

    # Find var options
    var_options = []
    # 1. Option tag
    for m in re.finditer(r'<option[^>]*value="([^"]*Product-Variation[^"]*)"[^>]*data-attr-value="([^"]+)"', page, re.I):
        var_options.append((m.group(1), m.group(2)))
    for m in re.finditer(r'<option[^>]*data-attr-value="([^"]+)"[^>]*value="([^"]*Product-Variation[^"]*)"', page, re.I):
        var_options.append((m.group(2), m.group(1)))
    # 2. Input tag
    for m in re.finditer(r'<input[^>]*value="([^"]*Product-Variation[^"]*)"[^>]*data-attr-value="([^"]+)"', page, re.I):
        var_options.append((m.group(1), m.group(2)))
    for m in re.finditer(r'<input[^>]*data-attr-value="([^"]+)"[^>]*value="([^"]*Product-Variation[^"]*)"', page, re.I):
        var_options.append((m.group(2), m.group(1)))

    # Deduplicate while preserving order
    seen_urls = set()
    unique_options = []
    for v_url, p_val in var_options:
        v_url_clean = html.unescape(v_url).strip()
        if v_url_clean not in seen_urls:
            seen_urls.add(v_url_clean)
            unique_options.append((v_url_clean, html.unescape(p_val).strip()))
    var_options = unique_options

    # If no var_options but product might have variations
    m_sku = re.search(r'/([^/]+)\.html$', url)
    url_sku = m_sku.group(1) if m_sku else base_sku
    
    if not var_options and ('_m' in url_sku or 'Product-Variation' in page):
        master_pid = url_sku
        m_pid = re.search(r'Product-Variation\?pid=([^"&]+)', page)
        if m_pid:
            master_pid = m_pid.group(1)
        init_api = f"{BASE}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid={master_pid}"
        try:
            req = urllib.request.Request(init_api, headers={"User-Agent": USER_AGENT, "Accept": "application/json", "X-Requested-With": "XMLHttpRequest"})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            prod = data.get("product", {})
            for attr in prod.get("variationAttributes", []):
                attr_id = attr.get("id")
                for val in attr.get("values", []):
                    disp = val.get("displayValue")
                    v_link = val.get("url")
                    if not v_link and val.get("value"):
                        v_link = f"{BASE}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?dwvar_{master_pid}_{attr_id}={urllib.parse.quote(val['value'])}&pid={master_pid}&quantity=1"
                    if v_link and disp:
                        var_options.append((v_link, disp))
        except Exception as e:
            pass

    variantes_raw = []
    precios_familia = []
    for var_url, peso_val in var_options:
        if not var_url.startswith("http"):
            var_url = BASE + var_url
        try:
            req = urllib.request.Request(var_url, headers={"User-Agent": USER_AGENT, "Accept": "application/json", "X-Requested-With": "XMLHttpRequest"})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                v_json = json.loads(r.read().decode("utf-8", "replace"))
            v_prod = v_json.get("product", {})
            
            # Check if this response returned the unselected/range master instead of the child variant
            if not v_prod.get("price", {}).get("sales") or v_prod.get("price", {}).get("type") == "range":
                # Look for the true child URL in variationAttributes
                true_found = False
                for attr in v_prod.get("variationAttributes", []):
                    attr_id = attr.get("id")
                    for val in attr.get("values", []):
                        if val.get("displayValue", "").strip().lower() == peso_val.strip().lower():
                            c_url = val.get("url")
                            if not c_url and val.get("value"):
                                c_url = f"{BASE}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?dwvar_{v_prod.get('id')}_{attr_id}={urllib.parse.quote(val['value'])}&pid={v_prod.get('id')}&quantity=1"
                            if c_url:
                                if not c_url.startswith("http"):
                                    c_url = BASE + c_url
                                req2 = urllib.request.Request(c_url, headers={"User-Agent": USER_AGENT, "Accept": "application/json", "X-Requested-With": "XMLHttpRequest"})
                                with urllib.request.urlopen(req2, timeout=TIMEOUT) as r2:
                                    v_json2 = json.loads(r2.read().decode("utf-8", "replace"))
                                v_child = v_json2.get("product", {})
                                if v_child and v_child.get("id"):
                                    v_prod = v_child
                                    true_found = True
                            break
                    if true_found:
                        break

            if v_prod and v_prod.get("id"):
                v_p_val = v_prod.get("price", {}).get("sales", {}).get("value")
                if not v_p_val and v_prod.get("price", {}).get("type") == "range":
                    # Fallback for range
                    v_p_val = v_prod.get("price", {}).get("min", {}).get("sales", {}).get("value")
                if not v_p_val:
                    v_p_val = offers.get("price") or 0
                if v_p_val:
                    precios_familia.append(int(v_p_val))
                variantes_raw.append((v_prod, peso_val, v_p_val))
        except Exception as e:
            pass

    return variantes_raw

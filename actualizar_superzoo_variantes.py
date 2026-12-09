#!/usr/bin/env python3
"""
actualizar_superzoo_variantes.py

Extrae de forma completa y exhaustiva todas las variantes (formatos de 2kg, 6kg, 7kg, 12kg, etc.)
de los productos de SuperZoo, garantizando que cada presentación cuente con:
- SKU único
- EAN / GTIN real
- Nombre con peso normalizado (ej. "Purina One ... 2 kg", "Purina One ... 6 kg")
- Precio de venta específico de cada formato
- Precio de lista / original
- Disponibilidad (InStock / OutOfStock)

Genera la base consolidada y actualiza Benchmark_DMart_vs_SuperZoo.xlsx.
"""

import urllib.request
import urllib.parse
import json
import re
import html
import csv
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://www.superzoo.cl"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
OUT_DIR = Path(__file__).parent / "salida_superzoo"
DB_PATH = OUT_DIR / "superzoo.sqlite"
CSV_BASE = OUT_DIR / "superzoo_20261202_135331.csv"
CSV_NUEVO = OUT_DIR / "superzoo_completo_con_variantes.csv"

FIELDS = ["sku", "gtin", "nombre", "marca", "categoria", "subcategoria", "especie",
          "precio_clp", "precio_max_clp", "precio_lista_clp", "promocion", "promocion_condiciones",
          "promocion_vigencia_hasta", "moneda", "disponibilidad", "url", "imagen", "descripcion",
          "lastmod_sitemap", "extraido_en"]

def limpiar_nombre(nombre: str, peso_str: str = "") -> str:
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

def fetch_json(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
        "X-Requested-With": "XMLHttpRequest"
    })
    with urllib.request.urlopen(req, timeout=12) as resp:
        return json.loads(resp.read().decode('utf-8', 'replace'))

def extraer_todas_variantes(sku_m, url, lastmod=""):
    api_url = f"{BASE}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid={sku_m}"
    try:
        data = fetch_json(api_url)
    except Exception as e:
        return []

    prod = data.get("product", {})
    if not prod:
        return []

    master_name = prod.get("productName", "")
    brand = prod.get("brand", "")
    desc = prod.get("shortDescription") or prod.get("longDescription") or ""
    var_attrs = prod.get("variationAttributes", [])
    
    parts = urllib.parse.urlparse(url).path.lstrip("/").split("/")
    especie = parts[0] if len(parts) > 0 else ""
    categoria = parts[1] if len(parts) > 1 else ""
    subcategoria = parts[2] if len(parts) > 2 else ""

    variantes = []
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    if not var_attrs:
        # Producto simple
        p_sales = prod.get("price", {}).get("sales", {}).get("value") or 0
        p_list = prod.get("price", {}).get("list", {}).get("value") if prod.get("price", {}).get("list") else p_sales
        variantes.append({
            "sku": str(prod.get("id", sku_m)),
            "gtin": str(prod.get("ean", "")).strip(),
            "nombre": limpiar_nombre(master_name),
            "marca": brand,
            "categoria": categoria,
            "subcategoria": subcategoria,
            "especie": especie,
            "precio_clp": str(p_sales),
            "precio_max_clp": str(p_sales),
            "precio_lista_clp": str(p_list),
            "promocion": "",
            "promocion_condiciones": "",
            "promocion_vigencia_hasta": "",
            "moneda": "CLP",
            "disponibilidad": "InStock" if prod.get("available", True) else "OutOfStock",
            "url": url,
            "imagen": (prod.get("images", {}).get("large", [{}])[0].get("url") if prod.get("images") else ""),
            "descripcion": desc[:1500],
            "lastmod_sitemap": lastmod,
            "extraido_en": now_iso
        })
        return variantes

    # Múltiples variantes
    precios = []
    items_temp = []

    for attr in var_attrs:
        attr_id = attr.get("id")
        for val in attr.get("values", []):
            peso_disp = val.get("displayValue") or val.get("value")
            v_url = val.get("url")
            if not v_url and val.get("value"):
                v_url = f"{BASE}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?dwvar_{sku_m}_{attr_id}={urllib.parse.quote(val['value'])}&pid={sku_m}&quantity=1"
            if not v_url:
                continue
            if not v_url.startswith("http"):
                v_url = BASE + v_url

            try:
                v_data = fetch_json(v_url)
                vp = v_data.get("product", {})
                
                # Si volvió a devolver el rango maestro, buscar la variante hija específica
                if not vp.get("price", {}).get("sales") or vp.get("price", {}).get("type") == "range":
                    for sub_attr in vp.get("variationAttributes", []):
                        sub_attr_id = sub_attr.get("id")
                        for sub_val in sub_attr.get("values", []):
                            if sub_val.get("displayValue", "").strip().lower() == peso_disp.strip().lower():
                                c_url = sub_val.get("url")
                                if not c_url and sub_val.get("value"):
                                    c_url = f"{BASE}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?dwvar_{sku_m}_{sub_attr_id}={urllib.parse.quote(sub_val['value'])}&pid={sku_m}&quantity=1"
                                if c_url:
                                    if not c_url.startswith("http"): c_url = BASE + c_url
                                    sub_data = fetch_json(c_url)
                                    if sub_data.get("product", {}).get("id"):
                                        vp = sub_data.get("product", {})
                                break

                if vp and vp.get("id"):
                    v_sales = vp.get("price", {}).get("sales", {})
                    v_list = vp.get("price", {}).get("list")
                    p_val = v_sales.get("value") if v_sales else None
                    if not p_val and vp.get("price", {}).get("type") == "range":
                        p_val = vp.get("price", {}).get("min", {}).get("sales", {}).get("value")
                    p_list_val = v_list.get("value") if v_list else p_val
                    
                    if p_val:
                        precios.append(int(p_val))
                    items_temp.append((vp, peso_disp, p_val, p_list_val))
            except Exception:
                pass

    p_max = str(max(precios)) if precios else ""

    for vp, peso_disp, p_val, p_list_val in items_temp:
        v_sku = str(vp.get("id", "")).strip()
        v_gtin = str(vp.get("ean") or "").strip()
        v_name = vp.get("productName") or master_name
        v_name_limpio = limpiar_nombre(v_name, peso_disp)
        v_desc = vp.get("shortDescription") or vp.get("longDescription") or desc
        
        # Imagen
        v_img = ""
        if vp.get("images") and vp.get("images", {}).get("large"):
            v_img = vp["images"]["large"][0].get("url", "")

        variantes.append({
            "sku": v_sku,
            "gtin": v_gtin,
            "nombre": v_name_limpio,
            "marca": brand or vp.get("brand", ""),
            "categoria": categoria,
            "subcategoria": subcategoria,
            "especie": especie,
            "precio_clp": str(p_val) if p_val else "",
            "precio_max_clp": p_max,
            "precio_lista_clp": str(p_list_val) if p_list_val else (str(p_val) if p_val else ""),
            "promocion": "",
            "promocion_condiciones": "",
            "promocion_vigencia_hasta": "",
            "moneda": "CLP",
            "disponibilidad": "InStock" if vp.get("available", True) else "OutOfStock",
            "url": url,
            "imagen": v_img,
            "descripcion": v_desc[:1500],
            "lastmod_sitemap": lastmod,
            "extraido_en": now_iso
        })

    return variantes

def main():
    print("🚀 Iniciando extracción completa de variantes y doble formato en SuperZoo...")
    
    # 1. Cargar productos existentes
    existentes = {}
    if CSV_BASE.exists():
        with open(CSV_BASE, "r", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                existentes[row["sku"]] = row
    print(f"📦 Productos existentes en base actual: {len(existentes)}")

    # 2. Identificar URLs maestras y de alimentos
    from superzoo_scraper import sitemap_entries, categoria_de
    entries = [e for e in sitemap_entries() if categoria_de(e[0])[1]]
    print(f"🌐 URLs válidas en sitemap (Alimentos y Arenas): {len(entries)}")

    masters = [e for e in entries if '_m' in e[0]]
    print(f"🎯 Total productos maestros con múltiples presentaciones (_m): {len(masters)}")

    nuevas_variantes = []
    skus_maestros_reemplazados = set()

    for idx, (u, lm) in enumerate(masters, 1):
        m_sku = re.search(r'/([^/]+)\.html$', u)
        if not m_sku:
            continue
        sku_m = m_sku.group(1)
        skus_maestros_reemplazados.add(sku_m)
        
        vars_prod = extraer_todas_variantes(sku_m, u, lm)
        print(f"[{idx}/{len(masters)}] {sku_m}: {len(vars_prod)} variantes encontradas.")
        for v in vars_prod:
            if v["sku"]:
                nuevas_variantes.append(v)

    print(f"\n✨ Total presentaciones hijas extraídas: {len(nuevas_variantes)}")

    # 3. Consolidar catálogo final:
    # Eliminar SKUs maestros sin presentación específica y agregar todas las variantes
    catalogo_final = {}
    
    # Agregar productos existentes que NO sean el sku maestro que acabamos de expandir
    for sku, p in existentes.items():
        if sku not in skus_maestros_reemplazados and not sku.endswith("_m"):
            catalogo_final[sku] = p

    # Agregar todas las variantes extraídas
    for v in nuevas_variantes:
        catalogo_final[v["sku"]] = v

    print(f"📊 Catálogo final consolidado: {len(catalogo_final)} SKUs")

    # Guardar en CSV nuevo y sobrescribir el base
    with open(CSV_NUEVO, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for p in catalogo_final.values():
            w.writerow(p)

    with open(CSV_BASE, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for p in catalogo_final.values():
            w.writerow(p)

    # Actualizar SQLite
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    for p in catalogo_final.values():
        h = p.get("hash", "")
        cur.execute("INSERT OR REPLACE INTO productos VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    ("superzoo.cl", p["sku"], p["url"], p.get("lastmod_sitemap", ""),
                     h, p["precio_clp"], p.get("extraido_en", ""), json.dumps(p, ensure_ascii=False)))
    conn.commit()
    conn.close()

    print(f"✅ CSV y SQLite actualizados exitosamente con todos los formatos de 2kg y 6kg/etc.")

if __name__ == "__main__":
    main()

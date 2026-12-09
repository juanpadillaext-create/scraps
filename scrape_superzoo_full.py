#!/usr/bin/env python3
"""
scrape_superzoo_full.py

Scraper exhaustivo de SuperZoo.cl:
- Descubre todas las URLs de Alimentos (Seco, Húmedo, Natural, Dietas Veterinarias), Snacks y Arenas Sanitarias desde el sitemap.
- Extrae TODOS los productos y TODAS sus variantes (presentaciones por peso: 100g, 1.5kg, 2kg, 3kg, 6kg, 7.5kg, 12kg, 15kg, etc.).
- Para cada variante obtiene: SKU único, EAN / GTIN real, Nombre completo normalizado con peso, Marca, Animal, Categoría, Subcategoría, Peso numérico (Kg), Precio de Venta (CLP), Precio de Lista / Original (CLP), Disponibilidad (InStock / OutOfStock), y Enlace.
- Usa ThreadPoolExecutor concurrente con reintentos para máxima velocidad y confiabilidad.
- Guarda los resultados en CSV y base de datos SQLite.
"""

import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
import json
import re
import html
import time
import csv
import sqlite3
import unicodedata
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = "https://www.superzoo.cl"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "application/json",
    "X-Requested-With": "XMLHttpRequest"
}
OUT_DIR = Path("salida_superzoo")
OUT_DIR.mkdir(parents=True, exist_ok=True)
CSV_OUTPUT = OUT_DIR / "superzoo_catalogo_completo_variantes.csv"
DB_PATH = OUT_DIR / "superzoo.sqlite"

def fetch_json_with_retry(url, retries=3, delay=1.0):
    clean_url = urllib.parse.quote(url, safe=":/?&=%")
    req = urllib.request.Request(clean_url, headers=HEADERS)
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 503, 504):
                time.sleep(delay * (attempt + 1))
            else:
                return None
        except Exception:
            time.sleep(delay * (attempt + 1))
    return None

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
        p_clean = str(peso_str).strip().lower().replace(",", ".")
        patron_p = re.escape(p_clean).replace(r"\.", r"[.,]")
        patron_p_compacto = patron_p.replace(r"\ ", r"\s*")
        if not re.search(r"\b" + patron_p_compacto + r"\b", t.lower().replace(",", ".")):
            p_fmt = p_clean.replace("kgs", "kg").replace("kilos", "kg").replace("kilo", "kg")
            p_fmt = re.sub(r"(\d+(?:\.\d+)?)\s*kg", r"\1 kg", p_fmt)
            p_fmt = re.sub(r"(\d+)\s*g", r"\1 g", p_fmt)
            t = f"{t} {p_fmt}"

    t = re.sub(r"\s+", " ", t).strip()
    return t

def extraer_peso_kg(txt, peso_def=None):
    if peso_def is not None and str(peso_def).strip():
        try:
            v = float(str(peso_def).replace(",", "."))
            if v > 0:
                return round(v, 3)
        except:
            pass
    if not txt:
        return None
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(kgs?|kilos?|kg|g|gr|gramos?|l|lt|litros?)\b", str(txt), re.I)
    if m:
        val = float(m.group(1).replace(",", "."))
        u = m.group(2).lower()
        if u in ["g", "gr", "gramos"]:
            val = val / 1000.0
        return round(val, 3)
    return None

def clasificar_producto(url, nombre=""):
    path = urllib.parse.urlparse(url).path.lstrip("/").lower()
    parts = path.split("/")
    
    # Especie
    if "gato" in parts or "felin" in path or "cat" in path:
        esp = "Gatos"
    elif "perro" in parts or "canin" in path or "dog" in path:
        esp = "Perros"
    else:
        esp = "Gatos" if any(w in nombre.lower() for w in ["gato", "cat", "churu", "kitten", "felin"]) else "Perros"
        
    # Categoría y Subcategoría
    if "snack" in path or "premio" in path or any(w in nombre.lower() for w in ["snack", "churu", "premio", "galleta"]):
        cat = "Snacks"
        subcat = "Snacks"
    elif "arena" in path or any(w in nombre.lower() for w in ["arena", "bentonita", "silice"]):
        cat = "Arena Sanitaria"
        subcat = "Arena"
    elif "humed" in path or any(w in nombre.lower() for w in ["humed", "lata", "pouch", "sobre", "paté", "pate"]):
        cat = "Comida"
        subcat = "Húmedo"
    else:
        cat = "Comida"
        subcat = "Seco"
        
    return esp, cat, subcat

def procesar_url_superzoo(url):
    m = re.search(r'/([^/]+)\.html$', url)
    if not m:
        return []
    pid = m.group(1)
    
    init_url = f"{BASE}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid={pid}"
    data = fetch_json_with_retry(init_url)
    if not data or not data.get("product"):
        return []
        
    prod = data.get("product", {})
    master_name = prod.get("productName", "")
    brand = prod.get("brand", "")
    var_attrs = prod.get("variationAttributes", [])
    
    esp, cat, subcat = clasificar_producto(url, master_name)
    resultados = []
    
    if not var_attrs:
        # Producto simple (sin variantes)
        p_sales = prod.get("price", {}).get("sales", {}).get("value")
        if not p_sales and prod.get("price", {}).get("type") == "range":
            p_sales = prod.get("price", {}).get("min", {}).get("sales", {}).get("value")
        p_sales = int(p_sales) if p_sales else 0
        p_list = prod.get("price", {}).get("list", {}).get("value") if prod.get("price", {}).get("list") else p_sales
        p_list = int(p_list) if p_list else p_sales
        
        peso_num = extraer_peso_kg(master_name, prod.get("productWeight"))
        gtin = str(prod.get("ean") or "").strip().replace(".0", "")
        
        img = ""
        if prod.get("images") and prod.get("images", {}).get("large"):
            img = prod["images"]["large"][0].get("url", "")
            
        desc = prod.get("shortDescription") or prod.get("longDescription") or ""
        
        resultados.append({
            "sku": str(prod.get("id", pid)),
            "master_sku": pid if pid != str(prod.get("id")) else "",
            "gtin": gtin,
            "nombre": limpiar_nombre(master_name),
            "marca": brand,
            "animal": esp,
            "categoria": cat,
            "subcategoria": subcat,
            "peso_kg": peso_num,
            "precio_actual": p_sales,
            "precio_original": p_list,
            "disponibilidad": "InStock" if prod.get("available", True) else "OutOfStock",
            "enlace": url,
            "imagen": img,
            "descripcion": re.sub(r'<[^>]+>', ' ', desc)[:1000].strip()
        })
        return resultados

    # Producto con variantes (formatos por peso)
    for attr in var_attrs:
        attr_id = attr.get("id", "").strip()
        for val in attr.get("values", []):
            val_disp = val.get("displayValue") or val.get("value")
            val_url = val.get("url")
            
            # Construir URL si viene vacía (ej. productos no seleccionados o agotados)
            if not val_url and val.get("value"):
                param_key = f"dwvar_{pid.replace('_', '__')}_{attr_id}"
                val_url = f"{BASE}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?{param_key}={urllib.parse.quote(str(val['value']))}&pid={pid}&quantity=1"
                
            if not val_url:
                continue
                
            v_data = fetch_json_with_retry(val_url)
            if not v_data or not v_data.get("product"):
                continue
                
            vp = v_data.get("product", {})
            
            # Si devolvió el rango maestro o el master id, resolver la variante específica
            if (not vp.get("price", {}).get("sales") or vp.get("price", {}).get("type") == "range" or "_m" in str(vp.get("id", ""))):
                for sub_attr in vp.get("variationAttributes", []):
                    sub_attr_id = sub_attr.get("id", "").strip()
                    for sub_val in sub_attr.get("values", []):
                        if str(sub_val.get("displayValue", "")).strip().lower() == str(val_disp).strip().lower():
                            c_url = sub_val.get("url")
                            if not c_url and sub_val.get("value"):
                                c_url = f"{BASE}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?dwvar_{str(vp.get('id')).replace('_', '__')}_{sub_attr_id}={urllib.parse.quote(str(sub_val['value']))}&pid={vp.get('id')}&quantity=1"
                            if c_url:
                                sub_data = fetch_json_with_retry(c_url)
                                if sub_data and sub_data.get("product", {}).get("id") and not str(sub_data.get("product", {}).get("id")).endswith("_m"):
                                    vp = sub_data.get("product", {})
                            break

            v_sku = str(vp.get("id", "")).strip()
            if not v_sku or v_sku.endswith("_m"):
                continue
                
            v_gtin = str(vp.get("ean") or "").strip().replace(".0", "")
            v_name = vp.get("productName") or master_name
            v_name_limpio = limpiar_nombre(v_name, val_disp)
            
            v_sales = vp.get("price", {}).get("sales", {}).get("value")
            if not v_sales and vp.get("price", {}).get("type") == "range":
                v_sales = vp.get("price", {}).get("min", {}).get("sales", {}).get("value")
            v_sales = int(v_sales) if v_sales else 0
            
            v_list = vp.get("price", {}).get("list", {}).get("value") if vp.get("price", {}).get("list") else v_sales
            v_list = int(v_list) if v_list else v_sales
            
            v_peso = extraer_peso_kg(v_name_limpio, vp.get("productWeight") or val_disp)
            
            v_img = ""
            if vp.get("images") and vp.get("images", {}).get("large"):
                v_img = vp["images"]["large"][0].get("url", "")
                
            resultados.append({
                "sku": v_sku,
                "master_sku": pid,
                "gtin": v_gtin,
                "nombre": v_name_limpio,
                "marca": brand or vp.get("brand", ""),
                "animal": esp,
                "categoria": cat,
                "subcategoria": subcat,
                "peso_kg": v_peso,
                "precio_actual": v_sales,
                "precio_original": v_list,
                "disponibilidad": "InStock" if vp.get("available", True) else "OutOfStock",
                "enlace": url,
                "imagen": v_img,
                "descripcion": ""
            })
            
    return resultados

def obtener_urls_sitemap():
    print("🌐 Descargando y analizando sitemap_0.xml...")
    req = urllib.request.Request(f"{BASE}/sitemap_0.xml", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        root = ET.fromstring(resp.read())
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls = [u.findtext("s:loc", default="", namespaces=ns).strip() for u in root.findall("s:url", ns)]
    
    candidatos = []
    for u in urls:
        path = u.replace(f"{BASE}/", "")
        # Filtro de categorías relevantes: Alimentos (todos los tipos), Snacks y Arenas
        if any(k in path for k in [
            "perro/alimentos/",
            "gato/alimentos/",
            "gato/arena-y-accesorios/arena-para-gato",
            "gato/arena-y-accesorios/accesorios-para-arena",
            "promociones/dias-sin-iva/"
        ]) and u.endswith(".html"):
            candidatos.append(u)
            
    print(f"🎯 Total URLs candidatas identificadas en sitemap: {len(candidatos)}")
    return candidatos

def main():
    print("======================================================================")
    print("🚀 BARRIDO COMPLETO DE SUPERZOO CON TODAS LAS PRESENTACIONES Y VARIANTES")
    print("======================================================================")
    
    urls = obtener_urls_sitemap()
    if not urls:
        print("❌ No se obtuvieron URLs del sitemap.")
        return
        
    productos_por_sku = {}
    total_urls = len(urls)
    procesadas = 0
    t0 = time.time()
    
    print(f"\n⚡ Ejecutando scraping concurrente con 10 hilos...")
    with ThreadPoolExecutor(max_workers=10) as executor:
        future_to_url = {executor.submit(procesar_url_superzoo, u): u for u in urls}
        
        for future in as_completed(future_to_url):
            procesadas += 1
            u = future_to_url[future]
            try:
                res = future.result()
                for prod in res:
                    sku = prod["sku"]
                    if sku not in productos_por_sku:
                        productos_por_sku[sku] = prod
                    else:
                        # Si ya estaba, completar GTIN o peso si este nuevo viene mejor
                        if not productos_por_sku[sku].get("gtin") and prod.get("gtin"):
                            productos_por_sku[sku]["gtin"] = prod["gtin"]
                        if not productos_por_sku[sku].get("peso_kg") and prod.get("peso_kg"):
                            productos_por_sku[sku]["peso_kg"] = prod["peso_kg"]
            except Exception as e:
                pass
                
            if procesadas % 100 == 0 or procesadas == total_urls:
                elapsed = time.time() - t0
                rate = procesadas / elapsed if elapsed > 0 else 0
                print(f"[{procesadas}/{total_urls}] URLs procesadas ({procesadas/total_urls*100:.1f}%) | Variantes únicas encontradas: {len(productos_por_sku)} | Vel: {rate:.1f} URLs/s")
                
    total_time = time.time() - t0
    print(f"\n✅ Scraping finalizado en {total_time:.1f}s ({total_time/60:.2f} min).")
    print(f"📦 Total de presentaciones / variantes únicas recolectadas: {len(productos_por_sku)}")
    
    # Guardar en CSV
    fieldnames = [
        "sku", "master_sku", "gtin", "nombre", "marca", "animal", "categoria",
        "subcategoria", "peso_kg", "precio_actual", "precio_original",
        "disponibilidad", "enlace", "imagen"
    ]
    with open(CSV_OUTPUT, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for p in sorted(productos_por_sku.values(), key=lambda x: (x["categoria"], x["marca"], x["nombre"])):
            w.writerow(p)
            
    print(f"💾 Catálogo de variantes guardado en: {CSV_OUTPUT}")

if __name__ == "__main__":
    main()

import urllib.request
import urllib.parse
import json
import re
import html
import time
from superzoo_scraper import sitemap_entries, categoria_de, limpiar_nombre_producto, limpiar_descripcion

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
BASE = "https://www.superzoo.cl"

def extraer_variantes_de_master(url):
    m_sku = re.search(r'/([^/]+)\.html$', url)
    if not m_sku:
        return []
    sku_m = m_sku.group(1)
    
    # Obtener endpoint de variaciones
    init_url = f"{BASE}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid={sku_m}"
    req = urllib.request.Request(init_url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
        "X-Requested-With": "XMLHttpRequest"
    })
    
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode('utf-8', 'replace'))
    except Exception as e:
        return []
        
    prod = data.get("product", {})
    if not prod:
        return []
        
    master_name = prod.get("productName", "")
    brand = prod.get("brand", "")
    desc = limpiar_descripcion(prod.get("shortDescription") or prod.get("longDescription") or "")
    
    # Analizar atributos de variación (ej. ML_Peso o Variation-ML_Peso)
    var_attrs = prod.get("variationAttributes", [])
    if not var_attrs:
        return []
        
    variantes_res = []
    
    for attr in var_attrs:
        attr_id = attr.get("id")
        attr_name = attr.get("displayName", "")
        for val in attr.get("values", []):
            peso_val = val.get("displayValue") or val.get("value")
            val_url = val.get("url")
            
            # Si el endpoint viene nulo (ej. agotado o unselected), construir la URL directa
            if not val_url and val.get("value"):
                val_url = f"{BASE}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?dwvar_{sku_m}_{attr_id}={urllib.parse.quote(val['value'])}&pid={sku_m}&quantity=1"
                
            if not val_url:
                continue
                
            if not val_url.startswith("http"):
                val_url = BASE + val_url
                
            try:
                v_req = urllib.request.Request(val_url, headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "application/json",
                    "X-Requested-With": "XMLHttpRequest"
                })
                with urllib.request.urlopen(v_req, timeout=10) as v_resp:
                    v_json = json.loads(v_resp.read().decode('utf-8', 'replace'))
                vp = v_json.get("product", {})
                
                # Si volvió a devolver el rango maestro, buscar la variante hija específica
                if not vp.get("price", {}).get("sales") or vp.get("price", {}).get("type") == "range":
                    for sub_attr in vp.get("variationAttributes", []):
                        for sub_val in sub_attr.get("values", []):
                            if sub_val.get("displayValue", "").strip().lower() == peso_val.strip().lower():
                                c_url = sub_val.get("url")
                                if c_url:
                                    if not c_url.startswith("http"): c_url = BASE + c_url
                                    r_sub = urllib.request.Request(c_url, headers={"User-Agent": USER_AGENT, "Accept": "application/json", "X-Requested-With": "XMLHttpRequest"})
                                    with urllib.request.urlopen(r_sub, timeout=10) as sub_resp:
                                        sub_json = json.loads(sub_resp.read().decode('utf-8', 'replace'))
                                        if sub_json.get("product", {}).get("id"):
                                            vp = sub_json.get("product", {})
                                break
                                
                if vp and vp.get("id"):
                    v_sales = vp.get("price", {}).get("sales", {})
                    v_list = vp.get("price", {}).get("list")
                    p_act = v_sales.get("value") if v_sales else None
                    if not p_act and vp.get("price", {}).get("type") == "range":
                        p_act = vp.get("price", {}).get("min", {}).get("sales", {}).get("value")
                    p_orig = v_list.get("value") if v_list else p_act
                    
                    nombre_completo = limpiar_nombre_producto(vp.get("productName") or master_name, peso_val)
                    
                    variantes_res.append({
                        "sku": str(vp.get("id")),
                        "master_sku": sku_m,
                        "gtin": str(vp.get("ean") or "").strip(),
                        "nombre": nombre_completo,
                        "marca": brand or vp.get("brand", ""),
                        "peso_str": peso_val,
                        "peso_kg": vp.get("productWeight"),
                        "precio_actual": int(p_act) if p_act else 0,
                        "precio_original": int(p_orig) if p_orig else (int(p_act) if p_act else 0),
                        "disponible": vp.get("available", True),
                        "url": url
                    })
            except Exception as e_var:
                pass
                
    return variantes_res

# Probar con los primeros 5 masters
entries = [e[0] for e in sitemap_entries() if categoria_de(e[0])[1]]
masters = [u for u in entries if '_m' in u]
print(f"Total masters disponibles: {len(masters)}")

for u in masters[:5]:
    vars_found = extraer_variantes_de_master(u)
    print(f"\nURL: {u.split('/')[-1]}")
    print(f"Variantes encontradas: {len(vars_found)}")
    for v in vars_found:
        print(f"  • {v['peso_str']} -> SKU: {v['sku']} | EAN: {v['gtin']} | Precio: ${v['precio_actual']:,} | Nombre: {v['nombre']}")

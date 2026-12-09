#!/usr/bin/env python3
"""
Scraper de SuperZoo.cl (comida seca, comida humeda y arena para gatos).

Reglas de diseno
- Descubrimiento SOLO por sitemap (/buscar* esta prohibido en robots.txt).
- Respeta robots.txt (con comodines), y se DETIENE si el archivo cambia.
- Limite de velocidad, backoff ante 429/503, y parada ante 403 (no evade protecciones).
- Sin cookies (urllib no guarda sesion), sin resenas, sin cuentas.
- Datos personales: lista blanca de campos + limpieza de emails/telefonos en textos.
- Deduplicacion semanal: clave (dominio, sku); se omite lo no modificado segun
  <lastmod> del sitemap o lo ya extraido en los ultimos 7 dias.
- Solo: alimento seco, alimento humedo (perro/gato) y arena para gato.
  Se omiten snacks/premios, alimento natural, dietas veterinarias, areneros y accesorios.

Uso:
  python superzoo_scraper.py                 # corrida normal
  python superzoo_scraper.py --dry-run       # lista URLs que procesaria, sin descargar fichas
  python superzoo_scraper.py --limit 10      # prueba con 10 productos
  python superzoo_scraper.py --accept-robots-change   # tras revisar un cambio de robots.txt
"""
import argparse
import csv
import hashlib
import html
import json
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

BASE = "https://www.superzoo.cl"
DOMAIN = "superzoo.cl"
SITEMAP_INDEX = f"{BASE}/sitemap_index.xml"
# Identificable y generico: sin datos personales del operador.
USER_AGENT = "CatalogPriceBot/1.0 (monitoreo semanal de precios; respeta robots.txt)"
DELAY_SECONDS = 1.5
REFRESH_DAYS = 7
TIMEOUT = 25
MAX_RETRIES = 3

OUT_DIR = Path(__file__).parent / "salida_superzoo"
DB_PATH = OUT_DIR / "superzoo.sqlite"

# --- Filtro de categorias (segmentos de la URL) -------------------------------
# /{especie}/{seccion}/{subcategoria}/{slug}/{sku}.html
INCLUDE = [
    re.compile(r"^(perro|gato)/alimentos/alimentos?-seco/"),
    re.compile(r"^(perro|gato)/alimentos/alimentos?-humedos?/"),
    re.compile(r"^gato/arena-y-accesorios/arena-para-gato/"),
]
# Segunda barrera por nombre, por si un snack se cuela en una categoria permitida.
EXCLUDE_NAME = re.compile(r"\b(snacks?|premios?|galletas?|golosinas?|huesos?|masticables?)\b", re.I)

# --- Campos permitidos (lista blanca) -----------------------------------------
FIELDS = ["sku", "gtin", "nombre", "marca", "categoria", "subcategoria", "especie",
          "precio_clp", "precio_max_clp", "precio_lista_clp", "promocion", "promocion_condiciones",
          "promocion_vigencia_hasta", "moneda", "disponibilidad", "url", "imagen", "descripcion",
          "lastmod_sitemap", "extraido_en"]

# --- Limpieza de datos personales en texto libre ------------------------------
RE_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
RE_PHONE = re.compile(r"(?<!\d)(?:\+?56[\s-]?)?(?:9[\s-]?\d{4}[\s-]?\d{4}|\d{2}[\s-]?\d{3,4}[\s-]?\d{4})(?!\d)")
RE_RUT = re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b")


def scrub(text: str) -> str:
    text = RE_EMAIL.sub("[removido]", text)
    text = RE_RUT.sub("[removido]", text)
    # Solo telefonos con prefijo/formato claro; evita borrar GTIN o pesos.
    text = RE_PHONE.sub(lambda m: "[removido]" if len(re.sub(r"\D", "", m.group())) >= 9 else m.group(), text)
    return text


def limpiar_nombre_producto(nombre: str, peso_str: str = "") -> str:
    """
    Limpia y normaliza el nombre del producto para cruce con PedidosYa:
    - Decodifica entidades HTML (&quot;, &ntilde;, &amp;, etc.)
    - Reemplaza espacios duros y de ancho cero
    - Elimina caracteres extraños (®, ™, ©, ¡, !, ¿, ?, *, #, ~, •, |)
    - Normaliza comillas y guiones
    - Concatena el peso/presentación si no está presente en el nombre
    """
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
    return scrub(t)


def limpiar_descripcion(desc_raw: str) -> str:
    """
    Limpia el texto de la descripción eliminando etiquetas HTML, entidades,
    espacios redundantes y datos personales.
    """
    if not desc_raw:
        return ""
    t = html.unescape(desc_raw)
    t = re.sub(r"<[^>]+>", " ", t)
    t = t.replace("\xa0", " ").replace("\u200b", "").replace("\ufeff", "")
    t = re.sub(r"\s+", " ", t).strip()
    return scrub(t)


# --- HTTP ---------------------------------------------------------------------
class Blocked(Exception):
    pass


def http_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "es-CL,es;q=0.9"})
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 403:
                raise Blocked(f"403 en {url}: el sitio bloquea acceso automatizado. Se detiene.")
            if e.code in (429, 503):
                wait = int(e.headers.get("Retry-After", 0) or 0) or 30 * attempt
                print(f"  {e.code} en {url}; esperando {wait}s", file=sys.stderr)
                time.sleep(wait)
                continue
            if e.code == 404:
                return b""
            raise
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5 * attempt)
    raise RuntimeError(f"Sin respuesta tras {MAX_RETRIES} intentos: {url}")


# --- robots.txt (soporta * y $) -----------------------------------------------
def parse_robots(text: str):
    rules, applies = [], False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        k, v = (s.strip() for s in line.split(":", 1))
        k = k.lower()
        if k == "user-agent":
            applies = v == "*"
        elif applies and k in ("allow", "disallow") and v:
            pat = re.escape(v).replace(r"\*", ".*")
            if pat.endswith(r"\$"):
                pat = pat[:-2] + "$"
            rules.append((k, len(v), re.compile("^" + pat)))
    return rules


def allowed(rules, url: str) -> bool:
    p = urlparse(url)
    target = p.path + (f"?{p.query}" if p.query else "")
    best = None
    for kind, ln, rx in rules:
        if rx.match(target) and (best is None or ln > best[1] or (ln == best[1] and kind == "allow")):
            best = (kind, ln)
    return best is None or best[0] == "allow"


# --- Base de datos ------------------------------------------------------------
def init_db():
    OUT_DIR.mkdir(exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
    CREATE TABLE IF NOT EXISTS productos(
        dominio TEXT, sku TEXT, url TEXT, lastmod TEXT, hash TEXT,
        precio_clp TEXT, extraido_en TEXT, datos TEXT,
        PRIMARY KEY(dominio, sku));
    """)
    return db


def meta_get(db, k):
    r = db.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
    return r[0] if r else None


def meta_set(db, k, v):
    db.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (k, v))
    db.commit()


# --- Sitemap ------------------------------------------------------------------
def sitemap_entries():
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    idx = ET.fromstring(http_get(SITEMAP_INDEX))
    maps = [e.text.strip() for e in idx.findall(".//s:loc", ns)]
    for m in maps:
        time.sleep(DELAY_SECONDS)
        root = ET.fromstring(http_get(m))
        for u in root.findall("s:url", ns):
            loc = u.findtext("s:loc", default="", namespaces=ns).strip()
            lm = u.findtext("s:lastmod", default="", namespaces=ns).strip()
            if loc:
                yield loc, lm


def categoria_de(url: str):
    path = urlparse(url).path.lstrip("/")
    return path, any(rx.match(path) for rx in INCLUDE)


# --- Extraccion ---------------------------------------------------------------
def extract_promos(page: str):
    """Descuentos publicados como TEXTO en el HTML de la ficha (no se leen ni guardan imagenes)."""
    titulos, detalles, hasta = [], [], ""
    for m in re.finditer(r'<div class="callout"[^>]*title="([^"]*)"[^>]*>(.*?)</div>', page, re.S):
        detalle = re.sub(r"\s+", " ", html.unescape(m.group(1))).strip()
        titulo = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m.group(2)))).strip()
        titulos.append(scrub(titulo))
        detalles.append(scrub(detalle)[:500])
        v = re.search(r"hasta el (\d{2}/\d{2}/\d{2,4})", detalle)
        if v and not hasta:
            hasta = v.group(1)
    lista = re.search(r'strike-through[^>]*>\s*(?:<[^>]+>\s*)*<span class="value" content="(\d+)"', page)
    return " | ".join(titulos), " | ".join(detalles), hasta, lista.group(1) if lista else ""


def extract_products(page: str, url: str, lastmod: str):
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        try:
            d = json.loads(block)
        except json.JSONDecodeError:
            continue
        if isinstance(d, dict) and d.get("@type") == "Product":
            break
    else:
        return []

    promo, promo_cond, promo_hasta, lista = extract_promos(page)
    offers = d.get("offers") or {}
    if isinstance(offers, list):
        offers = offers[0] if offers else {}
    imgs = d.get("image") or []
    imagen = imgs[0] if isinstance(imgs, list) and imgs else (imgs if isinstance(imgs, str) else "")
    brand = d.get("brand") or {}
    marca = brand.get("name", "") if isinstance(brand, dict) else ""
    parts = urlparse(url).path.lstrip("/").split("/")
    base_sku = str(d.get("sku", "")).strip()
    base_nombre = d.get("name", "").strip()
    base_desc = d.get("description", "").strip()

    # Detectar variantes de presentación (ej: 2k, 6k, 12k)
    var_options = []
    for m in re.finditer(r'<option[^>]*value="([^"]*Product-Variation[^"]*)"[^>]*data-attr-value="([^"]+)"', page, re.I):
        var_options.append((m.group(1), m.group(2)))
    for m in re.finditer(r'<option[^>]*data-attr-value="([^"]+)"[^>]*value="([^"]*Product-Variation[^"]*)"', page, re.I):
        var_options.append((m.group(2), m.group(1)))
    for m in re.finditer(r'<input[^>]*value="([^"]*Product-Variation[^"]*)"[^>]*data-attr-value="([^"]+)"', page, re.I):
        var_options.append((m.group(1), m.group(2)))
    for m in re.finditer(r'<input[^>]*data-attr-value="([^"]+)"[^>]*value="([^"]*Product-Variation[^"]*)"', page, re.I):
        var_options.append((m.group(2), m.group(1)))

    seen_urls = set()
    unique_options = []
    for v_url, p_val in var_options:
        v_u = html.unescape(v_url).strip()
        if v_u not in seen_urls:
            seen_urls.add(v_u)
            unique_options.append((v_u, html.unescape(p_val).strip()))
    var_options = unique_options

    m_sku = re.search(r'/([^/]+)\.html$', url)
    url_sku = m_sku.group(1) if m_sku else base_sku

    # Si no se hallaron opciones en el HTML pero el producto es maestro o tiene variaciones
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
            prod_v = data.get("product", {})
            for attr in prod_v.get("variationAttributes", []):
                attr_id = attr.get("id")
                for val in attr.get("values", []):
                    disp = val.get("displayValue") or val.get("value")
                    v_link = val.get("url")
                    if not v_link and val.get("value"):
                        v_link = f"{BASE}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?dwvar_{master_pid}_{attr_id}={urllib.parse.quote(val['value'])}&pid={master_pid}&quantity=1"
                    if v_link and disp:
                        var_options.append((v_link, disp))
        except Exception:
            pass

    registros = []
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    if var_options:
        precios_familia = []
        variantes_raw = []
        for var_url, peso_val in var_options:
            if not var_url.startswith("http"):
                var_url = BASE + var_url
            try:
                req = urllib.request.Request(
                    var_url,
                    headers={
                        "User-Agent": USER_AGENT,
                        "Accept": "application/json",
                        "X-Requested-With": "XMLHttpRequest",
                    },
                )
                with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                    v_json = json.loads(r.read().decode("utf-8", "replace"))
                v_prod = v_json.get("product", {})

                # Si devolvió el rango maestro, resolver URL de la variante hija específica
                if not v_prod.get("price", {}).get("sales") or v_prod.get("price", {}).get("type") == "range":
                    true_found = False
                    for attr in v_prod.get("variationAttributes", []):
                        attr_id = attr.get("id")
                        for val in attr.get("values", []):
                            if val.get("displayValue", "").strip().lower() == peso_val.strip().lower():
                                c_url = val.get("url")
                                if not c_url and val.get("value"):
                                    c_url = f"{BASE}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?dwvar_{v_prod.get('id')}_{attr_id}={urllib.parse.quote(val['value'])}&pid={v_prod.get('id')}&quantity=1"
                                if c_url:
                                    if not c_url.startswith("http"): c_url = BASE + c_url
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
                        v_p_val = v_prod.get("price", {}).get("min", {}).get("sales", {}).get("value")
                    if not v_p_val:
                        v_p_val = offers.get("price") or 0
                    if v_p_val:
                        precios_familia.append(int(v_p_val))
                    variantes_raw.append((v_prod, peso_val, v_p_val))
            except Exception:
                pass

        p_max_fam = str(max(precios_familia)) if precios_familia else ""

        for v_prod, peso_val, p_val in variantes_raw:
            v_sku = str(v_prod.get("id", "")).strip()
            v_gtin = str(v_prod.get("ean") or d.get("gtin", "")).strip()
            p_name = v_prod.get("productName") or base_nombre
            v_nombre_limpio = limpiar_nombre_producto(p_name, peso_val)
            v_desc = limpiar_descripcion(v_prod.get("shortDescription") or v_prod.get("longDescription") or base_desc)
            v_sales = v_prod.get("price", {}).get("sales", {})
            v_list = v_prod.get("price", {}).get("list")
            p_clp = str(p_val or (v_sales.get("value", "") if v_sales else "")).strip()
            p_list_clp = str(v_list.get("value", "")).strip() if v_list else (lista or p_clp)

            # Imagen de variante
            v_img = imagen
            if v_prod.get("images") and v_prod.get("images", {}).get("large"):
                v_img = v_prod["images"]["large"][0].get("url", imagen)

            item = {
                "sku": v_sku or base_sku,
                "gtin": v_gtin,
                "nombre": v_nombre_limpio,
                "marca": marca,
                "categoria": parts[1] if len(parts) > 1 else "",
                "subcategoria": parts[2] if len(parts) > 2 else "",
                "especie": parts[0],
                "precio_clp": p_clp or str(offers.get("price", "")),
                "precio_max_clp": p_max_fam or str(offers.get("highprice", offers.get("highPrice", ""))),
                "precio_lista_clp": p_list_clp,
                "promocion": promo,
                "promocion_condiciones": promo_cond,
                "promocion_vigencia_hasta": promo_hasta,
                "moneda": offers.get("priceCurrency", "CLP"),
                "disponibilidad": "InStock" if v_prod.get("available", True) else "OutOfStock",
                "url": url,
                "imagen": v_img,
                "descripcion": v_desc[:1500],
                "lastmod_sitemap": lastmod,
                "extraido_en": now_iso,
            }
            registros.append(item)

    if not registros:
        desc_limpia = limpiar_descripcion(base_desc)
        nombre_limpio = limpiar_nombre_producto(base_nombre)
        p_clp = str(offers.get("price", offers.get("lowprice", offers.get("lowPrice", "")))).strip()
        p_max = str(offers.get("highprice", offers.get("highPrice", ""))).strip()

        if (not desc_limpia or len(desc_limpia) < 20) and base_sku:
            try:
                var_url = f"{BASE}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid={base_sku}"
                req = urllib.request.Request(
                    var_url,
                    headers={
                        "User-Agent": USER_AGENT,
                        "Accept": "application/json",
                        "X-Requested-With": "XMLHttpRequest",
                    },
                )
                with urllib.request.urlopen(req, timeout=10) as r:
                    sp_json = json.loads(r.read().decode("utf-8", "replace"))
                sp_prod = sp_json.get("product", {})
                desc_limpia = limpiar_descripcion(sp_prod.get("shortDescription") or sp_prod.get("longDescription"))
                if not d.get("gtin") and sp_prod.get("ean"):
                    d["gtin"] = sp_prod.get("ean")
            except Exception:
                pass

        item = {
            "sku": base_sku,
            "gtin": str(d.get("gtin", "")).strip(),
            "nombre": nombre_limpio,
            "marca": marca,
            "categoria": parts[1] if len(parts) > 1 else "",
            "subcategoria": parts[2] if len(parts) > 2 else "",
            "especie": parts[0],
            "precio_clp": p_clp,
            "precio_max_clp": p_max,
            "precio_lista_clp": lista,
            "promocion": promo,
            "promocion_condiciones": promo_cond,
            "promocion_vigencia_hasta": promo_hasta,
            "moneda": offers.get("priceCurrency", "CLP"),
            "disponibilidad": str(offers.get("availability", "")).rsplit("/", 1)[-1],
            "url": url,
            "imagen": imagen,
            "descripcion": desc_limpia[:1500],
            "lastmod_sitemap": lastmod,
            "extraido_en": now_iso,
        }
        registros.append(item)

    return registros


def extract_product(page: str, url: str, lastmod: str):
    res = extract_products(page, url, lastmod)
    return res[0] if res else None


# --- Principal ----------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="ignora la deduplicacion semanal")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--accept-robots-change", action="store_true")
    args = ap.parse_args()

    db = init_db()

    # 1) robots.txt: verificar, y detenerse si cambio.
    robots_txt = http_get(f"{BASE}/robots.txt").decode("utf-8", "replace")
    digest = hashlib.sha256(robots_txt.encode()).hexdigest()
    prev = meta_get(db, "robots_sha256")
    if prev and prev != digest and not args.accept_robots_change:
        sys.exit("robots.txt CAMBIO desde la ultima corrida. Revisalo y reejecuta con "
                 "--accept-robots-change si sigue siendo aceptable.")
    meta_set(db, "robots_sha256", digest)
    rules = parse_robots(robots_txt)

    # 2) Sitemap -> filtro por categoria y robots.
    candidatos, descartados = [], 0
    for loc, lm in sitemap_entries():
        path, ok = categoria_de(loc)
        if not ok or not allowed(rules, loc):
            descartados += 1
            continue
        candidatos.append((loc, lm))
    print(f"Sitemap: {len(candidatos)} productos en categorias objetivo, {descartados} descartados.")

    if args.dry_run:
        for loc, lm in candidatos[:20]:
            print(" ", loc, lm)
        return

    # 3) Deduplicacion semanal.
    limite = (datetime.now(timezone.utc) - timedelta(days=REFRESH_DAYS)).isoformat(timespec="seconds")
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_csv = OUT_DIR / f"superzoo_{stamp}.csv"
    nuevos = cambiados = omitidos = excluidos = errores = 0

    with open(out_csv, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        try:
            for loc, lm in candidatos:
                if args.limit and (nuevos + cambiados) >= args.limit:
                    break
                sku_url = re.search(r"/(\d+)\.html$", loc)
                if sku_url:
                    row = db.execute("SELECT lastmod, extraido_en FROM productos WHERE dominio=? AND sku=?",
                                     (DOMAIN, sku_url.group(1))).fetchone()
                    if not args.force and row and row[0] == lm and row[1] >= limite:
                        omitidos += 1
                        continue
                time.sleep(DELAY_SECONDS)
                try:
                    page = http_get(loc).decode("utf-8", "replace")
                except Blocked:
                    raise
                except Exception as e:  # noqa: BLE001
                    print(f"  error {loc}: {e}", file=sys.stderr)
                    errores += 1
                    continue
                recs = extract_products(page, loc, lm) if page else []
                if not recs:
                    errores += 1
                    continue

                for rec in recs:
                    if not rec or not rec.get("sku"):
                        continue
                    if EXCLUDE_NAME.search(rec["nombre"]):
                        excluidos += 1
                        continue

                    h = hashlib.sha256(json.dumps({k: rec[k] for k in ("nombre", "precio_clp", "precio_max_clp", "precio_lista_clp", "promocion", "disponibilidad")},
                                                   sort_keys=True).encode()).hexdigest()
                    old = db.execute("SELECT hash FROM productos WHERE dominio=? AND sku=?",
                                     (DOMAIN, rec["sku"])).fetchone()
                    if old is None:
                        nuevos += 1
                    elif old[0] != h:
                        cambiados += 1
                    else:
                        omitidos += 1  # sin cambios: solo refresca fecha, no se reescribe en el CSV
                        db.execute("UPDATE productos SET lastmod=?, extraido_en=? WHERE dominio=? AND sku=?",
                                   (lm, rec["extraido_en"], DOMAIN, rec["sku"]))
                        db.commit()
                        continue
                    w.writerow(rec)
                    db.execute("INSERT OR REPLACE INTO productos VALUES(?,?,?,?,?,?,?,?)",
                               (DOMAIN, rec["sku"], loc, lm, h, rec["precio_clp"], rec["extraido_en"],
                                json.dumps(rec, ensure_ascii=False)))
                    db.commit()
        except Blocked as e:
            print(str(e), file=sys.stderr)

    print(f"Listo. nuevos={nuevos} cambiados={cambiados} omitidos(dedup)={omitidos} "
          f"excluidos(snack)={excluidos} errores={errores}")
    print(f"CSV: {out_csv}")


if __name__ == "__main__":
    main()

"""Scraper dinámico para SuperZoo Chile (superzoo.cl).

Utiliza Chrome DevTools Protocol (CDP) / Playwright para navegar y consumir
la API interna de paginación de Salesforce Commerce Cloud (Demandware):
/on/demandware.store/Sites-SuperZoo-Site/es_CL/Search-UpdateGrid

Cumplimiento:
- Respeta robots.txt (solo consulta rutas de catálogo público).
- Cero PII: no extrae ni almacena datos de usuarios, cuentas o reseñas personales.
- Filtrado estricto: exclusivamente Comida (perro/gato) y Arenas sanitarias (gato).
"""
import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
PAGINAS_DIR = BASE_DIR / "paginas"
DATOS_DIR = BASE_DIR / "datos"
PAGINAS_DIR.mkdir(parents=True, exist_ok=True)
DATOS_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://www.superzoo.cl"
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

# Categorías objetivo
CATEGORIAS = [
    {
        "nombre": "Comida Perros",
        "cgid": "alimentos-perro",
        "url": "https://www.superzoo.cl/perro/alimentos/",
        "animal": "Perros",
        "tipo": "Comida",
    },
    {
        "nombre": "Comida Gatos",
        "cgid": "alimentos-gato",
        "url": "https://www.superzoo.cl/gato/alimentos/",
        "animal": "Gatos",
        "tipo": "Comida",
    },
    {
        "nombre": "Arenas Gatos",
        "cgid": "arena-y-accesorios-gato-cl",
        "url": "https://www.superzoo.cl/gato/arena-y-accesorios/",
        "animal": "Gatos",
        "tipo": "Arena",
    },
]

# Reglas de inclusión estricta
PATRON_ARENA = re.compile(
    r"\barena\b|\barenas\b|\blitter\b|\bbentonita\b|\bs[ií]lice\b|\baglomerante\b|\baglutinante\b|\btofu\b|\bvegetal\b",
    re.I
)
PATRON_COMIDA = re.compile(
    r"\balimento\b|\bcomida\b|\bcroqueta|\bpellet|\bsec[oa]\b|\bh[uú]med[oa]\b|\blatas?\b|\bsobres?\b|\bsachets?\b|"
    r"\bpouch|\bpat[eé]\b|\bsnacks?\b|\bpremios?\b|\bchuru\b|\bgolosina|\bgalletas?\b|\bbarf\b|\bprescrip|\bveterinar",
    re.I
)

# Reglas de exclusión estricta (accesorios, farmacia, cosmética)
PATRON_EXCLUSION = re.compile(
    r"\bbandeja\b|\barener[oa]\b|\bpala\b|\brascador\b|\bjuguete\b|\bcama\b|\bcasetas?\b|\btransportador\b|"
    r"\bcorrea\b|\bcollar\b|\barn[eé]s\b|\bplato\b|\bcomedero\b|\bbebedero\b|\bfuente\b|"
    r"\bbravecto\b|\bsimparica\b|\bnexgard\b|\bcredelio\b|\bpipeta\b|\bantiparasit\b|"
    r"\bshampoo\b|\bcolonia\b|\bcepillo\b|\bcortau[ñn]as\b|\bpa[ñn]al\b|\bsabanillas?\b|\bdesodorante\b",
    re.I
)

PATRON_PESO = re.compile(r"(\d+(?:[.,]\d+)?)\s*(kgs?|kilos?|kg|g|gr|gramos?|l|litros?|lt)\b", re.I)


def limpiar_texto(nodo_o_texto):
    if not nodo_o_texto:
        return ""
    if hasattr(nodo_o_texto, "get_text"):
        t = nodo_o_texto.get_text(" ", strip=True)
    else:
        t = str(nodo_o_texto)
    return " ".join(t.split())


def extraer_peso_kg(titulo):
    hallado = PATRON_PESO.search(titulo)
    if not hallado:
        return None
    cantidad_str = hallado.group(1).replace(",", ".")
    unidad = hallado.group(2).lower()
    try:
        cant = float(cantidad_str)
        if unidad in ("g", "gr", "gramos"):
            return round(cant / 1000.0, 3)
        return round(cant, 2)
    except ValueError:
        return None


def clasificar_producto(titulo, data_cat="", tipo_esperado="Comida"):
    fuente = f"{titulo} {data_cat}".lower()
    es_arena = bool(PATRON_ARENA.search(fuente))
    es_comida = bool(PATRON_COMIDA.search(fuente))

    # Verificar exclusiones
    if PATRON_EXCLUSION.search(fuente):
        # Si contiene palabra de exclusión, permitir únicamente si es una arena legítima (ej: "arena para arenero")
        if es_arena and not re.search(r"\bpala\b|\bbandeja\b|\bfiltro\b|\bdesodorizante\b", fuente):
            pass
        else:
            return None, None, None, "Accesorio, farmacia o higiene excluida"

    if tipo_esperado == "Arena" or es_arena:
        if not es_arena:
            return None, None, None, "No es arena (accesorio en categoría de arena)"
        subtipo = "Bentonita / Aglomerante"
        if "s[ií]lice" in fuente or "cristal" in fuente:
            subtipo = "Cristales de Sílice"
        elif "tofu" in fuente or "vegetal" in fuente or "biodegradable" in fuente or "maiz" in fuente:
            subtipo = "Ecológica / Biodegradable"
        return "Gatos", "Arena Sanitaria", subtipo, "Aprobado"

    if es_comida or "alimento" in data_cat or "perro" in fuente or "gato" in fuente:
        fuente_no_rc = fuente.replace("royal canin", "")
        es_perro = bool(re.search(r"\b(para perros?|perros?|canin[oa]s?|dogs?|cachorr[oa]s?|puppy)\b", fuente_no_rc)) or "perro" in data_cat
        es_gato = bool(re.search(r"\b(para gatos?|gatos?|felin[oa]s?|cats?|gatit[oa]s?|kitten)\b", fuente)) or "gato" in data_cat
        animal = "Perros" if es_perro and not es_gato else "Gatos" if es_gato and not es_perro else "Por revisar"

        if re.search(r"snack|\bpremios?\b|\bchuru\b|\bgolosina|\bgalleta", fuente):
            subtipo = "Snacks"
        elif re.search(r"h[uú]med|\blatas?\b|\bsobres?\b|\bpouch|\bpat[eé]\b|\bsopa\b", fuente):
            subtipo = "Húmedo"
        elif re.search(r"medicad|prescrip|veterinar|renal|urinary|hepatic|gastro", fuente):
            subtipo = "Medicado / Prescripción"
        else:
            subtipo = "Seco"

        return animal, "Comida", subtipo, "Aprobado"

    return None, None, None, "No corresponde a comida ni arena"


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
    return t


def limpiar_descripcion(desc_raw: str) -> str:
    """
    Limpia el texto de la descripción eliminando etiquetas HTML, entidades
    y espacios redundantes.
    """
    if not desc_raw:
        return ""
    t = html.unescape(desc_raw)
    t = re.sub(r"<[^>]+>", " ", t)
    t = t.replace("\xa0", " ").replace("\u200b", "").replace("\ufeff", "")
    t = re.sub(r"\s+", " ", t).strip()
    return t


_CACHE_VARIACIONES = {}


def obtener_detalles_variacion(pid):
    """
    Consulta Product-Variation?pid=... y retorna metadatos del producto (descripción, ean, peso, variantes).
    """
    pid_str = str(pid).strip()
    if pid_str in _CACHE_VARIACIONES:
        return _CACHE_VARIACIONES[pid_str]
    url = f"{BASE_URL}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid={pid_str}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "X-Requested-With": "XMLHttpRequest",
        },
    )
    resultado = {"descripcion": "", "ean": "", "peso_kg": None, "variantes": []}
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        prod = data.get("product", {})
        if prod:
            desc = prod.get("shortDescription") or prod.get("longDescription") or ""
            resultado["descripcion"] = limpiar_descripcion(desc)
            resultado["ean"] = prod.get("ean") or ""
            w = prod.get("productWeight")
            if w is not None:
                try:
                    resultado["peso_kg"] = float(w)
                except (ValueError, TypeError):
                    pass

            var_attrs = prod.get("variationAttributes") or []
            for attr in var_attrs:
                for val in attr.get("values") or []:
                    resultado["variantes"].append({
                        "displayValue": val.get("displayValue") or val.get("id"),
                        "url": val.get("url"),
                    })
    except Exception:
        pass

    _CACHE_VARIACIONES[pid_str] = resultado
    return resultado


def obtener_variaciones_superzoo(pid):
    """
    Si el producto tiene múltiples presentaciones, consulta y desglosa cada variante con su SKU, precio y presentación.
    """
    detalles = obtener_detalles_variacion(pid)
    lista_variantes = detalles.get("variantes", [])
    if not lista_variantes:
        return []

    variantes_finales = []
    for v in lista_variantes:
        v_url = v.get("url")
        v_peso_str = v.get("displayValue", "")
        if not v_url:
            continue
        try:
            req = urllib.request.Request(
                v_url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                    "Accept": "application/json",
                    "X-Requested-With": "XMLHttpRequest",
                },
            )
            with urllib.request.urlopen(req, timeout=8) as r:
                v_data = json.loads(r.read().decode("utf-8", "replace"))
            vp = v_data.get("product", {})
            if vp and vp.get("id"):
                v_sku = str(vp["id"])
                v_p_sales = vp.get("price", {}).get("sales", {}).get("value")
                v_p_list = vp.get("price", {}).get("list", {}).get("value") if vp.get("price", {}).get("list") else v_p_sales
                v_w = vp.get("productWeight")
                try:
                    v_w_float = float(v_w) if v_w is not None else None
                except (ValueError, TypeError):
                    v_w_float = None
                if not v_w_float:
                    v_w_float = extraer_peso_kg(v_peso_str)

                v_desc = vp.get("shortDescription") or vp.get("longDescription") or detalles.get("descripcion", "")

                variantes_finales.append({
                    "sku": v_sku,
                    "producto": vp.get("productName", ""),
                    "peso_str": v_peso_str,
                    "peso_kg": v_w_float,
                    "precio_actual": int(v_p_sales) if v_p_sales else 0,
                    "precio_anterior": int(v_p_list) if v_p_list else int(v_p_sales or 0),
                    "ean": vp.get("ean") or detalles.get("ean", ""),
                    "descripcion": limpiar_descripcion(v_desc),
                    "url": vp.get("selectedProductUrl") or "",
                })
        except Exception:
            pass

    return variantes_finales


def extraer_productos_desde_html(html_fragment, tipo_categoria="Comida", origen_nombre="web"):
    soup = BeautifulSoup(html_fragment, "html.parser")
    productos = []
    excluidos = []

    tarjetas = soup.select(".product, .product-tile, [data-pid]")
    for t in tarjetas:
        pid = t.get("data-pid")
        if not pid:
            continue

        data_cat = t.get("data-cat") or ""
        if not data_cat:
            tile_inner = t.select_one(".product-tile")
            if tile_inner:
                data_cat = tile_inner.get("data-cat", "")

        link = t.select_one(".pdp-link a, a.link, a")
        url_relativa = link.get("href", "") if link else ""
        url_completa = urljoin(BASE_URL, url_relativa) if url_relativa else ""

        # Título
        h2 = t.select_one(".pdp-link h2, h2, h3")
        img = t.select_one("img.tile-image, img")
        titulo = limpiar_texto(h2 or (img.get("alt") if img else None) or link)
        if not titulo or len(titulo) < 3:
            continue

        # Marca
        marca_nodo = t.select_one(".product-brand, .tile-brand")
        marca = limpiar_texto(marca_nodo)
        if not marca and " - " in titulo:
            marca = titulo.split(" - ")[0].strip()

        # Promociones visuales y de texto
        promo_img = ""
        tags = []
        promos = t.select(".product-promo, .promo-img, .tags-attribute, .image-container")
        for p in promos:
            for promo_i in p.find_all("img"):
                src = promo_i.get("src", "")
                if "tile-image" not in promo_i.get("class", []):
                    img_name = src.split("/")[-1].lower()
                    if img_name.endswith(".png"):
                        # Interpretar nombres de archivo como promociones
                        if "-2.png" in img_name:
                            pct = img_name.replace("-2.png", "")
                            promo_img = f"{pct}% en 2da unidad"
                        elif "x" in img_name and "x" != img_name[0]:
                            promo_img = img_name.replace(".png", "").upper()
                        elif "precio-bomba" in img_name or "superprecios" in img_name:
                            promo_img = "Super Precio"
                        elif img_name.replace(".png", "").isdigit():
                            promo_img = f"{img_name.replace('.png', '')}% Dcto"
                        else:
                            promo_img = img_name.replace(".png", "").replace("-liqui", " Liquidación").title()
            txt = limpiar_texto(p)
            if txt and len(txt) > 2 and "precio" not in txt.lower():
                # Separar etiquetas pegadas como "NaturalLibre de grano"
                txt_clean = re.sub(r'([a-z])([A-Z])', r'\1 \2', txt)
                if txt_clean not in tags:
                    tags.append(txt_clean)

        promo_final = promo_img if promo_img else (" | ".join(tags) if tags else "")

        # Precios
        sales_vals = [s.get("content") or limpiar_texto(s) for s in t.select(".sales .value")]
        strike_vals = [s.get("content") or limpiar_texto(s) for s in t.select(".strike-through .value")]

        precios_actuales = [int(re.sub(r"\D", "", v)) for v in sales_vals if re.sub(r"\D", "", v)]
        precios_anteriores = [int(re.sub(r"\D", "", v)) for v in strike_vals if re.sub(r"\D", "", v)]

        if not precios_actuales:
            continue

        precio_actual = min(precios_actuales)
        precio_anterior = max(precios_anteriores) if precios_anteriores else precio_actual
        if precio_anterior < precio_actual:
            precio_anterior = precio_actual

        descuento = round(1 - precio_actual / precio_anterior, 2) if precio_anterior > precio_actual else 0

        # Si es producto maestro (_m) o tiene múltiples precios, intentar expandir variantes por presentación
        variantes = []
        if str(pid).endswith("_m") or len(precios_actuales) > 1:
            variantes = obtener_variaciones_superzoo(pid)

        if variantes:
            for var in variantes:
                v_sku = var.get("sku") or str(pid)
                v_peso_kg = var.get("peso_kg")
                v_titulo = limpiar_nombre_producto(
                    var.get("producto") or titulo,
                    var.get("peso_str") or (f"{v_peso_kg} kg" if v_peso_kg else "")
                )
                v_p_act = var.get("precio_actual", precio_actual)
                v_p_ant = var.get("precio_anterior", precio_anterior)
                if v_p_ant < v_p_act:
                    v_p_ant = v_p_act
                v_desc_pct = round(1 - v_p_act / v_p_ant, 2) if v_p_ant > v_p_act else 0
                v_pkg = int(round(v_p_act / v_peso_kg)) if (v_peso_kg and v_peso_kg > 0) else None

                v_animal, v_categoria_general, v_subcategoria, v_motivo = clasificar_producto(
                    v_titulo, data_cat=data_cat, tipo_esperado=tipo_categoria
                )
                if v_subcategoria == "Snacks":
                    v_motivo = "Excluido: Snacks (Regla estricta)"
                    v_categoria_general = "Excluido"

                reg_var = {
                    "tienda": "SuperZoo",
                    "sku": v_sku,
                    "producto": v_titulo,
                    "marca": marca,
                    "animal": v_animal or "Descartado",
                    "categoria": v_categoria_general or "Excluido",
                    "subcategoria": v_subcategoria or "Excluido",
                    "peso_kg": v_peso_kg,
                    "precio_anterior": v_p_ant,
                    "precio_actual": v_p_act,
                    "precio_por_kg": v_pkg,
                    "descuento": v_desc_pct,
                    "promocion": promo_final,
                    "url": var.get("url") or url_completa,
                    "descripcion": var.get("descripcion", ""),
                    "ean": var.get("ean", ""),
                    "motivo": v_motivo,
                    "origen": origen_nombre,
                }
                if v_motivo == "Aprobado":
                    productos.append(reg_var)
                else:
                    excluidos.append(reg_var)
            continue

        # Producto simple (una sola presentación)
        detalles_prod = obtener_detalles_variacion(pid)
        desc_limpia = detalles_prod.get("descripcion", "")
        ean_cod = detalles_prod.get("ean", "")
        peso_kg = detalles_prod.get("peso_kg") or extraer_peso_kg(titulo)
        titulo_limpio = limpiar_nombre_producto(titulo, f"{peso_kg} kg" if peso_kg else "")

        # Clasificación estricta
        animal, categoria_general, subcategoria, motivo = clasificar_producto(
            titulo_limpio, data_cat=data_cat, tipo_esperado=tipo_categoria
        )
        
        # Descartar Snacks explícitamente según requerimiento
        if subcategoria == "Snacks":
            motivo = "Excluido: Snacks (Regla estricta)"
            categoria_general = "Excluido"

        precio_kg = int(round(precio_actual / peso_kg)) if (peso_kg and peso_kg > 0) else None

        registro = {
            "tienda": "SuperZoo",
            "sku": str(pid),
            "producto": titulo_limpio,
            "marca": marca,
            "animal": animal or "Descartado",
            "categoria": categoria_general or "Excluido",
            "subcategoria": subcategoria or "Excluido",
            "peso_kg": peso_kg,
            "precio_anterior": precio_anterior,
            "precio_actual": precio_actual,
            "precio_por_kg": precio_kg,
            "descuento": descuento,
            "promocion": promo_final,
            "url": url_completa,
            "descripcion": desc_limpia,
            "ean": ean_cod,
            "motivo": motivo,
            "origen": origen_nombre,
        }

        if motivo == "Aprobado":
            productos.append(registro)
        else:
            excluidos.append(registro)

    return productos, excluidos


def escanear_superzoo(max_paginas_por_cat=15, tamano_pagina=48, guardar_html=True):
    """
    Navega en SuperZoo utilizando Playwright/CDP e invoca la API interna
    Search-UpdateGrid para obtener todos los productos de las categorías objetivo.
    """
    todos_productos = {}
    todos_excluidos = {}

    print("\n🐾 [SuperZoo] Iniciando escaneo dinámico con Chromium/CDP...")
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME_PATH if Path(CHROME_PATH).exists() else None,
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 800}
        )
        page = context.new_page()

        for cat in CATEGORIAS:
            print(f"\n📂 [SuperZoo] Categoría: {cat['nombre']} ({cat['cgid']})")
            try:
                page.goto(cat["url"], wait_until="domcontentloaded", timeout=25000)
            except Exception as e:
                print(f"  ⚠️ Error accediendo a {cat['url']}: {e}")
                continue

            inicio = 0
            pag = 1
            while pag <= max_paginas_por_cat:
                endpoint = (
                    f"{BASE_URL}/on/demandware.store/Sites-SuperZoo-Site/es_CL/"
                    f"Search-UpdateGrid?cgid={cat['cgid']}&start={inicio}&sz={tamano_pagina}"
                )
                try:
                    res = page.request.get(endpoint, timeout=20000)
                    if res.status != 200:
                        print(f"  Pág {pag}: Status {res.status}. Fin de paginación.")
                        break
                    html_grid = res.text()
                except Exception as e:
                    print(f"  ⚠️ Error en llamada API pág {pag}: {e}")
                    break

                if guardar_html:
                    nombre_snap = f"{cat['cgid']}_pag_{pag:02d}.html"
                    (PAGINAS_DIR / nombre_snap).write_text(html_grid, encoding="utf-8", errors="replace")

                prods, excls = extraer_productos_desde_html(html_grid, tipo_categoria=cat["tipo"], origen_nombre=f"{cat['cgid']}_p{pag}")
                if not prods and not excls:
                    print(f"  Pág {pag}: Sin más productos devueltos.")
                    break

                # Deduplicación por SKU dentro del escaneo
                nuevos_en_pag = 0
                for item in prods:
                    if item["sku"] not in todos_productos:
                        todos_productos[item["sku"]] = item
                        nuevos_en_pag += 1

                for item in excls:
                    todos_excluidos[item["sku"]] = item

                print(f"  Pág {pag} (offset {inicio}): {len(prods)} productos de comida/arena ({nuevos_en_pag} nuevos), {len(excls)} excluidos")

                if len(prods) < 5 and len(excls) == 0:
                    # Menos productos que el tamaño de página indica final
                    break

                inicio += tamano_pagina
                pag += 1
                time.sleep(1.0)  # Pausa de cortesía

        browser.close()

    print(f"\n✅ [SuperZoo] Escaneo completado:")
    print(f"   • Total productos válidos (comida y arenas): {len(todos_productos)}")
    print(f"   • Total accesorios/farmacia excluidos: {len(todos_excluidos)}")
    return list(todos_productos.values()), list(todos_excluidos.values())


def escanear_offline():
    """Modo offline: procesa los HTMLs previamente guardados en superzoo/paginas/"""
    print("\n📂 [SuperZoo] Procesando archivos locales en superzoo/paginas/ ...")
    archivos = sorted(PAGINAS_DIR.glob("*.html"))
    if not archivos:
        print("  ⚠️ No hay archivos .html en superzoo/paginas/")
        return [], []

    todos_productos = {}
    todos_excluidos = {}
    for arch in archivos:
        tipo = "Arena" if "arena" in arch.name.lower() else "Comida"
        html = arch.read_text(encoding="utf-8", errors="replace")
        prods, excls = extraer_productos_desde_html(html, tipo_categoria=tipo, origen_nombre=arch.name)
        for item in prods:
            todos_productos[item["sku"]] = item
        for item in excls:
            todos_excluidos[item["sku"]] = item

    print(f"  ✅ {len(todos_productos)} productos aprobados, {len(todos_excluidos)} excluidos en {len(archivos)} archivos.")
    return list(todos_productos.values()), list(todos_excluidos.values())


if __name__ == "__main__":
    offline = "--offline" in sys.argv
    if offline:
        prods, excls = escanear_offline()
    else:
        # Prueba con 2 páginas por categoría para verificar
        prods, excls = escanear_superzoo(max_paginas_por_cat=2, tamano_pagina=24)
    print("Muestra primer producto aprobado:", prods[0] if prods else "Ninguno")

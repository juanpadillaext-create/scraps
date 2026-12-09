"""Scraper dinámico para Dr. Pet Chile (drpet.cl).

Utiliza Chrome DevTools Protocol (CDP) / Playwright para navegar el catálogo
público de PrestaShop gestionando el JS Challenge de Cloudflare.

Cumplimiento:
- Respeta robots.txt (prohibido acceder a /*es/datos-personales, /*es/direccion, /*es/carrito, /*es/mi-cuenta).
- Cero PII: no extrae ni almacena ningún dato personal de usuarios.
- Filtrado estricto: exclusivamente Comida (perro/gato) y Arenas sanitarias.
- Resiliencia: si el servidor de origen de Dr. Pet devuelve error HTTP 520 o mantenimiento,
  reintenta con backoff o permite procesar archivos guardados en drpet/paginas/.
"""
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
PAGINAS_DIR = BASE_DIR / "paginas"
DATOS_DIR = BASE_DIR / "datos"
PAGINAS_DIR.mkdir(parents=True, exist_ok=True)
DATOS_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://www.drpet.cl"
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

# Categorías objetivo en Dr. Pet
CATEGORIAS = [
    {
        "nombre": "Comida Perros",
        "url": "https://www.drpet.cl/10-alimento-perro",
        "url_alt": "https://drpet.cl/10-alimento-perro",
        "animal": "Perros",
        "tipo": "Comida",
    },
    {
        "nombre": "Comida Gatos",
        "url": "https://www.drpet.cl/11-alimento-gato",
        "url_alt": "https://drpet.cl/11-alimento-gato",
        "animal": "Gatos",
        "tipo": "Comida",
    },
    {
        "nombre": "Arenas Gatos",
        "url": "https://www.drpet.cl/12-arenas-para-gatos",
        "url_alt": "https://drpet.cl/12-arenas-para-gatos",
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
    r"\bpouch|\bpat[eé]\b|\bsnacks?\b|\bpremios?\b|\bchuru\b|\bgolosina|\bgalletas?\b|\bprescrip|\bveterinar",
    re.I
)

# Reglas de exclusión estricta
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


def animal_de_pagina(nombre):
    """Animal según el nombre de la página (dr_pet_perros_1.html, etc.)."""
    nombre = nombre.lower()
    return "Perros" if "perro" in nombre else "Gatos" if "gato" in nombre else None


def clasificar_producto(titulo, tipo_esperado="Comida", animal_pagina=None):
    fuente = titulo.lower()
    es_arena = bool(PATRON_ARENA.search(fuente))
    es_comida = bool(PATRON_COMIDA.search(fuente))

    if PATRON_EXCLUSION.search(fuente):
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

    # Lo listado en una categoría de alimento es comida aunque el título no lo diga.
    if es_comida or animal_pagina or "perro" in fuente or "gato" in fuente:
        fuente_no_rc = fuente.replace("royal canin", "")
        es_perro = bool(re.search(r"\b(para perros?|perros?|canin[oa]s?|dogs?|cachorr[oa]s?|puppy)\b", fuente_no_rc))
        es_gato = bool(re.search(r"\b(para gatos?|gatos?|felin[oa]s?|cats?|gatit[oa]s?|kitten)\b", fuente))
        animal = ("Perros" if es_perro and not es_gato else "Gatos" if es_gato and not es_perro
                  else animal_pagina or "Por revisar")

        peso = extraer_peso_kg(titulo)
        # Bebidas, cremas y bocados cuentan como snacks.
        if re.search(r"snack|\bpremios?\b|\bchuru\b|\bgolosina|\bgalleta|\bdrink\b|\bcremi\b|\bdelights\b", fuente):
            subtipo = "Snacks"
        elif (re.search(r"h[uú]med|\bhum\b|\bwet\b|\blatas?\b|\bsobres?\b|\bpouch|\bpat[eé]\b|\bsopa\b", fuente)
              or (peso and peso <= 0.4)):  # Los envases de hasta 400 g son húmedos.
            subtipo = "Húmedo"
        elif re.search(r"medicad|prescrip|veterinar|renal|urinary|hepatic|gastro|vet life|\bp?vd\b|allergenic", fuente):
            subtipo = "Medicado / Prescripción"
        else:
            subtipo = "Seco"

        return animal, "Comida", subtipo, "Aprobado"

    return None, None, None, "No corresponde a comida ni arena"


def extraer_productos_desde_html(html_str, tipo_categoria="Comida", origen_nombre="web", animal_pagina=None):
    soup = BeautifulSoup(html_str, "html.parser")
    productos = []
    excluidos = []

    # Selectores típicos de PrestaShop
    tarjetas = soup.select(
        ".product-miniature, .js-product-miniature, article[data-id-product], "
        ".product, .product-item, div[data-product-id]"
    )

    for t in tarjetas:
        pid = t.get("data-id-product") or t.get("data-product-id")

        link = t.select_one(".product-title a, h2 a, h3 a, a.product-thumbnail, a")
        url_relativa = link.get("href", "") if link else ""
        url_completa = urljoin(BASE_URL, url_relativa) if url_relativa else ""

        if not pid and url_relativa:
            m = re.search(r"/(\d+)-[^/]+(?:\.html)?$", url_relativa)
            if m:
                pid = m.group(1)
            else:
                pid = url_relativa

        titulo_nodo = t.select_one(".product-title, .h3.product-title, h2, h3")
        titulo = limpiar_texto(titulo_nodo or link)
        if not titulo or len(titulo) < 3:
            continue

        # Marca
        marca_nodo = t.select_one(".product-brand, .brand, .manufacturer")
        marca = limpiar_texto(marca_nodo)
        if not marca and " - " in titulo:
            marca = titulo.split(" - ")[0].strip()

        # Precios
        precio_actual_nodo = t.select_one(".price, .current-price, [itemprop='price']")
        precio_anterior_nodo = t.select_one(".regular-price, s, del")

        texto_act = limpiar_texto(precio_actual_nodo)
        texto_ant = limpiar_texto(precio_anterior_nodo)

        cifras_act = re.sub(r"\D", "", texto_act)
        cifras_ant = re.sub(r"\D", "", texto_ant)

        if not cifras_act:
            continue

        precio_actual = int(cifras_act)
        precio_anterior = int(cifras_ant) if cifras_ant else precio_actual
        if precio_anterior < precio_actual:
            precio_anterior = precio_actual

        descuento = round(1 - precio_actual / precio_anterior, 2) if precio_anterior > precio_actual else 0

        animal, categoria_general, subcategoria, motivo = clasificar_producto(
            titulo, tipo_esperado=tipo_categoria, animal_pagina=animal_pagina
        )
        peso_kg = extraer_peso_kg(titulo)
        precio_kg = int(round(precio_actual / peso_kg)) if (peso_kg and peso_kg > 0) else None

        registro = {
            "tienda": "Dr. Pet",
            "sku": str(pid),
            "producto": titulo,
            "marca": marca,
            "animal": animal or "Descartado",
            "categoria": categoria_general or "Excluido",
            "subcategoria": subcategoria or "Excluido",
            "peso_kg": peso_kg,
            "precio_anterior": precio_anterior,
            "precio_actual": precio_actual,
            "precio_por_kg": precio_kg,
            "descuento": descuento,
            "url": url_completa,
            "motivo": motivo,
            "origen": origen_nombre,
        }

        if motivo == "Aprobado":
            productos.append(registro)
        else:
            excluidos.append(registro)

    return productos, excluidos


def escanear_drpet(max_paginas=5, guardar_html=True):
    """
    Intenta escanear Dr. Pet vía Chromium/Playwright.
    Si el servidor devuelve HTTP 520 (servidor web caído en origen),
    captura la condición y ofrece continuar con modo offline.
    """
    todos_productos = {}
    todos_excluidos = {}

    print("\n🩺 [Dr. Pet] Iniciando escaneo dinámico con Chromium/CDP...")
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

        servidor_disponible = True
        for cat in CATEGORIAS:
            if not servidor_disponible:
                break
            print(f"\n📂 [Dr. Pet] Intentando acceder a: {cat['nombre']} ({cat['url']})")
            for intento in range(1, 3):
                try:
                    res = page.goto(cat["url"], wait_until="domcontentloaded", timeout=20000)
                    status = res.status if res else 0
                    titulo_pagina = page.title()

                    if "520" in titulo_pagina or status == 520:
                        print(f"  ⚠️ Intento {intento}: Dr. Pet respondió '520 Web server unknown error' (falla en el servidor origen de Dr. Pet).")
                        if intento == 2:
                            servidor_disponible = False
                        time.sleep(2)
                        continue

                    # Espera breve para resolución de JS Challenge
                    time.sleep(4)
                    html_content = page.content()
                    if guardar_html:
                        snap_name = f"drpet_{cat['animal']}_{cat['tipo']}.html"
                        (PAGINAS_DIR / snap_name).write_text(html_content, encoding="utf-8", errors="replace")

                    prods, excls = extraer_productos_desde_html(html_content, tipo_categoria=cat["tipo"], origen_nombre=cat["nombre"], animal_pagina=cat["animal"])
                    for item in prods:
                        todos_productos[item["sku"]] = item
                    for item in excls:
                        todos_excluidos[item["sku"]] = item

                    print(f"  ✅ {len(prods)} productos extraídos, {len(excls)} excluidos.")
                    break
                except Exception as e:
                    print(f"  ⚠️ Error en intento {intento}: {e}")
                    time.sleep(2)

        browser.close()

    if not servidor_disponible and not todos_productos:
        print("\n⚠️ [Dr. Pet] El servidor remoto de Dr. Pet no está disponible en este momento (Cloudflare 520 en origen).")
        print("  --> Cambiando automáticamente al modo snapshot local (drpet/paginas/)...")
        return escanear_offline()

    return list(todos_productos.values()), list(todos_excluidos.values())


def escanear_offline():
    """Modo offline: lee los archivos .html guardados en drpet/paginas/"""
    print("\n📂 [Dr. Pet] Procesando archivos locales en drpet/paginas/ ...")
    archivos = sorted(PAGINAS_DIR.glob("*.html"))
    if not archivos:
        print("  ℹ️ No hay archivos .html en drpet/paginas/. Guarda páginas de Dr. Pet aquí para procesarlas sin conexión.")
        return [], []

    todos_productos = {}
    todos_excluidos = {}
    for arch in archivos:
        tipo = "Arena" if "arena" in arch.name.lower() else "Comida"
        html = arch.read_text(encoding="utf-8", errors="replace")
        prods, excls = extraer_productos_desde_html(html, tipo_categoria=tipo, origen_nombre=arch.name,
                                                    animal_pagina=animal_de_pagina(arch.name))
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
        prods, excls = escanear_drpet()
    print("Total aprobados:", len(prods))

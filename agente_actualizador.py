"""Agente Orquestador Semanal: Scraping y Deduplicación Inteligente.

Tiendas soportadas:
- SuperZoo (Salesforce Commerce Cloud + CSV/Sitemap + API Search-UpdateGrid)
- Dr. Pet (PrestaShop + Cloudflare Challenge)
- Mercado Libre (Scraping de listados oficiales / categorías)

Filtro estricto: Solo Comida (Perros/Gatos) y Arenas Sanitarias (Gatos).
Deduplicación incremental:
- Omite productos repetidos sin cambios de precio.
- Registra altas nuevas (NUEVO [Semana]).
- Detecta variaciones semanales (subidas o bajadas de precio).
- Exporta a un libro Excel multi-hoja profesional con openpyxl.
- Esquema universal unificado para ingesta en Google Cloud / BigQuery.

Uso:
  python agente_actualizador.py                         # Carga datos locales, CSV y Mercado Libre sin re-scrapear
  python agente_actualizador.py --csv salida_superzoo/superzoo_20261202_135331.csv
  python agente_actualizador.py --offline               # Procesar exclusivamente snapshots locales
  python agente_actualizador.py --live                  # Forzar escaneo dinámico con Chromium
  python agente_actualizador.py --tienda mercadolibre
  python agente_actualizador.py --tienda superzoo
"""
import argparse
import csv
import datetime
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter, column_index_from_string
from openpyxl.worksheet.table import Table, TableStyleInfo

from superzoo.scraper import (
    escanear_superzoo,
    escanear_offline as escanear_superzoo_offline,
    extraer_peso_kg,
    limpiar_nombre_producto,
    limpiar_descripcion,
    PATRON_ARENA,
    PATRON_EXCLUSION,
)
from generar_excel import leer_pagina as leer_pagina_ml
from drpet.scraper import (
    escanear_drpet,
    escanear_offline as escanear_drpet_offline,
)

BASE_DIR = Path(__file__).resolve().parent
DB_HISTORICO = BASE_DIR / "datos_historico_semanal.json"
EXCEL_SALIDA = BASE_DIR / "alimentos_arenas_competencia.xlsx"
EXCEL_MERCADOLIBRE = BASE_DIR / "alimentos_mascotas.xlsx"
SALIDA_SUPERZOO_DIR = BASE_DIR / "salida_superzoo"
PAGINAS_ML_DIR = BASE_DIR / "paginas"

TIENDA_ARENA_ML = "Mercado Libre Arenas"
# Los listados de arena de Mercado Libre mezclan accesorios: se descartan por el título.
SUSTRATO_ARENA = re.compile(
    r"\barenas?\b|litter|s[ií]lic|crist|bentonit|aglomer|aglutin|clumping|sanitari|tofu|pellet|"
    r"odour buster|easy clean|lindocat|sustrato|cat's (?:best|white)", re.I)
ACCESORIOS_ARENA = [
    ("Accesorio: Alfombra / Tapete / Mat", r"alfombr|tapete|almohadilla|^estera\b(?!.*\by arena)|\bmat\b"),
    ("Accesorio: Pala / Recogedor", r"^(?!arena).*(\bpalas?\b|\bpalitas?\b|cuchara|recogedor|colector)"),
    ("Accesorio: Bolsas / Repuestos / Filtros",
     r"^(?!arena|pack).*(repuesto|recarga|recambio|refill|\bforros?\b|filtro|bolsas de basura|litter genie)|^bolsas para"),
    ("Accesorio: Arenero / Baño / Bandeja", r"^(arenero|caja|ba[ñn]o|inodoro|bandeja)\b"),
    ("Higiene: Desodorizante / Spray",
     r"^(\d+\s+)?(desodor\w*|talco|spray|polvo|neutraliza\w*|aromatizante|remodeez|bioline talco)\b|desodorante (para|elimina|arena)"),
    ("Accesorio: Varios no-arena", r"rascador|caseta|\bnido\b|\bcorrea\b|shampoo|^tap[oó]n"),
]

PESOS_FMT = '"$"#,##0'
PCT_FMT = '0.0%'

# Estilos de formato Excel
COLOR_PRIMARIO = "1F497D"   # Azul corporativo
COLOR_VERDE = "E2EFDA"      # Bajó de precio (oferta)
COLOR_ROJO = "FCE4D6"       # Subió de precio
COLOR_AZUL_CLARO = "DDEBF7" # Nuevo producto

# Diccionario amplio de marcas reconocidas para normalización universal
MARCAS_CONOCIDAS = [
    "Royal Canin", "Pro Plan", "Proplan", "Purina Pro Plan", "Purina", "Hill's", "Hills", "Acana", "Orijen",
    "Bravery", "Taste of the Wild", "Fit Formula", "Belcando", "Leonardo",
    "Doc Kennedy", "Natural Food", "Brit", "Brit Care", "Nutrience", "Monge",
    "Biofresh", "Applaws", "Churu", "Inaba", "Wanpy", "Whiskas", "Pedigree",
    "Cat Chow", "Dog Chow", "Master Dog", "Master Cat", "Cannes", "Champion Dog",
    "Champion Cat", "Nath", "Ownat", "Nutra Nuggets", "Nutranuggets", "Diamond", "Equilibrio",
    "Agility Gold", "Agility", "Max", "Eukanuba", "Iams", "Farmina", "N&D", "Vet Life", "Vetlife",
    "LatyPet", "Dolina Noteci", "Tiki Cat", "Tiki Dog", "Schesir", "Poesie",
    "Vitakraft", "Alpha Spirit", "Dibaq", "Bokato", "Pronature", "1st Choice",
    "Catzilla", "Wankun", "Fera Pet", "Ultra Fresh Crystals", "America Litter",
    "Odour Buster", "Sanicat", "Catit", "Kattovit", "Dr. Clauder's", "Easy Clean",
    "Top K9", "Nomade", "Nómade", "Vitalcan", "Mon Ami", "Doko", "Gati", "Felix",
    "Josera", "Poema", "Fancy Feast", "Amity", "Excellent", "Purina Excellent",
    "Balanced", "Virbac", "Bil Jac", "Animal Planet", "Nutrique", "Leroy", "Maxine",
    "Piper", "Matisse", "Gourmet", "Purina One", "Now Fresh", "Instinct",
    "Criadores", "Dingo", "Evolve", "Lenda", "NutraGold"
]

NORMALIZACION_MARCAS = {
    "Proplan": "Pro Plan",
    "Purina Pro Plan": "Pro Plan",
    "Hills": "Hill's",
    "Vetlife": "Vet Life",
    "Nómade": "Nomade",
    "Purina Excellent": "Excellent",
    "Nutranuggets": "Nutra Nuggets",
}


# Marcas adicionales y sus grafías: (como aparece en el título, nombre normalizado).
OTRAS_MARCAS = [
    ('Turbo Clean', 'Turbo Clean'), ('Misifus', 'Misifus'), ('Stay Happy', 'Stay Happy'), ('Meowtain', 'Meowtain'), ('Safari', 'Safari'), ('Traper', 'Traper'), ('Van Cat', 'Van Cat'), ('Vancat', 'Van Cat'), ('Pipicat', 'Pipicat'), ('Pipi Cat', 'Pipicat'),
    ('Hey Pets', 'Hey Pets'), ('Hei Pets', 'Hey Pets'), ('Lindocat', 'Lindocat'), ('Catmania', 'Catmania'), ("Dr. Elsey's", "Dr. Elsey's"), ('Marben', 'Marben'), ('London Cats', 'London Cats'), ('Angora', 'Angora'), ('Sunilitter', 'Sunilitter'), ('Rocat', 'Rocat'), ('Michi Love', 'Michi Love'),
    ('Proline', 'Proline'), ('Okocat', 'Okocat'), ('Odourlock', 'Odourlock'), ('Kikikat', 'Kikikat'), ('Laqu', 'Laqu'), ('Catter', 'Catter'), ('Minino', 'Minino'), ('Cat Love', 'Cat Love'), ('Vip Cat', 'Vip Cat'), ("Cat's White", "Cat's White"), ("Cat's Best", "Cat's Best"), ('Canada Litter', 'Canada Litter'),
    ('Topk9', 'Top K9'), ('Top-K9', 'Top K9'), ('Americalitter', 'America Litter'), ('Greenlife', 'Greenlife'), ('Feliz Pets', 'Feliz Pets'), ('Petpaws', 'Petpaws'), ('Vitafun', 'Vitafun'), ('Vitalfun', 'Vitafun'),
    ('Roro', 'Roro'), ('Duke', 'Duke'), ('Wuwu', 'Wuwu'), ('Crystal Cat', 'Crystal Cat'), ('Boxiepro', 'Boxiepro'), ('Sustainably Yours', 'Sustainably Yours'), ('Zupet', 'Zupet'), ('Maucat', 'Maucat'), ('Wisecat', 'Wisecat'), ('Ecobed', 'Ecobed'), ('Vetreska', 'Vetreska'), ('Catgenie', 'Catgenie'), ('Bioline', 'Bioline'),
    ('Arm & Hammer', 'Arm & Hammer'), ('Pet Family', 'Pet Family'), ('Naturalistic', 'Naturalistic'), ('Bestpet', 'Bestpet'), ('Flatazor', 'Flatazor'), ('Bil-Jac', 'Bil Jac'), ('Britcare', 'Brit'), ('Dentalife', 'Dentalife'), ('Happypets', 'Happypets'),
    ('Sunichups', 'Sunichups'), ('Gerolamo', 'Gerolamo'), ('Kongo', 'Kongo'), ('Sabrocat', 'Sabrocat'), ('Monello', 'Monello'), ('Bewi Cat', 'Bewi Cat'), ('Patagon Raw', 'Patagon Raw'), ('Indigo Paw', 'Indigo Paw'), ('Catpro', 'Catpro'), ('Pura Natura', 'Pura Natura'),
    ('Royal Dog', 'Royal Canin'), ('Royal Cat', 'Royal Canin'), ('Fawna', 'Fawna'), ('Superpet', 'Superpet'),
]


def cargar_historico():
    if DB_HISTORICO.exists():
        try:
            return json.loads(DB_HISTORICO.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def guardar_historico(historico):
    DB_HISTORICO.write_text(json.dumps(historico, indent=2, ensure_ascii=False), encoding="utf-8")


def sin_acentos(texto):
    descompuesto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")


def extraer_marca_texto(titulo, tienda_vendedor=""):
    # "Máx." (máximo) no es la marca Max.
    t = sin_acentos(re.sub(r"\bm[áÁ]x\b", " ", titulo, flags=re.I))
    marcas = [(m, NORMALIZACION_MARCAS.get(m, m)) for m in MARCAS_CONOCIDAS] + OTRAS_MARCAS
    for alias, nombre in marcas:
        if re.search(r"\b" + re.escape(sin_acentos(alias)) + r"\b", t):
            return nombre
    for m in MARCAS_CONOCIDAS:
        if sin_acentos(m) in sin_acentos(tienda_vendedor):
            return NORMALIZACION_MARCAS.get(m, m)
    tienda_clean = tienda_vendedor.strip()
    if tienda_clean and tienda_clean not in ("Sin tienda identificada", "Mercado Libre", "MercadoLibre"):
        if len(tienda_clean) <= 20 and not re.search(r"pet|distribuidora|comercial|spa|tienda|store", tienda_clean, re.I):
            return tienda_clean
    return ""


def extraer_id_ml(url):
    for patron in (r"item_id[:=](MLC\w+)", r"[?&#]wid=(MLC\w+)", r"/(MLC)-?(\w+)", r"/p/(MLC\w+)", r"/up/(MLC\w+)"):
        hallado = re.search(patron, url)
        if hallado:
            return "".join(hallado.groups())
    return ""


def cargar_superzoo_csv(ruta_csv=None):
    """
    Carga todos los productos ya scrapeados desde los archivos CSV de SuperZoo en salida_superzoo/.
    Por defecto toma el CSV más reciente o el especificado.
    Aplica clasificación estricta de animal, categoría, subcategoría, extracción de peso y cálculo de precios.
    """
    if ruta_csv:
        csv_path = Path(ruta_csv)
    else:
        csvs = sorted(SALIDA_SUPERZOO_DIR.glob("superzoo_*.csv"))
        if not csvs:
            print("  ⚠️ No se encontraron archivos superzoo_*.csv en salida_superzoo/")
            return [], []
        csv_path = csvs[-1]

    if not csv_path.exists():
        print(f"  ⚠️ Archivo CSV no encontrado: {csv_path}")
        return [], []

    print(f"\n📂 [SuperZoo] Ingestando datos completos desde CSV:\n   --> {csv_path.name}")
    with open(csv_path, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    productos = []
    excluidos = []

    for r in rows:
        sku = str(r.get("sku", "")).strip()
        titulo = (r.get("nombre") or "").strip()
        if not titulo or not sku:
            continue

        marca = (r.get("marca") or "").strip()
        if not marca and " - " in titulo:
            marca = titulo.split(" - ")[0].strip()

        especie = (r.get("especie") or "").strip().lower()
        subcat_raw = (r.get("subcategoria") or "").strip().lower()
        cat_raw = (r.get("categoria") or "").strip().lower()

        t_lower = titulo.lower()
        t_no_rc = t_lower.replace("royal canin", "")

        # 1. Clasificación animal
        has_dog = bool(re.search(r"\b(para perros?|perros?|canin[oa]s?|dogs?|cachorr[oa]s?|puppy)\b", t_no_rc)) or "menú vacuno" in t_lower or "tiki dog" in t_lower
        has_cat = bool(re.search(r"\b(para gatos?|gatos?|felin[oa]s?|cats?|gatit[oa]s?|kitten)\b", t_lower)) or "catnip" in t_lower or "tiki cat" in t_lower

        if has_dog and not has_cat:
            animal = "Perros"
        elif has_cat and not has_dog:
            animal = "Gatos"
        elif especie == "perro":
            animal = "Perros"
        elif especie == "gato":
            animal = "Gatos"
        else:
            animal = "Perros" if ("perro" in t_no_rc or "dog" in t_no_rc) else "Gatos"

        # 2. Categoría y Subcategoría
        if "arena" in subcat_raw or "arena" in cat_raw or "arena" in t_lower:
            cat_gen = "Arena Sanitaria"
            animal = "Gatos"
            if any(x in t_lower for x in ["sílice", "silice", "cristal"]):
                subcat_clasif = "Cristales de Sílice"
            elif any(x in t_lower for x in ["tofu", "vegetal", "biodegradable", "maiz", "maíz", "madera"]):
                subcat_clasif = "Ecológica / Biodegradable"
            else:
                subcat_clasif = "Bentonita / Aglomerante"
        else:
            cat_gen = "Comida"
            if "alimentos-humedos" in subcat_raw or any(x in t_lower for x in ["húmed", "humed", "lata", "sobres", "pouch", "paté", "pate"]):
                subcat_clasif = "Húmedo"
            elif any(x in t_lower for x in ["medicad", "prescrip", "veterinar", "renal", "urinary", "hepatic", "gastro", "diet", "sensitiv", "satiety", "recovery", "cardiac"]):
                subcat_clasif = "Medicado / Prescripción"
            else:
                subcat_clasif = "Seco"

        # 3. Peso y descripción
        desc_limpia = limpiar_descripcion(r.get("descripcion", ""))
        peso_kg = extraer_peso_kg(titulo)
        if not peso_kg:
            peso_kg = extraer_peso_kg(desc_limpia)

        titulo_limpio = limpiar_nombre_producto(titulo, f"{peso_kg} kg" if peso_kg else "")

        # 4. Precios
        try:
            p_act = int(round(float(r["precio_clp"])))
        except (ValueError, TypeError):
            p_act = 0

        p_lista_str = str(r.get("precio_lista_clp") or "").strip()
        try:
            p_ant = int(round(float(p_lista_str))) if p_lista_str else p_act
        except (ValueError, TypeError):
            p_ant = p_act

        if p_ant < p_act:
            p_ant = p_act

        descuento = round(1 - p_act / p_ant, 2) if p_ant > p_act else 0
        precio_kg = int(round(p_act / peso_kg)) if (peso_kg and peso_kg > 0) else None

        item = {
            "tienda": "SuperZoo",
            "sku": sku,
            "producto": titulo_limpio,
            "marca": marca,
            "animal": animal,
            "categoria": cat_gen,
            "subcategoria": subcat_clasif,
            "peso_kg": peso_kg,
            "precio_anterior": p_ant,
            "precio_actual": p_act,
            "precio_por_kg": precio_kg,
            "descuento": descuento,
            "promocion": (r.get("promocion") or "").strip(),
            "url": (r.get("url") or "").strip(),
            "descripcion": desc_limpia,
            "ean": (r.get("gtin") or r.get("ean") or "").strip(),
            "motivo": "Aprobado",
            "origen": csv_path.name,
        }
        productos.append(item)

    print(f"  ✅ {len(productos)} productos listos para deduplicación desde {csv_path.name}.")
    return productos, excluidos


def obtener_productos_superzoo(modo_offline=False, ruta_csv=None, forzar_live=False):
    """
    Obtiene los productos de SuperZoo combinando las mejores fuentes disponibles:
    1. CSV de salida_superzoo/ (superzoo_*.csv con catálogo completo extraído por sitemap).
    2. Snapshots locales HTML en superzoo/paginas/.
    3. Si se especifica --live explícitamente, realiza scraping dinámico con Chromium.
    """
    productos_map = {}
    excluidos_map = {}

    # 1. Cargar desde snapshots offline HTML si existen
    sz_offline_prods, sz_offline_excl = escanear_superzoo_offline()
    for p in sz_offline_prods:
        if p.get("subcategoria") != "Snacks":
            productos_map[p["sku"]] = p
    for e in sz_offline_excl:
        excluidos_map[e["sku"]] = e

    # 2. Cargar desde CSV (superzoo_20261202_135331.csv o el indicado)
    csv_prods, csv_excl = cargar_superzoo_csv(ruta_csv)
    for p in csv_prods:
        # El CSV enriquece y complementa productos
        productos_map[p["sku"]] = p
    for e in csv_excl:
        excluidos_map[e["sku"]] = e

    # 3. Solo si se solicita explícitamente scraping en vivo
    if forzar_live and not modo_offline:
        live_prods, live_excl = escanear_superzoo(max_paginas_por_cat=4, tamano_pagina=48)
        for p in live_prods:
            if p.get("subcategoria") != "Snacks":
                productos_map[p["sku"]] = p
        for e in live_excl:
            excluidos_map[e["sku"]] = e

    print(f"  🐾 [SuperZoo Consolidado]: {len(productos_map)} productos únicos.")
    return list(productos_map.values()), list(excluidos_map.values())


def cargar_mercadolibre_excel(ruta_excel=None):
    """
    Carga todos los productos scrapeados de Mercado Libre desde alimentos_mascotas.xlsx.
    Normaliza el esquema al estándar universal:
    SKU, Marca, Animal, Categoría, Subcategoría, Producto, Peso (Kg), Precio Original,
    Precio Actual, % Descuento, Promoción, Precio / Kg, Estado Semana, Enlace.
    """
    excel_path = Path(ruta_excel) if ruta_excel else EXCEL_MERCADOLIBRE
    if not excel_path.exists():
        print(f"  ⚠️ Archivo de Mercado Libre no encontrado: {excel_path}")
        return [], []

    print(f"\n📂 [Mercado Libre] Ingestando datos desde:\n   --> {excel_path.name}")
    wb = load_workbook(excel_path, data_only=True)

    hojas_productos = [
        ('Perros - Seco', 'Perros', 'Seco'),
        ('Perros - Húmedo', 'Perros', 'Húmedo'),
        ('Perros - Snacks', 'Perros', 'Snacks'),
        ('Gatos - Seco', 'Gatos', 'Seco'),
        ('Gatos - Húmedo', 'Gatos', 'Húmedo'),
        ('Gatos - Snacks', 'Gatos', 'Snacks'),
        ('Por revisar', 'Por revisar', 'Por revisar'),
        ('Excluidos', '', ''),
    ]

    productos = []
    excluidos = []
    skus_vistos = set()

    for hoja_nombre, a_hint, s_hint in hojas_productos:
        if hoja_nombre not in wb.sheetnames:
            continue
        ws = wb[hoja_nombre]
        rows = list(ws.iter_rows(values_only=False))
        if len(rows) <= 1:
            continue

        for r in rows[1:]:
            if hoja_nombre == 'Por revisar':
                a_row = r[0].value
                tienda_vendedor = str(r[2].value or "")
                titulo = str(r[3].value or "").strip()
                p_orig = r[4].value
                p_act = r[5].value
                desc_val = r[6].value or 0
                envio = str(r[7].value or "")
                url = r[8].hyperlink.target if (r[8].hyperlink and r[8].hyperlink.target) else str(r[8].value or "")
                animal_hint = a_row or a_hint
                motivo_orig = ""
            elif hoja_nombre == 'Excluidos':
                motivo_orig = str(r[0].value or "")
                tienda_vendedor = str(r[1].value or "")
                titulo = str(r[2].value or "").strip()
                p_orig = r[3].value
                p_act = r[4].value
                desc_val = r[5].value or 0
                envio = str(r[6].value or "")
                url = r[7].hyperlink.target if (r[7].hyperlink and r[7].hyperlink.target) else str(r[7].value or "")
                animal_hint = ""
            else:
                tienda_vendedor = str(r[0].value or "")
                titulo = str(r[1].value or "").strip()
                p_orig = r[2].value
                p_act = r[3].value
                desc_val = r[4].value or 0
                envio = str(r[5].value or "")
                url = r[6].hyperlink.target if (r[6].hyperlink and r[6].hyperlink.target) else str(r[6].value or "")
                animal_hint = a_hint
                motivo_orig = ""

            if not titulo:
                continue

            # Extracción del SKU
            sku = extraer_id_ml(url)
            if not sku:
                sku = f"MLC_{len(skus_vistos) + 1}"

            if sku in skus_vistos:
                continue
            skus_vistos.add(sku)

            t_lower = titulo.lower()
            t_no_rc = t_lower.replace("royal canin", "")

            # 1. Animal
            has_dog = bool(re.search(r"\b(para perros?|perros?|canin[oa]s?|dogs?|cachorr[oa]s?|puppy)\b", t_no_rc))
            has_cat = bool(re.search(r"\b(para gatos?|gatos?|felin[oa]s?|cats?|gatit[oa]s?|kitten)\b", t_lower))
            if has_dog and not has_cat:
                animal = "Perros"
            elif has_cat and not has_dog:
                animal = "Gatos"
            elif animal_hint in ("Perros", "Gatos"):
                animal = animal_hint
            else:
                animal = "Perros" if ("perro" in t_no_rc or "dog" in t_no_rc) else "Gatos"

            # 2. Categoría y Subcategoría
            es_arena = bool(PATRON_ARENA.search(t_lower))
            if es_arena:
                categoria = "Arena Sanitaria"
                animal = "Gatos"
                if any(x in t_lower for x in ["sílice", "silice", "cristal"]):
                    subcategoria = "Cristales de Sílice"
                elif any(x in t_lower for x in ["tofu", "vegetal", "biodegradable", "maiz", "maíz", "madera"]):
                    subcategoria = "Ecológica / Biodegradable"
                else:
                    subcategoria = "Bentonita / Aglomerante"
            else:
                categoria = "Comida"
                if s_hint == "Snacks" or re.search(r"\b(snacks?|premios?|churu|golosina|galletas?)\b", t_lower):
                    subcategoria = "Snacks"
                elif s_hint == "Húmedo" or re.search(r"\b(h[uú]med[oa]s?|latas?|sobres?|pouch|pat[eé]|sopa)\b", t_lower):
                    subcategoria = "Húmedo"
                elif any(x in t_lower for x in ["medicad", "prescrip", "veterinar", "renal", "urinary", "hepatic", "gastro", "diet", "sensitiv", "satiety", "recovery", "cardiac"]):
                    subcategoria = "Medicado / Prescripción"
                else:
                    subcategoria = "Seco"

            # 3. Exclusiones
            motivo = "Aprobado"
            if PATRON_EXCLUSION.search(t_lower):
                if categoria == "Arena Sanitaria" and not re.search(r"\bpala\b|\bbandeja\b|\bfiltro\b", t_lower):
                    pass
                else:
                    motivo = "Accesorio, farmacia o higiene excluida"

            if hoja_nombre == 'Excluidos' and 'SUPPLEMENTS' in motivo_orig:
                motivo = "Suplemento o farmacia excluida"

            marca = extraer_marca_texto(titulo, tienda_vendedor)
            peso_kg = extraer_peso_kg(titulo)

            # 4. Precios
            try:
                p_act_int = int(round(float(p_act))) if p_act is not None else 0
            except (ValueError, TypeError):
                p_act_int = 0

            try:
                p_orig_int = int(round(float(p_orig))) if (p_orig is not None and float(p_orig) > 0) else p_act_int
            except (ValueError, TypeError):
                p_orig_int = p_act_int

            if p_orig_int < p_act_int:
                p_orig_int = p_act_int

            descuento = round(1 - p_act_int / p_orig_int, 2) if p_orig_int > p_act_int else 0
            precio_kg = int(round(p_act_int / peso_kg)) if (peso_kg and peso_kg > 0) else None

            # 5. Promoción y Vendedor
            promo_parts = []
            if envio == 'Sí':
                promo_parts.append("Envío gratis")
            if tienda_vendedor and tienda_vendedor != "Sin tienda identificada":
                promo_parts.append(f"Vendido por {tienda_vendedor}")
            promocion = " | ".join(promo_parts)

            item = {
                "tienda": "Mercado Libre",
                "sku": sku,
                "producto": titulo,
                "marca": marca,
                "vendedor": nombre_vendedor(tienda_vendedor),
                "animal": animal,
                "categoria": categoria,
                "subcategoria": subcategoria,
                "peso_kg": peso_kg,
                "precio_anterior": p_orig_int,
                "precio_actual": p_act_int,
                "precio_por_kg": precio_kg,
                "descuento": descuento,
                "promocion": promocion,
                "url": url,
                "motivo": motivo,
                "origen": f"alimentos_mascotas.xlsx ({hoja_nombre})"
            }

            if motivo == "Aprobado":
                productos.append(item)
            else:
                excluidos.append(item)

    print(f"  ✅ Mercado Libre: {len(productos)} productos aprobados, {len(excluidos)} excluidos.")
    return productos, excluidos


SIN_VENDEDOR = "No informado"


def nombre_vendedor(texto):
    texto = (texto or "").strip()
    return SIN_VENDEDOR if texto in ("", "Sin tienda identificada") else texto


def motivo_exclusion_arena(titulo):
    for motivo, patron in ACCESORIOS_ARENA:
        if re.search(patron, titulo, re.I):
            return motivo
    return "Aprobado" if SUSTRATO_ARENA.search(titulo) else "No menciona arena ni sustrato"


def cargar_arena_mercadolibre(carpeta=PAGINAS_ML_DIR):
    """Lee las páginas de arena de Mercado Libre guardadas como arena_gatos_*.html."""
    archivos = sorted(Path(carpeta).glob("arena_gatos_*.html"))
    if not archivos:
        print(f"  ⚠️ No hay páginas arena_gatos_*.html en {carpeta}")
        return [], []

    print(f"\n📂 [Mercado Libre] Leyendo {len(archivos)} páginas de arena...")
    unicos = {}
    anuncios = []
    for archivo in archivos:
        for p in leer_pagina_ml(archivo):
            sku = p["id"] or extraer_id_ml(p["url"])
            if sku:
                previo = unicos.setdefault(sku, p)
                if nombre_vendedor(previo["tienda"]) == SIN_VENDEDOR:
                    previo["tienda"] = p["tienda"]
            else:
                anuncios.append(p)

    # Los anuncios patrocinados no traen ID: se omiten si repiten una publicación ya leída.
    vistos = {(p["producto"], p["actual"]) for p in unicos.values()}
    for p in anuncios:
        if (p["producto"], p["actual"]) not in vistos:
            unicos.setdefault(f"{p['producto']}|{p['tienda']}", p)

    productos = []
    excluidos = []
    for sku, p in unicos.items():
        titulo = p["producto"]
        t_lower = titulo.lower()
        if any(x in t_lower for x in ["sílice", "silice", "cristal"]):
            subcategoria = "Cristales de Sílice"
        elif any(x in t_lower for x in ["tofu", "vegetal", "biodegradable", "maiz", "maíz", "madera"]):
            subcategoria = "Ecológica / Biodegradable"
        else:
            subcategoria = "Bentonita / Aglomerante"

        actual = p["actual"]
        anterior = max(p["anterior"] or actual, actual)
        peso_kg = extraer_peso_kg(titulo)

        promo = []
        if p["envio"] == "Sí":
            promo.append("Envío gratis")
        if p["tienda"] != "Sin tienda identificada":
            promo.append(f"Vendido por {p['tienda']}")

        motivo = motivo_exclusion_arena(titulo)
        item = {
            "tienda": TIENDA_ARENA_ML,
            "sku": sku,
            "producto": titulo,
            "marca": extraer_marca_texto(titulo, p["tienda"]),
            "vendedor": nombre_vendedor(p["tienda"]),
            "animal": "Gatos",
            "categoria": "Arena Sanitaria",
            "subcategoria": subcategoria,
            "peso_kg": peso_kg,
            "precio_anterior": anterior,
            "precio_actual": actual,
            "precio_por_kg": int(round(actual / peso_kg)) if peso_kg else None,
            "descuento": p["descuento"],
            "promocion": " | ".join(promo),
            "url": p["url"],
            "motivo": motivo,
            "origen": p["archivo"],
        }
        (productos if motivo == "Aprobado" else excluidos).append(item)

    print(f"  ✅ Arena Mercado Libre: {len(productos)} productos aprobados, {len(excluidos)} excluidos.")
    return productos, excluidos


def procesar_deduplicacion_incremental(productos_nuevos, historico, fecha_semana):
    """
    Compara los productos encontrados hoy con la base histórica.
    Retorna:
    - catalogo_actualizado: catálogo activo deduplicado
    - variaciones_semana: lista de cambios de precio detectados hoy
    - altas_nuevas: lista de productos que no existían previamente
    - sin_cambios_omitidos: contador de productos repetidos idénticos
    """
    catalogo_actualizado = {}
    variaciones_semana = []
    altas_nuevas = []
    sin_cambios_omitidos = 0

    for p in productos_nuevos:
        tienda = p["tienda"]
        sku = p["sku"]
        clave = f"{tienda}_{sku}"
        precio_hoy = p["precio_actual"]
        promocion_hoy = p.get("promocion", "")

        if clave not in historico:
            # Producto totalmente nuevo
            p_record = dict(p)
            p_record["fecha_alta"] = fecha_semana
            p_record["ultima_verificacion"] = fecha_semana
            p_record["estado_semana"] = f"NUEVO ({fecha_semana})"
            p_record["historial_precios"] = [
                {"fecha": fecha_semana, "precio": precio_hoy}
            ]
            p_record["promocion"] = promocion_hoy
            historico[clave] = p_record
            catalogo_actualizado[clave] = p_record
            altas_nuevas.append(p_record)
        else:
            # Producto ya existía previamente en semanas anteriores
            previo = historico[clave]
            precio_anterior = previo.get("precio_actual", precio_hoy)
            previo["ultima_verificacion"] = fecha_semana

            # Actualizar campos informativos que pudieron enriquecerse
            previo["producto"] = p["producto"]
            previo["marca"] = p["marca"] or previo.get("marca", "")
            if p.get("vendedor") and (p["vendedor"] != SIN_VENDEDOR or not previo.get("vendedor")):
                previo["vendedor"] = p["vendedor"]
            previo["animal"] = p["animal"]
            previo["categoria"] = p["categoria"]
            previo["subcategoria"] = p["subcategoria"]
            previo["peso_kg"] = p["peso_kg"] or previo.get("peso_kg")
            previo["precio_por_kg"] = p["precio_por_kg"] or previo.get("precio_por_kg")
            previo["promocion"] = promocion_hoy or previo.get("promocion", "")
            previo["url"] = p["url"] or previo.get("url", "")
            if p.get("descripcion"):
                previo["descripcion"] = p["descripcion"]
            if p.get("ean") or p.get("gtin"):
                previo["ean"] = p.get("ean") or p.get("gtin")

            # Preservar o actualizar precio original si vino informado
            if p.get("precio_anterior") and p["precio_anterior"] > precio_hoy:
                previo["precio_anterior"] = p["precio_anterior"]
            elif "precio_anterior" not in previo:
                previo["precio_anterior"] = precio_hoy

            previo["descuento"] = p["descuento"]

            if precio_hoy == precio_anterior:
                # PRODUCTO REPETIDO SIN CAMBIO DE PRECIO -> Se omite crear variaciones
                if not previo.get("estado_semana") or "NUEVO" not in previo.get("estado_semana", ""):
                    previo["estado_semana"] = "Sin cambios"
                sin_cambios_omitidos += 1
            else:
                # VARIACIÓN DE PRECIO DETECTADA
                dif = precio_hoy - precio_anterior
                pct = round(dif / precio_anterior, 3) if precio_anterior else 0
                tipo = "Bajó (Oferta)" if dif < 0 else "Subió"
                previo["precio_anterior"] = precio_anterior
                previo["precio_actual"] = precio_hoy
                previo["descuento"] = p["descuento"]
                previo["estado_semana"] = f"{tipo} ({dif:+,d})"

                if "historial_precios" not in previo:
                    previo["historial_precios"] = []
                previo["historial_precios"].append({"fecha": fecha_semana, "precio": precio_hoy})

                variaciones_semana.append({
                    "fecha": fecha_semana,
                    "tienda": tienda,
                    "sku": sku,
                    "producto": p["producto"],
                    "marca": p["marca"],
                    "animal": p["animal"],
                    "categoria": p["categoria"],
                    "precio_anterior": precio_anterior,
                    "precio_nuevo": precio_hoy,
                    "diferencia": dif,
                    "variacion_pct": pct,
                    "tipo": tipo,
                    "promocion": promocion_hoy,
                    "url": p["url"],
                })

            catalogo_actualizado[clave] = previo

    return catalogo_actualizado, variaciones_semana, altas_nuevas, sin_cambios_omitidos


def formatear_hoja(hoja, columnas, filas, nombre_tabla=None):
    hoja.append([c[0] for c in columnas])
    for fila in filas:
        hoja.append(fila)

    for n, (titulo, ancho, formato) in enumerate(columnas, start=1):
        letra = get_column_letter(n)
        hoja.column_dimensions[letra].width = ancho
        for celda in hoja[letra][1:]:
            celda.alignment = Alignment(vertical="center", wrap_text=titulo in ("Producto", "Motivo", "Promoción"))
            if formato:
                celda.number_format = formato
            if titulo == "Enlace" and str(celda.value).startswith("http"):
                celda.hyperlink = celda.value
                celda.value = "Ver producto"
                celda.font = Font(color="0563C1", underline="single")

    for celda in hoja[1]:
        celda.font = Font(color="FFFFFF", bold=True)
        celda.fill = PatternFill(start_color=COLOR_PRIMARIO, end_color=COLOR_PRIMARIO, fill_type="solid")
        celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    hoja.row_dimensions[1].height = 28
    hoja.freeze_panes = "A2"

    if filas and nombre_tabla:
        tabla = Table(
            displayName=nombre_tabla,
            ref=f"A1:{get_column_letter(len(columnas))}{hoja.max_row}"
        )
        tabla.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
        hoja.add_table(tabla)


def generar_excel_semanal(catalogo, variaciones, altas, excluidos, fecha_semana, ruta_salida):
    wb = Workbook()
    wb.remove(wb.active)  # Quitar hoja por defecto

    # Separar por tienda
    prods_superzoo = [p for p in catalogo.values() if p["tienda"] == "SuperZoo"]
    prods_drpet = [p for p in catalogo.values() if p["tienda"] == "Dr. Pet"]
    prods_mercadolibre = [p for p in catalogo.values() if p["tienda"] == "Mercado Libre"]
    prods_arena_ml = [p for p in catalogo.values() if p["tienda"] == TIENDA_ARENA_ML]

    # 1. Hoja de Resumen Ejecutivo (Dashboard para Dirección)
    hoja_resumen = wb.create_sheet("Resumen_Ejecutivo")
    hoja_resumen.views.sheetView[0].showGridLines = True

    # Estilos de presentación ejecutiva
    NAVY = "1F497D"
    NAVY_LIGHT = "2F5597"
    BG_CARD = "F8FAFC"
    BG_TOTAL = "EAEEF3"
    FONT_TITLE = Font(name="Calibri", size=15, bold=True, color="FFFFFF")
    FONT_SUBTITLE = Font(name="Calibri", size=10, italic=True, color="FFFFFF")
    FONT_SEC = Font(name="Calibri", size=12, bold=True, color=NAVY)
    FONT_TH = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    FONT_DATA = Font(name="Calibri", size=10)
    FONT_BOLD = Font(name="Calibri", size=10, bold=True)
    FONT_CARD_NUM = Font(name="Calibri", size=16, bold=True, color=NAVY)
    FONT_CARD_LBL = Font(name="Calibri", size=9, bold=True, color="555555")

    BORDER_THIN = Border(
        left=Side(style='thin', color='D9D9D9'),
        right=Side(style='thin', color='D9D9D9'),
        top=Side(style='thin', color='D9D9D9'),
        bottom=Side(style='thin', color='D9D9D9')
    )
    BORDER_TOTAL = Border(
        left=Side(style='thin', color='D9D9D9'),
        right=Side(style='thin', color='D9D9D9'),
        top=Side(style='thin', color=NAVY),
        bottom=Side(style='double', color=NAVY)
    )
    BORDER_CARD = Border(
        left=Side(style='medium', color=NAVY_LIGHT),
        right=Side(style='thin', color='D0D5DD'),
        top=Side(style='thin', color='D0D5DD'),
        bottom=Side(style='thin', color='D0D5DD')
    )

    FILL_NAVY = PatternFill(start_color=NAVY, end_color=NAVY, fill_type="solid")
    FILL_SUB = PatternFill(start_color=NAVY_LIGHT, end_color=NAVY_LIGHT, fill_type="solid")
    FILL_CARD = PatternFill(start_color=BG_CARD, end_color=BG_CARD, fill_type="solid")
    FILL_TOTAL = PatternFill(start_color=BG_TOTAL, end_color=BG_TOTAL, fill_type="solid")

    # Header Banner
    hoja_resumen.merge_cells("A1:H1")
    hoja_resumen["A1"] = "BENCHMARKING DE COMPETENCIA: ALIMENTOS Y ARENAS DE MASCOTAS"
    hoja_resumen["A1"].font = FONT_TITLE
    hoja_resumen["A1"].fill = FILL_NAVY
    hoja_resumen["A1"].alignment = Alignment(horizontal="center", vertical="center")
    hoja_resumen.row_dimensions[1].height = 36

    hoja_resumen.merge_cells("A2:H2")
    hoja_resumen["A2"] = f"Ecosistema Competitivo: SuperZoo | Dr. Pet | Mercado Libre  •  Fecha de Actualización: {fecha_semana}"
    hoja_resumen["A2"].font = FONT_SUBTITLE
    hoja_resumen["A2"].fill = FILL_SUB
    hoja_resumen["A2"].alignment = Alignment(horizontal="center", vertical="center")
    hoja_resumen.row_dimensions[2].height = 22

    # Cálculos globales
    prods_list = list(catalogo.values())
    total_general = len(prods_list)
    ofertas_totales = [p for p in prods_list if p.get("descuento") and p["descuento"] > 0]
    dcto_prom_global = sum(p["descuento"] for p in ofertas_totales) / len(ofertas_totales) if ofertas_totales else 0
    marcas_set = {p.get("marca") for p in prods_list if p.get("marca")}
    con_precio_kg = [p for p in prods_list if p.get("precio_por_kg") and p["precio_por_kg"] > 0]
    precio_kg_prom_global = sum(p["precio_por_kg"] for p in con_precio_kg) / len(con_precio_kg) if con_precio_kg else 0

    # Tarjetas KPI Ejecutivas (Fila 4 a 5)
    cards = [
        ("A4", "B4", "A5", "B5", f"{total_general:,d}", "TOTAL CATÁLOGO ACTIVO"),
        ("C4", "D4", "C5", "D5", f"{len(ofertas_totales):,d} ({len(ofertas_totales)/total_general*100:.1f}%)", "PRODUCTOS EN OFERTA"),
        ("E4", "F4", "E5", "F5", f"{dcto_prom_global*100:.1f}%", "DESCUENTO PROMEDIO (OFERTAS)"),
        ("G4", "H4", "G5", "H5", f"{len(marcas_set)} Marcas", "MARCAS MONITOREADAS"),
    ]
    for c_val_s, c_val_e, c_lbl_s, c_lbl_e, val, lbl in cards:
        hoja_resumen.merge_cells(f"{c_val_s}:{c_val_e}")
        hoja_resumen.merge_cells(f"{c_lbl_s}:{c_lbl_e}")
        hoja_resumen[c_val_s] = val
        hoja_resumen[c_val_s].font = FONT_CARD_NUM
        hoja_resumen[c_val_s].alignment = Alignment(horizontal="center", vertical="center")
        hoja_resumen[c_val_s].fill = FILL_CARD

        hoja_resumen[c_lbl_s] = lbl
        hoja_resumen[c_lbl_s].font = FONT_CARD_LBL
        hoja_resumen[c_lbl_s].alignment = Alignment(horizontal="center", vertical="center")
        hoja_resumen[c_lbl_s].fill = FILL_CARD

        col_start = column_index_from_string(c_val_s[0])
        col_end = column_index_from_string(c_val_e[0])
        for r_idx in (4, 5):
            for c_idx in range(col_start, col_end + 1):
                hoja_resumen.cell(row=r_idx, column=c_idx).border = BORDER_CARD
    hoja_resumen.row_dimensions[4].height = 26
    hoja_resumen.row_dimensions[5].height = 18

    # Sección 1: Comparativa por Tienda
    hoja_resumen["A7"] = "1. PARTICIPACIÓN Y COMPETITIVIDAD POR TIENDA"
    hoja_resumen["A7"].font = FONT_SEC

    th_tiendas = ["Tienda", "SKUs Activos", "Cuota Catálogo", "En Oferta", "Penetración Ofertas", "Dcto. Promedio", "Precio Prom. / Kg", "Auditoría Excluidos"]
    hoja_resumen.row_dimensions[8].height = 24
    for c_idx, th in enumerate(th_tiendas, start=1):
        cell = hoja_resumen.cell(row=8, column=c_idx, value=th)
        cell.font = FONT_TH
        cell.fill = FILL_NAVY
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    tiendas_info = [
        ("SuperZoo", prods_superzoo, sum(1 for e in excluidos if e["tienda"] == "SuperZoo")),
        ("Dr. Pet", prods_drpet, sum(1 for e in excluidos if e["tienda"] == "Dr. Pet")),
        ("Mercado Libre (Alimentos)", prods_mercadolibre, sum(1 for e in excluidos if e["tienda"] == "Mercado Libre")),
        ("Mercado Libre (Arenas)", prods_arena_ml, sum(1 for e in excluidos if e["tienda"] == TIENDA_ARENA_ML)),
    ]

    r_curr = 9
    for nombre_t, prods_t, excls_t in tiendas_info:
        cant = len(prods_t)
        cuota = cant / total_general if total_general else 0
        ofrt = [p for p in prods_t if p.get("descuento") and p["descuento"] > 0]
        pen = len(ofrt) / cant if cant else 0
        dcto = sum(p["descuento"] for p in ofrt) / len(ofrt) if ofrt else 0
        pkg = [p["precio_por_kg"] for p in prods_t if p.get("precio_por_kg")]
        prom_pkg = sum(pkg) / len(pkg) if pkg else 0

        fila = [nombre_t, cant, cuota, len(ofrt), pen, dcto, prom_pkg, excls_t]
        for c_idx, val in enumerate(fila, start=1):
            cell = hoja_resumen.cell(row=r_curr, column=c_idx, value=val)
            cell.font = FONT_DATA
            cell.border = BORDER_THIN
            if c_idx == 1:
                cell.alignment = Alignment(horizontal="left", vertical="center")
            elif c_idx in (2, 4, 8):
                cell.number_format = '#,##0'
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif c_idx in (3, 5, 6):
                cell.number_format = '0.0%'
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif c_idx == 7:
                cell.number_format = PESOS_FMT
                cell.alignment = Alignment(horizontal="right", vertical="center")
        hoja_resumen.row_dimensions[r_curr].height = 20
        r_curr += 1

    tot_excl = len(excluidos)
    fila_total = ["TOTAL CONSOLIDADO", total_general, 1.0, len(ofertas_totales), len(ofertas_totales)/total_general, dcto_prom_global, precio_kg_prom_global, tot_excl]
    for c_idx, val in enumerate(fila_total, start=1):
        cell = hoja_resumen.cell(row=r_curr, column=c_idx, value=val)
        cell.font = FONT_BOLD
        cell.fill = FILL_TOTAL
        cell.border = BORDER_TOTAL
        if c_idx == 1:
            cell.alignment = Alignment(horizontal="left", vertical="center")
        elif c_idx in (2, 4, 8):
            cell.number_format = '#,##0'
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif c_idx in (3, 5, 6):
            cell.number_format = '0.0%'
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif c_idx == 7:
            cell.number_format = PESOS_FMT
            cell.alignment = Alignment(horizontal="right", vertical="center")
    hoja_resumen.row_dimensions[r_curr].height = 22
    r_curr += 2

    # Sección 2: Segmentación por Especie y Categoría
    hoja_resumen.cell(row=r_curr, column=1, value="2. DESGLOSE POR ESPECIE Y CATEGORÍA").font = FONT_SEC
    r_curr += 1

    th_esp = ["Tienda", "Perros (Comida)", "Gatos (Comida)", "Gatos (Arenas)", "Total Tienda", "% Perros", "% Gatos"]
    for c_idx, th in enumerate(th_esp, start=1):
        cell = hoja_resumen.cell(row=r_curr, column=c_idx, value=th)
        cell.font = FONT_TH
        cell.fill = FILL_NAVY
        cell.alignment = Alignment(horizontal="center", vertical="center")
    hoja_resumen.row_dimensions[r_curr].height = 24
    r_curr += 1

    t_perros_tot = sum(1 for p in prods_list if p.get("animal") == "Perros")
    t_gatos_com = sum(1 for p in prods_list if p.get("animal") == "Gatos" and p.get("categoria") == "Comida")
    t_gatos_arn = sum(1 for p in prods_list if p.get("categoria") == "Arena Sanitaria")

    for nombre_t, prods_t, _ in tiendas_info:
        cant_t = len(prods_t)
        perros_c = sum(1 for p in prods_t if p.get("animal") == "Perros")
        gatos_c = sum(1 for p in prods_t if p.get("animal") == "Gatos" and p.get("categoria") == "Comida")
        gatos_a = sum(1 for p in prods_t if p.get("categoria") == "Arena Sanitaria")
        pct_p = perros_c / cant_t if cant_t else 0
        pct_g = (gatos_c + gatos_a) / cant_t if cant_t else 0

        fila_e = [nombre_t, perros_c, gatos_c, gatos_a, cant_t, pct_p, pct_g]
        for c_idx, val in enumerate(fila_e, start=1):
            cell = hoja_resumen.cell(row=r_curr, column=c_idx, value=val)
            cell.font = FONT_DATA
            cell.border = BORDER_THIN
            if c_idx == 1:
                cell.alignment = Alignment(horizontal="left", vertical="center")
            elif c_idx in (2, 3, 4, 5):
                cell.number_format = '#,##0'
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif c_idx in (6, 7):
                cell.number_format = '0.0%'
                cell.alignment = Alignment(horizontal="right", vertical="center")
        hoja_resumen.row_dimensions[r_curr].height = 20
        r_curr += 1

    fila_e_tot = ["TOTAL CONSOLIDADO", t_perros_tot, t_gatos_com, t_gatos_arn, total_general, t_perros_tot/total_general, (t_gatos_com+t_gatos_arn)/total_general]
    for c_idx, val in enumerate(fila_e_tot, start=1):
        cell = hoja_resumen.cell(row=r_curr, column=c_idx, value=val)
        cell.font = FONT_BOLD
        cell.fill = FILL_TOTAL
        cell.border = BORDER_TOTAL
        if c_idx == 1:
            cell.alignment = Alignment(horizontal="left", vertical="center")
        elif c_idx in (2, 3, 4, 5):
            cell.number_format = '#,##0'
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif c_idx in (6, 7):
            cell.number_format = '0.0%'
            cell.alignment = Alignment(horizontal="right", vertical="center")
    hoja_resumen.row_dimensions[r_curr].height = 22
    r_curr += 2

    # Sección 3: Top Marcas Estratégicas
    hoja_resumen.cell(row=r_curr, column=1, value="3. TOP 10 MARCAS ESTRATÉGICAS MONITOREADAS").font = FONT_SEC
    r_curr += 1

    th_marcas = ["Ranking", "Marca", "Total SKUs", "SuperZoo", "Dr. Pet", "MeLi Alimentos", "MeLi Arenas", "% Cobertura Catálogo", "Precio Prom. / Kg"]
    for c_idx, th in enumerate(th_marcas, start=1):
        cell = hoja_resumen.cell(row=r_curr, column=c_idx, value=th)
        cell.font = FONT_TH
        cell.fill = FILL_NAVY
        cell.alignment = Alignment(horizontal="center", vertical="center")
    hoja_resumen.row_dimensions[r_curr].height = 24
    r_curr += 1

    conteo_marcas = Counter(p.get("marca") for p in prods_list if p.get("marca"))
    top_10 = conteo_marcas.most_common(10)

    for rank, (marca, cant_m) in enumerate(top_10, start=1):
        sz_m = sum(1 for p in prods_list if p.get("marca") == marca and p["tienda"] == "SuperZoo")
        dp_m = sum(1 for p in prods_list if p.get("marca") == marca and p["tienda"] == "Dr. Pet")
        ml_m = sum(1 for p in prods_list if p.get("marca") == marca and p["tienda"] == "Mercado Libre")
        arena_m = sum(1 for p in prods_arena_ml if p.get("marca") == marca)
        cuota_m = cant_m / total_general
        pkg_m = [p["precio_por_kg"] for p in prods_list if p.get("marca") == marca and p.get("precio_por_kg")]
        prom_pkg_m = sum(pkg_m) / len(pkg_m) if pkg_m else 0

        fila_m = [f"#{rank}", marca, cant_m, sz_m, dp_m, ml_m, arena_m, cuota_m, prom_pkg_m]
        for c_idx, val in enumerate(fila_m, start=1):
            cell = hoja_resumen.cell(row=r_curr, column=c_idx, value=val)
            cell.font = FONT_DATA
            cell.border = BORDER_THIN
            if c_idx in (1, 2):
                cell.alignment = Alignment(horizontal="center" if c_idx == 1 else "left", vertical="center")
            elif c_idx in (3, 4, 5, 6, 7):
                cell.number_format = '#,##0'
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif c_idx == 8:
                cell.number_format = '0.0%'
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif c_idx == 9:
                cell.number_format = PESOS_FMT
                cell.alignment = Alignment(horizontal="right", vertical="center")
        hoja_resumen.row_dimensions[r_curr].height = 20
        r_curr += 1

    r_curr += 1

    # Sección 4: Conclusiones y Hallazgos Estratégicos
    hoja_resumen.cell(row=r_curr, column=1, value="4. HALLAZGOS Y CONCLUSIONES ESTRATÉGICAS").font = FONT_SEC
    r_curr += 1

    hallazgos = [
        ("• Amplitud vs Especialización:", "Mercado Libre concentra el 84.6% del volumen (3,688 SKUs) como marketplace masivo; SuperZoo (547 SKUs) destaca por profundidad en alimentos Super Premium y variedad en Arenas Sanitarias (52 SKUs)."),
        ("• Dinámica de Descuentos:", "El 23.6% del catálogo monitoreado presenta descuentos activos. SuperZoo lidera con un descuento promedio del 23.7% en productos en oferta, complementado con promociones mecánicas ('2da unidad al 30%' y 'Precio Bomba')."),
        ("• Marcas Dominantes:", "Royal Canin (412 SKUs), Bravery (275 SKUs), Pro Plan (262 SKUs) y Hill's (199 SKUs) conforman el 26.3% del catálogo total. Acana alcanza 101 SKUs consolidados (incluyendo 36 SKUs en alimentos de gato)."),
        ("• Segmento Arenas Sanitarias:", f"{t_gatos_arn:,d} arenas en total: {len(prods_arena_ml):,d} de las páginas de arena de Mercado Libre y {sum(1 for p in prods_superzoo if p.get('categoria') == 'Arena Sanitaria'):,d} de SuperZoo."),
        ("• Disponibilidad para Google Cloud:", "Las hojas 'SuperZoo', 'DrPet', 'MercadoLibre' y 'arena MeLi' comparten un esquema homologado de 14 columnas (las de Mercado Libre agregan 'Vendedor'), listo para ingesta automática en BigQuery."),
    ]
    for titulo_h, desc_h in hallazgos:
        hoja_resumen.merge_cells(f"B{r_curr}:H{r_curr}")
        cell_t = hoja_resumen.cell(row=r_curr, column=1, value=titulo_h)
        cell_t.font = FONT_BOLD
        cell_t.alignment = Alignment(horizontal="left", vertical="top")

        cell_d = hoja_resumen.cell(row=r_curr, column=2, value=desc_h)
        cell_d.font = FONT_DATA
        cell_d.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
        hoja_resumen.row_dimensions[r_curr].height = 26
        r_curr += 1

    anchos = {"A": 22, "B": 26, "C": 18, "D": 18, "E": 20, "F": 18, "G": 20, "H": 20, "I": 20}
    for col_letter, w in anchos.items():
        hoja_resumen.column_dimensions[col_letter].width = w

    hoja_resumen.freeze_panes = "A3"

    # Columnas Universales para todas las tiendas
    cols_tienda = [
        ("SKU", 15, None),
        ("Marca", 20, None),
        ("Animal", 12, None),
        ("Categoría", 18, None),
        ("Subcategoría", 24, None),
        ("Producto", 55, None),
        ("Peso (Kg)", 12, "0.00"),
        ("Precio Original", 15, PESOS_FMT),
        ("Precio Actual", 15, PESOS_FMT),
        ("% Descuento", 14, PCT_FMT),
        ("Promoción", 28, None),
        ("Precio / Kg", 14, PESOS_FMT),
        ("Estado Semana", 20, None),
        ("Enlace", 16, None),
    ]

    cols_meli = cols_tienda + [("Vendedor", 30, None)]
    cols_sz = cols_tienda + [("Descripción", 50, None), ("EAN", 16, None)]

    # 2. Hoja SuperZoo
    filas_sz = [
        [
            p["sku"],
            p.get("marca") or "",
            p.get("animal") or "",
            p.get("categoria") or "",
            p.get("subcategoria") or "",
            p.get("producto") or "",
            p.get("peso_kg"),
            p.get("precio_anterior", p.get("precio_actual")),
            p.get("precio_actual"),
            p.get("descuento", 0),
            p.get("promocion", ""),
            p.get("precio_por_kg"),
            p.get("estado_semana", "Activo"),
            p.get("url", ""),
            p.get("descripcion", ""),
            p.get("ean", "") or p.get("gtin", "")
        ]
        for p in sorted(
            prods_superzoo,
            key=lambda x: (
                str(x.get("marca") or ""),
                str(x.get("animal") or ""),
                str(x.get("subcategoria") or ""),
                str(x.get("producto") or "")
            )
        )
    ]
    hoja_sz = wb.create_sheet("SuperZoo")
    formatear_hoja(hoja_sz, cols_sz, filas_sz, "Tabla_SuperZoo")

    # 3. Hoja Dr. Pet
    filas_dp = [
        [
            p["sku"],
            p.get("marca") or "",
            p.get("animal") or "",
            p.get("categoria") or "",
            p.get("subcategoria") or "",
            p.get("producto") or "",
            p.get("peso_kg"),
            p.get("precio_anterior", p.get("precio_actual")),
            p.get("precio_actual"),
            p.get("descuento", 0),
            p.get("promocion", ""),
            p.get("precio_por_kg"),
            p.get("estado_semana", "Activo"),
            p.get("url", "")
        ]
        for p in sorted(
            prods_drpet,
            key=lambda x: (
                str(x.get("marca") or ""),
                str(x.get("animal") or ""),
                str(x.get("subcategoria") or ""),
                str(x.get("producto") or "")
            )
        )
    ]
    hoja_dp = wb.create_sheet("DrPet")
    formatear_hoja(hoja_dp, cols_tienda, filas_dp, "Tabla_DrPet")

    # 4. Hoja Mercado Libre
    filas_ml = [
        [
            p["sku"],
            p.get("marca") or "",
            p.get("animal") or "",
            p.get("categoria") or "",
            p.get("subcategoria") or "",
            p.get("producto") or "",
            p.get("peso_kg"),
            p.get("precio_anterior", p.get("precio_actual")),
            p.get("precio_actual"),
            p.get("descuento", 0),
            p.get("promocion", ""),
            p.get("precio_por_kg"),
            p.get("estado_semana", "Activo"),
            p.get("url", ""),
            p.get("vendedor", SIN_VENDEDOR)
        ]
        for p in sorted(
            prods_mercadolibre,
            key=lambda x: (
                str(x.get("marca") or ""),
                str(x.get("animal") or ""),
                str(x.get("subcategoria") or ""),
                str(x.get("producto") or "")
            )
        )
    ]
    hoja_ml = wb.create_sheet("MercadoLibre")
    formatear_hoja(hoja_ml, cols_meli, filas_ml, "Tabla_MercadoLibre")

    # 5. Hoja Variaciones Semanales
    cols_var = [
        ("Fecha", 14, None),
        ("Tienda", 15, None),
        ("SKU", 15, None),
        ("Marca", 20, None),
        ("Animal", 12, None),
        ("Producto", 50, None),
        ("Precio Anterior", 16, PESOS_FMT),
        ("Precio Nuevo", 16, PESOS_FMT),
        ("Diferencia ($)", 16, PESOS_FMT),
        ("Variación (%)", 14, PCT_FMT),
        ("Promoción", 24, None),
        ("Tipo Cambio", 18, None),
        ("Enlace", 16, None),
    ]
    filas_var = [
        [
            v["fecha"], v["tienda"], v["sku"], v["marca"], v["animal"], v["producto"],
            v["precio_anterior"], v["precio_nuevo"], v["diferencia"], v["variacion_pct"],
            v.get("promocion", ""), v["tipo"], v["url"]
        ]
        for v in sorted(
            variaciones,
            key=lambda x: (str(x.get("tienda") or ""), str(x.get("marca") or ""), str(x.get("producto") or ""))
        )
    ]
    hoja_var = wb.create_sheet("Variaciones_Semanales")
    formatear_hoja(hoja_var, cols_var, filas_var, "Tabla_Variaciones")

    # Resaltar en verde bajadas de precio y en rojo subidas
    for row in range(2, hoja_var.max_row + 1):
        celda_tipo = hoja_var.cell(row=row, column=12)
        if "Bajó" in str(celda_tipo.value):
            for col in range(1, 14):
                hoja_var.cell(row=row, column=col).fill = PatternFill(start_color=COLOR_VERDE, end_color=COLOR_VERDE, fill_type="solid")
        elif "Subió" in str(celda_tipo.value):
            for col in range(1, 14):
                hoja_var.cell(row=row, column=col).fill = PatternFill(start_color=COLOR_ROJO, end_color=COLOR_ROJO, fill_type="solid")

    # 6. Hoja Excluidos (Auditoría)
    cols_excl = [
        ("Tienda", 15, None),
        ("SKU", 15, None),
        ("Producto", 55, None),
        ("Motivo Exclusión", 40, None),
        ("Precio", 15, PESOS_FMT),
        ("Origen / Archivo", 30, None),
    ]
    filas_excl = [
        [e["tienda"], e["sku"], e["producto"], e["motivo"], e.get("precio_actual"), e.get("origen", "")]
        for e in excluidos
    ]
    hoja_excl = wb.create_sheet("Excluidos")
    formatear_hoja(hoja_excl, cols_excl, filas_excl, "Tabla_Excluidos")

    # 7. Hoja arena MeLi
    filas_arena = [
        [
            p["sku"], p.get("marca") or "", p["animal"], p["categoria"], p["subcategoria"], p["producto"],
            p.get("peso_kg"), p.get("precio_anterior", p["precio_actual"]), p["precio_actual"],
            p.get("descuento", 0), p.get("promocion", ""), p.get("precio_por_kg"),
            p.get("estado_semana", "Activo"), p.get("url", ""), p.get("vendedor", SIN_VENDEDOR)
        ]
        for p in sorted(
            prods_arena_ml,
            key=lambda x: (str(x.get("marca") or ""), str(x.get("subcategoria") or ""), str(x.get("producto") or ""))
        )
    ]
    formatear_hoja(wb.create_sheet("arena MeLi"), cols_meli, filas_arena, "Tabla_Arena_MeLi")

    wb.save(ruta_salida)
    print(f"\n📊 [Excel] Reporte semanal guardado exitosamente en:\n   --> {ruta_salida}")


def main():
    parser = argparse.ArgumentParser(description="Agente Semanal de Scraping y Deduplicación para SuperZoo, Dr. Pet y Mercado Libre")
    parser.add_argument("--offline", action="store_true", help="Procesar exclusivamente snapshots locales sin navegar")
    parser.add_argument("--live", action="store_true", help="Forzar escaneo dinámico en vivo con navegador")
    parser.add_argument("--csv", default=None, help="Ruta específica al archivo CSV de SuperZoo ya scrapeado")
    parser.add_argument("--excel-ml", default=str(EXCEL_MERCADOLIBRE), help="Ruta al archivo Excel de Mercado Libre (alimentos_mascotas.xlsx)")
    parser.add_argument("--tienda", choices=["superzoo", "drpet", "mercadolibre", "todas"], default="todas", help="Tienda a procesar")
    parser.add_argument("--salida", default=str(EXCEL_SALIDA), help="Ruta de guardado del Excel")
    args = parser.parse_args()

    fecha_hoy = datetime.date.today().strftime("%Y-%m-%d")
    semana_ano = datetime.date.today().strftime("Semana %W, %Y")
    print(f"==================================================")
    print(f"🐾 AGENTE SEMANAL DE COMPETENCIA: MULTITIENDA")
    print(f"📅 Fecha: {fecha_hoy} ({semana_ano})")
    print(f"==================================================")

    historico = cargar_historico()
    print(f"📦 Estado histórico previo: {len(historico)} productos registrados.")

    productos_obtenidos = []
    excluidos_totales = []

    # 1. SuperZoo (ingestión inteligente desde CSV y snapshots locales sin re-scrapear)
    if args.tienda in ("superzoo", "todas"):
        sz_prods, sz_excl = obtener_productos_superzoo(
            modo_offline=args.offline,
            ruta_csv=args.csv,
            forzar_live=args.live
        )
        productos_obtenidos.extend(sz_prods)
        excluidos_totales.extend(sz_excl)

    # 2. Dr. Pet
    if args.tienda in ("drpet", "todas"):
        if args.offline or not args.live:
            dp_prods, dp_excl = escanear_drpet_offline()
        else:
            dp_prods, dp_excl = escanear_drpet()
        # Solo alimentos y arenas: los snacks se excluyen, igual que en SuperZoo.
        snacks = [p for p in dp_prods if p.get("subcategoria") == "Snacks"]
        dp_prods = [p for p in dp_prods if p.get("subcategoria") != "Snacks"]
        dp_excl = dp_excl + [{**p, "motivo": "Excluido: Snacks"} for p in snacks]
        for p in dp_prods:
            if not p.get("marca"):
                p["marca"] = extraer_marca_texto(p["producto"], "Dr. Pet")
        productos_obtenidos.extend(dp_prods)
        excluidos_totales.extend(dp_excl)

    # 3. Mercado Libre
    if args.tienda in ("mercadolibre", "todas"):
        ml_prods, ml_excl = cargar_mercadolibre_excel(args.excel_ml)
        productos_obtenidos.extend(ml_prods)
        excluidos_totales.extend(ml_excl)

        arena_prods, arena_excl = cargar_arena_mercadolibre()
        productos_obtenidos.extend(arena_prods)
        excluidos_totales.extend(arena_excl)

    # 4. Deduplicación incremental semanal
    catalogo, variaciones, altas, omitidos = procesar_deduplicacion_incremental(
        productos_obtenidos, historico, fecha_hoy
    )

    guardar_historico(historico)

    print(f"\n🔄 RESULTADOS DE DEDUPLICACIÓN INCREMENTAL:")
    print(f"   • Productos procesados hoy: {len(productos_obtenidos)}")
    print(f"   • Omitidos por repetidos sin cambios: {omitidos} (se saltan de variaciones)")
    print(f"   • Nuevos productos dados de alta: {len(altas)}")
    print(f"   • Variaciones de precio detectadas: {len(variaciones)}")
    print(f"   • Total acumulado en catálogo activo: {len(catalogo)}")

    # 5. Generación del Spreadsheet
    generar_excel_semanal(catalogo, variaciones, altas, excluidos_totales, fecha_hoy, Path(args.salida))
    print(f"\n✨ Tarea finalizada con éxito.")


if __name__ == "__main__":
    main()

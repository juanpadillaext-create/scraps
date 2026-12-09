/**
 * ==============================================================================
 * MÓDULO DE SCRAPING: BEST FOR PETS (bestforpets.cl)
 * ==============================================================================
 * Tienda: Best for Pets Chile (PrestaShop)
 * Enfoque: Exclusivamente Comida de Perro, Comida de Gato y Arenas Sanitarias.
 * Descarte: Snacks, areneros plásticos, accesorios, farmacia y juguetes.
 * ==============================================================================
 */

const CONFIG_BFP = {
  HOJA_BFP: "BestForPets",
  BASE_URL: "https://bestforpets.cl",
  MAX_PAGINAS_PERRO: 10,
  MAX_PAGINAS_GATO: 8,
  MAX_PAGINAS_ARENA: 3,
  DELAY_MS: 800
};

const CATEGORIAS_BFP = [
  {
    nombre: "Comida Perros",
    url: "https://bestforpets.cl/tienda/ver-todas-las-marcas-para-perros",
    animal: "Perros",
    tipo: "Comida",
    maxPag: 10
  },
  {
    nombre: "Comida Gatos",
    url: "https://bestforpets.cl/tienda/ver-todas-las-marcas-para-gatos",
    animal: "Gatos",
    tipo: "Comida",
    maxPag: 8
  },
  {
    nombre: "Arenas Gatos",
    url: "https://bestforpets.cl/tienda/arena-para-gatos",
    animal: "Gatos",
    tipo: "Arena",
    maxPag: 3
  }
];

function ejecutarBestForPetsAutomatico() {
  const libro = obtenerLibro();
  const fechaHoy = Utilities.formatDate(new Date(), CONFIG.TIMEZONE, "yyyy-MM-dd");
  Logger.log(`[BestForPets] Iniciando ejecución - Fecha: ${fechaHoy}`);

  const catalogoPrevio = cargarCatalogoPrevioBFP(libro);
  Logger.log(`[BestForPets] SKUs previos en hoja: ${Object.keys(catalogoPrevio).length}`);

  const resultados = escanearBestForPets();
  Logger.log(`[BestForPets] Extraídos: ${resultados.productos.length} válidos, ${resultados.excluidos.length} excluidos.`);

  const comp = procesarVariacionesGenerico(resultados.productos, catalogoPrevio, fechaHoy, "BestForPets");

  actualizarHojaTienda(libro, CONFIG_BFP.HOJA_BFP, comp.catalogoActualizado);
  registrarVariaciones(libro, comp.variaciones);
  registrarExcluidos(libro, resultados.excluidos);

  // Refrescar Resumen Ejecutivo
  try {
    actualizarResumenEjecutivo(libro);
  } catch (errResumen) {
    Logger.log(`[BestForPets] ⚠️ Error al refrescar Resumen Ejecutivo: ${errResumen.message}`);
  }

  Logger.log(`[BestForPets] ✅ Completado:`);
  Logger.log(`   • Total activos: ${comp.catalogoActualizado.length}`);
  Logger.log(`   • Nuevos productos: ${comp.altasNuevas}`);
  Logger.log(`   • Variaciones de precio: ${comp.variaciones.length}`);
  Logger.log(`   • Sin cambios: ${comp.sinCambios}`);
}

function cargarCatalogoPrevioBFP(libro) {
  const hoja = libro.getSheetByName(CONFIG_BFP.HOJA_BFP);
  if (!hoja) return {};
  const numFilas = hoja.getLastRow();
  if (numFilas <= 1) return {};

  const datos = hoja.getRange(2, 1, numFilas - 1, 14).getValues();
  const catalogo = {};

  datos.forEach(row => {
    const sku = String(row[0] || "").trim();
    if (!sku) return;

    let pAct = 0;
    if (typeof row[8] === "number") pAct = row[8];
    else {
      const m = String(row[8] || "").replace(/[^\d]/g, "");
      pAct = m ? parseInt(m, 10) : 0;
    }

    let pOrig = 0;
    if (typeof row[7] === "number") pOrig = row[7];
    else {
      const m = String(row[7] || "").replace(/[^\d]/g, "");
      pOrig = m ? parseInt(m, 10) : pAct;
    }

    catalogo[sku] = {
      sku: sku,
      marca: row[1] || "",
      animal: row[2] || "",
      categoria: row[3] || "",
      subcategoria: row[4] || "",
      producto: row[5] || "",
      peso_kg: row[6] || null,
      precio_original: pOrig,
      precio_actual: pAct,
      descuento: row[9] || 0,
      promocion: row[10] || "",
      precio_kg: row[11] || null,
      estado_semana: row[12] || "",
      enlace: row[13] || ""
    };
  });

  return catalogo;
}

function escanearBestForPets() {
  const productosMap = {};
  const excluidosMap = {};

  CATEGORIAS_BFP.forEach(cat => {
    Logger.log(`[BestForPets] Escaneando categoría: ${cat.nombre}`);
    let pagina = 1;

    while (pagina <= cat.maxPag) {
      const url = `${cat.url}?page=${pagina}`;
      let html = "";
      try {
        const resp = UrlFetchApp.fetch(url, {
          method: "get",
          headers: {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
          },
          muteHttpExceptions: true
        });

        if (resp.getResponseCode() !== 200) {
          Logger.log(`  Página ${pagina}: Código ${resp.getResponseCode()}. Deteniendo.`);
          break;
        }

        html = resp.getContentText("UTF-8");
      } catch (err) {
        Logger.log(`  ⚠️ Error en página ${pagina}: ${err.message}`);
        break;
      }

      const extraidos = parsearHTMLBestForPets(html, cat.tipo, cat.animal);
      if (!extraidos.productos.length && !extraidos.excluidos.length) {
        Logger.log(`  Página ${pagina}: No se encontraron más productos.`);
        break;
      }

      extraidos.productos.forEach(p => {
        if (!productosMap[p.sku]) productosMap[p.sku] = p;
      });

      extraidos.excluidos.forEach(e => {
        if (!excluidosMap[e.sku]) excluidosMap[e.sku] = e;
      });

      Logger.log(`  Página ${pagina}: ${extraidos.productos.length} válidos, ${extraidos.excluidos.length} excluidos`);

      if (extraidos.productos.length + extraidos.excluidos.length < 15) {
        break;
      }

      pagina++;
      Utilities.sleep(CONFIG_BFP.DELAY_MS);
    }
  });

  return {
    productos: Object.values(productosMap),
    excluidos: Object.values(excluidosMap)
  };
}

function parsearHTMLBestForPets(html, tipoCat, animalPorDefecto) {
  const productos = [];
  const excluidos = [];
  const cards = html.split('<div class="product-miniature js-product-miniature"').slice(1);

  cards.forEach(c => {
    const idMatch = c.match(/data-id-product="(\d+)"/i);
    const brandMatch = c.match(/class="bfp-card__brand">([^<]+)<\/span>/i);
    const nameMatch = c.match(/class="product_name"[^>]*>[\s\S]*?<a[^>]*href="([^"]+)"[^>]*>([^<]+)<\/a>/i);
    const priceMatch = c.match(/class="price">([^<]+)<\/span>/i);
    const regPriceMatch = c.match(/class="regular-price">([^<]+)<\/span>/i);
    const badgeMatch = c.match(/class="bfp-card__badge">([^<]+)<\/span>/i);

    if (!idMatch || !nameMatch) return;

    const pid = idMatch[1];
    const url = nameMatch[1];
    const titulo = nameMatch[2].replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim();
    if (!titulo || titulo.length < 3) return;

    let marca = brandMatch ? brandMatch[1].trim() : "";
    if (!marca && titulo.includes(" ")) marca = titulo.split(" ")[0].trim();

    const parseCLP = (str) => {
      if (!str) return 0;
      const num = str.replace(/[^\d]/g, "");
      return num ? parseInt(num, 10) : 0;
    };

    const pAct = priceMatch ? parseCLP(priceMatch[1]) : 0;
    const pReg = regPriceMatch ? parseCLP(regPriceMatch[1]) : pAct;
    const pOrig = pReg < pAct ? pAct : pReg;
    const desc = pOrig > pAct ? Math.round((1 - pAct / pOrig) * 100) / 100 : 0;
    const pesoKg = extraerPesoKg(titulo);
    const pKg = (pesoKg && pesoKg > 0 && pAct > 0) ? Math.round(pAct / pesoKg) : null;
    const promo = badgeMatch ? badgeMatch[1].trim() : "";

    const clasif = clasificarProducto(titulo, "", tipoCat);

    // Ajustar animal si no se detectó
    if (!clasif.animal) clasif.animal = animalPorDefecto;

    const item = {
      sku: pid,
      marca: marca,
      animal: clasif.animal || animalPorDefecto,
      categoria: clasif.categoria || (tipoCat === "Arena" ? "Arena Sanitaria" : "Comida"),
      subcategoria: clasif.subcategoria || (tipoCat === "Arena" ? "Bentonita / Aglomerante" : "Seco"),
      producto: titulo,
      peso_kg: pesoKg,
      precio_original: pOrig,
      precio_actual: pAct,
      descuento: desc,
      promocion: promo,
      precio_por_kg: pKg,
      url: url,
      motivo: clasif.motivo,
      tienda: "BestForPets"
    };

    if (clasif.motivo === "Aprobado") {
      productos.push(item);
    } else {
      excluidos.push(item);
    }
  });

  return { productos, excluidos };
}

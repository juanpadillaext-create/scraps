/**
 * ==============================================================================
 * MÓDULO DE SCRAPING: PETCO CHILE (petco.cl)
 * ==============================================================================
 * Tienda: Petco Chile (SAP Commerce / Hybris)
 * Enfoque: Exclusivamente Comida de Perro, Comida de Gato y Arenas Sanitarias.
 * Descarte: Snacks, premios, areneros plásticos, antiparasitarios y juguetes.
 * ==============================================================================
 */

const CONFIG_PETCO = {
  HOJA_PETCO: "Petco",
  BASE_URL: "https://www.petco.cl",
  MAX_PAGINAS_PERRO: 8,
  MAX_PAGINAS_GATO: 6,
  MAX_PAGINAS_ARENA: 3,
  DELAY_MS: 900
};

const CATEGORIAS_PETCO = [
  {
    nombre: "Comida Perros",
    url: "https://www.petco.cl/petco-chile/es_CL/c/01-01-00",
    animal: "Perros",
    tipo: "Comida",
    maxPag: 8
  },
  {
    nombre: "Comida Gatos",
    url: "https://www.petco.cl/petco-chile/es_CL/c/02-01-00",
    animal: "Gatos",
    tipo: "Comida",
    maxPag: 6
  },
  {
    nombre: "Arenas Gatos",
    url: "https://www.petco.cl/petco-chile/es_CL/c/02-03-07",
    animal: "Gatos",
    tipo: "Arena",
    maxPag: 3
  }
];

function ejecutarPetcoAutomatico() {
  const libro = obtenerLibro();
  const fechaHoy = Utilities.formatDate(new Date(), CONFIG.TIMEZONE, "yyyy-MM-dd");
  Logger.log(`[Petco] Iniciando ejecución - Fecha: ${fechaHoy}`);

  const catalogoPrevio = cargarCatalogoPrevioTienda(libro, CONFIG_PETCO.HOJA_PETCO);
  Logger.log(`[Petco] SKUs previos en hoja: ${Object.keys(catalogoPrevio).length}`);

  const resultados = escanearPetco();
  Logger.log(`[Petco] Extraídos: ${resultados.productos.length} válidos, ${resultados.excluidos.length} excluidos.`);

  const comp = procesarVariacionesGenerico(resultados.productos, catalogoPrevio, fechaHoy, "Petco");

  actualizarHojaTienda(libro, CONFIG_PETCO.HOJA_PETCO, comp.catalogoActualizado);
  registrarVariaciones(libro, comp.variaciones);
  registrarExcluidos(libro, resultados.excluidos);

  // Refrescar Resumen Ejecutivo
  try {
    actualizarResumenEjecutivo(libro);
  } catch (errResumen) {
    Logger.log(`[Petco] ⚠️ Error al refrescar Resumen Ejecutivo: ${errResumen.message}`);
  }

  Logger.log(`[Petco] ✅ Completado:`);
  Logger.log(`   • Total activos: ${comp.catalogoActualizado.length}`);
  Logger.log(`   • Nuevos productos: ${comp.altasNuevas}`);
  Logger.log(`   • Variaciones de precio: ${comp.variaciones.length}`);
  Logger.log(`   • Sin cambios: ${comp.sinCambios}`);
}

function escanearPetco() {
  const productosMap = {};
  const excluidosMap = {};

  CATEGORIAS_PETCO.forEach(cat => {
    Logger.log(`[Petco] Escaneando categoría: ${cat.nombre}`);
    let pagina = 0; // Hybris usa currentPage en base 0

    while (pagina < cat.maxPag) {
      const url = `${cat.url}?currentPage=${pagina}`;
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
          Logger.log(`  Página ${pagina + 1}: Código ${resp.getResponseCode()}. Deteniendo.`);
          break;
        }

        html = resp.getContentText("UTF-8");
      } catch (err) {
        Logger.log(`  ⚠️ Error en página ${pagina + 1}: ${err.message}`);
        break;
      }

      const extraidos = parsearHTMLPetco(html, cat.tipo, cat.animal);
      if (!extraidos.productos.length && !extraidos.excluidos.length) {
        Logger.log(`  Página ${pagina + 1}: No se encontraron más productos.`);
        break;
      }

      extraidos.productos.forEach(p => {
        if (!productosMap[p.sku]) productosMap[p.sku] = p;
      });

      extraidos.excluidos.forEach(e => {
        if (!excluidosMap[e.sku]) excluidosMap[e.sku] = e;
      });

      Logger.log(`  Página ${pagina + 1}: ${extraidos.productos.length} válidos, ${extraidos.excluidos.length} excluidos`);

      if (extraidos.productos.length + extraidos.excluidos.length < 15) {
        break;
      }

      pagina++;
      Utilities.sleep(CONFIG_PETCO.DELAY_MS);
    }
  });

  return {
    productos: Object.values(productosMap),
    excluidos: Object.values(excluidosMap)
  };
}

function parsearHTMLPetco(html, tipoCat, animalPorDefecto) {
  const productos = [];
  const excluidos = [];
  const cards = html.split('<div class="product-item').slice(1);

  cards.forEach(c => {
    // 1. SKU (productCodePost, productCode o en el enlace /p/123456)
    const codeMatch = c.match(/name="productCodePost"\s+value="([^"]+)"/i) 
      || c.match(/name="productCode"\s+value="([^"]+)"/i)
      || c.match(/name="productCode"[^>]*value="([^"]+)"/i)
      || c.match(/\/p\/(\d+)/i)
      || c.match(/class="sku-grid"[^>]*>\s*(\d+)/i);

    if (!codeMatch) return;
    const pid = codeMatch[1].trim();

    // 2. Título (productNamePost, title en thumb, a.name, o img alt)
    const titlePostMatch = c.match(/name="productNamePost"\s+value="([^"]+)"/i);
    const linkThumbMatch = c.match(/<a class="thumb"[^>]*title="([^"]+)"/i);
    const imgMatch = c.match(/<img[^>]*title="([^"]+)"/i) || c.match(/<img[^>]*alt="([^"]+)"/i);
    const titleSpanMatch = c.match(/class="product-title"[^>]*>([\s\S]*?)<\/span>/i);

    let titulo = "";
    if (titlePostMatch && titlePostMatch[1]) {
      titulo = titlePostMatch[1].trim();
    } else if (titleSpanMatch && titleSpanMatch[1]) {
      titulo = titleSpanMatch[1].replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim();
    } else if (linkThumbMatch && linkThumbMatch[1]) {
      titulo = linkThumbMatch[1].trim();
    } else if (imgMatch && imgMatch[1]) {
      titulo = imgMatch[1].trim();
    }
    if (!titulo || titulo.length < 3) return;

    // 3. Enlace
    const linkMatch = c.match(/<a class="name"[^>]*href="([^"]+)"/i) || c.match(/<a class="thumb"[^>]*href="([^"]+)"/i);
    const urlRel = linkMatch ? linkMatch[1] : "";
    const urlFull = urlRel.startsWith("http") ? urlRel : (CONFIG_PETCO.BASE_URL + urlRel);

    // 4. Marca (grig-bran o primer palabra del título)
    const brandMatch = c.match(/class="grig-bran">([^<]+)<\/span>/i);
    let marca = brandMatch ? brandMatch[1].trim() : "";
    if (!marca) {
      const marcasConocidas = [
        "Royal Canin", "Bravery", "Acana", "Orijen", "Hills", "Hill's", "Pro Plan",
        "Brit", "Taste of the Wild", "WholeHearted", "Instinct", "Purina",
        "Diamond", "Nutrience", "Eukanuba", "Earthborn", "EveryYay", "Cat Chow", "Dog Chow"
      ];
      for (const m of marcasConocidas) {
        if (titulo.toLowerCase().startsWith(m.toLowerCase())) {
          marca = m;
          break;
        }
      }
      if (!marca) marca = titulo.split(" ")[0].trim();
    }

    // 5. Precios
    let pAct = 0;
    let pOrig = 0;
    const priceCurMatch = c.match(/id="precio"[^>]*>\s*\$?([\d\.,]+)/i);
    const priceOrigMatch = c.match(/class="price-strike"[^>]*>\s*\$?([\d\.,]+)/i) 
      || c.match(/name="productPostPrice"\s+value="([\d\.]+)"/i);

    if (priceCurMatch) {
      pAct = parseInt(priceCurMatch[1].replace(/[^\d]/g, ""), 10) || 0;
    }
    if (priceOrigMatch) {
      pOrig = parseInt(priceOrigMatch[1].replace(/[^\d]/g, ""), 10) || pAct;
    } else {
      pOrig = pAct;
    }

    const pFinalOrig = pOrig < pAct ? pAct : pOrig;
    const desc = pFinalOrig > pAct ? Math.round((1 - pAct / pFinalOrig) * 100) / 100 : 0;
    const pesoKg = extraerPesoKg(titulo);
    const pKg = (pesoKg && pesoKg > 0 && pAct > 0) ? Math.round(pAct / pesoKg) : null;

    // 6. Promoción
    const promoBadgeMatch = c.match(/class="discount-plp[^"]*"[\s\S]*?>\s*([^<]+)<\/a>/i);
    const promo = promoBadgeMatch ? promoBadgeMatch[1].trim() : (desc > 0 ? `${Math.round(desc * 100)}% Dcto` : "");

    // 7. Clasificación estricta (Comida y Arenas)
    const clasif = clasificarProducto(titulo, "", tipoCat);
    if (!clasif.animal) clasif.animal = animalPorDefecto;

    const item = {
      sku: pid,
      marca: marca,
      animal: clasif.animal || animalPorDefecto,
      categoria: clasif.categoria || (tipoCat === "Arena" ? "Arena Sanitaria" : "Comida"),
      subcategoria: clasif.subcategoria || (tipoCat === "Arena" ? "Bentonita / Aglomerante" : "Seco"),
      producto: titulo,
      peso_kg: pesoKg,
      precio_original: pFinalOrig,
      precio_actual: pAct,
      descuento: desc,
      promocion: promo,
      precio_por_kg: pKg,
      url: urlFull,
      motivo: clasif.motivo,
      tienda: "Petco"
    };

    if (clasif.motivo === "Aprobado") {
      productos.push(item);
    } else {
      excluidos.push(item);
    }
  });

  return { productos, excluidos };
}

/**
 * ==============================================================================
 * MÓDULO DE SCRAPING: JUMBO CHILE (jumbo.cl)
 * ==============================================================================
 * Tienda: Jumbo Cencosud Chile (VTEX Public Catalog API)
 * Enfoque: Exclusivamente Comida de Perro, Comida de Gato y Arenas Sanitarias.
 * Descarte: Snacks, premios, accesorios, juguetes y farmacia.
 * ==============================================================================
 */

const CONFIG_JUMBO = {
  HOJA_JUMBO: "Jumbo",
  API_BASE: "https://jumbocl.vtexcommercestable.com.br/api/catalog_system/pub/products/search",
  WEB_BASE: "https://www.jumbo.cl",
  PASO_PAGINACION: 50,
  MAX_PRODUCTOS_PERRO: 200,
  MAX_PRODUCTOS_GATO: 150,
  MAX_PRODUCTOS_ARENA: 50,
  DELAY_MS: 700
};

const CATEGORIAS_JUMBO = [
  {
    nombre: "Comida Perros",
    query: "alimento perro",
    animal: "Perros",
    tipo: "Comida",
    maxProds: 200
  },
  {
    nombre: "Comida Gatos",
    query: "alimento gato",
    animal: "Gatos",
    tipo: "Comida",
    maxProds: 150
  },
  {
    nombre: "Arenas Gatos",
    query: "arena gato",
    animal: "Gatos",
    tipo: "Arena",
    maxProds: 50
  }
];

function ejecutarJumboAutomatico() {
  const libro = obtenerLibro();
  const fechaHoy = Utilities.formatDate(new Date(), CONFIG.TIMEZONE, "yyyy-MM-dd");
  Logger.log(`[Jumbo] Iniciando ejecución - Fecha: ${fechaHoy}`);

  const catalogoPrevio = cargarCatalogoPrevioTienda(libro, CONFIG_JUMBO.HOJA_JUMBO);
  Logger.log(`[Jumbo] SKUs previos en hoja: ${Object.keys(catalogoPrevio).length}`);

  const resultados = escanearJumbo();
  Logger.log(`[Jumbo] Extraídos: ${resultados.productos.length} válidos, ${resultados.excluidos.length} excluidos.`);

  const comp = procesarVariacionesGenerico(resultados.productos, catalogoPrevio, fechaHoy, "Jumbo");

  actualizarHojaTienda(libro, CONFIG_JUMBO.HOJA_JUMBO, comp.catalogoActualizado);
  registrarVariaciones(libro, comp.variaciones);
  registrarExcluidos(libro, resultados.excluidos);

  // Refrescar Resumen Ejecutivo
  try {
    actualizarResumenEjecutivo(libro);
  } catch (errResumen) {
    Logger.log(`[Jumbo] ⚠️ Error al refrescar Resumen Ejecutivo: ${errResumen.message}`);
  }

  Logger.log(`[Jumbo] ✅ Completado:`);
  Logger.log(`   • Total activos: ${comp.catalogoActualizado.length}`);
  Logger.log(`   • Nuevos productos: ${comp.altasNuevas}`);
  Logger.log(`   • Variaciones de precio: ${comp.variaciones.length}`);
  Logger.log(`   • Sin cambios: ${comp.sinCambios}`);
}

function escanearJumbo() {
  const productosMap = {};
  const excluidosMap = {};

  CATEGORIAS_JUMBO.forEach(cat => {
    Logger.log(`[Jumbo] Consultando API VTEX para: ${cat.nombre}`);
    let desde = 0;

    while (desde < cat.maxProds) {
      const hasta = desde + CONFIG_JUMBO.PASO_PAGINACION - 1;
      const url = `${CONFIG_JUMBO.API_BASE}?ft=${encodeURIComponent(cat.query)}&_from=${desde}&_to=${hasta}`;

      let jsonItems = [];
      try {
        const resp = UrlFetchApp.fetch(url, {
          method: "get",
          headers: {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "application/json"
          },
          muteHttpExceptions: true
        });

        const status = resp.getResponseCode();
        if (status !== 200 && status !== 206) {
          Logger.log(`  Offset ${desde}-${hasta}: Código ${status}. Deteniendo.`);
          break;
        }

        jsonItems = JSON.parse(resp.getContentText("UTF-8"));
      } catch (err) {
        Logger.log(`  ⚠️ Error al conectar en offset ${desde}: ${err.message}`);
        break;
      }

      if (!Array.isArray(jsonItems) || jsonItems.length === 0) {
        Logger.log(`  Offset ${desde}: Fin de catálogo.`);
        break;
      }

      let validosLote = 0;
      let excluidosLote = 0;

      jsonItems.forEach(p => {
        const itemObj = (p.items && p.items.length > 0) ? p.items[0] : {};
        const seller = (itemObj.sellers && itemObj.sellers.length > 0) ? itemObj.sellers[0] : {};
        const offer = seller.commertialOffer || {};

        const pid = String(itemObj.itemId || p.productId || "").trim();
        const titulo = (p.productName || "").trim();
        if (!pid || !titulo || titulo.length < 3) return;

        const marca = (p.brand || "").trim();
        const linkRaw = p.link || "";
        const urlPublica = linkRaw.replace("jumbocl.vtexcommercestable.com.br", "www.jumbo.cl");

        const pAct = Math.round(offer.Price || 0);
        const pOrig = Math.round(offer.ListPrice || pAct);
        const pFinalOrig = pOrig < pAct ? pAct : pOrig;
        const desc = pFinalOrig > pAct ? Math.round((1 - pAct / pFinalOrig) * 100) / 100 : 0;
        const pesoKg = extraerPesoKg(titulo);
        const pKg = (pesoKg && pesoKg > 0 && pAct > 0) ? Math.round(pAct / pesoKg) : null;

        const clasif = clasificarProducto(titulo, (p.categories || []).join(" "), cat.tipo);
        if (!clasif.animal) clasif.animal = cat.animal;

        const item = {
          sku: pid,
          marca: marca,
          animal: clasif.animal || cat.animal,
          categoria: clasif.categoria || (cat.tipo === "Arena" ? "Arena Sanitaria" : "Comida"),
          subcategoria: clasif.subcategoria || (cat.tipo === "Arena" ? "Bentonita / Aglomerante" : "Seco"),
          producto: titulo,
          peso_kg: pesoKg,
          precio_original: pFinalOrig,
          precio_actual: pAct,
          descuento: desc,
          promocion: desc > 0 ? `${Math.round(desc * 100)}% Dcto` : "",
          precio_por_kg: pKg,
          url: urlPublica,
          motivo: clasif.motivo,
          tienda: "Jumbo"
        };

        if (clasif.motivo === "Aprobado") {
          if (!productosMap[pid]) productosMap[pid] = item;
          validosLote++;
        } else {
          if (!excluidosMap[pid]) excluidosMap[pid] = item;
          excluidosLote++;
        }
      });

      Logger.log(`  Offset ${desde}-${hasta}: ${validosLote} válidos, ${excluidosLote} excluidos`);

      if (jsonItems.length < CONFIG_JUMBO.PASO_PAGINACION) {
        break;
      }

      desde += CONFIG_JUMBO.PASO_PAGINACION;
      Utilities.sleep(CONFIG_JUMBO.DELAY_MS);
    }
  });

  return {
    productos: Object.values(productosMap),
    excluidos: Object.values(excluidosMap)
  };
}

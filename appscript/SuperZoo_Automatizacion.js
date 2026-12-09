/**
 * ==============================================================================
 * AUTOMATIZACIÓN DE SUPERZOO CHILE EN GOOGLE APPS SCRIPT
 * ==============================================================================
 * 
 * Proyecto: Monitoreo Semanal de Precios y Catálogo de Mascotas
 * Objetivo: Escaneo automático de SuperZoo.cl (Comida y Arenas Sanitarias)
 *            con detección de variaciones de precio y altas nuevas.
 * 
 * Modos de ejecución:
 * 1. Menú superior en Google Sheets: "🐾 SuperZoo Automatización"
 * 2. Trigger automático por tiempo (ej. cada lunes a las 04:00 AM)
 * ==============================================================================
 */

// --- CONFIGURACIÓN GLOBAL -----------------------------------------------------
const CONFIG = {
  SPREADSHEET_ID: "1iIUXcXI0JGtanS9FHHradKYjTutxn9TxKmyLJ85tviU", // Dejar vacío "" si se usa como script vinculado (Extensiones > Apps Script)
  HOJA_SUPERZOO: "SuperZoo",
  HOJA_VARIACIONES: "Variaciones_Semanales",
  HOJA_EXCLUIDOS: "Excluidos",
  BASE_URL: "https://www.superzoo.cl",
  TAMANO_PAGINA: 48,
  MAX_PAGINAS_POR_CAT: 12,
  DELAY_MS: 1000, // Pausa de cortesía entre peticiones para evitar 429
  TIMEZONE: "America/Santiago"
};

// Categorías oficiales auditadas en SuperZoo
const CATEGORIAS = [
  {
    nombre: "Comida Perros",
    cgid: "alimentos-perro",
    animal: "Perros",
    tipo: "Comida"
  },
  {
    nombre: "Comida Gatos",
    cgid: "alimentos-gato",
    animal: "Gatos",
    tipo: "Comida"
  },
  {
    nombre: "Arenas Gatos",
    cgid: "arena-y-accesorios-gato-cl",
    animal: "Gatos",
    tipo: "Arena"
  }
];

// --- PATRONES REGEX DE FILTRADO Y CLASIFICACIÓN -------------------------------
const PATRON_ARENA = /\barena\b|\barenas\b|\blitter\b|\bbentonita\b|\bs[ií]lice\b|\baglomerante\b|\baglutinante\b|\btofu\b|\bvegetal\b/i;
const PATRON_COMIDA = /\balimento\b|\bcomida\b|\bcroqueta|\bpellet|\bsec[oa]\b|\bh[uú]med[oa]\b|\blatas?\b|\bsobres?\b|\bsachets?\b|\bpouch|\bpat[eé]\b|\bsnacks?\b|\bpremios?\b|\bchuru\b|\bgolosina|\bgalletas?\b|\bbarf\b|\bprescrip|\bveterinar/i;
const PATRON_EXCLUSION = /\bbandeja\b|\barener[oa]\b|\bpala\b|\brascador\b|\bjuguete\b|\bcama\b|\bcasetas?\b|\btransportador\b|\bcorrea\b|\bcollar\b|\barn[eé]s\b|\bplato\b|\bcomedero\b|\bbebedero\b|\bfuente\b|\bbravecto\b|\bsimparica\b|\bnexgard\b|\bcredelio\b|\bpipeta\b|\bantiparasit\b|\bshampoo\b|\bcolonia\b|\bcepillo\b|\bcortau[ñn]as\b|\bpa[ñn]al\b|\bsabanillas?\b|\bdesodorante\b/i;
const PATRON_PESO = /(\d+(?:[.,]\d+)?)\s*(kgs?|kilos?|kg|g|gr|gramos?|l|litros?|lt)\b/i;

/**
 * Menú personalizado al abrir la hoja de cálculo.
 */
function onOpen() {
  const ui = SpreadsheetApp.getUi();
  ui.createMenu("🐾 Competencia Mascotas")
    .addItem("🚀 Ejecutar TODAS las tiendas", "ejecutarTodoAutomatico")
    .addSeparator()
    .addItem("📊 Actualizar Resumen Ejecutivo Ahora", "actualizarResumenEjecutivo")
    .addSeparator()
    .addItem("🛒 Benchmark Base SuperZoo (547 SKUs vs DMart)", "generarMatrizBaseSuperZoo")
    .addItem("⚡ Sincronizar Catálogo DMart (512 SKUs)", "sincronizarCatalogoDMart")
    .addSeparator()
    .addItem("🐶 SuperZoo (Solo)", "ejecutarSuperZooAutomatico")
    .addItem("🐱 Best for Pets (Solo)", "ejecutarBestForPetsAutomatico")
    .addItem("🐩 Petco Chile (Solo)", "ejecutarPetcoAutomatico")
    .addItem("🛒 Jumbo Mascotas (Solo)", "ejecutarJumboAutomatico")
    .addSeparator()
    .addItem("⏰ Activar Trigger Semanal (Lunes 04:00)", "crearTriggerSemanal")
    .addItem("🛑 Desactivar Trigger Automático", "eliminarTriggers")
    .addSeparator()
    .addItem("ℹ️ Estado de Automatización", "mostrarEstadoTrigger")
    .addToUi();
}

/**
 * Función orquestadora que ejecuta todas las tiendas en secuencia.
 */
function ejecutarTodoAutomatico() {
  const libro = obtenerLibro();
  Logger.log("==================================================================");
  Logger.log("🚀 INICIANDO AUDITORÍA MULTITIENDA SEMANAL (ALIMENTOS Y ARENAS)");
  Logger.log("==================================================================");

  // 1. SuperZoo
  try {
    Logger.log("\n--- [1/4] SUPERZOO ---");
    ejecutarSuperZooAutomatico();
  } catch (e) {
    Logger.log("❌ Error en SuperZoo: " + e.message);
  }

  // 2. Best for Pets
  try {
    Logger.log("\n--- [2/4] BEST FOR PETS ---");
    ejecutarBestForPetsAutomatico();
  } catch (e) {
    Logger.log("❌ Error en Best for Pets: " + e.message);
  }

  // 3. Petco Chile
  try {
    Logger.log("\n--- [3/4] PETCO CHILE ---");
    ejecutarPetcoAutomatico();
  } catch (e) {
    Logger.log("❌ Error en Petco: " + e.message);
  }

  // 4. Jumbo Cencosud
  try {
    Logger.log("\n--- [4/4] JUMBO CHILE ---");
    ejecutarJumboAutomatico();
  } catch (e) {
    Logger.log("❌ Error en Jumbo: " + e.message);
  }

  // 5. Actualización final consolidada del Resumen Ejecutivo
  try {
    Logger.log("\n--- [5/5] ACTUALIZANDO RESUMEN EJECUTIVO CONSOLIDADO ---");
    actualizarResumenEjecutivo(libro);
  } catch (e) {
    Logger.log("❌ Error al actualizar Resumen Ejecutivo: " + e.message);
  }

  Logger.log("\n==================================================================");
  Logger.log("✅ AUDITORÍA MULTITIENDA Y RESUMEN EJECUTIVO COMPLETADOS CON ÉXITO");
  Logger.log("==================================================================");
}

/**
 * Función principal ejecutada por el trigger o manualmente desde el menú.
 */
function ejecutarSuperZooAutomatico() {
  const libro = obtenerLibro();
  const fechaHoy = Utilities.formatDate(new Date(), CONFIG.TIMEZONE, "yyyy-MM-dd");
  Logger.log(`[SuperZoo] Iniciando ejecución automática - Fecha: ${fechaHoy}`);

  // 1. Obtener catálogo anterior para detección de cambios
  const catalogoPrevio = cargarCatalogoPrevio(libro);
  Logger.log(`[SuperZoo] SKUs previos en base de datos: ${Object.keys(catalogoPrevio).length}`);

  // 2. Escaneo en vivo vía API interna Demandware (Search-UpdateGrid)
  const resultados = escanearSuperZoo();
  const productosNuevos = resultados.productos;
  const productosExcluidos = resultados.excluidos;
  Logger.log(`[SuperZoo] Productos extraídos: ${productosNuevos.length} válidos, ${productosExcluidos.length} excluidos.`);

  // 3. Comparación y deduplicación inteligente
  const resultadoComparacion = procesarVariaciones(productosNuevos, catalogoPrevio, fechaHoy);
  
  // 4. Escribir resultados en las hojas correspondientes
  actualizarHojaSuperZoo(libro, resultadoComparacion.catalogoActualizado);
  registrarVariaciones(libro, resultadoComparacion.variaciones);
  registrarExcluidos(libro, productosExcluidos);

  // 5. Refrescar Resumen Ejecutivo
  try {
    actualizarResumenEjecutivo(libro);
  } catch (errResumen) {
    Logger.log(`[SuperZoo] ⚠️ Error al refrescar Resumen Ejecutivo: ${errResumen.message}`);
  }

  Logger.log(`[SuperZoo] ✅ Proceso completado:`);
  Logger.log(`   • Total activos: ${resultadoComparacion.catalogoActualizado.length}`);
  Logger.log(`   • Nuevos productos: ${resultadoComparacion.altasNuevas}`);
  Logger.log(`   • Variaciones de precio: ${resultadoComparacion.variaciones.length}`);
  Logger.log(`   • Sin cambios: ${resultadoComparacion.sinCambios}`);
}

/**
 * Obtiene el Spreadsheet ya sea que esté vinculado (contenedor) o por ID.
 */
function obtenerLibro() {
  try {
    const activo = SpreadsheetApp.getActiveSpreadsheet();
    if (activo) return activo;
  } catch (e) {
    Logger.log("No se detectó hoja activa como contenedor, intentando abrir por ID: " + e.message);
  }
  if (CONFIG.SPREADSHEET_ID && CONFIG.SPREADSHEET_ID.trim() !== "") {
    try {
      return SpreadsheetApp.openById(CONFIG.SPREADSHEET_ID);
    } catch (err) {
      throw new Error("No se pudo abrir la hoja por ID: " + err.message);
    }
  }
  throw new Error("No se pudo obtener la hoja de cálculo.");
}

/**
 * Carga el catálogo existente de la hoja 'SuperZoo' para comparar precios.
 */
function cargarCatalogoPrevio(libro) {
  return cargarCatalogoPrevioTienda(libro, CONFIG.HOJA_SUPERZOO);
}

/**
 * Escanea SuperZoo consultando las rutas de catálogo público y Search-UpdateGrid.
 */
function escanearSuperZoo() {
  const productosMap = {};
  const excluidosMap = {};

  CATEGORIAS.forEach(cat => {
    Logger.log(`[SuperZoo] Escaneando categoría: ${cat.nombre} (${cat.cgid})`);
    let inicio = 0;
    let pagina = 1;

    while (pagina <= CONFIG.MAX_PAGINAS_POR_CAT) {
      const url = `${CONFIG.BASE_URL}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Search-UpdateGrid?cgid=${cat.cgid}&start=${inicio}&sz=${CONFIG.TAMANO_PAGINA}`;
      
      let html = "";
      try {
        const respuesta = UrlFetchApp.fetch(url, {
          method: "get",
          headers: {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "es-CL,es;q=0.9"
          },
          muteHttpExceptions: true
        });

        if (respuesta.getResponseCode() !== 200) {
          Logger.log(`  Página ${pagina}: Código ${respuesta.getResponseCode()}. Deteniendo paginación.`);
          break;
        }

        html = respuesta.getContentText("UTF-8");
      } catch (err) {
        Logger.log(`  ⚠️ Error al conectar en página ${pagina}: ${err.message}`);
        break;
      }

      const extraidos = extraerProductosDesdeHTML(html, cat.tipo);
      if (!extraidos.productos.length && !extraidos.excluidos.length) {
        Logger.log(`  Página ${pagina}: Fin del catálogo.`);
        break;
      }

      extraidos.productos.forEach(p => {
        if (!productosMap[p.sku]) {
          productosMap[p.sku] = p;
        }
      });

      extraidos.excluidos.forEach(e => {
        if (!excluidosMap[e.sku]) {
          excluidosMap[e.sku] = e;
        }
      });

      Logger.log(`  Página ${pagina} (offset ${inicio}): ${extraidos.productos.length} válidos, ${extraidos.excluidos.length} excluidos`);

      // Si la página devolvió menos items que el tamaño solicitado, se alcanzó el final
      if (extraidos.productos.length + extraidos.excluidos.length < 10) {
        break;
      }

      inicio += CONFIG.TAMANO_PAGINA;
      pagina++;
      Utilities.sleep(CONFIG.DELAY_MS);
    }
  });

  return {
    productos: Object.values(productosMap),
    excluidos: Object.values(excluidosMap)
  };
}

/**
 * Limpia y normaliza el nombre del producto para cruce con PedidosYa.
 */
function limpiarNombreProducto(nombre, pesoStr) {
  if (!nombre) return "";
  let t = nombre;
  t = t.replace(/&quot;/g, '"')
       .replace(/&amp;/g, '&')
       .replace(/&lt;/g, '<')
       .replace(/&gt;/g, '>')
       .replace(/&ntilde;/g, 'ñ')
       .replace(/&Ntilde;/g, 'Ñ')
       .replace(/&aacute;/g, 'á')
       .replace(/&eacute;/g, 'é')
       .replace(/&iacute;/g, 'í')
       .replace(/&oacute;/g, 'ó')
       .replace(/&uacute;/g, 'ú')
       .replace(/&Aacute;/g, 'Á')
       .replace(/&Eacute;/g, 'É')
       .replace(/&Iacute;/g, 'Í')
       .replace(/&Oacute;/g, 'Ó')
       .replace(/&Uacute;/g, 'Ú');

  t = t.replace(/\u00a0/g, ' ').replace(/[\u200b\ufeff]/g, '');
  t = t.replace(/[®™©¡!¿?*#~•|]/g, ' ');
  t = t.replace(/[""«»“”]/g, '"')
       .replace(/[''‘’´`]/g, "'")
       .replace(/[–—]/g, '-');
  t = t.replace(/\s+/g, ' ').trim();
  t = t.replace(/\s*-\s*$/, '').trim();

  if (pesoStr) {
    const pClean = pesoStr.trim().toLowerCase().replace(",", ".");
    const pEscaped = pClean.replace(".", "[.,]").replace(/\s+/g, "\\s*");
    const regPeso = new RegExp("\\b" + pEscaped + "\\b", "i");
    if (!regPeso.test(t.toLowerCase().replace(",", "."))) {
      let pFmt = pClean.replace(/kgs?/g, "kg").replace(/kilos?/g, "kg");
      pFmt = pFmt.replace(/(\d+(?:\.\d+)?)\s*kg/g, "$1 kg");
      pFmt = pFmt.replace(/(\d+)\s*g/g, "$1 g");
      t = `${t} ${pFmt}`;
    }
  }

  return t.replace(/\s+/g, ' ').trim();
}

/**
 * Limpia el texto de la descripción eliminando etiquetas HTML y entidades.
 */
function limpiarDescripcion(descRaw) {
  if (!descRaw) return "";
  let t = descRaw;
  t = t.replace(/&quot;/g, '"')
       .replace(/&amp;/g, '&')
       .replace(/&ntilde;/g, 'ñ')
       .replace(/&Ntilde;/g, 'Ñ')
       .replace(/&aacute;/g, 'á')
       .replace(/&eacute;/g, 'é')
       .replace(/&iacute;/g, 'í')
       .replace(/&oacute;/g, 'ó')
       .replace(/&uacute;/g, 'ú')
       .replace(/&Aacute;/g, 'Á')
       .replace(/&Eacute;/g, 'É')
       .replace(/&Iacute;/g, 'Í')
       .replace(/&Oacute;/g, 'Ó')
       .replace(/&Uacute;/g, 'Ú');

  t = t.replace(/<[^>]+>/g, ' ');
  t = t.replace(/\u00a0/g, ' ').replace(/[\u200b\ufeff]/g, '');
  t = t.replace(/\s+/g, ' ').trim();
  return t;
}

/**
 * Consulta Product-Variation en SuperZoo para expandir variantes por presentación.
 */
function obtenerVariacionesSuperZoo(pid) {
  const url = `${CONFIG.BASE_URL}/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid=${encodeURIComponent(pid)}`;
  try {
    const resp = UrlFetchApp.fetch(url, {
      method: "get",
      headers: {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/json",
        "X-Requested-With": "XMLHttpRequest"
      },
      muteHttpExceptions: true
    });

    if (resp.getResponseCode() !== 200) return null;
    const json = JSON.parse(resp.getContentText("UTF-8"));
    const prod = json.product;
    if (!prod) return null;

    const baseDesc = limpiarDescripcion(prod.shortDescription || prod.longDescription || "");
    const baseEan = prod.ean || "";
    const baseWeight = prod.productWeight ? parseFloat(prod.productWeight) : null;

    const varAttrs = prod.variationAttributes || [];
    const variantes = [];

    varAttrs.forEach(attr => {
      const vals = attr.values || [];
      const attrId = attr.id || "ML_Peso";
      vals.forEach(val => {
        let vUrl = val.url;
        if (!vUrl && val.value) {
          vUrl = CONFIG.BASE_URL + "/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?dwvar_" + pid + "_" + attrId + "=" + encodeURIComponent(val.value) + "&pid=" + pid + "&quantity=1";
        }
        if (!vUrl) return;
        if (vUrl.indexOf("http") !== 0) vUrl = CONFIG.BASE_URL + vUrl;

        try {
          const vResp = UrlFetchApp.fetch(vUrl, {
            method: "get",
            headers: {
              "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
              "Accept": "application/json",
              "X-Requested-With": "XMLHttpRequest"
            },
            muteHttpExceptions: true
          });
          if (vResp.getResponseCode() === 200) {
            const vJson = JSON.parse(vResp.getContentText("UTF-8"));
            let vp = vJson.product;
            if (vp && vp.id) {
              // Si devolvió el rango maestro no seleccionado, buscar la variante hija específica
              if (!vp.price || !vp.price.sales || vp.price.type === "range") {
                const subAttrs = vp.variationAttributes || [];
                for (let si = 0; si < subAttrs.length; si++) {
                  const sVals = subAttrs[si].values || [];
                  for (let svi = 0; svi < sVals.length; svi++) {
                    if (sVals[svi].displayValue && val.displayValue && sVals[svi].displayValue.toLowerCase().trim() === val.displayValue.toLowerCase().trim()) {
                      let cUrl = sVals[svi].url;
                      if (!cUrl && sVals[svi].value) {
                        cUrl = CONFIG.BASE_URL + "/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?dwvar_" + vp.id + "_" + (subAttrs[si].id || attrId) + "=" + encodeURIComponent(sVals[svi].value) + "&pid=" + vp.id + "&quantity=1";
                      }
                      if (cUrl) {
                        if (cUrl.indexOf("http") !== 0) cUrl = CONFIG.BASE_URL + cUrl;
                        const rSub = UrlFetchApp.fetch(cUrl, {
                          method: "get",
                          headers: { "User-Agent": "Mozilla/5.0", "Accept": "application/json", "X-Requested-With": "XMLHttpRequest" },
                          muteHttpExceptions: true
                        });
                        if (rSub.getResponseCode() === 200) {
                          const jSub = JSON.parse(rSub.getContentText("UTF-8"));
                          if (jSub.product && jSub.product.id) vp = jSub.product;
                        }
                      }
                      break;
                    }
                  }
                }
              }

              let vSales = vp.price && vp.price.sales ? vp.price.sales.value : null;
              if (!vSales && vp.price && vp.price.type === "range" && vp.price.min && vp.price.min.sales) {
                vSales = vp.price.min.sales.value;
              }
              const vList = vp.price && vp.price.list ? vp.price.list.value : vSales;
              const vWeight = vp.productWeight ? parseFloat(vp.productWeight) : (extraerPesoKg(val.displayValue) || baseWeight);
              const vDesc = limpiarDescripcion(vp.shortDescription || vp.longDescription || baseDesc);

              variantes.push({
                sku: String(vp.id),
                productName: vp.productName || prod.productName,
                pesoStr: val.displayValue || "",
                pesoKg: vWeight,
                precioActual: vSales ? parseInt(vSales, 10) : 0,
                precioOriginal: vList ? parseInt(vList, 10) : (vSales ? parseInt(vSales, 10) : 0),
                ean: vp.ean || baseEan,
                descripcion: vDesc,
                url: vp.selectedProductUrl ? (CONFIG.BASE_URL + vp.selectedProductUrl) : ""
              });
            }
          }
        } catch (eVar) {
          // Si falla una sub-variante individual, continuar con las demás
        }
      });
    });

    return {
      variantes: variantes,
      baseDesc: baseDesc,
      baseEan: baseEan,
      baseWeight: baseWeight
    };
  } catch (err) {
    return null;
  }
}

/**
 * Parsea el HTML de Search-UpdateGrid dividiendo por tarjetas de producto.
 */
function extraerProductosDesdeHTML(html, tipoEsperado) {
  const productos = [];
  const excluidos = [];

  // Dividir por bloques de producto
  const tarjetas = html.split('<div class="product" data-pid="').slice(1);

  tarjetas.forEach(c => {
    const pid = c.split('"')[0];
    if (!pid) return;

    // Extracción de campos
    const catMatch = c.match(/data-cat="([^"]+)"/i);
    const brandMatch = c.match(/class="product-brand[^"]*">([^<]+)<\/span>/i);
    const titleMatch = c.match(/<h2[^>]*>([\s\S]*?)<\/h2>/i);
    const priceMatch = c.match(/class="sales"[\s\S]*?class="value"[^>]*content="(\d+)"/i);
    const strikeMatch = c.match(/class="strike-through"[\s\S]*?class="value"[^>]*content="(\d+)"/i);
    const linkMatch = c.match(/<a class="link"[^>]*href="([^"]+)"/i);

    const titulo = titleMatch ? titleMatch[1].replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim() : "";
    const dataCat = catMatch ? catMatch[1] : "";
    if (!titulo || titulo.length < 3) return;

    let marca = brandMatch ? brandMatch[1].replace(/\s+/g, " ").trim() : "";
    if (!marca && titulo.includes(" - ")) {
      marca = titulo.split(" - ")[0].trim();
    }

    // Promoción visual
    let promocion = "";
    const promoImgMatch = c.match(/class="product-promo[^"]*"[\s\S]*?<img[^>]*src="([^"]+)"/i);
    if (promoImgMatch) {
      const src = promoImgMatch[1];
      const fname = src.split("/").pop().toLowerCase();
      if (fname.includes("-2.png")) {
        promocion = fname.replace("-2.png", "") + "% en 2da unidad";
      } else if (fname.includes("precio-bomba") || fname.includes("superprecios")) {
        promocion = "Super Precio";
      } else if (/^\d+\.png$/.test(fname)) {
        promocion = fname.replace(".png", "") + "% Dcto";
      } else {
        promocion = fname.replace(".png", "").replace("-liqui", " Liquidación");
      }
    }

    const pesoKg = extraerPesoKg(titulo);
    const precioActual = priceMatch ? parseInt(priceMatch[1], 10) : 0;
    const precioOriginal = strikeMatch ? parseInt(strikeMatch[1], 10) : precioActual;
    const precioFinalOriginal = precioOriginal < precioActual ? precioActual : precioOriginal;
    const descuento = precioFinalOriginal > precioActual ? Math.round((1 - precioActual / precioFinalOriginal) * 100) / 100 : 0;
    const urlCompleta = linkMatch ? (CONFIG.BASE_URL + linkMatch[1]) : "";

    // Si es producto maestro (_m), expandir variantes para obtener ambos/múltiples precios
    if (pid.indexOf("_m") !== -1) {
      const dataVar = obtenerVariacionesSuperZoo(pid);
      if (dataVar && dataVar.variantes && dataVar.variantes.length > 0) {
        dataVar.variantes.forEach(v => {
          const vTitulo = limpiarNombreProducto(v.productName || titulo, v.pesoStr || (v.pesoKg ? `${v.pesoKg} kg` : ""));
          const clasifV = clasificarProducto(vTitulo, dataCat, tipoEsperado);
          if (clasifV.subcategoria === "Snacks") {
            clasifV.motivo = "Excluido: Snacks (Regla estricta)";
            clasifV.categoria = "Excluido";
          }

          const pAct = v.precioActual || precioActual;
          const pOrig = v.precioOriginal || (precioFinalOriginal < pAct ? pAct : precioFinalOriginal);
          const descV = pOrig > pAct ? Math.round((1 - pAct / pOrig) * 100) / 100 : 0;
          const pKg = (v.pesoKg && v.pesoKg > 0 && pAct > 0) ? Math.round(pAct / v.pesoKg) : null;

          const itemVar = {
            sku: v.sku,
            marca: marca,
            animal: clasifV.animal || "",
            categoria: clasifV.categoria || "",
            subcategoria: clasifV.subcategoria || "",
            producto: vTitulo,
            peso_kg: v.pesoKg,
            precio_original: pOrig,
            precio_actual: pAct,
            descuento: descV,
            promocion: promocion,
            precio_por_kg: pKg,
            url: v.url || urlCompleta,
            descripcion: v.descripcion || dataVar.baseDesc,
            ean: v.ean || dataVar.baseEan,
            motivo: clasifV.motivo
          };

          if (clasifV.motivo === "Aprobado") {
            productos.push(itemVar);
          } else {
            excluidos.push(itemVar);
          }
        });
        return; // Salta al siguiente producto porque ya procesó las variantes
      }
    }

    // Producto simple (sin variantes)
    let descSimple = "";
    let eanSimple = "";
    let pesoKgFinal = pesoKg;

    const dataSimple = obtenerVariacionesSuperZoo(pid);
    if (dataSimple) {
      descSimple = dataSimple.baseDesc || "";
      eanSimple = dataSimple.baseEan || "";
      if (!pesoKgFinal && dataSimple.baseWeight) {
        pesoKgFinal = dataSimple.baseWeight;
      }
    }

    const tituloLimpio = limpiarNombreProducto(titulo, pesoKgFinal ? `${pesoKgFinal} kg` : "");
    const clasif = clasificarProducto(tituloLimpio, dataCat, tipoEsperado);
    if (clasif.subcategoria === "Snacks") {
      clasif.motivo = "Excluido: Snacks (Regla estricta)";
      clasif.categoria = "Excluido";
    }

    const precioPorKg = (pesoKgFinal && pesoKgFinal > 0 && precioActual > 0) ? Math.round(precioActual / pesoKgFinal) : null;

    const item = {
      sku: pid,
      marca: marca,
      animal: clasif.animal || "",
      categoria: clasif.categoria || "",
      subcategoria: clasif.subcategoria || "",
      producto: tituloLimpio,
      peso_kg: pesoKgFinal,
      precio_original: precioFinalOriginal,
      precio_actual: precioActual,
      descuento: descuento,
      promocion: promocion,
      precio_por_kg: precioPorKg,
      url: urlCompleta,
      descripcion: descSimple,
      ean: eanSimple,
      motivo: clasif.motivo
    };

    if (clasif.motivo === "Aprobado") {
      productos.push(item);
    } else {
      excluidos.push(item);
    }
  });

  return { productos, excluidos };
}

/**
 * Clasifica producto según reglas de negocio idénticas al agente en Python.
 */
function clasificarProducto(titulo, dataCat, tipoEsperado) {
  const fuente = `${titulo} ${dataCat || ""}`.toLowerCase();
  const esArena = PATRON_ARENA.test(fuente);
  const esComida = PATRON_COMIDA.test(fuente);

  // 1. Exclusión estricta de accesorios, farmacia o higiene
  if (PATRON_EXCLUSION.test(fuente)) {
    if (esArena && !/\bpala\b|\bbandeja\b|\bfiltro\b|\bdesodorizante\b/i.test(fuente)) {
      // Permitido si es arena sanitaria con descripción que menciona arenero
    } else {
      return { animal: null, categoria: null, subcategoria: null, motivo: "Accesorio, farmacia o higiene excluida" };
    }
  }

  // 2. Arenas Sanitarias
  if (tipoEsperado === "Arena" || esArena) {
    if (!esArena) {
      return { animal: null, categoria: null, subcategoria: null, motivo: "No es arena (accesorio en categoría de arena)" };
    }
    let subtipo = "Bentonita / Aglomerante";
    if (/s[ií]lice|cristal/i.test(fuente)) {
      subtipo = "Cristales de Sílice";
    } else if (/tofu|vegetal|biodegradable|maiz|maíz|madera/i.test(fuente)) {
      subtipo = "Ecológica / Biodegradable";
    }
    return { animal: "Gatos", categoria: "Arena Sanitaria", subcategoria: subtipo, motivo: "Aprobado" };
  }

  // 3. Comida de Mascotas
  if (esComida || /alimento/i.test(dataCat) || /perro|gato/i.test(fuente)) {
    const fuenteNoRc = fuente.replace(/royal canin/gi, "");
    const esPerro = /\b(para perros?|perros?|canin[oa]s?|dogs?|cachorr[oa]s?|puppy)\b/i.test(fuenteNoRc) || /perro/i.test(dataCat);
    const esGato = /\b(para gatos?|gatos?|felin[oa]s?|cats?|gatit[oa]s?|kitten)\b/i.test(fuente) || /gato/i.test(dataCat);
    const animal = (esPerro && !esGato) ? "Perros" : ((esGato && !esPerro) ? "Gatos" : "Por revisar");

    let subtipo = "Seco";
    if (/snack|\bpremios?\b|\bchuru\b|\bgolosina|\bgalleta/i.test(fuente)) {
      subtipo = "Snacks";
      return { animal, categoria: "Excluido", subcategoria: "Snacks", motivo: "Excluido: Snacks (Regla estricta)" };
    } else if (/h[uú]med|\blatas?\b|\bsobres?\b|\bpouch|\bpat[eé]\b|\bsopa\b/i.test(fuente)) {
      subtipo = "Húmedo";
    } else if (/medicad|prescrip|veterinar|renal|urinary|hepatic|gastro|cardiac|satiety|recovery/i.test(fuente)) {
      subtipo = "Medicado / Prescripción";
    }

    return { animal, categoria: "Comida", subcategoria: subtipo, motivo: "Aprobado" };
  }

  return { animal: null, categoria: null, subcategoria: null, motivo: "No corresponde a comida ni arena" };
}

/**
 * Extrae peso del producto en Kilogramos.
 */
function extraerPesoKg(titulo) {
  const match = titulo.match(PATRON_PESO);
  if (!match) return null;
  const cantidad = parseFloat(match[1].replace(",", "."));
  const unidad = match[2].toLowerCase();
  if (["g", "gr", "gramos"].includes(unidad)) {
    return Math.round((cantidad / 1000.0) * 1000) / 1000;
  }
  return Math.round(cantidad * 100) / 100;
}

/**
 * Compara los productos escaneados con el histórico previo.
 */
function procesarVariaciones(productosNuevos, catalogoPrevio, fechaHoy) {
  return procesarVariacionesGenerico(productosNuevos, catalogoPrevio, fechaHoy, "SuperZoo");
}

/**
 * Procesa variaciones de cualquier tienda contra su catálogo previo.
 */
function procesarVariacionesGenerico(productosNuevos, catalogoPrevio, fechaHoy, nombreTienda) {
  const catalogoActualizado = [];
  const variaciones = [];
  let altasNuevas = 0;
  let sinCambios = 0;

  productosNuevos.forEach(p => {
    const previo = catalogoPrevio[p.sku];

    if (!previo) {
      p.estado_semana = `NUEVO (${fechaHoy})`;
      altasNuevas++;
    } else {
      const precioHoy = p.precio_actual;
      const precioAnt = previo.precio_actual;

      if (precioHoy === precioAnt) {
        p.estado_semana = "Sin cambios";
        sinCambios++;
      } else {
        const dif = precioHoy - precioAnt;
        const tipo = dif < 0 ? "Bajó (Oferta)" : "Subió";
        const difSigno = dif > 0 ? `+${dif.toLocaleString("es-CL")}` : dif.toLocaleString("es-CL");
        p.estado_semana = `${tipo} (${difSigno})`;

        variaciones.push({
          fecha: fechaHoy,
          tienda: nombreTienda,
          sku: p.sku,
          marca: p.marca,
          animal: p.animal,
          producto: p.producto,
          precio_anterior: precioAnt,
          precio_nuevo: precioHoy,
          diferencia: dif,
          variacion_pct: precioAnt > 0 ? (dif / precioAnt) : 0,
          promocion: p.promocion,
          tipo_cambio: tipo,
          url: p.url
        });
      }
    }

    catalogoActualizado.push(p);
  });

  return {
    catalogoActualizado,
    variaciones,
    altasNuevas,
    sinCambios
  };
}

/**
 * Actualiza la hoja principal 'SuperZoo' con formato profesional.
 */
function actualizarHojaSuperZoo(libro, catalogo) {
  actualizarHojaTienda(libro, CONFIG.HOJA_SUPERZOO, catalogo);
}

/**
 * Carga el catálogo existente de cualquier hoja para comparar precios.
 */
function cargarCatalogoPrevioTienda(libro, nombreHoja) {
  const hoja = libro.getSheetByName(nombreHoja);
  if (!hoja) return {};

  const numFilas = hoja.getLastRow();
  if (numFilas <= 1) return {};

  const numCols = Math.max(hoja.getLastColumn(), 16);
  const datos = hoja.getRange(2, 1, numFilas - 1, numCols).getValues();
  const catalogo = {};

  datos.forEach(row => {
    const sku = String(row[0] || "").trim();
    if (!sku) return;

    let precioActual = 0;
    if (typeof row[8] === "number") {
      precioActual = row[8];
    } else {
      const match = String(row[8] || "").replace(/[^\d]/g, "");
      precioActual = match ? parseInt(match, 10) : 0;
    }

    let precioOriginal = 0;
    if (typeof row[7] === "number") {
      precioOriginal = row[7];
    } else {
      const match = String(row[7] || "").replace(/[^\d]/g, "");
      precioOriginal = match ? parseInt(match, 10) : precioActual;
    }

    catalogo[sku] = {
      sku: sku,
      marca: row[1] || "",
      animal: row[2] || "",
      categoria: row[3] || "",
      subcategoria: row[4] || "",
      producto: row[5] || "",
      peso_kg: row[6] || null,
      precio_original: precioOriginal,
      precio_actual: precioActual,
      descuento: row[9] || 0,
      promocion: row[10] || "",
      precio_kg: row[11] || null,
      estado_semana: row[12] || "",
      enlace: row[13] || "",
      descripcion: row[14] || "",
      ean: row[15] || ""
    };
  });

  return catalogo;
}

/**
 * Actualiza cualquier hoja de tienda con formato profesional estándar.
 */
function actualizarHojaTienda(libro, nombreHoja, catalogo) {
  let hoja = libro.getSheetByName(nombreHoja);
  if (!hoja) {
    hoja = libro.insertSheet(nombreHoja);
  }

  // Ordenar alfabéticamente por Marca y luego Producto
  catalogo.sort((a, b) => (a.marca || "").localeCompare(b.marca || "") || (a.producto || "").localeCompare(b.producto || ""));

  const encabezados = [
    "SKU", "Marca", "Animal", "Categoría", "Subcategoría", "Producto",
    "Peso (Kg)", "Precio Original", "Precio Actual", "% Descuento",
    "Promoción", "Precio / Kg", "Estado Semana", "Enlace", "Descripción", "EAN"
  ];

  const filas = catalogo.map(p => [
    p.sku,
    p.marca,
    p.animal,
    p.categoria,
    p.subcategoria,
    p.producto,
    p.peso_kg || "",
    p.precio_original || "",
    p.precio_actual || "",
    p.descuento || 0,
    p.promocion || "",
    p.precio_por_kg || "",
    p.estado_semana || "Activo",
    p.url ? `=HYPERLINK("${p.url}"; "Ver producto")` : "",
    p.descripcion || "",
    p.ean || ""
  ]);

  // Limpiar y escribir
  hoja.clearContents();
  hoja.getRange(1, 1, 1, encabezados.length).setValues([encabezados]);

  if (filas.length > 0) {
    hoja.getRange(2, 1, filas.length, encabezados.length).setValues(filas);

    // Formateo de números y columnas individualmente (evita error de selección multicolumna)
    hoja.getRange(2, 7, filas.length, 1).setNumberFormat("0.00");      // Col 7: Peso (Kg)
    hoja.getRange(2, 8, filas.length, 1).setNumberFormat('"$"#,##0');  // Col 8: Precio Original
    hoja.getRange(2, 9, filas.length, 1).setNumberFormat('"$"#,##0');  // Col 9: Precio Actual
    hoja.getRange(2, 10, filas.length, 1).setNumberFormat("0.0%");     // Col 10: % Descuento
    hoja.getRange(2, 12, filas.length, 1).setNumberFormat('"$"#,##0'); // Col 12: Precio / Kg

    hoja.setColumnWidth(15, 300); // Col 15: Descripción
    hoja.setColumnWidth(16, 120); // Col 16: EAN

    // Colores condicionales suaves para Estado Semana
    const rangoEstado = hoja.getRange(2, 13, filas.length, 1);
    const valoresEstado = rangoEstado.getValues();
    const fondos = [];

    valoresEstado.forEach(val => {
      const txt = String(val[0]);
      if (txt.startsWith("Bajó")) {
        fondos.push(["#E2EFDA"]); // Verde suave
      } else if (txt.startsWith("Subió")) {
        fondos.push(["#FCE4D6"]); // Rojo suave
      } else if (txt.startsWith("NUEVO")) {
        fondos.push(["#DDEBF7"]); // Azul suave
      } else {
        fondos.push(["#FFFFFF"]); // Blanco
      }
    });
    rangoEstado.setBackgrounds(fondos);
  }

  // Estilo de encabezados
  const rangoHeader = hoja.getRange(1, 1, 1, encabezados.length);
  rangoHeader.setBackground("#1F497D");
  rangoHeader.setFontColor("#FFFFFF");
  rangoHeader.setFontWeight("bold");
  rangoHeader.setHorizontalAlignment("center");
  hoja.setFrozenRows(1);
}

/**
 * Agrega las variaciones de precio ocurridas a 'Variaciones_Semanales'.
 */
function registrarVariaciones(libro, variaciones) {
  if (!variaciones || variaciones.length === 0) return;

  let hoja = libro.getSheetByName(CONFIG.HOJA_VARIACIONES);
  if (!hoja) {
    hoja = libro.insertSheet(CONFIG.HOJA_VARIACIONES);
    const encabezados = [
      "Fecha", "Tienda", "SKU", "Marca", "Animal", "Producto",
      "Precio Anterior", "Precio Nuevo", "Diferencia ($)", "Variación (%)",
      "Promoción", "Tipo Cambio", "Enlace"
    ];
    hoja.getRange(1, 1, 1, encabezados.length).setValues([encabezados]);
    const headerRange = hoja.getRange(1, 1, 1, encabezados.length);
    headerRange.setBackground("#1F497D").setFontColor("#FFFFFF").setFontWeight("bold");
    hoja.setFrozenRows(1);
  }

  const filas = variaciones.map(v => [
    v.fecha,
    v.tienda,
    v.sku,
    v.marca,
    v.animal,
    v.producto,
    v.precio_anterior,
    v.precio_nuevo,
    v.diferencia,
    v.variacion_pct,
    v.promocion,
    v.tipo_cambio,
    v.url ? `=HYPERLINK("${v.url}"; "Ver producto")` : ""
  ]);

  const ultimaFila = Math.max(hoja.getLastRow(), 1);
  hoja.getRange(ultimaFila + 1, 1, filas.length, filas[0].length).setValues(filas);

  // Formato monetario columna por columna (evita error de selección multicolumna)
  hoja.getRange(ultimaFila + 1, 7, filas.length, 1).setNumberFormat('"$"#,##0'); // Precio Anterior
  hoja.getRange(ultimaFila + 1, 8, filas.length, 1).setNumberFormat('"$"#,##0'); // Precio Nuevo
  hoja.getRange(ultimaFila + 1, 9, filas.length, 1).setNumberFormat('"$"#,##0'); // Diferencia ($)
  hoja.getRange(ultimaFila + 1, 10, filas.length, 1).setNumberFormat("0.0%");    // Variación (%)
}

/**
 * Registra productos descartados en la hoja 'Excluidos' para auditoría.
 */
function registrarExcluidos(libro, excluidos) {
  if (!excluidos || excluidos.length === 0) return;

  let hoja = libro.getSheetByName(CONFIG.HOJA_EXCLUIDOS);
  if (!hoja) {
    hoja = libro.insertSheet(CONFIG.HOJA_EXCLUIDOS);
    const encabezados = ["Tienda", "SKU", "Producto", "Motivo Exclusión", "Precio", "Origen / Archivo"];
    hoja.getRange(1, 1, 1, encabezados.length).setValues([encabezados]);
    hoja.getRange(1, 1, 1, encabezados.length).setBackground("#1F497D").setFontColor("#FFFFFF").setFontWeight("bold");
    hoja.setFrozenRows(1);
  }

  // Filtrar solo los de SuperZoo y reescribir la sección
  const filas = excluidos.map(e => [
    "SuperZoo",
    e.sku,
    e.producto,
    e.motivo,
    e.precio_actual || 0,
    "API Demandware (Automático)"
  ]);

  // Si se desea conservar histórico o sobreescribir los de SuperZoo:
  const ultimaFila = Math.max(hoja.getLastRow(), 1);
  hoja.getRange(ultimaFila + 1, 1, filas.length, filas[0].length).setValues(filas);
  hoja.getRange(ultimaFila + 1, 5, filas.length, 1).setNumberFormat('"$"#,##0');
}

// --- GESTIÓN DE TRIGGERS AUTOMÁTICOS ------------------------------------------

/**
 * Crea un trigger automático para ejecutarse todos los lunes a las 04:00 AM ejecutando TODAS las tiendas.
 */
function crearTriggerSemanal() {
  eliminarTriggers(); // Evitar duplicar triggers

  ScriptApp.newTrigger("ejecutarTodoAutomatico")
    .timeBased()
    .onWeekDay(ScriptApp.WeekDay.MONDAY)
    .atHour(4)
    .nearMinute(0)
    .inTimezone(CONFIG.TIMEZONE)
    .create();

  const msg = "✅ Trigger automático activado: se ejecutará todos los lunes a las 04:00 AM (hora de Chile) auditando TODAS las tiendas (SuperZoo, Best for Pets, Petco y Jumbo).";
  Logger.log(msg);
  try {
    SpreadsheetApp.getUi().alert("Automatización Multitienda Activada", msg, SpreadsheetApp.getUi().ButtonSet.OK);
  } catch (e) {
    // Si se ejecuta sin interfaz gráfica
  }
}

/**
 * Elimina todos los triggers existentes de las funciones de automatización.
 */
function eliminarTriggers() {
  const triggers = ScriptApp.getProjectTriggers();
  let eliminados = 0;
  const funcionesObjetivo = ["ejecutarTodoAutomatico", "ejecutarSuperZooAutomatico", "ejecutarBestForPetsAutomatico", "ejecutarPetcoAutomatico", "ejecutarJumboAutomatico"];

  triggers.forEach(t => {
    if (funcionesObjetivo.includes(t.getHandlerFunction())) {
      ScriptApp.deleteTrigger(t);
      eliminados++;
    }
  });

  const msg = `🛑 Se eliminaron ${eliminados} triggers automáticos de competencia de mascotas.`;
  Logger.log(msg);
  try {
    SpreadsheetApp.getUi().alert("Triggers Desactivados", msg, SpreadsheetApp.getUi().ButtonSet.OK);
  } catch (e) {
    // Si se ejecuta sin interfaz gráfica
  }
}

/**
 * Muestra el estado del trigger en un modal de Google Sheets.
 */
function mostrarEstadoTrigger() {
  const triggers = ScriptApp.getProjectTriggers();
  const activos = triggers.filter(t => t.getHandlerFunction() === "ejecutarTodoAutomatico" || t.getHandlerFunction() === "ejecutarSuperZooAutomatico");

  let mensaje = "";
  if (activos.length > 0) {
    const t = activos[0];
    mensaje = `✅ El trigger automático está ACTIVO.\n\nFrecuencia: Semanal (Lunes ~04:00 AM, Santiago)\nFunción: ${t.getHandlerFunction()}\nID Trigger: ${t.getUniqueId()}`;
  } else {
    mensaje = `⚠️ No hay ningún trigger activo para la auditoría de competencia.\n\nPuedes activarlo seleccionando:\n"🐾 Competencia Mascotas" > "⏰ Activar Trigger Semanal"`;
  }

  SpreadsheetApp.getUi().alert("Estado de Automatización", mensaje, SpreadsheetApp.getUi().ButtonSet.OK);
}

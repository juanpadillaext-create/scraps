/**
 * ==============================================================================
 * MÓDULO: RESUMEN EJECUTIVO AUTOMÁTICO (DASHBOARD MULTITIENDA)
 * ==============================================================================
 * Recalcula y actualiza la pestaña 'Resumen_Ejecutivo' con métricas consolidadas:
 * - KPIs Ejecutivos (Total catálogo, % ofertas, descuento promedio, marcas)
 * - Tabla 1: Participación y competitividad por tienda
 * - Tabla 2: Desglose por especie y categoría
 * - Tabla 3: Top 10 marcas estratégicas monitoreadas
 * - Sección 4: Conclusiones y hallazgos dinámicos
 * ==============================================================================
 */

const HOJAS_AUDITADAS = [
  { nombre: "SuperZoo", etiqueta: "SuperZoo", pesoKgCol: 7, pActCol: 9, pOrigCol: 8, descCol: 10, pKgCol: 12, animalCol: 3, catCol: 4, marcaCol: 2 },
  { nombre: "BestForPets", etiqueta: "Best for Pets", pesoKgCol: 7, pActCol: 9, pOrigCol: 8, descCol: 10, pKgCol: 12, animalCol: 3, catCol: 4, marcaCol: 2 },
  { nombre: "Petco", etiqueta: "Petco Chile", pesoKgCol: 7, pActCol: 9, pOrigCol: 8, descCol: 10, pKgCol: 12, animalCol: 3, catCol: 4, marcaCol: 2 },
  { nombre: "Jumbo", etiqueta: "Jumbo Cencosud", pesoKgCol: 7, pActCol: 9, pOrigCol: 8, descCol: 10, pKgCol: 12, animalCol: 3, catCol: 4, marcaCol: 2 },
  { nombre: "DrPet", etiqueta: "Dr. Pet", pesoKgCol: 7, pActCol: 9, pOrigCol: 8, descCol: 10, pKgCol: 12, animalCol: 3, catCol: 4, marcaCol: 2 },
  { nombre: "MercadoLibre", etiqueta: "Mercado Libre (Alimentos)", pesoKgCol: 7, pActCol: 9, pOrigCol: 8, descCol: 10, pKgCol: 12, animalCol: 3, catCol: 4, marcaCol: 2 },
  { nombre: "arena MeLi", etiqueta: "Mercado Libre (Arenas)", pesoKgCol: 7, pActCol: 9, pOrigCol: 8, descCol: 10, pKgCol: 12, animalCol: 3, catCol: 4, marcaCol: 2 }
];

function actualizarResumenEjecutivo(libro) {
  if (!libro) libro = obtenerLibro();
  const fechaHoy = Utilities.formatDate(new Date(), CONFIG.TIMEZONE, "yyyy-MM-dd");
  Logger.log(`[Resumen Ejecutivo] Recalculando dashboard consolidado - Fecha: ${fechaHoy}`);

  // 1. Obtener conteo de excluidos por tienda
  const mapaExcluidos = {};
  const hojaExcl = libro.getSheetByName(CONFIG.HOJA_EXCLUIDOS);
  if (hojaExcl && hojaExcl.getLastRow() > 1) {
    const valsExcl = hojaExcl.getRange(2, 1, hojaExcl.getLastRow() - 1, 1).getValues();
    valsExcl.forEach(r => {
      const t = String(r[0] || "").trim();
      mapaExcluidos[t] = (mapaExcluidos[t] || 0) + 1;
    });
  }

  // 2. Extraer métricas de cada hoja
  const statsTiendas = [];
  const todasMarcasMap = {};
  let granTotalSKUs = 0;
  let granTotalOfertas = 0;
  let sumaDctoOfertas = 0;
  let sumaPrecioKg = 0;
  let cuentaPrecioKg = 0;

  HOJAS_AUDITADAS.forEach(cfg => {
    const hoja = libro.getSheetByName(cfg.nombre);
    if (!hoja) return;

    const numFilas = hoja.getLastRow();
    if (numFilas <= 1) return;

    const datos = hoja.getRange(2, 1, numFilas - 1, 14).getValues();
    let cant = 0;
    let ofertas = 0;
    let sumaDcto = 0;
    let sumaPkgTienda = 0;
    let cuentaPkgTienda = 0;
    let perrosComida = 0;
    let gatosComida = 0;
    let gatosArena = 0;

    datos.forEach(row => {
      const sku = String(row[0] || "").trim();
      if (!sku) return;
      cant++;

      const marca = String(row[cfg.marcaCol - 1] || "").trim();
      const animal = String(row[cfg.animalCol - 1] || "").trim();
      const categoria = String(row[cfg.catCol - 1] || "").trim();

      // Descuento
      let desc = 0;
      if (typeof row[cfg.descCol - 1] === "number") desc = row[cfg.descCol - 1];
      else {
        const m = String(row[cfg.descCol - 1] || "").replace("%", "").trim();
        desc = m ? (parseFloat(m) / 100) : 0;
      }

      if (desc > 0) {
        ofertas++;
        sumaDcto += desc;
        granTotalOfertas++;
        sumaDctoOfertas += desc;
      }

      // Precio por Kg
      let pkg = 0;
      if (typeof row[cfg.pKgCol - 1] === "number") pkg = row[cfg.pKgCol - 1];
      else {
        const m = String(row[cfg.pKgCol - 1] || "").replace(/[^\d]/g, "");
        pkg = m ? parseInt(m, 10) : 0;
      }

      if (pkg > 0) {
        sumaPkgTienda += pkg;
        cuentaPkgTienda++;
        sumaPrecioKg += pkg;
        cuentaPrecioKg++;
      }

      // Especies y categorías
      if (categoria === "Arena Sanitaria" || animal === "Arena") {
        gatosArena++;
      } else if (animal === "Perros") {
        perrosComida++;
      } else if (animal === "Gatos") {
        gatosComida++;
      }

      // Registro de marcas
      if (marca && marca.length > 1) {
        if (!todasMarcasMap[marca]) {
          todasMarcasMap[marca] = { total: 0, porTienda: {}, sumaPkg: 0, cuentaPkg: 0 };
        }
        todasMarcasMap[marca].total++;
        todasMarcasMap[marca].porTienda[cfg.etiqueta] = (todasMarcasMap[marca].porTienda[cfg.etiqueta] || 0) + 1;
        if (pkg > 0) {
          todasMarcasMap[marca].sumaPkg += pkg;
          todasMarcasMap[marca].cuentaPkg++;
        }
      }
    });

    granTotalSKUs += cant;

    statsTiendas.push({
      etiqueta: cfg.etiqueta,
      skus: cant,
      ofertas: ofertas,
      penetacionOfertas: cant > 0 ? (ofertas / cant) : 0,
      dctoPromedio: ofertas > 0 ? (sumaDcto / ofertas) : 0,
      precioKgPromedio: cuentaPkgTienda > 0 ? Math.round(sumaPkgTienda / cuentaPkgTienda) : 0,
      excluidos: mapaExcluidos[cfg.nombre] || mapaExcluidos[cfg.etiqueta] || 0,
      perrosComida: perrosComida,
      gatosComida: gatosComida,
      gatosArena: gatosArena
    });
  });

  if (statsTiendas.length === 0) {
    Logger.log("[Resumen Ejecutivo] No hay datos de tiendas para generar el resumen.");
    return;
  }

  // 3. Escribir Hoja Resumen_Ejecutivo
  let hojaResumen = libro.getSheetByName("Resumen_Ejecutivo");
  if (!hojaResumen) {
    hojaResumen = libro.insertSheet("Resumen_Ejecutivo", 0);
  }

  hojaResumen.clear();

  // Banner Superior
  hojaResumen.getRange("A1:H1").merge().setValue("BENCHMARKING DE COMPETENCIA: ALIMENTOS Y ARENAS DE MASCOTAS");
  hojaResumen.getRange("A1:H1")
    .setBackground("#1F497D")
    .setFontColor("#FFFFFF")
    .setFontWeight("bold")
    .setFontSize(14)
    .setHorizontalAlignment("center")
    .setVerticalAlignment("middle");
  hojaResumen.setRowHeight(1, 36);

  hojaResumen.getRange("A2:H2").merge().setValue(
    `Ecosistema Multicanal: SuperZoo | Best for Pets | Petco | Jumbo | Dr. Pet | Mercado Libre  •  Fecha de Actualización: ${fechaHoy}`
  );
  hojaResumen.getRange("A2:H2")
    .setBackground("#2F5597")
    .setFontColor("#FFFFFF")
    .setFontStyle("italic")
    .setFontSize(10)
    .setHorizontalAlignment("center")
    .setVerticalAlignment("middle");
  hojaResumen.setRowHeight(2, 22);

  // Tarjetas KPI Principales (Filas 4 y 5)
  const pctOfertasGlobal = granTotalSKUs > 0 ? (granTotalOfertas / granTotalSKUs) : 0;
  const dctoPromGlobal = granTotalOfertas > 0 ? (sumaDctoOfertas / granTotalOfertas) : 0;
  const totalMarcas = Object.keys(todasMarcasMap).length;

  const cards = [
    { rangeVal: "A4:B4", rangeLbl: "A5:B5", val: granTotalSKUs.toLocaleString("es-CL"), lbl: "TOTAL CATÁLOGO ACTIVO" },
    { rangeVal: "C4:D4", rangeLbl: "C5:D5", val: `${granTotalOfertas.toLocaleString("es-CL")} (${(pctOfertasGlobal * 100).toFixed(1)}%)`, lbl: "PRODUCTOS EN OFERTA" },
    { rangeVal: "E4:F4", rangeLbl: "E5:F5", val: `${(dctoPromGlobal * 100).toFixed(1)}%`, lbl: "DESCUENTO PROMEDIO (OFERTAS)" },
    { rangeVal: "G4:H4", rangeLbl: "G5:H5", val: `${totalMarcas} Marcas`, lbl: "MARCAS LÍDERES MONITOREADAS" }
  ];

  cards.forEach(c => {
    hojaResumen.getRange(c.rangeVal).merge().setValue(c.val)
      .setBackground("#F8FAFC").setFontColor("#1F497D").setFontWeight("bold").setFontSize(16)
      .setHorizontalAlignment("center").setVerticalAlignment("middle");
    hojaResumen.getRange(c.rangeLbl).merge().setValue(c.lbl)
      .setBackground("#F8FAFC").setFontColor("#555555").setFontWeight("bold").setFontSize(9)
      .setHorizontalAlignment("center").setVerticalAlignment("middle");
  });
  hojaResumen.setRowHeight(4, 26);
  hojaResumen.setRowHeight(5, 18);

  // TABLA 1: PARTICIPACIÓN Y COMPETITIVIDAD POR TIENDA
  let r = 7;
  hojaResumen.getRange(`A${r}`).setValue("1. PARTICIPACIÓN Y COMPETITIVIDAD POR CANAL Y TIENDA")
    .setFontColor("#1F497D").setFontWeight("bold").setFontSize(11);
  r++;

  const th1 = ["Canal / Tienda", "SKUs Activos", "Cuota Catálogo", "En Oferta", "Penetración Ofertas", "Dcto. Promedio", "Precio Prom. / Kg", "Auditoría Excluidos"];
  hojaResumen.getRange(r, 1, 1, th1.length).setValues([th1])
    .setBackground("#1F497D").setFontColor("#FFFFFF").setFontWeight("bold").setHorizontalAlignment("center");
  hojaResumen.setRowHeight(r, 24);
  r++;

  const startT1 = r;
  statsTiendas.forEach(s => {
    const cuota = granTotalSKUs > 0 ? (s.skus / granTotalSKUs) : 0;
    const fila = [s.etiqueta, s.skus, cuota, s.ofertas, s.penetacionOfertas, s.dctoPromedio, s.precioKgPromedio, s.excluidos];
    hojaResumen.getRange(r, 1, 1, fila.length).setValues([fila]);
    hojaResumen.setRowHeight(r, 20);
    r++;
  });

  // Fila Total Consolidado T1
  const filaTotalT1 = [
    "TOTAL CONSOLIDADO", granTotalSKUs, 1.0, granTotalOfertas, pctOfertasGlobal,
    dctoPromGlobal, cuentaPrecioKg > 0 ? Math.round(sumaPrecioKg / cuentaPrecioKg) : 0,
    statsTiendas.reduce((acc, s) => acc + s.excluidos, 0)
  ];
  hojaResumen.getRange(r, 1, 1, filaTotalT1.length).setValues([filaTotalT1])
    .setBackground("#EAEEF3").setFontWeight("bold");
  hojaResumen.setRowHeight(r, 22);

  // Formateo Tabla 1
  hojaResumen.getRange(startT1, 2, statsTiendas.length + 1, 1).setNumberFormat("#,##0");
  hojaResumen.getRange(startT1, 3, statsTiendas.length + 1, 1).setNumberFormat("0.0%");
  hojaResumen.getRange(startT1, 4, statsTiendas.length + 1, 1).setNumberFormat("#,##0");
  hojaResumen.getRange(startT1, 5, statsTiendas.length + 1, 2).setNumberFormat("0.0%");
  hojaResumen.getRange(startT1, 7, statsTiendas.length + 1, 1).setNumberFormat('"$"#,##0');
  hojaResumen.getRange(startT1, 8, statsTiendas.length + 1, 1).setNumberFormat("#,##0");

  r += 2;

  // TABLA 2: DESGLOSE POR ESPECIE Y CATEGORÍA
  hojaResumen.getRange(`A${r}`).setValue("2. DESGLOSE POR ESPECIE Y CATEGORÍA")
    .setFontColor("#1F497D").setFontWeight("bold").setFontSize(11);
  r++;

  const th2 = ["Canal / Tienda", "Perros (Comida)", "Gatos (Comida)", "Gatos (Arenas)", "Total Tienda", "% Perros", "% Gatos"];
  hojaResumen.getRange(r, 1, 1, th2.length).setValues([th2])
    .setBackground("#1F497D").setFontColor("#FFFFFF").setFontWeight("bold").setHorizontalAlignment("center");
  hojaResumen.setRowHeight(r, 24);
  r++;

  const startT2 = r;
  let totPerros = 0, totGatosC = 0, totGatosA = 0;
  statsTiendas.forEach(s => {
    totPerros += s.perrosComida;
    totGatosC += s.gatosComida;
    totGatosA += s.gatosArena;
    const pctP = s.skus > 0 ? (s.perrosComida / s.skus) : 0;
    const pctG = s.skus > 0 ? ((s.gatosComida + s.gatosArena) / s.skus) : 0;
    const fila = [s.etiqueta, s.perrosComida, s.gatosComida, s.gatosArena, s.skus, pctP, pctG];
    hojaResumen.getRange(r, 1, 1, fila.length).setValues([fila]);
    hojaResumen.setRowHeight(r, 20);
    r++;
  });

  const filaTotalT2 = [
    "TOTAL CONSOLIDADO", totPerros, totGatosC, totGatosA, granTotalSKUs,
    granTotalSKUs > 0 ? (totPerros / granTotalSKUs) : 0,
    granTotalSKUs > 0 ? ((totGatosC + totGatosA) / granTotalSKUs) : 0
  ];
  hojaResumen.getRange(r, 1, 1, filaTotalT2.length).setValues([filaTotalT2])
    .setBackground("#EAEEF3").setFontWeight("bold");
  hojaResumen.setRowHeight(r, 22);

  // Formato Tabla 2
  hojaResumen.getRange(startT2, 2, statsTiendas.length + 1, 4).setNumberFormat("#,##0");
  hojaResumen.getRange(startT2, 6, statsTiendas.length + 1, 2).setNumberFormat("0.0%");

  r += 2;

  // TABLA 3: TOP 10 MARCAS ESTRATÉGICAS MONITOREADAS
  hojaResumen.getRange(`A${r}`).setValue("3. TOP 10 MARCAS ESTRATÉGICAS MONITOREADAS")
    .setFontColor("#1F497D").setFontWeight("bold").setFontSize(11);
  r++;

  const marcasOrdenadas = Object.keys(todasMarcasMap)
    .map(m => ({
      marca: m,
      total: todasMarcasMap[m].total,
      cobertura: granTotalSKUs > 0 ? (todasMarcasMap[m].total / granTotalSKUs) : 0,
      precioKgProm: todasMarcasMap[m].cuentaPkg > 0 ? Math.round(todasMarcasMap[m].sumaPkg / todasMarcasMap[m].cuentaPkg) : 0,
      superzoo: todasMarcasMap[m].porTienda["SuperZoo"] || 0,
      bestforpets: todasMarcasMap[m].porTienda["Best for Pets"] || 0,
      petco: todasMarcasMap[m].porTienda["Petco Chile"] || 0,
      jumbo: todasMarcasMap[m].porTienda["Jumbo Cencosud"] || 0,
      drpet: todasMarcasMap[m].porTienda["Dr. Pet"] || 0,
      meliAlim: todasMarcasMap[m].porTienda["Mercado Libre (Alimentos)"] || 0,
      meliAren: todasMarcasMap[m].porTienda["Mercado Libre (Arenas)"] || 0
    }))
    .sort((a, b) => b.total - a.total)
    .slice(0, 10);

  const th3 = ["Ranking", "Marca", "Total SKUs", "SuperZoo", "Best for Pets", "Petco", "Jumbo", "Dr. Pet", "MeLi Alim.", "MeLi Aren.", "% Cobertura", "Precio Prom. / Kg"];
  hojaResumen.getRange(r, 1, 1, th3.length).setValues([th3])
    .setBackground("#1F497D").setFontColor("#FFFFFF").setFontWeight("bold").setHorizontalAlignment("center");
  hojaResumen.setRowHeight(r, 24);
  r++;

  const startT3 = r;
  marcasOrdenadas.forEach((m, idx) => {
    const fila = [
      `#${idx + 1}`, m.marca, m.total, m.superzoo, m.bestforpets, m.petco, m.jumbo,
      m.drpet, m.meliAlim, m.meliAren, m.cobertura, m.precioKgProm
    ];
    hojaResumen.getRange(r, 1, 1, fila.length).setValues([fila]);
    hojaResumen.setRowHeight(r, 20);
    r++;
  });

  // Formato Tabla 3
  hojaResumen.getRange(startT3, 3, marcasOrdenadas.length, 8).setNumberFormat("#,##0");
  hojaResumen.getRange(startT3, 11, marcasOrdenadas.length, 1).setNumberFormat("0.0%");
  hojaResumen.getRange(startT3, 12, marcasOrdenadas.length, 1).setNumberFormat('"$"#,##0');

  r += 2;

  // SECCIÓN 4: HALLAZGOS Y CONCLUSIONES ESTRATÉGICAS
  hojaResumen.getRange(`A${r}`).setValue("4. HALLAZGOS Y CONCLUSIONES ESTRATÉGICAS").setFontColor("#1F497D").setFontWeight("bold").setFontSize(11);
  r++;

  const hallazgos = [
    ["• Catálogo Consolidado:", `El universo total monitoreado asciende a ${granTotalSKUs.toLocaleString("es-CL")} SKUs activos de comida y arenas a través de ${statsTiendas.length} canales auditados.`],
    ["• Dinámica de Ofertas:", `El ${(pctOfertasGlobal * 100).toFixed(1)}% del catálogo consolidado (${granTotalOfertas.toLocaleString("es-CL")} productos) cuenta con promociones activas con un descuento promedio del ${(dctoPromGlobal * 100).toFixed(1)}%.`],
    ["• Cobertura de Marcas Líderes:", `Se monitorean ${totalMarcas} marcas registradas, con fuerte presencia de marcas globales (Royal Canin, Pro Plan, Bravery, Hill's, Acana).`],
    ["• Arenas Sanitarias:", `El mercado de arenas sanitarias para gatos cuenta con ${totGatosA.toLocaleString("es-CL")} SKUs activos con alta penetración en canales online y supermercados.`]
  ];

  hallazgos.forEach(h => {
    hojaResumen.getRange(r, 1).setValue(h[0]).setFontWeight("bold");
    hojaResumen.getRange(r, 2, 1, 7).merge().setValue(h[1]);
    hojaResumen.setRowHeight(r, 22);
    r++;
  });

  // Ajustes finales de ancho y congelación
  hojaResumen.setColumnWidth(1, 210); // Canal / Tienda
  hojaResumen.setColumnWidth(2, 120); // SKUs
  hojaResumen.setColumnWidth(3, 115); // Cuota
  hojaResumen.setColumnWidth(4, 110); // En Oferta
  hojaResumen.setColumnWidth(5, 130); // Penetración
  hojaResumen.setColumnWidth(6, 120); // Dcto Prom
  hojaResumen.setColumnWidth(7, 135); // Precio Prom / Kg
  hojaResumen.setColumnWidth(8, 130); // Excluidos
  hojaResumen.setFrozenRows(2);

  Logger.log(`[Resumen Ejecutivo] ✅ Resumen Ejecutivo actualizado exitosamente con ${granTotalSKUs} SKUs consolidados.`);
}

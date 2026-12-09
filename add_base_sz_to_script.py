import re
from pathlib import Path

script_path = Path("dmart_benchmark/Benchmark_DMart_vs_SuperZoo.js")
text = script_path.read_text(encoding="utf-8")

# Modificar onOpen
nuevo_menu = """function onOpen() {
  const ui = SpreadsheetApp.getUi();
  ui.createMenu("🛒 Benchmark D-Mart")
    .addItem("🚀 Generar Matriz Base SuperZoo (547 SKUs)", "ejecutarBenchmarkBaseSuperZoo")
    .addItem("📊 Generar Matriz Base D-Mart (512 SKUs)", "ejecutarBenchmarkDMart")
    .addSeparator()
    .addItem("⚡ Cargar Catálogo DMart BigQuery (1 Clic)", "cargarCatalogoYCruzarAutomatico")
    .addSeparator()
    .addItem("📋 Inicializar Plantilla DMart en Blanco", "inicializarPlantillaDMart")
    .addItem("🔄 Probar Conexión con Planilla de SuperZoo", "probarConexionSuperZoo")
    .addToUi();
}"""

text = re.sub(r"function onOpen\(\) \{[\s\S]*?\.addToUi\(\);\s*\}", nuevo_menu, text)

# Agregar función ejecutarBenchmarkBaseSuperZoo
code_base_sz = """
/**
 * Genera la Matriz con BASE SUPERZOO: Cada fila es un producto de SuperZoo (547 SKUs)
 * y cruza para ver si D-Mart lo vende, su precio y el gap de competitividad.
 */
function ejecutarBenchmarkBaseSuperZoo() {
  const libroLocal = SpreadsheetApp.getActiveSpreadsheet();
  const ui = SpreadsheetApp.getUi();
  const fechaHoy = Utilities.formatDate(new Date(), CONFIG_BENCHMARK.TIMEZONE, "yyyy-MM-dd");

  Logger.log(`[Benchmark Base SuperZoo] Iniciando cruce SuperZoo -> DMart...`);

  // 1. Obtener SuperZoo desde planilla externa
  let hojaSZ = null;
  try {
    const libroCompetencia = SpreadsheetApp.openById(CONFIG_BENCHMARK.SPREADSHEET_COMPETENCIA_ID);
    hojaSZ = libroCompetencia.getSheetByName(CONFIG_BENCHMARK.HOJA_SUPERZOO_ORIGEN);
  } catch (e) {
    ui.alert("Error de Conexión", `No se pudo abrir la planilla de competencia: ${e.message}`, ui.ButtonSet.OK);
    return;
  }

  if (!hojaSZ || hojaSZ.getLastRow() <= 1) {
    ui.alert("Sin Datos", "La pestaña SuperZoo está vacía.", ui.ButtonSet.OK);
    return;
  }

  // 2. Cargar D-Mart local (o embebido)
  let hojaDM = libroLocal.getSheetByName(CONFIG_BENCHMARK.HOJA_DMART);
  if (!hojaDM || hojaDM.getLastRow() <= 1) {
    // Si no está cargado, cargarlo automáticamente
    cargarCatalogoYCruzarAutomatico();
    return;
  }

  // Leer D-Mart e indexar por EAN y Marca+Peso
  const numFilasDM = hojaDM.getLastRow();
  const numColsDM = hojaDM.getLastColumn();
  const cabecerasDM = hojaDM.getRange(1, 1, 1, numColsDM).getValues()[0].map(c => normalizarTexto(c));

  const colDM = {
    ean: cabecerasDM.findIndex(c => c.includes("ean") || c.includes("barcode") || c.includes("barra") || c.includes("gtin")),
    sku: cabecerasDM.findIndex(c => c.includes("sku") || c.includes("id")),
    producto: cabecerasDM.findIndex(c => c.includes("producto") || c.includes("nombre")),
    marca: cabecerasDM.findIndex(c => c.includes("marca")),
    peso: cabecerasDM.findIndex(c => c.includes("peso") || c.includes("kg")),
    precio: cabecerasDM.findIndex(c => c.includes("precio") || c.includes("pvp"))
  };

  const rawDM = hojaDM.getRange(2, 1, numFilasDM - 1, numColsDM).getValues();
  const indiceEanDM = new Map();
  const indiceMarcaPesoDM = new Map();

  rawDM.forEach(r => {
    const nombre = String(r[colDM.producto] || "").trim();
    if (!nombre) return;
    const ean = normalizarEan(r[colDM.ean]);
    const marca = normalizarTexto(r[colDM.marca]);
    let peso = null;
    if (typeof r[colDM.peso] === "number") peso = r[colDM.peso];
    else {
      const p = parseFloat(String(r[colDM.peso] || "").replace(",", "."));
      if (!isNaN(p)) peso = p;
    }
    let precio = 0;
    if (typeof r[colDM.precio] === "number") precio = r[colDM.precio];
    else {
      const p = String(r[colDM.precio] || "").replace(/[^\d]/g, "");
      precio = p ? parseInt(p, 10) : 0;
    }

    const itemDM = {
      ean: ean,
      sku: String(r[colDM.sku] || "").trim(),
      producto: nombre,
      marca: String(r[colDM.marca] || "").trim(),
      tokens: extraerTokens(nombre),
      pesoKg: peso,
      precio: precio
    };

    if (ean) indiceEanDM.set(ean, itemDM);
    if (marca && peso !== null) {
      const k = `${marca}_${peso.toFixed(2)}`;
      if (!indiceMarcaPesoDM.has(k)) indiceMarcaPesoDM.set(k, []);
      indiceMarcaPesoDM.get(k).push(itemDM);
    }
  });

  // 3. Leer SuperZoo
  const numFilasSZ = hojaSZ.getLastRow();
  const numColsSZ = hojaSZ.getLastColumn();
  const cabecerasSZ = hojaSZ.getRange(1, 1, 1, numColsSZ).getValues()[0].map(c => normalizarTexto(c));

  const colSZ = {
    sku: cabecerasSZ.findIndex(c => c === "sku"),
    marca: cabecerasSZ.findIndex(c => c === "marca"),
    animal: cabecerasSZ.findIndex(c => c === "animal"),
    categoria: cabecerasSZ.findIndex(c => c.includes("categoria")),
    producto: cabecerasSZ.findIndex(c => c.includes("producto")),
    peso: cabecerasSZ.findIndex(c => c.includes("peso")),
    pAct: cabecerasSZ.findIndex(c => c.includes("actual")),
    promo: cabecerasSZ.findIndex(c => c.includes("promocion")),
    ean: cabecerasSZ.findIndex(c => c.includes("ean") || c.includes("gtin")),
    enlace: cabecerasSZ.findIndex(c => c.includes("enlace") || c.includes("url"))
  };

  const rawSZ = hojaSZ.getRange(2, 1, numFilasSZ - 1, numColsSZ).getValues();
  const filasReporte = [];
  let countMatch = 0;
  let countMasBarato = 0;
  let countMasCaro = 0;
  let countEmpate = 0;
  let sumaPI = 0;

  rawSZ.forEach(r => {
    const prodSZ = String(r[colSZ.producto] || "").trim();
    if (!prodSZ) return;

    const skuSZ = String(r[colSZ.sku] || "").trim();
    const marcaSZ = String(r[colSZ.marca] || "").trim();
    const marcaNorm = normalizarTexto(marcaSZ);
    const eanSZ = colSZ.ean !== -1 ? normalizarEan(r[colSZ.ean]) : "";
    const enlaceSZ = colSZ.enlace !== -1 ? String(r[colSZ.enlace] || "") : "";
    const promoSZ = colSZ.promo !== -1 ? String(r[colSZ.promo] || "") : "";
    const animalSZ = colSZ.animal !== -1 ? String(r[colSZ.animal] || "") : "";
    const catSZ = colSZ.categoria !== -1 ? String(r[colSZ.categoria] || "") : "";

    let pesoSZ = null;
    if (typeof r[colSZ.peso] === "number") pesoSZ = r[colSZ.peso];
    else {
      const p = parseFloat(String(r[colSZ.peso] || "").replace(",", "."));
      if (!isNaN(p)) pesoSZ = p;
    }

    let pSZ = 0;
    if (typeof r[colSZ.pAct] === "number") pSZ = r[colSZ.pAct];
    else {
      const p = String(r[colSZ.pAct] || "").replace(/[^\d]/g, "");
      pSZ = p ? parseInt(p, 10) : 0;
    }

    let matchDM = null;
    let tipoMatch = "Sin Match";

    // 1. EAN
    if (eanSZ && indiceEanDM.has(eanSZ)) {
      matchDM = indiceEanDM.get(eanSZ);
      tipoMatch = "Match EAN (Exacto)";
    }

    // 2. Fuzzy Atributos
    if (!matchDM && marcaNorm && pesoSZ !== null) {
      const cand = indiceMarcaPesoDM.get(`${marcaNorm}_${pesoSZ.toFixed(2)}`);
      if (cand && cand.length > 0) {
        const tokensSZ = extraerTokens(prodSZ);
        let bestScore = 0;
        let bestC = null;
        cand.forEach(c => {
          const score = calcularSimilitudTokens(tokensSZ, c.tokens);
          if (score > bestScore) {
            bestScore = score;
            bestC = c;
          }
        });
        if (bestScore >= 0.35 && bestC) {
          matchDM = bestC;
          tipoMatch = `Similitud (${Math.round(bestScore * 100)}%)`;
        }
      }
    }

    let pDM = "";
    let dif = "";
    let gap = "";
    let pi = "";
    let pos = "⚪ Oportunidad de Surtido (No está en D-Mart)";
    let prodDM = "";

    if (matchDM && pSZ > 0) {
      pDM = matchDM.precio;
      prodDM = matchDM.producto;
      if (pDM > 0) {
        dif = pDM - pSZ;
        gap = (pDM - pSZ) / pSZ;
        pi = (pDM / pSZ) * 100;
        countMatch++;
        sumaPI += pi;

        if (dif < -CONFIG_BENCHMARK.UMBRAL_EMPATE_PESOS) {
          pos = "🟢 DMart Más Barato";
          countMasBarato++;
        } else if (dif > CONFIG_BENCHMARK.UMBRAL_EMPATE_PESOS) {
          pos = "🔴 DMart Más Caro";
          countMasCaro++;
        } else {
          pos = "🟡 Empate / Alineado";
          countEmpate++;
        }
      }
    }

    filasReporte.push({
      skuSZ: skuSZ,
      ean: eanSZ || (matchDM ? matchDM.ean : ""),
      marca: marcaSZ,
      prodSZ: prodSZ,
      prodDM: prodDM,
      animal: animalSZ,
      cat: catSZ,
      pesoKg: pesoSZ,
      pSZ: pSZ,
      pDM: pDM,
      dif: dif,
      gap: gap,
      pi: pi !== "" ? Math.round(pi * 10) / 10 : "",
      pos: pos,
      promo: promoSZ,
      enlace: enlaceSZ
    });
  });

  // Ordenar: Matcheados primero, luego sin match
  filasReporte.sort((a, b) => {
    const aMatch = a.pos.includes("No está") ? 1 : 0;
    const bMatch = b.pos.includes("No está") ? 1 : 0;
    if (aMatch !== bMatch) return aMatch - bMatch;
    return a.marca.localeCompare(b.marca);
  });

  // 4. Escribir Hoja 'Benchmark_Base_SuperZoo'
  let hojaRep = libroLocal.getSheetByName("Benchmark_Base_SuperZoo");
  if (!hojaRep) {
    hojaRep = libroLocal.insertSheet("Benchmark_Base_SuperZoo", 0);
  }
  hojaRep.clear();

  // Banner
  hojaRep.getRange("A1:P1").merge().setValue("BENCHMARK DE CATÁLOGO Y PRECIOS: SUPERZOO vs. D-MART QUICK COMMERCE");
  hojaRep.getRange("A1:P1")
    .setBackground(CONFIG_BENCHMARK.COLOR_PEYA_HEADER)
    .setFontColor("#FFFFFF")
    .setFontWeight("bold")
    .setFontSize(14)
    .setHorizontalAlignment("center")
    .setVerticalAlignment("middle");
  hojaRep.setRowHeight(1, 38);

  const totalSZ = filasReporte.length;
  const cobertura = totalSZ > 0 ? (countMatch / totalSZ) : 0;
  const avgPI = countMatch > 0 ? (sumaPI / countMatch) : 100;

  hojaRep.getRange("A2:P2").merge().setValue(
    `Catálogo Total SuperZoo: ${totalSZ} SKUs  •  Disponibles en D-Mart: ${countMatch} SKUs (${(cobertura * 100).toFixed(1)}%)  •  Oportunidades de Surtido: ${totalSZ - countMatch} SKUs`
  );
  hojaRep.getRange("A2:P2")
    .setBackground(CONFIG_BENCHMARK.COLOR_PEYA_SUBHEADER)
    .setFontColor("#FFFFFF")
    .setFontStyle("italic")
    .setFontSize(10)
    .setHorizontalAlignment("center")
    .setVerticalAlignment("middle");
  hojaRep.setRowHeight(2, 22);

  // Tarjetas KPI
  const cards = [
    { rangeVal: "A4:C4", rangeLbl: "A5:C5", val: `${countMatch} / ${totalSZ} (${(cobertura * 100).toFixed(1)}%)`, lbl: "COBERTURA EN D-MART" },
    { rangeVal: "D4:F4", rangeLbl: "D5:F5", val: `${countMasBarato} (${(countMasBarato/countMatch*100 || 0).toFixed(1)}%)`, lbl: "D-MART MÁS BARATO 🟢" },
    { rangeVal: "G4:I4", rangeLbl: "G5:I5", val: `${countMasCaro} (${(countMasCaro/countMatch*100 || 0).toFixed(1)}%)`, lbl: "D-MART MÁS CARO 🔴" },
    { rangeVal: "J4:L4", rangeLbl: "J5:L5", val: `PI: ${avgPI.toFixed(1)}`, lbl: "PRICE INDEX PROMEDIO (SZ=100)" },
    { rangeVal: "M4:P4", rangeLbl: "M5:P5", val: `${totalSZ - countMatch} SKUs`, lbl: "OPORTUNIDADES DE SURTIDO ⚪" }
  ];

  cards.forEach(c => {
    hojaRep.getRange(c.rangeVal).merge().setValue(c.val)
      .setBackground("#F8FAFC").setFontColor("#1F497D").setFontWeight("bold").setFontSize(14)
      .setHorizontalAlignment("center").setVerticalAlignment("middle");
    hojaRep.getRange(c.rangeLbl).merge().setValue(c.lbl)
      .setBackground("#F8FAFC").setFontColor("#555555").setFontWeight("bold").setFontSize(9)
      .setHorizontalAlignment("center").setVerticalAlignment("middle");
  });
  hojaRep.setRowHeight(4, 25);
  hojaRep.setRowHeight(5, 18);

  // Tabla
  const th = [
    "SKU SuperZoo", "EAN / GTIN", "Marca", "Producto SuperZoo", "Producto D-Mart",
    "Animal", "Categoría", "Peso (Kg)", "Precio SuperZoo", "Precio D-Mart",
    "Diferencia ($)", "Gap (%)", "Price Index", "Posición Competitiva", "Promoción SuperZoo", "Enlace SuperZoo"
  ];

  hojaRep.getRange(8, 1, 1, th.length).setValues([th])
    .setBackground("#1F497D").setFontColor("#FFFFFF").setFontWeight("bold").setHorizontalAlignment("center");
  hojaRep.setRowHeight(8, 25);

  const filasMatriz = filasReporte.map(f => [
    f.skuSZ, f.ean, f.marca, f.prodSZ, f.prodDM, f.animal, f.cat, f.pesoKg || "",
    f.pSZ || "", f.pDM || "", f.dif !== "" ? f.dif : "", f.gap !== "" ? f.gap : "",
    f.pi !== "" ? f.pi : "", f.pos, f.promo,
    f.enlace ? (f.enlace.startsWith("http") ? `=HYPERLINK("${f.enlace}"; "Ver en SuperZoo")` : f.enlace) : ""
  ]);

  if (filasMatriz.length > 0) {
    hojaRep.getRange(9, 1, filasMatriz.length, th.length).setValues(filasMatriz);

    hojaRep.getRange(9, 1, filasMatriz.length, 2).setNumberFormat("@");
    hojaRep.getRange(9, 8, filasMatriz.length, 1).setNumberFormat("0.00");
    hojaRep.getRange(9, 9, filasMatriz.length, 3).setNumberFormat('"$"#,##0');
    hojaRep.getRange(9, 12, filasMatriz.length, 1).setNumberFormat("0.0%");
    hojaRep.getRange(9, 13, filasMatriz.length, 1).setNumberFormat("0.0");

    // Colores condicionales en Col 14
    const rPos = hojaRep.getRange(9, 14, filasMatriz.length, 1);
    const vPos = rPos.getValues();
    const bgs = [];
    const fgs = [];

    for (let i = 0; i < vPos.length; i++) {
      const p = String(vPos[i][0] || "");
      if (p.includes("Más Barato")) {
        bgs.push([CONFIG_BENCHMARK.COLOR_VERDE_BG]);
        fgs.push([CONFIG_BENCHMARK.COLOR_VERDE_TXT]);
      } else if (p.includes("Más Caro")) {
        bgs.push([CONFIG_BENCHMARK.COLOR_ROJO_BG]);
        fgs.push([CONFIG_BENCHMARK.COLOR_ROJO_TXT]);
      } else if (p.includes("Empate")) {
        bgs.push([CONFIG_BENCHMARK.COLOR_AMARILLO_BG]);
        fgs.push([CONFIG_BENCHMARK.COLOR_AMARILLO_TXT]);
      } else {
        bgs.push(["#F2F2F2"]);
        fgs.push(["#7F7F7F"]);
      }
    }
    rPos.setBackgrounds(bgs).setFontColors(fgs).setFontWeight("bold");

    hojaRep.setFrozenRows(8);
  }

  Logger.log(`[Base SuperZoo] ✅ Matriz generada con ${filasMatriz.length} SKUs.`);

  ui.alert(
    "Benchmark Base SuperZoo Completado",
    `Auditoría sobre el catálogo de SuperZoo completada:\n\n` +
    `• Catálogo Total SuperZoo: ${totalSZ} SKUs\n` +
    `• Disponibles en D-Mart: ${countMatch} SKUs (${(cobertura * 100).toFixed(1)}%)\n` +
    `  - D-Mart Más Barato: ${countMasBarato} (${(countMasBarato/countMatch*100 || 0).toFixed(1)}%)\n` +
    `  - D-Mart Más Caro: ${countMasCaro} (${(countMasCaro/countMatch*100 || 0).toFixed(1)}%)\n` +
    `  - Price Index Promedio: ${avgPI.toFixed(1)} (Base 100 SuperZoo)\n\n` +
    `• Oportunidades de Surtido (Solo en SuperZoo): ${totalSZ - countMatch} SKUs\n\n` +
    `Revisa la pestaña 'Benchmark_Base_SuperZoo'.`,
    ui.ButtonSet.OK
  );
}
"""

text_final = text + "\n" + code_base_sz
script_path.write_text(text_final, encoding="utf-8")
print("✅ Benchmark_DMart_vs_SuperZoo.js enriquecido con la función 'ejecutarBenchmarkBaseSuperZoo'!")

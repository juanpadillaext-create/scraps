import json
import csv
from pathlib import Path

# Cargar catálogo 512 SKUs
with open("catalogo_dmart_pets.csv", "r", encoding="utf-8") as f:
    dm_items = list(csv.DictReader(f))

filas_js = []
for d in dm_items:
    filas_js.append([
        d["EAN"],
        d["SKU_DMart"],
        d["Producto"],
        d["Marca"],
        d["Animal"],
        d["Categoria"],
        float(d["Peso_Kg"]) if d.get("Peso_Kg") and d["Peso_Kg"] != "" else "",
        int(float(d["Precio_DMart"])) if d.get("Precio_DMart") else 0,
        int(float(d["Precio_Regular"])) if d.get("Precio_Regular") else 0,
        int(d.get("Unidades_Vendidas_Total", 0))
    ])

json_dmart = json.dumps(filas_js, ensure_ascii=False)

cruce_js_content = f"""/**
 * ==============================================================================
 * MÓDULO: BENCHMARK D-MART QUICK COMMERCE VS. SUPERZOO (INTEGRADO)
 * ==============================================================================
 * Integrado directamente en la planilla: 'alimentos_arenas_competencia'
 * 
 * Funciones disponibles:
 * 1. generarMatrizBaseSuperZoo(): Cada fila es un producto de SuperZoo (547 SKUs)
 *    cruzado contra D-Mart para ver competitividad y brecha de surtido.
 * 2. generarMatrizBaseDMart(): Cada fila es un producto de D-Mart (512 SKUs).
 * 3. sincronizarCatalogoDMart(): Carga los 512 SKUs de D-Mart en la hoja 'DMart'.
 * 4. ejecutarBenchmarkCompleto360(): Sincroniza D-Mart y genera ambas matrices.
 * ==============================================================================
 */

const CONFIG_BM = {{
  HOJA_SUPERZOO: "SuperZoo",
  HOJA_DMART: "DMart",
  HOJA_BENCHMARK_SZ: "Benchmark_Base_SuperZoo",
  HOJA_BENCHMARK_DM: "Benchmark_Base_DMart",
  COLOR_PEYA_HEADER: "#EA044E",
  COLOR_PEYA_SUBHEADER: "#B70038",
  COLOR_NAVY: "#1F497D",
  COLOR_VERDE_BG: "#E2EFDA",
  COLOR_VERDE_TXT: "#276A3C",
  COLOR_ROJO_BG: "#FCE4D6",
  COLOR_ROJO_TXT: "#C00000",
  COLOR_AMARILLO_BG: "#FFF2CC",
  COLOR_AMARILLO_TXT: "#7F6000",
  UMBRAL_EMPATE_PESOS: 50
}};

/**
 * Dataset histórico de 512 SKUs de D-Mart Mascotas (BigQuery: qc_pets_order_sku)
 */
const CATALOGO_DMART_512 = {json_dmart};

/**
 * Carga o actualiza la pestaña 'DMart' con los 512 productos históricos.
 */
function sincronizarCatalogoDMart() {{
  const libro = SpreadsheetApp.getActiveSpreadsheet();
  let hoja = libro.getSheetByName(CONFIG_BM.HOJA_DMART);

  if (!hoja) {{
    hoja = libro.insertSheet(CONFIG_BM.HOJA_DMART);
  }}

  hoja.clear();

  const encabezados = [
    "EAN", "SKU_DMart", "Producto", "Marca", "Animal",
    "Categoría", "Peso_Kg", "Precio_DMart", "Precio_Regular", "Unidades_Vendidas_Total"
  ];

  hoja.getRange(1, 1, 1, encabezados.length).setValues([encabezados])
    .setBackground(CONFIG_BM.COLOR_PEYA_HEADER)
    .setFontColor("#FFFFFF")
    .setFontWeight("bold")
    .setHorizontalAlignment("center")
    .setVerticalAlignment("middle");
  hoja.setRowHeight(1, 32);

  if (CATALOGO_DMART_512.length > 0) {{
    hoja.getRange(2, 1, CATALOGO_DMART_512.length, encabezados.length).setValues(CATALOGO_DMART_512);

    hoja.getRange(2, 1, CATALOGO_DMART_512.length, 1).setNumberFormat("@");
    hoja.getRange(2, 7, CATALOGO_DMART_512.length, 1).setNumberFormat("0.00");
    hoja.getRange(2, 8, CATALOGO_DMART_512.length, 2).setNumberFormat('"$"#,##0');
    hoja.getRange(2, 10, CATALOGO_DMART_512.length, 1).setNumberFormat("#,##0");

    hoja.setColumnWidth(1, 140);
    hoja.setColumnWidth(2, 110);
    hoja.setColumnWidth(3, 340);
    hoja.setColumnWidth(4, 130);
    hoja.setColumnWidth(5, 90);
    hoja.setColumnWidth(6, 110);
    hoja.setColumnWidth(7, 90);
    hoja.setColumnWidth(8, 120);
    hoja.setColumnWidth(9, 120);
    hoja.setColumnWidth(10, 140);
    hoja.setFrozenRows(1);
  }}

  Logger.log(`[DMart] Sincronizados ${{CATALOGO_DMART_512.length}} SKUs en '${{CONFIG_BM.HOJA_DMART}}'.`);
}}

/**
 * Normaliza EAN/GTIN
 */
function normEan(val) {{
  if (!val) return "";
  const s = String(val).replace(/\\D/g, "").trim();
  if (s.length < 6) return "";
  return s.replace(/^0+/, "");
}}

/**
 * Normaliza texto
 */
function normTxt(t) {{
  if (!t) return "";
  return String(t).toLowerCase()
    .normalize("NFD").replace(/[\\u0300-\\u036f]/g, "")
    .replace(/[^a-z0-9\\s]/g, " ")
    .replace(/\\s+/g, " ").trim();
}}

/**
 * Tokens de búsqueda
 */
function extraerTokensBM(txt) {{
  const stopWords = new Set([
    "para", "de", "con", "en", "el", "la", "los", "las", "un", "una", "y", "o", "a",
    "alimento", "alimentos", "comida", "seco", "seca", "humedo", "humeda", "kg", "kgs",
    "kilo", "kilos", "gr", "gramos", "g", "l", "lt", "perro", "perros", "canino",
    "gato", "gatos", "felino", "mascota", "sabor", "pack", "lata", "sobre", "pouch"
  ]);
  const c = normTxt(txt);
  return c.split(" ").filter(w => w.length > 2 && !stopWords.has(w));
}}

function simTokens(tA, tB) {{
  if (!tA.length || !tB.length) return 0;
  const sB = new Set(tB);
  let comunes = 0;
  tA.forEach(t => {{ if (sB.has(t)) comunes++; }});
  const u = new Set([...tA, ...tB]).size;
  return u > 0 ? (comunes / u) : 0;
}}

/**
 * MATRIZ BASE SUPERZOO: Cada fila es un producto de SuperZoo (547 SKUs)
 */
function generarMatrizBaseSuperZoo() {{
  const libro = SpreadsheetApp.getActiveSpreadsheet();
  const ui = SpreadsheetApp.getUi();
  const fechaHoy = Utilities.formatDate(new Date(), "America/Santiago", "yyyy-MM-dd");

  Logger.log("[Benchmark] Generando Matriz Base SuperZoo...");

  // Asegurar que DMart existe
  let hojaDM = libro.getSheetByName(CONFIG_BM.HOJA_DMART);
  if (!hojaDM || hojaDM.getLastRow() <= 1) {{
    sincronizarCatalogoDMart();
    hojaDM = libro.getSheetByName(CONFIG_BM.HOJA_DMART);
  }}

  const hojaSZ = libro.getSheetByName(CONFIG_BM.HOJA_SUPERZOO);
  if (!hojaSZ || hojaSZ.getLastRow() <= 1) {{
    ui.alert("Falta SuperZoo", "No se encontraron datos en la hoja 'SuperZoo'.", ui.ButtonSet.OK);
    return;
  }}

  // 1. Indexar D-Mart
  const rawDM = hojaDM.getRange(2, 1, hojaDM.getLastRow() - 1, hojaDM.getLastColumn()).getValues();
  const indiceEanDM = new Map();
  const indiceMarcaPesoDM = new Map();

  rawDM.forEach(r => {{
    const ean = normEan(r[0]);
    const sku = String(r[1] || "").trim();
    const prod = String(r[2] || "").trim();
    const marca = String(r[3] || "").trim();
    const marcaNorm = normTxt(marca);
    const peso = typeof r[6] === "number" ? r[6] : parseFloat(String(r[6] || "").replace(",", "."));
    let precio = 0;
    if (typeof r[7] === "number") precio = r[7];
    else {{
      const p = String(r[7] || "").replace(/[^\\d]/g, "");
      precio = p ? parseInt(p, 10) : 0;
    }}
    const vtas = parseInt(r[9] || 0, 10);

    const item = {{ ean, sku, prod, marca, marcaNorm, peso: isNaN(peso)?null:peso, precio, vtas, tokens: extraerTokensBM(prod) }};
    if (ean) indiceEanDM.set(ean, item);
    if (marcaNorm && !isNaN(peso) && peso !== null) {{
      const k = `${{marcaNorm}}_${{peso.toFixed(2)}}`;
      if (!indiceMarcaPesoDM.has(k)) indiceMarcaPesoDM.set(k, []);
      indiceMarcaPesoDM.get(k).push(item);
    }}
  }});

  // 2. Leer SuperZoo y Cruce
  const numFilasSZ = hojaSZ.getLastRow();
  const numColsSZ = hojaSZ.getLastColumn();
  const rawSZ = hojaSZ.getRange(2, 1, numFilasSZ - 1, numColsSZ).getValues();

  const filasRep = [];
  let countMatch = 0;
  let countMasBarato = 0;
  let countMasCaro = 0;
  let countEmpate = 0;
  let sumaPI = 0;

  rawSZ.forEach(r => {{
    const skuSZ = String(r[0] || "").trim();
    const marcaSZ = String(r[1] || "").trim();
    const animalSZ = String(r[2] || "").trim();
    const catSZ = String(r[3] || "").trim();
    const subcatSZ = String(r[4] || "").trim();
    const prodSZ = String(r[5] || "").trim();
    if (!prodSZ) return;

    const pesoSZ = typeof r[6] === "number" ? r[6] : parseFloat(String(r[6] || "").replace(",", "."));
    let pSZ = 0;
    if (typeof r[8] === "number") pSZ = r[8];
    else {{
      const p = String(r[8] || "").replace(/[^\\d]/g, "");
      pSZ = p ? parseInt(p, 10) : 0;
    }}
    const promoSZ = String(r[10] || "").trim();
    const enlaceSZ = String(r[13] || "").trim();

    // Intentar EAN si existe en Col 16
    let eanSZ = numColsSZ >= 16 ? normEan(r[15]) : "";

    let matchDM = null;
    let tipoMatch = "Sin Match";

    // Match 1: EAN
    if (eanSZ && indiceEanDM.has(eanSZ)) {{
      matchDM = indiceEanDM.get(eanSZ);
      tipoMatch = "Match EAN (Exacto)";
    }}

    // Match 2: Marca + Peso + Tokens
    const marcaNorm = normTxt(marcaSZ);
    if (!matchDM && marcaNorm && !isNaN(pesoSZ) && pesoSZ !== null) {{
      const cands = indiceMarcaPesoDM.get(`${{marcaNorm}}_${{pesoSZ.toFixed(2)}}`);
      if (cands && cands.length > 0) {{
        const tokensSZ = extraerTokensBM(prodSZ);
        let bestScore = 0;
        let bestC = null;
        cands.forEach(c => {{
          const score = simTokens(tokensSZ, c.tokens);
          if (score > bestScore) {{
            bestScore = score;
            bestC = c;
          }}
        }});
        if (bestScore >= 0.35 && bestC) {{
          matchDM = bestC;
          tipoMatch = `Similitud (${{Math.round(bestScore * 100)}}%)`;
        }}
      }}
    }}

    let pDM = "";
    let dif = "";
    let gap = "";
    let pi = "";
    let pos = "⚪ Oportunidad de Surtido (No está en D-Mart)";
    let prodDM = "";

    if (matchDM && pSZ > 0 && matchDM.precio > 0) {{
      pDM = matchDM.precio;
      prodDM = matchDM.prod;
      dif = pDM - pSZ;
      gap = (pDM - pSZ) / pSZ;
      pi = (pDM / pSZ) * 100;
      countMatch++;
      sumaPI += pi;

      if (dif < -CONFIG_BM.UMBRAL_EMPATE_PESOS) {{
        pos = "🟢 DMart Más Barato";
        countMasBarato++;
      }} else if (dif > CONFIG_BM.UMBRAL_EMPATE_PESOS) {{
        pos = "🔴 DMart Más Caro";
        countMasCaro++;
      }} else {{
        pos = "🟡 Empate / Alineado";
        countEmpate++;
      }}
    }}

    filasRep.push({{
      skuSZ, ean: eanSZ || (matchDM ? matchDM.ean : ""),
      marca: marcaSZ, prodSZ, prodDM, animal: animalSZ, cat: catSZ, subcat: subcatSZ,
      pesoKg: isNaN(pesoSZ) ? "" : pesoSZ,
      pSZ, pDM, dif, gap, pi: pi !== "" ? Math.round(pi * 10) / 10 : "",
      pos, promo: promoSZ, tipoMatch, enlace: enlaceSZ
    }});
  }});

  // Ordenar: Matcheados primero, luego sin match por marca
  filasRep.sort((a, b) => {{
    const aM = a.pos.includes("No está") ? 1 : 0;
    const bM = b.pos.includes("No está") ? 1 : 0;
    if (aM !== bM) return aM - bM;
    return a.marca.localeCompare(b.marca);
  }});

  // 3. Escribir Hoja 'Benchmark_Base_SuperZoo'
  let hojaRep = libro.getSheetByName(CONFIG_BM.HOJA_BENCHMARK_SZ);
  if (!hojaRep) {{
    hojaRep = libro.insertSheet(CONFIG_BM.HOJA_BENCHMARK_SZ, 0); // Insertar al inicio
  }}
  hojaRep.clear();

  // Banner
  hojaRep.getRange("A1:P1").merge().setValue("BENCHMARK INTEGRAL: SUPERZOO vs. D-MART QUICK COMMERCE");
  hojaRep.getRange("A1:P1")
    .setBackground(CONFIG_BM.COLOR_PEYA_HEADER)
    .setFontColor("#FFFFFF")
    .setFontWeight("bold")
    .setFontSize(14)
    .setHorizontalAlignment("center")
    .setVerticalAlignment("middle");
  hojaRep.setRowHeight(1, 38);

  const totalSZ = filasRep.length;
  const cobertura = totalSZ > 0 ? (countMatch / totalSZ) : 0;
  const avgPI = countMatch > 0 ? (sumaPI / countMatch) : 100;

  hojaRep.getRange("A2:P2").merge().setValue(
    `Catálogo Total SuperZoo: ${{totalSZ}} SKUs  •  Disponibles en D-Mart: ${{countMatch}} SKUs (${{(cobertura * 100).toFixed(1)}}%)  •  Oportunidades de Surtido: ${{totalSZ - countMatch}} SKUs  •  Fecha: ${{fechaHoy}}`
  );
  hojaRep.getRange("A2:P2")
    .setBackground(CONFIG_BM.COLOR_PEYA_SUBHEADER)
    .setFontColor("#FFFFFF")
    .setFontStyle("italic")
    .setFontSize(10)
    .setHorizontalAlignment("center")
    .setVerticalAlignment("middle");
  hojaRep.setRowHeight(2, 22);

  // Tarjetas KPI
  const cards = [
    {{ rangeVal: "A4:C4", rangeLbl: "A5:C5", val: `${{countMatch}} / ${{totalSZ}} (${{(cobertura * 100).toFixed(1)}}%)`, lbl: "COBERTURA EN D-MART" }},
    {{ rangeVal: "D4:F4", rangeLbl: "D5:F5", val: `${{countMasBarato}} (${{(countMasBarato/countMatch*100 || 0).toFixed(1)}}%)`, lbl: "D-MART MÁS BARATO 🟢" }},
    {{ rangeVal: "G4:I4", rangeLbl: "G5:I5", val: `${{countMasCaro}} (${{(countMasCaro/countMatch*100 || 0).toFixed(1)}}%)`, lbl: "D-MART MÁS CARO 🔴" }},
    {{ rangeVal: "J4:L4", rangeLbl: "J5:L5", val: `PI: ${{avgPI.toFixed(1)}}`, lbl: "PRICE INDEX PROMEDIO (SZ=100)" }},
    {{ rangeVal: "M4:P4", rangeLbl: "M5:P5", val: `${{totalSZ - countMatch}} SKUs`, lbl: "OPORTUNIDADES DE SURTIDO ⚪" }}
  ];

  cards.forEach(c => {{
    hojaRep.getRange(c.rangeVal).merge().setValue(c.val)
      .setBackground("#F8FAFC").setFontColor("#1F497D").setFontWeight("bold").setFontSize(14)
      .setHorizontalAlignment("center").setVerticalAlignment("middle");
    hojaRep.getRange(c.rangeLbl).merge().setValue(c.lbl)
      .setBackground("#F8FAFC").setFontColor("#555555").setFontWeight("bold").setFontSize(9)
      .setHorizontalAlignment("center").setVerticalAlignment("middle");
  }});
  hojaRep.setRowHeight(4, 25);
  hojaRep.setRowHeight(5, 18);

  const th = [
    "SKU SuperZoo", "EAN / GTIN", "Marca", "Producto SuperZoo", "Producto D-Mart",
    "Animal", "Categoría", "Peso (Kg)", "Precio SuperZoo", "Precio D-Mart",
    "Diferencia ($)", "Gap (%)", "Price Index", "Posición Competitiva", "Promoción SuperZoo", "Enlace SuperZoo"
  ];

  hojaRep.getRange(8, 1, 1, th.length).setValues([th])
    .setBackground(CONFIG_BM.COLOR_NAVY).setFontColor("#FFFFFF").setFontWeight("bold").setHorizontalAlignment("center");
  hojaRep.setRowHeight(8, 25);

  const matriz = filasRep.map(f => [
    f.skuSZ, f.ean, f.marca, f.prodSZ, f.prodDM, f.animal, f.cat, f.pesoKg,
    f.pSZ || "", f.pDM || "", f.dif !== "" ? f.dif : "", f.gap !== "" ? f.gap : "",
    f.pi !== "" ? f.pi : "", f.pos, f.promo,
    f.enlace ? (f.enlace.startsWith("http") ? `=HYPERLINK("${{f.enlace}}"; "Ver en SuperZoo")` : f.enlace) : ""
  ]);

  if (matriz.length > 0) {{
    hojaRep.getRange(9, 1, matriz.length, th.length).setValues(matriz);

    hojaRep.getRange(9, 1, matriz.length, 2).setNumberFormat("@");
    hojaRep.getRange(9, 8, matriz.length, 1).setNumberFormat("0.00");
    hojaRep.getRange(9, 9, matriz.length, 3).setNumberFormat('"$"#,##0');
    hojaRep.getRange(9, 12, matriz.length, 1).setNumberFormat("0.0%");
    hojaRep.getRange(9, 13, matriz.length, 1).setNumberFormat("0.0");

    const rPos = hojaRep.getRange(9, 14, matriz.length, 1);
    const vPos = rPos.getValues();
    const bgs = [];
    const fgs = [];

    for (let i = 0; i < vPos.length; i++) {{
      const p = String(vPos[i][0] || "");
      if (p.includes("Más Barato")) {{
        bgs.push([CONFIG_BM.COLOR_VERDE_BG]);
        fgs.push([CONFIG_BM.COLOR_VERDE_TXT]);
      }} else if (p.includes("Más Caro")) {{
        bgs.push([CONFIG_BM.COLOR_ROJO_BG]);
        fgs.push([CONFIG_BM.COLOR_ROJO_TXT]);
      }} else if (p.includes("Empate")) {{
        bgs.push([CONFIG_BM.COLOR_AMARILLO_BG]);
        fgs.push([CONFIG_BM.COLOR_AMARILLO_TXT]);
      }} else {{
        bgs.push(["#F2F2F2"]);
        fgs.push(["#7F7F7F"]);
      }}
    }}
    rPos.setBackgrounds(bgs).setFontColors(fgs).setFontWeight("bold");

    hojaRep.setColumnWidth(1, 110);
    hojaRep.setColumnWidth(2, 130);
    hojaRep.setColumnWidth(3, 120);
    hojaRep.setColumnWidth(4, 300);
    hojaRep.setColumnWidth(5, 300);
    hojaRep.setColumnWidth(6, 80);
    hojaRep.setColumnWidth(7, 100);
    hojaRep.setColumnWidth(8, 75);
    hojaRep.setColumnWidth(9, 105);
    hojaRep.setColumnWidth(10, 105);
    hojaRep.setColumnWidth(11, 105);
    hojaRep.setColumnWidth(12, 80);
    hojaRep.setColumnWidth(13, 80);
    hojaRep.setColumnWidth(14, 220);
    hojaRep.setColumnWidth(15, 200);
    hojaRep.setColumnWidth(16, 120);

    hojaRep.setFrozenRows(8);
  }}

  Logger.log(`[Base SuperZoo] ✅ Matriz generada con ${{matriz.length}} SKUs.`);

  ui.alert(
    "Benchmark Base SuperZoo Completado",
    `Auditoría sobre el catálogo de SuperZoo completada con éxito:\n\n` +
    `• Catálogo Total SuperZoo: ${{totalSZ}} SKUs\n` +
    `• Disponibles en D-Mart: ${{countMatch}} SKUs (${{(cobertura * 100).toFixed(1)}}%)\n` +
    `  - D-Mart Más Barato: ${{countMasBarato}} (${{(countMasBarato/countMatch*100 || 0).toFixed(1)}}%)\n` +
    `  - D-Mart Más Caro: ${{countMasCaro}} (${{(countMasCaro/countMatch*100 || 0).toFixed(1)}}%)\n` +
    `  - Price Index Promedio: ${{avgPI.toFixed(1)}} (Base 100 SuperZoo)\n\n` +
    `• Oportunidades de Surtido: ${{totalSZ - countMatch}} SKUs\n\n` +
    `Revisa la pestaña '${{CONFIG_BM.HOJA_BENCHMARK_SZ}}'.`,
    ui.ButtonSet.OK
  );
}}

/**
 * Función que sincroniza D-Mart y genera la matriz en un solo paso
 */
function ejecutarBenchmarkCompleto360() {{
  sincronizarCatalogoDMart();
  generarMatrizBaseSuperZoo();
}}
"""

Path("appscript/CruceDMart.js").write_text(cruce_js_content, encoding="utf-8")
print("✅ appscript/CruceDMart.js generado con éxito!")

import json
import csv
import re
from pathlib import Path

# Cargar D-Mart 512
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

cruce_js = f"""/**
 * ==============================================================================
 * MÓDULO: BENCHMARK D-MART QUICK COMMERCE VS. SUPERZOO (BARRIDO SEMÁNTICO)
 * ==============================================================================
 * Incluye tanto catálogo de alimentos/arenas como snacks (Churu, Vitakraft, etc.)
 * ==============================================================================
 */

const CONFIG_BM = {{
  HOJA_SUPERZOO: "SuperZoo",
  HOJA_EXCLUIDOS: "Excluidos",
  HOJA_DMART: "DMart",
  HOJA_BENCHMARK_SZ: "Benchmark_Base_SuperZoo",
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

const CATALOGO_DMART_512 = {json_dmart};

function sincronizarCatalogoDMart() {{
  const libro = SpreadsheetApp.getActiveSpreadsheet();
  let hoja = libro.getSheetByName(CONFIG_BM.HOJA_DMART);
  if (!hoja) hoja = libro.insertSheet(CONFIG_BM.HOJA_DMART);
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
}}

function normEan(val) {{
  if (!val) return "";
  const s = String(val).replace(/\\D/g, "").trim();
  if (s.length < 6) return "";
  return s.replace(/^0+/, "");
}}

function normTxt(t) {{
  if (!t) return "";
  return String(t).toLowerCase()
    .normalize("NFD").replace(/[\\u0300-\\u036f]/g, "")
    .replace(/[^a-z0-9\\s]/g, " ")
    .replace(/\\s+/g, " ").trim();
}}

function extraerPesoJS(txt, pesoDef) {{
  if (pesoDef && !isNaN(parseFloat(pesoDef))) return parseFloat(pesoDef);
  const m = String(txt).match(/(\\d+(?:[.,]\\d+)?)\\s*(kgs?|kilos?|kg|g|gr|gramos?|l|lt|litros?)\\b/i);
  if (m) {{
    let val = parseFloat(m[1].replace(",", "."));
    const u = m[2].toLowerCase();
    if (["g", "gr", "gramos"].includes(u)) val = val / 1000.0;
    return Math.round(val * 100) / 100;
  }}
  return null;
}}

function extraerTipoAlimentoJS(txt, subcat) {{
  const t = normTxt(`${{txt}} ${{subcat || ""}}`);
  if (/snack|snacks|churu|premio|premios|galleta|golosina/.test(t)) return "Snack";
  if (/arena|bentonita|silice|sanitaria/.test(t)) return "Arena";
  if (/humed|lata|latas|sobre|sobres|pouch|pate|sopa|tartare|trocitos/.test(t)) return "Húmedo";
  return "Seco";
}}

function extraerEspecieJS(txt) {{
  const t = normTxt(txt);
  const esGato = /\\b(gato|gatos|gatito|gatitos|kitten|cat|cats|felin|churu)\\b/.test(t);
  const esPerro = /\\b(perro|perros|cachorro|cachorros|puppy|dog|dogs|canin)\\b/.test(t);
  if (esGato && !esPerro) return "Gatos";
  if (esPerro && !esGato) return "Perros";
  return "Ambos / Neutro";
}}

function extraerTokensBM(txt) {{
  const stopWords = new Set([
    "para", "de", "con", "en", "el", "la", "los", "las", "un", "una", "y", "o", "a",
    "alimento", "alimentos", "comida", "seco", "seca", "humedo", "humeda", "kg", "kgs",
    "kilo", "kilos", "gr", "gramos", "g", "l", "lt", "perro", "perros", "canino",
    "gato", "gatos", "felino", "mascota", "sabor", "pack", "lata", "sobre", "pouch",
    "receta", "recipe", "formula", "croqueta", "croquetas", "snack", "snacks"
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
 * Genera la matriz con barrido semántico profundo
 */
function generarMatrizBaseSuperZoo() {{
  const libro = SpreadsheetApp.getActiveSpreadsheet();
  const ui = SpreadsheetApp.getUi();
  const fechaHoy = Utilities.formatDate(new Date(), "America/Santiago", "yyyy-MM-dd");

  Logger.log("[Barrido Semántico] Iniciando...");

  let hojaDM = libro.getSheetByName(CONFIG_BM.HOJA_DMART);
  if (!hojaDM || hojaDM.getLastRow() <= 1) {{
    sincronizarCatalogoDMart();
    hojaDM = libro.getSheetByName(CONFIG_BM.HOJA_DMART);
  }}

  const hojaSZ = libro.getSheetByName(CONFIG_BM.HOJA_SUPERZOO);
  if (!hojaSZ || hojaSZ.getLastRow() <= 1) {{
    ui.alert("Falta SuperZoo", "No se encontraron datos en 'SuperZoo'.", ui.ButtonSet.OK);
    return;
  }}

  // 1. Cargar D-Mart (512 SKUs)
  const rawDM = hojaDM.getRange(2, 1, hojaDM.getLastRow() - 1, hojaDM.getLastColumn()).getValues();
  const listDM = [];
  const mapEanDM = new Map();

  rawDM.forEach(r => {{
    const ean = normEan(r[0]);
    const sku = String(r[1] || "").trim();
    const prod = String(r[2] || "").trim();
    const marca = String(r[3] || "").trim();
    const marcaNorm = normTxt(marca);
    const peso = extraerPesoJS(prod, r[6]);
    const especie = extraerEspecieJS(prod);
    const tipo = extraerTipoAlimentoJS(prod, r[5]);
    let precio = 0;
    if (typeof r[7] === "number") precio = r[7];
    else {{
      const p = String(r[7] || "").replace(/[^\\d]/g, "");
      precio = p ? parseInt(p, 10) : 0;
    }}
    const vtas = parseInt(r[9] || 0, 10);
    const item = {{ ean, sku, prod, marca, marcaNorm, peso, especie, tipo, precio, vtas, tokens: extraerTokensBM(prod) }};
    listDM.push(item);
    if (ean) mapEanDM.set(ean, item);
  }});

  // 2. Cargar SuperZoo Activos + Snacks de Excluidos
  const szAll = [];
  const rawSZ = hojaSZ.getRange(2, 1, hojaSZ.getLastRow() - 1, hojaSZ.getLastColumn()).getValues();
  rawSZ.forEach(r => {{
    const sku = String(r[0] || "").trim();
    const prod = String(r[5] || "").trim();
    if (!prod) return;
    const marca = String(r[1] || "").trim();
    const animal = String(r[2] || "").trim();
    const cat = String(r[3] || "").trim();
    const subcat = String(r[4] || "").trim();
    const peso = extraerPesoJS(prod, r[6]);
    let precio = 0;
    if (typeof r[8] === "number") precio = r[8];
    else {{
      const p = String(r[8] || "").replace(/[^\\d]/g, "");
      precio = p ? parseInt(p, 10) : 0;
    }}
    const promo = String(r[10] || "").trim();
    const enlace = String(r[13] || "").trim();
    const ean = r.length >= 16 ? normEan(r[15]) : "";

    szAll.append = szAll.push({{
      sku, ean, marca, marcaNorm: normTxt(marca), prod, animal, cat, subcat,
      peso, especie: extraerEspecieJS(prod), tipo: extraerTipoAlimentoJS(prod, subcat),
      precio, promo, enlace, tokens: extraerTokensBM(prod)
    }});
  }});

  // Recuperar Snacks de Excluidos
  const hojaEx = libro.getSheetByName(CONFIG_BM.HOJA_EXCLUIDOS);
  if (hojaEx && hojaEx.getLastRow() > 1) {{
    const rawEx = hojaEx.getRange(2, 1, hojaEx.getLastRow() - 1, hojaEx.getLastColumn()).getValues();
    rawEx.forEach(r => {{
      if (String(r[0]).trim() === "SuperZoo") {{
        const prod = String(r[2] || "").trim();
        const sku = String(r[1] || "").trim();
        let p = 0;
        if (typeof r[4] === "number") p = r[4];
        else {{
          const cleanP = String(r[4] || "").replace(/[^\\d]/g, "");
          p = cleanP ? parseInt(cleanP, 10) : 0;
        }}
        let m = prod.split(" ")[0] || "Otras";
        if (/churu/i.test(prod)) m = "Churu";
        else if (/vitakraft/i.test(prod)) m = "Vitakraft";
        else if (/wanpy/i.test(prod)) m = "Wanpy";

        szAll.push({{
          sku, ean: "", marca: m, marcaNorm: normTxt(m), prod,
          animal: /gato|cat|churu/i.test(prod) ? "Gatos" : "Perros",
          cat: "Snacks", subcat: "Snacks",
          peso: extraerPesoJS(prod, null),
          especie: extraerEspecieJS(prod),
          tipo: "Snack",
          precio: p, promo: "", enlace: "", tokens: extraerTokensBM(prod)
        }});
      }}
    }});
  }}

  // 3. Ejecutar Barrido Semántico
  const filasRep = [];
  let countMatch = 0, countMB = 0, countMC = 0, countEM = 0, sumaPI = 0;

  szAll.forEach(sz => {{
    let matchDM = null;
    let tipoMatch = "Sin Match";
    let bestScore = 0;

    // Nivel 1: EAN
    if (sz.ean && mapEanDM.has(sz.ean)) {{
      matchDM = mapEanDM.get(sz.ean);
      tipoMatch = "Match EAN (Exacto)";
    }}

    // Nivel 2: Barrido Semántico
    if (!matchDM) {{
      for (let i = 0; i < listDM.length; i++) {{
        const dm = listDM[i];
        if (sz.especie !== "Ambos / Neutro" && dm.especie !== "Ambos / Neutro" && sz.especie !== dm.especie) continue;
        if (sz.tipo !== dm.tipo) continue;
        if (sz.peso && dm.peso && Math.abs(sz.peso - dm.peso) / Math.max(sz.peso, dm.peso) > 0.20) continue;

        let marcaOk = false;
        if (sz.marcaNorm && dm.marcaNorm && dm.marcaNorm !== "otras marcas") {{
          if (sz.marcaNorm.includes(dm.marcaNorm) || dm.marcaNorm.includes(sz.marcaNorm) || normTxt(dm.prod).includes(sz.marcaNorm)) marcaOk = true;
        }} else if (dm.marcaNorm === "otras marcas" && sz.marcaNorm.length > 3 && normTxt(dm.prod).includes(sz.marcaNorm)) {{
          marcaOk = true;
        }}
        if (!marcaOk) continue;

        if (sz.precio > 0 && dm.precio > 0) {{
          if (Math.max(sz.precio, dm.precio) / Math.min(sz.precio, dm.precio) > 2.5) continue;
        }}

        let score = simTokens(sz.tokens, dm.tokens);
        if (sz.peso && dm.peso && Math.abs(sz.peso - dm.peso) <= 0.05) score += 0.25;

        if (score > bestScore) {{
          bestScore = score;
          matchDM = dm;
        }}
      }}

      if (bestScore >= 0.35 && matchDM) {{
        tipoMatch = `Barrido Semántico (${{Math.round(bestScore * 100)}}%)`;
      }} else {{
        matchDM = null;
      }}
    }}

    let pDM = "", dif = "", gap = "", pi = "", pos = "⚪ Oportunidad de Surtido (No está en D-Mart)", prodDM = "";

    if (matchDM && sz.precio > 0 && matchDM.precio > 0) {{
      pDM = matchDM.precio;
      prodDM = matchDM.prod;
      dif = pDM - sz.precio;
      gap = (pDM - sz.precio) / sz.precio;
      pi = (pDM / sz.precio) * 100;
      countMatch++;
      sumaPI += pi;

      if (dif < -CONFIG_BM.UMBRAL_EMPATE_PESOS) {{ pos = "🟢 DMart Más Barato"; countMB++; }}
      else if (dif > CONFIG_BM.UMBRAL_EMPATE_PESOS) {{ pos = "🔴 DMart Más Caro"; countMC++; }}
      else {{ pos = "🟡 Empate / Alineado"; countEM++; }}
    }}

    filasRep.push({{
      skuSZ: sz.sku, ean: sz.ean || (matchDM ? matchDM.ean : ""),
      marca: sz.marca, prodSZ: sz.prod, prodDM: prodDM,
      animal: sz.animal, cat: sz.cat, subcat: sz.subcat,
      pesoKg: sz.peso || "", pSZ: sz.precio, pDM: pDM,
      dif: dif, gap: gap, pi: pi !== "" ? Math.round(pi * 10) / 10 : "",
      pos: pos, promo: sz.promo, tipoMatch: tipoMatch, enlace: sz.enlace
    }});
  }});

  filasRep.sort((a, b) => {{
    const aM = a.pos.includes("No está") ? 1 : 0;
    const bM = b.pos.includes("No está") ? 1 : 0;
    if (aM !== bM) return aM - bM;
    return a.marca.localeCompare(b.marca);
  }});

  // 4. Escribir Hoja
  let hojaRep = libro.getSheetByName(CONFIG_BM.HOJA_BENCHMARK_SZ);
  if (!hojaRep) hojaRep = libro.insertSheet(CONFIG_BM.HOJA_BENCHMARK_SZ, 0);
  hojaRep.clear();

  hojaRep.getRange("A1:P1").merge().setValue("BENCHMARK INTEGRAL: SUPERZOO vs. D-MART (BARRIDO SEMÁNTICO COMPLETO)");
  hojaRep.getRange("A1:P1")
    .setBackground(CONFIG_BM.COLOR_PEYA_HEADER).setFontColor("#FFFFFF").setFontWeight("bold").setFontSize(14)
    .setHorizontalAlignment("center").setVerticalAlignment("middle");
  hojaRep.setRowHeight(1, 38);

  const totalSZ = filasRep.length;
  const cobertura = totalSZ > 0 ? (countMatch / totalSZ) : 0;
  const avgPI = countMatch > 0 ? (sumaPI / countMatch) : 100;

  hojaRep.getRange("A2:P2").merge().setValue(
    `Catálogo Total SuperZoo (con Snacks): ${{totalSZ}} SKUs  •  Matches en D-Mart: ${{countMatch}} SKUs (${{(cobertura * 100).toFixed(1)}}%)  •  Oportunidades de Surtido: ${{totalSZ - countMatch}} SKUs  •  Fecha: ${{fechaHoy}}`
  );
  hojaRep.getRange("A2:P2")
    .setBackground(CONFIG_BM.COLOR_PEYA_SUBHEADER).setFontColor("#FFFFFF").setFontStyle("italic").setFontSize(10)
    .setHorizontalAlignment("center").setVerticalAlignment("middle");
  hojaRep.setRowHeight(2, 22);

  const cards = [
    {{ rangeVal: "A4:C4", rangeLbl: "A5:C5", val: `${{countMatch}} / ${{totalSZ}} (${{(cobertura * 100).toFixed(1)}}%)`, lbl: "COBERTURA EN D-MART" }},
    {{ rangeVal: "D4:F4", rangeLbl: "D5:F5", val: `${{countMB}} (${{(countMB/countMatch*100 || 0).toFixed(1)}}%)`, lbl: "D-MART MÁS BARATO 🟢" }},
    {{ rangeVal: "G4:I4", rangeLbl: "G5:I5", val: `${{countMC}} (${{(countMC/countMatch*100 || 0).toFixed(1)}}%)`, lbl: "D-MART MÁS CARO 🔴" }},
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
    "Diferencia ($)", "Gap (%)", "Price Index", "Posición Competitiva", "Tipo Match", "Enlace SuperZoo"
  ];

  hojaRep.getRange(8, 1, 1, th.length).setValues([th])
    .setBackground(CONFIG_BM.COLOR_NAVY).setFontColor("#FFFFFF").setFontWeight("bold").setHorizontalAlignment("center");
  hojaRep.setRowHeight(8, 25);

  const matriz = filasRep.map(f => [
    f.skuSZ, f.ean, f.marca, f.prodSZ, f.prodDM, f.animal, f.cat, f.pesoKg,
    f.pSZ || "", f.pDM || "", f.dif !== "" ? f.dif : "", f.gap !== "" ? f.gap : "",
    f.pi !== "" ? f.pi : "", f.pos, f.tipoMatch,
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
    const bgs = [], fgs = [];

    for (let i = 0; i < vPos.length; i++) {{
      const p = String(vPos[i][0] || "");
      if (p.includes("Más Barato")) {{ bgs.push([CONFIG_BM.COLOR_VERDE_BG]); fgs.push([CONFIG_BM.COLOR_VERDE_TXT]); }}
      else if (p.includes("Más Caro")) {{ bgs.push([CONFIG_BM.COLOR_ROJO_BG]); fgs.push([CONFIG_BM.COLOR_ROJO_TXT]); }}
      else if (p.includes("Empate")) {{ bgs.push([CONFIG_BM.COLOR_AMARILLO_BG]); fgs.push([CONFIG_BM.COLOR_AMARILLO_TXT]); }}
      else {{ bgs.push(["#F2F2F2"]); fgs.push(["#7F7F7F"]); }}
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

  ui.alert(
    "Nuevo Barrido Semántico Completado",
    `Barrido finalizado con éxito:\n\n` +
    `• Catálogo Total SuperZoo (con Snacks): ${{totalSZ}} SKUs\n` +
    `• Matches en D-Mart: ${{countMatch}} SKUs (${{(cobertura * 100).toFixed(1)}}%)\n` +
    `  - D-Mart Más Barato: ${{countMB}} (${{(countMB/countMatch*100 || 0).toFixed(1)}}%)\n` +
    `  - D-Mart Más Caro: ${{countMC}} (${{(countMC/countMatch*100 || 0).toFixed(1)}}%)\n` +
    `  - Price Index Promedio: ${{avgPI.toFixed(1)}} (Base 100 SuperZoo)\n\n` +
    `• Oportunidades de Surtido: ${{totalSZ - countMatch}} SKUs\n\n` +
    `Revisa la pestaña '${{CONFIG_BM.HOJA_BENCHMARK_SZ}}'.`,
    ui.ButtonSet.OK
  );
}}
"""

Path("appscript/CruceDMart.js").write_text(cruce_js, encoding="utf-8")
print("✅ appscript/CruceDMart.js actualizado con el nuevo algoritmo de barrido!")

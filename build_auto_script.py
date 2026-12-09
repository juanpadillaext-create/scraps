import json
import csv
import re
from pathlib import Path

# Cargar catálogo D-Mart (512 SKUs)
with open("catalogo_dmart_pets.csv", "r", encoding="utf-8") as f:
    dm_items = list(csv.DictReader(f))

print(f"Cargando {len(dm_items)} SKUs de D-Mart...")

# Preparar matriz para Apps Script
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

json_data = json.dumps(filas_js, ensure_ascii=False)

# Leer base del script original (limpiando cualquier bloque CATALOGO_DMART_BQ previo)
script_path = Path("dmart_benchmark/Benchmark_DMart_vs_SuperZoo.js")
script_text = script_path.read_text(encoding="utf-8")

# Eliminar cualquier bloque previo de CATALOGO_DMART_BQ o cargarCatalogoYCruzarAutomatico
script_clean = re.sub(r"/\*\*[\s\S]*?const CATALOGO_DMART_BQ =[\s\S]*$", "", script_text).strip()

# Código del menú con la opción de 512 SKUs
menu_code = """function onOpen() {
  const ui = SpreadsheetApp.getUi();
  ui.createMenu("🛒 Benchmark D-Mart")
    .addItem("⚡ Cargar Catálogo Completo (512 SKUs) y Cruzar", "cargarCatalogoYCruzarAutomatico")
    .addSeparator()
    .addItem("🚀 Ejecutar Cruce vs SuperZoo", "ejecutarBenchmarkDMart")
    .addItem("📋 Inicializar Plantilla DMart en Blanco", "inicializarPlantillaDMart")
    .addSeparator()
    .addItem("🔄 Probar Conexión con Planilla de SuperZoo", "probarConexionSuperZoo")
    .addToUi();
}"""

script_clean = re.sub(r"function onOpen\(\) \{[\s\S]*?\.addToUi\(\);\s*\}", menu_code, script_clean)

addon_code = f"""
/**
 * DATASET EMBEBIDO: 512 SKUs del Catálogo Histórico de D-Mart Mascotas (BigQuery)
 * Tabla: peya-food-and-groceries.automated_tables_reports.qc_pets_order_sku
 */
const CATALOGO_DMART_BQ = {json_data};

/**
 * Carga automáticamente los 512 SKUs de D-Mart en la hoja 'DMart' y ejecuta el Benchmark en un solo paso.
 */
function cargarCatalogoYCruzarAutomatico() {{
  const libro = SpreadsheetApp.getActiveSpreadsheet();
  let hoja = libro.getSheetByName(CONFIG_BENCHMARK.HOJA_DMART);

  if (!hoja) {{
    hoja = libro.insertSheet(CONFIG_BENCHMARK.HOJA_DMART, 0);
  }}

  hoja.clear();

  const encabezados = [
    "EAN",
    "SKU_DMart",
    "Producto",
    "Marca",
    "Animal",
    "Categoría",
    "Peso_Kg",
    "Precio_DMart",
    "Precio_Regular",
    "Unidades_Vendidas_Total"
  ];

  hoja.getRange(1, 1, 1, encabezados.length).setValues([encabezados])
    .setBackground(CONFIG_BENCHMARK.COLOR_PEYA_HEADER)
    .setFontColor("#FFFFFF")
    .setFontWeight("bold")
    .setHorizontalAlignment("center")
    .setVerticalAlignment("middle");
  hoja.setRowHeight(1, 32);

  if (CATALOGO_DMART_BQ.length > 0) {{
    hoja.getRange(2, 1, CATALOGO_DMART_BQ.length, encabezados.length).setValues(CATALOGO_DMART_BQ);

    hoja.getRange(2, 1, CATALOGO_DMART_BQ.length, 1).setNumberFormat("@");         // EAN
    hoja.getRange(2, 7, CATALOGO_DMART_BQ.length, 1).setNumberFormat("0.00");      // Peso
    hoja.getRange(2, 8, CATALOGO_DMART_BQ.length, 2).setNumberFormat('"$"#,##0');  // Precios
    hoja.getRange(2, 10, CATALOGO_DMART_BQ.length, 1).setNumberFormat("#,##0");    // Unidades

    hoja.setColumnWidth(1, 140); // EAN
    hoja.setColumnWidth(2, 110); // SKU
    hoja.setColumnWidth(3, 340); // Producto
    hoja.setColumnWidth(4, 130); // Marca
    hoja.setColumnWidth(5, 90);  // Animal
    hoja.setColumnWidth(6, 110); // Categoría
    hoja.setColumnWidth(7, 90);  // Peso
    hoja.setColumnWidth(8, 120); // Precio
    hoja.setColumnWidth(9, 120); // Regular
    hoja.setColumnWidth(10, 140); // Unidades
    hoja.setFrozenRows(1);
  }}

  Logger.log(`[Auto] Cargados ${{CATALOGO_DMART_BQ.length}} productos en 'DMart'. Ejecutando cruce...`);
  ejecutarBenchmarkDMart();
}}
"""

script_final = script_clean + "\n" + addon_code
script_path.write_text(script_final, encoding="utf-8")
print(f"✅ Script actualizado con éxito con los {len(filas_js)} SKUs embebidos!")

# 🛒 Benchmark 360°: D-Mart Quick Commerce vs. SuperZoo

Sistema integral en **Google Sheets, Apps Script & Python** para auditar la competitividad de precios y surtido de **D-Mart Mascotas (512 SKUs)** frente a la totalidad del catálogo de **SuperZoo.cl (547 SKUs)**.

---

## 🎯 Dos Perspectivas Comerciales en el Mismo Reporte

### 1. Vista Base SuperZoo (`Benchmark_Base_SuperZoo`)
* **Cada fila es un producto de SuperZoo (547 productos).**
* Permite al equipo comercial ver:
  * **Cobertura de catálogo:** Qué % del catálogo del competidor está disponible en D-Mart (actualmente 6.8% en comida/arena).
  * **Competitividad en los compartidos:** D-Mart es **94.6% más barato** en los productos que ambos venden (Price Index = 79.9).
  * **Oportunidades de Surtido (Gap de Catálogo):** Las **510 referencias** que SuperZoo vende activamente pero que D-Mart aún no ofrece, permitiendo priorizar nuevas altas de catálogo.

### 2. Vista Base D-Mart (`Benchmark_Base_DMart`)
* **Cada fila es un producto de D-Mart (512 productos históricos de BigQuery).**
* Permite auditar el 100% del surtido propio contra SuperZoo ordenado por ventas.

---

## ⚡ Activación en Google Sheets

1. En tu hoja de cálculo, abre: **Extensiones** > **Apps Script**.
2. Pega el código de:
   📂 **`dmart_benchmark/Benchmark_DMart_vs_SuperZoo.js`**
3. Guarda (`Ctrl + S`) y recarga la hoja.
4. En el menú superior **`🛒 Benchmark D-Mart`**, dispones de:
   * **`🚀 Generar Matriz Base SuperZoo (547 SKUs)`**: Crea la auditoría tomando SuperZoo como base.
   * **`📊 Generar Matriz Base D-Mart (512 SKUs)`**: Crea la auditoría tomando D-Mart como base.
   * **`⚡ Cargar Catálogo DMart BigQuery (1 Clic)`**: Inicializa los 512 SKUs de D-Mart.

---

## 📊 Archivo Excel Generado
También tienes el archivo local consolidado y listo para compartir:
📂 **`Benchmark_DMart_vs_SuperZoo.xlsx`**
* Hoja 1: `Benchmark_Base_SuperZoo` (547 SKUs auditados con semáforo y KPIs).
* Hoja 2: `Catalogo_SuperZoo` (Catálogo completo de SuperZoo con GTINs y enlaces).
* Hoja 3: `Catalogo_DMart` (Catálogo completo de 512 SKUs de D-Mart con unidades y precios).

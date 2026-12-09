# 🐾 Auditoría Multitienda de Alimentos y Arenas de Mascotas en Google Apps Script

Este sistema ejecuta en la nube de Google el monitoreo semanal de precios y catálogo de los **4 mayores competidores de alimentos y arenas en Chile**, actualizando automáticamente la hoja de cálculo **`alimentos_arenas_competencia`**.

---

## 🎯 Alcance Estricto de Productos
El motor filtra y audita **exclusivamente**:
1. **🐶 Comida de Perros:** Seco, Húmedo y Medicado / Prescripción.
2. **🐱 Comida de Gatos:** Seco, Húmedo y Medicado / Prescripción.
3. **✨ Arenas Sanitarias:** Bentonita / Aglomerante, Cristales de Sílice y Ecológicas / Biodegradables.

*(Regla estricta: se descartan automáticamente snacks, premios, areneros plásticos, palas, rascadores, juguetes, cosmética/higiene y antiparasitarios como Bravecto o Simparica).*

---

## 🏪 Tiendas Integradas y Pestañas en la Planilla

| Tienda | Pestaña en Google Sheets | Plataforma / Endpoint | Tiempo Aprox. |
| :--- | :--- | :--- | :---: |
| **SuperZoo** | `SuperZoo` | API Demandware (`Search-UpdateGrid`) | ~40 seg |
| **Best for Pets** | `BestForPets` | PrestaShop (`/tienda/ver-todas-las-marcas...`) | ~40 seg |
| **Petco Chile** | `Petco` | SAP Commerce Hybris (`/c/01-01-00`, `/c/02-01-00`, `/c/02-03-07`) | ~35 seg |
| **Jumbo Cencosud** | `Jumbo` | VTEX Public Catalog API (`jumbocl.vtexcommercestable...`) | ~25 seg |

---

## 📊 Actualización Automática de Resumen Ejecutivo
Cada vez que se ejecuta el trigger (o cualquiera de las tiendas de forma individual), el módulo **`ResumenEjecutivo.js`** se ejecuta automáticamente y recalcula en vivo:
1. **Tarjetas KPI Principales:**
   - Total Catálogo Activo consolidado.
   - Productos en Oferta (% penetración de ofertas).
   - Descuento Promedio de las ofertas.
   - Total de Marcas Monitoreadas.
2. **Tabla 1: Participación y Competitividad por Tienda:**
   - SKUs activos, cuota de catálogo, promociones, precio promedio por kilo y productos excluidos para SuperZoo, Best for Pets, Petco, Jumbo, Dr. Pet y Mercado Libre.
3. **Tabla 2: Desglose por Especie y Categoría:**
   - Conteo de Comida Perros, Comida Gatos y Arenas Sanitarias con % de participación.
4. **Tabla 3: Top 10 Marcas Estratégicas:**
   - Ranking por número de SKUs, cobertura y precio $/kg cruzado por tienda.
5. **Conclusiones y Hallazgos:**
   - Resumen ejecutivo automático con la fecha de la última actualización.

---

## 🚀 Menú en Google Sheets (`🐾 Competencia Mascotas`)

Al abrir la planilla verás las opciones:
- `🚀 Ejecutar TODAS las tiendas` *(Corre SuperZoo, Best for Pets, Petco y Jumbo + actualiza Resumen Ejecutivo)*
- `📊 Actualizar Resumen Ejecutivo Ahora` *(Recalcula el dashboard con los datos actuales)*
- `🛒 Cruzar DMart vs SuperZoo (Benchmark)` *(Ejecuta el cruce de catálogo y genera el reporte de brechas de precio)*
- `📋 Inicializar Plantilla Catálogo DMart` *(Crea o reinicia la pestaña `DMart` con cabeceras estándar y ejemplos)*
- `🐶 SuperZoo (Solo)`
- `🐱 Best for Pets (Solo)`
- `🐩 Petco Chile (Solo)`
- `🛒 Jumbo Mascotas (Solo)`
- `⏰ Activar Trigger Semanal (Lunes 04:00)`
- `🛑 Desactivar Trigger Automático`
- `ℹ️ Estado de Automatización`

---

## 🛒 Módulo de Benchmarking: D-Mart Quick Commerce vs. SuperZoo (`CruceDMart.js`)

Este módulo permite cruzar directamente el catálogo de **PedidosYa Market / D-Mart** contra los datos de **SuperZoo**:

1. **Pestaña `DMart` (Origen):**
   - El equipo comercial pega las columnas: `EAN`, `SKU_DMart`, `Producto`, `Marca`, `Animal`, `Categoría`, `Peso_Kg`, `Precio_DMart`, `Precio_Regular`, `Stock_Disponible`.
   - Se puede generar con un clic en `📋 Inicializar Plantilla Catálogo DMart`.
2. **Motor de Cruce Inteligente (`cruzarDMartConSuperZoo`):**
   - **Nivel 1 (Exacto):** Match 1:1 por código de barras `EAN` / `GTIN`.
   - **Nivel 2 (Fuzzy / Atributos):** Para productos sin EAN, cruza por `Marca` + `Peso (Kg)` + Similitud de tokens en el título (Jaccard).
3. **Pestaña `Cruce_DMart_vs_SuperZoo` (Dashboard de Salida):**
   - **Tarjetas KPI:** Cobertura de cruce, % productos más baratos en D-Mart (🟢), % productos más caros (🔴) y **Price Index promedio ponderado**.
   - **Matriz de Brechas:** Precio D-Mart vs Precio SuperZoo, Diferencia ($), Gap (%), Price Index, Promoción activa en SuperZoo (ej. 2da unidad al 30%) y enlace directo al producto en el competidor.


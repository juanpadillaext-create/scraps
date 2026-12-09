# 🐶🐱 SuperZoo - Módulo de Scraping y Datos

## 📁 Estructura de esta carpeta:
- `scraper.py`: Descarga y clasifica los productos de SuperZoo. Lo usa `agente_actualizador.py`.
- `paginas/`: Archivos `.html` que se leen en modo sin conexión. El escaneo en vivo los guarda como `<categoria>_pag_NN.html`.
  - Un archivo cuyo nombre contenga `arena` se trata como página de arenas; el resto, como comida.
- `datos/`: Actualmente sin uso. El histórico semanal está en `../datos_historico_semanal.json`.
- `scraper_puppeteer.js`: Script alternativo en JavaScript; el agente no lo usa.

## ▶️ Uso (desde la carpeta raíz del proyecto):
- `python superzoo/scraper.py --offline`: procesa los archivos de `paginas/`.
- `python superzoo/scraper.py`: prueba en vivo con 2 páginas por categoría.

El agente combina las páginas de `paginas/` con el CSV más reciente de `salida_superzoo/` (generado por `superzoo_scraper.py`). El escaneo en vivo solo se hace con `python agente_actualizador.py --live`.

## 🎯 Categorías objetivo:
1. **Comida de Perros:** Alimento seco, húmedo y medicado.
2. **Comida de Gatos:** Alimento seco, húmedo y medicado.
3. **Arenas Sanitarias:** Bentonita, sílice y biodegradables.

*(El scraper descarta snacks, areneros plásticos, palas, rascadores, antiparasitarios y accesorios).*

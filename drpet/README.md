# 🩺🐱🐶 Dr. Pet - Módulo de Scraping y Datos

## 📁 Estructura de esta carpeta:
- `scraper.py`: Descarga y clasifica los productos de Dr. Pet. Lo usa `agente_actualizador.py`.
- `paginas/`: Archivos `.html` que se leen en modo sin conexión. Guarda aquí las páginas descargadas (Ctrl+S).
  - Un archivo cuyo nombre contenga `arena` se trata como página de arenas; el resto, como comida.
- `datos/`: El scraper no lee esta carpeta. El histórico semanal está en `../datos_historico_semanal.json`.

## ▶️ Uso (desde la carpeta raíz del proyecto):
- `python drpet/scraper.py --offline`: procesa los archivos de `paginas/`.
- `python drpet/scraper.py`: escaneo en vivo.

El agente usa las páginas guardadas por defecto; solo escanea en vivo con `python agente_actualizador.py --live`.

## 🎯 Categorías objetivo:
1. **Comida de Perros:** Alimento seco, húmedo y medicado.
2. **Comida de Gatos:** Alimento seco, húmedo y medicado.
3. **Arenas Sanitarias:** Bentonita, sílice y biodegradables.

*(El scraper descarta antiparasitarios, collares, areneros, transportadores, shampoo y otros accesorios. El agente excluye además los snacks y los deja en la hoja `Excluidos`).*

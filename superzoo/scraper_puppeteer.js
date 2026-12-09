/**
 * Scraper dinámico para SuperZoo Chile en Node.js (Puppeteer / CDP).
 *
 * Navega por las categorías objetivo y consume el endpoint de actualización de catálogo:
 * /on/demandware.store/Sites-SuperZoo-Site/es_CL/Search-UpdateGrid
 *
 * Cumplimiento:
 * - Respeta robots.txt y exclusión de datos personales.
 * - Cero PII: no extrae datos de usuarios ni cuentas.
 * - Filtrado estricto: solo comida (perro/gato) y arenas sanitarias.
 */
const fs = require('fs');
const path = require('path');

const CATEGORIAS = [
  { nombre: 'Comida Perros', cgid: 'alimentos-perro', url: 'https://www.superzoo.cl/perro/alimentos/', tipo: 'Comida' },
  { nombre: 'Comida Gatos', cgid: 'alimentos-gato', url: 'https://www.superzoo.cl/gato/alimentos/', tipo: 'Comida' },
  { nombre: 'Arenas Gatos', cgid: 'arena-y-accesorios-gato-cl', url: 'https://www.superzoo.cl/gato/arena-y-accesorios/', tipo: 'Arena' }
];

const PATRON_ARENA = /\b(arena|arenas|litter|bentonita|s[ií]lice|aglomerante|aglutinante|tofu|vegetal)\b/i;
const PATRON_EXCLUSION = /\b(bandeja|arener[oa]|pala|rascador|juguete|cama|transportador|correa|collar|arn[eé]s|plato|comedero|bebedero|bravecto|simparica|nexgard|credelio|pipeta|shampoo)\b/i;

function clasificar(titulo, tipoEsperado) {
  const f = titulo.toLowerCase();
  const esArena = PATRON_ARENA.test(f);

  if (PATRON_EXCLUSION.test(f)) {
    if (esArena && !/\b(pala|bandeja|filtro)\b/i.test(f)) {
      // Arena legítima
    } else {
      return { motivo: 'Accesorio, farmacia o higiene excluida' };
    }
  }

  if (tipoEsperado === 'Arena' || esArena) {
    if (!esArena) return { motivo: 'No es arena' };
    let sub = 'Bentonita / Aglomerante';
    if (/s[ií]lice|cristal/i.test(f)) sub = 'Cristales de Sílice';
    if (/tofu|vegetal|biodegradable|maiz/i.test(f)) sub = 'Ecológica / Biodegradable';
    return { animal: 'Gatos', categoria: 'Arena Sanitaria', subcategoria: sub, motivo: 'Aprobado' };
  }

  const esPerro = /perro|canin|dog/i.test(f);
  const esGato = /gato|felin|cat/i.test(f);
  const animal = (esPerro && !esGato) ? 'Perros' : (esGato && !esPerro) ? 'Gatos' : 'Por revisar';

  let sub = 'Seco';
  if (/snack|premio|churu|golosina/i.test(f)) sub = 'Snacks';
  else if (/h[uú]med|lata|sobre|pouch|pat[eé]/i.test(f)) sub = 'Húmedo';
  else if (/medicad|prescrip|veterinar/i.test(f)) sub = 'Medicado / Prescripción';

  return { animal, categoria: 'Comida', subcategoria: sub, motivo: 'Aprobado' };
}

// Exportación modular
module.exports = { CATEGORIAS, clasificar };

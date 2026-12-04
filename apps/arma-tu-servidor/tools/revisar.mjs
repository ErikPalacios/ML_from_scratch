// Revisión automática de los hechos y de los textos (fase 8A, la revisión final de hechos). Barata: sin red.
// La usa tools/build.mjs; cada función devuelve una lista de errores (vacía si todo está bien).
//
// revisarHechos: cada lista «hechos» (equipos, simuladores, casos.json) tiene que traer id, valor y una fuente https
// (o decir en su «dato» o su «nota» que es un estimado, un supuesto o una cuenta); los ids no se repiten dentro de un archivo; el archivo dice cuándo se revisó («revisado»: AAAA-MM-DD…); y el
// mismo hecho (mismo id y misma fuente) no dice dos valores distintos en dos archivos (un hecho copiado que se
// corrigió en un lado y no en el otro).
//
// numerosAMano: ningún número escrito a mano en los textos. Busca cantidades con unidad (W, A, V, GB, s, %, US$…)
// fuera de un {marcador}, de `código` y de \( \). Las que son nombres y no datos (el riel de 12 V, la instalación de
// 127 o 220 V, la «regla del 80 %», una tarjeta «de 12 GB» en su nombre) están en ETIQUETAS, cada una con su porqué.

const FECHA = /^\d{4}-\d{2}-\d{2}/;

export function revisarHechos({ equipos, simuladores, casos }) {
  const errores = [];
  const listas = [
    ...Object.entries(equipos).map(([id, e]) => [`content/equipos/${id}.json`, e]),
    ...simuladores.filter((s) => (s.hechos || []).length).map((s) => [`content/simuladores/${s.id}.json`, s]),
    ['content/casos.json', casos],
  ];
  const vistos = {};   // id → [archivo, fuente, valor]
  for (const [archivo, obj] of listas) {
    const hechos = obj.hechos || [];
    if (!hechos.length) continue;
    if (!FECHA.test(String(obj.revisado || ''))) errores.push(`${archivo}: falta «revisado» (AAAA-MM-DD) con la fecha de la última revisión de sus hechos`);
    const ids = new Set();
    for (const h of hechos) {
      const donde = `${archivo} → ${h.id || '(sin id)'}`;
      if (!h.id) { errores.push(`${donde}: el hecho no tiene id`); continue; }
      if (ids.has(h.id)) errores.push(`${donde}: id repetido en el mismo archivo`);
      ids.add(h.id);
      if (h.valor === undefined || h.valor === null || h.valor === '') errores.push(`${donde}: sin valor`);
      // sin fuente, solo un estimado o una cuenta que lo diga en su «dato» o su «nota»
      if (h.fuente === undefined) { if (!/estimad|supuesto|no es una pieza|\d\s*[×÷=]/i.test(`${h.dato || ''} ${h.nota || ''}`)) errores.push(`${donde}: sin fuente y sin decir que es un estimado o una cuenta`); }
      else if (typeof h.fuente !== 'string' || !/^https:\/\/[^\s]+$/.test(h.fuente)) errores.push(`${donde}: la fuente tiene que ser una URL https: «${h.fuente}»`);
      if (h.revisado && !FECHA.test(String(h.revisado))) errores.push(`${donde}: «revisado» tiene que ser AAAA-MM-DD`);
      const valor = JSON.stringify([h.valor, h.unidad || '']);
      const antes = vistos[h.id];
      if (antes && antes[1] === h.fuente && antes[2] !== valor) errores.push(`${donde}: el mismo hecho (misma fuente) dice otra cosa en ${antes[0]}: ${antes[2]} contra ${valor}`);
      if (!antes) vistos[h.id] = [archivo, h.fuente, valor];
    }
  }
  return errores;
}

const UNIDAD = String.raw`(?:%|°C|kW|W|kVA|VA|A|V|Hz|GB\/s|GB|MB|TB|GiB|tokens?\/s|tok\/s|tokens|s|ms|min|h|horas|minutos|segundos|toneladas|mm|cm|kg|TFLOPS|TOPS|conversaciones|preguntas|personas|usuarios)`;
const CANTIDAD = new RegExp(String.raw`US\$\s?\d[\d,.]*|(?<![\w.,])\d[\d,.]*(?:\s?[–-]\s?\d[\d,.]*)?\s?${UNIDAD}(?![\wáéíóúñ])`, 'g');

// Nombres, no datos: el texto exacto que se permite y por qué.
export const ETIQUETAS = {
  '127 V': 'el nombre de la instalación de contactos comunes en México (la otra es la de 220 V); el voltaje medido sale de los hechos de la NOM',
  '220 V': 'el nombre de la instalación de dos fases en México',
  '12 V': 'el nombre del riel de la fuente ATX (y del conector 12V-2x6)',
  '12V': 'el nombre del conector 12V-2x6 y del riel en las etiquetas de los cables',
  '5 V': 'el nombre del riel de 5 V (y 5 V de reserva) del conector ATX',
  '3.3 V': 'el nombre del riel de 3.3 V del conector ATX',
  '19 V': 'el nombre de la entrada de la Jetson («la fuente de 19 V»), que NVIDIA llama así',
  '80 %': 'el nombre de la «regla del 80 %» (la cifra de la regla está en sus hechos: wp206_regla y la NOM)',
  '12 GB': 'el nombre de la tarjeta: «RTX 3060 12 GB» (hay otra de 8 GB)',
  '64 GB': 'el nombre del módulo: «Jetson AGX Orin 64 GB»',
  '16GB': 'el nombre del módulo: «Jetson Orin NX 16GB»',
  '128 GB': 'el nombre del equipo en su lista (Mac Studio / DGX Spark de 128 GB)',
  '256 GB': 'el nombre del equipo en su lista (Mac Studio M5 Ultra de 256 GB)',
};

// Llaves que no son afirmaciones de la app: la respuesta que «escribe» el modelo en la pantalla es un ejemplo inventado
// (el contrato, la cláusula, el 3 % de la pena), y los nombres de los breakers son su modelo (QO115 = 15 A).
export const LLAVES_EXENTAS = [/\.pantalla\.respuesta/, /\.curva\.nombres\./];

export function numerosAMano(textos, etiquetas = ETIQUETAS) {
  const errores = [];
  (function walk(o, p) {
    if (typeof o === 'string') {
      if (LLAVES_EXENTAS.some((r) => r.test(p))) return;
      const s = o.replace(/\{[a-z0-9_]+\}/g, '⟨⟩').replace(/`[^`]*`/g, '').replace(/\]\([^)]*\)/g, ']').replace(/\\\([^]*?\\\)/g, '');
      for (const m of s.match(CANTIDAD) || []) if (!(m.trim() in etiquetas)) errores.push(`textos ${p}: número escrito a mano «${m.trim()}» (va en un {marcador} con su fuente)`);
    } else if (Array.isArray(o)) o.forEach((x, i) => walk(x, `${p}[${i}]`));
    else if (o && typeof o === 'object') for (const k in o) walk(o[k], p ? `${p}.${k}` : k);
  })(textos, '');
  return errores;
}

#!/usr/bin/env node
// El inglés (fase 8B): en.json tiene que decir lo mismo que es.json, con las mismas piezas. Barato: sin red.
// La usa tools/build.mjs (falla si algo no cuadra) y sirve sola para revisar una traducción parcial:
//   node tools/idiomas.mjs                         revisa content/textos/en.json y en-datos.json
//   node tools/idiomas.mjs --parte <archivo.json>  revisa una parte (un traductor): { textos, hechos, glosario }
//   node tools/idiomas.mjs --pendientes <archivo>  lista lo que necesita inglés de un archivo de hechos
//                                                   (equipos/torre, simuladores/el-cuarto, casos, datos/clinica…)
//
// Qué se revisa, llave por llave:
//   - las mismas llaves, los mismos tipos y las listas del mismo largo;
//   - los mismos {marcadores} (los mismos, las mismas veces: los llena el build o app.js en vivo); el inglés puede
//     sumar {us_…}: los hechos de EE. UU. (120 V, NEC…), con su fuente, en content/equipos/enchufalo.json;
//   - los mismos términos del glosario [[id|…]] (el id no se traduce; el texto sí);
//   - los mismos enlaces ](url) (el build les pone /en/ a los de la app);
//   - ningún número escrito a mano (numerosAMano, con las ETIQUETAS en inglés: 120 V, 208–240 V…);
//   - el `código` igual (aviso, no error: un comando no se traduce).
// Todo lo que no está en en.json va en en-datos.json. Los hechos (su sección «hechos»): por archivo, { id: { valor?, unidad? }, "pieza:id": { real } }. Solo los que se ven
// (su {id} o {id_v} sale en los textos; en las fichas de los casos, {f_id}) y tienen palabras en español; el inglés
// trae los mismos números que el español. El glosario (su sección «glosario»): { id: { termino, corto } } por cada [[id]]
// que usan los textos (las definiciones de IA Privada están en español). Y «flujos» (las cajas del diagrama) y «tanda»
// (las filas de la tabla del p95), que revisa el build al usarlas.
import { readFileSync, existsSync, readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { numerosAMano, ETIQUETAS_EN } from './revisar.mjs';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const leerJson = (...p) => JSON.parse(readFileSync(join(ROOT, ...p), 'utf8'));

// ¿Tiene palabras en español? (acentos, ñ, ¿¡ o una palabra corta que en inglés no se usa)
const PALABRAS_ES = /(?<![\p{L}\d_-])(de|del|la|las|el|los|con|sin|por|para|y|o|en|un|una|unos|cada|más|menos|que|hasta|al|entre|sobre|desde|como|según|cuando|pero|también|tiene|son|está|hay|lo|su|sus|es)(?![\p{L}\d_-])/iu;
export const pareceEs = (s) => typeof s === 'string' && (/[áéíóúñ¿¡]/i.test(s) || PALABRAS_ES.test(s.replace(/\{[a-z0-9_]+\}/g, '').replace(/https?:\/\/\S+/g, '')));

const todos = (s, re) => [...String(s).matchAll(re)].map((m) => m[1]).sort();
const MARCADOR = /\{([a-z0-9_]+)\}/g;
const GLOSARIO = /\[\[([a-z0-9-]+)(?:\|[^\]]*)?\]\]/g;
const ENLACE = /\]\(([^)\s]+)\)/g;
const CODIGO = /`([^`]+)`/g;
const igual = (a, b) => a.length === b.length && a.every((x, i) => x === b[i]);
const numeros = (s) => (String(s).replace(/(\d),(?=\d{3})/g, '$1').match(/\d+(?:\.\d+)?/g) || []).sort();

// Compara un árbol en español con su traducción. Devuelve { errores, avisos }.
export function compararTextos(es, en, base = '') {
  const errores = [], avisos = [];
  (function walk(a, b, p) {
    if (typeof a === 'string') {
      if (typeof b !== 'string') { errores.push(`${p}: falta (o no es texto)`); return; }
      if (a.trim() && !b.trim()) { errores.push(`${p}: vacío`); return; }
      // (el inglés puede sumar marcadores us_…: los hechos de EE. UU., con su fuente, que solo dice la versión en inglés)
      const [ma, mb] = [todos(a, MARCADOR), todos(b, MARCADOR).filter((k) => !k.startsWith('us_'))];
      if (!igual(ma, mb)) errores.push(`${p}: marcadores distintos: es {${ma.join('} {')}} · en {${mb.join('} {')}}`);
      const [pa, pb] = [todos(a, /(%[a-z_]+)/g), todos(b, /(%[a-z_]+)/g)];
      if (!igual(pa, pb)) errores.push(`${p}: los %marcadores no cuadran: es ${pa.join(' ')} · en ${pb.join(' ')}`);
      const [ga, gb] = [[...new Set(todos(a, GLOSARIO))], [...new Set(todos(b, GLOSARIO))]];
      if (!igual(ga, gb)) errores.push(`${p}: glosario distinto: es [[${ga.join(']] [[')}]] · en [[${gb.join(']] [[')}]]`);
      const [ea, eb] = [todos(a, ENLACE), todos(b, ENLACE)];
      if (!igual(ea, eb)) errores.push(`${p}: enlaces distintos: es ${ea.join(' ')} · en ${eb.join(' ')}`);
      const [ca, cb] = [todos(a, CODIGO), todos(b, CODIGO)];
      if (!igual(ca, cb)) avisos.push(`${p}: \`código\` distinto: es ${ca.map((x) => '`' + x + '`').join(' ')} · en ${cb.map((x) => '`' + x + '`').join(' ')}`);
      if (/\*\*/.test(a) !== /\*\*/.test(b)) avisos.push(`${p}: las **negritas** no cuadran`);
      return;
    }
    if (typeof a !== 'object' || a === null) { if (a !== b) errores.push(`${p}: valor no textual distinto (${JSON.stringify(a)} · ${JSON.stringify(b)})`); return; }
    if (Array.isArray(a)) {
      if (!Array.isArray(b)) { errores.push(`${p}: tendría que ser una lista`); return; }
      if (a.length !== b.length) errores.push(`${p}: la lista tiene ${b.length} y en español ${a.length}`);
      a.forEach((x, i) => walk(x, b[i], `${p}[${i}]`));
      return;
    }
    if (!b || typeof b !== 'object' || Array.isArray(b)) { errores.push(`${p}: falta (o no es un objeto)`); return; }
    for (const k of Object.keys(a)) walk(a[k], b[k], p ? `${p}.${k}` : k);
    for (const k of Object.keys(b)) if (!(k in a)) errores.push(`${p ? `${p}.` : ''}${k}: sobra (no está en español)`);
  })(es, en, base);
  errores.push(...numerosAMano(en, ETIQUETAS_EN, 'en').map((e) => (base ? e.replace(/^textos /, `textos ${base}.`) : e)));
  return { errores, avisos };
}

// Los archivos de hechos, con su nombre corto: equipos/<id>, simuladores/<id>, casos, datos/<ficha>
export function archivosDeHechos() {
  const A = {};
  for (const f of readdirSync(join(ROOT, 'content', 'equipos')).filter((f) => f.endsWith('.json'))) A[`equipos/${f.replace(/\.json$/, '')}`] = leerJson('content', 'equipos', f);
  for (const f of readdirSync(join(ROOT, 'content', 'simuladores')).filter((f) => f.endsWith('.json'))) A[`simuladores/${f.replace(/\.json$/, '')}`] = leerJson('content', 'simuladores', f);
  A.casos = leerJson('content', 'casos.json');
  for (const c of ['despacho', ...A.casos.orden.map((c) => c.id)]) A[`datos/${c}`] = leerJson('content', 'datos', `${c}.json`);
  return A;
}

// Una unidad de una sola palabra en español («camas», «despachos») no tiene acentos ni palabras cortas: toda palabra de
// una unidad tiene que ser una unidad conocida o un nombre (con mayúscula o con números).
const UNIDADES_OK = new Set('w kw kva va a v hz gb mb tb gib mib kb gbps mbps gb/s mb/s tokens token tokens/s tok/s s ms min h mm cm m m² kg °c tflops tops pflops awg rpm cfm usd mxn us$ bits bit fps lanes'.split(' '));
const palabraSuelta = (u) => (String(u).match(/[\p{L}][\p{L}/²$]*/gu) || []).some((w) => /^[a-zñ]/.test(w) && w.length >= 3 && !UNIDADES_OK.has(w.toLowerCase()));

// Lo que necesita inglés en un archivo: hechos que se ven (su marcador sale en los textos) con palabras en español,
// y las piezas o cables con su «real» en español. → { id: { valor?, unidad? }, 'pieza:id': { real } }
// Los hechos que salen en la ficha de un panel («Córrele un modelo», «Tu compu», «Sírvele»): su «dato» es la etiqueta.
let FICHAS = null;
function enFichas() {
  if (FICHAS) return FICHAS;
  FICHAS = new Set();
  (function walk(o, k) {
    if (Array.isArray(o)) { if (k === 'ficha') o.forEach((x) => typeof x === 'string' && FICHAS.add(x)); else o.forEach((x) => walk(x, k)); }
    else if (o && typeof o === 'object') for (const kk in o) walk(o[kk], kk);
  })(Object.entries(archivosDeHechos()).filter(([n]) => !n.startsWith('datos/')).map(([, o]) => o), '');
  return FICHAS;
}

export function pendientes(nombre, obj, es) {
  const s = JSON.stringify(es), ficha = nombre.startsWith('datos/');
  const usados = new Set([...s.matchAll(MARCADOR)].map((m) => m[1]));
  // («Ármalo a mano»: «Antes de empezar» muestra el tiempo y el nombre de cada manual sin {marcador}; tools/mano.mjs)
  if (obj.mano) for (const id of [obj.mano.tiempo, ...(obj.mano.manuales || []).map((m) => m.hecho)]) usados.add(id);
  // (y la lista de piezas, fase 3: el modelo de una fila se ve sin {marcador}; content/compras/piezas.json)
  if (nombre.startsWith('equipos/') && existsSync(join(ROOT, 'content', 'compras', 'piezas.json'))) for (const r of leerJson('content', 'compras', 'piezas.json').filas) if (r.equipo === nombre.slice(8) && r.modelo) usados.add(r.modelo);
  const P = {};
  for (const h of obj.hechos || []) {
    const enFicha = !ficha && enFichas().has(h.id);
    const vista = ficha ? usados.has(`f_${h.id}`) || usados.has(`f_${h.id}_v`) : usados.has(h.id) || usados.has(`${h.id}_v`) || enFicha;
    if (!vista) continue;
    const q = {};
    if (enFicha && h.dato && /[a-záéíóúñ]{3,}/.test(h.dato)) q.dato = h.dato;   // (en una ficha, toda etiqueta con palabras)
    if (pareceEs(String(h.valor))) q.valor = String(h.valor);
    if (h.unidad && (pareceEs(h.unidad) || palabraSuelta(h.unidad))) q.unidad = h.unidad;
    if (Object.keys(q).length) P[h.id] = q;
  }
  const piezas = [...(obj.piezas || []), ...(obj.cables || []), ...((obj.extra || {}).piezas || []), ...((obj.extra || {}).cables || [])];
  for (const p of piezas) if (p.real && pareceEs(p.real)) P[`pieza:${p.id}`] = { real: p.real };
  return P;
}

// Revisa las traducciones de hechos de un archivo contra lo que necesita.
export function revisarHechosEn(nombre, pend, en = {}) {
  const errores = [];
  for (const [id, q] of Object.entries(pend)) {
    const t = en[id];
    if (!t) { errores.push(`hechos ${nombre} → ${id}: falta el inglés de ${Object.keys(q).join(' y ')} («${Object.values(q).join(' ')}»)`); continue; }
    for (const k of Object.keys(q)) {
      if (typeof t[k] !== 'string' || !t[k].trim()) { errores.push(`hechos ${nombre} → ${id}: falta «${k}»`); continue; }
      if (!igual(numeros(q[k]), numeros(t[k]))) errores.push(`hechos ${nombre} → ${id}.${k}: los números no cuadran: es «${q[k]}» · en «${t[k]}»`);
      if (!igual(todos(q[k], MARCADOR), todos(t[k], MARCADOR))) errores.push(`hechos ${nombre} → ${id}.${k}: marcadores distintos`);
    }
  }
  for (const id of Object.keys(en)) if (!pend[id]) errores.push(`hechos ${nombre} → ${id}: sobra (no se ve o no tiene español)`);
  return errores;
}

// (sin la «nota» de arriba, que explica la sintaxis con un [[id|texto]] de ejemplo)
export function glosarioUsado(es) { const { nota, ...resto } = es; return [...new Set(todos(JSON.stringify(resto), GLOSARIO))]; }

export function revisarGlosarioEn(ids, en = {}) {
  const errores = [];
  for (const id of ids) {
    const g = en[id];
    if (!g || !g.termino || !g.corto) errores.push(`glosario → ${id}: falta { termino, corto } en inglés`);
    else if (pareceEs(g.corto)) errores.push(`glosario → ${id}: la definición parece seguir en español`);
  }
  return errores;
}

// Todo junto: lo que corre el build.
export function revisarIngles() {
  const es = leerJson('content', 'textos', 'es.json');
  const pide = (f) => (existsSync(join(ROOT, 'content', 'textos', f)) ? leerJson('content', 'textos', f) : null);
  const en = pide('en.json'), enD = pide('en-datos.json') || {}, enH = enD.hechos || {}, enG = enD.glosario || {};
  if (!en) return { errores: ['content/textos/en.json no existe'], avisos: [] };
  const { errores, avisos } = compararTextos(es, en);
  for (const [nombre, obj] of Object.entries(archivosDeHechos())) errores.push(...revisarHechosEn(nombre, pendientes(nombre, obj, es), enH[nombre]));
  for (const k of Object.keys(enH)) if (!archivosDeHechos()[k]) errores.push(`en-datos.json: hechos «${k}» no es un archivo de hechos`);
  const ids = glosarioUsado(es);
  errores.push(...revisarGlosarioEn(ids, enG));
  for (const id of Object.keys(enG)) if (!ids.includes(id)) avisos.push(`en-datos.json: glosario «${id}» no lo usa ningún texto`);
  // el diagrama del flujo: cada caja con su nombre en inglés
  for (const f of readdirSync(join(ROOT, 'content', 'flujos')).filter((f) => f.endsWith('.json'))) {
    const id = f.replace(/\.json$/, '');
    for (const n of leerJson('content', 'flujos', f).nodes) { const e = ((enD.flujos || {})[id] || {})[n.id]; if (!e || !e.label || pareceEs(e.label) || pareceEs(e.sub || '')) errores.push(`en-datos.json: flujos.${id}.${n.id} falta o sigue en español`); }
  }
  return { errores, avisos };
}

// ---------------------------------------------------------------- línea de comandos
if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const args = process.argv.slice(2);
  const es = leerJson('content', 'textos', 'es.json');
  let errores = [], avisos = [];
  if (args[0] === '--pendientes') {
    const A = archivosDeHechos();
    for (const nombre of args.slice(1)) {
      if (!A[nombre]) { console.error(`✗ «${nombre}» no es un archivo de hechos (${Object.keys(A).join(', ')})`); process.exit(1); }
      console.log(JSON.stringify({ [nombre]: pendientes(nombre, A[nombre], es) }, null, 2));
    }
    process.exit(0);
  }
  if (args[0] === '--parte') {
    const parte = JSON.parse(readFileSync(args[1], 'utf8'));
    const A = archivosDeHechos();
    // textos: cada subárbol que trae la parte, contra el mismo de es.json (hasta dos niveles: simuladores.<id>)
    for (const [k, v] of Object.entries(parte.textos || {})) {
      if (!(k in es)) { errores.push(`textos.${k}: no existe en es.json`); continue; }
      if (k === 'simuladores') for (const [id, sub] of Object.entries(v)) {
        if (!es.simuladores[id]) { errores.push(`simuladores.${id}: no existe en es.json`); continue; }
        const r = compararTextos(es.simuladores[id], sub, `simuladores.${id}`); errores.push(...r.errores); avisos.push(...r.avisos);
      } else { const r = compararTextos(es[k], v, k); errores.push(...r.errores); avisos.push(...r.avisos); }
    }
    for (const [nombre, h] of Object.entries(parte.hechos || {})) {
      if (!A[nombre]) { errores.push(`hechos: «${nombre}» no es un archivo de hechos`); continue; }
      errores.push(...revisarHechosEn(nombre, pendientes(nombre, A[nombre], es), h));
    }
    if (parte.glosario) errores.push(...revisarGlosarioEn(Object.keys(parte.glosario), parte.glosario), ...Object.keys(parte.glosario).filter((id) => !glosarioUsado(es).includes(id)).map((id) => `glosario → ${id}: no lo usa ningún texto`));
  } else ({ errores, avisos } = revisarIngles());
  for (const a of avisos) console.log(`  aviso: ${a}`);
  if (errores.length) { console.error(errores.map((e) => `✗ ${e}`).join('\n')); console.error(`\n${errores.length} error(es)`); process.exit(1); }
  console.log(`✓ el inglés cuadra con el español${avisos.length ? ` (${avisos.length} aviso(s))` : ''}`);
}

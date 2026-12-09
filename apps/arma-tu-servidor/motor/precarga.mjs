// La precarga desde la calculadora «¿Qué servidor necesito?» (fase 6 del plan, docs/plan-calculadora-servidor.md §5).
// La calculadora manda tus números en la URL a los cuatro simuladores con motor continuo: «Córrele un modelo» de la
// Jetson (site/correr.js), «Tu compu» y «La memoria unificada» (site/caja.js), el taller de «La workstation»
// (site/taller.js) y «Sírvelo» del servidor del despacho (site/servir.js). Cada uno toma lo que tiene como opción,
// redondea a la opción más cercana lo que no, y devuelve la lista de lo que hizo para que la página lo diga («vienes de
// la calculadora: 137 personas…»). Sin DOM: lo usan las páginas y tools/prueba.mjs. Sin parámetros, nada cambia.
//
//   precargaX(D, q) → { est, dx, items, aplica }
//     est    lo que cambia del estado del simulador (lo mismo que elegir con los botones)
//     dx     lo que cambia de los números fijos del simulador que no tienen botón (el prompt del taller, la llegada del
//            despacho): no se guarda, vale solo para esta visita
//     items  [{ k, … }]: lo que la página dice, en orden. «k» con «_r» al final es algo que se redondeó (de → a)
//     aplica si llegó algo de la calculadora
// q es un URLSearchParams (o algo con has/get).

import { p95 as tanda } from './tanda.mjs';

// la opción más cercana; en empate, la más grande (del lado seguro)
export const cercano = (lista, x) => lista.reduce((a, b) => (Math.abs(b - x) < Math.abs(a - x) || (Math.abs(b - x) === Math.abs(a - x) && b > a) ? b : a));
// el contexto más chico donde cabe la conversación (si no cabe en ninguno, el más grande)
export const cabeEn = (lista, x) => { const s = [...lista].sort((a, b) => a - b); return s.find((c) => c >= x) ?? s[s.length - 1]; };

const numero = (q, k) => { if (!q.has(k)) return null; const v = Number(q.get(k)); return Number.isFinite(v) && v > 0 ? v : null; };
// un nombre que viene de la calculadora (lo que pediste, para decirlo): texto corto, la página lo escapa
const nombre = (q, k) => (q.has(k) ? String(q.get(k)).slice(0, 80) : null);
const fin = (est, dx, items) => ({ est, dx, items, aplica: items.length > 0 });

// el modelo y el formato: si el tuyo no está en el simulador (llega «de_modelo» o «de_formato» con el tuyo), va el más
// cercano que eligió la calculadora y se dice («tu modelo, X, no está en este simulador: va Y, el más cercano»)
function itemModelo(q, id) { const de = nombre(q, 'de_modelo'); return de ? { k: 'modelo_r', attr: 'modelo', id, de } : { k: 'modelo', attr: 'modelo', id }; }
// (de_formato_p: con uno de los 7 modelos medidos, la calculadora usó en ese equipo el formato de su preajuste)
function itemFormato(q, id) {
  const de = nombre(q, 'de_formato'), dp = nombre(q, 'de_formato_p');
  return de ? { k: 'formato_r', attr: 'formato', id, de } : dp ? { k: 'formato_p', attr: 'formato', id, de: dp } : { k: 'formato', attr: 'formato', id };
}

// el contexto: la conversación (prompt + respuesta) va en el contexto más chico de la lista donde cabe
function contexto(q, lista, est, items) {
  const n = numero(q, 'contexto');
  if (n === null) return;
  const a = cabeEn(lista, n);
  est.contexto = a;
  items.push(a === n ? { k: 'contexto', n: a } : { k: 'contexto_r', de: n, a });
}

// ---------------------------------------------------------------- la Jetson («Córrele un modelo»)
export function precargaJetson(D, q) {
  const est = {}, items = [];
  if (q.has('jetson') && D.jetsons[q.get('jetson')]) { est.jetson = q.get('jetson'); items.push({ k: 'equipo', attr: 'jetson', id: est.jetson }); }
  if (q.has('modelo') && D.modelos[q.get('modelo')] && D.modelos[q.get('modelo')].jetson) { est.modelo = q.get('modelo'); items.push(itemModelo(q, est.modelo)); }
  if (q.has('formato') && D.formatos[q.get('formato')]) { est.formato = q.get('formato'); items.push(itemFormato(q, est.formato)); }
  if (q.has('escritorio') && ['si', 'no'].includes(q.get('escritorio'))) { est.escritorio = q.get('escritorio') === 'si'; items.push({ k: 'escritorio', attr: 'escritorio', id: q.get('escritorio') }); }
  contexto(q, D.contextos, est, items);
  return fin(est, {}, items);
}

// ---------------------------------------------------------------- «Tu compu» y «La memoria unificada» (caja)
export function precargaCaja(D, q) {
  const est = {}, dx = {}, items = [], U = !!D.unificada;
  if (q.has('equipo') && D.equipos[q.get('equipo')]) {
    est.equipo = q.get('equipo');
    if (!U) est.fuente_w = D.equipos[est.equipo].sistema_w;        // la fuente que pide esa tarjeta (como al elegirla)
    items.push({ k: 'equipo', attr: 'equipo', id: est.equipo });
  }
  if (q.has('modelo') && D.modelos[q.get('modelo')]) {
    est.modelo = q.get('modelo');
    if (!U) est.capas = D.modelos[est.modelo].capas;                // todas las capas a la GPU, como la calculadora
    items.push(itemModelo(q, est.modelo));
  }
  if (q.has('formato') && D.formatos[q.get('formato')]) { est.formato = q.get('formato'); items.push(itemFormato(q, est.formato)); }
  if (!U && q.has('so') && ['windows', 'linux'].includes(q.get('so'))) { est.so = q.get('so'); est.np = 1; items.push({ k: 'so', attr: 'so', id: est.so }); }
  contexto(q, D.contextos, est, items);
  const p = numero(q, 'prompt');
  if (p !== null) { const a = cercano([D.prompts.corto, D.prompts.largo], p); est.prompt = a; items.push(a === p ? { k: 'prompt', n: a } : { k: 'prompt_r', de: p, a }); }
  const t = numero(q, 'ttft');
  if (t !== null) { dx.umbral_ttft = t; items.push({ k: 'ttft', n: t }); }
  return fin(est, dx, items);
}

// ---------------------------------------------------------------- «La workstation» (el taller)
export function precargaTaller(D, q) {
  const est = {}, dx = {}, items = [];
  if (q.has('tarjeta') && D.tarjetas[q.get('tarjeta')]) {
    est.tarjeta = q.get('tarjeta');
    const n = numero(q, 'gpus');
    est.gpus = n === null ? 1 : cercano([1, 2, 3], n);
    est.modo = q.get('modo') === 'tp' && est.gpus > 1 ? 'tp' : 'replicas';
    items.push({ k: 'tarjetas', attr: 'tarjeta', id: est.tarjeta, n: est.gpus, modo: est.modo });
  }
  if (q.has('modelo') && D.modelos[q.get('modelo')]) {
    est.modelo = q.get('modelo');
    // la calculadora manda el más cercano de los del taller y, si el tuyo era otro, su nombre
    items.push(itemModelo(q, est.modelo));
  }
  const c = numero(q, 'conversaciones');
  if (c !== null) { const a = cercano(D.conversaciones, c); est.conversaciones = a; items.push(a === c ? { k: 'conversaciones', n: a } : { k: 'conversaciones_r', de: c, a }); }
  if (q.has('circuito') && D.circuitos[q.get('circuito')]) { est.circuito = q.get('circuito'); items.push({ k: 'circuito', attr: 'circuito', id: est.circuito }); }
  // el prompt del taller no tiene botones: es un número, y el motor lo toma tal cual
  const p = numero(q, 'prompt');
  if (p !== null) { dx.prompt = Math.round(Math.min(p, 1e6)); items.push({ k: 'prompt', n: dx.prompt }); }
  return fin(est, dx, items);
}

// ---------------------------------------------------------------- «Sírvelo» (el servidor del despacho)
// Las opciones son las de la ficha del despacho (1, 3 o 4 L40S; 1 o 2 RTX PRO 6000 Server), en réplicas. Tu servidor de
// la calculadora va a la opción de la misma GPU con el número de tarjetas más cercano; si su GPU no está, a las de la
// primera GPU del simulador; si la calculadora partió el modelo (tensor parallel), aquí va en réplicas, y se dice.
// La llegada (preguntas por hora en la hora pico) no tiene botones: el motor la toma tal cual, y el p95 se recalcula
// con la tanda (motor/tanda.mjs) en la página. Tu modelo y tu largo de pregunta no cambian aquí (el motor corre el del
// despacho): si son otros, la lista lo dice.
export function opcionServir(D, gpu, gpus) {
  const vivas = Object.values(D.opciones).filter((o) => !o.descartada);
  const misma = vivas.filter((o) => o.gpu === gpu);
  const lista = misma.length ? misma : vivas.filter((o) => o.gpu === vivas[0].gpu);
  return lista.reduce((a, b) => {
    const da = Math.abs(a.copias - gpus), db = Math.abs(b.copias - gpus);
    return db < da || (db === da && b.copias > a.copias) ? b : a;
  }).id;
}
export function precargaServir(D, q) {
  const est = {}, dx = {}, items = [];
  if (q.has('gpu')) {
    const gpus = numero(q, 'gpus') || 1, n = numero(q, 'n') || 1;
    const id = opcionServir(D, q.get('gpu'), gpus);
    const o = D.opciones[id];
    est.opcion = id;
    const igual = o.gpu === q.get('gpu') && o.copias === gpus && n === 1;
    items.push(igual ? { k: 'opcion', attr: 'opcion', id } : { k: 'opcion_r', attr: 'opcion', id, de: nombre(q, 'de') || `${gpus} × ${q.get('gpu')}`, tp: n > 1 });
  }
  const h = numero(q, 'demanda');
  if (h !== null) {
    const a = Math.max(1, Math.round(h));
    dx.lam = a / 3600; dx.demanda_h = a;
    est.carga = 'pico';
    items.push({ k: 'demanda', n: a, personas: numero(q, 'personas') });
  }
  const t = numero(q, 'ttft'), v = numero(q, 'vel');
  if (t !== null) { dx.ttft_meta = t; items.push({ k: 'ttft', n: t }); }
  if (v !== null) { dx.vel_meta = v; items.push({ k: 'vel', n: v }); }
  // lo que el simulador no cambia: el modelo y el largo de la pregunta y de la respuesta
  const p = numero(q, 'entrada'), r = numero(q, 'salida'), m = nombre(q, 'de_modelo');
  const pd = p !== null && p !== D.prompt ? p : null, rd = r !== null && r !== D.respuesta ? r : null;
  if (pd !== null || rd !== null || m) items.push({ k: 'fijo', entrada: pd, salida: rd, modelo: m });
  return fin(est, dx, items);
}

// El p95 de una opción y un reparto con la llegada que haya en D (la tuya, si vino de la calculadora): la misma tanda y la
// misma semilla con que el build llenó D.p95 (tools/datos.mjs, datosServir), con todas las GPUs y con una caída.
// { p95: [todas, una caída], calor: [...] | null } (null: sin servicio, era la única GPU)
export function p95Servir(D, id, r) {
  const o = D.opciones[id], nombreR = D.repartos[r];
  const uno = (prefill, copias) => (copias > 0 ? tanda({ prefill, copias, reparto: nombreR, lam: D.lam, semilla: D.semilla }) : null);
  return { p95: [o.copias, o.copias - 1].map((c) => uno(o.tpre, c)), calor: o.tpre_calor ? [o.copias, o.copias - 1].map((c) => uno(o.tpre_calor, c)) : null };
}

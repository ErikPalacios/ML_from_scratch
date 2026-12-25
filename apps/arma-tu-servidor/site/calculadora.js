// «¿Qué servidor necesito?» en el navegador: lee las respuestas del formulario (o de la URL), corre el motor en un Web
// Worker con debounce y pinta el resultado con site/calculadora-vista.js (la misma vista que usó el build).
//   - Solo lo que cambiaste viaja en la URL (?tarea=rag&personas=150): ese es el enlace permanente; al abrirlo, las
//     respuestas se restauran y se recalcula.
//   - «Imprimir o guardar como PDF»: la impresión del navegador con document.title como nombre del archivo.
//   - Sin Worker (o si falla), el motor corre en la página.
import { vista, llenar, hoyLocal } from './calculadora-vista.js';

const D = JSON.parse(document.getElementById('calc-datos').textContent);
const tx = D.tx;
const form = document.getElementById('calc-form');
const res = document.getElementById('calc-res');
const estado = document.querySelector('[data-calc-estado]');
const BOOL = (v) => v === true || v === '1' || v === 'true';
document.documentElement.classList.add('con-js');

let T = null, titulo = document.title, tituloDoc = null, pedido = 0, timer = null, worker = null, enPagina = null;
const tablas = fetch(new URL('./calculadora/tablas.json', import.meta.url)).then((r) => r.json()).then((t) => (T = t));

// ---------------------------------------------------------------- el formulario
const tareaActiva = () => (form.querySelector('input[name="tarea"]:checked') || {}).value || 'chat';
const bloques = () => [form.querySelector(`.cq-tarea[data-tarea="${tareaActiva()}"]`), ...form.querySelectorAll('.cq-tarea ~ .cq-grid, .cq-tarea ~ .cq-mas')].filter(Boolean);
const campos = () => bloques().flatMap((b) => [...b.querySelectorAll('.cq')]);
const control = (cq) => cq.querySelector('input, select');
const valorDe = (el) => (el.type === 'checkbox' ? el.checked : el.type === 'number' ? (el.value.trim() === '' ? null : Number(el.value)) : el.value);
const tipicoDe = (el) => (el.type === 'checkbox' ? el.dataset.tipico === '1' : el.type === 'number' ? (el.dataset.tipico === '' ? null : Number(el.dataset.tipico)) : el.dataset.tipico);

// una pregunta con «si»: razona (casilla) o modo=noche (otra pregunta del mismo bloque)
function visibles() {
  const t = tareaActiva();
  for (const b of form.querySelectorAll('.cq-tarea')) b.hidden = b.dataset.tarea !== t;
  // una común cuyo típico cambia con la tarea (resumir documentos toma el modelo y la meta de la clínica): si seguía en
  // el típico de antes, pasa al nuevo; la línea «Típico: …» de esa tarea se muestra
  for (const el of form.querySelectorAll('[data-sobre]')) {
    const s = JSON.parse(el.dataset.sobre), nuevo = String(t in s ? s[t] : el.dataset.base);
    if (el.dataset.tipico !== nuevo) {
      const v = valorDe(el), antes = tipicoDe(el);
      el.dataset.tipico = nuevo;
      if (v === antes) { if (el.type === 'checkbox') el.checked = nuevo === '1'; else el.value = nuevo; }
    }
    for (const l of el.closest('.cq').querySelectorAll('.cq__t[data-tip]')) l.hidden = l.dataset.tip !== (t in s ? t : '*');
  }
  const lista = campos();
  const valor = (id) => { const cq = lista.find((c) => c.dataset.q === id); return cq ? valorDe(control(cq)) : undefined; };
  for (const cq of lista) {
    // una común que no aplica a la tarea (visión no tiene modelo de lenguaje ni TTFT)
    const no = (cq.dataset.no || '').split(' ').includes(t);
    const si = cq.dataset.si;
    if (!si) { cq.hidden = no; continue; }
    const [a, b] = si.split('=');
    cq.hidden = no || (b === undefined ? !valor(a) : valor(a) !== b);
  }
}

// las respuestas: la salida, la tarea y lo que se apartó del típico (lo demás lo completa el motor)
function leer() {
  const r = { salir: (form.querySelector('input[name="salir"]:checked') || {}).value, tarea: tareaActiva() };
  const tuyas = [];
  for (const cq of campos()) {
    if (cq.hidden) continue;
    const el = control(cq), v = valorDe(el), t = tipicoDe(el);
    if (v === null || Number.isNaN(v) || v === t) continue;
    if (typeof v === 'number' && v < 0) continue;
    r[cq.dataset.q] = v; tuyas.push(cq.dataset.q);
  }
  return { r, tuyas };
}

function aUrl(r) {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(r)) {
    if ((k === 'salir' && v === 'no') || (k === 'tarea' && v === 'chat')) continue;   // los típicos no viajan
    p.set(k, typeof v === 'boolean' ? (v ? '1' : '0') : String(v));
  }
  const q = p.toString();
  return `${location.pathname}${q ? `?${q}` : ''}`;
}

// la otra puerta: «Ya tengo un modelo» lleva lo que se comparte (y el modelo, si está en el catálogo de «Corre tu modelo»;
// con un chat o un buscador, la carga como personas)
const COMPARTIDAS = ['salir', 'caida', 'lugar', 'tu_compu', 'presupuesto_usd', 'razona', 'tokens_razon', 'ttft_meta', 'vel_meta', 'programa_gb', 'entrada', 'salida'];
function puertaModelo(r) {
  const p = new URLSearchParams();
  const sel = form.querySelector('select[name="modelo"]'), cq = sel && sel.closest('.cq');
  const id = sel && !(cq && cq.hidden) ? sel.value : null;
  if (id && T && T.tu_modelo.modelos.some((m) => m.id === id)) p.set('modelo', id);
  for (const k of COMPARTIDAS) if (r[k] !== undefined && !(k === 'salir' && r[k] === 'no')) p.set(k, typeof r[k] === 'boolean' ? (r[k] ? '1' : '0') : String(r[k]));
  if (['chat', 'rag'].includes(r.tarea || 'chat')) { p.set('conocer', 'personas'); for (const k of ['personas', 'preguntas_dia', 'horas', 'pico']) if (r[k] !== undefined) p.set(k, String(r[k])); }
  const q = p.toString();
  for (const a of document.querySelectorAll('a[data-puerta-modelo]')) a.href = `${D.pre}/calculadora/tu-modelo/${q ? `?${q}` : ''}`;
}

// de la URL al formulario (el enlace permanente)
function deUrl() {
  const p = new URLSearchParams(location.search);
  if (![...p.keys()].length) return;
  const pon = (name, v) => { const el = form.querySelector(`input[name="${name}"][value="${CSS.escape(v)}"]:not(:disabled)`); if (el) el.checked = true; };
  if (p.has('salir')) pon('salir', p.get('salir'));
  if (p.has('tarea')) pon('tarea', p.get('tarea'));
  visibles();
  for (const cq of campos()) {
    const id = cq.dataset.q;
    if (!p.has(id)) continue;
    const el = control(cq), v = p.get(id);
    if (el.type === 'checkbox') el.checked = BOOL(v);
    else if (el.tagName === 'SELECT') { if ([...el.options].some((o) => o.value === v)) el.value = v; }
    else if (Number.isFinite(Number(v))) el.value = v;
  }
  visibles();
}

function restaurar() {
  for (const el of form.querySelectorAll('.cq input, .cq select')) {
    if (el.type === 'checkbox') el.checked = el.dataset.tipico === '1';
    else el.value = el.dataset.tipico;
  }
  const s = form.querySelector('input[name="salir"][value="no"]'); if (s) s.checked = true;
  const t = form.querySelector('input[name="tarea"][value="chat"]'); if (t) t.checked = true;
  visibles();
  pedir(0);
}

// ---------------------------------------------------------------- el motor: en un Worker, o en la página si no se puede
function nuevoWorker() {
  try {
    const w = new Worker(new URL('./calculadora-worker.js', import.meta.url), { type: 'module' });
    w.onmessage = (e) => recibir(e.data);
    w.onerror = () => { worker = null; correrEnPagina(); };
    return w;
  } catch (e) { return null; }
}
let ultimo = null;
async function correrEnPagina() {
  if (!ultimo) return;
  try {
    enPagina = enPagina || (await import('./motor/dimensionar.mjs'));
    await tablas;
    if (!ultimo) return;                                  // mientras cargaba cambió la respuesta: viene otro pedido
    const { id, r } = ultimo;
    recibir({ id, x: enPagina.dimensionar(T, r) });
  } catch (err) { if (ultimo) recibir({ id: ultimo.id, error: String((err && err.message) || err) }); }
}

function pedir(ms = 350) {
  clearTimeout(timer);
  ultimo = null;                                          // lo que venga en camino ya es viejo: no se pinta ni apaga el «calculando»
  visibles();
  estado.textContent = tx.calculando;
  res.setAttribute('aria-busy', 'true');
  timer = setTimeout(() => {
    const { r, tuyas } = leer();
    const id = ++pedido;
    ultimo = { id, r, tuyas };
    history.replaceState(null, '', aUrl(r));
    puertaModelo(r);
    if (worker) worker.postMessage({ id, r });
    else correrEnPagina();
  }, ms);
}

async function recibir({ id, x, error }) {
  if (!ultimo || id !== ultimo.id) return;                // llegó una respuesta vieja: ya se pidió otra
  if (error) { res.removeAttribute('aria-busy'); estado.textContent = llenar(tx.error, { e: error }); return; }
  await tablas;
  if (!ultimo || id !== ultimo.id) return;                           // mientras cargaban las tablas se pidió otra
  const hoy = hoyLocal();
  const v = vista(x, T, tx, { pre: D.pre, build: D.build, enlace: location.href, hoy, tuyas: ultimo.tuyas });
  res.innerHTML = v.html;
  res.removeAttribute('aria-busy');                       // «listo» hasta que se ve el resultado nuevo
  tituloDoc = v.titulo;
  estado.textContent = tx.listo;
}

// ---------------------------------------------------------------- imprimir y copiar
addEventListener('beforeprint', () => { if (tituloDoc) document.title = tituloDoc; });
addEventListener('afterprint', () => { document.title = titulo; });
document.addEventListener('click', async (e) => {
  const b = e.target.closest('[data-calc]');
  if (!b) return;
  const que = b.dataset.calc;
  if (que === 'imprimir') { if (tituloDoc) document.title = tituloDoc; window.print(); document.title = titulo; }
  else if (que === 'restaurar') restaurar();
  else if (que === 'copiar') {
    try { await navigator.clipboard.writeText(location.href); estado.textContent = tx.copiado; }
    catch (err) { estado.textContent = location.href; }
  }
});

form.addEventListener('input', () => pedir());
form.addEventListener('change', () => pedir());
form.addEventListener('submit', (e) => { e.preventDefault(); pedir(0); });

worker = 'Worker' in window ? nuevoWorker() : null;
deUrl();
visibles();
tablas.then(() => puertaModelo(leer().r));
// con respuestas en la URL se recalcula al abrir; sin ellas, el resultado del build ya es el de los típicos
if (location.search) pedir(0);
else { estado.textContent = ''; tablas.then(() => { const { r } = leer(); ultimo = { id: ++pedido, r, tuyas: [] }; if (worker) worker.postMessage({ id: ultimo.id, r }); else correrEnPagina(); }); }

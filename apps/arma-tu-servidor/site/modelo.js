// «Corre tu modelo» en el navegador (docs/plan-corre-tu-modelo.md, fase 3): el modelo (del catálogo, pegando su
// config.json o a mano), tus respuestas, el motor en el Worker de la calculadora y la vista de site/modelo-vista.js.
//   - El config.json pegado se lee aquí (motor/ficha.mjs) y no se manda a ningún lado; tampoco va en la URL: va la ficha
//     que salió de él, compacta (motor/tu-ficha.mjs), y el nombre que escribiste.
//   - Solo lo que cambiaste viaja en la URL (?modelo=kimi_k3&contexto=131072): ese es el enlace permanente.
//   - Sin Worker (o si falla), el motor corre en la página.
import { llenar, hoyLocal, esc, num } from './calculadora-vista.js';
import { vistaModelo, params, nombreFormato, atencionTxt } from './modelo-vista.js';
import { leerConfig } from './motor/ficha.mjs';
import * as TF from './motor/tu-ficha.mjs';

const D = JSON.parse(document.getElementById('calc-datos').textContent);
const tx = D.tx, tm = tx.tu_modelo;
const form = document.getElementById('calc-form');
const res = document.getElementById('calc-res');
const estado = document.querySelector('[data-calc-estado]');
const BOOL = (v) => v === true || v === '1' || v === 'true';
document.documentElement.classList.add('con-js');

let T = null, titulo = document.title, tituloDoc = null, pedido = 0, timer = null, worker = null, enPagina = null;
const tablas = fetch(new URL('./calculadora/tablas.json', import.meta.url)).then((r) => r.json()).then((t) => (T = t));
// la ficha de «pega su config.json» o «a mano» (compacta, la de la URL) y su nombre
let propia = null, nombre = '';
// lo que el enlace trajo mal (una ficha rota): se dice junto al «listo» hasta que cambies algo
let avisoUrl = '';

// ---------------------------------------------------------------- el formulario
const q = (s, raiz = form) => raiz.querySelector(s);
const camino = () => (q('input[name="camino"]:checked') || {}).value || 'catalogo';
const modeloId = () => q('select[name="modelo"]').value;
const campos = () => [...form.querySelectorAll('[data-paso3] .cq')];
const control = (cq) => cq.querySelector('input, select');
const valorDe = (el) => (el.type === 'checkbox' ? el.checked : el.type === 'number' ? (el.value.trim() === '' ? null : Number(el.value)) : el.value);
const tipicoDe = (el) => (el.type === 'checkbox' ? el.dataset.tipico === '1' : el.type === 'number' ? (el.dataset.tipico === '' ? null : Number(el.dataset.tipico)) : el.dataset.tipico);
const catalogo = (id) => (T ? T.tu_modelo.modelos.find((m) => m.id === id) : null);

function visibles() {
  const c = camino();
  for (const p of form.querySelectorAll('[data-camino-panel]')) p.hidden = p.dataset.caminoPanel !== c;
  q('[data-tm-api]').hidden = c === 'catalogo';
  const valor = (id) => { const cq = campos().find((x) => x.dataset.q === id); return cq ? valorDe(control(cq)) : undefined; };
  for (const cq of campos()) {
    const si = cq.dataset.si;
    if (!si) continue;
    const [a, b] = si.split('=');
    cq.hidden = b === undefined ? !valor(a) : String(valor(a)) !== b;
  }
}

// los formatos con su peso: publicado (con su repositorio) o «tendrías que cuantizarlo tú»
function formatos() {
  if (!T) return;
  const sel = q('select[name="formato"]');
  const m = camino() === 'catalogo' ? catalogo(modeloId()) : null;
  const bits = { bf16: 16, fp8: 8, int4: 4 };
  for (const o of sel.options) {
    let t;
    if (o.value === 'nativo') {
      const n = m && m.formatos.find((w) => w.nativo);
      t = n ? llenar(tm.op_nativo_pub, { f: { html: nombreFormato(tm, n) }, g: num(n.gb, 0) }) : propia ? llenar(tm.op_nativo_tuyo, { b: propia.b }) : tm.op.formato.nativo;
    } else {
      const p = m && m.formatos.filter((w) => w.bits === bits[o.value]).sort((a, b) => a.gb - b.gb)[0];
      t = p ? llenar(tm.op_pub, { f: tm.op.formato[o.value], g: num(p.gb, 0) }) : llenar(tm.op_est, { f: tm.op.formato[o.value] });
    }
    o.textContent = t.replace(/<[^>]+>/g, '');
  }
}

// el resumen del modelo elegido, debajo del catálogo
function resumen() {
  const el = q('[data-tm-resumen]');
  const m = catalogo(modeloId());
  if (!el || !m) return;
  const f = m.ficha;
  const fm = m.formatos.map((w) => `${nombreFormato(tm, w)} ${num(w.gb, 0)} GB`).join(' · ');
  el.innerHTML = llenar(f.moe ? tm.resumen_moe : tm.resumen_denso, { tot: params(f.P), act: params(f.A), at: { html: atencionTxt(tm, f.grupos_kv) }, f: { html: fm || '—' }, c: m.contexto ? num(m.contexto.tokens, 0) : '—' });
}

// los botones del contexto: un correo, un contrato, un repositorio, todo lo que acepta el modelo
function maxContexto() {
  if (camino() === 'catalogo') { const m = catalogo(modeloId()); return m && m.contexto ? m.contexto.tokens : null; }
  return propia && propia.c ? propia.c : null;
}
form.addEventListener('click', (e) => {
  const b = e.target.closest('[data-ctx]');
  if (!b) return;
  const v = b.dataset.ctx === 'max' ? maxContexto() : Number(b.dataset.ctx);
  if (!v) { estado.textContent = tm.ctx_sin_max; return; }
  const el = q('input[name="contexto"]');
  el.value = String(v);
  pedir();
});

// ---------------------------------------------------------------- camino 2: pegar el config.json
function pintarLeido(f, { ok, error, tope }) {
  const box = q('[data-tm-leido]');
  if (!ok) { box.innerHTML = `<p class="tm-leido__no">${llenar(tm.leer_err[error] || esc(error), { t: num((tope || 0) / 1000, 0) })}</p>`; return; }
  const C = f.campos || {};
  const filas = Object.entries(C).filter(([id]) => tm.campo[id]).map(([id, c]) => `<tr><th scope="row">${tm.campo[id]}</th><td>${typeof c.valor === 'boolean' ? (c.valor ? tx.op.si : tx.op.no) : num(c.valor, 0)}</td><td class="tabla__txt">${tm.origen[c.origen] || esc(c.origen)}${c.llave ? ` <code>${esc(c.llave)}</code>` : ''}</td></tr>`).join('');
  const tabla = filas ? `<div class="tabla"><table class="tabla--resp"><thead><tr><th scope="col">${tm.th_dato}</th><th scope="col">${tx.r.th_valor}</th><th scope="col">${tx.r.th_fuente}</th></tr></thead><tbody>${filas}</tbody></table></div>` : '';
  const avisos = (f.avisos || []).map((a) => `<li>${tm.leer_aviso[a] || esc(a)}</li>`).join('');
  if (!f.reconocida) {
    box.innerHTML = `<p class="tm-leido__no">${llenar(tm.leer_no[f.porque] || esc(f.porque), { fam: f.familia ? esc(f.familia) : '—', faltan: (f.faltan || []).map((x) => tm.campo[x] || esc(x)).join(', ') })}</p>${tabla}${avisos ? `<ul class="avisos-calc">${avisos}</ul>` : ''}<p><button type="button" class="btn" data-tm="a-mano">${tm.leer_a_mano}</button></p>`;
    return;
  }
  const fam = f.nombre_familia ? llenar(tm.leer_familia, { fam: esc(f.nombre_familia) }) : '';
  box.innerHTML = `<p class="tm-leido__si">${llenar(f.moe ? tm.leer_ok_moe : tm.leer_ok, { tot: params(f.P), act: params(f.A), fam: { html: fam } })}</p>${tabla}${avisos ? `<ul class="avisos-calc">${avisos}</ul>` : ''}`;
}
let ultimoLeido = null;
function leerPegado() {
  const texto = q('textarea[name="config"]').value;
  const decl = Number(q('input[name="declarado"]').value);
  const f = leerConfig(texto, { declarado: decl > 0 ? decl * 1e9 : null });
  ultimoLeido = f;
  pintarLeido(f, f);
  if (f.ok && f.reconocida) { propia = TF.compacta(f, 'config'); formatos(); pedir(0); }
  else { propia = null; estado.textContent = tm.falta_modelo; }
}

// ---------------------------------------------------------------- camino 3: a mano
const MANO = ['P', 'A', 'capas', 'ancho', 'cabezas', 'kv', 'cabeza', 'vocab', 'contexto', 'bits', 'atada', 'expertos', 'por_token', 'compartidos', 'densas', 'completas', 'ventana', 'w', 'mla', 'r', 'rope', 'lineales'];
const mano = (id) => q(`[data-mano="${id}"]`);
function leerMano() {
  const v = {};
  for (const id of MANO) { const el = mano(id); if (!el) continue; v[id] = el.type === 'checkbox' ? el.checked : el.value.trim() === '' ? null : Number(el.value); }
  return v;
}
function ponerMano(v) {
  for (const id of MANO) { const el = mano(id); if (!el || v[id] === undefined) continue; if (el.type === 'checkbox') el.checked = !!v[id]; else el.value = v[id] === null ? '' : String(v[id]); }
}
function desdeMano() {
  const r = TF.fichaAMano(leerMano());
  const box = q('[data-tm-faltan]');
  if (!r.ficha) { propia = null; box.hidden = false; box.textContent = llenar(tm.mano_faltan, { f: r.faltan.map((x) => (tm.campo[x] || x).replace(/<[^>]+>/g, '')).join(', ') }); return false; }
  box.hidden = true;
  propia = TF.compacta(r.ficha, 'mano');
  return true;
}

// ---------------------------------------------------------------- las respuestas
function leer() {
  const r = { tarea: 'modelo', salir: (q('input[name="salir"]:checked') || {}).value };
  const tuyas = [];
  if (camino() === 'catalogo') { const id = modeloId(); if (id !== q('select[name="modelo"]').dataset.tipico) { r.modelo = id; tuyas.push('modelo'); } }
  for (const cq of campos()) {
    if (cq.hidden) continue;
    const el = control(cq), v = valorDe(el), t = tipicoDe(el);
    if (v === null || Number.isNaN(v) || v === t) continue;
    if (typeof v === 'number' && v < 0) continue;
    r[cq.dataset.q] = v; tuyas.push(cq.dataset.q);
  }
  if (r.salir === 'no') delete r.salir;
  let url = null;
  if (camino() !== 'catalogo') {
    nombre = TF.nombreLimpio(q(`input[name="nombre_${camino()}"]`).value);
    const e = Number(q('input[name="api_e"]').value), s = Number(q('input[name="api_s"]').value);
    url = { ficha: propia ? TF.aUrl(propia) : null, nombre, api_e: e > 0 ? e : null, api_s: s > 0 ? s : null };
    if (propia) { r.ficha = TF.expandir(propia); r.nombre = nombre || null; tuyas.push('modelo'); }
    if (e > 0 && s > 0) r.api = { entrada: e, salida: s };
  }
  return { r, tuyas, url };
}

function aUrl(r, extra) {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(r)) {
    if (['tarea', 'ficha', 'nombre', 'api'].includes(k)) continue;
    p.set(k, typeof v === 'boolean' ? (v ? '1' : '0') : String(v));
  }
  if (extra) {
    if (extra.ficha) p.set('ficha', extra.ficha);
    if (extra.nombre) p.set('nombre', extra.nombre);
    if (extra.api_e) p.set('api_e', String(extra.api_e));
    if (extra.api_s) p.set('api_s', String(extra.api_s));
    if (!extra.ficha) p.set('camino', camino());
  }
  const s = p.toString();
  return `${location.pathname}${s ? `?${s}` : ''}`;
}

// de la URL al formulario (el enlace permanente): un modelo del catálogo, o tu ficha (revisada campo por campo)
function deUrl() {
  const p = new URLSearchParams(location.search);
  if (![...p.keys()].length) return;
  if (p.has('salir')) { const el = q(`input[name="salir"][value="${CSS.escape(p.get('salir'))}"]`); if (el) el.checked = true; }
  if (p.has('modelo')) { const sel = q('select[name="modelo"]'); if ([...sel.options].some((o) => o.value === p.get('modelo'))) sel.value = p.get('modelo'); }
  const c = p.has('ficha') ? TF.deUrl(p.get('ficha')) : null;
  if (p.has('ficha') && !c) avisoUrl = tm.ficha_mala;
  const via = c ? (c.o === 'm' ? 'mano' : 'config') : ['config', 'mano'].includes(p.get('camino')) ? p.get('camino') : null;
  if (via) {
    q(`input[name="camino"][value="${via}"]`).checked = true;
    const n = TF.nombreLimpio(p.get('nombre') || '');
    q(`input[name="nombre_${via}"]`).value = n;
    for (const k of ['api_e', 'api_s']) if (Number(p.get(k)) > 0) q(`input[name="${k}"]`).value = p.get(k);
    if (c) {
      propia = c;
      if (via === 'mano') ponerMano(TF.aMano(TF.expandir(c)));
      else q('[data-tm-leido]').innerHTML = `<p class="tm-leido__si">${llenar(tm.ficha_de_url, { tot: params(c.P), act: params(c.A) })}</p>`;
    }
  }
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
  for (const el of form.querySelectorAll('[data-paso3] .cq input, [data-paso3] .cq select, select[name="modelo"]')) {
    if (el.type === 'checkbox') el.checked = el.dataset.tipico === '1';
    else el.value = el.dataset.tipico;
  }
  const s = q('input[name="salir"][value="no"]'); if (s) s.checked = true;
  q('input[name="camino"][value="catalogo"]').checked = true;
  visibles(); formatos(); resumen();
  pedir(0);
}

// ---------------------------------------------------------------- el motor: el Worker de la calculadora, o en la página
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
    const { id, r } = ultimo;
    recibir({ id, x: enPagina.dimensionar(T, r) });
  } catch (err) { recibir({ id: ultimo.id, error: String((err && err.message) || err) }); }
}

function pedir(ms = 350) {
  clearTimeout(timer);
  visibles();
  timer = setTimeout(async () => {
    await tablas;
    if (camino() === 'mano') desdeMano();
    const { r, tuyas, url } = leer();
    history.replaceState(null, '', aUrl(r, url));
    if (camino() !== 'catalogo' && !propia) { estado.textContent = tm.falta_modelo; return; }
    estado.textContent = tx.calculando;
    res.setAttribute('aria-busy', 'true');
    const id = ++pedido;
    ultimo = { id, r, tuyas };
    if (worker) worker.postMessage({ id, r });
    else correrEnPagina();
  }, ms);
}

// la otra puerta: «¿Y con tu tarea?» lleva lo que se comparte (y el modelo, si es uno de los 7 de la calculadora)
const COMPARTIDAS = ['salir', 'caida', 'lugar', 'tu_compu', 'presupuesto_usd', 'razona', 'tokens_razon', 'ttft_meta', 'vel_meta', 'programa_gb', 'entrada', 'salida'];
function puerta(x, r) {
  const p = new URLSearchParams();
  if (x.modelo.en_calculadora) p.set('modelo', x.modelo.id);
  for (const k of COMPARTIDAS) if (r[k] !== undefined && !(k === 'lugar' && r[k] === 'colocation')) p.set(k, typeof r[k] === 'boolean' ? (r[k] ? '1' : '0') : String(r[k]));
  if (x.respuestas.conocer === 'personas') for (const k of ['personas', 'preguntas_dia', 'horas', 'pico']) if (r[k] !== undefined) p.set(k, String(r[k]));
  const s = p.toString();
  return `${D.pre}/calculadora/${s ? `?${s}` : ''}`;
}

const preguntas = () => D.preguntas.map((id) => {
  const base = T.tu_modelo.preguntas.find((y) => y.id === id) || T.comunes.find((y) => y.id === id);
  return base ? { ...base, l: (tm.q[id] && tm.q[id].l) || (tx.q[id] && tx.q[id].l) || id } : null;
}).filter(Boolean);

async function recibir({ id, x, error }) {
  if (!ultimo || id !== ultimo.id) return;                // llegó una respuesta vieja: ya se pidió otra
  res.removeAttribute('aria-busy');
  if (error) { estado.textContent = llenar(tx.error, { e: error }); return; }
  await tablas;
  const ir = puerta(x, ultimo.r);
  const v = vistaModelo(x, T, tx, { pre: D.pre, build: D.build, enlace: location.href, hoy: hoyLocal(), tuyas: ultimo.tuyas, preguntas: preguntas(), puerta: ir });
  res.innerHTML = v.html;
  // (la puerta de arriba, «Tengo una tarea», lleva lo mismo que la del resultado)
  for (const a of document.querySelectorAll('a[data-puerta-tarea]')) a.setAttribute('href', ir);
  tituloDoc = v.titulo;
  estado.textContent = avisoUrl ? `${tx.listo} ${avisoUrl}` : tx.listo;
}

// ---------------------------------------------------------------- imprimir, copiar y los botones de los caminos
addEventListener('beforeprint', () => { if (tituloDoc) document.title = tituloDoc; });
addEventListener('afterprint', () => { document.title = titulo; });
document.addEventListener('click', async (e) => {
  const b = e.target.closest('[data-calc], [data-tm]');
  if (!b) return;
  const que = b.dataset.calc || b.dataset.tm;
  if (que === 'imprimir') { if (tituloDoc) document.title = tituloDoc; window.print(); document.title = titulo; }
  else if (que === 'restaurar') restaurar();
  else if (que === 'copiar') {
    try { await navigator.clipboard.writeText(location.href); estado.textContent = tx.copiado; }
    catch (err) { estado.textContent = location.href; }
  } else if (que === 'leer') leerPegado();
  else if (que === 'a-mano') {
    // del camino 2 al 3 con lo que sí se leyó
    if (ultimoLeido && ultimoLeido.ok) ponerMano(TF.aMano(ultimoLeido));
    q('input[name="nombre_mano"]').value = q('input[name="nombre_config"]').value;
    q('input[name="camino"][value="mano"]').checked = true;
    visibles(); pedir(0);
  } else if (que === 'empieza') {
    await tablas;
    const m = catalogo(q('select[name="empieza"]').value);
    if (m) { ponerMano(TF.aMano(m.ficha)); q('input[name="nombre_mano"]').value = llenar(tm.mano_como, { m: m.nombre }); pedir(0); }
  }
});

form.addEventListener('input', (e) => {
  avisoUrl = '';
  if (e.target.name === 'config') return;               // el texto pegado se lee con su botón (o al pegar)
  if (e.target.name === 'modelo') { formatos(); resumen(); }
  pedir();
});
form.addEventListener('change', (e) => {
  if (e.target.name === 'config' || e.target.name === 'empieza') return;
  if (e.target.name === 'camino' || e.target.name === 'modelo') { visibles(); formatos(); resumen(); }
  pedir();
});
q('textarea[name="config"]').addEventListener('paste', () => setTimeout(leerPegado, 0));
form.addEventListener('submit', (e) => { e.preventDefault(); pedir(0); });

worker = 'Worker' in window ? nuevoWorker() : null;
deUrl();
visibles();
tablas.then(() => { formatos(); resumen(); });
// con respuestas en la URL se recalcula al abrir; sin ellas, el resultado del build ya es el de los típicos (se vuelve a
// pintar con el motor para tener la vista en vivo, con la otra puerta y la fecha de hoy)
if (location.search) pedir(0);
else { estado.textContent = ''; tablas.then(() => { const { r, tuyas } = leer(); ultimo = { id: ++pedido, r, tuyas }; if (worker) worker.postMessage({ id: ultimo.id, r }); else correrEnPagina(); }); }

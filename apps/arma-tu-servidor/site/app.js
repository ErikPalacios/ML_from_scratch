// «Arma tu servidor» en el navegador: anima un simulador con el mismo motor que prueban las pruebas de node.
// La página ya trae todo dibujado (texto, SVG inicial, cuentas, tabla del p95); esto prende los controles, corre el
// motor con su reloj y actualiza el escenario, tu monitor, las lecturas, la frase de estado y los retos (opcionales).
// El escenario es la escena 3D (escena.js, con three.js empaquetado) si hay WebGL y no se pidió menos movimiento; si
// no, se queda el SVG 2D del build (diagram.js) con sus fichas que viajan por las aristas.
import { azar } from './motor/azar.mjs';
import { nuevoEstado, paso, calentar, preguntar, lecturaTu, crearMedidor, medir, pendientes } from './motor/servidor.mjs';
import { crearReloj } from './motor/reloj.mjs';
import { resumenReplicas, capaReplicas } from './motor/vista.mjs';

const D = JSON.parse(document.getElementById('datos-reto').textContent);
const R = D.reto, TX = D.textos;
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const fmt = (x, d = 2) => x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const llenar = (html, v) => html.replace(/\{([a-z_]+)\}/g, (m, k) => (k in v ? v[k] : m));
const sinEtiquetas = (s) => s.replace(/<[^>]+>/g, '');
const quieto = (() => { try { return matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) { return false; } })();
const guardar = (k, v) => { try { localStorage.setItem(`arma-${R.id}-${k}`, JSON.stringify(v)); } catch (e) { /* sin almacenamiento: no pasa nada */ } };
const recordar = (k, d) => { try { const v = localStorage.getItem(`arma-${R.id}-${k}`); return v === null ? d : JSON.parse(v); } catch (e) { return d; } };

// ------------------------------------------------------------ estado de la página
let semilla = recordar('semilla', 1);
let conversaciones = R.controles.conversaciones.valor;
let reparto = R.controles.reparto.valor;
const reloj = crearReloj(R.controles.reloj_valor);
let rng, e, med, apuesta = recordar('apuesta', null), apuestaJuzgada = false;
const logros = recordar('metas', {});
let escritosMostrados = 0, textoResp = '', caso = null;
// con el caso «una pregunta», la respuesta es la corta (sus tokens salen del texto de la pantalla)
const coefActual = () => (caso === 'una' ? { ...D.coef, No: D.casos.una.respuesta } : D.coef);
const textoRespuesta = () => (caso === 'una' ? D.respuestaCorta : D.respuesta);

function armar() {
  rng = azar(semilla);
  e = nuevoEstado({ coef: coefActual(), replicas: R.estado.replicas, conversaciones, reparto, presupuesto: R.motor.presupuesto, maxSeqs: R.motor.max_seqs, pausa: R.motor.pausa });
  calentar(e, rng, conversaciones > 1 ? R.motor.calentar_s : 0);
  nuevoMedidor();
  limpiarPantalla();
  if (dosD) dosD.limpiar();
}
function nuevoMedidor() { med = crearMedidor({ ttftVacio: D.ttftVacio, espera_s: R.metas.find((m) => m.id === 'fila').cuando.espera_s, lento_tok_s: R.lento_tok_s, desde: e ? e.t : 0 }); }

// ------------------------------------------------------------ el escenario 2D (sin WebGL o con movimiento reducido)
const lienzo = $('[data-lienzo]');
let dosD = null, escena = null;

function iniciar2D() {
  const holder = $('[data-flujo-svg]');
  let svg = $('svg', holder);
  try {
    const fig = window.MSD && window.MSD.Diagram.render(D.flujo, { id: 'flujo' });
    const vivo = fig && fig.querySelector('svg.dg__svg');
    if (vivo) { holder.replaceChildren(vivo); svg = vivo; }
  } catch (err) { /* se queda el SVG del build */ }
  holder.classList.add('dg');
  let capa = $('g.fv', svg);
  if (!capa) { capa = document.createElementNS('http://www.w3.org/2000/svg', 'g'); svg.appendChild(capa); }
  const fichas = document.createElementNS('http://www.w3.org/2000/svg', 'g');
  fichas.setAttribute('class', 'fichas');
  fichas.setAttribute('aria-hidden', 'true');
  svg.appendChild(fichas);
  const ruta = (k) => $(`g.dg-edge[data-key="${k}"] path.dg-edge__line`, svg);
  const enVuelo = [];
  return {
    lanzar(ev) {
      if (quieto || reloj.velocidad >= 600 || enVuelo.length > 24) return;
      const a = ruta('personas>balanceador'), b = ruta(`balanceador>r${ev.replica}`);
      if (!a || !b) return;
      const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      c.setAttribute('r', ev.tu ? 6 : 4.5);
      c.setAttribute('class', `ficha${ev.tu ? ' is-tu' : ''}`);
      fichas.appendChild(c);
      enVuelo.push({ c, a, b, la: a.getTotalLength(), lb: b.getTotalLength(), t0: performance.now(), dur: reloj.velocidad >= 10 ? 450 : 900 });
    },
    cuadro(ahora, res) {
      for (let i = enVuelo.length - 1; i >= 0; i--) {
        const f = enVuelo[i], u = (ahora - f.t0) / f.dur;
        if (u >= 1) { f.c.remove(); enVuelo.splice(i, 1); continue; }
        const d = u * (f.la + f.lb);
        const p = d <= f.la ? f.a.getPointAtLength(d) : f.b.getPointAtLength(d - f.la);
        f.c.setAttribute('cx', p.x.toFixed(1)); f.c.setAttribute('cy', p.y.toFixed(1));
      }
      const nuevo = capaReplicas(D.cajas, res, D.vista);
      if (capa.outerHTML !== nuevo) { const tmp = document.createElementNS('http://www.w3.org/2000/svg', 'g'); tmp.innerHTML = nuevo; const g = tmp.firstChild; capa.replaceWith(g); capa = g; svg.appendChild(fichas); }
    },
    limpiar() { fichas.replaceChildren(); enVuelo.length = 0; },
  };
}

// ------------------------------------------------------------ el escenario 3D
function hayWebgl() { try { const c = document.createElement('canvas'); return !!(window.WebGLRenderingContext && (c.getContext('webgl2') || c.getContext('webgl'))); } catch (err) { return false; } }
const vistasEl = $('[data-vistas]'), cargando = $('[data-cargando]');
function marcarVista(v) { $$('[data-vista]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.vista === v))); }

// ------------------------------------------------------------ los paneles flotantes (en pantallas anchas)
const simpant = $('[data-simpant]');
const hud = (k) => $(`[data-hud="${k}"]`);
function medirMargenes() {
  if (!escena) return;
  const L = lienzo.getBoundingClientRect();
  const flota = getComputedStyle(hud('izq')).position === 'relative' && getComputedStyle(simpant).display === 'grid';
  if (!flota) { escena.margenes({}); return; }
  const izq = simpant.classList.contains('sin-izq') ? 0 : hud('izq').getBoundingClientRect().right - L.left + 10;
  const der = simpant.classList.contains('sin-der') ? 0 : L.right - hud('der').getBoundingClientRect().left + 10;
  escena.margenes({ izq, der, arr: 56, aba: L.bottom - hud('abajo').getBoundingClientRect().top + 10 });
}
$$('[data-plegar]').forEach((b) => b.addEventListener('click', () => {
  const lado = b.dataset.plegar, cerrado = simpant.classList.toggle(`sin-${lado}`);
  b.setAttribute('aria-expanded', String(!cerrado));
  medirMargenes();
}));

async function iniciar3D() {
  cargando.hidden = false;
  try {
    const { crearEscena } = await import('./escena.js');
    escena = crearEscena(lienzo, D, { alTocar: (info) => mostrarInfo(info, { desdeEscena: true }) });
    lienzo.classList.add('con-3d');
    vistasEl.hidden = false;
    $('[data-toca]').hidden = false;
    if (matchMedia('(pointer: fine)').matches) { $('[data-toca-mouse]').hidden = false; $('[data-toca]').hidden = true; }
    window.__arma3d = escena;          // para tools/check.mjs
    medirMargenes();
    new ResizeObserver(() => medirMargenes()).observe(lienzo);
  } catch (err) {
    console.warn('[arma] sin escena 3D, se queda el 2D:', err && err.message);
    window.__arma3dError = String(err && (err.stack || err.message));
    lienzo.classList.remove('con-3d');
    escena = null;
    dosD = iniciar2D();
  } finally {
    cargando.hidden = true;
  }
}
$$('[data-vista]').forEach((b) => b.addEventListener('click', () => { if (!escena) return; escena.vista(b.dataset.vista); marcarVista(b.dataset.vista); }));

// ------------------------------------------------------------ el globito: la explicación corta de cada proceso
const globito = $('[data-globito]'), globitoCuerpo = $('[data-globito-cuerpo]');
let infoAbierta = null;
function mostrarInfo(info, { desdeEscena = false } = {}) {
  const fuente = $(`[data-info-texto="${info}"]`);
  if (!fuente) return;
  infoAbierta = info;
  const det = { fila: 'fila', prefill: 'lee', tokens: 'escriben', memoria: 'memoria' }[info];
  globitoCuerpo.innerHTML = `<p class="globito__t">${$('dt', fuente).innerHTML}</p><p>${$('dd', fuente).innerHTML}</p>${det ? `<p><button type="button" class="globito__mas" data-detalle="${det}">${TX.escena.detalle_ver} →</button></p>` : ''}`;
  globito.hidden = false;
  $$('[data-info]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.info === info)));
  if (escena) marcarVista(escena.marcar(info, { cambiarVista: !desdeEscena }));
}
function cerrarInfo() {
  infoAbierta = null; globito.hidden = true;
  $$('[data-info]').forEach((b) => b.setAttribute('aria-pressed', 'false'));
  if (escena) escena.marcar(null);
}
$('[data-globito-cerrar]').addEventListener('click', cerrarInfo);
$$('[data-info]').forEach((b) => b.addEventListener('click', () => (infoAbierta === b.dataset.info ? cerrarInfo() : mostrarInfo(b.dataset.info))));
document.addEventListener('keydown', (ev) => { if (ev.key === 'Escape' && infoAbierta) cerrarInfo(); });

// ------------------------------------------------------------ las GPUs en vivo: lo mismo que los paneles de la escena,
// en grande junto a ella. Todo se lee del estado del motor (las cifras de memoria vienen de la herramienta de sizing).
const MEM = D.memoria, GB = 1e9, P = TX.escena.panel;
const reservaKv = (MEM.caben * MEM.tokens_conv * MEM.kv_token_b) / GB;
// La lectura del prompt avanza por pedazos (chunked prefill de 2,048 tokens): el motor suma cada pedazo al terminar
// su paso. Para que la barra no salte, se dibuja también la parte del pedazo en curso según cuánto lleva el paso
// (r.inicio, r.fin y el plan del motor; solo se lee).
function suavizar(res) {
  res.forEach((s, k) => {
    const r = e.replicas[k];
    const p = r.corriendo.find((x) => x.computados < x.prompt);
    if (!p || !r.plan) return;
    const enPaso = r.plan.find(([x]) => x === p);
    const u = r.fin > r.inicio ? Math.min(1, Math.max(0, (e.t - r.inicio) / (r.fin - r.inicio))) : 0;
    s.lee = (p.computados + (enPaso ? enPaso[1] * u : 0)) / p.prompt;
  });
}
function datosGpus(res) {
  return res.map((s, k) => {
    const r = e.replicas[k];
    let kv = 0;
    for (const p of r.corriendo) kv += (p.computados < p.prompt ? p.computados : p.prompt + p.escritos) * MEM.kv_token_b;
    const decodes = r.plan ? r.plan.filter(([p]) => p.computados >= p.prompt).length : 0;
    const dur = r.plan ? r.fin - r.inicio : 0;
    return { fila: s.fila, lee: s.lee === null ? null : Math.round(s.lee * 50) / 50, escriben: s.escriben, tuya: s.tuya, tokS: decodes && dur > 0 ? Math.round(decodes / dur) : 0, kvGb: Math.round((kv / GB) * 10) / 10 };
  });
}
const tarjetasGpu = $$('[data-gpu]').map((el) => ({ el, cuerpo: $('.gpu-t__cuerpo', el), html: '' }));
const pctMem = (gb) => `${((gb / MEM.total_gb) * 100).toFixed(1)}%`;
function htmlGpu(g) {
  const nFila = Math.min(g.fila, 8);
  const fila = g.fila
    ? Array.from({ length: nFila }, (_, i) => `<i class="${g.tuya === 'fila' && i === nFila - 1 ? 'is-tu' : ''}"></i>`).join('') + (g.fila > 8 ? `<b>+${g.fila - 8}</b>` : '')
    : `<span>${P.nadie}</span>`;
  const escriben = Array.from({ length: 8 }, (_, i) => {
    const cls = i < g.escriben ? (g.tuya === 'escribe' && i === g.escriben - 1 ? 'on is-tu' : 'on') : '';
    return `<i class="${cls}"></i>`;
  }).join('');
  const lee = g.lee === null ? 0 : Math.max(3, g.lee * 100);
  return [
    `<div class="gpu-t__fila"><button type="button" class="gpu-t__l" data-detalle="fila">${P.fila}</button><span class="gpu-t__fichas gpu-t__fichas--fila">${fila}</span></div>`,
    `<div class="gpu-t__fila"><button type="button" class="gpu-t__l" data-detalle="lee">${P.lee}</button><span class="gpu-t__barra"><i class="${g.tuya === 'lee' ? 'is-tu' : ''}" style="width:${lee}%"></i></span><b class="gpu-t__v">${g.lee === null ? P.nadie : `${Math.round(g.lee * 100)} %`}</b></div>`,
    `<div class="gpu-t__fila"><button type="button" class="gpu-t__l" data-detalle="escriben">${P.escriben}</button><span class="gpu-t__fichas">${escriben}</span><b class="gpu-t__v">${g.tokS ? `${g.tokS} tok/s` : P.nadie}</b></div>`,
    `<div class="gpu-t__fila gpu-t__fila--mem"><button type="button" class="gpu-t__l" data-detalle="memoria">${P.memoria}</button><span class="gpu-t__mem"><i class="m-pesos" style="width:${pctMem(MEM.pesos_gb)}"></i><i class="m-prog" style="width:${pctMem(MEM.programa_gb)}"></i><i class="m-kv" style="width:${pctMem(g.kvGb)}"></i><i class="m-res" style="width:${pctMem(Math.max(0, reservaKv - g.kvGb))}"></i></span><b class="gpu-t__v">${(MEM.pesos_gb + MEM.programa_gb + g.kvGb).toFixed(1)} / ${MEM.total_gb} GB</b></div>`,
  ].join('');
}
function pintarGpus(gs) {
  gs.forEach((g, k) => {
    const t = tarjetasGpu[k];
    if (!t) return;
    const html = htmlGpu(g);
    if (html !== t.html) { t.cuerpo.innerHTML = html; t.html = html; }
    t.el.classList.toggle('is-tuya', !!g.tuya);
  });
}

// la ventanita de detalle de un parámetro (fila, lectura, las que escriben, memoria): al tocarlo en una tarjeta de GPU
// o desde el globito de la escena
const detallePop = $('[data-detalle-pop]');
function mostrarDetalle(k) {
  $$('[data-detalle-k]', detallePop).forEach((s) => { s.hidden = s.dataset.detalleK !== k; });
  try { detallePop.showPopover(); } catch (err) { /* ya abierta */ }
}
document.addEventListener('click', (ev) => { const b = ev.target.closest && ev.target.closest('[data-detalle]'); if (b) mostrarDetalle(b.dataset.detalle); });

// ------------------------------------------------------------ tu monitor
const respEl = $('[data-pantalla-resp]'), estadoPan = $('[data-pantalla-estado]'), cuerpoPan = $('[data-pantalla-cuerpo]');
function limpiarPantalla() {
  escritosMostrados = 0; textoResp = '';
  respEl.textContent = '';
  respEl.classList.remove('is-escribe');
  const p = document.createElement('span'); p.className = 'pantalla__nada'; p.innerHTML = TX.pantalla.esperando; respEl.appendChild(p);
  estadoPan.textContent = '';
}
function pintarPantalla(l) {
  if (!l) return;
  if (l.escritos > escritosMostrados) {
    if (escritosMostrados === 0) { respEl.textContent = ''; respEl.classList.add('is-escribe'); }
    let txt = '';
    const resp = textoRespuesta();
    for (let k = escritosMostrados; k < l.escritos; k++) txt += resp[k % resp.length];
    respEl.appendChild(document.createTextNode(txt));
    textoResp += txt;
    escritosMostrados = l.escritos;
    cuerpoPan.scrollTop = cuerpoPan.scrollHeight;
  }
  const t = `${fmt(l.ttft)} s`;
  if (l.estado === 'fila') estadoPan.innerHTML = llenar(TX.pantalla.fila, { n: l.replica + 1, delante: l.delante, s: l.delante === 1 ? '' : 's', t });
  else if (l.estado === 'lee') estadoPan.innerHTML = llenar(TX.pantalla.lee, { n: l.replica + 1, pct: `${Math.round(l.leido * 100)} %`, t });
  else if (l.estado === 'listo') estadoPan.innerHTML = llenar(TX.pantalla.listo, { tokens: l.escritos, ttft: t, tok_s: fmt(l.tokS, 1) });
  else estadoPan.textContent = `${l.escritos} tokens · ${l.tokS ? fmt(l.tokS, 1) + ' tokens/s' : t}`;
  respEl.classList.toggle('is-escribe', l.estado === 'escribe');
}

// ------------------------------------------------------------ lecturas, frase y piezas en texto
const lect = Object.fromEntries($$('[data-lectura]').map((el) => [el.dataset.lectura, el]));
const ponerLectura = (id, html, estado) => { const el = lect[id]; $('[data-valor]', el).innerHTML = html; el.className = `lectura lectura--${estado}`; };
const relojSim = $('[data-reloj-sim]'), frase = $('[data-frase]');
let fraseActual = '';
function decir(html) { if (html !== fraseActual) { frase.innerHTML = html; fraseActual = html; } }

function pintarLecturas(l) {
  if (l) {
    ponerLectura('ttft', `${fmt(l.ttft)} s`, l.ttftListo ? (l.ttft <= D.meta.ttft ? 'verde' : 'ambar') : 'neutro');
    ponerLectura('tok_s', l.tokS ? `${fmt(l.tokS, 1)} <small>tokens/s</small>` : TX.telemetria.sin_dato, l.tokS ? (l.tokS >= D.meta.tokS ? 'verde' : 'ambar') : 'neutro');
  }
  const pct = (a, b) => (b ? ` <small>(${Math.round((a / b) * 100)} %)</small>` : '');
  ponerLectura('fila', med.total ? llenar(TX.telemetria.de, { a: med.fila, b: med.total }) + pct(med.fila, med.total) : TX.telemetria.sin_dato, !med.total ? 'neutro' : med.fila / med.total < 0.05 ? 'verde' : 'ambar');
  ponerLectura('lentas', med.terminadas ? llenar(TX.telemetria.de, { a: med.lentas, b: med.terminadas }) + pct(med.lentas, med.terminadas) : TX.telemetria.sin_dato, !med.terminadas ? 'neutro' : med.lentas / med.terminadas < 0.05 ? 'verde' : 'ambar');
  relojSim.textContent = llenar(TX.telemetria.reloj, { min: fmt((e.t - med.desde) / 60, 1) });
  relojSim.previousElementSibling.className = 'fuente fuente--simulacion';
  relojSim.previousElementSibling.textContent = TX.fuente_sim;
}

function pintarFrase(l) {
  const F = TX.frases;
  const v = { ttft_vacio: `${fmt(D.ttftVacio)} s` };
  if (l && l.estado !== 'listo') {
    if (l.estado === 'fila') return decir(llenar(reparto === 'azar' && e.replicas.some((r) => pendientes(r) === 0 && r.id !== l.replica) ? `${F.fila} ${F.fila_azar}` : F.fila, { ...v, n: l.replica + 1 }));
    if (l.estado === 'lee') return decir(llenar(conversaciones === 1 ? F.vacio_lee : F.lee, { ...v, n: l.replica + 1 }));
    if (l.tokS) return decir(llenar(l.tokS >= D.meta.tokS ? F.escribe_rapido : F.escribe_lento, { tok_s: fmt(l.tokS, 1) }));
    return;
  }
  if (med.total >= 5 && conversaciones > 1) return decir(llenar(reparto === 'azar' ? F.carga_azar : F.carga_ocupada, { fila: med.fila, total: med.total }));
  if (l && l.estado === 'listo') { const espera = l.ttft - D.ttftVacio; return decir(llenar(espera > 0.5 ? F.listo_fila : F.listo_bien, { ttft: `${fmt(l.ttft)} s`, espera: `${fmt(espera)} s` })); }
  decir(F.inicio);
}

const piezasEl = $('[data-piezas]');
function pintarPiezas(res) {
  const E = TX.escena;
  const html = res.map((s, i) => `<li>${llenar(E.replica_texto, { n: i + 1, fila: s.fila, lee: s.lee === null ? E.replica_no_lee : llenar(E.replica_lee, { pct: `${Math.round(s.lee * 100)} %` }), escriben: s.escriben })}</li>`).join('');
  if (piezasEl.innerHTML !== html) piezasEl.innerHTML = html;
}

// ------------------------------------------------------------ los retos (opcionales): metas y apuesta
function pintarMetas() {
  let n = 0;
  for (const m of R.metas) {
    const li = $(`[data-meta="${m.id}"]`), hecho = logros[m.id];
    li.classList.toggle('is-hecha', !!hecho);
    if (hecho) { n++; $('[data-meta-texto]', li).innerHTML = llenar(TX.metas[m.id].logro, hecho); }
  }
  $('[data-metas-n]').textContent = llenar(TX.metas.lista, { n, total: R.metas.length });
}
function lograr(id, v) { if (logros[id]) return; logros[id] = v; guardar('metas', logros); pintarMetas(); }
const metaReparto = R.metas.find((m) => m.id === 'reparto').cuando;

function revisarMetas(l, nuevos) {
  if (l && l.ttftListo && conversaciones === 1) lograr('vacio', { ttft: `${fmt(l.ttft)} s` });
  for (const x of nuevos) if (x.tipo === 'fila' && reparto === 'azar') lograr('fila', { espera: `${fmt(x.espera, 1)} s` });
  if (conversaciones === metaReparto.conversaciones && e.t - med.desde >= metaReparto.minutos * 60 && med.total && med.fila / med.total < metaReparto.max_fila)
    lograr('reparto', { minutos: metaReparto.minutos, pct: `${fmt((med.fila / med.total) * 100, 1)} %` });
}

const apMsg = $('[data-apuesta-msg]');
function pintarApuesta() {
  $$('[data-apuesta]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.apuesta === apuesta)));
  if (!apuestaJuzgada) apMsg.innerHTML = apuesta ? llenar(TX.apuesta.elegiste, { opcion: $(`[data-apuesta="${apuesta}"]`).textContent }) : '';
}
function pintarPreguntar() { $('[data-accion="preguntar"]').disabled = !!(e && e.tu && e.tu.fin === null); }
function juzgarApuesta(l) {
  if (!apuesta || apuestaJuzgada || !l.ttftListo || conversaciones !== 1) return;
  apuestaJuzgada = true;
  const [a, b] = R.apuesta.limites[apuesta];
  const acierto = l.ttft >= a && l.ttft < b;
  apMsg.innerHTML = llenar(acierto ? TX.apuesta.acerto : TX.apuesta.fallo, { ttft: `${fmt(l.ttft)} s` });
  apMsg.closest('.apuesta').classList.add(acierto ? 'is-acierto' : 'is-fallo');
}

// ------------------------------------------------------------ controles
$$('[disabled]').forEach((b) => { b.disabled = false; });
document.documentElement.classList.add('con-js');
const rango = $('[data-control="conversaciones"]');
function ponerConversaciones(n, deCaso = false) {
  if (!deCaso) marcarCaso(null);
  conversaciones = Math.max(R.controles.conversaciones.min, Math.min(R.controles.conversaciones.max, n));
  rango.value = String(conversaciones);
  $('[data-out="conversaciones"]').textContent = conversaciones;
  $$('[data-conv]').forEach((b) => { b.disabled = (b.dataset.conv === '-1' && conversaciones <= R.controles.conversaciones.min) || (b.dataset.conv === '1' && conversaciones >= R.controles.conversaciones.max); });
  armar(); pintarPreguntar();
}
rango.addEventListener('input', () => ponerConversaciones(Number(rango.value)));
$$('[data-conv]').forEach((b) => b.addEventListener('click', () => ponerConversaciones(conversaciones + Number(b.dataset.conv))));
$$('[data-reparto]').forEach((b) => b.addEventListener('click', () => {
  reparto = b.dataset.reparto; e.reparto = reparto; nuevoMedidor();
  $$('[data-reparto]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
  $('[data-reparto-texto]').textContent = sinEtiquetas(reparto === 'azar' ? TX.escena.balanceador_azar : TX.escena.balanceador_ocupada);
}));
function ponerReloj(v) {
  reloj.poner(v);
  const lento = v > 0 && v < 1;
  $$('[data-reloj]').forEach((x) => x.setAttribute('aria-pressed', String(Number(x.dataset.reloj) === v || (lento && Number(x.dataset.reloj) > 0 && Number(x.dataset.reloj) < 1))));
  $('[data-lenta]').hidden = !lento;
  if (lento) { rangoLenta.value = String(lentas.indexOf(v)); $('[data-out="lenta"]').textContent = `×${v}`; }
}
$$('[data-reloj]').forEach((b) => b.addEventListener('click', () => ponerReloj(Number(b.dataset.reloj))));
$('[data-accion="preguntar"]').addEventListener('click', () => {
  if (e.tu && e.tu.fin === null) return;
  limpiarPantalla(); respEl.textContent = '';
  if (reloj.velocidad === 0) ponerReloj(1);
  apuestaJuzgada = false; $('.apuesta').classList.remove('is-acierto', 'is-fallo');
  const ev = preguntar(e, rng);
  if (dosD) { dosD.lanzar({ replica: ev.replica, tu: true }); e.eventos = e.eventos.filter((x) => !(x.tipo === 'llega' && x.tu)); }
  pintarApuesta(); pintarPreguntar();
});
// los casos: una pregunta (lo mínimo, corta y en cámara lenta), la operación normal (la hora pico) y saturado
function marcarCaso(k) { caso = k; $$('[data-caso]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.caso === k))); }
$$('[data-caso]').forEach((b) => b.addEventListener('click', () => {
  const k = b.dataset.caso, c = D.casos[k];
  marcarCaso(k);
  ponerConversaciones(c.conversaciones, true);
  ponerReloj(c.reloj);
  cerrarInfo();
  if (escena) { escena.vista('todo'); marcarVista('todo'); }
  $('[data-escenario]').scrollIntoView({ behavior: quieto ? 'auto' : 'smooth', block: 'start' });
  $('[data-accion="preguntar"]').click();
}));
// la velocidad de la cámara lenta: aparece cuando el reloj va a menos de ×1
const lentas = R.controles.lentas, rangoLenta = $('[data-control="lenta"]');
rangoLenta.addEventListener('input', () => ponerReloj(lentas[Number(rangoLenta.value)]));
$('[data-accion="otra"]').addEventListener('click', () => { semilla += 1; guardar('semilla', semilla); armar(); pintarPreguntar(); });
$$('[data-apuesta]').forEach((b) => b.addEventListener('click', () => { apuesta = b.dataset.apuesta; apuestaJuzgada = false; guardar('apuesta', apuesta); $('.apuesta').classList.remove('is-acierto', 'is-fallo'); pintarApuesta(); }));
$$('[data-transfer]').forEach((b) => b.addEventListener('click', () => {
  $$('[data-transfer]').forEach((x) => { x.setAttribute('aria-pressed', String(x === b)); x.classList.toggle('is-bien', x.dataset.transfer === R.transferencia); x.classList.toggle('is-mal', x === b && x.dataset.transfer !== R.transferencia); });
  $('[data-transfer-resp]').open = true;
}));

// ------------------------------------------------------------ el bucle
let antes = performance.now(), ultimoTexto = 0;
function cuadro(ahora) {
  const dt = (ahora - antes) / 1000; antes = ahora;
  const dtSim = reloj.avanzar(dt);
  if (dtSim > 0) paso(e, dtSim, rng);
  const nuevos = medir(med, e.eventos, e.coef.No);
  const res = resumenReplicas(e);
  suavizar(res);
  const l = lecturaTu(e);
  if (l && l.estado === 'lee') { const s = res[l.replica]; if (s && s.tuya === 'lee' && s.lee !== null) l.leido = s.lee; }
  pintarPantalla(l);
  const gs = datosGpus(res);
  if (escena) escena.cuadro(e, e.eventos, ahora, { velocidad: reloj.velocidad, conversaciones, reparto, resumen: res, gpus: gs, tu: l, respuesta: textoResp, estadoTu: sinEtiquetas(estadoPan.innerHTML) });
  else if (dosD) {
    for (const ev of e.eventos) if (ev.tipo === 'llega' && !ev.tu && reloj.velocidad <= 10) dosD.lanzar(ev);
    dosD.cuadro(ahora, res);
  }
  e.eventos.length = 0;
  if (l) juzgarApuesta(l);
  revisarMetas(l, nuevos);
  if (ahora - ultimoTexto > 200) { ultimoTexto = ahora; pintarLecturas(l); pintarFrase(l); pintarPiezas(res); pintarPreguntar(); pintarGpus(gs); }
  requestAnimationFrame(cuadro);
}

armar();
pintarMetas();
pintarApuesta();
ponerConversaciones(conversaciones);
if (!quieto && hayWebgl()) await iniciar3D();
else dosD = iniciar2D();
requestAnimationFrame((t) => { antes = t; cuadro(t); });

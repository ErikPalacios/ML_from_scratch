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
let escritosMostrados = 0, textoResp = '';

function armar() {
  rng = azar(semilla);
  e = nuevoEstado({ coef: D.coef, replicas: R.estado.replicas, conversaciones, reparto, presupuesto: R.motor.presupuesto, maxSeqs: R.motor.max_seqs, pausa: R.motor.pausa });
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

async function iniciar3D() {
  cargando.hidden = false;
  try {
    const { crearEscena } = await import('./escena.js');
    escena = crearEscena(lienzo, D, { alTocar: (info) => mostrarInfo(info, { desdeEscena: true }) });
    lienzo.classList.add('con-3d');
    vistasEl.hidden = false;
    $('[data-toca]').hidden = false;
    window.__arma3d = escena;          // para tools/check.mjs
  } catch (err) {
    console.warn('[arma] sin escena 3D, se queda el 2D:', err && err.message);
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
  globitoCuerpo.innerHTML = `<p class="globito__t">${$('dt', fuente).innerHTML}</p><p>${$('dd', fuente).innerHTML}</p>`;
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
    for (let k = escritosMostrados; k < l.escritos; k++) txt += D.respuesta[k % D.respuesta.length];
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
  relojSim.previousElementSibling.textContent = 'simulación';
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
function ponerConversaciones(n) {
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
const ponerReloj = (v) => { reloj.poner(v); $$('[data-reloj]').forEach((x) => x.setAttribute('aria-pressed', String(Number(x.dataset.reloj) === v))); };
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
  const nuevos = medir(med, e.eventos, D.coef.No);
  const res = resumenReplicas(e);
  const l = lecturaTu(e);
  pintarPantalla(l);
  if (escena) escena.cuadro(e, e.eventos, ahora, { velocidad: reloj.velocidad, conversaciones, reparto, resumen: res, respuesta: textoResp, estadoTu: sinEtiquetas(estadoPan.innerHTML) });
  else if (dosD) {
    for (const ev of e.eventos) if (ev.tipo === 'llega' && !ev.tu && reloj.velocidad <= 10) dosD.lanzar(ev);
    dosD.cuadro(ahora, res);
  }
  e.eventos.length = 0;
  if (l) juzgarApuesta(l);
  revisarMetas(l, nuevos);
  if (ahora - ultimoTexto > 200) { ultimoTexto = ahora; pintarLecturas(l); pintarFrase(l); pintarPiezas(res); pintarPreguntar(); }
  requestAnimationFrame(cuadro);
}

armar();
pintarMetas();
pintarApuesta();
ponerConversaciones(conversaciones);
if (!quieto && hayWebgl()) await iniciar3D();
else dosD = iniciar2D();
requestAnimationFrame((t) => { antes = t; cuadro(t); });

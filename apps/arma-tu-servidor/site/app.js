// «Arma tu servidor» en el navegador: anima un reto con el mismo motor que prueban las pruebas de node.
// La página ya trae todo dibujado (texto, SVG inicial, cuentas, tabla del p95); esto prende los controles, corre el
// motor con su reloj y actualiza el flujo, la pantalla, las lecturas, la frase de estado, las metas y la apuesta.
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
let escritosMostrados = 0;

function armar() {
  rng = azar(semilla);
  e = nuevoEstado({ coef: D.coef, replicas: R.estado.replicas, conversaciones, reparto, presupuesto: R.motor.presupuesto, maxSeqs: R.motor.max_seqs, pausa: R.motor.pausa });
  calentar(e, rng, conversaciones > 1 ? R.motor.calentar_s : 0);
  nuevoMedidor();
  limpiarPantalla();
  fichas.replaceChildren();
}
function nuevoMedidor() { med = crearMedidor({ ttftVacio: D.ttftVacio, espera_s: R.metas.find((m) => m.id === 'fila').cuando.espera_s, lento_tok_s: R.lento_tok_s, desde: e ? e.t : 0 }); }

// ------------------------------------------------------------ el flujo: el SVG de diagram.js, la capa de réplicas y las fichas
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

function lanzarFicha(ev) {
  if (quieto || reloj.velocidad >= 600 || enVuelo.length > 24) return;
  const a = ruta('personas>balanceador'), b = ruta(`balanceador>r${ev.replica}`);
  if (!a || !b) return;
  const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
  c.setAttribute('r', ev.tu ? 6 : 4.5);
  c.setAttribute('class', `ficha${ev.tu ? ' is-tu' : ''}`);
  fichas.appendChild(c);
  enVuelo.push({ c, a, b, la: a.getTotalLength(), lb: b.getTotalLength(), t0: performance.now(), dur: reloj.velocidad >= 10 ? 450 : 900 });
}
function moverFichas(ahora) {
  for (let i = enVuelo.length - 1; i >= 0; i--) {
    const f = enVuelo[i], u = (ahora - f.t0) / f.dur;
    if (u >= 1) { f.c.remove(); enVuelo.splice(i, 1); continue; }
    const tot = f.la + f.lb, d = u * tot;
    const p = d <= f.la ? f.a.getPointAtLength(d) : f.b.getPointAtLength(d - f.la);
    f.c.setAttribute('cx', p.x.toFixed(1)); f.c.setAttribute('cy', p.y.toFixed(1));
  }
}

// ------------------------------------------------------------ la pantalla
const respEl = $('[data-pantalla-resp]'), estadoPan = $('[data-pantalla-estado]');
function limpiarPantalla() {
  escritosMostrados = 0;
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
    escritosMostrados = l.escritos;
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
  const E = TX.escenario;
  const html = res.map((s, i) => `<li>${llenar(E.replica_texto, { n: i + 1, fila: s.fila, lee: s.lee === null ? E.replica_no_lee : llenar(E.replica_lee, { pct: `${Math.round(s.lee * 100)} %` }), escriben: s.escriben })}</li>`).join('');
  if (piezasEl.innerHTML !== html) piezasEl.innerHTML = html;
}

// ------------------------------------------------------------ metas y apuesta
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
  if (apuesta) apMsg.innerHTML = llenar(TX.apuesta.elegiste, { opcion: $(`[data-apuesta="${apuesta}"]`).textContent });
  else apMsg.textContent = '';
  $('[data-accion="preguntar"]').disabled = !apuesta || (e && e.tu && e.tu.fin === null);
}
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
rango.addEventListener('input', () => { conversaciones = Number(rango.value); $('[data-out="conversaciones"]').textContent = conversaciones; armar(); pintarApuesta(); });
$$('[data-reparto]').forEach((b) => b.addEventListener('click', () => {
  reparto = b.dataset.reparto; e.reparto = reparto; nuevoMedidor();
  $$('[data-reparto]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
  $('[data-reparto-texto]').textContent = reparto === 'azar' ? TX.escenario.balanceador_azar.replace(/<[^>]+>/g, '') : TX.escenario.balanceador_ocupada.replace(/<[^>]+>/g, '');
}));
$$('[data-reloj]').forEach((b) => b.addEventListener('click', () => { reloj.poner(Number(b.dataset.reloj)); $$('[data-reloj]').forEach((x) => x.setAttribute('aria-pressed', String(x === b))); }));
$('[data-accion="preguntar"]').addEventListener('click', () => {
  if (e.tu && e.tu.fin === null) return;
  limpiarPantalla(); respEl.textContent = '';
  if (reloj.velocidad === 0) { reloj.poner(1); $$('[data-reloj]').forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.reloj === '1'))); }
  const ev = preguntar(e, rng);
  lanzarFicha({ replica: ev.replica, tu: true });
  e.eventos = e.eventos.filter((x) => !(x.tipo === 'llega' && x.tu));
  pintarApuesta();
});
$('[data-accion="otra"]').addEventListener('click', () => { semilla += 1; guardar('semilla', semilla); armar(); pintarApuesta(); });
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
  for (const ev of e.eventos) if (ev.tipo === 'llega' && !ev.tu && reloj.velocidad <= 10) lanzarFicha(ev);
  e.eventos.length = 0;
  moverFichas(ahora);
  const res = resumenReplicas(e);
  const nuevoSvg = capaReplicas(D.cajas, res, D.vista);
  if (capa.outerHTML !== nuevoSvg) { const tmp = document.createElementNS('http://www.w3.org/2000/svg', 'g'); tmp.innerHTML = nuevoSvg; const g = tmp.firstChild; capa.replaceWith(g); capa = g; svg.appendChild(fichas); }
  const l = lecturaTu(e);
  pintarPantalla(l);
  if (l) juzgarApuesta(l);
  revisarMetas(l, nuevos);
  if (ahora - ultimoTexto > 200) { ultimoTexto = ahora; pintarLecturas(l); pintarFrase(l); pintarPiezas(res); pintarApuesta(); }
  requestAnimationFrame(cuadro);
}

armar();
pintarMetas();
pintarApuesta();
if (apuesta) apMsg.innerHTML = llenar(TX.apuesta.elegiste, { opcion: $(`[data-apuesta="${apuesta}"]`).textContent });
requestAnimationFrame((t) => { antes = t; cuadro(t); });

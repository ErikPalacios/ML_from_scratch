// «El modelo gigante» (simulador 16, parte A): el panel «Córrele el modelo». Un modelo de los grandes en una caja de 8
// GPUs (el DGX B200 o el DGX B300). Las cuentas son las de la calculadora «Corre tu modelo» (motor/gigante.mjs sobre
// motor/modelo.mjs, con las tablas horneadas de /calculadora/tablas.json): este panel solo las pinta.
//   - parada 1, «Una caja»: la memoria de cada GPU (los pesos, el KV de las conversaciones, lo que ya no cabe), en HTML
//     (se ve sin WebGL) y en la escena (columnas sobre cada GPU del DGX, site/dgx.js: gigante());
//   - parada 2, «Los expertos»: qué parte de los expertos despiertan las conversaciones del mismo paso (una rejilla de
//     una capa, sorteada con semilla: un ejemplo; la cuenta es la del valor esperado) y la banda de la velocidad.
// La precarga: /simuladores/modelo-gigante/?desde=tu-modelo&calc=<la consulta de «Corre tu modelo»>&equipo=…&b=…
// trae tu modelo (también uno tuyo, por su ficha compacta) con tu formato y tu contexto, la caja del resultado y tus
// conversaciones a la vez; la caja de arriba lo dice y lleva de vuelta con tus respuestas.
import * as GI from './motor/gigante.mjs';
import { deConsulta } from './motor/guia.mjs';
import { urlVolver } from './precarga.js';

const T = await fetch(new URL('./calculadora/tablas.json', import.meta.url)).then((r) => (r.ok ? r.json() : null)).catch(() => null);

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const num = (x, d = 0) => (x === null || x === undefined || !Number.isFinite(x) ? '—' : x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }));
const llenar = (t, o) => Object.entries(o).reduce((s, [k, v]) => s.split(`{${k}}`).join(v ?? ''), t || '');
const negritas = (s) => s.replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>');
const gb = (x) => `${num(x, x < 10 ? 2 : x < 100 ? 1 : 0)} GB`;
const tok = (x) => `${num(x, x < 100 ? 1 : 0)} tokens/s`;
const pct = (x) => `${num(100 * x)} %`;

export function crearCorrer(D, { guardar, recordar }) {
  const TX = D.textos, N = D.nombres, I = D.inicial, CLAVE = `gigante-${D.id}`;
  if (!T) { const f = $('[data-g-frase]'); if (f) f.innerHTML = negritas(TX.sin_tablas); return { activar() {}, conEscena() {}, poner() {}, pintar() {} }; }
  const TM = T.tu_modelo, CATALOGO = new Set(TM.modelos.map((m) => m.id));
  const SEL = { equipo: D.equipos, formato: D.formatos, kv_bits: [16, 8], parada: ['caja', 'expertos'] };
  const NUMS = new Set(['kv_bits', 'contexto', 'b']);
  const valor = (a, v) => (NUMS.has(a) ? Number(v) : v);
  const valido = (a, v) => (a === 'modelo' ? CATALOGO.has(v) || (v === '__tu' && !!tuyo) : a === 'contexto' ? Number.isInteger(v) && v >= 1 : a === 'b' ? Number.isInteger(v) && v >= 1 && v <= 4096 : SEL[a] && SEL[a].some((x) => String(x) === String(v)));
  // tu modelo (si vino de «Corre tu modelo» y no es del catálogo): sus respuestas, tal cual las leyó la calculadora
  let tuyo = null;
  const est = { ...I };
  const guardado = recordar(CLAVE, null) || {};
  for (const [a, v] of Object.entries(guardado)) if (a in I && a !== 'modelo' && valido(a, valor(a, v))) est[a] = valor(a, v);
  if (guardado.modelo && CATALOGO.has(guardado.modelo)) est.modelo = guardado.modelo;
  const metas = new Set(recordar(`${CLAVE}-metas`, []).filter((k) => D.metas.includes(k)));
  let escena = null, activo = false, vistaPuesta = null, ultimo = null, escenario = null;
  const vistos = { formato_no: null };

  // ---------------------------------------------------------------- la precarga desde «Corre tu modelo»
  const precarga = [];
  const q = new URLSearchParams(location.search);
  if (q.get('desde') === 'tu-modelo' && q.has('calc')) {
    const P = TX.precarga;
    const { r: r0 } = deConsulta(T, `?tarea=modelo&${new URLSearchParams(q.get('calc')).toString()}`);
    // lo que no viene en la consulta es lo típico de la calculadora (su enlace permanente solo lleva lo que cambiaste)
    const tip = Object.fromEntries(TM.preguntas.filter((x) => ['modelo', 'formato', 'contexto', 'kv_bits'].includes(x.id)).map((x) => [x.id, x.tipico]));
    const r = { ...(r0.ficha ? { ...tip, modelo: undefined } : tip), ...r0 };
    if (r.modelo && CATALOGO.has(r.modelo)) { est.modelo = r.modelo; precarga.push(llenar(P.modelo, { m: esc(TM.modelos.find((m) => m.id === r.modelo).nombre) })); }
    else if (r.ficha) { tuyo = r; est.modelo = '__tu'; precarga.push(llenar(P.tuyo, { m: esc(r.nombre || TX.sin_nombre) })); }
    if (r.formato && SEL.formato.includes(r.formato)) { est.formato = r.formato; if (r.formato !== 'nativo') precarga.push(llenar(P.formato, { f: N.formatos[r.formato] })); }
    if (r.contexto) { est.contexto = Math.round(r.contexto); if (r0.contexto) precarga.push(llenar(P.contexto, { n: num(est.contexto) })); }
    if (r.kv_bits && SEL.kv_bits.includes(Number(r.kv_bits))) est.kv_bits = Number(r.kv_bits);
    const eq = q.get('equipo'), caja = GI.cajaDe(eq);
    if (caja) { est.equipo = caja; precarga.push(llenar(caja === eq ? P.equipo : P.equipo_r, { e: N.equipos[caja] })); }
    if (eq && (!caja || caja !== eq)) precarga.push(TX.precarga.parte_b);
    const b = Number(q.get('b'));
    if (Number.isFinite(b) && b >= 1) { est.b = Math.min(4096, Math.ceil(b - 1e-9)); precarga.push(llenar(P.b, { n: num(est.b) })); }
    est.parada = 'caja';
    if (!tuyo) guardar(CLAVE, est);
  }
  // la consulta de la caja: el modelo del catálogo o el tuyo, con lo que dicen los controles
  const respuestas = () => (est.modelo === '__tu' && tuyo ? { ...tuyo, formato: est.formato, contexto: est.contexto, kv_bits: est.kv_bits } : { modelo: est.modelo, formato: est.formato, contexto: est.contexto, kv_bits: est.kv_bits });
  const correr = (e = est) => GI.caja(T, e === est ? respuestas() : { ...respuestas(), ...(e.modelo !== '__tu' ? { modelo: e.modelo } : {}), formato: e.formato, contexto: e.contexto, kv_bits: e.kv_bits }, { equipo: e.equipo, b: e.b });

  // ---------------------------------------------------------------- los controles
  const poner = (a, v) => {
    v = valor(a, v);
    if (!valido(a, v)) return;
    est[a] = v; if (a !== 'parada') escenario = null;
    guardar(CLAVE, est.modelo === '__tu' ? { ...est, modelo: I.modelo } : est);
    pintar();
  };
  for (const a of Object.keys(SEL)) $$(`button[data-g-${a}]`).forEach((b) => { b.disabled = false; b.addEventListener('click', () => poner(a, b.getAttribute(`data-g-${a}`))); });
  const sel = $('[data-g-modelo]');
  if (tuyo) sel.insertAdjacentHTML('afterbegin', `<option value="__tu">${esc(llenar(TX.tu_opcion, { m: tuyo.nombre || TX.sin_nombre }))}</option>`);
  sel.disabled = false;
  sel.addEventListener('change', () => poner('modelo', sel.value));
  const rCtx = $('[data-g-contexto]'), rB = $('[data-g-b]');
  rCtx.disabled = false; rB.disabled = false;
  rCtx.addEventListener('input', () => poner('contexto', D.contextos[Number(rCtx.value)]));
  rB.addEventListener('input', () => poner('b', D.conversaciones[Number(rB.value)]));
  $$('[data-g-mas]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => {
    // del valor de ahora al paso siguiente de la lista (si vino uno exacto de la calculadora, al de al lado)
    const L = D.conversaciones, d = Number(b.dataset.gMas);
    const sig = d > 0 ? L.find((x) => x > est.b) : [...L].reverse().find((x) => x < est.b);
    if (sig) poner('b', sig);
  }); });
  $$('[data-g-escenario]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => {
    const k = b.dataset.gEscenario;
    Object.assign(est, I, k === 'inicial' ? {} : D.escenarios[k]);
    escenario = k;
    guardar(CLAVE, est);
    pintar();
  }); });
  $$('[data-g-apuesta-o]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => {
    $$('[data-g-apuesta-o]').forEach((x) => { x.setAttribute('aria-pressed', String(x === b)); x.classList.toggle('is-correcta', Number(x.dataset.gApuestaO) === D.apuesta.respuesta); });
    $('[data-g-apuesta-r]').hidden = false;
  }); });

  // ---------------------------------------------------------------- pintar
  const frase = $('[data-g-frase]'), nota = $('[data-g-nota]'), estado = $('[data-g-estado]'), pant = $('[data-g-pantalla]');
  const lect = (k, v, cl, n) => { const el = $(`[data-g-lect="${k}"]`); if (!el) return; el.className = `lectura lectura--${cl}`; $('[data-valor]', el).innerHTML = v; $('[data-nota]', el).innerHTML = n ?? ''; };
  function pintarColumnas(r) {
    $('[data-g-cols]').innerHTML = r.gpus.map((x, g) => {
      if (x.copia === null) return `<li class="gg-col is-libre" data-g-col="${g}"><span class="gg-col__b"></span><span class="gg-col__n">${g}</span></li>`;
      const h = (v) => `${Math.max(0, Math.min(100, (100 * v) / x.total)).toFixed(1)}%`;
      const pp = x.pesos + x.prog, ocupa = pp + x.kv, u = x.util;
      return `<li class="gg-col${ocupa > u ? ' is-rebasa' : ''}" data-g-col="${g}" title="${esc(`${gb(pp)} + ${gb(x.kv)} / ${gb(u)}`)}"><span class="gg-col__b"><i class="gg-col__p" style="height:${h(Math.min(pp, u))}"></i><i class="gg-col__k" style="height:${h(Math.max(0, Math.min(ocupa, u) - Math.min(pp, u)))}"></i><i class="gg-col__r" style="height:${h(Math.max(0, Math.min(ocupa, x.total) - u))}"></i><i class="gg-col__u" style="bottom:${h(u)}"></i></span><span class="gg-col__n">${g}</span></li>`;
    }).join('');
  }
  function pintarExpertos(r) {
    const caja = $('[data-g-exp]');
    caja.hidden = est.parada !== 'expertos';
    if (caja.hidden) return;
    const rej = $('[data-g-rejilla]'), notaE = $('[data-g-exp-nota]'), X = TX.exp;
    if (!r.moe) { rej.innerHTML = ''; rej.hidden = true; notaE.innerHTML = negritas(llenar(X.denso, { m: esc(r.modelo.nombre), leido: gb(r.pesos.gb / r.n) })); return; }
    const E = r.moe.expertos, prend = GI.sorteo(E, r.moe.por_token, r.bop, 7);
    rej.hidden = false;
    rej.style.setProperty('--gg-cols', String(E > 256 ? 32 : E > 64 ? 16 : 8));
    rej.innerHTML = Array.from(prend, (p) => `<i${p ? ' class="is-on"' : ''}></i>`).join('');
    const prendidos = prend.reduce((a, x) => a + x, 0);
    notaE.innerHTML = negritas(llenar(X.nota, { b: num(r.bop), k: num(r.moe.por_token), E: num(E), enc: num(r.moe.encendidos), frac: pct(r.moe.frac), sorteo: num(prendidos), leido: gb(r.moe.leido_gb), fijo: gb(r.moe.fijo_gb), leido1: gb(r.moe.leido1_gb) }));
  }
  function pintar() {
    for (const a of Object.keys(SEL)) $$(`button[data-g-${a}]`).forEach((b) => b.setAttribute('aria-pressed', String(b.getAttribute(`data-g-${a}`) === String(est[a]))));
    $$('[data-g-escenario]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.gEscenario === escenario)));
    $$('[data-g-sec]').forEach((s) => { s.hidden = s.dataset.gSec !== est.parada; });
    sel.value = est.modelo;
    rCtx.value = String(D.contextos.indexOf(GI.cercano(D.contextos, est.contexto)));
    rB.value = String(D.conversaciones.indexOf(GI.cercano(D.conversaciones, est.b)));
    $('[data-g-out="contexto"]').textContent = num(est.contexto);
    $('[data-g-out="b"]').textContent = num(est.b);
    let r;
    try { r = correr(); } catch (e) { frase.innerHTML = negritas(llenar(TX.error, { e: esc(e.message) })); frase.className = 'correr__cabe is-mal'; return; }
    ultimo = r;
    const ids = r.fallas.map((f) => f.id), noCabe = ids.includes('pesos') || ids.includes('receta') || ids.includes('contexto');
    // las lecturas
    const pp = r.pesos_gpu + r.prog_gpu;
    lect('pesos', gb(pp), pp > r.util_gpu ? 'rojo' : pp > 0.8 * r.util_gpu ? 'ambar' : 'verde', `${N.de} ${gb(r.util_gpu)}`);
    lect('kv', gb(r.kv_gb), r.kv_gb > Math.max(0, r.libre_gpu * r.n) ? 'rojo' : 'verde', `${num(r.contexto)} tokens${r.kv_sin_dato ? ` · ${TX.piso}` : ''}`);
    lect('caben', num(r.caben), r.caben < 1 ? 'rojo' : r.esperan > 0 ? 'ambar' : 'verde', `${r.copias > 1 ? `${num(r.bmem)} × ${num(r.copias)} · ` : ''}${N.pides} ${num(r.b)}`);
    lect('velocidad', r.banda ? tok(r.banda.esperado) : '—', !r.banda ? 'rojo' : ids.includes('lenta') ? 'ambar' : 'verde', r.banda ? `${tok(r.banda.piso)} – ${tok(r.banda.techo)}` : TX.sin_velocidad);
    lect('expertos', r.moe ? pct(r.moe.frac) : '—', 'verde', r.moe ? `${num(r.moe.encendidos)} / ${num(r.moe.expertos)}` : TX.denso_corto);
    pintarColumnas(r);
    pintarExpertos(r);
    // la frase: lo primero que falla, o cómo va
    const PQ = TX.porque;
    const porque = (f) => f.id === 'contexto' ? llenar(PQ.contexto, { c: num(f.valor), max: num(f.max) })
      : f.id === 'receta' ? llenar(PQ.receta, { min: num(f.minimo), gpus: num(f.gpus), motor: TX.motores[f.motor] || esc(f.motor) })
      : f.id === 'pesos' ? llenar(PQ.pesos, { pg: gb(f.pesos_gpu + r.prog_gpu), util: gb(f.util) })
      : f.id === 'una_conversacion' ? llenar(PQ.una_conversacion, { kv: gb(f.kv), libre: gb(Math.max(0, r.libre_gpu * r.n)) })
      : f.id === 'cabezas' ? llenar(PQ.cabezas, { q: num(f.q), n: num(f.n) })
      : f.id === 'esperan' ? llenar(PQ.esperan, { e: num(f.esperan), caben: num(f.caben), b: num(r.b) })
      : f.id === 'lenta' ? llenar(PQ.lenta, { v: tok(f.v), meta: tok(f.meta) })
      : '';
    const txt = !r.fallas.length || (r.fallas.length === 1 && ids[0] === 'lenta')
      ? llenar(r.copias > 1 ? TX.frase.ok_copias : TX.frase.ok, { m: esc(r.modelo.nombre), e: N.equipos[est.equipo], n: num(r.n), c: num(r.copias), b: num(r.b), caben: num(r.caben), vel: r.banda ? tok(r.banda.esperado) : '—' })
      : '';
    frase.innerHTML = negritas([txt, ...r.fallas.map(porque)].filter(Boolean).join(' '));
    frase.className = `correr__cabe ${noCabe || r.caben < 1 ? 'is-mal' : r.fallas.length ? 'is-cuidado' : 'is-bien'}`;
    // las notas: de dónde sale cada número
    const NT = TX.notas, notas = [];
    if (!noCabe) notas.push(llenar(r.copias > 1 ? NT.copias : NT.tp, { n: num(r.n), c: num(r.copias) }));
    if (r.receta && !ids.includes('receta')) notas.push(llenar(NT.receta, { min: num(r.receta.gpus), motor: TX.motores[r.receta.motor] || esc(r.receta.motor) }));
    if (r.banda) notas.push(NT.banda);
    if (r.medicion) notas.push(llenar(NT.medicion, { v: tok(r.medicion.tok_s), fecha: esc(r.medicion.fecha || '') }));
    else if (r.banda) notas.push(NT.sin_medicion);
    if (r.kv_sin_dato) notas.push(NT.kv_piso);
    if (!r.pesos.publicado) notas.push(NT.estimado);
    if (est.modelo === '__tu') notas.push(NT.tuyo);
    nota.innerHTML = negritas(notas.join(' '));
    // la consola
    const PT = TX.pantalla;
    const dentro = r.dentro.reduce((a, x) => a + x, 0);
    pant.textContent = noCabe || r.caben < 1 ? llenar(PT.no_cabe, { m: r.modelo.nombre }) : llenar(PT.linea, { dentro: num(dentro), esperan: num(r.esperan), vel: r.banda ? tok(r.banda.esperado) : '—' });
    estado.textContent = noCabe || r.caben < 1 ? TX.estados.no_cabe : ids.includes('esperan') ? TX.estados.esperan : ids.includes('lenta') ? TX.estados.lenta : TX.estados.ok;
    // la escena: las columnas sobre cada GPU
    if (escena && escena.gigante) {
      const peor = r.gpus.reduce((a, x, g) => (x.copia !== null && (x.pesos + x.prog + x.kv) / x.util > a.u ? { u: (x.pesos + x.prog + x.kv) / x.util, g } : a), { u: -1, g: 0 });
      const etq = { texto: llenar(TX.etq.gpu, { pct: num(100 * Math.max(0, peor.u)) }), clase: peor.u > 1 ? 'is-rojo' : peor.u > 0.85 ? 'is-ambar' : '', gpu: peor.g };
      escena.gigante(activo ? { gpus: r.gpus.map((x) => (x.copia === null ? null : { pesos: x.pesos + x.prog, kv: x.kv, util: x.util, total: x.total })), etiqueta: etq, nvlink: r.n > 1 && !noCabe } : null);
      if (activo && escena.vista && vistaPuesta !== 'gpus') { vistaPuesta = 'gpus'; escena.vista('gpus'); $$('[data-vista]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.vista === 'gpus'))); }
    }
    revisarMetas(r);
  }

  // ---------------------------------------------------------------- las metas (opcionales)
  function revisarMetas(r) {
    const e = est, ids = r.fallas.map((f) => f.id), cabe = r.cabe && r.caben >= 1 && !ids.includes('receta') && !ids.includes('contexto');
    if (e.contexto >= 1048576 && cabe) cumplir('millon');
    if (ids.includes('pesos') && e.formato !== 'nativo') vistos.formato_no = e.modelo; else if (vistos.formato_no === e.modelo && cabe) cumplir('formato');
    if (ids.includes('esperan')) cumplir('espera');
    if (e.modelo === 'kimi_k3' && e.equipo === 'dgx_b300' && cabe) cumplir('kimi');
    if (e.parada === 'expertos' && r.moe && r.moe.frac > 0.9) cumplir('expertos');
    if (e.kv_bits === 8 && cabe && e.contexto >= 1048576 && e.b >= 16 && !ids.includes('esperan')) cumplir('kv8');
  }
  function cumplir(k) {
    if (!D.metas.includes(k) || metas.has(k)) return;
    metas.add(k); guardar(`${CLAVE}-metas`, [...metas]); pintarMetas();
  }
  function pintarMetas() {
    $$('[data-g-meta]').forEach((li) => li.classList.toggle('is-hecha', metas.has(li.dataset.gMeta)));
    const n = $('[data-g-metas-n]'); if (n) n.textContent = D.contador.replace('{n}', String(metas.size)).replace('{total}', String(D.metas.length));
  }

  // la caja de la precarga, con la vuelta a «Corre tu modelo» con tus respuestas
  if (precarga.length) {
    const p = $('[data-precarga]'), volver = D.precarga ? urlVolver(D.precarga, q) : null;
    p.innerHTML = `<p class="precarga__t">${negritas(llenar(D.precarga.tx.frase_modelo, { lista: precarga.join('; ') }))}</p><p class="precarga__e">${D.precarga.tx.escenario}${volver ? ` <a class="precarga__v" href="${esc(volver)}" data-precarga-volver>← ${D.precarga.tx.volver_modelo}</a>` : ''}</p>`;
    p.hidden = false;
  }
  pintarMetas();
  pintar();
  const api = {
    activar: (on) => { activo = on; vistaPuesta = null; pintar(); },
    conEscena: (t) => { escena = t; vistaPuesta = null; pintar(); },
    poner, pintar,
    get est() { return { ...est }; }, get metas() { return [...metas]; }, get ultimo() { return ultimo; }, get precarga() { return [...precarga]; },
  };
  window.__gigante = api;          // para tools/check.mjs
  return api;
}

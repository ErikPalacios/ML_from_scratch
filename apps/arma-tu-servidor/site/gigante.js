// «El modelo gigante» (simulador 16): el panel «Córrele el modelo». Un modelo de los grandes en una caja de 8 GPUs (el
// DGX B200 o el DGX B300), en varias cajas o en un rack NVL72. Las cuentas son las de la calculadora «Corre tu modelo» (motor/gigante.mjs sobre
// motor/modelo.mjs, con las tablas horneadas de /calculadora/tablas.json): este panel solo las pinta.
//   - parada 1, «Una caja»: la memoria de cada GPU (los pesos, el KV de las conversaciones, lo que ya no cabe), en HTML
//     (se ve sin WebGL) y en la escena (columnas sobre cada GPU del DGX, site/dgx.js: gigante());
//   - parada 2, «Los expertos»: qué parte de los expertos despiertan las conversaciones del mismo paso (una rejilla de
//     una capa, sorteada con semilla: un ejemplo; la cuenta es la del valor esperado) y la banda de la velocidad;
//   - parada 3, «Dos cajas»: una copia en 2, 4 u 8 DGX (por capas, por expertos o cada capa entre todas) y lo que cuesta
//     cruzar la fibra en cada token (motor/gigante.mjs: dosCajas, con el cable de la calculadora);
//   - parada 4, «Se cae una»: la GPU 3 se cae y se apaga su copia entera; cuánto tarda en volver y cuánto cuesta N+1;
//   - parada 5, «El rack»: un GB200 o GB300 NVL72, 72 GPUs en un solo NVLink, con su luz.
// La precarga: /simuladores/modelo-gigante/?desde=tu-modelo&calc=<la consulta de «Corre tu modelo»>&equipo=…&b=…
// (&s=…&nodos=…&rep=… si el resultado lleva varios servidores) trae tu modelo (también uno tuyo, por su ficha compacta)
// con tu formato y tu contexto, el equipo del resultado en la parada que le toca (GI.paradaDe) y tus conversaciones a la
// vez; la caja de arriba lo dice y lleva de vuelta con tus respuestas.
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
const ms = (x) => (x * 1000 < 0.1 ? `${num(x * 1e6, 1)} µs` : `${num(x * 1000, x * 1000 < 10 ? 2 : 1)} ms`);
const seg = (x) => `${num(x, x < 10 ? 1 : 0)} s`;
const kw = (x) => `${num(x, Number.isInteger(x) ? 0 : 1)} kW`;
const gbs = (x) => `${num(x, Number.isInteger(x) ? 0 : 1)} GB/s`;
const usd = (x) => `US$${num(x)}`;

export function crearCorrer(D, { guardar, recordar }) {
  const TX = D.textos, N = D.nombres, I = D.inicial, CLAVE = `gigante-${D.id}`;
  if (!T) { const f = $('[data-g-frase]'); if (f) f.innerHTML = negritas(TX.sin_tablas); return { activar() {}, conEscena() {}, poner() {}, pintar() {} }; }
  const TM = T.tu_modelo, CATALOGO = new Set(TM.modelos.map((m) => m.id));
  const SEL = { equipo: D.equipos, formato: D.formatos, kv_bits: [16, 8], parada: D.paradas || GI.PARADAS, reparto: D.repartos || GI.REPARTOS, servidores: D.servidores || GI.SERVIDORES, montaje: D.montajes || GI.MONTAJES, rack: D.racks || GI.RACKS };
  const NUMS = new Set(['kv_bits', 'contexto', 'b', 'servidores']);
  const valor = (a, v) => (NUMS.has(a) ? Number(v) : v);
  // (los servidores: los botones son 2, 4 y 8; la precarga trae los de tu resultado, de 2 a 8)
  const valido = (a, v) => (a === 'modelo' ? CATALOGO.has(v) || (v === '__tu' && !!tuyo) : a === 'contexto' ? Number.isInteger(v) && v >= 1 : a === 'b' ? Number.isInteger(v) && v >= 1 && v <= 4096 : a === 'servidores' ? Number.isInteger(v) && v >= 2 && v <= 8 : SEL[a] && SEL[a].some((x) => String(x) === String(v)));
  // los hechos de la parte B (con su fuente, en la tabla «Los números»): el valor de cada uno
  const H = Object.fromEntries((D.hechos_b || []).map((h) => [h.id, h.valor]));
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
    // el equipo del resultado abre su parada: un DGX, «Una caja»; una copia en varios, «Dos cajas»; una copia en cada
    // uno, «Se cae una» con N+1; un rack NVL72, «El rack»
    const nq = (k) => { const x = Number(q.get(k)); return Number.isInteger(x) && x >= 1 ? x : null; };
    const pd = GI.paradaDe(q.get('equipo'), { s: nq('s'), nodos: nq('nodos') });
    est.parada = 'caja';
    if (pd && pd.parada === 'caja') { est.equipo = pd.equipo; precarga.push(llenar(P.equipo, { e: N.equipos[pd.equipo] })); }
    else if (pd && pd.parada === 'rack') { est.parada = 'rack'; est.rack = pd.rack; precarga.push(llenar(P.rack, { e: N.racks[pd.rack] })); }
    else if (pd && pd.parada === 'dos') {
      Object.assign(est, { parada: 'dos', equipo: pd.equipo, servidores: pd.servidores });
      if (SEL.reparto.includes(q.get('rep'))) est.reparto = q.get('rep');
      precarga.push(llenar(P.dos, { s: num(pd.servidores), e: N.equipos[pd.equipo], rep: N.repartos[est.reparto] }));
      if (pd.copias > 1) precarga.push(llenar(P.dos_copias, { c: num(pd.copias) }));
    } else if (pd && pd.parada === 'cae') {
      Object.assign(est, { parada: 'cae', equipo: pd.equipo, montaje: 'n1' });
      precarga.push(llenar(P.n1, { e: N.equipos[pd.equipo] }));
      if (pd.redondeo) precarga.push(llenar(P.n1_r, { n: num(pd.redondeo.nodos) }));
    }
    const b = Number(q.get('b'));
    if (Number.isFinite(b) && b >= 1) { est.b = Math.min(4096, Math.ceil(b - 1e-9)); precarga.push(llenar(P.b, { n: num(est.b) })); }
    if (!tuyo) guardar(CLAVE, est);
  }
  // la consulta de la caja: el modelo del catálogo o el tuyo, con lo que dicen los controles
  const respuestas = () => (est.modelo === '__tu' && tuyo ? { ...tuyo, formato: est.formato, contexto: est.contexto, kv_bits: est.kv_bits } : { modelo: est.modelo, formato: est.formato, contexto: est.contexto, kv_bits: est.kv_bits });
  // cada parada con su cuenta (las mismas que tools/build.mjs: correrG)
  const correr = (e = est) => {
    const r = e === est ? respuestas() : { ...respuestas(), ...(e.modelo !== '__tu' ? { modelo: e.modelo } : {}), formato: e.formato, contexto: e.contexto, kv_bits: e.kv_bits };
    return e.parada === 'dos' ? GI.dosCajas(T, r, { caja: e.equipo, servidores: e.servidores, reparto: e.reparto, b: e.b })
      : e.parada === 'cae' ? GI.seCae(T, r, { montaje: e.montaje, caja: e.equipo, reparto: e.reparto, b: e.b })
      : e.parada === 'rack' ? GI.rack(T, r, { equipo: e.rack, b: e.b })
      : GI.caja(T, r, { equipo: e.equipo, b: e.b });
  };
  // lo que se ve en cada parada: data-g-para="caja expertos dos …" (cae-dos: «Se cae una» con una copia en dos cajas)
  const seVe = (el) => { const ps = el.dataset.gPara.split(' '); return ps.includes(est.parada) || ps.includes(`${est.parada}-${est.montaje}`); };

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
    const p0 = est.parada;
    Object.assign(est, I, k === 'inicial' ? {} : D.escenarios[k]);
    // (los de la parte A sirven en «Una caja» y en «Los expertos»: no te sacan de la que estás)
    if (!(k !== 'inicial' && D.escenarios[k].parada) && ['caja', 'expertos'].includes(p0)) est.parada = p0;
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
  // la tarjeta de la luz y el lienzo dicen el DGX B200: con otra caja, otras cajas o el rack, se cambian (y se regresan)
  const hudE = $('.energia-hud p'), secE = $('[aria-labelledby="en2-t"]'), lienzo = $('[data-lienzo]');
  const orig = { hud: hudE ? hudE.innerHTML : '', aria: lienzo ? lienzo.getAttribute('aria-label') : '' };
  let notaE = null;
  if (secE) { notaE = document.createElement('p'); notaE.className = 'nota'; notaE.dataset.gEnergia = ''; notaE.hidden = true; $('.tabla-envoltura', secE)?.after(notaE); }
  const col = (x, g) => {
    if (x.copia === null || x.caida) return `<li class="gg-col is-libre${x.caida ? ' is-caida' : ''}${g === ultimo?.gpu_caida && x.caida ? ' is-cae' : ''}" data-g-col="${g}"><span class="gg-col__b"></span><span class="gg-col__n">${g}</span></li>`;
    const h = (v) => `${Math.max(0, Math.min(100, (100 * v) / x.total)).toFixed(1)}%`;
    const pp = x.pesos + x.prog, ocupa = pp + x.kv, u = x.util;
    return `<li class="gg-col${ocupa > u ? ' is-rebasa' : ''}" data-g-col="${g}" title="${esc(`${gb(pp)} + ${gb(x.kv)} / ${gb(u)}`)}"><span class="gg-col__b"><i class="gg-col__p" style="height:${h(Math.min(pp, u))}"></i><i class="gg-col__k" style="height:${h(Math.max(0, Math.min(ocupa, u) - Math.min(pp, u)))}"></i><i class="gg-col__r" style="height:${h(Math.max(0, Math.min(ocupa, x.total) - u))}"></i><i class="gg-col__u" style="bottom:${h(u)}"></i></span><span class="gg-col__n">${g}</span></li>`;
  };
  // las columnas, agrupadas por caja (8 GPUs) o por bandeja del rack (4); entre la caja 1 y la 2, la fibra
  function pintarColumnas(r) {
    const por = r.rack ? 4 : 8, grupos = [];
    for (let i = 0; i < r.gpus.length; i += por) grupos.push(r.gpus.slice(i, i + por).map((x, j) => col(x, i + j)));
    const cajas = $('[data-g-cols]'), varias = !r.rack && grupos.length > 1;
    cajas.className = `gg-cajas${r.rack ? ' gg-cajas--rack' : grupos.length > 2 ? ' gg-cajas--muchas' : ''}`;
    const fibra = r.servidores > 1 && r.cable ? `<p class="gg-fibra">${esc(llenar(TX.fibra, { g: gbs(r.equipo.red_gbs) }))}</p>` : '';
    cajas.innerHTML = grupos.map((g, i) => `<div class="gg-caja${r.rack ? ' gg-caja--bandeja' : ''}">${varias ? `<p class="gg-caja__t">${esc(llenar(TX.caja_n, { n: num(i + 1) }))}</p>` : ''}<ol class="gg-cols">${g.join('')}</ol></div>${i === 0 && grupos.length === 2 ? fibra : ''}`).join('') + (grupos.length > 2 ? fibra : '');
  }
  function pintarExpertos(r) {
    const caja = $('[data-g-exp]');
    caja.hidden = est.parada !== 'expertos';
    if (caja.hidden) return;
    const rej = $('[data-g-rejilla]'), notaX = $('[data-g-exp-nota]'), X = TX.exp;
    if (!r.moe) { rej.innerHTML = ''; rej.hidden = true; notaX.innerHTML = negritas(llenar(X.denso, { m: esc(r.modelo.nombre), leido: gb(r.pesos.gb / r.n) })); return; }
    const E = r.moe.expertos, prend = GI.sorteo(E, r.moe.por_token, r.bop, 7);
    rej.hidden = false;
    rej.style.setProperty('--gg-cols', String(E > 256 ? 32 : E > 64 ? 16 : 8));
    rej.innerHTML = Array.from(prend, (p) => `<i${p ? ' class="is-on"' : ''}></i>`).join('');
    const prendidos = prend.reduce((a, x) => a + x, 0);
    notaX.innerHTML = negritas(llenar(X.nota, { b: num(r.bop), k: num(r.moe.por_token), E: num(E), enc: num(r.moe.encendidos), frac: pct(r.moe.frac), sorteo: num(prendidos), leido: gb(r.moe.leido_gb), fijo: gb(r.moe.fijo_gb), leido1: gb(r.moe.leido1_gb) }));
  }
  // el comando de la consola en «Dos cajas»: cómo se lo pides a vLLM
  const comando = (r) => r.reparto === 'tp_pp' ? `vllm serve --tensor-parallel-size 8 --pipeline-parallel-size ${r.servidores}`
    : r.reparto === 'ep' ? `vllm serve --tensor-parallel-size ${r.n} --enable-expert-parallel` : `vllm serve --tensor-parallel-size ${r.n}`;
  // la luz: la tarjeta de arriba y una nota bajo la tabla «La luz» (que es la del DGX B200 por dentro)
  function pintarEnergia(r, noCabe) {
    const EN = TX.energia, p = est.parada;
    const txt = p === 'rack' ? llenar(EN.rack, { e: N.racks[est.rack], kw: kw(r.kw) })
      : (p === 'dos' || (p === 'cae' && est.montaje === 'dos')) && !noCabe ? llenar(EN.dos, { s: num(r.servidores), kw: kw(r.kw), kw1: kw(r.equipo.kw) })
      : est.equipo === 'dgx_b300' ? llenar(EN.b300, { kw: kw(H.kw_b300), f: num(H.fuentes_b300) })
      : null;
    if (hudE) hudE.innerHTML = txt ? negritas(txt) : orig.hud;
    if (notaE) { notaE.hidden = !txt; notaE.innerHTML = txt ? negritas(llenar(EN.tabla, { txt })) : ''; }
    const A = TX.aria;
    const aria = p === 'rack' ? llenar(A.rack, { n: num(r.gpus.length) }) : p === 'cae' ? A.cae : p === 'dos' ? A.dos : est.equipo === 'dgx_b300' ? A.b300 : null;
    if (lienzo) lienzo.setAttribute('aria-label', aria || orig.aria);
  }
  function pintar() {
    for (const a of Object.keys(SEL)) $$(`button[data-g-${a}]`).forEach((b) => b.setAttribute('aria-pressed', String(b.getAttribute(`data-g-${a}`) === String(est[a]))));
    $$('[data-g-escenario]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.gEscenario === escenario)));
    $$('[data-g-sec]').forEach((s) => { s.hidden = s.dataset.gSec !== est.parada; });
    $$('[data-g-para]').forEach((el) => { el.hidden = !seVe(el); });
    sel.value = est.modelo;
    rCtx.value = String(D.contextos.indexOf(GI.cercano(D.contextos, est.contexto)));
    rB.value = String(D.conversaciones.indexOf(GI.cercano(D.conversaciones, est.b)));
    $('[data-g-out="contexto"]').textContent = num(est.contexto);
    $('[data-g-out="b"]').textContent = num(est.b);
    let r;
    try { r = correr(); } catch (e) { frase.innerHTML = negritas(llenar(TX.error, { e: esc(e.message) })); frase.className = 'correr__cabe is-mal'; return; }
    ultimo = r;
    const P = est.parada, ids = r.fallas.map((f) => f.id), noCabe = ['pesos', 'receta', 'contexto', 'reparto'].some((k) => ids.includes(k));
    const mal = noCabe || r.caben < 1, cae = P === 'cae' && r.arranca;
    const vel = r.banda ? tok(r.banda.esperado) : '—';
    // las lecturas (las de cada parada; las demás, escondidas)
    const pp = r.pesos_gpu + r.prog_gpu;
    lect('pesos', gb(pp), pp > r.util_gpu ? 'rojo' : pp > 0.8 * r.util_gpu ? 'ambar' : 'verde', `${N.de} ${gb(r.util_gpu)}`);
    lect('kv', gb(r.kv_gb), r.kv_gb > Math.max(0, r.libre_gpu * r.n) ? 'rojo' : 'verde', `${num(r.contexto)} tokens${r.kv_sin_dato ? ` · ${TX.piso}` : ''}`);
    lect('caben', num(r.caben), r.caben < 1 ? 'rojo' : r.esperan > 0 ? 'ambar' : 'verde', `${r.copias > 1 ? `${num(r.bmem)} × ${num(r.copias)} · ` : ''}${N.pides} ${num(r.b)}`);
    lect('velocidad', vel, !r.banda ? 'rojo' : ids.includes('lenta') ? 'ambar' : 'verde', r.banda ? `${tok(r.banda.piso)} – ${tok(r.banda.techo)}` : TX.sin_velocidad);
    lect('expertos', r.moe ? pct(r.moe.frac) : '—', 'verde', r.moe ? `${num(r.moe.encendidos)} / ${num(r.moe.expertos)}` : TX.denso_corto);
    const LN = TX.ln;
    if (r.cable && r.cable.veces !== undefined) lect('cable', ms(r.cable.paso), r.cable.paso > 0.5 * (1 / Math.max(r.banda ? r.banda.esperado : 1, 1e-9)) ? 'ambar' : 'verde', llenar(LN.cable, { v: num(r.cable.veces), a: `${num(r.cable.alfa_us)} µs` }));
    else lect('cable', '—', 'verde', '');
    if (r.una) lect('una_caja', r.una.cabe && r.una.banda ? tok(r.una.banda.esperado) : '—', r.una.cabe ? 'verde' : 'rojo', r.una.cabe ? llenar(LN.una_si, { caben: num(r.una.caben) }) : LN.una_no);
    if (P === 'cae') {
      lect('caida', cae ? num(r.caida.cortadas) : '—', !cae ? 'rojo' : r.caida.sigue ? 'ambar' : 'rojo', cae ? llenar(r.caida.sigue ? LN.caida_sigue : LN.caida_nada, { q: num(r.caida.quedan), de: num(r.caida.de) }) : '');
      lect('vuelve', r.vuelve.u2 ? seg(r.vuelve.u2.s) : '—', 'ambar', r.vuelve.red ? llenar(LN.vuelve, { red: seg(r.vuelve.red.s) }) : '');
      if (est.montaje === 'n1') lect('n1', '✓', 'verde', LN.n1_ya);
      else lect('n1', r.n1.kw ? kw(r.n1.kw) : '—', 'ambar', llenar(LN.n1, { k: num(r.n1.cajas), e: N.equipos[est.equipo] }));
    }
    if (P === 'rack') {
      lect('luz', kw(r.kw), 'ambar', LN.luz);
      lect('nvlink', gbs(r.nvlink_gbs), 'verde', llenar(LN.nvlink, { n: num(r.gpus.length) }));
    }
    pintarColumnas(r);
    pintarExpertos(r);
    // la frase: lo primero que falla, o cómo va
    const PQ = TX.porque;
    const porque = (f) => f.id === 'contexto' ? llenar(PQ.contexto, { c: num(f.valor), max: num(f.max) })
      : f.id === 'receta' ? llenar(PQ.receta, { min: num(f.minimo), gpus: num(f.gpus), motor: TX.motores[f.motor] || esc(f.motor) })
      : f.id === 'reparto' ? (f.reparto === 'ep' && !f.moe ? llenar(PQ.reparto_ep, { m: esc(r.modelo.nombre) }) : llenar(PQ.reparto_motor, { motor: TX.motores[f.motor] || esc(f.motor || '') }))
      : f.id === 'pesos' ? llenar(PQ.pesos, { pg: gb(f.pesos_gpu + r.prog_gpu), util: gb(f.util) })
      : f.id === 'una_conversacion' ? llenar(PQ.una_conversacion, { kv: gb(f.kv), libre: gb(Math.max(0, r.libre_gpu * r.n)) })
      : f.id === 'cabezas' ? llenar(PQ.cabezas, { q: num(f.q), n: num(f.n) })
      : f.id === 'esperan' ? llenar(PQ.esperan, { e: num(f.esperan), caben: num(f.caben), b: num(r.b) })
      : f.id === 'lenta' ? llenar(PQ.lenta, { v: tok(f.v), meta: tok(f.meta) })
      : '';
    const va = !r.fallas.length || (r.fallas.length === 1 && ids[0] === 'lenta');
    const F = TX.frase, base = { m: esc(r.modelo.nombre), n: num(r.n), c: num(r.copias), b: num(r.b), caben: num(r.caben), vel };
    let txt = '';
    if (cae) txt = r.caida.sigue ? llenar(F.cae_sigue, { g: num(r.gpu_caida), cortadas: num(r.caida.cortadas), q: num(r.caida.quedan), de: num(r.caida.de), cd: num(r.caida.caben_despues) })
      : llenar(F.cae_nada, { g: num(r.gpu_caida), cortadas: num(r.caida.cortadas), t: r.vuelve.u2 ? seg(r.vuelve.u2.s) : '—' });
    else if (va && P === 'dos') txt = llenar(F.dos, { ...base, s: num(r.servidores), rep: N.repartos[r.reparto] });
    else if (va && P === 'rack') txt = llenar(F.rack, { ...base, e: N.racks[est.rack], g: num(r.gpus.length) });
    else if (va) txt = llenar(r.copias > 1 ? F.ok_copias : F.ok, { ...base, e: N.equipos[r.equipo && N.equipos[r.equipo.id] ? r.equipo.id : est.equipo] });
    // (si se cayó y además falta algo, se dice; las que ya no importan con la copia caída, no)
    const fallas = cae ? r.fallas.filter((f) => ['esperan', 'lenta'].includes(f.id) === false) : r.fallas;
    frase.innerHTML = negritas([txt, ...fallas.map(porque)].filter(Boolean).join(' '));
    frase.className = `correr__cabe ${mal || (cae && !r.caida.sigue) ? 'is-mal' : r.fallas.length || cae ? 'is-cuidado' : 'is-bien'}`;
    // las notas: de dónde sale cada número
    const NT = TX.notas, notas = [];
    if (P === 'dos' && r.cable && !noCabe) {
      const nv = est.equipo === 'dgx_b300' ? H.nvlink_b300 : H.nvlink_b200;
      notas.push(llenar(NT.cable, { v: num(r.cable.veces), rep: N.repartos[r.reparto], g: gbs(r.equipo.red_gbs), nv: nv ? gbs(nv / 2) : '—' }));
      notas.push(llenar(NT.leccion, { b: num(r.bop), paso: ms(r.cable.paso), lat: ms(r.cable.latencia), v: num(r.cable.veces), anc: ms(r.cable.ancho) }));
      notas.push(llenar(NT.alfa, { a: `${num(r.cable.alfa_us)} µs` }));
      notas.push(NT.memoria);
    } else if (P === 'rack' && !noCabe) {
      notas.push(llenar(NT.rack, { g: num(r.gpus.length), nv: gbs(r.nvlink_gbs), kw: kw(r.kw) }));
      if (r.reparto === 'ep') notas.push(NT.rack_ep);
      if (r.libres > 0) notas.push(llenar(NT.rack_libres, { l: num(r.libres), n: num(r.n), g: num(r.gpus.length) }));
      notas.push(NT.escena_rack);
    } else if (P === 'cae') {
      if (r.arranca) {
        notas.push(llenar(NT.vuelve, { gb: gb(r.vuelve.parte_gb), u2: r.vuelve.u2 ? seg(r.vuelve.u2.s) : '—', red: r.vuelve.red ? seg(r.vuelve.red.s) : '—' }));
        if (r.vuelve.caminos_b200) notas.push(NT.vuelve_b300);
      }
      const pr = r.n1.precio_usd ? llenar(NT.precio, { usd: usd(r.n1.precio_usd) }) : r.n1.sin_precio ? NT.sin_precio : '';
      notas.push(est.montaje === 'n1' ? NT.n1_ya : llenar(r.n1.cajas > 1 ? NT.n1_varias : NT.n1_una, { k: num(r.n1.cajas), kw: r.n1.kw ? kw(r.n1.kw) : '—', p: pr }));
    } else if (!noCabe) notas.push(llenar(r.copias > 1 ? NT.copias : NT.tp, { n: num(r.n), c: num(r.copias) }));
    if (r.receta && !ids.includes('receta') && ['caja', 'expertos'].includes(P)) notas.push(llenar(NT.receta, { min: num(r.receta.gpus), motor: TX.motores[r.receta.motor] || esc(r.receta.motor) }));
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
    pant.textContent = mal ? llenar(PT.no_cabe, { m: r.modelo.nombre })
      : cae ? llenar(PT.cae, { g: num(r.gpu_caida), c: num(r.caida.copia + 1), q: num(r.caida.quedan) })
      : P === 'dos' ? llenar(PT.dos, { cmd: comando(r), dentro: num(dentro), esperan: num(r.esperan), vel })
      : llenar(PT.linea, { dentro: num(dentro), esperan: num(r.esperan), vel });
    estado.textContent = mal ? TX.estados.no_cabe : cae ? (r.caida.sigue ? TX.estados.caida : TX.estados.sin_servicio) : ids.includes('esperan') ? TX.estados.esperan : ids.includes('lenta') ? TX.estados.lenta : TX.estados.ok;
    pintarEnergia(r, noCabe);
    // la escena: las columnas sobre cada GPU de la primera caja; en «Dos cajas», la fibra hacia la otra; en «Se cae
    // una», la GPU 3 en rojo; en «El rack», el NVLink (el rack entero se ve en las columnas)
    if (escena && escena.gigante) {
      const ocho = r.gpus.slice(0, 8);
      const peor = ocho.reduce((a, x, g) => (x.copia !== null && !x.caida && (x.pesos + x.prog + x.kv) / x.util > a.u ? { u: (x.pesos + x.prog + x.kv) / x.util, g } : a), { u: -1, g: 0 });
      const etq = peor.u < 0 ? null : { texto: llenar(TX.etq.gpu, { pct: num(100 * Math.max(0, peor.u)) }), clase: peor.u > 1 ? 'is-rojo' : peor.u > 0.85 ? 'is-ambar' : '', gpu: peor.g };
      const gpus = ocho.map((x) => (x.copia === null || x.caida ? null : { pesos: x.pesos + x.prog, kv: x.kv, util: x.util, total: x.total }));
      const ET = TX.etq;
      const s = P === 'rack' ? { columnas: false, cam: { ids: ['nvlink', 'nvswitch'], hacia: 'ambos', mueve: !mal, etiqueta: { donde: 'nvswitch', texto: llenar(ET.rack, { n: num(r.gpus.length) }) } } }
        : P === 'dos' && !mal ? { gpus, etiqueta: etq, cam: { ids: ['nvlink', 'nvswitch', 'pcie_red_0', 'pcie_red_1', 'cx7', 'densilink_0', 'densilink_1', 'osfp', 'red_osfp_0', 'red_osfp_1'], cuello: ['red_osfp_0', 'red_osfp_1'], hacia: 'ambos', mueve: true, etiqueta: { donde: 'red_osfp_0', texto: llenar(ET.fibra, { g: gbs(r.equipo.red_gbs) }), clase: 'is-ambar' } } }
        : cae ? { gpus, etiqueta: null, cam: { ids: [], caidos: ['gpu_caida'], mueve: false, etiqueta: { donde: 'gpu_caida', texto: llenar(ET.caida, { g: num(r.gpu_caida) }), clase: 'is-rojo' } } }
        : { gpus, etiqueta: etq, nvlink: r.n > 1 && !noCabe };
      escena.gigante(activo ? s : null);
      const v = P === 'dos' || P === 'rack' ? 'adentro' : 'gpus';
      if (activo && escena.vista && vistaPuesta !== v) { vistaPuesta = v; escena.vista(v); $$('[data-vista]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.vista === v))); }
    }
    revisarMetas(r);
  }

  // ---------------------------------------------------------------- las metas (opcionales)
  function revisarMetas(r) {
    const e = est, ids = r.fallas.map((f) => f.id), cabe = r.cabe && r.caben >= 1 && !['receta', 'contexto', 'reparto'].some((k) => ids.includes(k));
    if (e.contexto >= 1048576 && cabe) cumplir('millon');
    if (ids.includes('pesos') && e.formato !== 'nativo') vistos.formato_no = e.modelo; else if (vistos.formato_no === e.modelo && cabe) cumplir('formato');
    if (ids.includes('esperan')) cumplir('espera');
    if (e.modelo === 'kimi_k3' && e.equipo === 'dgx_b300' && ['caja', 'expertos'].includes(e.parada) && cabe) cumplir('kimi');
    if (e.parada === 'expertos' && r.moe && r.moe.frac > 0.9) cumplir('expertos');
    if (e.kv_bits === 8 && cabe && e.contexto >= 1048576 && e.b >= 16 && !ids.includes('esperan')) cumplir('kv8');
    if (e.parada === 'dos' && e.modelo === 'kimi_k3' && e.equipo === 'dgx_b200' && cabe) cumplir('dos');
    if (e.parada === 'cae' && r.arranca && r.caida.sigue) cumplir('n1');
    if (e.parada === 'rack' && e.modelo === 'ergo' && e.formato === 'bf16' && cabe) cumplir('rack');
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

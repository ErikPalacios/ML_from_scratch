// «Visión en tiempo real» (simulador 15): el panel «Hazla trabajar». N cámaras mandan video a una Jetson del borde o a
// un servidor 4U con T4 o L4; las cuentas son de motor/camaras.mjs (las de la calculadora, con el lote y el tracker), con
// los números de content/calculadora/vision.json (D, del build). Las lecturas dicen cómo va cada etapa, la barra parte
// la latencia por cuadro, y la escena (vision.js) hace correr los cuadros, apila la fila y tira en rojo los que se
// pierden. Los escenarios ponen un estado completo; las metas son opcionales.
// La precarga: /simuladores/vision/?camaras=…&fps=… (y resolucion, codec, fps_cam, modelo, red, dias, tracker, equipo,
// gpus, teselas, reid) viene de la calculadora; lo continuo se redondea a las opciones del simulador y la página lo dice.
// La parte B (fase 7B): el presupuesto PoE del switch, el NVR, las teselas, el re-ID (sin medición), la fila cerca del
// tope (un modelo M/D/1, aparte) y más de un servidor 4U cuando no caben las tarjetas.
import { flujo, OPCIONES, cercano } from './motor/camaras.mjs';
import { urlVolver } from './precarga.js';

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const num = (x, d = 0) => (x === null || x === undefined || !Number.isFinite(x) ? '∞' : x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }));
const llenar = (t, o) => Object.entries(o).reduce((s, [k, v]) => s.split(`{${k}}`).join(v ?? ''), t || '');
const negritas = (s) => s.replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>');
const VISTA = { jetson: 'borde', gpu: 'cuarto' };

export function crearCorrer(D, { quieto, guardar, recordar }) {
  const TX = D.textos, N = D.nombres, I = D.inicial, CLAVE = `vision-${D.id}`, U = TX.unidades;
  const cuadros = (x) => `${num(x)} ${U.cuadros}`;
  const ms = (x) => (Number.isFinite(x) ? `${num(x)} ms` : '∞');
  const mbps = (x) => `${num(x, x < 10 ? 1 : 0)} Mbps`;
  const tb = (x) => `${num(x, x < 10 ? 1 : 0)} TB`;
  const dias = (x) => `${num(x, x < 10 ? 1 : 0)} ${U.dias}`;
  const pct = (u) => (Number.isFinite(u) ? num(100 * u) : '∞');
  // lo que aparta el switch más lleno contra su presupuesto (× cuántos switches, si hay más de uno)
  const poeW = (r) => `${num(r.poe.dem, 1)} / ${num(r.poe.cap)} W${r.poe.switches > 1 ? ` × ${num(r.poe.switches)}` : ''}`;
  // los controles con opciones (los números se comparan como números)
  const SEL = { equipo: D.orden, gpus: Array.from({ length: D.max_gpus }, (_, i) => i + 1), ...OPCIONES };
  const NUMS = new Set(['gpus', 'fps_cam', 'fps', 'lote', 'red', 'dias', 'disco_tb']);
  const valor = (a, v) => (NUMS.has(a) ? Number(v) : v);
  const valido = (a, v) => (a === 'camaras' ? Number.isInteger(v) && v >= 1 && v <= D.camaras_max : SEL[a] && SEL[a].some((x) => String(x) === String(v)));
  const est = { ...I };
  const guardado = recordar(CLAVE, null) || {};
  for (const [a, v] of Object.entries(guardado)) if (a in I && a !== 'latencia_ms' && a !== 'grabar' && valido(a, valor(a, v))) est[a] = valor(a, v);
  const metas = new Set(recordar(`${CLAVE}-metas`, []).filter((k) => D.metas.includes(k)));
  let escena = null, activo = false, vistaPuesta = null, ultimo = null, escenario = null;
  const vistos = { dec_gpu_libre: false, inf30: false, lote_tarde: false, k4: false, disco_lleno: 0, poe: 0 };

  // ---------------------------------------------------------------- la precarga desde la calculadora
  const precarga = [];
  {
    const q = new URLSearchParams(location.search);
    const P = TX.precarga;
    if (q.has('camaras')) {
      const de = Number(q.get('camaras'));
      if (Number.isFinite(de) && de > 0) { const a = Math.max(1, Math.min(D.camaras_max, Math.round(de))); est.camaras = a; precarga.push(a === de ? llenar(P.camaras, { n: num(a) }) : llenar(P.camaras_r, { de: num(de, Number.isInteger(de) ? 0 : 1), a: num(a) })); }
    }
    if (q.has('fps')) {
      const de = Number(q.get('fps'));
      if (Number.isFinite(de) && de > 0) { const a = cercano(OPCIONES.fps, de); est.fps = a; precarga.push(a === de ? llenar(P.fps, { n: num(a) }) : llenar(P.fps_r, { de: num(de, Number.isInteger(de) ? 0 : 1), a: num(a) })); }
    }
    for (const a of ['resolucion', 'codec', 'modelo', 'tracker', 'teselas', 'reid']) if (q.has(a) && valido(a, q.get(a))) est[a] = q.get(a);
    for (const a of ['fps_cam', 'red', 'dias']) if (q.has(a) && Number.isFinite(Number(q.get(a)))) est[a] = cercano(OPCIONES[a], Number(q.get(a)));
    if (q.has('equipo') && valido('equipo', q.get('equipo'))) {
      est.equipo = q.get('equipo');
      est.gpus = q.has('gpus') && valido('gpus', Number(q.get('gpus'))) ? Number(q.get('gpus')) : 1;
      precarga.push(llenar(P.equipo, { e: `${N.equipos[est.equipo]}${D.equipos[est.equipo].tipo === 'gpu' && est.gpus > 1 ? ` × ${est.gpus}` : ''}` }));
    }
    if (precarga.length) guardar(CLAVE, est);
  }

  // ---------------------------------------------------------------- los controles
  const poner = (a, v) => {
    v = valor(a, v);
    if (!valido(a, v)) return;
    est[a] = v; escenario = null;
    guardar(CLAVE, est);
    pintar();
  };
  for (const a of Object.keys(SEL)) $$(`[data-v-${a}]`).forEach((b) => { if (b.tagName !== 'BUTTON') return; b.disabled = false; b.addEventListener('click', () => poner(a, b.getAttribute(`data-v-${a}`))); });
  const rango = $('[data-v-camaras]');
  rango.disabled = false;
  rango.addEventListener('input', () => poner('camaras', Number(rango.value)));
  $$('[data-v-mas]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => poner('camaras', Math.max(1, Math.min(D.camaras_max, est.camaras + Number(b.dataset.vMas))))); });
  $$('[data-v-escenario]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => {
    const k = b.dataset.vEscenario;
    Object.assign(est, I, k === 'inicial' ? {} : D.fallas[k]);
    escenario = k;
    guardar(CLAVE, est);
    pintar();
  }); });
  $$('[data-v-apuesta-o]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => {
    $$('[data-v-apuesta-o]').forEach((x) => { x.setAttribute('aria-pressed', String(x === b)); x.classList.toggle('is-correcta', Number(x.dataset.vApuestaO) === D.apuesta.respuesta); });
    $('[data-v-apuesta-r]').hidden = false;
  }); });

  // ---------------------------------------------------------------- pintar
  const frase = $('[data-v-frase]'), nota = $('[data-v-nota]'), estado = $('[data-v-estado]'), pant = $('[data-v-pantalla]');
  const lect = (k, v, cl, n) => { const el = $(`[data-v-lect="${k}"]`); if (!el) return; el.className = `lectura lectura--${cl}`; $('[data-valor]', el).innerHTML = v; $('[data-nota]', el).innerHTML = n ?? ''; };
  const clase = (u) => (u > 1 ? 'rojo' : u > 0.8 ? 'ambar' : 'verde');
  function pintarEtapas(r) {
    const fila = (id, uso, txt) => `<li class="caminos__tramo vision__etapa${uso > 1 ? ' is-caido' : uso > 0.8 ? ' is-cuello' : ''}" data-v-etapa="${id}"><span class="caminos__tn">${N.etapas[id]}</span><span class="caminos__tb"><i style="width:${uso === null ? 100 : Math.max(3, Math.min(100, 100 * (Number.isFinite(uso) ? uso : 1))).toFixed(1)}%"${uso === null ? ' class="is-cruza"' : ''}></i></span><span class="caminos__tv">${txt}</span></li>`;
    $('[data-v-etapas]').innerHTML = [
      fila('poe', r.poe.uso, poeW(r)),
      fila('red', r.red_uso, `${mbps(r.red_dem)} / ${mbps(r.red_cap)}`),
      fila('decodificar', r.dec_uso, `${pct(r.dec_uso)} %`),
      fila('preparar', null, `${num(r.reescala, 1)} → 1`),
      fila('inferir', r.inf_cap ? r.inf_llega / r.inf_cap : Infinity, `${pct(r.inf_cap ? r.inf_llega / r.inf_cap : Infinity)} %`),
      fila('grabar', r.disco_uso, `${tb(r.disco_dem)} / ${num(r.disco_cap)} TB`),
      ...(r.nvr ? [fila('nvr', r.nvr.uso, `${mbps(r.nvr.mbps)} / ${mbps(r.nvr.mbps_cap)}`)] : []),
    ].join('');
  }
  function pintarLat(r) {
    const meta = est.latencia_ms ?? I.latencia_ms, tot = Math.max(meta, Number.isFinite(r.lat_fila) ? r.lat_fila : Number.isFinite(r.lat_sin_fila) ? r.lat_sin_fila : meta) * 1.08;
    const segs = { dec: r.t_dec, espera: r.t_espera, inf: r.t_inf, trk: r.t_trk, fila: r.t_fila };
    const el = $('[data-v-lat]');
    $$('.vision__lat-s', el).forEach((s) => { const k = s.className.match(/--(\w+)/)[1]; s.style.width = `${((100 * (Number.isFinite(segs[k]) ? segs[k] : 0)) / tot).toFixed(2)}%`; });
    $('.vision__lat-meta', el).style.left = `${((100 * meta) / tot).toFixed(2)}%`;
  }
  function pintar() {
    for (const a of Object.keys(SEL)) $$(`button[data-v-${a}]`).forEach((b) => b.setAttribute('aria-pressed', String(b.getAttribute(`data-v-${a}`) === String(est[a]))));
    $$('[data-v-escenario]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.vEscenario === escenario)));
    rango.value = String(est.camaras); $('[data-v-out="camaras"]').textContent = num(est.camaras);
    const E = D.equipos[est.equipo], esGpu = E.tipo === 'gpu';
    $('[data-v-solo-gpus]').hidden = !esGpu;
    const r = flujo(D, { ...est, latencia_ms: I.latencia_ms, grabar: true, gpus: esGpu ? est.gpus : 1 });
    ultimo = r;
    const gpu = r.inf_cap ? r.inf_llega / r.inf_cap : Infinity;   // lo que la GPU hace con lo que le llega (si el decodificador tira, le llega menos)
    // las lecturas
    lect('decodificar', `${pct(r.dec_uso)} %`, clase(r.dec_uso), `${cuadros(r.dec_dem)} / ${cuadros(r.dec_cap)}`);
    lect('inferir', `${pct(gpu)} %`, clase(gpu), `${cuadros(r.inf_llega)} / ${cuadros(r.inf_cap)}`);
    lect('latencia', ms(r.lat), !Number.isFinite(r.lat) || r.lat > I.latencia_ms ? 'rojo' : r.lat > 0.8 * I.latencia_ms ? 'ambar' : 'verde', `${TX.meta} ${ms(I.latencia_ms)}`);
    lect('disco', dias(r.dias_caben), clase(r.disco_uso), `${TX.pides} ${dias(est.dias)}`);
    lect('poe', `${num(r.poe.prenden)} / ${num(est.camaras)}`, r.poe.apagadas ? 'rojo' : clase(r.poe.uso), poeW(r));
    pintarLat(r);
    pintarEtapas(r);
    // la frase: lo primero que falla o lo más apretado
    const P = TX.porque;
    const porque = (f) => f === 'decodificar' ? llenar(P.decodificar, { dem: cuadros(r.dec_dem), cap: cuadros(r.dec_cap), inf: pct(gpu) })
      : f === 'inferir' ? llenar(P.inferir, { dem: cuadros(r.inf_llega), cap: cuadros(r.inf_cap) })
      : f === 'latencia' ? llenar(P.latencia, { lat: ms(r.lat), meta: ms(I.latencia_ms), espera: ms(r.t_espera) })
      : f === 'red' ? llenar(P.red, { dem: mbps(r.red_dem), cap: mbps(r.red_cap) })
      : f === 'disco' ? llenar(P.disco, { dias: dias(r.dias_caben), tb: `${num(r.disco_cap)} TB`, pide: dias(est.dias) })
      : f === 'poe' ? llenar(P.poe, { cap: `${num(r.poe.cap)} W`, dem: `${num(r.poe.dem, 1)} W`, prenden: num(r.poe.prenden), c: num(est.camaras) })
      : f === 'nvr' ? llenar(P.nvr, { dem: mbps(r.nvr.mbps), cap: mbps(r.nvr.mbps_cap) })
      : P[f] || f;
    const txt = !r.fallas.length ? llenar(TX.frase.ok, { c: num(est.camaras), etapa: N.etapas[r.cuello], pct: pct(r[{ red: 'red_uso', decodificar: 'dec_uso', inferir: 'inf_uso' }[r.cuello]]) }) : porque(r.fallas[0]);
    const otras = r.fallas.slice(1).filter((f) => P[f]).map(porque);
    frase.innerHTML = negritas([txt, ...otras].join(' '));
    frase.className = `correr__cabe ${r.ok ? 'is-bien' : 'is-mal'}`;
    // las notas: de dónde sale cada número
    const NT = TX.notas, notas = [r.base === 'ds' ? NT.base_ds : NT.base_piso, r.dec_piso ? NT.dec_piso : NT.dec_maximo];
    if (r.sin_medicion.includes('tracker')) notas.push(NT.sin_tracker);
    if (r.teselas > 1) notas.push(llenar(NT.teselas, { n: num(r.teselas) }));
    if (r.sin_medicion.includes('reid')) notas.push(NT.reid);
    notas.push(r.fila_modelo ? NT.fila_modelo : NT.fila_piso);
    if (r.nvr) notas.push(llenar(NT.nvr, { n: num(r.nvr.nvrs), canales: num(r.nvr.N.canales) }), ...(r.nvr.recorta ? [llenar(NT.nvr_recorta, { tb: tb(r.nvr.tb_max) })] : []));
    if (r.servidores > 1) notas.push(llenar(NT.servidores, { g: num(est.gpus), s: num(r.servidores), por: num(D.por_4u) }));
    nota.innerHTML = negritas(notas.join(' '));
    // la consola
    // (en cuadros: con teselas, cada cuadro son r.teselas inferencias)
    const k = r.teselas || 1, llegan = est.camaras * est.fps_cam, analiza = Math.min(r.inf_llega, r.inf_cap || 0) / k, pierden = Math.max(0, r.inf_dem / k - analiza);
    const PT = TX.pantalla;
    pant.textContent = `${llenar(r.sin_perder ? PT.sin_perder : PT.linea, { llegan: num(llegan), c: num(est.camaras), analiza: num(analiza), pierden: num(pierden) })} ${llenar(PT.grabando, { tbdia: tb(r.tb_dia) })}`;
    estado.textContent = r.fallas.includes('poe') ? TX.estados.poe : r.fallas.includes('nvr') ? TX.estados.nvr : !r.sin_perder ? TX.estados.pierde : r.fallas.includes('latencia') ? TX.estados.tarde : r.fallas.includes('disco') ? TX.estados.disco : TX.estados.ok;
    // la escena
    if (escena && escena.vision) {
      const et = TX.etq, etq = [];
      const u = Math.max(r.dec_uso, gpu);
      etq.push({ donde: 'equipo', texto: r.dec_uso >= gpu ? llenar(et.dec, { pct: pct(r.dec_uso) }) : llenar(et.inf, { pct: pct(gpu) }), clase: u > 1 ? 'is-rojo' : u > 0.8 ? 'is-ambar' : '' });
      if (r.red_uso > 0.5) etq.push({ donde: 'red', texto: llenar(et.red, { pct: pct(r.red_uso) }), clase: r.red_uso > 1 ? 'is-rojo' : r.red_uso > 0.8 ? 'is-ambar' : '' });
      if (r.disco_uso > 1) etq.push({ donde: 'disco', texto: llenar(et.disco, { pct: pct(r.disco_uso) }), clase: 'is-rojo' });
      else if (r.nvr && r.nvr.uso > 0.8) etq.push({ donde: 'disco', texto: llenar(et.nvr, { pct: pct(r.nvr.uso) }), clase: r.nvr.uso > 1 ? 'is-rojo' : 'is-ambar' });
      if (r.poe.apagadas) etq.push({ donde: 'poe', texto: llenar(et.poe, { n: num(r.poe.apagadas) }), clase: 'is-rojo' });
      escena.vision(activo ? { camaras: est.camaras, prenden: r.poe.prenden, graba: r.graba, destino: esGpu ? 'servidor' : 'jetson', gpus: esGpu ? est.gpus : 0, red: r.red_uso, dec: r.dec_uso, inf: gpu, disco: Math.max(r.disco_uso, r.nvr ? r.nvr.uso : 0), etiquetas: etq } : null);
      const v = VISTA[E.tipo];
      if (activo && escena.vista && vistaPuesta !== v) { vistaPuesta = v; escena.vista(v); $$('[data-vista]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.vista === v))); }
    }
    revisarMetas(r);
  }

  // ---------------------------------------------------------------- las metas (opcionales)
  function revisarMetas(r) {
    const e = est, base1080 = e.resolucion === '1080p' && e.fps_cam === 30 && e.codec === 'h264';
    if (e.equipo === 'nano' && base1080 && r.sin_perder && !flujo(D, { ...e, camaras: e.camaras + 1, latencia_ms: I.latencia_ms }).sin_perder) cumplir('caben_borde');
    if (r.fallas.includes('decodificar') && r.inf_llega / r.inf_cap < 0.5) cumplir('decodificador');
    if (e.camaras >= 40 && r.sin_perder && !r.fallas.includes('latencia')) cumplir('cuarenta');
    if (r.fallas.includes('latencia') && e.lote > 1) vistos.lote_tarde = true; else if (vistos.lote_tarde && r.sin_perder && !r.fallas.includes('latencia')) cumplir('lote');
    if (e.resolucion === '4k') cumplir('cuatro_k');
    if (e.fps === 30 && r.fallas.includes('inferir')) vistos.inf30 = true; else if (vistos.inf30 && e.fps <= 5 && r.sin_perder) cumplir('fps');
    if (r.fallas.includes('poe') && e.switch === 'chico') vistos.poe = Math.max(vistos.poe, e.camaras); else if (vistos.poe && !r.fallas.includes('poe') && e.camaras >= vistos.poe) cumplir('presupuesto');
    if (r.nvr && !r.fallas.includes('nvr')) cumplir('nvr_graba');
    if (r.servidores > 1 && r.sin_perder && !flujo(D, { ...e, gpus: D.por_4u, latencia_ms: I.latencia_ms }).sin_perder) cumplir('dos_servidores');
    if (r.fallas.includes('disco')) vistos.disco_lleno = Math.min(vistos.disco_lleno || Infinity, e.disco_tb); else if (vistos.disco_lleno && e.disco_tb <= vistos.disco_lleno && e.dias >= 30) cumplir('grabar');   // sin agregar discos
  }
  function cumplir(k) {
    if (!D.metas.includes(k) || metas.has(k)) return;
    metas.add(k); guardar(`${CLAVE}-metas`, [...metas]); pintarMetas();
  }
  function pintarMetas() {
    $$('[data-v-meta]').forEach((li) => li.classList.toggle('is-hecha', metas.has(li.dataset.vMeta)));
    const n = $('[data-v-metas-n]'); if (n) n.textContent = D.contador.replace('{n}', String(metas.size)).replace('{total}', String(D.metas.length));
  }

  // la caja de la precarga, con la vuelta a la calculadora con tus respuestas (site/precarga.js, fase 6)
  if (precarga.length) {
    const p = $('[data-precarga]'), volver = D.precarga ? urlVolver(D.precarga, new URLSearchParams(location.search)) : null;
    p.innerHTML = `<p class="precarga__t">${negritas(llenar(TX.frase.precarga, { lista: precarga.join(', ') }))}</p>${volver ? `<p class="precarga__v"><a class="btn btn--chico" href="${volver.replace(/"/g, '&quot;')}" data-precarga-volver>← ${D.precarga.tx.volver}</a></p>` : ''}`;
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
  window.__vision = api;          // para tools/check.mjs
  return api;
}

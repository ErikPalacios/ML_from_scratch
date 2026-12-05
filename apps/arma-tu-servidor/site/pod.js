// «La fila de racks» (simulador 13): el panel «Hazla trabajar». Tres paradas sobre el mismo pod:
//   - servir: el motor de turnos de siempre (motor/servidor.mjs), una réplica por GPU (128), con los casos (una pregunta
//     en cámara lenta, la hora pico normal y saturado), la cámara lenta regulable y las fallas (un servidor, un gabinete,
//     una PDU, una hoja, un spine). Cada servidor se pinta en la escena: libre, trabajando, con fila o caído;
//   - entrenar: el mismo pod como un solo trabajo; el paso (cálculo contra all-reduce por los rieles), con los rieles
//     completos o un servidor a medias, y las mismas fallas: aquí casi cualquiera lo detiene;
//   - la luz y el calor: los kW de cada gabinete contra sus PDU, A y B, un busway que se cae y el aire o el agua.
// Todas las cuentas son de motor/fila.mjs y motor/servidor.mjs; los números, de hechos con fuente (D, del build).
import { nuevoEstado, paso, preguntar, tumbar, lecturaTu, calentar } from './motor/servidor.mjs';
import { azar } from './motor/azar.mjs';
import { dominio, entrenar, energia, interrupciones, servidorDe } from './motor/fila.mjs';

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const num = (x, d = 0) => (x === null || x === undefined || !Number.isFinite(x) ? '—' : x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }));
const llenar = (t, o) => Object.entries(o).reduce((s, [k, v]) => s.split(`{${k}}`).join(v ?? ''), t || '');
const seg = (s) => (s < 10 ? `${num(s, 2)} s` : s < 90 ? `${num(s, 1)} s` : `${num(s / 60, 1)} min`);
const VISTA = { servir: 'fila', entrenar: 'red', energia: 'atras' };
const PARADAS = ['servir', 'entrenar', 'energia'];

export function crearCorrer(D, { quieto, guardar, recordar }) {
  const TX = D.textos, I = D.inicial, CLAVE = `pod-${D.id}`;
  const guardado = recordar(CLAVE, null) || {};
  const est = { ...I, ...Object.fromEntries(Object.entries(guardado).filter(([k, v]) => k in I && v !== undefined)) };
  if (!PARADAS.includes(est.parada)) est.parada = I.parada;
  if (!D.casos[est.caso]) est.caso = I.caso;
  if (!D.fallas.includes(est.falla)) est.falla = I.falla;
  if (!D.velocidades.includes(Number(est.vel))) est.vel = I.vel;
  est.vel = Number(est.vel);
  const metas = new Set(recordar(`${CLAVE}-metas`, []).filter((k) => D.metas.includes(k)));
  let escena = null, activo = false, raf = 0, antes = 0, vistaPuesta = null, e = null, rng = null, semilla = D.semilla, ultimoPinte = 0;
  let mio = null, escritos = 0, ultimoEstado = null;
  const S = D.servir;

  // ---------------------------------------------------------------- servir: arrancar el pod con el caso y la falla
  function reiniciar() {
    const c = D.casos[est.caso];
    rng = azar(semilla++);
    e = nuevoEstado({ coef: S.coef, replicas: D.nodos * D.gpus_nodo, conversaciones: 1, reparto: 'menos-ocupada', presupuesto: S.presupuesto, maxSeqs: S.max_seqs, llegadas: c.lam });
    const d = dominio(D, est.falla, est);
    for (const nd of d.nodos) for (let g = 0; g < D.gpus_nodo; g++) tumbar(e, nd * D.gpus_nodo + g, true, rng);
    if (c.lam > 0) calentar(e, rng, S.calentar_s);
    e.eventos.length = 0;
    mio = preguntar(e, rng);
    escritos = 0;
  }
  function correr(dt) {
    if (!e) reiniciar();
    paso(e, dt, rng);
    e.eventos.length = 0;
    // en «una pregunta», cuando termina, otra (para seguir viendo)
    if (mio && mio.fin !== null && est.caso === 'una' && e.t - mio.fin > S.pausa_s) { mio = preguntar(e, rng); escritos = 0; }
  }
  function cargaDe(nodo) {
    let corr = 0, fila = 0, caida = false;
    for (let g = 0; g < D.gpus_nodo; g++) { const r = e.replicas[nodo * D.gpus_nodo + g]; corr += r.corriendo.length; fila += r.espera.length; caida = caida || r.caida; }
    return { corr, fila, caida, uso: corr / (D.gpus_nodo * S.rapidas) };
  }

  // ---------------------------------------------------------------- los controles
  const ATTRS = ['parada', 'caso', 'falla', 'vel', 'rieles', 'pdu', 'ab', 'caido', 'aire'];
  const OPC = { rieles: ['bien', 'mitad'], pdu: ['grande', 'chica'], ab: ['bien', 'misma'], caido: ['nada', 'a'], aire: ['contencion', 'aire', 'denso', 'agua'] };
  for (const [k, l] of Object.entries(OPC)) if (!l.includes(est[k])) est[k] = I[k];
  const elegir = (attr, v) => {
    est[attr] = attr === 'vel' ? Number(v) : v;
    guardar(CLAVE, est);
    if (attr === 'caso' || attr === 'falla' || (attr === 'ab' && est.falla === 'pdu')) reiniciar();
    if (attr === 'caso' && v === 'una' && est.vel >= 1) est.vel = D.velocidades.find((x) => x > 0 && x < 1) || est.vel;
    revisarMetas();
    pintar(true);
    if (attr === 'parada' || attr === 'vel' || attr === 'caso') ciclo();
  };
  for (const a of ATTRS) $$(`[data-f-${a}]`).forEach((b) => { b.disabled = false; b.addEventListener('click', () => elegir(a, b.getAttribute(`data-f-${a}`))); });
  const rango = $('[data-f-lenta]');
  if (rango) { rango.disabled = false; rango.addEventListener('input', () => elegir('vel', D.lentas[Number(rango.value)])); }
  $$('[data-f-apuesta-o]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => {
    $$('[data-f-apuesta-o]').forEach((x) => { x.setAttribute('aria-pressed', String(x === b)); x.classList.toggle('is-correcta', Number(x.dataset.fApuestaO) === D.apuesta.respuesta); });
    $('[data-f-apuesta-r]').hidden = false;
  }); });

  // ---------------------------------------------------------------- pintar
  const frase = $('[data-f-frase]'), nota = $('[data-f-nota]'), estado = $('[data-f-estado]'), pant = $('[data-f-pantalla]');
  const lect = (k, v, cl, n) => { const el = $(`[data-f-lect="${k}"]`); if (!el) return; el.className = `lectura lectura--${cl}`; $('[data-valor]', el).innerHTML = v; if (n !== undefined) $('[data-nota]', el).innerHTML = n; };
  function pintar(forzar = false) {
    for (const a of ATTRS) $$(`[data-f-${a}]`).forEach((b) => b.setAttribute('aria-pressed', String(b.getAttribute(`data-f-${a}`) === String(est[a]))));
    $$('[data-f-sec]').forEach((s) => { s.hidden = !s.dataset.fSec.split(' ').includes(est.parada); });
    $$('[data-f-lects]').forEach((s) => { s.hidden = s.dataset.fLects !== est.parada; });
    if (rango) { const i = D.lentas.indexOf(est.vel); $('[data-f-lenta-caja]').hidden = !(est.vel > 0 && est.vel < 1); if (i >= 0) rango.value = String(i); $('[data-f-lenta-v]').textContent = `×${est.vel}`; }
    const s = { trafico: 0, liquido: false, etiquetas: [] };
    if (est.parada === 'servir') pintarServir(s);
    else if (est.parada === 'entrenar') pintarEntrenar(s);
    else pintarEnergia(s);
    if (escena && escena.fila) escena.fila(s);
    const v = est.parada === 'energia' && est.aire === 'agua' ? 'liquido' : VISTA[est.parada];
    if (escena && escena.vista && vistaPuesta !== v) { vistaPuesta = v; escena.vista(v); $$('[data-vista]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.vista === v))); }
    pintarMetas();
  }
  // lo que se cae con la falla elegida, en una frase
  const fraseFalla = (d, modo) => TX.falla[est.falla] ? llenar(TX.falla[est.falla][modo === 'servir' ? (est.falla === 'pdu' ? `servir_${est.ab}` : 'servir') : (est.falla === 'pdu' ? `entrenar_${est.ab}` : 'entrenar')], { n: num(d.nodos.length), gpus: num(d.perdidas), vivas: num(d.replicas), pct: num(100 * d.frac, 1) }) : '';

  function pintarServir(s) {
    if (!e) reiniciar();
    const d = dominio(D, est.falla, est), c = D.casos[est.caso];
    const vivas = d.replicas, caben = vivas * S.rapidas, aLaVez = c.lam * S.duracion_s;
    let fila = 0, corr = 0;
    const nodos = [];
    for (let k = 0; k < D.nodos; k++) { const x = cargaDe(k); fila += x.fila; corr += x.corr; nodos.push(x.caida ? 'caido' : x.fila > 0 ? 'lleno' : x.corr > 0 ? 'trabaja' : 'libre'); }
    s.nodos = nodos;
    s.switches = Array.from({ length: D.hojas + D.spines }, (_, k) => ((est.falla === 'hoja' && k === 0) || (est.falla === 'spine' && k === D.hojas) ? 'caido' : 'ok'));
    s.pdus = Array.from({ length: 10 }, (_, k) => (est.falla === 'pdu' && k === 0 ? 'caido' : 'ok'));
    s.etiquetas = D.racks_idx.map((ri, j) => ({ donde: 'rack', i: ri, texto: llenar(TX.etq.rack, { n: num(nodos.slice(j * D.por_rack, (j + 1) * D.por_rack).filter((x) => x !== 'caido').length * D.gpus_nodo) }), clase: nodos.slice(j * D.por_rack, (j + 1) * D.por_rack).some((x) => x === 'caido') ? 'is-rojo' : '' }));
    lect('servir-replicas', `${num(vivas)} <small>/ ${num(D.nodos * D.gpus_nodo)}</small>`, d.perdidas ? 'ambar' : 'verde');
    lect('servir-alavez', c.lam > 0 ? num(aLaVez) : '1', c.lam > 0 && aLaVez > caben ? 'ambar' : 'verde');
    lect('servir-caben', num(caben), c.lam > 0 && aLaVez > caben ? 'ambar' : 'verde');
    lect('servir-fila', num(fila), fila > 0 ? 'ambar' : 'verde');
    // tu pregunta: en qué GPU y servidor cae, cuánto tarda en empezar y a qué velocidad escribe
    const L = lecturaTu(e);
    if (L) {
      const sv = servidorDe(D, L.replica);
      lect('servir-tu', L.ttftListo ? seg(L.ttft) : `${seg(L.ttft)}…`, L.ttftListo && L.ttft > S.tpre * 2 ? 'ambar' : 'verde', llenar(TX.tu_donde, { gpu: num((L.replica % D.gpus_nodo) + 1), servidor: num(sv + 1), gabinete: num(Math.floor(sv / D.por_rack) + 1) }));
      lect('servir-toks', L.tokS ? `${num(L.tokS, 0)} tok/s` : '—', L.tokS && L.tokS < S.v ? 'ambar' : 'verde');
      const k = Math.min(D.respuesta.length, Math.round((L.escritos / S.respuesta) * D.respuesta.length));
      if (k !== escritos || L.estado !== ultimoEstado) { escritos = k; ultimoEstado = L.estado; pant.textContent = L.estado === 'fila' ? TX.pantalla.fila : L.estado === 'lee' ? llenar(TX.pantalla.lee, { pct: num(100 * L.leido) }) : D.respuesta.slice(0, k).join(''); }
      estado.textContent = TX.estados[L.estado] || '';
    }
    frase.innerHTML = c.lam > 0 ? llenar(aLaVez > caben ? TX.frase.saturado : TX.frase.normal, { alavez: num(aLaVez), caben: num(caben), personas: num(c.personas) }) : TX.frase.una;
    nota.innerHTML = [fraseFalla(d, 'servir'), TX.casos_nota[est.caso]].filter(Boolean).join(' ');
    if (est.caso === 'saturado' && fila > D.nodos) cumplir('saturado');
    if (est.caso === 'una' && L && L.estado === 'listo' && est.vel > 0 && est.vel < 1) cumplir('una');
  }
  function pintarEntrenar(s) {
    const d = dominio(D, est.falla, est);
    const r = entrenar(D, { rieles: est.rieles });
    const para = d.entrenar === 'se_detiene';
    s.trafico = para ? 0 : est.rieles === 'mitad' ? 0.5 : 1;
    s.nodos = Array.from({ length: D.nodos }, (_, k) => (d.nodos.includes(k) ? 'caido' : para ? 'apagado' : 'trabaja'));
    s.switches = Array.from({ length: D.hojas + D.spines }, (_, k) => ((est.falla === 'hoja' && k === 0) || (est.falla === 'spine' && k === D.hojas) ? 'caido' : 'ok'));
    s.pdus = Array.from({ length: 10 }, (_, k) => (est.falla === 'pdu' && k === 0 ? 'caido' : 'ok'));
    s.etiquetas = [{ donde: 'red', texto: para ? TX.etq.detenido : llenar(TX.etq.red, { gbs: num(r.bw_gbs) }), clase: para ? 'is-rojo' : est.rieles === 'mitad' ? 'is-ambar' : '' }];
    lect('entrenar-paso', para ? TX.detenido : seg(r.paso_s), para ? 'rojo' : 'verde');
    lect('entrenar-calculo', seg(r.comp_s), 'verde');
    lect('entrenar-cable', seg(r.comm_s), est.rieles === 'mitad' ? 'ambar' : 'verde', llenar(TX.l_m_cable, { gb: num(r.S_gb), gbs: num(r.bw_gbs) }));
    const it = interrupciones(D);
    lect('entrenar-fallas', llenar(TX.cada_dias, { d: num(it.dias_entre, 0) }), 'verde');
    const barra = $('[data-f-barra]');
    if (barra) { $('[data-f-barra-c]', barra).style.width = `${(100 * (1 - r.frac_comm)).toFixed(1)}%`; $('[data-f-barra-r]', barra).style.width = `${(100 * r.frac_comm).toFixed(1)}%`; }
    frase.innerHTML = para ? TX.frase.detenido : llenar(est.rieles === 'mitad' ? TX.frase.mitad : TX.frase.entrena, { paso: seg(r.paso_s), cable: seg(r.comm_s) });
    nota.innerHTML = fraseFalla(d, 'entrenar') || TX.nota_entrenar;
    pant.textContent = para ? TX.pantalla.nccl : TX.pantalla.entrena;
    estado.textContent = para ? TX.estados.detenido : TX.estados.entrena;
    if (est.rieles === 'mitad' && !para) cumplir('mitad');
    if (est.falla === 'hoja' && para) cumplir('hoja_entrenar');
  }
  function pintarEnergia(s) {
    const r = energia(D, { pdu: est.pdu, ab: est.ab, caido: est.caido === 'a' ? 'a' : null, aire: est.aire });
    const agua = est.aire === 'agua';
    s.liquido = agua;
    const ap = (w, pct) => (w === 0 ? 'apagado' : pct > 100 ? 'caido' : pct > 80 ? 'alto' : 'ok');
    s.pdus = Array.from({ length: 10 }, (_, k) => (k < 5 ? (est.caido === 'a' ? 'caido' : ap(r.a, r.pct_a)) : ap(r.b, r.pct_b)));
    s.nodos = Array.from({ length: D.nodos }, () => (r.apagado || r.sobre ? 'caido' : r.topado ? 'lleno' : 'trabaja'));
    s.etiquetas = agua ? [{ donde: 'liquido', texto: `${num(r.rack_w / 1000, 1)} kW`, clase: '' }] : D.racks_idx.map((ri) => ({ donde: 'rack', i: ri, texto: `${num(r.rack_w / 1000, 1)} kW`, clase: r.sobre ? 'is-rojo' : est.aire === 'denso' ? 'is-ambar' : '' }));
    lect('energia-rack', `${num(r.rack_w / 1000, 1)} kW`, r.rack_w > D.aire_limite_w && !agua ? 'rojo' : r.rack_w > D.aire_limite_w / 2 && !agua ? 'ambar' : 'verde', llenar(TX.l_m_rack, { n: num(r.gabinetes), fila: num(r.fila_w / 1000, 0) }));
    lect('energia-a', est.caido === 'a' ? TX.sin_luz : `${num(r.pct_a)} %`, est.caido === 'a' ? 'rojo' : r.pct_a > 100 ? 'rojo' : r.pct_a > 80 ? 'ambar' : 'verde', llenar(TX.l_m_pdu, { kw: num(r.a / 1000, 1), de: num(r.pdu_w / 1000, 1) }));
    lect('energia-b', `${num(r.pct_b)} %`, r.pct_b > 100 ? 'rojo' : r.pct_b > 80 ? 'ambar' : 'verde', llenar(TX.l_m_pdu, { kw: num(r.b / 1000, 1), de: num(r.pdu_w / 1000, 1) }));
    lect('energia-nodo', r.apagado ? TX.apagado : r.topado ? `${num(r.gpu_frac * 100)} %` : '100 %', r.apagado ? 'rojo' : r.topado ? 'ambar' : 'verde', llenar(TX.l_m_nodo, { f: num(r.fuentes_vivas), de: num(D.fuentes) }));
    lect('energia-aire', agua ? `${num(r.cdu_pct)} %` : `${num(r.cfm)} CFM`, agua ? (r.cdu_pct > 100 ? 'rojo' : 'verde') : est.aire === 'contencion' ? 'verde' : 'ambar', agua ? llenar(TX.l_m_cdu, { kw: num(D.liquido.cdu_w / 1000, 0), resto: num(r.aire_resto_w / 1000, 1) }) : llenar(TX.l_m_aire, { pide: num(r.cfm_kw) }));
    const k = r.sobre ? (est.pdu === 'chica' ? 'chica' : 'sobre') : est.caido === 'a' ? (r.apagado ? 'apagado' : r.topado ? 'frena' : 'aguanta') : agua ? 'agua' : est.aire === 'denso' ? 'denso' : est.aire === 'aire' ? 'mezcla' : 'bien';
    frase.innerHTML = llenar(TX.frase_energia[k], { rack: num(r.rack_w / 1000, 1), pdu: num(r.pdu_w / 1000, 1), pct: num(Math.max(r.pct_a, r.pct_b)), da: num(r.da_nodo / 1000, 1), nodo: num(D.nodo_w / 1000, 1), frac: num(100 * r.gpu_frac), n: num(r.gabinetes) });
    nota.innerHTML = TX.nota_energia[k] || '';
    pant.textContent = TX.pantalla.energia;
    estado.textContent = '';
    if (agua) cumplir('agua');
    if (est.caido === 'a' && est.ab === 'misma') cumplir('pdu_misma');
    if (est.aire === 'denso' && est.caido === 'a' && r.sobre) cumplir('denso');
  }
  function revisarMetas() {
    if (est.parada === 'servir' && est.falla === 'hoja') cumplir('hoja_servir');
  }

  // ---------------------------------------------------------------- el reloj
  function ciclo() {
    cancelAnimationFrame(raf);
    if (!activo || est.parada !== 'servir' || !est.vel) { pintar(); return; }
    antes = performance.now();
    const tick = (ahora) => {
      const dt = Math.min(0.25, (ahora - antes) / 1000) * est.vel; antes = ahora;
      correr(dt);
      if (ahora - ultimoPinte > 120 || quieto) { ultimoPinte = ahora; pintar(); }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
  }
  // ---------------------------------------------------------------- las metas (opcionales)
  function cumplir(k) {
    if (!D.metas.includes(k) || metas.has(k)) return;
    metas.add(k); guardar(`${CLAVE}-metas`, [...metas]); pintarMetas();
  }
  function pintarMetas() {
    $$('[data-f-meta]').forEach((li) => li.classList.toggle('is-hecha', metas.has(li.dataset.fMeta)));
    const n = $('[data-f-metas-n]'); if (n) n.textContent = D.contador.replace('{n}', String(metas.size)).replace('{total}', String(D.metas.length));
  }

  revisarMetas();
  pintar();
  const api = {
    activar: (on) => { activo = on; if (on) vistaPuesta = null; else if (escena && escena.fila) escena.fila({ etiquetas: [] }); if (on) ciclo(); else cancelAnimationFrame(raf); },
    conEscena: (t) => { escena = t; vistaPuesta = null; pintar(); },
    elegir, pintar, correr: (dt) => { correr(dt); pintar(); },
    get est() { return { ...est }; }, get metas() { return [...metas]; }, get motor() { return e; },
  };
  window.__pod = api;          // para tools/check.mjs
  return api;
}

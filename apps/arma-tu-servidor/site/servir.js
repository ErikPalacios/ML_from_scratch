// «El servidor del despacho» (simulador 6): el panel «Sírvelo». Eliges el servidor (las opciones de la ficha del
// despacho y la L40S sola del piloto), el balanceador y la carga (la hora pico, o 8 a la vez como la prueba cerrada del
// Dojo, y una más); corres el reloj y ves cada GPU: quién escribe, quién lee, la fila y su memoria (pesos, reserva del
// KV cache y lo que está en uso, en bloques). Y lo rompes: se cae una GPU, la memoria recortada del Dojo, el contexto y
// un expediente completo. Todo sale de motor/servidor.mjs; el p95 y la capacidad, de los números que el build ya calculó
// (la tanda de 200,000 llegadas y la ley de Little, nunca de la animación). La página trae todo escrito; esto la prende.
// Sin la escena 3D funciona igual; con ella, le pasa el estado de cada GPU.
import { nuevoEstado, paso, calentar, preguntar, tumbar, memoria, BLOQUE } from './motor/servidor.mjs';
import { azar } from './motor/azar.mjs';

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const num = (x, d = 0) => x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const VELS = [0, 1, 10, 60];
const pon = (s, o) => s.replace(/\{([a-z_0-9]+)\}/g, (m, k) => (k in o ? o[k] : m));

export function crearCorrer(D, { quieto, guardar, recordar }) {
  const TX = D.textos;
  const I = D.inicial;
  const guardado = recordar('servir', null) || {};
  const est = { ...I, caida: false, ...Object.fromEntries(Object.entries(guardado).filter(([k, v]) => k in I && v !== undefined)) };
  if (!D.opciones[est.opcion]) est.opcion = I.opcion;
  if (!D.repartos[est.reparto]) est.reparto = I.reparto;
  if (!D.cargas.includes(est.carga)) est.carga = I.carga;
  if (!['ficha', 'recortada'].includes(est.memoria)) est.memoria = I.memoria;
  if (!['ficha', 'largo'].includes(est.contexto)) est.contexto = I.contexto;
  if (!VELS.includes(est.vel)) est.vel = I.vel;
  const metas = new Set(recordar('servir-metas', []).filter((k) => D.metas.includes(k)));
  let e = null, rng = null, escena = null, activo = false, raf = 0, antes = 0, ultimoPinte = 0, semilla = D.semilla;
  let medida = null, noArranca = false, ultimoAviso = {}, expediente = null;
  const bitacora = [];

  const O = () => D.opciones[est.opcion];
  const kvTokens = () => (est.memoria === 'ficha' ? O().kv_tokens : O().kv_tokens_rec);
  const maxLen = () => D.contexto[est.contexto];
  const conversaciones = () => (est.carga === 'pico' ? 0 : D.max_seqs + (est.carga === 'nueve' ? 1 : 0));
  const reloj = (s) => { const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = Math.floor(s % 60); return `${h}:${String(m).padStart(2, '0')}:${String(x).padStart(2, '0')}`; };
  const gb = (x) => `${num(x, 1)} GB`;

  // ---------------------------------------------------------------- arrancar el servidor con lo elegido
  function reiniciar() {
    const o = O();
    rng = azar(semilla++);
    // vLLM no arranca si una conversación del contexto máximo no cabe en la reserva del KV cache
    noArranca = kvTokens() < maxLen();
    e = nuevoEstado({ coef: o.coef, replicas: o.copias, conversaciones: conversaciones() + 1, reparto: est.reparto, presupuesto: D.presupuesto, maxSeqs: D.max_seqs,
      pausa: [D.pausa, D.pausa], llegadas: est.carga === 'pico' ? D.lam : 0, kvTokens: kvTokens(), maxModelLen: maxLen() });
    if (est.caida) tumbar(e, 0, true, rng);
    bitacora.length = 0; ultimoAviso = {}; expediente = null;
    medida = { desde: 0, total: 0, rapidas: 0, llegada: new Map(), primer: new Map(), preempt: 0 };
    if (noArranca) { anotar(0, pon(TX.eventos.no_arranca, { contexto: num(maxLen()), tokens: num(kvTokens()) })); return; }
    anotar(0, pon(TX.eventos.inicio, { n: String(o.copias), kv: gb(est.memoria === 'ficha' ? o.kv_gb : o.kv_rec_gb), tokens: num(kvTokens()) }));
    if (est.caida) anotar(0, TX.eventos.caida_ini);
    // la carga ya andando antes de mirar (como en «Hazle una pregunta»): sin la bitácora de ese minuto
    calentar(e, rng);
    medida.desde = e.t;
    e.eventos.length = 0;
  }
  const elegir = (attr, valor) => { est[attr] = valor; guardar('servir', { ...est, caida: undefined }); reiniciar(); pintar(true); };
  for (const attr of ['opcion', 'reparto', 'carga', 'memoria', 'contexto']) $$(`[data-s-${attr}]`).forEach((b) => { b.disabled = false; b.addEventListener('click', () => elegir(attr, b.getAttribute(`data-s-${attr}`))); });
  $$('[data-s-vel]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => ponerVel(Number(b.dataset.sVel))); });
  const bCaer = $('[data-s-accion="caer"]'), bExp = $('[data-s-accion="expediente"]');
  bCaer.disabled = false; bExp.disabled = false;
  bCaer.addEventListener('click', () => {
    est.caida = !est.caida;
    if (e && !noArranca) { tumbar(e, 0, est.caida, rng); recoger(); }
    reiniciarMedida();
    pintar(true);
  });
  bExp.addEventListener('click', () => {
    if (!e || noArranca) return;
    expediente = preguntar(e, rng, D.expediente);
    recoger(); pintar(true);
    if (!est.vel) ponerVel(1);
  });
  function reiniciarMedida() { medida = { desde: e ? e.t : 0, total: 0, rapidas: 0, llegada: new Map(), primer: new Map(), preempt: 0 }; }
  function ponerVel(v) {
    est.vel = v;
    $$('[data-s-vel]').forEach((b) => b.setAttribute('aria-pressed', String(Number(b.dataset.sVel) === v)));
    if (v && !raf && activo) { antes = performance.now(); raf = requestAnimationFrame(cuadro); }
  }

  // ---------------------------------------------------------------- la bitácora: lo que pasó, con su hora simulada
  function anotar(t, txt) {
    bitacora.unshift(`<li><b>${reloj(t)}</b> ${txt}</li>`);
    if (bitacora.length > 30) bitacora.pop();
  }
  // un aviso de la misma clase no se repite antes de «cada» segundos simulados (con ×60 serían decenas por segundo)
  const avisar = (clave, t, txt, cada = 20) => { if (ultimoAviso[clave] !== undefined && t - ultimoAviso[clave] < cada) return; ultimoAviso[clave] = t; anotar(t, txt); };
  function recoger() {
    const o = O();
    for (const ev of e.eventos) {
      const g = ev.replica === null || ev.replica === undefined ? '' : String(ev.replica + 1);
      if (ev.tipo === 'llega') {
        medida.llegada.set(ev.id, ev.t);
        const r = e.replicas[ev.replica], p = r.espera.find((x) => x.id === ev.id);
        // la novena: espera porque ya escriben --max-num-seqs, aunque en la memoria quepa
        if (p && r.corriendo.length >= D.max_seqs && r.libres * BLOQUE >= p.prompt + D.respuesta) {
          avisar(`fila${g}`, ev.t, pon(TX.eventos.fila_llena, { gpu: g, max: String(D.max_seqs), caben: num(Math.floor(kvTokens() / (D.prompt + D.respuesta))) }));
          cumplir('novena');
        }
        if (expediente && ev.id === expediente.id) anotar(ev.t, pon(TX.eventos.expediente_entra, { gpu: g, tokens: num(D.expediente), kv: gb((D.expediente * o.kv_token_b) / 1e9) }));
      } else if (ev.tipo === 'primer') {
        medida.primer.set(ev.id, ev.t);
        if (expediente && ev.id === expediente.id) { anotar(ev.t, pon(TX.eventos.expediente_listo, { gpu: g, s: num(ev.t - expediente.llegada, 1) })); cumplir('expediente'); }
      } else if (ev.tipo === 'fin') {
        if (medida.primer.has(ev.id)) {
          const v = (D.respuesta - 1) / (ev.t - medida.primer.get(ev.id));
          medida.total++; if (v >= D.vel_meta) medida.rapidas++;
        }
        medida.llegada.delete(ev.id); medida.primer.delete(ev.id);
      } else if (ev.tipo === 'preempt') {
        medida.preempt++;
        avisar(`pre${g}`, ev.t, pon(TX.eventos.preempt, { gpu: g }));
        cumplir('preempt');
      } else if (ev.tipo === 'caida') anotar(ev.t, pon(TX.eventos.caida, { gpu: g, n: String(ev.perdidas) }));
      else if (ev.tipo === 'regresa') anotar(ev.t, pon(TX.eventos.regresa, { gpu: g }));
      else if (ev.tipo === 'rechazo') {
        if (ev.porque === 'contexto') anotar(ev.t, pon(TX.eventos.rechazo_contexto, { max: num(maxLen()), tokens: num(ev.prompt) }));
        else avisar('nadie', ev.t, TX.eventos.rechazo_caidas);
      }
    }
    e.eventos.length = 0;
  }

  // ---------------------------------------------------------------- pintar lo que dice el motor
  const cajaGpus = $('[data-s-gpus]');
  function htmlGpu(i) {
    const o = O(), r = e && e.replicas[i];
    const caida = !!(r && r.caida), nada = noArranca;
    const reserva = est.memoria === 'ficha' ? o.kv_gb : o.kv_rec_gb, util = est.memoria === 'ficha' ? o.util_gb : o.util_rec_gb;
    const m = r && !caida && !nada ? memoria(r) : { usados: 0, total: 1, tokens: 0 };
    const enUso = (m.tokens * o.kv_token_b) / 1e9;
    const pct = (x) => `${(100 * x) / o.vram_gb}%`;
    const escriben = r ? r.corriendo.filter((p) => p.computados >= p.prompt).length : 0, leen = r ? r.corriendo.length - escriben : 0, fila = r ? r.espera.length : 0;
    const tokS = r && r.plan && escriben ? 1 / (r.fin - r.inicio) : null;
    const estado = nada ? TX.gpu.no_arranca : caida ? TX.gpu.caida : !r.corriendo.length && !fila ? TX.gpu.quieta : pon(TX.gpu.trabaja, { escriben: String(escriben), leen: String(leen), fila: String(fila) });
    const clase = nada || caida ? 'is-caida' : fila ? 'is-fila' : '';
    return `<div class="sgpu ${clase}"><p class="sgpu__t"><b>${pon(TX.gpu.titulo, { n: String(i + 1) })}</b> <span>${o.nombre}</span></p>
<p class="sgpu__e">${estado}${tokS && !caida ? ` · <b>${num(tokS, 1)}</b> ${TX.gpu.tok_s}` : ''}${r && r.preempciones ? ` · ${pon(TX.gpu.preempts, { n: String(r.preempciones) })}` : ''}</p>
<div class="sgpu__mem" role="img" aria-label="${pon(TX.gpu.aria, { pesos: gb(o.pesos_gb), reserva: gb(reserva), uso: gb(enUso), vram: gb(o.vram_gb) })}"><i class="m-pesos" style="width:${pct(o.pesos_gb)}"></i><i class="m-prog" style="width:${pct(o.prog_gb)}"></i><i class="m-kv" style="width:${pct(reserva)}"><i class="m-uso" style="width:${reserva > 0 ? Math.min(100, (100 * enUso) / reserva) : 0}%"></i></i><i class="m-libre" style="width:${pct(o.vram_gb - util)}"></i></div>
<p class="sgpu__l">${pon(TX.gpu.leyenda, { pesos: gb(o.pesos_gb), reserva: gb(reserva), uso: gb(enUso), pct: num(reserva > 0 ? (100 * enUso) / reserva : 0) })}</p></div>`;
  }
  let ultimaClave = '';
  function pintar(cambio = false) {
    const o = O();
    for (const attr of ['opcion', 'reparto', 'carga', 'memoria', 'contexto']) $$(`[data-s-${attr}]`).forEach((b) => b.setAttribute('aria-pressed', String(b.getAttribute(`data-s-${attr}`) === est[attr])));
    bCaer.textContent = est.caida ? TX.regresa : TX.caer;
    bCaer.setAttribute('aria-pressed', String(est.caida));
    const lect = (k, v, m, estado) => { const el = $(`[data-s-lect="${k}"]`); if (!el) return; el.className = `lectura lectura--${estado}`; $('[data-valor]', el).innerHTML = v; $('[data-meta]', el).innerHTML = m; };
    // el p95 de la tanda (nunca de la animación) y la capacidad por la ley de Little, con o sin la GPU caída
    const p = D.p95[est.opcion][est.reparto][est.caida ? 1 : 0];
    const vivas = o.copias - (est.caida ? 1 : 0);
    const lugares = o.rapidas * vivas, cap = (lugares / D.duracion_s) * 3600;
    if (noArranca) lect('p95', TX.no_arranca_v, TX.no_arranca_m, 'rojo');
    else if (p === null) lect('p95', TX.sin_servicio, TX.l_p95_m_sin, 'rojo');
    else lect('p95', `${num(p, 2)} <small>s</small>`, pon(TX.l_p95_m, { meta: num(D.ttft_meta), reparto: TX.repartos[est.reparto] }), p <= D.ttft_meta ? 'verde' : 'rojo');
    lect('cap', `${num(cap)} <small>${TX.por_hora}</small>`, pon(TX.l_cap_m, { lugares: String(lugares), demanda: num(D.demanda_h) }), cap >= D.demanda_h ? 'verde' : 'rojo');
    const pctR = medida && medida.total ? (100 * medida.rapidas) / medida.total : null;
    lect('rapidas', pctR === null ? '—' : `${num(pctR)} <small>%</small>`, pon(TX.l_rapidas_m, { n: String(medida ? medida.total : 0), v: num(D.vel_meta) }), pctR === null ? 'neutro' : pctR >= D.umbral * 100 ? 'verde' : 'ambar');
    const enFila = e && !noArranca ? e.replicas.reduce((a, r) => a + r.espera.length, 0) : 0;
    const pre = e ? e.replicas.reduce((a, r) => a + r.preempciones, 0) : 0;
    lect('fila', `${enFila}`, pon(TX.l_fila_m, { pre: String(pre) }), pre ? 'rojo' : enFila ? 'ambar' : 'verde');
    // la frase de estado
    let k = 'bien';
    if (noArranca) k = 'no_arranca';
    else if (p === null) k = 'sin_servicio';
    else if (pre) k = 'preempt';
    else if (est.carga !== 'pico' && pctR !== null && pctR < D.umbral * 100) k = 'lentas';
    else if (p > D.ttft_meta) k = est.reparto === 'azar' && D.p95[est.opcion].turno[est.caida ? 1 : 0] <= D.ttft_meta ? 'azar' : o.tpre > D.ttft_meta ? 'piso' : 'p95';
    else if (cap < D.demanda_h) k = 'capacidad';
    const frase = $('[data-s-frase]');
    frase.className = `estado-frase correr__cabe ${k === 'bien' ? 'is-bien' : 'is-mal'}`;
    frase.innerHTML = pon(TX.frases[k], { p95: p === null ? '' : num(p, 2), meta: num(D.ttft_meta), piso: num(o.tpre, 2), cap: num(cap), demanda: num(D.demanda_h), contexto: num(maxLen()), tokens: num(kvTokens()), pct: pctR === null ? '' : num(pctR), v: num(D.vel_meta) });
    $('[data-s-reloj]').textContent = reloj(e ? e.t - medida.desde : 0);
    cajaGpus.innerHTML = Array.from({ length: o.copias }, (_, i) => htmlGpu(i)).join('');
    $('[data-s-bitacora]').innerHTML = bitacora.join('');
    // las metas que salen del estado
    if (!noArranca && !est.caida && est.carga === 'pico' && p !== null && p <= D.ttft_meta) cumplir('promesa');
    if (!noArranca && est.caida && est.carga === 'pico' && cap >= D.demanda_h) cumplir('caida');
    if (!noArranca && !est.caida && est.carga === 'ocho' && est.memoria === 'ficha' && e && e.t - medida.desde >= D.ventana_min * 60 && pctR !== null && pctR >= D.umbral * 100) cumplir('veinte');
    // la escena: solo cuando algo que se ve cambió
    const gpus = Array.from({ length: o.copias }, (_, i) => {
      const r = e && e.replicas[i];
      if (noArranca || !r || r.caida) return { estado: noArranca ? 'no' : 'caida', etiqueta: noArranca ? TX.etq_no : TX.etq_caida };
      const m = memoria(r), escriben = r.corriendo.filter((x) => x.computados >= x.prompt).length, leen = r.corriendo.length - escriben;
      return { estado: leen ? 'lee' : escriben ? 'escribe' : 'quieta', etiqueta: pon(TX.etiqueta, { escriben: String(escriben), fila: String(r.espera.length), kv: num(r.bloques ? (100 * m.usados) / r.bloques : 0) }) };
    });
    const clave = JSON.stringify([est.opcion, gpus]);
    if (escena && escena.servir && (cambio || clave !== ultimaClave)) escena.servir({ copias: o.copias, gpus });
    ultimaClave = clave;
    window.__servirUltimo = { est: { ...est }, p95: p, cap, lugares, rapidas: pctR, total: medida ? medida.total : 0, fila: enFila, preempts: pre, noArranca, t: e ? e.t - medida.desde : 0, gpus };
    pintarMetas();
  }

  // ---------------------------------------------------------------- el reloj: el motor avanza y la página se pinta 10 veces por segundo
  function correrS(s) {
    if (!e || noArranca) return;
    // en pasos de medio segundo: el motor encuentra el instante exacto de cada evento, esto solo reparte el trabajo
    for (let t = 0; t < s - 1e-9; t += 0.5) { paso(e, Math.min(0.5, s - t), rng); if (e.eventos.length) recoger(); }
  }
  function cuadro(ahora) {
    raf = 0;
    if (!activo || !est.vel) return;
    const dt = Math.min(0.25, (ahora - antes) / 1000); antes = ahora;
    correrS(dt * est.vel);
    if (ahora - ultimoPinte > 100) { pintar(); ultimoPinte = ahora; }
    raf = requestAnimationFrame(cuadro);
  }

  // ---------------------------------------------------------------- las metas (opcionales) y la apuesta
  function cumplir(k) {
    if (!D.metas.includes(k) || metas.has(k)) return;
    metas.add(k); guardar('servir-metas', [...metas]); pintarMetas();
  }
  function pintarMetas() {
    $$('[data-s-meta]').forEach((li) => li.classList.toggle('is-hecha', metas.has(li.dataset.sMeta)));
    const n = $('[data-s-metas-n]'); if (n) n.textContent = D.contador.replace('{n}', String(metas.size)).replace('{total}', String(D.metas.length));
  }
  $$('[data-s-apuesta]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => {
    const res = $('[data-s-apuesta-res]');
    $$('[data-s-apuesta]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    res.hidden = false;
    res.querySelector('[data-s-apuesta-v]').innerHTML = b.dataset.sApuesta === D.apuesta.respuesta ? TX.apuesta_bien : TX.apuesta_mal;
  }); });

  // ---------------------------------------------------------------- arrancar
  reiniciar();
  pintar(true);
  ponerVel(est.vel);
  const api = {
    activar: (on) => { activo = on; if (on && est.vel && !raf) { antes = performance.now(); raf = requestAnimationFrame(cuadro); } },
    conEscena: (t) => { escena = t; pintar(true); },
    elegir, ponerVel, pintar,
    // para las pruebas: correr el servidor s segundos simulados de golpe
    correr: (s) => { correrS(s); pintar(true); return window.__servirUltimo; },
    caer: () => bCaer.click(), expediente: () => bExp.click(),
    get est() { return { ...est }; }, get metas() { return [...metas]; }, get activo() { return activo; }, get bitacora() { return [...bitacora]; },
  };
  window.__servir = api;          // para tools/check.mjs
  return api;
}

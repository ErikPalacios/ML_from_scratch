// «La workstation»: el panel. Eliges las tarjetas, cuántas y dónde van, el modelo, réplicas o tensor parallel, la
// ranura, cuántas conversaciones a la vez y dónde se enchufa; las lecturas dicen si arranca, cuánto cabe, a cuánto
// escribe, cuánto tarda en leer el prompt (y cuánto de eso es cable), qué le pasa a cada tarjeta con el calor y cómo
// va el circuito. «Pregúntale» lee el prompt y escribe la respuesta; «Prende el microondas» comparte el circuito. Todas
// las cuentas son de motor/workstation.mjs; los números, de hechos con fuente (ya convertidos por el build en D).
import { correr, lugar } from './motor/workstation.mjs';
import { precargaTaller } from './motor/precarga.mjs';
import { pintarPrecarga } from './precarga.js';

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const num = (x, d) => x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const gb = (x) => `${num(x, x >= 10 ? 1 : 2)} GB`;
const tiempo = (s) => (!Number.isFinite(s) ? '—' : s >= 90 ? `${num(s / 60, 1)} min` : `${num(s, s < 10 ? 2 : 1)} s`);
const vel = (v) => num(v, v < 10 ? 1 : 0);
const llenar = (t, o) => Object.entries(o).reduce((s, [k, v]) => s.split(`{${k}}`).join(v), t);

export function crearCorrer(D, { quieto, guardar, recordar }) {
  const TX = D.textos, I = D.inicial, CLAVE = `taller-${D.id}`;
  const guardado = recordar(CLAVE, null) || {};
  const est = { ...I, ...Object.fromEntries(Object.entries(guardado).filter(([k, v]) => k in I && v !== undefined)) };
  if (!D.tarjetas[est.tarjeta]) est.tarjeta = I.tarjeta;
  if (!D.modelos[est.modelo]) est.modelo = I.modelo;
  if (!D.enlaces[est.enlace]) est.enlace = I.enlace;
  if (!D.circuitos[est.circuito]) est.circuito = I.circuito;
  if (![1, 2, 3].includes(Number(est.gpus))) est.gpus = I.gpus;
  if (!D.conversaciones.includes(Number(est.conversaciones))) est.conversaciones = I.conversaciones;
  est.microondas = false;
  // la precarga desde la calculadora (?tarjeta=…&gpus=…&modo=…&modelo=…&conversaciones=…&prompt=…): las
  // conversaciones van a la opción más cercana; el prompt (sin botones) se toma tal cual, solo en esta visita
  const PC = D.precarga ? precargaTaller(D, new URLSearchParams(location.search)) : null;
  if (PC && PC.aplica) { Object.assign(est, PC.est); Object.assign(D, PC.dx); guardar(CLAVE, { ...est, microondas: undefined }); }
  const metas = new Set(recordar(`${CLAVE}-metas`, []).filter((k) => D.metas.includes(k)));
  let timers = [], escena = null, leyendo = false, carga = false, botado = false, adelantar = 1, activo = true;
  const corridas = [];                 // lo que ya corrió (la meta que compara réplicas contra TP)
  const vistos = new Set();            // veredictos de la luz ya vistos, por tarjeta y GPUs

  // ---------------------------------------------------------------- los controles
  const NUM = ['gpus', 'conversaciones'];
  const elegir = (attr, valor) => {
    est[attr] = NUM.includes(attr) ? Number(valor) : valor;
    // al cambiar de circuito, el microondas se apaga (en el dedicado no está)
    if (attr === 'circuito') est.microondas = false;
    guardar(CLAVE, { ...est, microondas: undefined });
    parar(); pintar();
  };
  const ATTRS = ['tarjeta', 'gpus', 'posicion', 'modelo', 'modo', 'enlace', 'conversaciones', 'circuito'];
  for (const attr of ATTRS) $$(`[data-w-${attr}]`).forEach((b) => { b.disabled = false; b.addEventListener('click', () => elegir(attr, b.getAttribute(`data-w-${attr}`))); });
  const bPreguntar = $('[data-w-accion="preguntar"]'), bMicro = $('[data-w-accion="microondas"]'), bBreaker = $('[data-w-accion="breaker"]');
  bPreguntar.disabled = false; bMicro.disabled = false;
  bPreguntar.addEventListener('click', () => preguntar());
  bMicro.addEventListener('click', () => microondas());
  bBreaker.addEventListener('click', () => { botado = false; est.microondas = false; parar(); pantalla.resp.innerHTML = TX.inicio; pantalla.estado.textContent = ''; pintar(); });
  // la apuesta (opcional)
  $$('[data-w-apuesta-o]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => {
    $$('[data-w-apuesta-o]').forEach((x) => { x.setAttribute('aria-pressed', String(x === b)); x.classList.toggle('is-correcta', Number(x.dataset.wApuestaO) === D.apuesta.respuesta); });
    $('[data-w-apuesta-r]').hidden = false;
  }); });

  // ---------------------------------------------------------------- pintar lo que dice el motor
  function pintar() {
    const r = correr(D, est), R = r.reparto, L = r.luz, t = D.tarjetas[est.tarjeta];
    for (const attr of ATTRS) $$(`[data-w-${attr}]`).forEach((b) => b.setAttribute('aria-pressed', String(b.getAttribute(`data-w-${attr}`) === String(est[attr]))));
    const solo2 = $('[data-w-solo2]'); if (solo2) { solo2.classList.toggle('is-apagado', est.gpus !== 2); $$('button', solo2).forEach((b) => { b.disabled = est.gpus !== 2; }); }
    $$('[data-w-ficha]').forEach((d) => { d.hidden = d.dataset.wFicha !== est.tarjeta; });
    // la frase: si arranca, y si no, por qué
    const frase = $('[data-w-frase]');
    const fr = botado ? TX.frase.botado : !R.arranca.ok ? TX.frase.no_arranca[R.arranca.porque] : !r.ok ? TX.frase.apagadas : r.calor.some((c) => c.estado === 'apaga') ? TX.frase.una_apagada : r.calor.some((c) => c.estado === 'frena') ? (est.modo === 'tp' ? TX.frase.frena_tp : TX.frase.frena_rep) : TX.frase.ok[est.modo];
    frase.className = `correr__cabe ${!botado && R.arranca.ok && r.ok && r.calor.every((c) => c.estado === 'bien') ? 'is-bien' : 'is-mal'}`;
    frase.innerHTML = llenar(fr, { n: String(est.gpus), cabezas_n: String(R.mem.cabezas), pesos: gb(R.mem.pesos_gb), vram: gb(t.vram_gb), copias: String(R.copias), n_tp: String(R.n) });
    // cada GPU: su memoria (pesos, programa, reserva del KV cache) y lo que le pasa con el calor
    const util = R.mem.util_gb;
    $('[data-w-cadagpu]').innerHTML = r.calor.map((c, i) => {
      const e = botado ? 'sin_luz' : c.estado;
      const copia = r.copias.find((x) => x.gpus.includes(i));
      const pes = Math.max(0, R.mem.pesos_gpu_gb), prog = R.mem.prog_gb, kv = Math.max(0, R.mem.libre_gb);
      const w = (x) => `${Math.max(0, Math.min(100, (100 * x) / util))}%`;
      const rol = R.n > 1 ? llenar(TX.rol_tp, { n: String(R.n) }) : llenar(TX.rol_rep, { k: String((copia ? r.copias.indexOf(copia) : i) + 1) });
      return `<div class="taller__gpu taller__gpu--${e}"><p><b>${llenar(TX.gpu_t, { n: String(i + 1) })}</b> · ${rol} <span class="chip chip--${e}">${TX.estado[e]}</span></p>
<div class="membar${R.mem.libre_gb < 0 ? ' is-llena' : ''}" aria-hidden="true"><i class="membar__pesos" style="width:${w(pes)}"></i><i class="membar__bufer" style="width:${w(prog)}"></i><i class="membar__kv" style="width:${w(kv)}"></i></div>
<p class="membar__ley"><span class="membar__l membar__l--pesos"><i aria-hidden="true"></i>${TX.mem.pesos} <b>${gb(pes)}</b></span><span class="membar__l membar__l--bufer"><i aria-hidden="true"></i>${TX.mem.prog} <b>${gb(prog)}</b></span><span class="membar__l membar__l--kv"><i aria-hidden="true"></i>${TX.mem.kv} <b>${R.mem.libre_gb < 0 ? TX.mem.no_cabe : gb(kv)}</b></span></p>
<p class="taller__calor">${TX.calor[t.enfriado][e === 'sin_luz' ? 'sin_luz' : c.estado]}</p></div>`;
    }).join('');
    // las lecturas
    const lect = (k, v, estado, nota) => { const el = $(`[data-w-lect="${k}"]`); if (!el) return; el.className = `lectura lectura--${estado}`; $('[data-valor]', el).innerHTML = v; if (nota !== undefined) $('[data-nota]', el).innerHTML = nota; };
    if (r.ok && !botado) {
      const m = r.mejor;
      lect('tok_s', `${vel(m.tok_s)} <small>tokens/s</small>`, 'verde', llenar(TX.tok_m, { b: String(r.b), paso: num(m.paso_ms, 1), cable: num(m.cable_paso_ms, 2) }));
      lect('lee', tiempo(m.prefill_s), r.peor.prefill_s > m.prefill_s * 1.01 ? 'ambar' : 'verde', llenar(r.peor.prefill_s > m.prefill_s * 1.01 ? TX.lee_peor : TX.lee_m, { tokens: num(D.prompt, 0), calculo: tiempo(m.calculo_s), peor: tiempo(r.peor.prefill_s) }));
      lect('cable', R.n > 1 ? tiempo(m.cable_s) : '—', R.n > 1 && m.cable_s > m.calculo_s / 2 ? 'ambar' : 'verde', R.n > 1 ? llenar(TX.cable_m, { gb: gb(m.bytes_prefill / 1e9), enlace: TX.enlaces_corto[est.enlace] }) : TX.cable_rep);
      lect('caben', String(r.caben), 'verde', llenar(TX.caben_m, { copias: String(r.copias.filter((c) => c.viva).length), por: String(R.mem.caben) }));
    } else {
      for (const k of ['tok_s', 'lee', 'cable', 'caben']) lect(k, '—', 'neutro', botado ? TX.sin_luz : TX.sin_correr);
    }
    const vClase = { se_enchufa: 'verde', electricista: 'ambar', se_bota: 'rojo' }[L.veredicto];
    lect('circuito', `${num(L.amp, 1)} A <small>· ${num(L.pct, 0)} %</small>`, botado ? 'rojo' : vClase,
      llenar(TX.luz[botado ? 'botado' : L.veredicto], { limite: num(L.limite_regla_a, 1), breaker: num(L.breaker, 0), w: num(L.w, 0), min: tiempo(L.disparo.min), max: tiempo(L.disparo.max) }));
    lect('fuente', `${num(L.fuente_pct, 0)} %`, L.fuente_pct > 100 ? 'ambar' : 'verde', llenar(L.fuente_pct > 100 ? TX.fuente_mas : TX.fuente_m, { w: num(L.torre_w, 0), fuente: num(D.fuente_w, 0) }));
    // los botones: el microondas solo comparte el contacto de la pared
    bMicro.textContent = est.circuito === 'pared' ? (est.microondas ? TX.microondas_ya : TX.microondas) : TX.microondas_otro;
    bMicro.disabled = botado || est.microondas;
    bBreaker.hidden = !botado;
    bPreguntar.disabled = botado;
    // lo que ya se vio de la luz (para la meta del electricista: con 1 se enchufa y con 2 ya no)
    if (!est.microondas && est.circuito === 'pared') vistos.add(`${est.tarjeta}|${est.gpus}|${L.veredicto}`);
    if (est.circuito === 'pared' && !est.microondas && L.veredicto === 'electricista' && est.gpus >= 2 && vistos.has(`${est.tarjeta}|1|se_enchufa`)) cumplir('electricista');
    if (!R.arranca.ok && R.arranca.porque === 'cabezas') cumplir('tp3');
    if (R.arranca.ok && r.calor.some((c) => c.estado === 'apaga') && D.tarjetas[est.tarjeta].enfriado === 'pasiva') cumplir('pasiva');
    if (R.arranca.ok && r.calor.some((c) => c.estado === 'frena') && est.gpus >= 2) cumplir('apiladas');
    pintarMetas();
    pintarEscena(r);
    window.__tallerUltima = r;
    return r;
  }
  function pintarEscena(r) {
    if (!escena || !escena.taller) return;
    const L = r.luz, t = D.tarjetas[est.tarjeta];
    const etqGpu = r.calor.map((c, i) => {
      const e = botado ? 'sin_luz' : c.estado;
      const copia = r.copias.find((x) => x.gpus.includes(i));
      return llenar(TX.etq_gpu, { n: String(i + 1), estado: TX.estado[e], rol: r.reparto.n > 1 ? `TP=${r.reparto.n}` : llenar(TX.etq_copia, { k: String((copia ? r.copias.indexOf(copia) : i) + 1) }) });
    });
    escena.taller({
      gpus: est.gpus, posicion: lugar(est) === 'pegadas' ? 'pegadas' : 'separadas', enfriado: t.enfriado, modo: r.reparto.n > 1 ? 'tp' : 'replicas',
      estados: r.calor.map((c) => c.estado), leyendo, carga: carga && r.ok, microondas: est.microondas, conMicro: est.circuito === 'pared', botado, veredicto: L.veredicto,
      etiquetas: { gpus: etqGpu, contacto: botado ? TX.etq_botado : llenar(TX.etq_contacto, { a: num(L.amp, 1), pct: num(L.pct, 0) }), micro: llenar(TX.etq_micro, { w: num(D.microondas_w, 0) }) },
    });
  }

  // ---------------------------------------------------------------- la pantalla: leer y escribir
  const pantalla = { estado: $('[data-w-estado]'), resp: $('[data-w-resp]'), carga: $('[data-w-carga]') };
  function parar() { timers.forEach((t) => clearTimeout(t)); timers = []; pantalla.carga.hidden = true; pantalla.resp.classList.remove('is-escribe'); leyendo = false; carga = false; adelantar = 1; $('[data-w-breaker]').hidden = !botado; }
  const despues = (ms, fn) => { timers.push(setTimeout(fn, ms)); };
  function esperar(seg, textoEstado, alTerminar, barra = pantalla.carga) {
    barra.hidden = false;
    const b = barra.querySelector('i') || barra.querySelector('b');
    let hecho = quieto ? seg : 0, antes = performance.now();
    const tick = () => {
      const ahora = performance.now(); hecho = Math.min(seg, hecho + ((ahora - antes) / 1000) * adelantar); antes = ahora;
      b.style.width = `${seg > 0 ? (100 * hecho) / seg : 100}%`;
      textoEstado(seg - hecho);
      if (hecho >= seg - 1e-6) { alTerminar(); return; }
      despues(quieto ? 0 : 100, tick);
    };
    tick();
  }
  const adelantarBoton = (html) => { setTimeout(() => { const b = $('[data-w-adelantar]'); if (b) b.addEventListener('click', () => { adelantar = quieto ? 1e6 : 10; }); }); return `${html} <button type="button" class="btn btn--chico" data-w-adelantar>${TX.adelantar}</button>`; };
  function preguntar() {
    parar();
    const r = pintar(), R = r.reparto;
    const ult = { r, fases: [], est: { ...est } };
    window.__tallerCorrida = ult;
    pantalla.resp.innerHTML = '';
    if (matchMedia('(max-width: 999px)').matches) pantalla.resp.closest('.pantalla').scrollIntoView({ block: 'nearest', behavior: quieto ? 'auto' : 'smooth' });
    if (!R.arranca.ok) { pantalla.estado.textContent = TX.estado_error; pantalla.resp.innerHTML = llenar(TX.error[R.arranca.porque], { n: String(R.n), cabezas_n: String(R.mem.cabezas), pesos: gb(R.mem.pesos_gb), vram: gb(D.tarjetas[est.tarjeta].vram_gb) }); ult.fases.push('no_arranca'); return; }
    if (!r.ok) { pantalla.estado.textContent = TX.estado_error; pantalla.resp.innerHTML = TX.error.apagadas; ult.fases.push('apagada'); return; }
    const m = r.mejor;
    ult.fases.push('lee'); leyendo = true; carga = true; pintarEscena(r);
    pantalla.resp.innerHTML = adelantarBoton(llenar(R.n > 1 ? TX.leyendo_tp : TX.leyendo, { tokens: num(D.prompt, 0), s: tiempo(m.prefill_s), cable: tiempo(m.cable_s), gb: gb(m.bytes_prefill / 1e9) }));
    esperar(m.prefill_s, (falta) => { pantalla.estado.innerHTML = llenar(TX.estado_lee, { s: tiempo(falta) }); }, () => { pantalla.carga.hidden = true; leyendo = false; pintarEscena(r); escribir(r, ult); });
  }
  function escribir(r, ult) {
    ult.fases.push('escribe');
    const tokens = D.respuesta, dt = 1000 / r.mejor.tok_s;
    pantalla.resp.innerHTML = '';
    pantalla.resp.classList.add('is-escribe');
    const t0 = performance.now();
    let k = 0;
    const tick = () => {
      const deben = Math.min(tokens.length, Math.floor((performance.now() - t0) / dt) + 1);
      if (deben > k) { pantalla.resp.textContent += tokens.slice(k, deben).join(''); k = deben; }
      pantalla.estado.innerHTML = llenar(TX.estado_escribe, { n: String(k), tok_s: vel(r.mejor.tok_s) });
      if (k >= tokens.length) {
        pantalla.resp.classList.remove('is-escribe'); carga = false; pintarEscena(r);
        pantalla.estado.innerHTML = llenar(TX.estado_fin, { n: String(k), ttft: tiempo(r.mejor.prefill_s) });
        ult.fases.push('fin');
        corridas.push({ ...est, n: r.reparto.n, lee: r.mejor.prefill_s, cable: r.mejor.cable_s });
        revisarMetas(r);
        return;
      }
      despues(quieto ? 0 : Math.min(dt, 120), tick);
    };
    if (quieto) { pantalla.resp.textContent = tokens.join(''); k = tokens.length; }
    tick();
  }

  // ---------------------------------------------------------------- el microondas: comparte el contacto de la pared
  function microondas() {
    if (est.circuito !== 'pared') { pantalla.estado.textContent = ''; pantalla.resp.innerHTML = TX.micro_otro; return; }
    parar();
    est.microondas = true;
    const r = pintar(), L = r.luz;
    carga = true; pintarEscena(r);
    const barra = $('[data-w-breaker]');
    if (!Number.isFinite(L.disparo.medio)) { pantalla.resp.innerHTML = llenar(TX.micro_aguanta, { a: num(L.amp, 1), pct: num(L.pct, 0) }); return; }
    // el breaker se calienta hasta botarse en el medio de la banda de su curva (se puede adelantar ×10)
    pantalla.resp.innerHTML = adelantarBoton(llenar(TX.micro_calienta, { a: num(L.amp, 1), pct: num(L.pct, 0), min: tiempo(L.disparo.min), max: tiempo(L.disparo.max), medio: tiempo(L.disparo.medio) }));
    esperar(L.disparo.medio, (falta) => { pantalla.estado.innerHTML = llenar(TX.estado_breaker, { s: tiempo(falta) }); $('[data-w-breaker-n]').textContent = tiempo(falta); }, () => {
      botado = true; carga = false;
      pantalla.estado.textContent = TX.estado_botado;
      pantalla.resp.innerHTML = llenar(TX.micro_botado, { medio: tiempo(L.disparo.medio) });
      cumplir('microondas');
      pintar();
    }, barra);
  }

  // ---------------------------------------------------------------- las metas (opcionales)
  function revisarMetas() {
    // réplicas contra TP=2: el mismo modelo y las mismas tarjetas, con 2 GPUs, de las dos formas
    const dos = corridas.filter((c) => c.gpus === 2 && c.tarjeta === est.tarjeta && c.modelo === est.modelo);
    if (dos.some((c) => c.modo === 'replicas') && dos.some((c) => c.modo === 'tp')) cumplir('replicas_tp');
    // la ranura x4 con tensor parallel
    if (est.modo === 'tp' && est.gpus >= 2 && D.x4.includes(est.enlace)) cumplir('x4');
  }
  function cumplir(k) {
    if (!D.metas.includes(k) || metas.has(k)) return;
    metas.add(k); guardar(`${CLAVE}-metas`, [...metas]); pintarMetas();
  }
  function pintarMetas() {
    $$('[data-w-meta]').forEach((li) => li.classList.toggle('is-hecha', metas.has(li.dataset.wMeta)));
    const n = $('[data-w-metas-n]'); if (n) n.textContent = D.contador.replace('{n}', String(metas.size)).replace('{total}', String(D.metas.length));
  }

  // ---------------------------------------------------------------- arrancar
  pantalla.resp.innerHTML = TX.inicio;
  pantalla.estado.textContent = '';
  pintar();
  if (PC && PC.aplica) pintarPrecarga(D.precarga, PC.items, 'w', { escenario: D.precarga.tx.escenario_taller || D.precarga.tx.escenario });   // y por qué su prefill sale más corto que el de la calculadora
  const api = {
    activar: (on) => { activo = on; if (!on) parar(); pintar(); },
    conEscena: (t) => { escena = t; pintar(); },
    preguntar, elegir, pintar, microondas,
    get est() { return { ...est }; }, get metas() { return [...metas]; }, get botado() { return botado; }, get activo() { return activo; }, get precarga() { return PC; }, get prompt() { return D.prompt; },
  };
  window.__taller = api;          // para tools/check.mjs
  return api;
}

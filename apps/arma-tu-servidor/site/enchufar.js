// «Enchúfalo» (simulador 7): el panel del banco eléctrico. Eliges cómo se enchufa el servidor (al contacto de pared, a
// dos circuitos de 127 V o a dos de 220 V), qué tarjetas lleva y cuánto trabaja (reposo, oficina o pico); corres el reloj
// y ves los amperes de cada circuito, la carga de cada fuente, la regla del 80 % y cuándo se bota cada breaker según su
// curva. «Se cae el circuito A» prueba la redundancia. Todas las cuentas son de motor/electrico.mjs; los números, de los
// hechos con fuente de content/equipos/enchufalo.json (ya convertidos por el build en D). La página trae todo escrito;
// esto solo lo prende. Sin la escena 3D funciona igual; con ella, le pasa el estado (colores, breakers, luces).
import { conectar, nuevoBanco, paso, tumbar, prender, tiempoDisparo, aguantaSinUno, cargaServidor } from './motor/electrico.mjs';

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const num = (x, d = 0) => x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const VELS = [0, 1, 10, 60, 600];

export function crearCorrer(D, { quieto, guardar, recordar }) {
  const TX = D.textos;
  const I = D.inicial;
  const guardado = recordar('enchufar', null) || {};
  const est = { ...I, ...Object.fromEntries(Object.entries(guardado).filter(([k, v]) => k in I && v !== undefined)) };
  if (!D.instalaciones[est.instalacion]) est.instalacion = I.instalacion;
  if (!D.gpus[est.gpus]) est.gpus = I.gpus;
  if (!D.cargas[est.carga]) est.carga = I.carga;
  const metas = new Set(recordar('enchufar-metas', []).filter((k) => D.metas.includes(k)));
  let banco = nuevoBanco(est), vel = 0, escena = null, activo = false, raf = 0, antes = 0, ultimoPinte = 0, continuo = {};
  const bitacora = [];

  // ---------------------------------------------------------------- formato
  const tiempo = (s) => {
    if (!Number.isFinite(s)) return TX.nunca;
    if (s < 1) return TX.al_instante;
    if (s < 90) return `${num(s)} s`;
    if (s < 5400) return `${num(s / 60, s < 600 ? 1 : 0)} min`;
    return `${num(s / 3600, 1)} h`;
  };
  const reloj = (s) => { const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = Math.floor(s % 60); return `${h}:${String(m).padStart(2, '0')}:${String(x).padStart(2, '0')}`; };
  const nombreC = (id) => TX.circuitos[id];
  const Nombre = (id) => nombreC(id).charAt(0).toUpperCase() + nombreC(id).slice(1);
  const banda = (c) => {
    const t = tiempoDisparo(D, c.veces, c.curva);
    if (t.instantaneo) return TX.banda_instante;
    if (!Number.isFinite(t.max)) return TX.banda_abierta.replace('{min}', tiempo(t.min));
    return TX.banda.replace('{min}', tiempo(t.min)).replace('{max}', tiempo(t.max));
  };

  // ---------------------------------------------------------------- los controles
  const reiniciar = () => { banco = nuevoBanco(est); continuo = {}; bitacora.length = 0; anotar({ t: 0, tipo: 'inicio' }); };
  const elegir = (attr, valor) => { est[attr] = valor; guardar('enchufar', est); reiniciar(); pintar(true); };
  for (const attr of ['instalacion', 'gpus', 'carga']) $$(`[data-e-${attr}]`).forEach((b) => { b.disabled = false; b.addEventListener('click', () => elegir(attr, b.getAttribute(`data-e-${attr}`))); });
  $$('[data-e-vel]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => ponerVel(Number(b.dataset.eVel))); });
  const bTumbar = $('[data-e-accion="tumbar"]'), bPrender = $('[data-e-accion="prender"]');
  bTumbar.disabled = false; bPrender.disabled = false;
  bTumbar.addEventListener('click', () => {
    const r = conectar(D, banco), primero = r.circuitos[0];
    const ya = banco.caidos[primero.id];
    tumbar(D, banco, primero.id, !ya);
    recoger(); pintar(true);
    if (!ya && vel === 0) ponerVel(10);
  });
  bPrender.addEventListener('click', () => {
    for (const c of D.instalaciones[est.instalacion].circuitos) if (banco.caidos[c.id]) tumbar(D, banco, c.id, false);
    prender(D, banco); recoger(); pintar(true);
  });
  function ponerVel(v) {
    vel = v;
    $$('[data-e-vel]').forEach((b) => b.setAttribute('aria-pressed', String(Number(b.dataset.eVel) === vel)));
    if (vel && !raf && activo) { antes = performance.now(); raf = requestAnimationFrame(cuadro); }
  }

  // ---------------------------------------------------------------- la bitácora: lo que pasó, con su hora simulada
  function anotar(ev) {
    const t = TX.eventos[ev.tipo === 'apagado' ? `apagado_${ev.porque}` : ev.tipo === 'no_prende' ? `no_prende_${ev.porque}` : ev.tipo];
    if (!t) return;
    const r = conectar(D, banco);
    const txt = t.replace('{circuito}', ev.circuito ? nombreC(ev.circuito) : '').replace('{pct}', ev.pct ? `${num(ev.pct)} %` : '').replace('{pide}', ev.pide ? `${num(ev.pide)} %` : '').replace('{v}', String(r.v));
    bitacora.unshift(`<li><b>${reloj(ev.t)}</b> ${txt}</li>`);
    if (bitacora.length > 30) bitacora.pop();
    // las metas que salen de un evento
    if (ev.tipo === 'botado') cumplir('botar');
    if (ev.tipo === 'apagado' && ev.porque === 'fuente' && est.instalacion === 'ab127' && Object.keys(banco.caidos).some((k) => banco.caidos[k] && !banco.botados[k])) cumplir('mentira');
  }
  function recoger() { for (const ev of banco.eventos) anotar(ev); banco.eventos.length = 0; }

  // ---------------------------------------------------------------- pintar lo que dice el motor
  function etiquetas(r) {
    return Object.fromEntries(r.circuitos.map((c) => [c.id, c.vivo ? TX.etiqueta.replace('{a}', num(c.amp, 1)).replace('{pct}', num(c.pct)) : banco.botados[c.id] ? TX.etiqueta_botado : TX.etiqueta_sin]));
  }
  let ultimaClave = '';
  function pintar(cambio = false) {
    const r = conectar(D, banco);
    for (const attr of ['instalacion', 'gpus', 'carga']) $$(`[data-e-${attr}]`).forEach((b) => b.setAttribute('aria-pressed', String(b.getAttribute(`data-e-${attr}`) === est[attr])));
    const P = cargaServidor(D, est);
    // las lecturas: un circuito por tarjeta (el de pared, o A y B), cada fuente y el servidor
    const lect = (k, v, m, estado) => { const el = $(`[data-e-lect="${k}"]`); if (!el) return; el.hidden = v === null; if (v === null) return; el.className = `lectura lectura--${estado}`; $('[data-valor]', el).innerHTML = v; $('[data-meta]', el).innerHTML = m; };
    const [c0, c1] = r.circuitos;
    for (const [k, c] of [['c0', c0], ['c1', c1]]) {
      if (!c) { lect(k, null); continue; }
      $(`[data-e-lect="${k}"] .lectura__l`).textContent = Nombre(c.id);
      if (!c.vivo) { lect(k, `0 <small>A</small>`, banco.botados[c.id] ? TX.botado : TX.sin_luz, 'neutro'); continue; }
      lect(k, `${num(c.amp, 1)} <small>A</small>`, TX.l_circuito_m.replace('{pct}', num(c.pct)).replace('{breaker}', num(c.breaker)).replace('{v}', String(r.v)), c.pct > 100 ? 'rojo' : c.pct > 80 ? 'ambar' : 'verde');
    }
    const pcts = r.fuentes.map((x) => (x.w ? `${num(x.pct)} %` : '—'));
    const f = pcts.every((x) => x === pcts[0]) ? `${pcts[0]}${r.prendido ? ` <small>${TX.cada_una}</small>` : ''}` : pcts.join(' · ');
    const peor = Math.max(...r.fuentes.map((x) => x.pide));
    lect('fuentes', f, TX.l_fuentes_m.replace('{cap}', num(r.cap)).replace('{v}', String(r.v)), !r.prendido ? 'neutro' : peor > 100 ? 'rojo' : 'verde');
    lect('servidor', r.prendido ? `${num(P.total)} <small>W</small>` : TX.apagado, TX.l_servidor_m, r.prendido ? 'neutro' : 'rojo');
    // el calor de cada breaker: cuánto le falta para botarse
    $$('[data-e-calor]').forEach((el) => {
      const c = r.circuitos.find((x) => x.id === el.dataset.eCalor);
      el.hidden = !c;
      if (!c) return;
      const h = banco.calor[c.id] || 0;
      $('i', el).style.width = `${Math.round(100 * h)}%`;
      el.classList.toggle('is-caliente', c.vivo && c.veces > 1);
      $('[data-e-calor-t]', el).innerHTML = (c.vivo && c.veces > 1 ? TX.calor_si.replace('{banda}', banda(c)) : c.vivo ? TX.calor_no : TX.calor_sin).replace('{circuito}', Nombre(c.id));
    });
    // la frase de estado
    const frase = $('[data-e-frase]');
    let k = 'bien';
    const sobre = r.circuitos.find((c) => c.vivo && c.pct > 100), regla = r.circuitos.find((c) => c.vivo && !c.regla);
    const sinUno = aguantaSinUno(D, est);
    if (!r.prendido) k = banco.porque === 'fuente' ? 'apagado_fuente' : 'apagado_luz';
    else if (sobre) k = 'sobre';
    else if (regla) k = 'regla';
    else if (r.n < r.fuentes.length) k = 'uno';
    else if (sinUno === false) k = 'mentira';
    const otra = !r.prendido ? null : sinUno === false ? conectar(D, { ...est, caidos: { [r.circuitos[0].id]: true } }).fuentes.find((x) => x.luz) : null;
    frase.className = `estado-frase correr__cabe ${k === 'bien' ? 'is-bien' : 'is-mal'}`;
    frase.innerHTML = TX.frases[k].replace('{circuito}', nombreC((sobre || regla || r.circuitos[0]).id)).replace('{pct}', num((sobre || regla || r.circuitos[0]).pct)).replace('{banda}', sobre ? banda(sobre) : '').replace('{pide}', otra ? num(otra.pide) : '').replace('{v}', String(r.v));
    $('[data-e-reloj]').textContent = reloj(banco.t);
    const caidoA = r.circuitos[0] && banco.caidos[r.circuitos[0].id];
    bTumbar.textContent = (caidoA ? TX.subir : TX.tumbar).replace('{circuito}', nombreC(r.circuitos[0].id));
    bPrender.hidden = r.prendido && !Object.values(banco.caidos).some(Boolean);
    $('[data-e-bitacora]').innerHTML = bitacora.join('');
    // la meta de la carga continua: entre el 80 y el 100 % durante horas, sin botarse
    for (const c of r.circuitos) {
      if (c.vivo && !c.regla && c.veces <= 1) continuo[c.id] = (continuo[c.id] ?? banco.t); else delete continuo[c.id];
      if (continuo[c.id] !== undefined && banco.t - continuo[c.id] >= D.continua_h * 3600) cumplir('regla');
    }
    if (est.instalacion === 'ab220' && est.carga === 'pico' && r.prendido && r.circuitos.some((c) => !c.vivo)) cumplir('aguanta');
    // la escena: solo cuando algo que se ve cambió
    const clave = JSON.stringify([est, r.prendido, r.circuitos.map((c) => [c.vivo, Math.round(c.pct)]), banco.botados, r.fuentes.map((x) => [x.luz, x.w > 0])]);
    if (escena && escena.electrico && (cambio || clave !== ultimaClave)) escena.electrico({ instalacion: est.instalacion, r, botados: { ...banco.botados }, etiquetas: etiquetas(r) });
    ultimaClave = clave;
    window.__enchufarUltimo = { r, est: { ...est }, t: banco.t, calor: { ...banco.calor }, botados: { ...banco.botados }, apagado: banco.apagado };
    pintarMetas();
    return r;
  }

  // ---------------------------------------------------------------- el reloj: el banco avanza y la página se pinta 10 veces por segundo
  function cuadro(ahora) {
    raf = 0;
    if (!activo || !vel) return;
    const dt = Math.min(0.25, (ahora - antes) / 1000); antes = ahora;
    // a ×600 un paso de 0.25 s son 150 s simulados: el motor encuentra el instante exacto de cada disparo
    paso(D, banco, dt * vel);
    if (banco.eventos.length) { recoger(); pintar(true); ultimoPinte = ahora; }
    else if (ahora - ultimoPinte > 100) { pintar(); ultimoPinte = ahora; }
    raf = requestAnimationFrame(cuadro);
  }

  // ---------------------------------------------------------------- las metas (opcionales) y la apuesta
  function cumplir(k) {
    if (!D.metas.includes(k) || metas.has(k)) return;
    metas.add(k); guardar('enchufar-metas', [...metas]); pintarMetas();
  }
  function pintarMetas() {
    $$('[data-e-meta]').forEach((li) => li.classList.toggle('is-hecha', metas.has(li.dataset.eMeta)));
    const n = $('[data-e-metas-n]'); if (n) n.textContent = D.contador.replace('{n}', String(metas.size)).replace('{total}', String(D.metas.length));
  }
  $$('[data-e-apuesta]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => {
    const res = $('[data-e-apuesta-res]');
    $$('[data-e-apuesta]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    res.hidden = false;
    res.querySelector('[data-e-apuesta-v]').innerHTML = b.dataset.eApuesta === D.apuesta.respuesta ? TX.apuesta_bien : TX.apuesta_mal;
  }); });

  // ---------------------------------------------------------------- arrancar
  reiniciar();
  pintar(true);
  ponerVel(0);
  const api = {
    activar: (on) => { activo = on; if (on && vel && !raf) { antes = performance.now(); raf = requestAnimationFrame(cuadro); } },
    conEscena: (t) => { escena = t; pintar(true); },
    elegir, ponerVel, pintar,
    // para las pruebas: correr el banco t segundos simulados de golpe
    correr: (s) => { paso(D, banco, s); recoger(); pintar(true); return window.__enchufarUltimo; },
    get est() { return { ...est }; }, get metas() { return [...metas]; }, get activo() { return activo; }, get vel() { return vel; },
  };
  window.__enchufar = api;          // para tools/check.mjs
  return api;
}

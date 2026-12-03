// «El cuarto» (simulador 7): el panel «Pásale el fin de semana». Eliges el aire del cuarto (el del edificio, el
// minisplit de 1 tonelada o dos de 2 con N+1), el UPS (ninguno, sin cable de señal o con señal), dónde va la BMC y qué
// servidor y cuánto trabaja; corres el reloj de viernes a las 18:00 a lunes a las 9:00 y ves la temperatura como banda,
// lo que entra y lo que saca el aire, la batería y el servidor. Se provoca un apagón, se descompone un minisplit y
// alguien de internet busca BMCs. Todas las cuentas son de motor/cuarto.mjs; los números, de los hechos con fuente (ya
// convertidos por el build en D). La página trae todo escrito; esto solo lo prende. Sin la escena 3D funciona igual.
import { nuevoCuarto, paso, cortarLuz, romperMinisplit, escanear, balance, wattsServidor, autonomiaMin, cuando, estadoTemp, throttling, umbrales } from './motor/cuarto.mjs';

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const num = (x, d = 0) => x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });

export function crearCorrer(D, { guardar, recordar }) {
  const TX = D.textos;
  const I = D.inicial;
  const guardado = recordar('cuarto', null) || {};
  const est = { ...I, ...Object.fromEntries(Object.entries(guardado).filter(([k, v]) => k in I && v !== undefined)) };
  if (!D.aires[est.aire]) est.aire = I.aire;
  if (!D.servidores[est.servidor]) est.servidor = I.servidor;
  if (!D.cargas.includes(est.carga)) est.carga = I.carga;
  if (!['no', 'sin_senal', 'senal'].includes(est.ups)) est.ups = I.ups;
  if (!['oficina', 'internet', 'vlan'].includes(est.bmc)) est.bmc = I.bmc;
  const metas = new Set(recordar('cuarto-metas', []).filter((k) => D.metas.includes(k)));
  let m = nuevoCuarto(D, est), vel = est.vel || 0, escena = null, activo = false, raf = 0, antes = 0, ultimoPinte = 0, rotoAlguna = false;
  const bitacora = [];

  // ---------------------------------------------------------------- formato
  const hora = (t) => { const c = cuando(D, t), h = Math.floor(c.hora), mi = Math.floor((c.hora - h) * 60); return `${TX.dias[c.dia]} ${String(h).padStart(2, '0')}:${String(mi).padStart(2, '0')}`; };
  const grados = (x) => `${num(x, 1)} °C`;
  const tope = () => umbrales(D, est).tarjeta;
  const banda = () => {
    const { lo, hi } = m.temp, T = tope();
    const alto = hi >= T - 1e-9 ? TX.mas_de.replace('{t}', num(T)) : grados(hi);
    return hi - lo < 0.05 ? grados(lo) : `${num(lo, 1)} – ${alto}`;
  };

  // ---------------------------------------------------------------- los controles
  const reiniciar = () => { m = nuevoCuarto(D, est); rotoAlguna = false; bitacora.length = 0; anotar({ t: 0, tipo: 'inicio' }); };
  const elegir = (attr, valor) => { est[attr] = valor; guardar('cuarto', est); reiniciar(); pintar(true); };
  for (const attr of ['aire', 'ups', 'bmc', 'servidor', 'carga']) $$(`[data-c-${attr}]`).forEach((b) => { b.disabled = false; b.addEventListener('click', () => elegir(attr, b.getAttribute(`data-c-${attr}`))); });
  for (const k of ['sensor', 'arranque']) { const c = $(`[data-c-${k}]`); c.disabled = false; c.checked = !!est[k]; c.addEventListener('change', () => { est[k] = c.checked; guardar('cuarto', est); pintar(true); }); }
  $$('[data-c-vel]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => ponerVel(Number(b.dataset.cVel))); });
  const bLuz = $('[data-c-accion="luz"]'), bRoto = $('[data-c-accion="roto"]'), bEsc = $('[data-c-accion="escanear"]'), bOtra = $('[data-c-accion="otra"]');
  for (const b of [bLuz, bRoto, bEsc, bOtra]) b.disabled = false;
  bLuz.addEventListener('click', () => { cortarLuz(D, est, m, m.luz); recoger(); pintar(true); if (vel === 0) ponerVel(60); });
  bRoto.addEventListener('click', () => { romperMinisplit(D, est, m, 0, !m.roto[0]); if (m.roto[0]) rotoAlguna = true; recoger(); pintar(true); });
  bEsc.addEventListener('click', () => { const r = escanear(D, est); anotar({ t: m.t, tipo: `escaneo_${r}` }); if (r === 'cerrada') cumplir('vlan'); pintar(true); });
  bOtra.addEventListener('click', () => { reiniciar(); pintar(true); });
  function ponerVel(v) {
    vel = v;
    $$('[data-c-vel]').forEach((b) => b.setAttribute('aria-pressed', String(Number(b.dataset.cVel) === vel)));
    if (vel && !raf && activo) { antes = performance.now(); raf = requestAnimationFrame(cuadro); }
  }

  // ---------------------------------------------------------------- la bitácora: lo que pasó, con su día y su hora
  function anotar(ev) {
    let k = ev.tipo;
    if (k === 'cruza') k = `cruza_${ev.umbral}_${ev.orilla}`;
    if (k === 'cruza_reco_hi' && !est.sensor) k = 'cruza_reco_hi_nadie';
    if (k === 'apagon') k = `apagon_${ev.ups}`;
    const t = TX.eventos[k];
    if (!t) return;
    const w = wattsServidor(D, est);
    const txt = t.replace('{t}', ev.valor !== undefined ? num(ev.valor) : '').replace('{min}', num(autonomiaMin(D, w), 1)).replace('{quedan}', num(D.ups.apagar_min)).replace('{cual}', String((ev.cual || 0) + 1));
    bitacora.unshift(`<li><b>${hora(ev.t)}</b> ${txt}</li>`);
    if (bitacora.length > 40) bitacora.pop();
    // las metas que salen de un evento
    if (ev.tipo === 'apagado_bien') cumplir('bien');
    if (ev.tipo === 'golpe_bateria') cumplir('golpe');
    if (ev.tipo === 'lunes' && m.max.hi <= D.temp.reco_max && m.servidor === 'prendido') { cumplir('finde'); if (est.aire === 'dos' && rotoAlguna) cumplir('n1'); }
  }
  function recoger() { for (const ev of m.eventos) anotar(ev); m.eventos.length = 0; }

  // ---------------------------------------------------------------- pintar lo que dice el motor
  let ultimaClave = '';
  function pintar(cambio = false) {
    for (const attr of ['aire', 'ups', 'bmc', 'servidor', 'carga']) $$(`[data-c-${attr}]`).forEach((b) => b.setAttribute('aria-pressed', String(b.getAttribute(`data-c-${attr}`) === est[attr])));
    const b = balance(D, est, m), w = wattsServidor(D, est), U = umbrales(D, est);
    const eT = estadoTemp(D, est, m), th = throttling(D, est, m);
    const lect = (k, v, meta, estado) => { const el = $(`[data-c-lect="${k}"]`); el.className = `lectura lectura--${estado}`; $('[data-valor]', el).innerHTML = v; $('[data-meta]', el).innerHTML = meta; };
    lect('temp', banda(), TX.l_temp_m.replace('{reco}', num(U.reco)), eT === 'bien' ? 'verde' : eT === 'fuera' ? 'ambar' : 'rojo');
    const sacaTxt = b.edif ? TX.aire_edificio : !b.sopla.some(Boolean) ? TX.aire_nada : `${num(b.saca)} <small>W</small>`;
    lect('aire', sacaTxt, TX.l_aire_m.replace('{entra}', num(b.entra)), b.edif || b.saca >= b.entra ? 'verde' : 'rojo');
    const quedan = m.bateria * autonomiaMin(D, w);
    const upsV = est.ups === 'no' ? TX.ups_no : m.luz ? TX.ups_luz : m.servidor !== 'prendido' ? TX.ups_fin : `${num(100 * m.bateria)} <small>%</small>`;
    const upsM = est.ups === 'no' ? TX.l_ups_m_no : m.luz ? TX.l_ups_m.replace('{min}', num(autonomiaMin(D, w), 1)) : TX.l_ups_m_bat.replace('{quedan}', num(quedan, 1));
    lect('ups', upsV, upsM, est.ups === 'no' ? 'rojo' : m.luz ? 'verde' : 'ambar');
    const sv = m.servidor === 'apagado_bien' ? TX.sv_bien : m.servidor === 'golpe' ? TX.sv_golpe : th === 'seguro' ? TX.sv_throttling : th === 'posible' ? TX.sv_posible : TX.sv_prendido;
    lect('servidor', sv, TX.l_servidor_m.replace('{w}', num(m.servidor === 'prendido' ? w : 0)), m.servidor === 'golpe' ? 'rojo' : m.servidor === 'apagado_bien' ? 'neutro' : th ? 'ambar' : 'verde');
    // el termómetro: la banda entre las dos orillas
    const termo = $('[data-c-termo]'), lo0 = Number(termo.dataset.lo), hi0 = Number(termo.dataset.hi), pos = (x) => Math.max(0, Math.min(100, (100 * (x - lo0)) / (hi0 - lo0)));
    const bd = $('[data-c-banda]'), a = pos(m.temp.lo), z = pos(m.temp.hi);
    bd.style.left = `${a}%`; bd.style.width = `${Math.max(0.8, z - a)}%`; bd.className = `termo__banda is-${eT}`;
    // la frase de estado
    let k = 'bien';
    if (m.servidor === 'golpe') k = 'golpe';
    else if (m.servidor === 'apagado_bien') k = 'apagado_bien';
    else if (th === 'seguro') k = 'throttling';
    else if (th === 'posible') k = est.sensor ? 'posible_alerta' : 'posible';
    else if (eT === 'fuera') k = 'fuera';
    else if (!m.luz) k = 'bateria';
    else if (est.bmc === 'internet') k = 'bmc_internet';
    else if (m.fin) k = 'lunes';
    const frase = $('[data-c-frase]');
    frase.className = `estado-frase correr__cabe ${k === 'bien' || k === 'lunes' || k === 'apagado_bien' ? 'is-bien' : 'is-mal'}`;
    frase.innerHTML = TX.frases[k].replace('{banda}', banda()).replace('{quedan}', num(quedan, 1)).replace('{chasis}', num(U.chasis)).replace('{reco}', num(U.reco)).replace('{tarjeta}', num(U.tarjeta));
    if (th === 'posible' && !est.sensor) cumplir('silencio');
    $('[data-c-reloj]').textContent = hora(m.t);
    bLuz.textContent = m.luz ? TX.apagon : TX.vuelve;
    bRoto.hidden = !D.aires[est.aire].minisplits.length;
    bRoto.textContent = m.roto[0] ? TX.arreglar_ms : TX.romper_ms;
    $('[data-c-bitacora]').innerHTML = bitacora.join('');
    // la escena: solo cuando algo que se ve cambió
    const ms = D.aires[est.aire].minisplits;
    const aparatos = {};
    ms.forEach((x, i) => { aparatos[`m${i + 1}`] = { estado: m.roto[i] ? 'roto' : b.sopla[i] ? 'sopla' : 'apagado' }; });
    if (est.aire === 'edificio') aparatos.edificio = { estado: b.edif ? 'sopla' : 'apagado' };
    const upsDa = est.ups !== 'no' && (m.luz || (m.servidor === 'prendido' && m.bateria > 0));
    const E = TX.etq;
    const etiquetas = {
      sensor: `${E.sensor} · ${banda()}`, servidor: sv.replace(/<[^>]+>/g, ''),
      bmc: E.bmc[est.bmc], ups: m.luz ? E.ups_luz : upsDa ? E.ups_bat.replace('{pct}', num(100 * m.bateria)) : E.ups_fin,
      edificio: b.edif ? E.edificio_si : E.edificio_no,
    };
    ms.forEach((x, i) => { etiquetas[`m${i + 1}`] = E[`ms_${aparatos[`m${i + 1}`].estado}`].replace('{t}', num(x)); });
    const s = { luz: m.luz, fuentes: [m.luz || upsDa, m.luz], prendido: m.servidor === 'prendido', ups: est.ups, upsDa, aparatos, temp: { estado: eT }, bmc: est.bmc, throttling: !!th, etiquetas };
    const clave = JSON.stringify(s);
    if (escena && escena.cuarto && (cambio || clave !== ultimaClave)) escena.cuarto(s);
    ultimaClave = clave;
    window.__cuartoUltimo = { est: { ...est }, t: m.t, temp: { ...m.temp }, max: { ...m.max }, luz: m.luz, servidor: m.servidor, bateria: m.bateria, throttling: th, estadoTemp: eT, fin: m.fin, balance: b };
    pintarMetas();
  }

  // ---------------------------------------------------------------- el reloj: el cuarto avanza y la página se pinta 10 veces por segundo
  function cuadro(ahora) {
    raf = 0;
    if (!activo || !vel) return;
    const dt = Math.min(0.25, (ahora - antes) / 1000); antes = ahora;
    paso(D, est, m, dt * vel);
    if (m.eventos.length) { recoger(); pintar(true); ultimoPinte = ahora; }
    else if (ahora - ultimoPinte > 100) { pintar(); ultimoPinte = ahora; }
    if (m.fin) { ponerVel(0); pintar(true); return; }
    raf = requestAnimationFrame(cuadro);
  }

  // ---------------------------------------------------------------- las metas (opcionales) y la apuesta
  function cumplir(k) {
    if (!D.metas.includes(k) || metas.has(k)) return;
    metas.add(k); guardar('cuarto-metas', [...metas]); pintarMetas();
  }
  function pintarMetas() {
    $$('[data-c-meta]').forEach((li) => li.classList.toggle('is-hecha', metas.has(li.dataset.cMeta)));
    const n = $('[data-c-metas-n]'); if (n) n.textContent = D.contador.replace('{n}', String(metas.size)).replace('{total}', String(D.metas.length));
  }
  $$('[data-c-apuesta]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => {
    const res = $('[data-c-apuesta-res]');
    $$('[data-c-apuesta]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    res.hidden = false;
    res.querySelector('[data-c-apuesta-v]').innerHTML = b.dataset.cApuesta === D.apuesta.respuesta ? TX.apuesta_bien : TX.apuesta_mal;
  }); });

  // ---------------------------------------------------------------- arrancar
  reiniciar();
  pintar(true);
  ponerVel(vel);
  const api = {
    activar: (on) => { activo = on; if (on && vel && !raf) { antes = performance.now(); raf = requestAnimationFrame(cuadro); } },
    conEscena: (t) => { escena = t; pintar(true); },
    elegir, ponerVel, pintar,
    // para las pruebas: correr el cuarto s segundos simulados de golpe
    correr: (s) => { paso(D, est, m, s); recoger(); pintar(true); return window.__cuartoUltimo; },
    get est() { return { ...est }; }, get metas() { return [...metas]; }, get activo() { return activo; }, get vel() { return vel; },
  };
  window.__cuarto = api;          // para tools/check.mjs
  return api;
}

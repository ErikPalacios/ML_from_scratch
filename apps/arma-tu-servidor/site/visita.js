// «La escala»: el panel de la visita. Tres paradas: el HGX en el cuarto (los amperes, los circuitos y el calor), el radio
// de la falla (las 8 GPUs en réplicas o en tensor parallel, y una que falla) y el rack NVL72 de cada generación (el aire
// que haría falta). Todas las cuentas son de motor/escala.mjs; los números, de hechos con fuente (ya convertidos por el
// build en D). La página trae todo escrito; esto solo lo prende y le pasa a la escena lo que tiene que pintar.
import { hgx, falla, rack } from './motor/escala.mjs';

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const num = (x, d) => x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const tiempo = (s) => (!Number.isFinite(s) ? null : s >= 5400 ? `${num(s / 3600, 1)} h` : s >= 90 ? `${num(s / 60, 1)} min` : `${num(s, s < 10 ? 1 : 0)} s`);
// la vista de la escena en cada parada
const VISTA = { hgx: 'cuarto', falla: 'hgx', rack: 'nvl72' };
const llenar = (t, o) => Object.entries(o).reduce((s, [k, v]) => s.split(`{${k}}`).join(v ?? ''), t);

export function crearCorrer(D, { quieto, guardar, recordar }) {
  const TX = D.textos, I = D.inicial, CLAVE = `escala-${D.id}`;
  const guardado = recordar(CLAVE, null) || {};
  const est = { ...I, ...Object.fromEntries(Object.entries(guardado).filter(([k, v]) => k in I && v !== undefined)), caida: null };
  if (!['hgx', 'falla', 'rack'].includes(est.parada)) est.parada = I.parada;
  if (!D.modelos[est.modelo]) est.modelo = I.modelo;
  if (!D.repartos.includes(Number(est.tp))) est.tp = I.tp;
  if (!D.nvl72[est.gen]) est.gen = I.gen;
  const metas = new Set(recordar(`${CLAVE}-metas`, []).filter((k) => D.metas.includes(k)));
  const gensVistas = new Set();
  let escena = null, timers = [], botado = false, adelantar = 1, vistaPuesta = null;

  // ---------------------------------------------------------------- los controles
  const ATTRS = ['parada', 'aire', 'modelo', 'tp', 'enlace', 'caida', 'gen'];
  const elegir = (attr, v) => {
    est[attr] = attr === 'tp' ? Number(v) : attr === 'caida' ? (v === '' ? null : Number(v)) : v;
    if (attr !== 'caida') guardar(CLAVE, { ...est, caida: undefined });
    if (attr === 'parada' || attr === 'aire') { parar(); botado = false; }
    pintar();
  };
  for (const a of ATTRS) $$(`[data-e-${a}]`).forEach((b) => { b.disabled = false; b.addEventListener('click', () => elegir(a, b.getAttribute(`data-e-${a}`))); });
  const bEnchufar = $('[data-e-accion="enchufar"]');
  bEnchufar.disabled = false;
  bEnchufar.addEventListener('click', () => enchufar());
  $$('[data-e-apuesta-o]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => {
    $$('[data-e-apuesta-o]').forEach((x) => { x.setAttribute('aria-pressed', String(x === b)); x.classList.toggle('is-correcta', Number(x.dataset.eApuestaO) === D.apuesta.respuesta); });
    $('[data-e-apuesta-r]').hidden = false;
  }); });

  // ---------------------------------------------------------------- pintar
  const nota = $('[data-e-nota]'), estado = $('[data-e-estado]'), frase = $('[data-e-frase]');
  const lect = (k, v, cl, n) => { const el = $(`[data-e-lect="${k}"]`); if (!el) return; el.className = `lectura lectura--${cl}`; $('[data-valor]', el).innerHTML = v; if (n !== undefined) $('[data-nota]', el).innerHTML = n; };
  function pintar() {
    for (const a of ATTRS) $$(`[data-e-${a}]`).forEach((b) => b.setAttribute('aria-pressed', String(b.getAttribute(`data-e-${a}`) === (est[a] == null ? '' : String(est[a])))));
    $$('[data-e-sec]').forEach((s) => { s.hidden = s.dataset.eSec !== est.parada; });
    $$('[data-e-lects]').forEach((s) => { s.hidden = s.dataset.eLects !== est.parada; });
    $('[data-e-breaker]').hidden = !(est.parada === 'hgx' && (timers.length || botado));
    const s = { parada: est.parada, etiquetas: {} };
    if (est.parada === 'hgx') pintarHgx(s);
    else if (est.parada === 'falla') pintarFalla(s);
    else pintarRack(s);
    if (escena && escena.escala) escena.escala(s);
    if (escena && escena.vista && vistaPuesta !== est.parada) { vistaPuesta = est.parada; escena.vista(VISTA[est.parada]); $$('[data-vista]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.vista === VISTA[est.parada]))); }
    pintarMetas();
  }
  function pintarHgx(s) {
    const h = hgx(D);
    frase.className = 'correr__cabe is-mal';
    frase.innerHTML = llenar(TX.frase.hgx, { a: num(h.amp, 0), breaker: num(D.electrico.breaker, 0) });
    lect('hgx-kw', `${num(h.P / 1000, 1)} kW`, 'rojo', llenar(TX.m.hgx_kw, {}));
    lect('hgx-amp', `${num(h.amp, 0)} A`, 'rojo', llenar(TX.m.hgx_amp, { v: num(D.electrico.v, 0), pide: num(h.pide, 0) }));
    lect('hgx-circuito', `${num(h.pct, 0)} %`, 'rojo', llenar(botado ? TX.m.hgx_botado : TX.m.hgx_circuito, { a: num(h.porCircuito, 0), breaker: num(D.electrico.breaker, 0), min: tiempo(h.disparo.min), max: tiempo(h.disparo.max) }));
    lect('hgx-toneladas', `${num(h.toneladas, 1)} t`, 'rojo', llenar(TX.m.hgx_toneladas, { n: String(h.hacen_falta), n1: String(h.n_mas_1) }));
    lect('hgx-aire', `${num(h.aire, 0)} W`, 'ambar', llenar(TX.m.hgx_aire, { neto: num(h.neto, 0) }));
    const con = est.aire === 'con', a = con ? h.a27 : h.s27;
    lect('hgx-calor', tiempo(a.hi) || '—', 'rojo', llenar(con ? TX.m.hgx_calor_con : TX.m.hgx_calor_sin, { hi: tiempo(a.hi) || '—', lo: tiempo(a.lo) || TX.nunca, t35: tiempo(h.a35.hi) || '—' }));
    s.etiquetas.hgx = llenar(TX.etq.hgx, { kw: num(h.P / 1000, 1), a: num(h.amp, 0) });
    s.cuarto = cuartoEscena(!botado);
    if (!timers.length && !botado) { estado.textContent = ''; nota.innerHTML = TX.nota.hgx; }
    if (!con) cumplir('aire');
  }
  function pintarFalla(s) {
    const r = falla(D, est), N = D.gpus;
    if (r.arranca) {
      frase.className = 'correr__cabe is-mal';
      frase.innerHTML = llenar(TX.frase.no_arranca[r.arranca], { n: String(r.n), min: String(D.minimos[est.modelo]) });
      for (const k of ['copias', 'pierde', 'caben', 'lee']) lect(`falla-${k}`, '—', 'neutro', TX.m.sin);
      nota.innerHTML = llenar(TX.nota.no_arranca, { min: String(D.minimos[est.modelo]) });
    } else {
      const cayo = est.caida != null;
      frase.className = `correr__cabe ${cayo ? 'is-mal' : 'is-bien'}`;
      frase.innerHTML = llenar(cayo ? TX.frase.cayo : TX.frase.falla[r.n === 1 ? 'rep' : r.n === N ? 'todo' : 'mitad'], { copias: String(r.copias), n: String(r.n), k: cayo ? String(est.caida + 1) : '', perdidas: String(r.perdidas), vivas: String(r.vivas) });
      lect('falla-copias', `${r.vivas} / ${r.copias}`, cayo ? (r.vivas ? 'ambar' : 'rojo') : 'verde', llenar(TX.m.copias, { n: String(r.n) }));
      lect('falla-pierde', `${num(100 * (cayo ? r.perdida_frac : 0), Number.isInteger(100 * r.perdida_frac) || !cayo ? 0 : 1)} %`, !cayo ? 'verde' : r.vivas ? 'ambar' : 'rojo', llenar(cayo ? TX.m.pierde : TX.m.pierde_nada, { perdidas_n: String(r.perdidas), de: String(N) }));
      lect('falla-caben', `${r.caben}`, cayo && !r.vivas ? 'rojo' : 'verde', llenar(TX.m.caben, { todas: String(r.caben_todas), por: String(r.mem.caben) }));
      // por PCIe: lo mismo contra lo que tarda con NVLink
      const pcie = est.enlace === 'pcie', rNv = pcie ? falla(D, { ...est, enlace: 'nvlink' }) : null;
      lect('falla-lee', `${num(r.t.prefill_s, 2)} s`, pcie && r.n > 1 ? 'ambar' : 'verde', r.n === 1 ? TX.m.lee_rep : pcie ? llenar(TX.m.lee_pcie, { cable: num(r.t.cable_s, 2), cable_nv: num(rNv.t.cable_s, 3) }) : llenar(TX.m.lee_tp, { cable: num(r.t.cable_s, 3), cable_pcie: r.tPcie ? num(r.tPcie.cable_s, 2) : '—' }));
      nota.innerHTML = cayo ? llenar(r.vivas ? TX.nota.cayo_parte : TX.nota.cayo_todo, { k: String(est.caida + 1), n: String(r.n), vivas: String(r.vivas), copias: String(r.copias) }) : TX.nota.falla;
      if (cayo && r.n === N) cumplir('radio8');
      if (cayo && r.n === 1) cumplir('radio1');
      if (est.modelo === D.metas_de.grande && r.n === D.minimos[est.modelo] && cayo) cumplir('minimo');
      if (r.n > 1 && est.enlace === 'pcie') cumplir('nvlink');
    }
    estado.textContent = '';
    s.falla = { grupo: r.grupo, caida: r.arranca ? null : est.caida, arranca: !r.arranca };
    s.etiquetas.hgx = llenar(TX.etq.falla, { copias: String(r.copias), n: String(r.n) });
    if (est.caida != null && !r.arranca) s.etiquetas.caida = llenar(TX.etq.caida, { k: String(est.caida + 1) });
    s.cuarto = cuartoEscena(true);
  }
  function pintarRack(s) {
    const r = rack(D, est);
    gensVistas.add(est.gen);
    frase.className = 'correr__cabe is-mal';
    frase.innerHTML = llenar(TX.frase.rack, { nombre: TX.gens[est.gen], kw: num(r.kw, 0), x: num(r.veces_hgx, 0) });
    lect('rack-kw', `${num(r.kw, 0)} kW`, 'rojo', r.oficial ? TX.m.kw_oficial : TX.m.kw_terceros);
    lect('rack-toneladas', `${num(r.toneladas, 0)} t`, 'rojo', llenar(TX.m.rack_t, {}));
    lect('rack-caudal', `${num(r.caudal, 1)} m³/s`, 'rojo', llenar(TX.m.caudal, { cfm: num(r.cfm, 0), por_kw: num(D.aire.cfm_kw, 0) }));
    lect('rack-renueva', `${num(r.renueva_s, 1)} s`, 'rojo', TX.m.renueva);
    lect('rack-minisplits', String(r.minisplits), 'rojo', TX.m.minisplits);
    estado.textContent = '';
    nota.innerHTML = llenar(TX.nota.rack, { nombre: TX.gens[est.gen] });
    s.etiquetas.nvl72 = llenar(TX.etq.nvl72, { nombre: TX.gens[est.gen], kw: num(r.kw, 0) });
    s.cuarto = cuartoEscena(true);
    if (D.metas.includes('generaciones') && Object.keys(D.nvl72).every((g) => gensVistas.has(g))) cumplir('generaciones');
  }
  // el cuarto de fondo: con luz (o sin ella, si el HGX botó los breakers), sus dos minisplits prendidos y el UPS
  function cuartoEscena(luz) {
    return { luz, prendido: luz, fuentes: [luz, luz], ups: 'senal', upsDa: true, throttling: false, bmc: 'vlan', temp: { estado: luz ? 'bien' : 'peligro' },
      aparatos: { m1: { estado: est.parada === 'hgx' && est.aire === 'sin' ? 'apagado' : 'sopla' }, m2: { estado: est.parada === 'hgx' && est.aire === 'sin' ? 'apagado' : 'sopla' } }, etiquetas: {} };
  }

  // ---------------------------------------------------------------- «Enchúfalo»: los dos breakers de 20 A se calientan y se botan
  function parar() { timers.forEach((t) => clearTimeout(t)); timers = []; adelantar = 1; }
  function enchufar() {
    parar(); botado = false;
    const h = hgx(D);
    if (!Number.isFinite(h.disparo.medio)) { nota.innerHTML = TX.nota.aguanta; return; }
    const barra = $('[data-e-breaker]'), b = $('b', barra);
    barra.hidden = false;
    let hecho = quieto ? h.disparo.medio : 0, antes = performance.now();
    setTimeout(() => { const x = $('[data-e-adelantar]'); if (x) x.addEventListener('click', () => { adelantar = quieto ? 1e6 : 10; }); });
    nota.innerHTML = `${llenar(TX.nota.calienta, { a: num(h.porCircuito, 0), pct: num(h.pct, 0), min: tiempo(h.disparo.min), max: tiempo(h.disparo.max), medio: tiempo(h.disparo.medio) })} <button type="button" class="btn btn--chico" data-e-adelantar>${TX.adelantar}</button>`;
    const tick = () => {
      const ahora = performance.now(); hecho = Math.min(h.disparo.medio, hecho + ((ahora - antes) / 1000) * adelantar); antes = ahora;
      b.style.width = `${(100 * hecho) / h.disparo.medio}%`;
      const falta = h.disparo.medio - hecho;
      $('[data-e-breaker-n]').textContent = tiempo(falta) || '0 s';
      estado.textContent = llenar(TX.estado_breaker, { s: tiempo(falta) || '0 s' });
      if (falta <= 1e-6) { timers = []; botado = true; estado.textContent = TX.estado_botado; cumplir('hgx'); pintar(); nota.innerHTML = llenar(TX.nota.botado, { medio: tiempo(h.disparo.medio) }); return; }
      timers.push(setTimeout(tick, quieto ? 0 : 100));
    };
    tick();
  }

  // ---------------------------------------------------------------- las metas (opcionales)
  function cumplir(k) {
    if (!D.metas.includes(k) || metas.has(k)) return;
    metas.add(k); guardar(`${CLAVE}-metas`, [...metas]); pintarMetas();
  }
  function pintarMetas() {
    $$('[data-e-meta]').forEach((li) => li.classList.toggle('is-hecha', metas.has(li.dataset.eMeta)));
    const n = $('[data-e-metas-n]'); if (n) n.textContent = D.contador.replace('{n}', String(metas.size)).replace('{total}', String(D.metas.length));
  }

  pintar();
  const api = {
    activar: (on) => { if (!on) parar(); pintar(); },
    conEscena: (t) => { escena = t; vistaPuesta = null; pintar(); },
    elegir, pintar, enchufar,
    get est() { return { ...est }; }, get metas() { return [...metas]; }, get botado() { return botado; },
  };
  window.__visita = api;          // para tools/check.mjs
  return api;
}

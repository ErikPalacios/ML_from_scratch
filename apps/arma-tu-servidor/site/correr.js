// «Córrele un modelo» (simulador 1, la Jetson): elige la Jetson, el modelo, el formato, el disco, si va el escritorio y
// el contexto; la barra de memoria dice si cabe, la carga tarda lo que tarda el disco y la pantalla escribe a los
// tokens por segundo que midió NVIDIA (o al estimado, que lo dice). Todas las cuentas son de motor/jetson.mjs; los
// números, de los hechos con fuente de content/equipos/jetson.json (ya convertidos por el build en D). La página trae
// todo escrito; esto solo lo prende. Sin la escena 3D funciona igual.
import { correr, apilar, pesosGB } from './motor/jetson.mjs';
import { precargaJetson } from './motor/precarga.mjs';
import { pintarPrecarga } from './precarga.js';

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const num = (x, d) => x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const gb = (x) => `${num(x, x >= 10 ? 0 : 1)} GB`;
const tiempo = (s) => (s >= 90 ? `${num(s / 60, 1)} min` : `${num(s, s < 10 ? 1 : 0)} s`);

export function crearCorrer(D, { quieto, guardar, recordar }) {
  const TX = D.textos;
  const I = D.inicial;
  const guardado = recordar('correr', null) || {};
  const est = { ...I, ...Object.fromEntries(Object.entries(guardado).filter(([k, v]) => k in I && v !== undefined)) };
  if (!D.jetsons[est.jetson]) est.jetson = I.jetson;
  if (!D.modelos[est.modelo] || !D.modelos[est.modelo].jetson) est.modelo = I.modelo;
  if (!D.formatos[est.formato]) est.formato = I.formato;
  if (!D.almacenes[est.almacen]) est.almacen = I.almacen;
  if (!D.contextos.includes(est.contexto)) est.contexto = I.contexto;
  // la precarga desde la calculadora (?jetson=…&modelo=…&contexto=…): el contexto se redondea al que cabe, y se dice
  const PC = D.precarga ? precargaJetson(D, new URLSearchParams(location.search)) : null;
  if (PC && PC.aplica) { Object.assign(est, PC.est); guardar('correr', est); }
  const metas = new Set(recordar('correr-metas', []).filter((k) => D.metas.includes(k)));
  let cargado = null;              // la clave del modelo que ya está en memoria (no se vuelve a cargar)
  let timers = [], activo = false;
  const vistos = { microsd: null, nvme: null };   // qué tamaños se cargaron desde cada disco (para la meta)

  // ---------------------------------------------------------------- los controles
  const elegir = (attr, valor) => {
    if (attr === 'escritorio') est.escritorio = valor === 'si';
    else if (attr === 'contexto') est.contexto = Number(valor);
    else est[attr] = valor;
    guardar('correr', est);
    parar();
    pintar();
  };
  for (const attr of ['jetson', 'modelo', 'formato', 'almacen', 'escritorio', 'contexto']) {
    $$(`[data-c-${attr}]`).forEach((b) => { b.disabled = false; b.addEventListener('click', () => elegir(attr, b.getAttribute(`data-c-${attr}`))); });
  }
  const botonPreguntar = $('[data-c-accion="preguntar"]');
  botonPreguntar.disabled = false;
  botonPreguntar.addEventListener('click', () => preguntar());

  // ---------------------------------------------------------------- pintar lo que dice el motor
  const clave = () => `${est.jetson}|${est.modelo}|${est.formato}|${est.contexto}`;
  function pintar() {
    const r = correr(D, est), m = r.memoria;
    $$('[data-c-jetson]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.cJetson === est.jetson)));
    $$('[data-c-modelo]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.cModelo === est.modelo)));
    $$('[data-c-formato]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.cFormato === est.formato)));
    $$('[data-c-almacen]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.cAlmacen === est.almacen)));
    $$('[data-c-escritorio]').forEach((b) => b.setAttribute('aria-pressed', String((b.dataset.cEscritorio === 'si') === est.escritorio)));
    $$('[data-c-contexto]').forEach((b) => b.setAttribute('aria-pressed', String(Number(b.dataset.cContexto) === est.contexto)));
    $$('[data-c-ficha]').forEach((d) => { d.hidden = d.dataset.cFicha !== est.jetson; });
    // la barra de memoria: cada parte en proporción a la memoria de la Jetson (lo que se pasa, se recorta y se pinta rojo)
    const barra = $('[data-c-mem]');
    const partes = { sistema: m.sistema, escritorio: m.escritorio, pesos: m.pesos, kv: m.kv };
    let usado = 0;
    for (const [k, v] of Object.entries(partes)) {
      const el = $(`.membar__${k}`, barra);
      const w = Math.max(0, Math.min(v, m.total - usado));
      el.style.width = `${(100 * w) / m.total}%`;
      usado += v;
    }
    barra.classList.toggle('is-llena', !m.cabe);
    const vals = { ...partes, libre: Math.max(0, m.libre) };
    for (const [k, v] of Object.entries(vals)) { const el = $(`[data-c-memv="${k}"]`); if (el) el.textContent = gb(v); }
    $('.membar__l--escritorio').hidden = !est.escritorio;
    const cabe = $('[data-c-cabe]');
    cabe.className = `correr__cabe ${m.cabe ? 'is-bien' : 'is-mal'}`;
    cabe.innerHTML = (m.cabe ? TX.cabe : TX.no_cabe).replace('{usado}', gb(m.usado)).replace('{total}', gb(m.total)).replace('{falta}', gb(-m.libre)).replace('{libre}', gb(m.libre));
    // las lecturas
    const lect = (k, v, estado) => { const el = $(`[data-c-lect="${k}"]`); el.className = `lectura lectura--${estado}`; $('[data-valor]', el).innerHTML = v; };
    lect('pesos', gb(m.pesos), 'neutro');
    lect('carga', tiempo(r.carga.segundos), r.carga.segundos > 30 ? 'ambar' : 'verde');
    if (r.velocidad) {
      const v = r.velocidad;
      lect('tok_s', `${num(v.tok_s, v.tok_s < 10 ? 1 : 0)} <small>tokens/s</small>`, v.tok_s >= 10 ? 'verde' : 'ambar');
      lect('techo', `${num(v.techo, v.techo < 10 ? 1 : 0)} <small>tokens/s</small>`, 'neutro');
      $('[data-c-fuente]').innerHTML = `<span class="fuente fuente--${v.fuente === 'medido' || v.fuente === 'ajustado' ? 'medido' : 'herramienta'}">${TX.chip[v.fuente]}</span> ` + TX.fuente[v.fuente].replace('{ef}', v.eficiencia ? `${Math.round(100 * v.eficiencia)} %` : '').replace('{n}', v.ef ? String(v.ef.n) : '');
    } else {
      lect('tok_s', '—', 'neutro'); lect('techo', '—', 'neutro');
      $('[data-c-fuente]').innerHTML = TX.fuente.no_cabe;
    }
    botonPreguntar.textContent = cargado === clave() ? TX.otra_vez : TX.preguntar;
    pintarMetas();
    return r;
  }

  // ---------------------------------------------------------------- la pantalla: cargar y escribir
  const pantalla = { estado: $('[data-c-estado]'), resp: $('[data-c-resp]'), carga: $('[data-c-carga]'), cuerpo: $('[data-c-cuerpo]') };
  function parar() { timers.forEach((t) => clearTimeout(t)); timers = []; pantalla.carga.hidden = true; pantalla.resp.classList.remove('is-escribe'); window.__correrUltimo = null; }
  const despues = (ms, fn) => { timers.push(setTimeout(fn, ms)); };
  // la espera de la carga se puede adelantar (×10) para no quedarse mirando la barra
  let adelantar = 1;
  function preguntar() {
    parar();
    const r = pintar();
    const ult = { r, fases: [] };
    window.__correrUltimo = ult;
    pantalla.resp.innerHTML = '';
    // en el celular la pantalla queda debajo de los controles: se baja hasta ella
    if (matchMedia('(max-width: 999px)').matches) pantalla.cuerpo.closest('.pantalla').scrollIntoView({ block: 'nearest', behavior: quieto ? 'auto' : 'smooth' });
    if (!r.memoria.cabe) {
      pantalla.estado.textContent = TX.estado_no_cabe;
      pantalla.resp.innerHTML = (est.escritorio ? TX.no_cabe_escritorio : TX.no_cabe_pantalla).replace('{falta}', gb(-r.memoria.libre));
      ult.fases.push('no_cabe');
      if (est.escritorio && correr(D, { ...est, escritorio: false }).memoria.cabe) cumplir('escritorio_pendiente');
      return;
    }
    if (!est.escritorio && correr(D, { ...est, escritorio: true }).memoria.cabe === false) cumplir('escritorio');
    const yaEsta = cargado === clave();
    const seg = yaEsta ? 0 : r.carga.segundos;
    adelantar = 1;
    if (!yaEsta) {
      ult.fases.push('carga');
      pantalla.carga.hidden = false;
      const barra = pantalla.carga.querySelector('i');
      const t0 = performance.now();
      let hecho = 0;
      const tick = () => {
        const dt = (performance.now() - (tick.antes || t0)) / 1000; tick.antes = performance.now();
        hecho = Math.min(seg, hecho + dt * adelantar);
        barra.style.width = `${(100 * hecho) / seg}%`;
        pantalla.estado.innerHTML = TX.estado_carga.replace('{disco}', TX.discos[est.almacen]).replace('{s}', tiempo(seg - hecho)).replace('{gb}', gb(r.memoria.pesos));
        if (hecho >= seg - 1e-6) { pantalla.carga.hidden = true; cargado = clave(); vistos[est.almacen] = { modelo: est.modelo, formato: est.formato, s: seg }; revisarDiscos(); escribir(r, ult); return; }
        despues(quieto ? 0 : 100, tick);
      };
      pantalla.resp.innerHTML = `${TX.cargando.replace('{gb}', gb(r.memoria.pesos)).replace('{disco}', TX.discos[est.almacen]).replace('{s}', tiempo(seg))} <button type="button" class="btn btn--chico" data-c-adelantar>${TX.adelantar}</button>`;
      $('[data-c-adelantar]', pantalla.resp).addEventListener('click', () => { adelantar = quieto ? 1e6 : 10; });
      if (quieto) { hecho = seg; }
      tick();
    } else escribir(r, ult);
  }
  function escribir(r, ult) {
    ult.fases.push('escribe');
    const v = r.velocidad, tokens = D.respuesta, dt = 1000 / v.tok_s;
    pantalla.resp.innerHTML = '';
    pantalla.resp.classList.add('is-escribe');
    const t0 = performance.now();
    let k = 0;
    const tick = () => {
      const deben = Math.min(tokens.length, Math.floor((performance.now() - t0) / dt) + 1);
      if (deben > k) { pantalla.resp.textContent += tokens.slice(k, deben).join(''); k = deben; pantalla.cuerpo.scrollTop = pantalla.cuerpo.scrollHeight; }
      pantalla.estado.innerHTML = TX.estado_escribe.replace('{n}', String(k)).replace('{tok_s}', num(v.tok_s, v.tok_s < 10 ? 1 : 0));
      if (k >= tokens.length) {
        pantalla.resp.classList.remove('is-escribe');
        pantalla.estado.innerHTML = TX.estado_fin.replace('{n}', String(k)).replace('{s}', num((performance.now() - t0) / 1000, 1));
        ult.fases.push('fin'); ult.tokens = k;
        cumplir('escribir');
        if (pesosGB(D.modelos[est.modelo], D.formatos[est.formato]) / D.jetsons[est.jetson].memoria_gb > 0.5) cumplir('grande');
        botonPreguntar.textContent = TX.otra_vez;
        return;
      }
      despues(quieto ? 0 : Math.min(dt, 120), tick);
    };
    if (quieto) { pantalla.resp.textContent = tokens.join(''); k = tokens.length; }
    tick();
  }
  // la meta del disco: el mismo modelo cargado desde la microSD y desde el NVMe
  function revisarDiscos() {
    const a = vistos.microsd, b = vistos.nvme;
    if (a && b && a.modelo === b.modelo && a.formato === b.formato) cumplir('discos');
  }

  // ---------------------------------------------------------------- las metas (opcionales)
  function cumplir(k) {
    if (k === 'escritorio_pendiente') return;
    if (!D.metas.includes(k) || metas.has(k)) return;
    metas.add(k); guardar('correr-metas', [...metas]); pintarMetas();
  }
  function pintarMetas() {
    $$('[data-c-meta]').forEach((li) => li.classList.toggle('is-hecha', metas.has(li.dataset.cMeta)));
    const n = $('[data-c-metas-n]'); if (n) n.textContent = D.contador.replace('{n}', String(metas.size)).replace('{total}', String(D.metas.length));
  }

  // ---------------------------------------------------------------- «¿y si apilo varias?»
  const ap = { ...D.apilar.inicial };
  function pintarApilar() {
    $$('[data-c-a-jetson]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.cAJetson === ap.jetson)));
    $$('[data-c-a-n]').forEach((b) => b.setAttribute('aria-pressed', String(Number(b.dataset.cAN) === ap.n)));
    $$('[data-c-a-modelo]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.cAModelo === ap.modelo)));
    const r = apilar(D, { ...ap, formato: I.formato, contexto: I.contexto });
    const sp = D.apilar.spark;
    // el dibujo: n cajitas con su memoria llena hasta donde llegan los pesos, unidas por el cable
    const porUna = r.libre / r.n, pesosUna = (r.pesos + r.kv) / r.n;
    $('[data-c-a-dibujo]').innerHTML = Array.from({ length: r.n }, (_, k) => `${k ? '<span class="apilar__cable"></span>' : ''}<span class="apilar__caja${r.cabe ? '' : ' is-mal'}"><i style="height:${Math.min(100, (100 * pesosUna) / porUna)}%"></i></span>`).join('');
    const A = TX.apilar;
    let html = (r.cabe ? A.cabe : A.no_cabe)
      .replace('{n}', String(r.n)).replace('{mem}', gb(r.memoriaTotal)).replace('{libre}', gb(r.libre)).replace('{pesos}', gb(r.pesos + r.kv))
      .replace('{techo}', num(r.techo, r.techo < 10 ? 1 : 0));
    if (r.n > 1) html += ' ' + A.cable.replace('{red}', num(r.red_gbs, r.red_gbs < 1 ? 3 : 2).replace(/0+$/, '').replace(/\.$/, '')).replace('{bw}', num(r.bw_gbs, 1).replace(/\.0$/, '')).replace('{veces}', num(r.veces, 0));
    html += ' ' + A.spark.replace('{mem}', gb(sp.n * sp.memoria_gb)).replace('{red}', num(sp.red_gbs, 0)).replace('{veces}', num(sp.bw_gbs / sp.red_gbs, 0));
    $('[data-c-a-res]').innerHTML = html;
    if (r.n > 1 && r.cabe && !apilar(D, { ...ap, n: 1, formato: I.formato, contexto: I.contexto }).cabe) cumplir('apilar');
    window.__apilarUltimo = r;
  }
  for (const [attr, k, conv] of [['a-jetson', 'jetson', String], ['a-n', 'n', Number], ['a-modelo', 'modelo', String]]) {
    $$(`[data-c-${attr}]`).forEach((b) => { b.disabled = false; b.addEventListener('click', () => { ap[k] = conv(b.getAttribute(`data-c-${attr}`)); pintarApilar(); }); });
  }

  // ---------------------------------------------------------------- arrancar
  pantalla.resp.innerHTML = TX.inicio;
  pantalla.estado.textContent = '';
  pintar();
  pintarApilar();
  if (PC && PC.aplica) pintarPrecarga(D.precarga, PC.items, 'c');
  const api = {
    activar: (on) => { activo = on; if (!on) parar(); },
    preguntar, elegir, pintar,
    get est() { return { ...est }; }, get cargado() { return cargado; }, get metas() { return [...metas]; },
    get activo() { return activo; }, get precarga() { return PC; },
  };
  window.__correr = api;          // para tools/check.mjs
  return api;
}

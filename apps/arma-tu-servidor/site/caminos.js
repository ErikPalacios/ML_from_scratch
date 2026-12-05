// «El DGX por dentro» (simulador 13): el panel «Hazlo trabajar» («Mueve los datos»). Cuatro viajes por dentro del
// servidor (cargar el modelo, juntar entre las GPUs, hablar con otro DGX y guardar un checkpoint), cada uno con sus
// opciones, y tres fallas (un U.2, una BlueField-3, la GPU 3). Las cuentas son de motor/caminos.mjs; los números, de
// hechos con fuente (D, del build). La escena (dgx.js, caminos()) ilumina el camino, pinta el tramo más angosto y lo
// caído, y hace correr puntos en el sentido del viaje; la barra de la consola se llena en lo que tarda el viaje.
import { viaje, VIAJES, OPCIONES } from './motor/caminos.mjs';

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const num = (x, d = 0) => (x === null || x === undefined || !Number.isFinite(x) ? '—' : x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }));
const llenar = (t, o) => Object.entries(o).reduce((s, [k, v]) => s.split(`{${k}}`).join(v ?? ''), t || '');
const seg = (s) => (s < 1 ? `${num(s * 1000)} ms` : `${num(s, s < 10 ? 2 : 1)} s`);
const gbs = (x) => `${num(x, Number.isInteger(x) ? 0 : 1)} GB/s`;
const gb = (b) => `${num(b / 1e9)} GB`;
const negritas = (s) => s.replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>');
// la vista de la escena para cada viaje (los caminos se ven a través de todo)
const VISTA = { cargar: 'adentro', juntar: 'gpus', hablar: 'adentro', guardar: 'adentro' };
// hacia dónde corren los datos: a las GPUs, desde ellas o de ida y vuelta
const HACIA = { cargar: 'gpus', juntar: 'ambos', hablar: 'fuera', guardar: 'fuera' };
const BARRA_MAX = 6;            // la barra de la consola tarda lo que el viaje, hasta 6 s (más largo: acelerada)

export function crearCorrer(D, { quieto, guardar, recordar }) {
  const TX = D.textos, N = D.nombres, I = D.inicial, CLAVE = `caminos-${D.id}`;
  const ATTRS = ['viaje', 'modelo', 'origen', 'gds', 'enlace', 'tarjetas', 'destino', 'que', 'falla'];
  const VALIDOS = { viaje: VIAJES, modelo: Object.keys(D.modelos), falla: D.fallas, ...OPCIONES };
  const guardado = recordar(CLAVE, null) || {};
  const est = { ...I };
  for (const a of ATTRS) if (VALIDOS[a].includes(guardado[a])) est[a] = guardado[a];
  const metas = new Set(recordar(`${CLAVE}-metas`, []).filter((k) => D.metas.includes(k)));
  let escena = null, activo = false, vistaPuesta = null, raf = 0, sinGds = false, ultimo = null;

  // ---------------------------------------------------------------- los controles
  const elegir = (attr, v) => {
    if (!VALIDOS[attr] || !VALIDOS[attr].includes(v)) return;
    est[attr] = v;
    guardar(CLAVE, est);
    pintar(true);
  };
  for (const a of ATTRS) $$(`[data-k-${a}]`).forEach((b) => { b.disabled = false; b.addEventListener('click', () => elegir(a, b.getAttribute(`data-k-${a}`))); });
  $$('[data-k-apuesta-o]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => {
    $$('[data-k-apuesta-o]').forEach((x) => { x.setAttribute('aria-pressed', String(x === b)); x.classList.toggle('is-correcta', Number(x.dataset.kApuestaO) === D.apuesta.respuesta); });
    $('[data-k-apuesta-r]').hidden = false;
  }); });

  // ---------------------------------------------------------------- pintar
  const frase = $('[data-k-frase]'), nota = $('[data-k-nota]'), estado = $('[data-k-estado]'), pant = $('[data-k-pantalla]'), lista = $('[data-k-tramos]');
  const barra = $('[data-k-barra-c]');
  const lect = (k, v, cl, n, l) => {
    const el = $(`[data-k-lect="${k}"]`); if (!el) return;
    el.className = `lectura lectura--${cl}`; $('[data-valor]', el).innerHTML = v; $('[data-nota]', el).innerHTML = n ?? '';
    if (l !== undefined) $('[data-k-l]', el).textContent = l;
  };
  function pintarTramos(r) {
    const max = Math.max(...r.tramos.map((x) => x.gbs || 0));
    lista.innerHTML = r.tramos.map((x) => `<li class="caminos__tramo${r.ok && x.id === r.cuello ? ' is-cuello' : ''}${!r.ok && esCaido(r, x) ? ' is-caido' : ''}"><span class="caminos__tn">${N.tramos[x.id]}</span><span class="caminos__tb"><i style="width:${x.gbs ? Math.max(3, (100 * x.gbs) / max).toFixed(1) : 100}%"${x.gbs ? '' : ' class="is-cruza"'}></i></span><span class="caminos__tv">${x.gbs ? gbs(x.gbs) : N.cruza}</span></li>`).join('');
  }
  const esCaido = (r, x) => (r.porque === 'raid0' && x.id === 'u2');
  function pintar(nuevo = false) {
    for (const a of ATTRS) $$(`[data-k-${a}]`).forEach((b) => b.setAttribute('aria-pressed', String(b.getAttribute(`data-k-${a}`) === String(est[a]))));
    $$('[data-k-sec]').forEach((s) => { s.hidden = !s.dataset.kSec.split(' ').includes(est.viaje); });
    const r = viaje(D, est);
    ultimo = r;
    const v = est.viaje;
    // las lecturas
    lect('tiempo', r.ok ? seg(r.s) : TX.estados.no, r.ok ? 'verde' : 'rojo', r.ok ? TX.l_m.tiempo : '');
    lect('cuello', r.ok ? N.tramos[r.cuello] : '—', r.ok ? 'ambar' : 'neutro', r.ok ? llenar(TX.l_m.cuello, { gbs: gbs(r.cuello_gbs) }) : '');
    const mueveNota = v === 'juntar' ? llenar(TX.l_m.mueve.juntar, { n: num(r.veces), msg: `${num(r.msg / 1e6)} MB` }) : v === 'hablar' ? llenar(TX.l_m.mueve.hablar, { gb: gb(r.por_gpu) }) : v === 'guardar' ? TX.l_m.mueve[`guardar_${est.que}`] : TX.l_m.mueve.cargar;
    lect('mueve', gb(r.bytes), 'neutro', mueveNota);
    const X = TX.l_m.extra;
    if (v === 'juntar') lect('extra', gb(r.por_gpu), r.ok && est.enlace === 'pcie' ? 'ambar' : 'verde', X.juntar, N.l_extra.juntar);
    else if (v === 'hablar') lect('extra', llenar(TX.de8, { n: num(r.gdr) }), r.gdr < D.gpus ? 'ambar' : 'verde', X.hablar, N.l_extra.hablar);
    else lect('extra', r.ram_bytes ? gb(r.ram_bytes) : TX.nada, r.ram_bytes && !(v === 'cargar' && est.origen === 'ram') ? 'ambar' : 'verde', v === 'cargar' && est.origen === 'ram' ? X.ram : r.gds ? X.gds : X.sin_gds, N.l_extra[v]);
    pintarTramos(r);
    // la frase y la nota
    frase.innerHTML = r.ok ? negritas(llenar(TX.frase.ok, { s: seg(r.s), gb: gb(v === 'juntar' ? r.por_gpu : r.bytes), tramo: N.tramos[r.cuello], gbs: gbs(r.cuello_gbs) })) : negritas(llenar(TX.porque[r.porque], { gb: gb(r.bytes) }));
    frase.className = `correr__cabe ${r.ok ? 'is-bien' : 'is-mal'}`;
    const notas = [];
    if (r.ok) {
      const NT = TX.notas;
      if (v === 'cargar') notas.push(est.origen === 'red' ? (est.falla === 'bf3' ? NT.cargar_red_bf3 : NT.cargar_red) : est.origen === 'ram' ? NT.cargar_ram : NT.cargar_u2);
      if (v === 'juntar') notas.push(llenar(est.enlace === 'pcie' ? NT.juntar_pcie : NT.juntar_nvlink, { x: num(viaje(D, { ...est, enlace: 'pcie' }).s / viaje(D, { ...est, enlace: 'nvlink' }).s) }));
      if (v === 'hablar') notas.push(est.tarjetas === 'cpu1' ? NT.hablar_cpu1 : NT.hablar_propia);
      if (v === 'guardar') { notas.push(est.destino === 'red' ? NT.guardar_red : NT.guardar_u2); if (est.que === 'adam') notas.push(NT.guardar_adam); }
      if ((v === 'cargar' || v === 'guardar') && !r.gds && !(v === 'cargar' && est.origen === 'ram')) notas.push(NT.sin_gds);
    }
    nota.innerHTML = negritas(notas.filter(Boolean).join(' '));
    // la consola
    const P = TX.pantalla;
    const linea = !r.ok ? P[r.porque] : llenar(P[v], { gb: gb(r.bytes), n: num(r.veces), desde: P.desde[est.origen], en: P.en[est.destino] });
    pant.textContent = linea;
    // la escena: el camino, lo más angosto y lo caído
    if (escena && escena.caminos) escena.caminos(activo ? { ids: r.camino, cuello: r.ok ? r.cuello_escena : [], caidos: r.caidos, hacia: HACIA[v], mueve: r.ok,
      etiqueta: r.ok ? { donde: r.cuello_escena[0], texto: llenar(TX.etq.cuello, { gbs: gbs(r.cuello_gbs) }), clase: 'is-ambar' } : r.caidos.length ? { donde: r.caidos[0], texto: TX.etq.caido, clase: 'is-rojo' } : null } : null);
    if (activo && escena && escena.vista && vistaPuesta !== VISTA[v]) { vistaPuesta = VISTA[v]; escena.vista(VISTA[v]); $$('[data-vista]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.vista === VISTA[v]))); }
    revisarMetas(r);
    if (nuevo || !raf) correrBarra(r);
  }

  // ---------------------------------------------------------------- la barra: se llena en lo que tarda el viaje
  function correrBarra(r) {
    cancelAnimationFrame(raf); raf = 0;
    const P = TX.pantalla;
    if (!r.ok) { barra.style.width = '0%'; estado.textContent = TX.estados.no; return; }
    const dur = Math.min(r.s, BARRA_MAX), x = r.s / dur;
    const acabar = () => { barra.style.width = '100%'; estado.textContent = TX.estados.listo; pant.textContent = `${pant.textContent.replace(/\s*\(.*\)$/, '')} ${llenar(P.listo, { s: seg(r.s) })}${x > 1.05 ? ` ${llenar(P.acelerado, { x: num(x) })}` : ''}`; raf = 0; };
    if (quieto || !activo || dur < 0.05) { acabar(); return; }
    const t0 = performance.now();
    estado.textContent = TX.estados.mueve;
    const tick = (ahora) => {
      const f = Math.min(1, (ahora - t0) / 1000 / dur);
      barra.style.width = `${(100 * f).toFixed(1)}%`;
      if (f >= 1) acabar(); else raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
  }

  // ---------------------------------------------------------------- las metas (opcionales)
  function revisarMetas(r) {
    const v = est.viaje;
    if (v === 'cargar' && est.origen === 'ram' && r.ok) cumplir('ram');
    if ((v === 'cargar' || v === 'guardar') && est.origen !== 'ram' && r.ok) { if (est.gds === 'no') sinGds = true; else if (sinGds) cumplir('gds'); }
    if (v === 'cargar' && est.falla === 'u2' && est.origen === 'red' && r.ok) cumplir('u2_muerto');
    if (v === 'cargar' && est.falla === 'bf3' && est.origen === 'red' && r.ok) cumplir('bf3');
    if (v === 'juntar' && est.enlace === 'pcie' && r.ok) cumplir('pcie');
    if (v === 'juntar' && est.falla === 'gpu') cumplir('xid79');
    if (v === 'hablar' && est.tarjetas === 'cpu1' && r.ok) cumplir('cpu1');
    if (v === 'guardar' && est.que === 'adam' && est.destino === 'u2' && r.ok) cumplir('adam');
  }
  function cumplir(k) {
    if (!D.metas.includes(k) || metas.has(k)) return;
    metas.add(k); guardar(`${CLAVE}-metas`, [...metas]); pintarMetas();
  }
  function pintarMetas() {
    $$('[data-k-meta]').forEach((li) => li.classList.toggle('is-hecha', metas.has(li.dataset.kMeta)));
    const n = $('[data-k-metas-n]'); if (n) n.textContent = D.contador.replace('{n}', String(metas.size)).replace('{total}', String(D.metas.length));
  }

  pintarMetas();
  pintar(true);
  const api = {
    activar: (on) => { activo = on; vistaPuesta = null; if (!on) { cancelAnimationFrame(raf); raf = 0; if (escena && escena.caminos) escena.caminos(null); } pintar(true); },
    conEscena: (t) => { escena = t; vistaPuesta = null; pintar(); },
    elegir, pintar,
    get est() { return { ...est }; }, get metas() { return [...metas]; }, get ultimo() { return ultimo; },
  };
  window.__caminos = api;          // para tools/check.mjs
  return api;
}

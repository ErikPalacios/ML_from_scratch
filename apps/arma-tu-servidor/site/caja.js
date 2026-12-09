// «Tu compu» y «La caja de memoria unificada»: el panel. Eliges la máquina, el modelo, el formato y (en tu compu)
// cuántas capas van a la GPU, la RAM, la ranura, el sistema, el contexto, -np y la fuente; la barra de memoria dice si
// cabe, la pantalla carga los pesos, lee el prompt (TTFT) y escribe a los tokens por segundo del motor. Todas las
// cuentas son de motor/caja.mjs; los números, de los hechos con fuente (ya convertidos por el build en D). La página
// trae todo escrito; esto solo lo prende. Sin la escena 3D funciona igual; con ella, le pasa las capas y la columna.
import { correr, mitad, memoria } from './motor/caja.mjs';
import { precargaCaja } from './motor/precarga.mjs';
import { pintarPrecarga } from './precarga.js';

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const num = (x, d) => x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const gb = (x) => `${num(x, x >= 10 ? 0 : 1)} GB`;
const tiempo = (s) => (s >= 90 ? `${num(s / 60, 1)} min` : `${num(s, s < 10 ? 1 : 0)} s`);
const vel = (v) => num(v, v < 10 ? 1 : 0);
const llenar = (t, o) => Object.entries(o).reduce((s, [k, v]) => s.split(`{${k}}`).join(v), t);

export function crearCorrer(D, { quieto, guardar, recordar }) {
  const TX = D.textos, U = !!D.unificada, I = D.inicial, CLAVE = `caja-${D.id}`;
  const guardado = recordar(CLAVE, null) || {};
  const est = { ...I, ...Object.fromEntries(Object.entries(guardado).filter(([k, v]) => k in I && v !== undefined)) };
  if (!D.equipos[est.equipo]) est.equipo = I.equipo;
  if (!D.modelos[est.modelo]) est.modelo = I.modelo;
  if (!D.formatos[est.formato]) est.formato = I.formato;
  if (!D.contextos.includes(est.contexto)) est.contexto = I.contexto;
  if (!U) {
    if (!D.rams[est.ram]) est.ram = I.ram;
    if (!['x16', 'x4'].includes(est.ranura)) est.ranura = I.ranura;
    if (!D.fuentes.includes(est.fuente_w)) est.fuente_w = I.fuente_w;
    est.capas = Math.max(0, Math.min(D.modelos[est.modelo].capas, Number(est.capas)));
    if (!Number.isFinite(est.capas)) est.capas = D.modelos[est.modelo].capas;
  }
  // la precarga desde la calculadora (?equipo=…&modelo=…&contexto=…&prompt=…): el contexto y el prompt van a la opción
  // más cercana, y se dice; la meta de TTFT (sin botón) colorea la lectura
  const PC = D.precarga ? precargaCaja(D, new URLSearchParams(location.search)) : null;
  if (PC && PC.aplica) { Object.assign(est, PC.est); Object.assign(D, PC.dx); guardar(CLAVE, est); }
  const metas = new Set(recordar(`${CLAVE}-metas`, []).filter((k) => D.metas.includes(k)));
  let cargado = null, timers = [], activo = false, escena = null, leido = 0, escribe = false;
  const corridas = [];                 // lo que ya corrió (para las metas que comparan dos corridas)

  // ---------------------------------------------------------------- los controles
  const elegir = (attr, valor) => {
    if (['contexto', 'np', 'fuente_w', 'prompt'].includes(attr)) est[attr] = Number(valor);
    else est[attr] = valor;
    // al cambiar de modelo, todas sus capas van a la GPU (como -ngl 99)
    if (attr === 'modelo' && !U) est.capas = D.modelos[est.modelo].capas;
    // al cambiar de tarjeta, la fuente que NVIDIA pide para ella
    if (attr === 'equipo' && !U) est.fuente_w = D.equipos[est.equipo].sistema_w;
    guardar(CLAVE, est);
    parar();
    pintar();
  };
  const ATTRS = U ? ['equipo', 'modelo', 'formato', 'contexto', 'prompt'] : ['equipo', 'modelo', 'formato', 'ram', 'ranura', 'so', 'contexto', 'np', 'fuente_w', 'prompt'];
  for (const attr of ATTRS) $$(`[data-k-${attr}]`).forEach((b) => { b.disabled = false; b.addEventListener('click', () => elegir(attr, b.getAttribute(`data-k-${attr}`))); });
  const rango = $('[data-k-capas]');
  if (rango) { rango.disabled = false; rango.addEventListener('input', () => { est.capas = Number(rango.value); guardar(CLAVE, est); parar(); pintar(); }); }
  const botonPreguntar = $('[data-k-accion="preguntar"]');
  botonPreguntar.disabled = false;
  botonPreguntar.addEventListener('click', () => preguntar());

  // ---------------------------------------------------------------- pintar lo que dice el motor
  const clave = () => `${est.equipo}|${est.modelo}|${est.formato}|${est.capas}|${est.ranura}|${est.contexto}|${est.so}`;
  function pintar() {
    const r = correr(D, est), m = r.memoria, e = D.equipos[est.equipo];
    for (const attr of ATTRS) $$(`[data-k-${attr}]`).forEach((b) => b.setAttribute('aria-pressed', String(b.getAttribute(`data-k-${attr}`) === String(est[attr]))));
    $$('[data-k-ficha]').forEach((d) => { d.hidden = d.dataset.kFicha !== est.equipo; });
    if (rango) {
      rango.max = String(m.L); rango.value = String(m.n);
      $('[data-k-capas-v]').textContent = llenar(TX.capas_v, { n: String(m.n), L: String(m.L), ram: String(m.L - m.n) });
    }
    // la barra de la memoria de la GPU (o de la caja): cada parte en proporción; lo que no cabe se pinta rojo
    const total = m.total, barra = $('[data-k-mem]');
    const partes = U ? { reservado: e.mem_gb - e.limite_gb, pesos: m.gpu.pesos, kv: m.gpu.kv, bufer: m.gpu.bufer } : { pesos: m.gpu.pesos, kv: m.gpu.kv, bufer: m.gpu.bufer };
    let usado = 0;
    for (const [k, v] of Object.entries(partes)) {
      const el = $(`.membar__${k}`, barra); if (!el) continue;
      const w = Math.max(0, Math.min(v, total - usado));
      el.style.width = `${(100 * w) / total}%`; usado += v;
    }
    barra.classList.toggle('is-llena', !m.cabeGpu);
    for (const [k, v] of Object.entries({ ...partes, libre: Math.max(0, m.limite - m.usadoGpu), derrame: m.derrame })) { const el = $(`[data-k-memv="${k}"]`); if (el) el.textContent = gb(v); }
    const lDer = $('.membar__l--derrame'); if (lDer) lDer.hidden = !(m.derrame > 0);
    if (!U) {
      const rb = $('[data-k-rambar]');
      rb.querySelector('i').style.width = `${Math.min(100, (100 * m.usadoRam) / m.ram_gb)}%`;
      $('[data-k-ramv]').textContent = llenar(TX.ram_v, { usado: gb(m.usadoRam), total: gb(m.ram_gb) });
    }
    // la frase de si cabe / arranca
    const cabe = $('[data-k-cabe]');
    const a = r.arranca;
    const frase = a.ok ? (a.derrama ? TX.derrama : TX.cabe) : TX.no_arranca[a.por];
    cabe.className = `correr__cabe ${a.ok && !a.derrama ? 'is-bien' : 'is-mal'}`;
    cabe.innerHTML = llenar(frase, { usado: gb(m.usadoGpu), total: gb(m.limite), libre: gb(Math.max(0, m.limite - m.usadoGpu)), falta: gb(m.derrame || (m.usadoGpu - m.limite)), derrame: gb(m.derrame), ram: gb(m.usadoRam), ram_total: gb(m.ram_gb) });
    // las lecturas
    const lect = (k, v, estado, nota) => { const el = $(`[data-k-lect="${k}"]`); if (!el) return; el.className = `lectura lectura--${estado}`; $('[data-valor]', el).innerHTML = v; if (nota !== undefined) $('[data-nota]', el).innerHTML = nota; };
    if (r.escribir) {
      const w = r.escribir, todo = r.todoGpu;
      lect('tok_s', `${vel(w.tok_s)} <small>tokens/s</small>`, w.tok_s >= D.umbral_tok_s ? 'verde' : 'ambar',
        `<span class="fuente fuente--${w.fuente === 'estimada' ? 'herramienta' : 'medido'}">${TX.chip[w.fuente]}</span> ${U || !todo || m.n === m.L && !m.derrame ? llenar(TX.fuente_tok[w.fuente], { ef: `${Math.round(100 * w.etaG)} %` }) : llenar(TX.contra_todo, { todo: vel(todo.tok_s), pct: String(Math.round((100 * w.tok_s) / todo.tok_s)) })}`);
    } else lect('tok_s', '—', 'neutro', TX.sin_correr);
    if (r.leer) lect('ttft', tiempo(r.leer.s), r.leer.s > D.umbral_ttft ? 'ambar' : 'verde', llenar(r.leer.tCopia > 0 ? TX.ttft_copia : TX.ttft_m, { tokens: num(est.prompt, 0), pp: num(r.leer.pp, 0), copia: tiempo(r.leer.tCopia) }));
    else lect('ttft', r.arranca.ok ? '400' : '—', r.arranca.ok ? 'ambar' : 'neutro', r.arranca.ok ? llenar(TX.http400, { lugar: num(r.lugar.porLugar, 0) }) : TX.sin_correr);
    lect('carga', tiempo(r.carga.primera), r.carga.primera > D.umbral_carga ? 'ambar' : 'verde', U ? TX.carga_u : llenar(TX.carga_m, { cache: tiempo(r.carga.cache), limita: TX.limita[r.carga.limita] }));
    if (!U) {
      const f = r.fuente;
      lect('fuente', `${num(f.tiene, 0)} W`, f.ok ? 'verde' : 'ambar', llenar(f.ok ? TX.fuente_ok : TX.fuente_poca, { pide: num(f.pide, 0) }));
    } else lect('pesos', gb(m.pesos), 'neutro');
    botonPreguntar.textContent = cargado === clave() ? TX.otra_vez : TX.preguntar;
    pintarMetas();
    pintarEscena(r);
    window.__cajaUltima = r;
    return r;
  }
  // la escena: las capas (tu compu) o la columna de memoria (la caja), sin cuentas propias
  function pintarEscena(r) {
    if (!escena || !escena.caja) return;
    const m = r.memoria;
    if (U) {
      const e = D.equipos[est.equipo];
      escena.caja({ caja: e.escena, total: e.mem_gb, reservado: e.mem_gb - e.limite_gb, pesos: m.pesos, kv: m.kv, escala_gb: D.escala_gb, leido,
        textos: { columna: llenar(TX.escena.columna, { usado: gb(e.mem_gb - e.limite_gb + m.pesos + m.kv), total: gb(e.mem_gb) }), leer: r.leer ? llenar(TX.escena.leer, { s: tiempo(r.leer.s) }) : '' } });
      return;
    }
    const porCapa = (m.gpu.pesos + m.gpu.kv) / Math.max(1, m.n);
    const derramadas = m.derrame > 0 ? Math.min(m.n, Math.ceil(m.derrame / porCapa)) : 0;
    const w = r.escribir;
    escena.caja({ gpu: est.equipo, ranura: est.ranura, L: m.L, n: m.n, derramadas, escribe: escribe && !!w, partes: w ? w.partes : { gpu: 0, ram: 0, pcie: 0 },
      textos: { gpu: llenar(derramadas ? TX.escena.gpu_derrame : TX.escena.gpu, { n: String(m.n), d: String(derramadas) }), ram: llenar(TX.escena.ram, { n: String(m.L - m.n) }), ranura: TX.escena.ranura[est.ranura].replace('{gbs}', num(D.equipos[est.equipo].pcie[est.ranura], 1)) } });
  }

  // ---------------------------------------------------------------- la pantalla: cargar, leer y escribir
  const pantalla = { estado: $('[data-k-estado]'), resp: $('[data-k-resp]'), carga: $('[data-k-carga]'), cuerpo: $('[data-k-cuerpo]') };
  function parar() { timers.forEach((t) => clearTimeout(t)); timers = []; pantalla.carga.hidden = true; pantalla.resp.classList.remove('is-escribe'); escribe = false; leido = 0; window.__cajaCorrida = null; }
  const despues = (ms, fn) => { timers.push(setTimeout(fn, ms)); };
  let adelantar = 1;
  // una espera con barra (la carga o la lectura del prompt), que se puede adelantar ×10
  function esperar(seg, textoEstado, alTerminar, alAvanzar) {
    pantalla.carga.hidden = false;
    const barra = pantalla.carga.querySelector('i');
    let hecho = quieto ? seg : 0, antes = performance.now();
    const tick = () => {
      const ahora = performance.now(); hecho = Math.min(seg, hecho + ((ahora - antes) / 1000) * adelantar); antes = ahora;
      barra.style.width = `${seg > 0 ? (100 * hecho) / seg : 100}%`;
      pantalla.estado.innerHTML = textoEstado(seg - hecho);
      if (alAvanzar) alAvanzar(seg > 0 ? hecho / seg : 1);
      if (hecho >= seg - 1e-6) { pantalla.carga.hidden = true; alTerminar(); return; }
      despues(quieto ? 0 : 100, tick);
    };
    tick();
  }
  function preguntar() {
    parar();
    adelantar = 1;
    const r = pintar();
    const ult = { r, fases: [], est: { ...est } };
    window.__cajaCorrida = ult;
    pantalla.resp.innerHTML = '';
    if (matchMedia('(max-width: 999px)').matches) pantalla.cuerpo.closest('.pantalla').scrollIntoView({ block: 'nearest', behavior: quieto ? 'auto' : 'smooth' });
    if (!r.arranca.ok) {
      pantalla.estado.textContent = TX.estado_error;
      pantalla.resp.innerHTML = llenar(TX.error[r.arranca.por], { falta: gb(r.memoria.usadoGpu - r.memoria.limite) });
      ult.fases.push('no_arranca');
      if (U && r.arranca.por === 'unificada') cumplir('no_cabe');
      return;
    }
    const seguir = () => {
      // -np reparte el contexto: el prompt que no cabe en su lugar regresa con un 400
      if (!r.lugar.cabe) {
        pantalla.estado.textContent = 'HTTP 400';
        pantalla.resp.innerHTML = llenar((est.np || 1) > 1 ? TX.error.np : TX.error.contexto, { lugar: num(r.lugar.porLugar, 0), tokens: num(est.prompt, 0), np: String(est.np), contexto: num(est.contexto, 0) });
        ult.fases.push('400');
        if (est.np > 1) cumplir('np');
        return;
      }
      ult.fases.push('lee');
      pantalla.resp.innerHTML = adelantarBoton(llenar(TX.leyendo, { tokens: num(est.prompt, 0), s: tiempo(r.leer.s) }));
      esperar(r.leer.s, (falta) => llenar(TX.estado_lee, { s: tiempo(falta) }), () => { leido = 1; pintarEscena(r); escribir(r, ult); }, (k) => { leido = k; if (U) pintarEscena(r); });
    };
    if (cargado === clave()) { seguir(); return; }
    ult.fases.push('carga');
    pantalla.resp.innerHTML = adelantarBoton(llenar(TX.cargando, { gb: gb(r.memoria.pesos), s: tiempo(r.carga.primera) }));
    esperar(r.carga.primera, (falta) => llenar(TX.estado_carga, { s: tiempo(falta) }), () => { cargado = clave(); seguir(); });
  }
  function adelantarBoton(html) {
    setTimeout(() => { const b = $('[data-k-adelantar]', pantalla.resp); if (b) b.addEventListener('click', () => { adelantar = quieto ? 1e6 : 10; }); });
    return `${html} <button type="button" class="btn btn--chico" data-k-adelantar>${TX.adelantar}</button>`;
  }
  function escribir(r, ult) {
    ult.fases.push('escribe');
    const w = r.escribir, tokens = D.respuesta, dt = 1000 / w.tok_s;
    // Q2_K: el examen del Dojo salió 0 de 12; la pantalla lo dice en vez de fingir una respuesta
    const basura = D.formatos[est.formato].basura;
    pantalla.resp.innerHTML = '';
    pantalla.resp.classList.add('is-escribe');
    escribe = true; pintarEscena(r);
    // «No truena, se arrastra»: se ve en cuanto empieza a escribir con lo derramado
    if (r.memoria.derrame > 0) cumplir('derrame');
    const t0 = performance.now();
    let k = 0;
    const tick = () => {
      const deben = Math.min(tokens.length, Math.floor((performance.now() - t0) / dt) + 1);
      if (deben > k) { pantalla.resp.textContent += tokens.slice(k, deben).join(''); k = deben; pantalla.cuerpo.scrollTop = pantalla.cuerpo.scrollHeight; }
      pantalla.estado.innerHTML = llenar(TX.estado_escribe, { n: String(k), tok_s: vel(w.tok_s) });
      if (k >= tokens.length) {
        pantalla.resp.classList.remove('is-escribe');
        escribe = false; pintarEscena(r);
        pantalla.estado.innerHTML = llenar(TX.estado_fin, { n: String(k), s: num((performance.now() - t0) / 1000, 1), ttft: tiempo(r.leer.s) });
        if (basura) pantalla.resp.insertAdjacentHTML('beforeend', `<span class="caja__basura">${TX.basura}</span>`);
        ult.fases.push('fin'); ult.tokens = k;
        corridas.push({ ...est, tok_s: w.tok_s, carga: r.carga, ttft: r.leer.s, n: r.memoria.n, L: r.memoria.L, derrame: r.memoria.derrame });
        revisarMetas(r);
        botonPreguntar.textContent = TX.otra_vez;
        return;
      }
      despues(quieto ? 0 : Math.min(dt, 120), tick);
    };
    if (quieto) { pantalla.resp.textContent = tokens.join(''); k = tokens.length; }
    tick();
  }

  // ---------------------------------------------------------------- las metas (opcionales)
  function revisarMetas(r) {
    const m = r.memoria;
    if (U) {
      if (est.modelo === D.metas_de.modelo_despacho && est.formato === I.formato) cumplir('cabe32');
      if (est.modelo === D.metas_de.modelo_despacho && est.prompt === D.prompts.largo) cumplir('tarda');
      if (D.formatos[est.formato].basura) cumplir('q2');
      return;
    }
    if (est.modelo === D.metas_de.modelo_8b && est.formato === I.formato && m.n === m.L && !m.derrame) cumplir('cabe');
    if (m.derrame > 0) cumplir('derrame');
    const md = mitad(D, est);
    if (md && m.n < m.L && !m.derrame && r.escribir.tok_s <= md.todo / 2) cumplir('mitad');
    // la ranura: la misma corrida, todo en la GPU, en x16 y en x4
    const mismas = corridas.filter((c) => c.equipo === est.equipo && c.modelo === est.modelo && c.formato === est.formato && c.n === c.L && !c.derrame);
    if (mismas.some((c) => c.ranura === 'x16') && mismas.some((c) => c.ranura === 'x4')) cumplir('x4');
    if (r.fuente && !r.fuente.ok) cumplir('fuente');
  }
  function cumplir(k) {
    if (!D.metas.includes(k) || metas.has(k)) return;
    metas.add(k); guardar(`${CLAVE}-metas`, [...metas]); pintarMetas();
  }
  function pintarMetas() {
    $$('[data-k-meta]').forEach((li) => li.classList.toggle('is-hecha', metas.has(li.dataset.kMeta)));
    const n = $('[data-k-metas-n]'); if (n) n.textContent = D.contador.replace('{n}', String(metas.size)).replace('{total}', String(D.metas.length));
  }

  // ---------------------------------------------------------------- arrancar
  pantalla.resp.innerHTML = TX.inicio;
  pantalla.estado.textContent = '';
  pintar();
  if (PC && PC.aplica) pintarPrecarga(D.precarga, PC.items, 'k');
  const api = {
    activar: (on) => { activo = on; if (!on) parar(); pintar(); },
    conEscena: (t) => { escena = t; pintar(); },
    preguntar, elegir, pintar,
    capas: (n) => { est.capas = n; parar(); pintar(); },
    get est() { return { ...est }; }, get cargado() { return cargado; }, get metas() { return [...metas]; }, get activo() { return activo; }, get precarga() { return PC; },
    memoria: () => memoria(D, est),
  };
  window.__caja = api;          // para tools/check.mjs
  return api;
}

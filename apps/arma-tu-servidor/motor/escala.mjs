// «La escala» (simulador 12): una visita, no un servidor que se compra. Tres paradas, las mismas en Node
// (tools/prueba.mjs) y en el navegador (site/visita.js):
//   - el HGX en el cuarto: un servidor de 8 B200 (los kW del DGX B200 de NVIDIA) en el cuarto del despacho. Los amperes
//     a 220 V con el factor de potencia de la lección, lo que pide la regla del 80 %, qué pasa con los dos circuitos de
//     20 A (la curva del breaker, motor/electrico.mjs), las toneladas de calor contra los minisplits y cuánto tarda el
//     cuarto en pasar de lo recomendado (la banda de motor/cuarto.mjs);
//   - el radio de la falla: las 8 GPUs repartidas en réplicas o en tensor parallel (las calculadoras de «Varias GPUs»,
//     motor/paralelo.mjs, con NVLink); si una GPU falla, se cae la copia entera en la que estaba;
//   - el rack: un NVL72 de cada generación (GB200, GB300, Vera Rubin) y el aire que haría falta para sacarle el calor
//     (lo que NVIDIA pide por kW para sus servidores con aire), contra los minisplits y el aire del cuarto.
// Ningún número propio: todo llega en D (tools/datos.mjs, datosEscala) desde hechos con fuente.
import { memoria, tiempos } from './paralelo.mjs';
import { tiempoDisparo } from './electrico.mjs';
import { tiempoA, techoLento, utilMinisplit } from './cuarto.mjs';

// ---------------------------------------------------------------- 1. el HGX en el cuarto
export function hgx(D, est = {}) {
  const P = D.hgx.w, E = D.electrico;
  const amp = P / (E.v * E.fp);
  const pide = amp / E.regla;                            // lo que tiene que aguantar el breaker: la regla del 80 % al revés
  // repartido en los dos circuitos del cuarto (A y B, de 20 A): cada uno lleva la mitad
  const porCircuito = amp / E.circuitos, veces = porCircuito / E.breaker;
  const disparo = tiempoDisparo({ curvas: E.curvas }, veces, E.curva);
  // el calor: en toneladas de refrigeración, contra lo que sacan los minisplits del cuarto (con su k de confort)
  const Q = D.cuarto;
  const toneladas = P / Q.tonelada_w;
  const aire = Q.minisplits.reduce((a, t) => a + utilMinisplit(Q, t), 0);
  const neto = P - aire;
  // cuántos minisplits como los del cuarto harían falta, y uno más (N+1)
  const util1 = utilMinisplit(Q, Q.minisplits[0]);
  const hacen_falta = Math.ceil(P / util1);
  // con el aire del cuarto prendido: cuánto tarda en pasar lo recomendado y lo que promete el chasis (la banda)
  const a27 = tiempoA(Q, neto, Q.temp.reco_max), a35 = tiempoA(Q, neto, Q.temp.chasis_max);
  // sin aire (un apagón del minisplit o del edificio)
  const s27 = tiempoA(Q, P, Q.temp.reco_max);
  return { P, amp, pide, porCircuito, veces, pct: 100 * veces, disparo, toneladas, aire, neto, hacen_falta, n_mas_1: hacen_falta + 1, a27, a35, s27, techo: techoLento(Q, neto), est };
}

// ---------------------------------------------------------------- 2. el radio de la falla
// est = { modelo, tp, caida: índice de la GPU que falla (0–7) o null, enlace: 'nvlink' | 'pcie' }
export function falla(D, est) {
  const m = D.modelos[est.modelo], g = D.b200, N = D.gpus;
  const n = est.tp, copias = N / n;
  const mem = memoria(D, m, { vram: g.vram_gb }, n);
  const arranca = !mem.divide ? 'cabezas' : mem.caben < 1 ? (mem.libre_gb < 0 ? 'no_cabe' : 'sin_kv') : null;
  const grupo = (i) => Math.floor(i / n);
  const caidas = est.caida == null ? [] : [grupo(est.caida)];
  const vivas = arranca ? 0 : copias - caidas.length;
  const enl = D.enlaces[est.enlace || 'nvlink'];
  const t = arranca ? null : tiempos(D, m, { bw: g.bw, F: g.F }, { n, b: D.b, T: D.prompt, enl });
  const tPcie = arranca || n === 1 ? null : tiempos(D, m, { bw: g.bw, F: g.F }, { n, b: D.b, T: D.prompt, enl: D.enlaces.pcie });
  return {
    n, copias, mem, arranca, vivas, caidas, grupo: Array.from({ length: N }, (_, i) => grupo(i)),
    perdidas: N - vivas * n,                          // GPUs que dejan de servir (la que falló y las de su copia)
    perdida_frac: arranca ? 1 : (copias - vivas) / copias,
    caben: arranca ? 0 : mem.caben * vivas, caben_todas: arranca ? 0 : mem.caben * copias,
    t, tPcie,
  };
}
// el reparto más chico que arranca (el radio de la falla más chico posible para ese modelo)
export function minimoTp(D, modelo) {
  for (const tp of D.repartos) if (!falla(D, { modelo, tp, caida: null }).arranca) return tp;
  return null;
}

// ---------------------------------------------------------------- 3. el rack de 120 kW (o más)
// el aire que haría falta para sacar P watts con aire: lo que NVIDIA pide por kW para sus DGX (su guía del SuperPOD),
// en m³ por segundo; equivale a que el aire salga ≈ 11 °C más caliente de lo que entra
export function aire(D, P) { return ((P / 1000) * D.aire.m3min_kw) / 60; }
export function rack(D, est) {
  const R = D.nvl72[est.gen];
  const P = R.kw * 1000;
  const caudal = aire(D, P);                                   // m³/s
  const Q = D.cuarto;
  const vol = Q.sala.largo * Q.sala.ancho * Q.sala.alto;
  const util1 = utilMinisplit(Q, Q.minisplits[0]);
  return {
    gen: est.gen, P, kw: R.kw, oficial: R.oficial, caudal, cfm: R.kw * D.aire.cfm_kw,
    renueva_s: vol / caudal,                                   // cada cuántos segundos habría que cambiar todo el aire del cuarto
    minisplits: Math.ceil(P / util1),
    toneladas: P / Q.tonelada_w,
    veces_hgx: P / D.hgx.w,
  };
}

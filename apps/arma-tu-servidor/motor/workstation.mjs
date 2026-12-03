// «La workstation» (simulador 6): la torre de dos GPUs del simulador 5, ahora sirviendo un modelo. Eliges las tarjetas
// (con turbina, con ventiladores o pasivas), cuántas (1, 2 o 3) y dónde van (separadas o pegadas), el modelo, si se
// reparte en réplicas o en tensor parallel, la ranura (el enlace entre las GPUs) y dónde se enchufa. Sin DOM: lo usan
// el build, la página (site/taller.js) y tools/prueba.mjs. Ningún número propio: todo llega en D (tools/datos.mjs,
// datosTaller) desde hechos con fuente, gpus.json y las calculadoras de «Varias GPUs» (motor/paralelo.mjs).
//   memoria y tiempos  las calculadoras de la lección (paralelo.mjs)
//   el calor           una tabla de resultados medidos o publicados, no física: por tipo de tarjeta y lugar, qué le pasa
//                      a cada una a toda carga (bien, frena, se apaga), de Puget Systems y de NVIDIA (D.calor)
//   la luz             P = lo que pide la torre con todo a fondo (como su presupuesto de energía) + lo demás del
//                      circuito; I = P ÷ (V × f_p); la regla del 80 %; la curva del breaker (motor/electrico.mjs)
import { memoria, tiempos } from './paralelo.mjs';
import { tiempoDisparo } from './electrico.mjs';

// el lugar de cada GPU: con 1, sola; con 2, separadas (ranuras 1 y 5) o pegadas (1 y 3); con 3, pegadas (1, 3 y 5)
export const lugar = (est) => (est.gpus === 1 ? 'sola' : est.gpus >= 3 ? 'pegadas' : est.posicion);

// qué le pasa a cada GPU a toda carga: [{ estado: 'bien' | 'frena' | 'apaga', frena }] (la 1 es la de arriba)
export function calor(D, est) {
  const t = D.tarjetas[est.tarjeta], fila = D.calor[t.enfriado][lugar(est)];
  // la de hasta abajo toma aire del piso del gabinete; cada una que tiene otra debajo respira lo que esa suelta
  return Array.from({ length: est.gpus }, (_, i) => {
    const x = i === est.gpus - 1 ? fila.abajo : fila.arriba;
    return { estado: x, frena: x === 'frena' ? D.frena : 1 };
  });
}

// cómo queda repartido: las copias del modelo, cuántas GPUs tiene cada una y si arranca
export function reparto(D, est) {
  const t = D.tarjetas[est.tarjeta], m = D.modelos[est.modelo];
  const n = est.modo === 'tp' ? est.gpus : 1;
  const copias = est.modo === 'tp' ? 1 : est.gpus;
  const mem = memoria(D, m, { vram: t.vram_gb }, n);
  // ¿arranca? tensor parallel necesita que n divida las cabezas; y en cada GPU tienen que caber los pesos y al menos
  // una conversación
  const arranca = !mem.divide ? { ok: false, porque: 'cabezas' } : mem.caben < 1 ? { ok: false, porque: mem.libre_gb < 0 ? 'no_cabe' : 'sin_kv' } : { ok: true };
  return { n, copias, mem, arranca };
}

// todo lo que dicen las lecturas para un estado (sin tiempo): memoria, velocidad, el prefill del prompt, el calor y la luz
export function correr(D, est) {
  const t = D.tarjetas[est.tarjeta], m = D.modelos[est.modelo];
  const R = reparto(D, est), C = calor(D, est);
  const enl = D.enlaces[est.enlace];
  // cada copia y sus GPUs: la copia c usa las GPUs [c·n … c·n + n − 1]
  const copias = Array.from({ length: R.copias }, (_, c) => {
    const gpus = Array.from({ length: R.n }, (_, k) => c * R.n + k);
    const viva = gpus.every((i) => C[i].estado !== 'apaga');
    const frena = Math.max(...gpus.map((i) => C[i].frena));
    // las conversaciones se reparten parejo entre las copias vivas (el balanceador «a la menos ocupada»)
    return { gpus, viva, frena };
  });
  const vivas = copias.filter((c) => c.viva);
  const b = vivas.length ? Math.max(1, Math.ceil(est.conversaciones / vivas.length)) : est.conversaciones;
  const tiempo = (c) => tiempos(D, m, { bw: t.bw, F: t.F }, { n: R.n, b, T: D.prompt, enl, frena: c.frena });
  for (const c of copias) c.t = R.arranca.ok && c.viva ? tiempo(c) : null;
  const ok = R.arranca.ok && vivas.length > 0;
  // lo que tarda en leer tu prompt la copia que te toca: la mejor (el balanceador la escoge) y la peor
  const ts = vivas.map((c) => c.t).filter(Boolean);
  const mejor = ts.length ? ts.reduce((a, x) => (x.prefill_s < a.prefill_s ? x : a)) : null;
  const peor = ts.length ? ts.reduce((a, x) => (x.prefill_s > a.prefill_s ? x : a)) : null;
  return {
    reparto: R, calor: C, copias, ok, b,
    caben: ok ? R.mem.caben * vivas.length : 0,
    caben_todas: R.arranca.ok ? R.mem.caben * R.copias : 0,
    mejor, peor,
    luz: luz(D, est),
  };
}

// ---------------------------------------------------------------- la luz
// lo que pide la torre con todo a fondo (su presupuesto de energía: las GPUs y el resto) y lo que carga su fuente
export function watts(D, est) {
  const t = D.tarjetas[est.tarjeta];
  const gpus = est.gpus * t.w, total = D.resto_w + gpus;
  return { gpus, resto: D.resto_w, total, fuente_pct: (100 * total) / D.fuente_w };
}
// el circuito: la torre (y el microondas, si se prende y comparten circuito); su % del breaker, la regla y cuándo se bota
export function luz(D, est) {
  const W = watts(D, est), C = D.circuitos[est.circuito];
  const micro = est.microondas && C.compartido ? D.microondas_w : 0;
  const w = W.total + micro;
  const amp = w / (D.v * D.fp);
  const veces = amp / C.breaker;
  const tiempo = tiempoDisparo({ curvas: D.curvas }, veces, C.curva);
  return {
    w, torre_w: W.total, micro_w: micro, amp, breaker: C.breaker, pct: 100 * veces, veces,
    regla: amp <= D.regla * C.breaker, limite_regla_a: D.regla * C.breaker,
    disparo: tiempo,                                  // { min, max, medio } en s; Infinity = no se bota
    fuente_pct: W.fuente_pct,
    // el veredicto: se enchufa, «llama al electricista» (rompe la regla del 80 %) o se bota
    veredicto: Number.isFinite(tiempo.medio) ? 'se_bota' : amp > D.regla * C.breaker ? 'electricista' : 'se_enchufa',
  };
}

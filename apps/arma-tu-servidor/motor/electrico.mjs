// «Enchúfalo» (simulador 5): el servidor de rack enchufado a la pared, a dos circuitos de 127 V o a dos de 220 V.
// Cuánto pide el servidor (reposo, oficina o pico), cuántos amperes pasan por cada circuito, cuánto carga cada fuente,
// si se rompe la regla del 80 % y cuándo se bota cada breaker según la curva de su fabricante. Sin DOM: lo usan el
// build, la página (site/enchufar.js) y tools/prueba.mjs. No trae ninguna cifra propia: todo sale de los hechos con
// fuente de content/equipos/enchufalo.json, que el build ya convirtió en números (D = datosEnchufar()).
//   la carga      P = Σ GPUs × TDP × f_gpu + resto × f_resto          (f: la fracción de la lección «El cuarto»)
//   la corriente  I = P ÷ (V × f_p)                                     (la fórmula de la lección)
//   la regla      carga continua ≤ 80 % del breaker                      (NOM-001-SEDE-2012, 210-19 y 210-20: 125 %)
//   el breaker    se bota después del tiempo que da su curva para esa corriente (una banda: mínimo y máximo)
//   las fuentes   1+1: con las dos vivas cada una carga la mitad; con una, todo. Si le piden más de lo que da a ese
//                 voltaje, se apaga para protegerse, y con ella el servidor.
// Simplificaciones, dichas en la página: la curva de un breaker es para una corriente fija, a 40 °C y en frío; aquí, si
// la corriente cambia, se suma la fracción del tiempo que ya pasó (regla de Miner) y, si baja de su corriente nominal,
// el conteo vuelve a cero (el fabricante no publica cuánto tarda en enfriarse). El tiempo que usa el simulador es el
// medio de la banda (la media geométrica del mínimo y el máximo); donde la curva no promete botarse, no se bota. La
// página muestra la banda completa.

// ---------------------------------------------------------------- la carga del servidor
export function cargaServidor(D, { gpus, carga }) {
  const g = D.gpus[gpus], f = D.cargas[carga];
  const wGpus = g.n * g.w * f.gpu, wResto = D.resto_w * f.resto;
  return { gpus: wGpus, resto: wResto, total: wGpus + wResto };
}

// la corriente de un aparato de P watts a V volts con el factor de potencia de la lección
export const amperes = (D, P, V) => P / (V * D.fp);

// ---------------------------------------------------------------- la curva del breaker
// D.curvas[id] = { puntos: [{ veces, min_s, max_s }], instantaneo: [desde, hasta] }: leídos de la gráfica del fabricante
// (múltiplos de su corriente nominal), ordenados. max_s = Infinity: «puede no botarse» (la orilla de arriba de la banda
// se vuelve vertical). Entre puntos se interpola en escala log-log, como se dibuja la gráfica. A 1 vez o menos, nunca.
// Desde el principio de la banda magnética se bota «al instante» (menos de un ciclo).
const lerpLog = (x, x0, x1, y0, y1) => Math.exp(Math.log(y0) + ((Math.log(x) - Math.log(x0)) * (Math.log(y1) - Math.log(y0))) / (Math.log(x1) - Math.log(x0)));
// (en JSON no hay Infinity: un máximo null es «puede no botarse»)
const inf = (x) => (x == null ? Infinity : x);
const entre = (x, a, b, k) => (Number.isFinite(inf(a[k])) && Number.isFinite(inf(b[k])) ? lerpLog(x, a.veces, b.veces, a[k], b[k]) : Infinity);
export function tiempoDisparo(D, veces, curva) {
  const C = D.curvas[curva];
  if (!C) throw new Error(`no hay curva «${curva}»`);
  const P = C.puntos;
  if (!(veces > 1)) return { min: Infinity, max: Infinity, medio: Infinity };
  if (veces >= C.instantaneo[1]) return { min: 0, max: 0, medio: 0, instantaneo: true };
  if (veces >= C.instantaneo[0]) return { min: 0, max: inf(P[P.length - 1].max_s), medio: 0, instantaneo: true };
  let min, max;
  if (veces <= P[0].veces) { min = P[0].min_s; max = Infinity; }
  else if (veces >= P[P.length - 1].veces) { const u = P[P.length - 1]; min = u.min_s; max = inf(u.max_s); }
  else {
    const k = P.findIndex((p) => p.veces >= veces), a = P[k - 1], b = P[k];
    min = entre(veces, a, b, 'min_s'); max = entre(veces, a, b, 'max_s');
  }
  // el simulador usa el medio de la banda (media geométrica); si la curva no promete que se bote, no se bota
  return { min, max, medio: Number.isFinite(max) ? Math.sqrt(min * max) : Infinity };
}

// ---------------------------------------------------------------- cómo queda conectado
// D.instalaciones[id] = { v: volts, circuitos: [{ id, breaker, otros }], fuentes: [circuito de la fuente 1, de la 2] }
export function conectar(D, estado) {
  const I = D.instalaciones[estado.instalacion];
  const P = cargaServidor(D, estado).total;
  const caidos = estado.caidos || {};
  const vivos = I.circuitos.filter((c) => !caidos[c.id]).map((c) => c.id);
  // las fuentes con corriente; cada una carga su parte, y si le toca más de lo que da, el servidor se apaga
  const conLuz = I.fuentes.map((c) => vivos.includes(c));
  const n = conLuz.filter(Boolean).length;
  const cap = D.fuente_w[I.v];
  const porFuente = n ? P / n : 0;
  const prendido = n > 0 && porFuente <= cap && !estado.apagado;
  const fuentes = I.fuentes.map((c, i) => ({ circuito: c, luz: conLuz[i], w: prendido && conLuz[i] ? porFuente : 0, cap, pct: prendido && conLuz[i] ? (100 * porFuente) / cap : 0, pide: conLuz[i] && n ? (100 * porFuente) / cap : 0 }));
  const circuitos = I.circuitos.map((c) => {
    const vivo = vivos.includes(c.id);
    const wServidor = prendido ? fuentes.filter((f) => f.circuito === c.id).reduce((a, f) => a + f.w, 0) : 0;
    const w = vivo ? wServidor + (c.otros ? D.otros_w : 0) : 0;
    const amp = amperes(D, w, I.v);
    return { id: c.id, breaker: c.breaker, curva: c.curva, vivo, w, wServidor, otros: c.otros ? D.otros_w : 0, amp, pct: (100 * amp) / c.breaker, regla: amp <= D.regla * c.breaker, veces: amp / c.breaker };
  });
  return { v: I.v, P, prendido, fuentes, circuitos, cap, porFuente, n };
}

// ---------------------------------------------------------------- con el tiempo
// e = { t, calor: { [circuito]: fracción 0–1 hacia el disparo }, caidos, apagado, eventos: [] }
export function nuevoBanco(estado) {
  return { ...estado, t: 0, calor: {}, caidos: { ...(estado.caidos || {}) }, botados: {}, apagado: false, porque: null, eventos: [] };
}
export function paso(D, e, dt) {
  const t1 = e.t + dt;
  let r = conectar(D, e);
  // los breakers que se botan dentro de este paso: el primero en llegar manda (luego todo se vuelve a calcular)
  let quedan = dt;
  for (let vueltas = 0; vueltas < 6 && quedan > 0; vueltas++) {
    let primero = null;
    for (const c of r.circuitos) {
      if (!c.vivo) continue;
      if (!(c.veces > 1)) { e.calor[c.id] = 0; continue; }
      const td = tiempoDisparo(D, c.veces, c.curva).medio, h = e.calor[c.id] || 0;
      if (!Number.isFinite(td)) continue;
      const falta = (1 - h) * td;
      if (falta <= quedan && (!primero || falta < primero.falta)) primero = { c, falta, td };
    }
    const avance = primero ? primero.falta : quedan;
    for (const c of r.circuitos) if (c.vivo && c.veces > 1) e.calor[c.id] = Math.min(1, (e.calor[c.id] || 0) + avance / tiempoDisparo(D, c.veces, c.curva).medio);
    quedan -= avance;
    if (!primero) break;
    const tEv = t1 - quedan;
    e.caidos[primero.c.id] = true; e.botados[primero.c.id] = true; e.calor[primero.c.id] = 0;
    e.eventos.push({ t: tEv, tipo: 'botado', circuito: primero.c.id, pct: primero.c.pct });
    const antes = r.prendido;
    r = conectar(D, e);
    if (antes && !r.prendido) { e.apagado = true; e.porque = r.n ? 'fuente' : 'sin_luz'; e.eventos.push({ t: tEv, tipo: 'apagado', porque: e.porque, pide: r.fuentes.find((f) => f.luz)?.pide || 0 }); }
  }
  e.t = t1;
  return r;
}
// tumbar o regresar un circuito a mano (el botón «Se cae el circuito A», o subir el breaker otra vez)
export function tumbar(D, e, circuito, caido = true) {
  const antes = conectar(D, e);
  e.caidos[circuito] = caido; if (!caido) { e.botados[circuito] = false; e.calor[circuito] = 0; }
  e.eventos.push({ t: e.t, tipo: caido ? 'tumbado' : 'regresa', circuito });
  const r = conectar(D, e);
  if (antes.prendido && !r.prendido) { e.apagado = true; e.porque = r.n ? 'fuente' : 'sin_luz'; e.eventos.push({ t: e.t, tipo: 'apagado', porque: e.porque, pide: r.fuentes.find((f) => f.luz)?.pide || 0 }); }
  return r;
}
// volver a prenderlo (con los breakers como estén): si no alcanza, no prende
export function prender(D, e) {
  e.apagado = false; e.porque = null;
  const r = conectar(D, e);
  if (!r.prendido) { e.apagado = true; e.porque = r.n ? 'fuente' : 'sin_luz'; }
  e.eventos.push({ t: e.t, tipo: r.prendido ? 'prendido' : 'no_prende', porque: e.porque });
  return r;
}

// ¿aguanta si se cae un circuito? (para la tabla sin JavaScript y las pruebas)
export function aguantaSinUno(D, estado) {
  const I = D.instalaciones[estado.instalacion];
  if (I.circuitos.length < 2) return null;
  return I.circuitos.every((c) => conectar(D, { ...estado, caidos: { [c.id]: true } }).prendido);
}

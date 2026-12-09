// «El modelo gigante» (simulador 16, docs/plan-corre-tu-modelo.md, sección 7 y fase 5): un modelo de los grandes en una
// caja de 8 GPUs (el DGX B200 o el DGX B300). Sin DOM y sin node:: lo usan el panel (site/gigante.js), el build (el
// estado inicial y la tabla que se lee sin JavaScript) y tools/prueba.mjs.
//
// Ninguna cuenta nueva: la caja es la configuración «un servidor» de la calculadora («Corre tu modelo»), con la misma
// carga (cargaModelo de motor/dimensionar.mjs) y la misma copia (evaluarCopia de motor/modelo.mjs, con las specs de
// content/calculadora/calc/). Así el simulador da los mismos números que la calculadora: la prueba lo fija.
// Lo propio de aquí es repartir lo que ya da la cuenta para pintarlo:
//   - parada 1, «Una caja»: la memoria de cada GPU (los pesos, el programa, el KV de cada conversación y el margen);
//     cuántas conversaciones caben y cuáles se quedan esperando;
//   - parada 2, «Los expertos»: qué parte de los expertos despiertan b conversaciones en el mismo paso (moe-leido), lo
//     que se lee por token y la banda de la velocidad, con la medición pública al lado cuando existe.
import * as MO from './modelo.mjs';
import { completar, cargaModelo } from './dimensionar.mjs';

export const EQUIPOS = ['dgx_b200', 'dgx_b300'];
export const FORMATOS = ['nativo', 'bf16', 'fp8', 'int4'];
// los contextos del control (tokens) y las conversaciones a la vez (los pasos del control; el número puede ser otro)
export const CONTEXTOS = [2048, 8192, 32768, 131072, 262144, 524288, 1048576];
export const CONVERSACIONES = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024];

// una libreta muda: cargaModelo() apunta sus cuentas; aquí no se muestran (la memoria de cálculo es de la calculadora)
const MUDA = { cta: (id, formula, vars, valor) => valor };

// el paso más cercano de una lista (para el control; el valor exacto se conserva)
export const cercano = (lista, x) => lista.reduce((a, b) => (Math.abs(Math.log(b / x)) < Math.abs(Math.log(a / x)) ? b : a));

// la caja: r son las respuestas de «Corre tu modelo» (modelo o ficha, formato, contexto, kv_bits…); equipo, el DGX;
// b, las conversaciones a la vez en toda la caja (si no se dice, las de la calculadora: una)
export function caja(T, r, { equipo = 'dgx_b200', b = 1 } = {}) {
  if (!EQUIPOS.includes(equipo)) throw new Error(`equipo «${equipo}» no es una caja de 8 GPUs`);
  const TM = T.tu_modelo;
  const R = completar(T, { ...r, tarea: 'modelo' });
  const k = cargaModelo(T, R, { ...r, tarea: 'modelo' }, MUDA);
  const mm = k.mm, p = k.peso, eq = MO.equipoDe(T, equipo), f = mm.ficha;
  const rec = MO.recetaMin(TM, mm, eq.gpu);
  const pre = mm.en_calculadora ? T.modelos[mm.id].sizing : null;
  const margen = TM.calc['sizing-modelo'].entradas.find((e) => e.id === 'f').valor;
  const prog = R.programa_gb;
  // la copia, como la calculadora (configGrande con un servidor): parte del mínimo de la receta, si hay
  const cp = MO.evaluarCopia(T, mm, p, eq, { k, servidores: 1, reparto: 'tp', bkv: k.bkv, prog, pre, n0: rec ? Math.min(rec.gpus, eq.gpus) : 1 });
  const s = cp.s;
  const cabe = s.cabe === 1 && s.n <= eq.gpus;
  const n = cabe ? s.n : eq.gpus;                 // sin lugar: el modelo repartido en toda la caja, para ver cuánto falta
  const copias = cabe ? Math.floor(eq.gpus / n) : 1;
  const kvGb = cp.kv.bytes / 1e9;
  const utilGpu = (1 - margen) * eq.M;            // lo que se usa de cada GPU (el resto es el margen que se deja libre)
  // lo que ocupa cada GPU de la copia
  const pesosGpu = p.gb / n, progGpu = prog / n, kvGpu = kvGb / n;
  const libreGpu = utilGpu - pesosGpu - progGpu;
  const bmem = cabe ? s.bmem : Math.max(0, Math.floor((libreGpu * n) / kvGb));
  const caben = bmem * copias;
  // las conversaciones se reparten entre las copias; las que no caben en la memoria esperan su turno
  const bTot = Math.max(1, Math.round(b));
  const porCopia = Array.from({ length: copias }, (_, i) => Math.floor(bTot / copias) + (i < bTot % copias ? 1 : 0));
  const dentro = porCopia.map((x) => Math.min(x, bmem));
  const esperan = porCopia.reduce((a, x, i) => a + x - dentro[i], 0);
  const gpus = Array.from({ length: eq.gpus }, (_, g) => {
    const c = Math.floor(g / n);
    if (c >= copias) return { copia: null, pesos: 0, prog: 0, kv: 0, util: utilGpu, total: eq.M };
    return { copia: c, pesos: pesosGpu, prog: progGpu, kv: dentro[c] * kvGpu, util: utilGpu, total: eq.M };
  });
  // la velocidad con las conversaciones que de verdad escriben en cada copia (la más cargada)
  const bop = Math.max(1, Math.min(Math.max(...dentro), bmem || 1));
  const banda = cabe && bmem >= 1 ? cp.banda(bop) : null;
  const med = banda ? MO.medicionPara(TM, mm, equipo, bop) : null;
  // los expertos (parada 2): con b conversaciones en el mismo paso, la parte de los expertos que se despierta
  const moe = f.moe ? (() => {
    const x = MO.leidoDe(TM, mm, p.gb, bop), x1 = MO.leidoDe(TM, mm, p.gb, 1);
    return { expertos: f.moe.expertos, por_token: f.moe.por_token, compartidos: f.moe.compartidos || 0, capas: MO.capasMoe(f), frac: x.frac, frac1: x1.frac,
      encendidos: f.moe.expertos * x.frac, leido_gb: x.Wd, leido1_gb: x1.Wd, fijo_gb: x.Wf, expertos_gb: x.Wx };
  })() : null;
  // lo que falla, en el orden en que se dice
  const fallas = [];
  const max = k.ctx_max;
  if (max && k.contexto > max) fallas.push({ id: 'contexto', valor: k.contexto, max });
  if (rec && rec.gpus > eq.gpus) fallas.push({ id: 'receta', minimo: rec.gpus, gpus: eq.gpus, motor: rec.motor, url: rec.url, fecha: rec.fecha });
  if (!cabe || bmem < 1) fallas.push({ id: libreGpu <= 0 ? 'pesos' : 'una_conversacion', pesos_gpu: pesosGpu, util: utilGpu, kv: kvGb });
  const q = f.campos.cabezas.valor;
  if (cabe && q % n !== 0) fallas.push({ id: 'cabezas', q, n });
  if (!fallas.length && esperan > 0) fallas.push({ id: 'esperan', esperan, caben });
  if (banda && banda.esperado < k.v) fallas.push({ id: 'lenta', v: banda.esperado, meta: k.v });
  return {
    modelo: { id: mm.id, nombre: mm.nombre, propio: mm.propio, P: f.P, A: f.A, moe: !!f.moe, q, ctx_max: max, en_calculadora: mm.en_calculadora },
    pesos: { id: p.id, bits: p.bits, gb: p.gb, publicado: !!p.publicado, url: p.url || null },
    equipo: { id: eq.id, nombre: eq.nombre, gpu: eq.gpu, gpus: eq.gpus, M: eq.M, B: eq.B },
    receta: rec ? { gpus: rec.gpus, motor: rec.motor, url: rec.url, fecha: rec.fecha } : null,
    n, n_memoria: s.n, copias, cabe, margen, prog, util_gpu: utilGpu, pesos_gpu: pesosGpu, prog_gpu: progGpu, kv_gpu: kvGpu, libre_gpu: libreGpu,
    contexto: k.contexto, bkv: k.bkv, kv_gb: kvGb, kv_grupos: cp.kv.grupos.map((g) => ({ tipo: g.tipo, capas: g.capas, gb: g.bytes / 1e9, sin_dato: !!g.sin_dato, crece: g.crece })), kv_sin_dato: cp.kv.sin_dato,
    b: bTot, por_copia: porCopia, dentro, esperan, bmem, caben, bop, blat: s.blat, gpus,
    banda, medicion: med ? { id: med.id, tok_s: med.cruce.medida === 'ms_token' ? 1000 / med.valor : med.valor, url: med.url, fecha: med.fecha } : null,
    tok_s_sola: cabe ? 1 / (s.a0 + s.a1) : null, tpre: cabe ? s.tpre : null, v_meta: k.v,
    moe, fallas, ok: !fallas.length,
  };
}

// el sorteo de la parada 2: qué expertos de una capa despierta cada conversación (k de E, sin repetir), con una
// semilla fija para que el dibujo no brinque. Es un ejemplo: la cuenta de la página es la del valor esperado.
export function sorteo(E, k, b, semilla = 1) {
  let x = (semilla * 2654435761) >>> 0;
  const rnd = () => { x ^= x << 13; x >>>= 0; x ^= x >> 17; x ^= x << 5; x >>>= 0; return x / 4294967296; };
  const prendidos = new Uint8Array(E);
  for (let c = 0; c < Math.min(b, 4096); c++) {
    const elegidos = new Set();
    while (elegidos.size < Math.min(k, E)) elegidos.add(Math.floor(rnd() * E));
    for (const e of elegidos) prendidos[e] = 1;
  }
  return prendidos;
}

// de dónde viene la precarga: el equipo del resultado de la calculadora como una caja de 8 (y lo que no es una caja)
export function cajaDe(equipo) {
  if (!equipo) return null;
  if (/b300/.test(equipo)) return 'dgx_b300';
  if (/b200|gb200/.test(equipo)) return 'dgx_b200';
  return null;
}

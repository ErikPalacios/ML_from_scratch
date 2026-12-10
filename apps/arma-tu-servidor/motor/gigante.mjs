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
import { cargaS } from './guia.mjs';
export { equipoDe } from './modelo.mjs';

export const EQUIPOS = ['dgx_b200', 'dgx_b300'];
// la misma caja, varias unidas por InfiniBand (parada 3): gigantes.json → equipos
export const VARIOS = { dgx_b200: 'varios_b200', dgx_b300: 'varios_b300' };
export const REPARTOS = ['tp_pp', 'ep', 'tp'];
export const SERVIDORES = [2, 4, 8];
export const PARADAS = ['caja', 'expertos', 'dos', 'cae', 'rack'];
export const FORMATOS = ['nativo', 'bf16', 'fp8', 'int4'];
// los contextos del control (tokens) y las conversaciones a la vez (los pasos del control; el número puede ser otro)
export const CONTEXTOS = [2048, 8192, 32768, 131072, 262144, 524288, 1048576];
export const CONVERSACIONES = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024];

// una libreta muda: cargaModelo() apunta sus cuentas; aquí no se muestran (la memoria de cálculo es de la calculadora)
const MUDA = { cta: (id, formula, vars, valor) => valor };

// el paso más cercano de una lista (para el control; el valor exacto se conserva)
export const cercano = (lista, x) => lista.reduce((a, b) => (Math.abs(Math.log(b / x)) < Math.abs(Math.log(a / x)) ? b : a));

// el montaje general (todas las paradas): r son las respuestas de «Corre tu modelo» (modelo o ficha, formato, contexto,
// kv_bits…); equipo, uno de gigantes.json (un DGX, «varios» DGX unidos por InfiniBand o un rack NVL72); servidores, los de
// UNA copia (con más de uno, la copia cruza la red con su reparto); nodos, las cajas en total (copias = nodos ÷ servidores;
// en un rack, las copias que quepan en sus 72 GPUs); b, las conversaciones a la vez en todo el montaje.
// Es configGrande de motor/dimensionar.mjs con las mismas reglas (el mínimo de la receta, las cabezas, el reparto que
// soporta tu motor), sin cuentas nuevas: lo propio es repartir lo que da la cuenta, GPU por GPU, para pintarlo.
function montar(T, r, { equipo, servidores = 1, nodos = servidores, reparto: rep = 'tp', b = 1 }) {
  const TM = T.tu_modelo;
  const R = completar(T, { ...r, tarea: 'modelo' });
  const k = cargaModelo(T, R, { ...r, tarea: 'modelo' }, MUDA);
  const mm = k.mm, p = k.peso, eq = MO.equipoDe(T, equipo), f = mm.ficha;
  const reparto = rep === 'auto' ? (f.moe ? 'ep' : 'tp') : rep;     // el rack: como la calculadora
  const rack = eq.gpus > 8, nG = eq.gpus * servidores, total = rack ? eq.gpus : eq.gpus * nodos;
  const rec = MO.recetaMin(TM, mm, eq.gpu);
  const pre = mm.en_calculadora ? T.modelos[mm.id].sizing : null;
  const margen = TM.calc['sizing-modelo'].entradas.find((e) => e.id === 'f').valor;
  const prog = R.programa_gb;
  // la copia, como la calculadora: en un servidor (o el rack) parte del mínimo de la receta; entre servidores, de todas
  // las GPUs de la copia
  // (EP sin expertos no existe: se pinta como pipeline y la falla «reparto» lo dice)
  const cp = MO.evaluarCopia(T, mm, p, eq, { k, servidores, reparto: reparto === 'ep' && !f.moe ? 'tp_pp' : reparto, bkv: k.bkv, prog, pre, n0: servidores > 1 ? nG : rec ? Math.min(rec.gpus, nG) : 1 });
  const s = cp.s;
  const cabe = s.cabe === 1 && s.n <= nG;
  const n = cabe ? s.n : nG;                      // sin lugar: el modelo repartido en toda la copia, para ver cuánto falta
  const copias = cabe ? (servidores > 1 ? Math.max(1, Math.floor(nodos / servidores)) : Math.floor(total / n)) : 1;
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
  const gpus = Array.from({ length: total }, (_, g) => {
    const c = Math.floor(g / n);
    if (c >= copias) return { copia: null, pesos: 0, prog: 0, kv: 0, util: utilGpu, total: eq.M };
    return { copia: c, pesos: pesosGpu, prog: progGpu, kv: dentro[c] * kvGpu, util: utilGpu, total: eq.M };
  });
  // la velocidad con las conversaciones que de verdad escriben en cada copia (la más cargada)
  const bop = Math.max(1, Math.min(Math.max(...dentro), bmem || 1));
  const banda = cabe && bmem >= 1 ? cp.banda(bop) : null;
  const med = banda && servidores === 1 && !rack ? MO.medicionPara(TM, mm, equipo, bop) : null;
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
  // entre servidores, el reparto lo tiene que soportar tu motor (gigantes.json → motores); EP, solo con expertos
  if (servidores > 1 && !MO.repartosDe(TM, R.motor, !!f.moe).includes(reparto)) fallas.push({ id: 'reparto', reparto, motor: R.motor, moe: !!f.moe });
  if (rec && rec.gpus > nG) fallas.push({ id: 'receta', minimo: rec.gpus, gpus: nG, motor: rec.motor, url: rec.url, fecha: rec.fecha });
  if (!cabe || bmem < 1) fallas.push({ id: libreGpu <= 0 ? 'pesos' : 'una_conversacion', pesos_gpu: pesosGpu, util: utilGpu, kv: kvGb });
  // tensor parallel: las GPUs que parten cada capa tienen que dividir las cabezas (con pipeline o expert parallel, las 8
  // de cada servidor), como configGrande
  const q = f.campos.cabezas.valor, tpN = reparto === 'tp' ? n : Math.min(8, n);
  if (cabe && q % tpN !== 0) fallas.push({ id: 'cabezas', q, n: tpN });
  if (!fallas.length && esperan > 0) fallas.push({ id: 'esperan', esperan, caben });
  if (banda && banda.esperado < k.v) fallas.push({ id: 'lenta', v: banda.esperado, meta: k.v });
  return {
    modelo: { id: mm.id, nombre: mm.nombre, propio: mm.propio, P: f.P, A: f.A, moe: !!f.moe, q, ctx_max: max, en_calculadora: mm.en_calculadora, h: f.campos.ancho.valor, L: f.campos.capas.valor },
    pesos: { id: p.id, bits: p.bits, gb: p.gb, publicado: !!p.publicado, url: p.url || null },
    equipo: { id: eq.id, nombre: eq.nombre, gpu: eq.gpu, gpus: eq.gpus, M: eq.M, B: eq.B, kw: eq.kw, red_gbs: eq.red_gbs, enfriamiento: eq.enfriamiento, precio_usd: eq.precio_usd },
    receta: rec ? { gpus: rec.gpus, motor: rec.motor, url: rec.url, fecha: rec.fecha } : null,
    servidores, nodos: rack ? 1 : nodos, reparto, rack, motor: R.motor,
    n, n_memoria: s.n, copias, cabe, margen, prog, util_gpu: utilGpu, pesos_gpu: pesosGpu, prog_gpu: progGpu, kv_gpu: kvGpu, libre_gpu: libreGpu,
    contexto: k.contexto, bkv: k.bkv, kv_gb: kvGb, kv_grupos: cp.kv.grupos.map((g) => ({ tipo: g.tipo, capas: g.capas, gb: g.bytes / 1e9, sin_dato: !!g.sin_dato, crece: g.crece })), kv_sin_dato: cp.kv.sin_dato,
    b: bTot, por_copia: porCopia, dentro, esperan, bmem, caben, bop, blat: s.blat, gpus,
    banda, medicion: med ? { id: med.id, tok_s: med.cruce.medida === 'ms_token' ? 1000 / med.valor : med.valor, url: med.url, fecha: med.fecha } : null,
    tok_s_sola: cabe ? 1 / (s.a0 + s.a1) : null, tpre: cabe ? s.tpre : null, v_meta: k.v,
    cable: cp.cable, kw: eq.kw ? eq.kw * (rack ? 1 : nodos) : null,
    moe, fallas, ok: !fallas.length,
  };
}

// parada 1 y 2, «Una caja» y «Los expertos»: un DGX de 8 GPUs (la configuración «un servidor» de la calculadora);
// b, las conversaciones a la vez en toda la caja (si no se dice, las de la calculadora: una)
export function caja(T, r, { equipo = 'dgx_b200', b = 1 } = {}) {
  if (!EQUIPOS.includes(equipo)) throw new Error(`equipo «${equipo}» no es una caja de 8 GPUs`);
  return montar(T, r, { equipo, b });
}

// parada 3, «Dos cajas»: UNA copia del modelo repartida en varios DGX (2 por omisión) unidos por InfiniBand, con el
// reparto entre ellos (pipeline, expert o tensor parallel): la configuración «varios racks» de la calculadora con un
// servidor por copia de más. Lo que cruza la fibra en cada token es m.cable (las specs pp y ep, o la de comunicación
// de IA Privada para TP): t0 es la latencia fija (las veces que se cruza × α) y tb lo que tarda cada conversación por el
// ancho de la red. Al lado, la misma carga en una sola caja: dos servidores dan memoria, no velocidad.
export function dosCajas(T, r, { caja: c = 'dgx_b200', servidores = 2, reparto = 'tp_pp', b = 1 } = {}) {
  if (!EQUIPOS.includes(c)) throw new Error(`equipo «${c}» no es una caja de 8 GPUs`);
  if (!(servidores >= 2 && servidores <= 8)) throw new Error(`servidores «${servidores}»: de 2 a 8`);
  const x = montar(T, r, { equipo: VARIOS[c], servidores, reparto, b });
  const una = montar(T, r, { equipo: c, b });
  const h = x.modelo.h, L = x.modelo.L, nG = x.equipo.gpus * servidores;
  // las veces que el token cruza la fibra en cada paso, y lo que cruza por conversación en cada vez (bytes)
  const veces = reparto === 'tp_pp' ? servidores - 1 : reparto === 'ep' ? 2 * (x.moe ? x.moe.capas : 0) : 2 * L;
  const bytes = reparto === 'tp_pp' ? h * 2 : reparto === 'ep' ? (x.moe ? x.moe.por_token : 0) * h * 2 * (nG - 1) / nG : 2 * (nG - 1) / nG * h * 2;
  const cb = x.cable ? { ...x.cable, veces, bytes, paso: x.cable.t0 + x.bop * x.cable.tb, latencia: x.cable.t0, ancho: x.bop * x.cable.tb } : null;
  const nvl = valorDe(MO.equipoDe(T, c).fuente.nvlink_gbs);
  return { ...x, caja: c, cable: cb, una: { cabe: una.cabe && una.caben >= 1 && !una.fallas.some((f) => ['receta', 'contexto'].includes(f.id)), caben: una.caben, banda: una.banda, fallas: una.fallas.map((f) => f.id) }, nvlink_gbs: nvl };
}

// parada 4, «Se cae una»: se cae una GPU (la 3 de la primera caja, la del Xid 79 de «El DGX por dentro») y con ella su
// copia entera. montaje: 'una' (un DGX), 'dos' (una copia en dos DGX) o 'n1' (dos DGX, una copia en cada uno: N+1).
// Volver a servir es cargar los pesos otra vez (cargaS de motor/guia.mjs: el tramo más angosto de los caminos de «El
// DGX por dentro», los del DGX B200: el B300 no tiene esos números con fuente). N+1 cuesta otra copia entera: las cajas
// de una copia más, con su luz y su precio (el de la calculadora; el B300 no tiene precio público).
export const MONTAJES = ['una', 'dos', 'n1'];
export function seCae(T, r, { montaje = 'una', caja: c = 'dgx_b200', reparto = 'tp_pp', b = 1, gpu = 3 } = {}) {
  if (!MONTAJES.includes(montaje)) throw new Error(`montaje «${montaje}» no existe`);
  const x = montaje === 'dos' ? dosCajas(T, r, { caja: c, servidores: 2, reparto, b })
    : montar(T, r, { equipo: c, nodos: montaje === 'n1' ? 2 : 1, b });
  const g = Math.min(gpu, x.gpus.length - 1), cop = x.gpus[g].copia;
  const arranca = x.cabe && x.caben >= 1 && !x.fallas.some((f) => ['receta', 'contexto', 'reparto', 'cabezas'].includes(f.id));
  const cae = arranca && cop !== null ? cop : null;
  const quedan = cae === null ? x.copias : x.copias - 1;
  const gpus = x.gpus.map((y) => ({ ...y, caida: cae !== null && y.copia === cae }));
  // volver: cada caja de la copia carga su parte de los pesos, al mismo tiempo
  const parte = x.pesos.gb / x.servidores;
  const u2 = cargaS(T, parte, 'u2'), red = cargaS(T, parte, 'red');
  // N+1: una copia más, con sus cajas (las de una copia)
  const eq1 = MO.equipoDe(T, c), cajasMas = montaje === 'n1' ? 0 : x.servidores;
  return {
    ...x, montaje, caja: c, gpus, gpu_caida: g, arranca,
    caida: { copia: cae, cortadas: cae === null ? 0 : x.dentro[cae], quedan, caben_despues: x.bmem * quedan, sigue: quedan >= 1, de: x.copias },
    vuelve: { parte_gb: parte, servidores: x.servidores, u2, red, caminos_b200: c !== 'dgx_b200' },
    n1: { cajas: cajasMas, kw: eq1.kw ? eq1.kw * cajasMas : null, precio_usd: eq1.precio_usd ? eq1.precio_usd * cajasMas : null, sin_precio: !eq1.precio_usd },
  };
}

// parada 5, «El rack»: un NVL72 (GB200 o GB300), 72 GPUs en un solo dominio de NVLink: no hay «entre servidores». La
// configuración del rack de la calculadora (expert parallel con un MoE, tensor parallel con un denso), las copias que
// quepan en las 72 GPUs, su luz (los kW de NVIDIA) y su NVLink (por GPU).
export const RACKS = ['gb200_nvl72', 'gb300_nvl72'];
// (un hecho horneado en las tablas es { valor, fuente, … }; uno sin dato, null)
const valorDe = (h) => (h && typeof h === 'object' ? h.valor : Number.isFinite(h) ? h : null);
export function rack(T, r, { equipo = 'gb200_nvl72', b = 1 } = {}) {
  if (!RACKS.includes(equipo)) throw new Error(`equipo «${equipo}» no es un rack NVL72`);
  const x = montar(T, r, { equipo, reparto: 'auto', b });
  const e = MO.equipoDe(T, equipo).fuente;
  return { ...x, bandejas: x.gpus.length / 4, libres: x.gpus.filter((y) => y.copia === null).length, nvlink_gbs: valorDe(e.nvlink_gbs) };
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

// la precarga desde «Corre tu modelo» (parte B): el equipo del resultado abre la parada que le toca. Un DGX, «Una caja»;
// varios DGX con una copia en s servidores, «Dos cajas» (s de 2 a 8; con más, se dice); varios DGX con una copia en
// cada uno, «Se cae una» con N+1 (dos cajas; con más, se dice); un rack NVL72, «El rack». AMD no tiene parada aquí.
export function paradaDe(equipo, { s = null, nodos = null } = {}) {
  if (!equipo) return null;
  if (EQUIPOS.includes(equipo)) return { parada: 'caja', equipo };
  if (RACKS.includes(equipo)) return { parada: 'rack', rack: equipo };
  const c = Object.keys(VARIOS).find((k) => VARIOS[k] === equipo);
  if (!c) return null;
  const sv = Number.isInteger(s) ? s : 1, nd = Number.isInteger(nodos) ? nodos : null;
  if (sv >= 2) return { parada: 'dos', equipo: c, servidores: Math.min(8, sv), redondeo: sv > 8 ? { servidores: sv } : null, copias: nd ? Math.max(1, Math.floor(nd / sv)) : null };
  return { parada: 'cae', equipo: c, montaje: 'n1', redondeo: nd && nd > 2 ? { nodos: nd } : null };
}

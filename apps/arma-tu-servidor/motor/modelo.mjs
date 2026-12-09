// «Corre tu modelo», fase 2: el motor (docs/plan-corre-tu-modelo.md, secciones 5, 6 y 9). Sin DOM y sin node:: lo usan
// motor/dimensionar.mjs (el camino «modelo»), tools/prueba.mjs y el navegador, con las tablas que hornea el build
// (T.tu_modelo: el catálogo, los gigantes y las specs de content/calculadora/calc/).
//
// Ninguna fórmula vive aquí: cada cuenta es una spec en el formato de las calculadoras de IA Privada, evaluada con su
// mismo evaluar():
//   kv-capas        el KV de una conversación, grupo de capas por grupo de capas (completa, ventana, MLA, comprimida…)
//   moe-leido       lo que se lee de los pesos con b conversaciones en el mismo paso
//   tiempo-fijo     el costo fijo de cada capa MoE, ajustado a una medición pública (no medido aquí)
//   pp, ep          lo que cruza el cable entre servidores con pipeline parallel y con expert parallel
//   sizing-modelo   la herramienta de sizing de IA Privada, extendida (sin el tope de 8 GPUs; KV, MoE y cable de afuera)
// Lo propio de este archivo: elegir los números de cada spec (de la ficha del modelo, del equipo y de tus respuestas),
// buscar el b más grande que escribe a tu meta (con un MoE, lo que se lee crece con b) y la banda de la velocidad.
import { evaluar } from '../vendor/ia-privada/evaluar.mjs';

const con = (spec, x) => evaluar(spec, { ...Object.fromEntries(spec.entradas.map((e) => [e.id, e.valor])), ...x }).valores;
const LINEALES = ['gated_deltanet', 'kda'];

// ---------------------------------------------------------------- el modelo
// Del catálogo (por id) o una ficha tuya (el camino 2 o 3: r.ficha, con r.nombre).
export function modeloDe(TM, r) {
  if (r.ficha) {
    const f = r.ficha;
    return { id: 'tu', nombre: r.nombre || null, propio: true, ficha: f, formatos: [], contexto: f.campos && f.campos.contexto ? { tokens: f.campos.contexto.valor } : null, licencia: null, api: r.api || null, en_calculadora: false, estados: {} };
  }
  const m = TM.modelos.find((x) => x.id === r.modelo);
  if (!m) throw new Error(`modelo «${r.modelo}» no está en el catálogo`);
  return { ...m, propio: false, estados: (TM.gigantes.estados || {})[m.id] || {} };
}

// ---------------------------------------------------------------- 5.1 la memoria de los pesos
// «nativo»: el que publicó su autor; «bf16», «fp8», «int4»: el publicado con esos bits, si existe (su peso en disco, un
// hecho); si no, la cuenta de siempre, W = (P − E) × bits ÷ 8 + E × 2, «estimado». { bits } (a mano): la cuenta.
const BITS = { bf16: 16, fp8: 8, int4: 4 };
export function pesosDe(mm, formato) {
  const f = mm.ficha, P = f.P / 1e9, E = f.E / 1e9;
  const estimado = (bits, id) => ({ id, bits, gb: Math.max(0, P - E) * bits / 8 + E * 2, publicado: false, P, E });
  if (formato && typeof formato === 'object') return estimado(formato.bits, 'a_mano');
  if (!formato || formato === 'nativo') {
    const n = mm.formatos.find((x) => x.nativo);
    if (n) return { id: n.id, bits: n.bits, gb: n.gb, publicado: true, url: n.url, fecha: n.fecha, repo: n.repo, P, E };
    return estimado((f.formato && f.formato.bits) || 16, 'nativo');
  }
  const bits = BITS[formato];
  if (!bits) throw new Error(`formato «${formato}» no existe`);
  const p = mm.formatos.filter((x) => x.bits === bits).sort((a, b) => a.gb - b.gb)[0];
  if (p) return { id: p.id, bits, gb: p.gb, publicado: true, url: p.url, fecha: p.fecha, repo: p.repo, P, E };
  return estimado(bits, formato);
}

// ---------------------------------------------------------------- 5.2 el KV cache por conversación
// Cada grupo de capas con los números de su tipo (spec kv-capas). Las lineales: el estado que tiene fuente, o «sin dato»
// (y la suma es un piso).
function numerosKv(g, mm) {
  switch (g.tipo) {
    case 'completa': return { nt: 2 * g.g * g.d };
    case 'ventana': return { nt: 0, nw: 2 * g.g * g.d, w: g.w };
    case 'mla': return { nt: g.r + g.rope };
    case 'dispersa': return { nt: g.r + g.rope + (g.indice_d || 0), supuesto: 'indice' };
    default:
      if (/^comprimida_/.test(g.tipo)) return { nt: g.d + (g.indice_d || 0), z: g.razon, nw: g.d, w: g.ventana, supuesto: 'comprimida' };
      if (LINEALES.includes(g.tipo)) {
        const e = (mm.estados || {})[g.tipo];
        return e ? { nt: 0, S: e.bytes / g.capas, hecho: e.hecho, url: e.url } : { nt: 0, S: 0, sin_dato: true };
      }
      return { nt: 0, S: 0, sin_dato: true, desconocido: true };
  }
}
export function kvDe(TM, mm, N, bkv = 2) {
  const spec = TM.calc['kv-capas'];
  const grupos = mm.ficha.grupos_kv.map((g) => {
    const x = numerosKv(g, mm);
    const v = con(spec, { Lc: g.capas, nt: x.nt || 0, z: x.z || 1, nw: x.nw || 0, w: x.w || 0, S: x.S || 0, bkv, N });
    return { tipo: g.tipo, capas: g.capas, bytes: v.kv, crece: v.crece === 1, ...x };
  });
  return { bytes: grupos.reduce((a, g) => a + g.bytes, 0), grupos, sin_dato: grupos.some((g) => g.sin_dato), N, bkv };
}

// la atención del prefill (Np tokens) y de un token de decode (con Nm leídos), por grupos de capas. La completa, como la
// herramienta de sizing: 2 × L × q × d × Np² y 4 × L × q × d × Nm. Las demás, con lo que de verdad miran.
export function atencionDe(mm, Np, Nm) {
  const q = mm.ficha.campos.cabezas.valor;
  let Fat = 0, Fat1 = 0, sin_dato = false;
  for (const g of mm.ficha.grupos_kv) {
    const L = g.capas;
    if (g.tipo === 'completa') { Fat += 2 * L * q * g.d * Np * Np; Fat1 += 4 * L * q * g.d * Nm; }
    else if (g.tipo === 'ventana') { Fat += 2 * L * q * g.d * Np * Math.min(g.w, Np); Fat1 += 4 * L * q * g.d * Math.min(g.w, Nm); }
    else if (g.tipo === 'mla') { const d = g.r + g.rope; Fat += 2 * L * q * d * Np * Np; Fat1 += 4 * L * q * d * Nm; }
    else if (g.tipo === 'dispersa') { const d = g.r + g.rope; Fat += 2 * L * q * d * Np * Math.min(g.elige, Np); Fat1 += 4 * L * q * d * Math.min(g.elige, Nm); sin_dato = true; }
    else if (/^comprimida_/.test(g.tipo)) { Fat += 2 * L * q * g.d * Np * (Np / g.razon + Math.min(g.ventana, Np)); Fat1 += 4 * L * q * g.d * (Nm / g.razon + Math.min(g.ventana, Nm)); }
    else if (LINEALES.includes(g.tipo)) { Fat += 4 * L * g.cabezas * g.dk * g.dv * Np; Fat1 += 4 * L * g.cabezas * g.dk * g.dv; }
  }
  return { Fat, Fat1, sin_dato };   // sin_dato: el índice de la atención dispersa (sus cabezas) no se cuenta
}

// ---------------------------------------------------------------- 5.3 lo que lee un MoE y el costo fijo
export const capasMoe = (f) => (f.moe ? f.campos.capas.valor - (f.moe.capas_densas || 0) : 0);
export function leidoDe(TM, mm, W, b) {
  const f = mm.ficha, m = f.moe;
  return con(TM.calc['moe-leido'], { W, P: f.P / 1e9, Px: m ? f.partes.expertos / 1e9 : 0, k: m ? m.por_token : 0, Ne: m ? m.expertos : 0, b });
}
// τ: el costo fijo de cada capa MoE, de la medición que nombra gigantes.json → ajuste (una conversación)
const TAU = new WeakMap();
export function tauDe(T) {
  const TM = T.tu_modelo;
  if (TAU.has(TM)) return TAU.get(TM);
  const G = TM.gigantes, med = G.mediciones.find((x) => x.id === G.ajuste.t_fijo.medicion), c = med.cruce;
  const mm = modeloDe(TM, { modelo: med.modelo }), eq = equipoDe(T, c.equipo);
  const peso = pesosDe(mm, 'nativo');
  const W1 = leidoDe(TM, mm, peso.gb, 1).W1;
  const K = kvDe(TM, mm, c.isl + (c.osl || 0) / 2).bytes / 1e9;
  const tm = c.medida === 'ms_token' ? med.valor : 1000 / med.valor;
  const Lm = capasMoe(mm.ficha);
  const em = TM.calc['tiempo-fijo'].entradas.find((e) => e.id === 'em').valor;
  const v = con(TM.calc['tiempo-fijo'], { tmed: tm, Wd: W1, K, n: c.gpus, B: eq.B, em, Lm, Lt: Lm });
  const r = { tau_ms: v.tau, medicion: med, W1, K, tmem_ms: v.tmem, Lm, B: eq.B, n: c.gpus, em };
  TAU.set(TM, r);
  return r;
}

// ---------------------------------------------------------------- los equipos de arriba (gigantes.json)
const GPU_RECETA = { dgx_b200: 'B200', varios_b200: 'B200', dgx_b300: 'B300', varios_b300: 'B300', gb200_nvl72: 'GB200', gb300_nvl72: 'GB300', amd_mi355x: 'MI355X' };
export function equipoDe(T, id) {
  const e = T.tu_modelo.gigantes.equipos.find((x) => x.id === id);
  if (!e) throw new Error(`equipo «${id}» no está en gigantes.json`);
  const g = e.gpu_sensei ? T.gpus.gpus.find((x) => x.id === e.gpu_sensei) : null;
  const avisos = [];
  let F8 = e.tflops_fp8 ? e.tflops_fp8.valor : g ? g.fp8_tflops_denso : 0;
  // el rack GB200 no publica sus TFLOPS: los de la B200 de gpus.json, como piso, y se dice
  if (!F8 && /^gb200/.test(id)) { const b = T.gpus.gpus.find((x) => x.id === 'b200'); F8 = b ? b.fp8_tflops_denso : 0; avisos.push('tflops_de_la_b200'); }
  const precio = g && g.compra_usd ? g.compra_usd * e.gpus : null;
  return {
    id, nombre: e.nombre, gpu: GPU_RECETA[id] || e.gpu, gpu_sensei: e.gpu_sensei, gpus: e.gpus, servidores_max: e.servidores_max, escalon: e.escalon, enfriamiento: e.enfriamiento,
    M: e.memoria_gpu_gb.valor, B: e.ancho_banda_gbs ? e.ancho_banda_gbs.valor : g ? g.ancho_banda_gbs : 0, F8, F16: g ? g.fp16_tflops_denso : 0,
    red_gbs: e.red_gbps ? e.red_gbps.valor / 8 : null, kw: e.kw ? e.kw.valor : null, u: e.u, precio_usd: precio, sin_precio: !precio, avisos, fuente: e,
  };
}

// el mínimo de las recetas oficiales para este modelo y este tipo de GPU (el más chico entre vLLM, SGLang y el autor)
export function recetaMin(TM, mm, gpu) {
  const rs = TM.gigantes.recetas.filter((r) => r.modelo === mm.id).flatMap((r) => r.minimo.filter((x) => x.gpu === gpu).map((x) => ({ ...x, motor: r.motor, url: r.url, fecha: r.fecha })));
  return rs.length ? rs.sort((a, b) => a.gpus - b.gpus)[0] : null;
}
// qué reparto soporta cada motor de inferencia entre servidores (gigantes.json → motores)
export function repartosDe(TM, motor, moe) {
  const M = TM.gigantes.motores[motor] || {};
  const r = [];
  if (M.tp_pp) r.push('tp_pp');
  if (M.tp_multinodo) r.push('tp');
  if (moe && M.ep) r.push('ep');
  return r;
}

// ---------------------------------------------------------------- una copia del modelo en un equipo
// k: la carga (U, r, h, pk, Np, No, v, contexto); eq: equipoDe(); servidores: los de una copia; reparto: 'tp' (dentro de
// un servidor o un rack, o entre servidores), 'tp_pp' o 'ep'. Devuelve los valores de sizing-modelo con el b más grande
// que escribe a tu meta (con un MoE, lo que se lee crece con b) y la banda de la velocidad.
export function evaluarCopia(T, mm, peso, eq, { k, servidores = 1, reparto = 'tp', n0 = 1, bkv = 2, prog = 2, tf = null, alfa = null, pre = null }) {
  const TM = T.tu_modelo, f = mm.ficha, spec = TM.calc['sizing-modelo'];
  const N = k.contexto, Np = k.Np, No = k.No, Nm = N - No / 2;
  const kvc = kvDe(TM, mm, N, bkv), kvm = kvDe(TM, mm, Nm, bkv).bytes, kvp = kvDe(TM, mm, Np, bkv).bytes;
  // con uno de los 7 de la calculadora de tareas (pre: su preajuste), los activos y la atención de su preajuste: el
  // resultado tiene que ser el de la calculadora
  const at = pre ? { Fat: 2 * pre.L * pre.q * pre.d * Np * Np, Fat1: 4 * pre.L * pre.q * pre.d * Nm, sin_dato: false } : atencionDe(mm, Np, Nm);
  const Lm = capasMoe(f);
  const tfs = tf !== null ? tf : Lm * tauDe(T).tau_ms / 1000;
  const nG = eq.gpus * servidores;
  const h = f.campos.ancho.valor, L = f.campos.capas.valor;
  const a = alfa ?? T.calc.com.entradas.find((e) => e.id === 'a').valor;
  // lo que cruza el cable entre servidores (dentro de un servidor o del rack, por NVLink, no se cuenta: como «La escala»
  // de hoy; la medición que ajusta τ ya lo trae)
  let tc0 = 0, tcb = 0, tcp = 0, cable = null;
  if (servidores > 1) {
    if (reparto === 'tp_pp') { const v = con(TM.calc.pp, { s: servidores, h, b: 1, T: Np, Bred: eq.red_gbs, a }); tc0 = v.t0; tcb = v.tb; tcp = v.tp; }
    else if (reparto === 'tp') { const v = con(T.calc.com, { h, L, P: f.P / 1e9, n: nG, enl: eq.red_gbs, a, b: 1, T: Np }); tc0 = v.tad / 1000; tcb = v.tbd / 1000; tcp = v.tcp / 1000; }
    else if (reparto === 'ep') { const v = con(TM.calc.ep, { Lm, k: f.moe.por_token, h, n: nG, b: 1, T: Np, Benl: eq.red_gbs, a }); tc0 = v.t0; tcb = v.tb; tcp = v.tp; }
    cable = { reparto, gbs: eq.red_gbs, alfa_us: a, t0: tc0, tb: tcb, tp: tcp };
  }
  const base = {
    U: k.U, r: k.r, h: k.h, pk: k.pk, Np, No, v: k.v, P: pre ? pre.P : f.P / 1e9, A: pre ? pre.A : f.A / 1e9, Et: pre ? pre.Et : f.E / 1e9, bits: peso.bits,
    M: eq.M, B: eq.B, F16: eq.F16 || 0, F8: eq.F8 || 0, n0, prog, f: spec.entradas.find((e) => e.id === 'f').valor,
    W: peso.gb, kvc: kvc.bytes, kvm, kvp, Fat: at.Fat, Fat1: at.Fat1, nmax: nG, s: reparto === 'tp_pp' ? servidores : 1,
    tf: tfs, tc0, tcb, tcp, pre8: eq.F16 > 0 ? 0 : 1,
  };
  // con expert parallel, la parte fija (la atención, los compartidos) se reparte entre las 8 GPUs de su servidor y los
  // expertos entre todas: W_fijo × s + W_expertos leídos, leído por las n
  const grupos = (n) => Math.max(1, n / 8);
  const wd = (b, n) => { const x = leidoDe(TM, mm, peso.gb, b); return reparto === 'ep' ? { ...x, Wd: x.Wf * grupos(n) + x.Wx * x.frac } : x; };
  const n1 = con(spec, { ...base, Wd: peso.gb }).n;
  const ev = (b, extra = {}) => con(spec, { ...base, Wd: wd(b, n1).Wd, ...extra });
  const e1 = ev(1);
  let blat = e1.blat;
  if (f.moe && blat > 1) {
    // el b más grande con el que todavía se escribe a la meta: blat(b) ≥ b (lo que se lee crece con b)
    let lo = 1, hi = blat;
    if (ev(1).blat < 1) hi = 0;
    while (lo < hi) { const mid = Math.ceil((lo + hi) / 2); if (ev(mid).blat >= mid) lo = mid; else hi = mid - 1; }
    blat = Math.min(blat, lo);
  }
  const s = { ...e1, blat, b: Math.min(e1.bmem, blat), q: f.campos.cabezas.valor, ec: e1.ec, kv: kvc, tf: tfs, Lm, nG };
  // la banda (5.3), por conversación, con b a la vez: techo (solo los activos, sin costos fijos), esperado (lo que se lee
  // con b y el costo fijo) y piso (se leen todos los expertos)
  const banda = (b) => {
    const den = e1.n / base.s * eq.B * 1e9 * e1.em, a1 = e1.a1;
    const t = (W, fijo) => W * 1e9 / den + fijo + tc0 + b * a1;
    const x = wd(b, e1.n), x1 = wd(1, e1.n);
    return { b, techo: 1 / t(x1.Wd, 0), esperado: 1 / t(x.Wd, tfs), piso: 1 / t(reparto === 'ep' ? x.Wf * grupos(e1.n) + x.Wx : peso.gb, tfs) };
  };
  return { s, kv: kvc, at, banda, cable, sizingDe: (Np2) => (Np2 === Np ? s : evaluarCopia(T, mm, peso, eq, { k: { ...k, Np: Np2, contexto: Math.max(k.contexto, Np2 + No) }, servidores, reparto, n0, bkv, prog, tf, alfa, pre }).s) };
}

// ---------------------------------------------------------------- 5.3 la banda contra las mediciones públicas
// Para cada medición que se puede cruzar (gigantes.json → mediciones[].cruce): la banda con su modelo, su equipo, su
// concurrencia y sus tokens. Contiene la medición si piso ≤ medido ≤ techo («más de X»: si el techo llega a X).
export function cruces(T) {
  const TM = T.tu_modelo, out = [];
  for (const med of TM.gigantes.mediciones.filter((x) => x.cruce)) {
    const c = med.cruce, mm = modeloDe(TM, { modelo: med.modelo }), eq = equipoDe(T, c.equipo);
    const peso = c.bits ? pesosDe(mm, ({ 4: 'int4', 8: 'fp8', 16: 'bf16' })[c.bits]) : pesosDe(mm, 'nativo');
    const k = { U: 0, r: 1, h: 1, pk: 1, Np: c.isl, No: c.osl || 1, v: 1, contexto: c.isl + (c.osl || 1) };
    const x = evaluarCopia(T, mm, peso, eq, { k, n0: c.gpus });
    const b = x.banda(c.concurrencia);
    const tok = c.medida === 'ms_token' ? 1000 / med.valor : med.valor;
    const dentro = med.cruce.minimo ? b.techo >= tok : b.piso <= tok && tok <= b.techo;
    out.push({ id: med.id, modelo: med.modelo, equipo: c.equipo, concurrencia: c.concurrencia, medido: tok, minimo: !!c.minimo, tercero: !!med.tercero, peso: peso.id, publicado: peso.publicado, ...b, dentro, desvio: b.esperado / tok - 1, ajuste: med.id === TM.gigantes.ajuste.t_fijo.medicion });
  }
  return out;
}
// la medición pública que manda (medido > cuenta): de primera mano, del mismo modelo y equipo, con la misma concurrencia
export function medicionPara(TM, mm, eqId, b) {
  return TM.gigantes.mediciones.find((x) => x.cruce && !x.tercero && !x.cruce.minimo && x.modelo === mm.id && x.cruce.equipo === eqId && x.cruce.concurrencia === b) || null;
}

// ---------------------------------------------------------------- la tabla del contexto (5.2)
// Lo que pesa una conversación a 8 mil, 128 mil y al máximo del modelo, y cuántas caben en un equipo.
export function tablaContexto(T, mm, peso, eq, { bkv = 2, prog = 2, servidores = 1 } = {}) {
  const TM = T.tu_modelo, f = TM.calc['sizing-modelo'].entradas.find((e) => e.id === 'f').valor;
  const max = mm.contexto ? mm.contexto.tokens : mm.ficha.campos.contexto ? mm.ficha.campos.contexto.valor : null;
  const util = (1 - f) * eq.gpus * servidores * eq.M * 1e9;
  return [8192, 131072, max].filter((N, i, a) => N && (i < 2 ? !max || N <= max : !a.slice(0, 2).includes(N))).map((N) => {
    const kv = kvDe(TM, mm, N, bkv);
    const libre = util - peso.gb * 1e9 - prog * 1e9;
    return { N, kv_gb: kv.bytes / 1e9, sin_dato: kv.sin_dato, caben: libre > 0 ? Math.floor(libre / kv.bytes) : 0, cabe_modelo: libre > 0 };
  });
}

// ---------------------------------------------------------------- AMD: una línea, no un escalón
export function lineaAmd(T, mm, peso, { k, bkv = 2, prog = 2 }) {
  const e = equipoDe(T, 'amd_mi355x'), TM = T.tu_modelo;
  const f = TM.calc['sizing-modelo'].entradas.find((x) => x.id === 'f').valor;
  const kv = kvDe(TM, mm, k.contexto, bkv).bytes;
  const libre = (1 - f) * e.gpus * e.M * 1e9 - peso.gb * 1e9 - prog * 1e9;
  return { gpus: e.gpus, gpu: 'MI355X', memoria_gb: e.M, cabe: libre >= kv, caben: libre > 0 ? Math.floor(libre / kv) : 0, receta: recetaMin(TM, mm, 'MI355X') };
}

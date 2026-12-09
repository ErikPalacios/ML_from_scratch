// «¿Qué servidor necesito?» (docs/plan-calculadora-servidor.md, secciones 3 y 4): de las respuestas a «qué escalón
// probar y qué medir en un piloto antes de comprar». Sin DOM y sin node:fs: lo usan tools/prueba.mjs y (fase 2) la
// página, con las tablas que hornea el build (tools/datos.mjs, datosCalculadora: T).
//
//   dimensionar(T, respuestas, { n }) → { respuestas, carga, escalones, elegido, banda, pasos, cuentas, … }
//
// La regla de selección, en el orden del plan (cada paso queda en «pasos»):
//   1. ¿Los datos pueden salir? Si sí, la salida principal es «API / renta» y el escalón propio va de alternativa.
//   2. Cada escalón, de chico a grande, con SU motor: la Jetson con motor/jetson.mjs; tu compu y la memoria unificada con
//      motor/caja.mjs (las η medidas de llama-bench); la workstation con la herramienta de sizing y motor/workstation.mjs
//      (el calor y la luz de la torre); el 4U con la herramienta de sizing y el p95 de motor/tanda.mjs; la escala con
//      motor/escala.mjs (el HGX en el cuarto); los racks con los números de la fila. El lote de la noche, con el motor de
//      turnos (motor/servidor.mjs) y horasNoche(), como «Los 6 casos».
//   3. Filtros duros: memoria, metas (TTFT p95, tok/s, lugares, la ventana del lote), N+1 y el lugar.
//   4. El escalón más chico que pasa; dentro, la configuración más chica que pasa.
//   5. Empate memoria unificada contra workstation.
//   6. Margen < ≈ 20 % en la métrica más apretada: se dice y se muestra «si creces».
//   7. «Piloto primero»: qué medir, con qué estación del Dojo y cuántas horas de GPU rentada.
// Cada cuenta va a «cuentas» con su ecuación, sus números sustituidos y su fuente (la memoria de cálculo de la fase 2).
// Ningún número propio: todo sale de T (hechos con fuente, las calculadoras de IA Privada, gpus.json).
import { estatico } from './estatico.mjs';
import { p95 as tandaP95 } from './tanda.mjs';
import * as JM from './jetson.mjs';
import * as CJ from './caja.mjs';
import * as WS from './workstation.mjs';
import * as ES from './escala.mjs';
import { nuevoEstado, paso, horasNoche } from './servidor.mjs';
import { azar } from './azar.mjs';
import { evaluar } from '../vendor/ia-privada/evaluar.mjs';
import { vision } from './vision.mjs';
import { tokensImagen, vitFlops } from './vlm.mjs';
import { audio, cuentasAudio } from './audio.mjs';
import { afinar, cuentasLora } from './afinar.mjs';
import * as MO from './modelo.mjs';

export const ESCALONES = ['jetson', 'compu', 'unificada', 'workstation', '4u', 'escala', 'racks'];
const REPARTO = 'viendo la fila';      // el reparto que eligen los casos (el mejor de la tanda)
const AL_AZAR = 'al azar';

// ---------------------------------------------------------------- las cuentas
// «U × r ÷ (h × 3600) × pk» con { U: 200, … } → «200 × 15 ÷ (10 × 3600) × 2.5»
const fmt = (x) => (typeof x !== 'number' ? String(x) : !Number.isFinite(x) ? '∞' : Number.isInteger(x) ? x.toLocaleString('en-US') : Math.abs(x) >= 100 ? x.toLocaleString('en-US', { maximumFractionDigits: 1 }) : Math.abs(x) >= 1 ? x.toLocaleString('en-US', { maximumFractionDigits: 3 }) : x.toPrecision(3));
export function sustituir(formula, vars) {
  const ks = Object.keys(vars).sort((a, b) => b.length - a.length);
  if (!ks.length) return formula;
  const re = new RegExp(`(?<![\\p{L}\\d_])(${ks.map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})(?![\\p{L}\\d_])`, 'gu');
  return formula.replace(re, (k) => fmt(vars[k]));
}
function libreta() {
  const cuentas = [];
  const cta = (id, formula, vars, valor, unidad, fuente, extra = {}) => { cuentas.push({ id, formula, vars, sustituida: sustituir(formula, vars), valor, unidad, fuente, ...extra }); return valor; };
  return { cuentas, cta };
}

// ---------------------------------------------------------------- las respuestas
// lo que no se contestó toma su valor típico (de su fuente o de su supuesto)
export function completar(T, r) {
  if (r.tarea === 'modelo') return completarModelo(T, r);
  const R = { ...r };
  const t = R.tarea || T.comunes.find((q) => q.id === 'tarea').tipico;
  const qs = [...comunesDe(T, t), ...(T.tareas[t] || [])];
  for (const q of qs) if (R[q.id] === undefined) R[q.id] = q.tipico;
  if (!T.tareas[R.tarea]) throw new Error(`tarea «${R.tarea}» no existe`);
  // preguntarle a una imagen: el modelo es uno de los que leen imágenes (Qwen3.5, Qwen3.8 o Gemma 4)
  if (R.tarea === 'vlm') R.modelo = R.modelo_vlm;
  if (!T.modelos[R.modelo]) throw new Error(`modelo «${R.modelo}» no existe`);
  return R;
}
// «Corre tu modelo» (docs/plan-corre-tu-modelo.md, sección 3): sus preguntas (T.tu_modelo.preguntas) y las comunes que
// le tocan (los datos pueden salir, N+1, presupuesto, razonar, las metas, el programa); «lugar» suma el colocation
const COMUNES_MODELO = ['salir', 'caida', 'tu_compu', 'presupuesto_usd', 'razona', 'tokens_razon', 'ttft_meta', 'vel_meta', 'programa_gb'];
export const preguntasModelo = (T) => [...T.comunes.filter((q) => COMUNES_MODELO.includes(q.id)), ...T.tu_modelo.preguntas];
function completarModelo(T, r) {
  const R = { ...r };
  for (const q of preguntasModelo(T)) if (R[q.id] === undefined) R[q.id] = q.tipico;
  if (!r.ficha && !T.tu_modelo.modelos.some((m) => m.id === R.modelo)) throw new Error(`modelo «${R.modelo}» no está en el catálogo`);
  if (r.ficha) R.modelo = 'tu';
  return R;
}
// las preguntas comunes con el típico de la tarea donde cambia (T.sobre: resumir documentos toma lo de la clínica)
export const comunesDe = (T, tarea) => T.comunes.map((q) => ((T.sobre || {})[tarea] || {})[q.id] || q);
// la fuente de una respuesta: la del valor típico si se dejó, «tuya» si la cambiaste
const fuenteDe = (T, R, r, id) => {
  const q = (R.tarea === 'modelo' ? preguntasModelo(T) : [...comunesDe(T, R.tarea), ...(T.tareas[R.tarea] || [])]).find((x) => x.id === id);
  return r[id] !== undefined && (!q || r[id] !== q.tipico) ? { tipo: 'tuya' } : q ? q.fuente : { tipo: 'tuya' };
};

// ---------------------------------------------------------------- la carga
// Cada tarea se vuelve la misma carga: llegadas (U × r en h horas, con su pico), prompt y respuesta, o un lote de noche.
export function carga(T, R, r, L) {
  const f = (id) => fuenteDe(T, R, r, id);
  const M = T.modelos[R.modelo];
  const k = { tarea: R.tarea, lote: null, extra_s: 0, residentes_gb: 0, Nr: 0, ttft: R.ttft_meta, v: R.vel_meta };
  if (R.tarea === 'chat' || R.tarea === 'rag') Object.assign(k, { U: R.personas, r: R.preguntas_dia, h: R.horas, pk: R.pico, Np: R.entrada, No: R.salida });
  else if (R.tarea === 'codigo') Object.assign(k, { U: R.personas, r: L.cta('usos_dia', 'r = u × H', { u: R.usos_hora, H: R.horas }, R.usos_hora * R.horas, 'peticiones/persona/día', f('usos_hora')), h: R.horas, pk: R.pico, Np: R.entrada, No: R.salida });
  else if (R.tarea === 'agentes') {
    // la escalera de tokens de un agente: la calculadora «Lo que cuesta un agente» de IA Privada
    const spec = T.calc.agentes;
    const v = evaluar(spec, { ...Object.fromEntries(spec.entradas.map((x) => [x.id, x.valor])), n: R.llamadas, T0: R.contexto_inicial, r: R.resultado_tool, s: R.salida, P: M.sizing.A }).valores;
    L.cta('agente_entrada', 'E = n × T0 + Δ × n × (n − 1) ÷ 2', { n: R.llamadas, T0: R.contexto_inicial, 'Δ': v.D }, v.Et, 'tokens por tarea', { tipo: 'calculadora', calc: 'agentes-costo' });
    const porLlamada = (R.prefix_caching ? v.En : v.Et) / R.llamadas;
    L.cta('agente_prompt', R.prefix_caching ? 'Np = E_n ÷ n' : 'Np = E ÷ n', R.prefix_caching ? { E_n: v.En, n: R.llamadas } : { E: v.Et, n: R.llamadas }, porLlamada, 'tokens por llamada', { tipo: 'calculadora', calc: 'agentes-costo' }, { aviso: R.prefix_caching ? 'prefix_caching_ideal' : 'sin_prefix_caching_sobredimensiona' });
    Object.assign(k, { U: R.tareas_dia, r: R.llamadas, h: R.horas, pk: R.pico, Np: Math.round(porLlamada), No: Math.round(v.sal / R.llamadas), contexto: v.En + R.salida });
  } else if (R.tarea === 'documentos') {
    if (R.modo === 'noche') {
      k.lote = { trabajos: R.docs_dia, ventana_h: R.ventana_h, a_la_vez: R.lote, factor_pico: R.factor_pico, audio_h: R.audio_h || 0 };
      Object.assign(k, { U: R.docs_dia, r: 1, h: 24, pk: 1, Np: R.entrada, No: R.salida, ttft: null, v: null });
    } else Object.assign(k, { U: R.docs_dia, r: 1, h: R.horas, pk: R.pico, Np: R.entrada, No: R.salida });
  } else if (R.tarea === 'vlm') {
    // preguntarle a una imagen: los tokens de cada imagen salen del preprocessor_config de su familia; el encoder de
    // visión corre antes del prefill (motor/vlm.mjs)
    const VM = T.vlm.modelos[R.modelo], hoja = T.vlm.hoja;
    const vf = (id) => ({ tipo: 'hecho', hecho: id, url: T.vlm.urls[id] || null });
    const t = tokensImagen(VM, R, hoja);
    if (R.imagen === 'foto') L.cta('vlm_px', 'N_px = w × h', { w: t.w0, h: t.h0 }, t.w0 * t.h0, 'px', f('foto_ancho'));
    else L.cta('vlm_px', 'N_px = (a × dpi) × (l × dpi)', { a: hoja[0], l: hoja[1], dpi: R.dpi }, t.w0 * t.h0, 'px', vf(T.vlm.hoja_hecho));
    L.cta('vlm_tokens', 't_img = (h_r ÷ f) × (w_r ÷ f)', { h_r: t.h, w_r: t.w, f: t.lado }, t.tokens, 'tokens', vf(VM.hechos.pre), { aviso: VM.familia === 'gemma' ? 'gemma_fijo' : 'qwen_pixeles' });
    const Np = L.cta('vlm_prompt', 'Np = N_t + n_img × t_img', { N_t: R.texto, n_img: R.paginas, t_img: t.tokens }, R.texto + R.paginas * t.tokens, 'tokens', f('paginas'));
    const V = VM.vit, vf_ = vitFlops(V, t.parches);
    k.vit = { flops: R.paginas * vf_.total, por_imagen: vf_.total, parches: t.parches, tokens: t.tokens, n: R.paginas, fuente: vf(VM.hechos.vit) };
    L.cta('vlm_vit', 'F_vit = n_img × (2 × (4 × h² + 2 × h × i) × L_v × n_p + 4 × L_v × n_p² × h) ÷ 10¹²', { n_img: R.paginas, h: V.h, i: V.i, L_v: V.capas, n_p: t.parches }, k.vit.flops / 1e12, 'TFLOP', vf(VM.hechos.vit));
    k.vlm = { tokens: t.tokens, total: R.paginas * t.tokens, familia: VM.familia, w: t.w, h: t.h };
    k.ctx_max = VM.ctx;
    Object.assign(k, { U: R.consultas_dia, r: 1, h: R.horas, pk: R.pico, Np, No: R.salida });
  }
  k.Np95 = R.entrada_p95 && R.entrada_p95 > k.Np ? R.entrada_p95 : k.Np;
  if (R.tarea === 'rag') {
    k.extra_s = L.cta('rag_extra', 't_x = (t_red + t_bus) ÷ 1000', { t_red: R.red_ms, t_bus: R.busqueda_ms }, (R.red_ms + R.busqueda_ms) / 1000, 's', f('red_ms'));
    k.residentes_gb = R.residentes_gb;
    // el índice y la ingesta: las calculadoras de la lección «RAG privado» (se informan; no filtran el escalón)
    const I = evaluar(T.calc.indice, { ...Object.fromEntries(T.calc.indice.entradas.map((x) => [x.id, x.valor])), Pg: R.paginas_millones, tp: R.tokens_pagina, c: R.chunk, s: R.traslape }).valores;
    L.cta('rag_chunks', 'N = Pg × 10⁶ × tp ÷ (c − s)', { Pg: R.paginas_millones, tp: R.tokens_pagina, c: R.chunk, s: R.traslape }, I.N, 'chunks', { tipo: 'calculadora', calc: 'rag-privado-indice' });
    L.cta('rag_indice', 'M_idx = (N × d × b + N × m × 2 × 4 × 1.2) ÷ 10⁹', { N: I.N, d: I.d, b: I.b, m: I.m }, I.M / 1e9, 'GB de RAM', { tipo: 'calculadora', calc: 'rag-privado-indice' });
    const G = evaluar(T.calc.ingesta, { ...Object.fromEntries(T.calc.ingesta.entradas.map((x) => [x.id, x.valor])), P: R.paginas_millones, v: R.parseo_pag_s, H: R.noche_h }).valores;
    k.ingesta = { parseo_h: G.hp, noches: G.hp / R.noche_h, embeddings_h: G.he };
    L.cta('rag_parseo', 't_parseo = Pg × 10⁶ ÷ (v_p × 3600)', { Pg: R.paginas_millones, v_p: R.parseo_pag_s }, G.hp, 'h (una vez, todo el acervo)', { tipo: 'calculadora', calc: 'rag-privado-ingesta' }, { aviso: 'el_parseo_suele_ser_el_cuello' });
  }
  if (R.razona && k.No !== undefined && !k.lote) { k.Nr = R.tokens_razon; L.cta('razona', 'No = N_s + N_r', { N_s: k.No, N_r: R.tokens_razon }, k.No + R.tokens_razon, 'tokens', f('tokens_razon')); k.No += R.tokens_razon; }
  if (!k.lote) L.cta('llegadas', 'λ = U × r ÷ (h × 3600) × pk', { U: k.U, r: k.r, h: k.h, pk: k.pk }, (k.U * k.r) / (k.h * 3600) * k.pk, 'preguntas/s en el pico', { tipo: 'calculadora', calc: 'sizing' });
  k.contexto = k.contexto || k.Np + k.No;
  // las tareas que acompañan a la principal (sección 3.2): su memoria se suma por GPU y se resta de cada una
  const ex = [['extra_embed', 'embed', 'M_emb'], ['extra_whisper', 'whisper', 'M_wh'], ['extra_detector', 'detector', 'M_det']].filter(([q]) => R[q] && !(q === 'extra_embed' && R.tarea === 'rag'));
  k.extras = ex.map(([, id]) => id);
  for (const [, id, sym] of ex) { const X = T.extras[id]; L.cta(`x_${id}`, `${sym} = M`, { M: X.gb }, X.gb, 'GB', X.fuente); k.residentes_gb += X.gb; }
  k.periodo = k.lote ? 'noche' : 'dia';
  return k;
}

// ---------------------------------------------------------------- un escalón con GPUs: la herramienta de sizing
// Gemma 4: las capas de ventana guardan a lo más w tokens por conversación. La herramienta de sizing solo sabe de una KV
// que crece con el contexto (las capas de atención completa), así que la fija se reparte entre los N tokens de la
// conversación: b_kv′ = b_kv × (1 + L_w × min(w, N) × g_w × d_w ÷ (L × g × d × N)). Pesa en la memoria y en lo que
// lee cada paso de decode, como la de verdad.
export function bkvVentana(M, N, bkv = 2) {
  const s = M.sizing, W = M.ventana;
  return bkv * (1 + (W.L * Math.min(W.w, N) * W.g * W.d) / (s.L * s.g * s.d * N));
}
function contexto(T, R, k, opciones) {
  const cache = new Map();
  const M = k.M || T.modelos[R.modelo];
  const prog = R.programa_gb ?? M.sizing.prog;
  // la herramienta de sizing para una GPU (con sus números, o los de la tarjeta de la torre)
  const sizing = (gpu, over = {}, Np = k.Np) => {
    const clave = JSON.stringify([gpu, over, Np]);
    if (!cache.has(clave)) cache.set(clave, estatico({ gpu, ids: { ...M.sizing, prog, U: k.U, r: k.r, h: k.h, pk: k.pk, Np, No: k.No, v: k.v || 20, ...(M.bkvDe ? { bkv: M.bkvDe(Np + k.No) } : M.ventana ? { bkv: bkvVentana(M, Np + k.No) } : {}), ...over } }, { calculadoras: T.calc, gpus: T.gpus }));
    return cache.get(clave);
  };
  const tanda = new Map();
  const p95 = (prefill, copias, lam, reparto = REPARTO) => {
    if (copias < 1 || (lam * prefill) / copias >= 1) return Infinity;      // la fila crece sin fin: no hay p95
    const clave = `${prefill}|${copias}|${lam}|${reparto}`;
    if (!tanda.has(clave)) tanda.set(clave, tandaP95({ prefill, copias, reparto, lam, n: opciones.n || 200000 }));
    return tanda.get(clave);
  };
  // el lote cerrado de una hora por GPU (como el lote de la financiera): cuántos trabajos termina
  const lotes = new Map();
  const porHora = (gpu, over) => {
    const clave = JSON.stringify([gpu, over]);
    if (!lotes.has(clave)) {
      const e = sizing(gpu, over), n = k.lote.a_la_vez;
      const st = nuevoEstado({ coef: e.coef, replicas: 1, conversaciones: n + 1, maxSeqs: n, presupuesto: T.lote.presupuesto, pausa: [0, 0] });
      paso(st, 3600, azar(T.lote.semilla));
      lotes.set(clave, st.eventos.filter((ev) => ev.tipo === 'fin').length);
    }
    return lotes.get(clave);
  };
  // los all-reduce del tensor parallel de n por un enlace: la calculadora «Lo que se pasan las GPUs en tensor parallel»
  // (varias-gpus-comunicacion) con el ancho y las capas del modelo; en segundos. El paso de decode con b conversaciones
  // es lineal en b: t_α (2 × L × α, fijo) + b × t_β (lo que cruza el cable por conversación).
  const coms = new Map();
  const com = (n, enl) => {
    const clave = `${n}|${enl.gbs}`;
    if (!coms.has(clave)) {
      const spec = T.calc.com, base = { ...Object.fromEntries(spec.entradas.map((x) => [x.id, x.valor])), h: M.tp.h, L: M.tp.L, n, enl: enl.gbs };
      const ev = (b, Tk) => evaluar(spec, { ...base, b, T: Tk }).valores;
      const v1 = ev(1, 1);
      const alfa = v1.tad / 1000, beta = v1.tbd / 1000;
      const pre = new Map();
      coms.set(clave, { alfa, beta, a: base.a, prefill: (Np) => { if (!pre.has(Np)) pre.set(Np, ev(1, Np).tcp / 1000); return pre.get(Np); } });
    }
    return coms.get(clave);
  };
  return { sizing, p95, porHora, M, com };
}

// una configuración con GPUs: «copias» copias del modelo (cada una con las n GPUs que pida la herramienta)
function evalGpu(T, R, k, X, { gpu, gpus, over = {}, frena = 1, n1, L, etiqueta, enl = null, copia = null }) {
  // (copia: una copia ya evaluada por motor/modelo.mjs con la herramienta extendida; lo demás es lo de siempre)
  const s = copia ? copia.s : X.sizing(gpu, over).sizing;
  const res = { gpu, etiqueta, gpus, n: s.n, fallas: [], metricas: {} };
  if (k.ctx_max && k.contexto > k.ctx_max) { res.fallas.push({ filtro: 'memoria', porque: 'contexto', valor: k.contexto, meta: k.ctx_max }); return res; }
  if (!Number.isFinite(s.nmin) || s.bmem < 1) { res.fallas.push({ filtro: 'memoria', porque: 'no_cabe', pesos_gb: copia ? s.W : s.W / 1e9, vram_gb: s.M }); return res; }
  const copias = Math.floor(gpus / s.n);
  res.copias = copias;
  if (copias < 1) { res.fallas.push({ filtro: 'memoria', porque: 'pide_mas_gpus', n: s.n }); return res; }
  // el tensor parallel por un enlace (el 4U, por PCIe): lo que tardan los all-reduce (la calculadora de IA Privada)
  const com = enl && s.n > 1 && X.M.tp ? X.com(s.n, enl) : null;
  if (com && s.q % s.n !== 0) { res.fallas.push({ filtro: 'memoria', porque: 'cabezas', q: s.q, n: s.n }); return res; }
  // con comunicación, b_lat se recalcula con la misma cuenta de la herramienta (blm y blc) y el paso más largo:
  //   paso(b) = a0 + t_α + b × (a1 + t_β)   (t_α: la latencia fija de los all-reduce; t_β: lo que pasa por el cable)
  // preguntarle a una imagen: el encoder de visión corre antes del prefill, en 16 bits, en las n GPUs de la copia
  const g16 = over.F16 ?? (T.gpus.gpus.find((x) => x.id === gpu) || {}).fp16_tflops_denso;
  const tvit = k.vit && g16 ? k.vit.flops / (s.n * g16 * 1e12 * s.ec) : 0;
  if (tvit) res.vit = { t: tvit, F16: g16, n: s.n, ec: s.ec };
  const tpre = s.tpre * frena + (com ? com.prefill(s.Np) : 0) + tvit;
  let blat = s.blat, paso1 = s.a0 + s.a1;
  if (com || tvit) {
    const v = k.v || 20, carga_ = (tpre * v) / s.No, alfa = com ? com.alfa : 0, beta = com ? com.beta : 0;
    let blm = (1 - (s.a0 + alfa) * v) / ((s.a1 + beta) * v + carga_), blc = s.c1 > 0 ? 1 / (s.c1 * v + carga_) : Infinity;
    // con imágenes el prefill es largo y las preguntas llegan pocas: la parte del tiempo que se lleva el prefill
    // sale de las llegadas de verdad (ρ = λ × t_pre ÷ k), no de repartir el prefill entre los tokens de salida
    // (eso trata a cada conversación como si volviera a llegar sin parar y deja en cero una tarjeta medio ocupada)
    if (tvit) {
      const rho = (s.lam * tpre) / copias;
      res.rho = rho;
      blm = (1 - rho - (s.a0 + alfa) * v) / ((s.a1 + beta) * v);
      blc = s.c1 > 0 ? (1 - rho) / (s.c1 * v) : Infinity;
    }
    blat = Math.max(0, Math.floor(Math.min(blm, blc)));
    paso1 = s.a0 + s.a1 + alfa + beta;
    if (com) res.com = { tp: s.n, enl_gbs: enl.gbs, gen: enl.gen, x: enl.x, alfa_s: com.alfa, beta_s: com.beta, prefill_s: com.prefill(s.Np), a_us: com.a, h: X.M.tp.h, L: X.M.tp.L, blm, blc };
  }
  // las conversaciones a la vez (Little) con el prefill que de verdad se paga
  const cNec = tvit ? s.lam * (tpre + s.No / s.v) : s.c;
  // (la velocidad de una conversación sola con las n GPUs de la copia: el paso de la herramienta con b = 1, a0 + a1)
  Object.assign(res, { pesos_gb: copia ? s.W : s.W / 1e9, caben: s.bmem, rapidas: blat, blat, tpre, tok_s_sola: 1 / paso1, lam: s.lam, a_la_vez: s.c, frena, sz: s });
  if (k.lote) {
    // el lote de la noche: horas = (audio ÷ RTFx + trabajos ÷ por hora) × factor ÷ GPUs  (horasNoche, motor/servidor.mjs)
    const rt = T.lote.rtfx[gpu];
    if (k.lote.audio_h > 0 && !rt) { res.fallas.push({ filtro: 'metas', porque: 'sin_rtfx' }); return res; }
    const lote = { audio_h: k.lote.audio_h, llamadas: k.lote.trabajos, por_gpu: { [gpu]: { rtfx: rt || [Infinity, Infinity], llamadas_h: X.porHora(gpu, over) } } };
    const normal = horasNoche(lote, gpu, copias, 0, 1), pico = horasNoche(lote, gpu, copias, 0, k.lote.factor_pico);
    Object.assign(res, { por_hora: lote.por_gpu[gpu].llamadas_h, noche_h: normal, noche_pico_h: pico });
    res.metricas.ventana = { valor: pico, meta: k.lote.ventana_h, margen: 1 - pico / k.lote.ventana_h };
    if (pico > k.lote.ventana_h) res.fallas.push({ filtro: 'metas', porque: 'ventana', valor: pico, meta: k.lote.ventana_h });
    if (n1) {
      const caida = horasNoche(lote, gpu, copias - 1, 0, 1);
      res.noche_caida_h = caida;
      if (copias < 2 || caida > k.lote.ventana_h) res.fallas.push({ filtro: 'n1', porque: copias < 2 ? 'una_sola' : 'ventana_con_una_caida', valor: caida });
    }
    return res;
  }
  // lo interactivo: lugares (conversaciones a la vez que caben y escriben a la meta), TTFT p95 con fila y velocidad
  const lugares = Math.min(s.bmem, blat) * copias;
  const tpre95 = k.Np95 > k.Np ? (copia ? copia.sizingDe(k.Np95) : X.sizing(gpu, over, k.Np95).sizing).tpre * frena + (com ? com.prefill(k.Np95) : 0) + tvit : res.tpre;
  // el p95 de la fila con el prompt típico (la tanda) y, encima, el prefill del prompt del p95 en vez del típico: la
  // pregunta larga espera lo que espera cualquiera y tarda más en leerse (con un solo largo, es la tanda tal cual)
  const largo = tpre95 - res.tpre;
  const fila = X.p95(res.tpre, copias, s.lam) + largo, azarP = X.p95(res.tpre, copias, s.lam, AL_AZAR) + largo;
  const piensa = k.Nr ? k.Nr / k.v : 0;           // pensar antes de la primera palabra visible
  const ttft = fila + k.extra_s + piensa;
  Object.assign(res, { lugares, tpre95, ttft_p95: ttft, ttft_fila: fila, ttft_azar: azarP + k.extra_s + piensa, piensa_s: piensa, cola_p95: fila - largo });
  res.metricas.ttft = { valor: ttft, meta: k.ttft, margen: 1 - ttft / k.ttft };
  res.metricas.velocidad = { valor: res.tok_s_sola, meta: k.v, margen: res.tok_s_sola / k.v - 1 };
  res.metricas.lugares = { valor: lugares, meta: cNec, margen: cNec > 0 ? lugares / cNec - 1 : Infinity };
  res.a_la_vez = cNec;
  if (blat < 1) res.fallas.push({ filtro: 'metas', porque: 'velocidad', valor: res.tok_s_sola, meta: k.v });
  if (ttft > k.ttft) res.fallas.push({ filtro: 'metas', porque: 'ttft', valor: ttft, meta: k.ttft });
  if (lugares < cNec) res.fallas.push({ filtro: 'metas', porque: 'lugares', valor: lugares, meta: cNec });
  if (n1) {
    // N+1 (como las fichas del despacho, la clínica y el gobierno): con una copia caída, la capacidad alcanza; el TTFT
    // p95 con una caída se calcula y, si pasa de la meta, se avisa (no descarta: la ficha del despacho lo acepta)
    const quedan = Math.min(s.bmem, blat) * (copias - 1);
    res.ttft_caida = copias > 1 ? X.p95(res.tpre, copias - 1, s.lam) + largo + k.extra_s + piensa : Infinity;
    res.lugares_caida = quedan;
    if (copias < 2) res.fallas.push({ filtro: 'n1', porque: 'una_sola' });
    else if (quedan < cNec) res.fallas.push({ filtro: 'n1', porque: 'lugares_con_una_caida', valor: quedan, meta: cNec });
    else if (res.ttft_caida > k.ttft) res.avisos = [...(res.avisos || []), 'ttft_con_una_caida'];
  }
  return res;
}

// el estado de una configuración: «pasa», «al_limite» (solo falla una meta de tiempo por menos del margen) o «no»
// (visión: decodificar, inferir y la latencia, como las metas de tiempo del LLM)
const BLANDAS = ['ttft', 'velocidad', 'lugares', 'ventana', 'decodificar', 'inferir', 'latencia', 'plazo'];
function estadoDe(T, c) {
  if (!c.fallas.length) return 'pasa';
  const duras = c.fallas.filter((f) => f.filtro !== 'metas' || !BLANDAS.includes(f.porque));
  if (duras.length) return 'no';
  const cerca = c.fallas.every((f) => { const m = c.metricas[f.porque]; return m && m.margen >= -T.margen; });
  return cerca ? 'al_limite' : 'no';
}
const margenDe = (c) => Math.min(...Object.values(c.metricas).map((m) => m.margen));

// ---------------------------------------------------------------- los escalones
// cada uno devuelve { id, configs: [...] } en orden de chico a grande, o { id, descartado: porque }
const cajaSola = (R) => R.caida === 'n1';

function escJetson(T, R, k, X) {
  if (R.lugar !== 'borde') return { descartado: 'solo_borde' };
  if (cajaSola(R)) return { descartado: 'caja_sola' };
  if (k.lote) return { descartado: 'lote' };
  if (k.vit) return { descartado: 'sin_medicion_vlm' };
  if (k.extras.length) return { descartado: 'extras_caja' };
  const D = T.jetson, m = X.M.jetson;
  if (!m || !D.modelos[m.modelo]) return { descartado: 'sin_datos_modelo' };
  const ctx = D.contextos.find((c) => c >= k.contexto) ?? Math.max(...D.contextos);
  const configs = Object.keys(D.jetsons).sort((a, b) => D.jetsons[a].memoria_gb - D.jetsons[b].memoria_gb || D.jetsons[a].bw_gbs - D.jetsons[b].bw_gbs).map((j) => {
    const est = { ...D.inicial, jetson: j, modelo: m.modelo, formato: m.formato, escritorio: false, contexto: ctx };
    const r = JM.correr(D, est), c = { equipo: j, etiqueta: j, gpus: 1, copias: 1, fallas: [], metricas: {}, contexto: ctx };
    if (k.contexto > ctx) c.fallas.push({ filtro: 'memoria', porque: 'contexto', valor: k.contexto, meta: ctx });
    if (!r.memoria.cabe) { c.fallas.push({ filtro: 'memoria', porque: 'no_cabe', usado_gb: r.memoria.usado, total_gb: r.memoria.total }); return c; }
    const tok = r.velocidad.tok_s, dur = k.No / tok;
    // una sola conversación a la vez: la que llega espera a que termine la anterior (la tanda con un «prefill» que dura
    // toda la respuesta); el prefill de la Jetson no tiene medición (el piloto lo mide)
    const espera = Math.max(0, X.p95(dur, 1, (k.U * k.r) / (k.h * 3600) * k.pk) - dur);
    Object.assign(c, { tok_s: tok, fuente_vel: r.velocidad.fuente, techo: r.velocidad.techo, eficiencia: r.velocidad.eficiencia, espera_p95: espera, ttft_p95: null, sin_medicion: ['prefill'], memoria_gb: r.memoria.usado, memoria_total_gb: r.memoria.total });
    c.metricas.velocidad = { valor: tok, meta: k.v, margen: tok / k.v - 1 };
    c.metricas.ttft = { valor: espera, meta: k.ttft, margen: 1 - espera / k.ttft };
    if (tok < k.v) c.fallas.push({ filtro: 'metas', porque: 'velocidad', valor: tok, meta: k.v });
    if (espera > k.ttft) c.fallas.push({ filtro: 'metas', porque: 'ttft', valor: espera, meta: k.ttft });
    return c;
  });
  return { configs };
}

// tu compu y la memoria unificada: llama.cpp, una persona a la vez (motor/caja.mjs)
function escCaja(T, R, k, X, cual) {
  if (cajaSola(R)) return { descartado: 'caja_sola' };
  if (k.lote) return { descartado: 'lote' };
  if (k.vit) return { descartado: 'sin_medicion_vlm' };
  if (k.extras.length) return { descartado: 'extras_caja' };
  const D = T[cual], m = X.M.caja;
  if (cual === 'compu' && (!R.tu_compu || R.tu_compu === 'ninguna')) return { descartado: 'no_tienes' };
  if (!m || !D.modelos[m.modelo]) return { descartado: 'sin_datos_modelo' };
  const ctx = D.contextos.find((c) => c >= k.contexto) ?? Math.max(...D.contextos);
  const ids = cual === 'compu' ? [R.tu_compu] : Object.keys(D.equipos).sort((a, b) => D.equipos[a].mem_gb - D.equipos[b].mem_gb || D.equipos[a].mem_bw - D.equipos[b].mem_bw);
  const lam = (k.U * k.r) / (k.h * 3600) * k.pk;
  const configs = ids.map((id) => {
    const est = { ...D.inicial, equipo: id, modelo: m.modelo, formato: m.formato, capas: D.modelos[m.modelo].capas, contexto: ctx, prompt: k.Np95, so: 'linux', np: 1 };
    const r = CJ.correr(D, est), c = { equipo: id, etiqueta: id, gpus: 1, copias: 1, fallas: [], metricas: {}, contexto: ctx };
    // (un prompt más largo que el contexto más grande que mide la caja: no hay lectura que medir)
    if (k.contexto > ctx) { c.fallas.push({ filtro: 'memoria', porque: 'contexto', valor: k.contexto, meta: ctx }); if (!r.leer || !r.escribir) return c; }
    if (!r.arranca.ok) { c.fallas.push({ filtro: 'memoria', porque: 'no_cabe', por: r.arranca.por, usado_gb: r.memoria.usadoGpu, limite_gb: r.memoria.limite }); return c; }
    const tok = r.escribir.tok_s, pre = r.leer.s, dur = pre + k.No / tok;
    const espera = Math.max(0, X.p95(dur, 1, lam) - dur);
    const ttft = espera + pre + k.extra_s + (k.Nr ? k.Nr / k.v : 0);
    Object.assign(c, { tok_s: tok, t_token: r.escribir.t, prefill_s: pre, espera_p95: espera, ttft_p95: ttft, fuente_vel: r.escribir.fuente, memoria_gb: r.memoria.usadoGpu, limite_gb: r.memoria.limite });
    c.metricas.velocidad = { valor: tok, meta: k.v, margen: tok / k.v - 1 };
    c.metricas.ttft = { valor: ttft, meta: k.ttft, margen: 1 - ttft / k.ttft };
    if (tok < k.v) c.fallas.push({ filtro: 'metas', porque: 'velocidad', valor: tok, meta: k.v });
    if (ttft > k.ttft) c.fallas.push({ filtro: 'metas', porque: 'ttft', valor: ttft, meta: k.ttft });
    return c;
  });
  return { configs };
}

// la workstation: 1 o 2 tarjetas de la torre (la herramienta de sizing con sus números), su calor y su luz
function escWorkstation(T, R, k, X, L) {
  if (cajaSola(R)) return { descartado: 'caja_sola' };
  const DT = T.taller, base = (id) => T.gpus.gpus.find((g) => g.id === id);
  const configs = [];
  for (const [tid, t] of Object.entries(DT.tarjetas)) {
    const b = base(t.gpu || T.workstation.base_gpu[tid]);
    if (!b) continue;
    for (let n = 1; n <= T.workstation.max; n++) {
      const est = { tarjeta: tid, gpus: n, posicion: 'separadas', circuito: 'pared', microondas: false };
      const calor = WS.calor(DT, est);
      const etiqueta = `${n}×${tid}`;
      if (calor.some((x) => x.estado === 'apaga')) { configs.push({ etiqueta, gpu: tid, gpus: n, fallas: [{ filtro: 'lugar', porque: 'calor_se_apaga' }], metricas: {}, precio: n * b.compra_usd }); continue; }
      const frena = Math.max(...calor.map((x) => x.frena));
      const over = { M: t.vram_gb - k.residentes_gb, B: t.bw, F16: t.F, F8: t.F * (b.fp8_tflops_denso / b.fp16_tflops_denso) };
      const c = evalGpu(T, R, k, X, { gpu: b.id, gpus: n, over, frena, n1: false, L, etiqueta });
      c.gpu = tid; c.precio = n * b.compra_usd;
      // la luz: la torre en la pared (15 A); si no, un circuito dedicado (20 A); en «oficina», un requisito
      const pared = WS.luz(DT, est), ded = WS.luz(DT, { ...est, circuito: 'dedicado' });
      c.luz = { w: pared.torre_w, amp: pared.amp, pared: pared.veredicto, dedicado: ded.veredicto };
      if (pared.veredicto !== 'se_enchufa') {
        if (ded.veredicto === 'se_enchufa') c.requisito = 'circuito_dedicado';
        else c.fallas.push({ filtro: 'lugar', porque: 'luz', amp: pared.amp });
      }
      if (frena > 1) c.avisos = [...(c.avisos || []), 'calor_frena'];
      configs.push(c);
    }
  }
  return { configs: configs.sort((a, b) => a.gpus - b.gpus || a.precio - b.precio) };
}

// el 4U: hasta 4 tarjetas de servidor, una copia por tarjeta (o por grupo, si el modelo no cabe en una)
function escCuatroU(T, R, k, X, L) {
  const Q = T.cuatro_u, configs = [];
  // el tensor parallel (2 o 4 tarjetas por copia, por PCIe) solo en lo interactivo y solo si el modelo trae su ancho:
  // el lote de la noche se mide con el motor de turnos, que no sabe de all-reduce
  const tps = !k.lote && X.M.tp ? Q.tp || [] : [];
  for (const id of Q.gpus) {
    const g = T.gpus.gpus.find((x) => x.id === id);
    const n0 = X.sizing(id, { M: g.vram_gb - k.residentes_gb }).sizing.n;      // lo que pide el modelo para caber
    for (let n = 1; n <= Q.max; n++) for (const tp of [n0, ...tps.filter((t) => t > n0 && t <= n)]) {
      const over = { M: g.vram_gb - k.residentes_gb, ...(tp > n0 ? { n0: tp } : {}) };
      const c = evalGpu(T, R, k, X, { gpu: id, gpus: n, over, n1: cajaSola(R), L, etiqueta: tp > 1 ? `${n}×${id} TP${tp}` : `${n}×${id}`, enl: Q.enlace && Q.enlace[id] });
      c.precio = n * g.compra_usd + Q.chasis_usd;
      // la luz: todo a fondo (las GPUs a su TDP y el resto del chasis); en la pared de 127 V, la regla del 80 %
      const w = n * g.potencia_w + Q.resto_w, amp = w / (Q.pared.v * Q.fp);
      c.luz = { w, amp, cabe_pared: amp <= Q.regla * Q.pared.breaker, v: Q.pared.v, fp: Q.fp, regla: Q.regla, breaker: Q.pared.breaker, gpu_w: g.potencia_w, resto_w: Q.resto_w };
      if (!c.luz.cabe_pared && R.lugar === 'oficina') c.requisito = 'cuarto';
      if (!c.fallas.some((f) => f.porque === 'pide_mas_gpus')) configs.push(c);
    }
  }
  return { configs: configs.sort((a, b) => a.precio - b.precio || a.gpus - b.gpus || (a.n || 1) - (b.n || 1)) };
}

// la escala: un servidor HGX/DGX de 8 B200 (motor/escala.mjs: los kW del HGX en el cuarto)
function escEscala(T, R, k, X, L) {
  const D = T.escala, gpu = T.gpus.gpus.find((g) => g.vram_gb === D.b200.vram_gb && g.ancho_banda_gbs === D.b200.bw) || { id: 'b200' };
  const c = evalGpu(T, R, k, X, { gpu: gpu.id, gpus: D.gpus, over: { M: D.b200.vram_gb - k.residentes_gb }, n1: cajaSola(R), L, etiqueta: `${D.gpus}×${gpu.id}` });
  const h = ES.hgx(D);
  c.luz = { w: h.P, amp: h.amp, toneladas: h.toneladas };
  c.requisito = 'centro_de_datos';
  c.precio = D.gpus * (gpu.compra_usd || 0);
  return { configs: [c] };
}

// varios racks: los servidores de 8 B200 que hagan falta para la carga (la fila: 2 por gabinete)
function escRacks(T, R, k, X, L) {
  const D = T.escala, F = T.fila, gpu = T.gpus.gpus.find((g) => g.vram_gb === D.b200.vram_gb && g.ancho_banda_gbs === D.b200.bw) || { id: 'b200' };
  const over = { M: D.b200.vram_gb - k.residentes_gb };
  const s = X.sizing(gpu.id, over).sizing;
  if (!Number.isFinite(s.nmin) || s.bmem < 1) return { configs: [{ etiqueta: 'racks', gpus: 0, fallas: [{ filtro: 'memoria', porque: 'no_cabe' }], metricas: {} }] };
  // cuántas copias: las que pide la herramienta (lugares) y, si no alcanza el TTFT p95, más (hasta el pod de la fila
  // completo y otro tanto: más allá, «se contrata»)
  const max = 2 * F.nodos * F.gpus_nodo;
  let mejor = null;
  for (let nodos = 2; nodos * F.gpus_nodo <= max; nodos++) {
    const c = evalGpu(T, R, k, X, { gpu: gpu.id, gpus: nodos * F.gpus_nodo, over, n1: cajaSola(R), L, etiqueta: `${nodos}×HGX` });
    c.nodos = nodos; c.gabinetes = Math.ceil(nodos / F.por_rack); c.luz = { w: nodos * F.nodo_w }; c.requisito = 'centro_de_datos';
    c.precio = nodos * F.gpus_nodo * (gpu.compra_usd || 0);
    mejor = c;
    if (estadoDe(T, c) === 'pasa') break;
    if (c.fallas.some((f) => f.filtro === 'memoria')) break;
  }
  if (mejor && estadoDe(T, mejor) !== 'pasa') mejor.fallas.push({ filtro: 'escala', porque: 'mas_alla_del_pod' });
  return { configs: mejor ? [mejor] : [] };
}

// ---------------------------------------------------------------- la regla de selección
export function dimensionar(T0, r, opciones = {}) {
  const L = libreta();
  const R = completar(T0, r);
  const vis = R.tarea === 'vision', aud = R.tarea === 'audio', lor = R.tarea === 'lora', mod = R.tarea === 'modelo';
  let T = T0;
  // visión, audio y afinar: su propio motor (motor/vision.mjs, motor/audio.mjs, motor/afinar.mjs) arma la carga y los
  // escalones; la regla de selección es la misma
  const fd = (id) => fuenteDe(T, R, r, id);
  const V = vis ? vision(T, R, r, L, fd) : aud ? audio(T, R, r, L, fd) : lor ? afinar(T, R, r, L, fd) : null;
  const propio = !!V;
  const k = propio ? V.k : mod ? cargaModelo(T, R, r, L) : carga(T, R, r, L);
  if (mod) T = inyectar(T0, k);
  const X = propio ? null : contexto(T, R, k, opciones);
  const pasos = [];

  // 1. ¿los datos pueden salir? (visión: el video igual tiene que subir; la salida no cambia el escalón, se avisa;
  // afinar: si pueden salir, se rentan unas horas de GPU)
  pasos.push({ paso: 1, id: 'salir', valor: R.salir, resultado: vis ? (R.salir === 'no' ? 'propio' : 'vision_nube') : lor ? (R.salir === 'si' ? 'renta_principal' : 'propio') : R.salir === 'si' ? 'api_principal' : R.salir === 'mx' ? 'sin_gpus_en_mexico' : 'propio' });

  // 2–3. cada escalón con su motor y sus filtros
  const fns = { jetson: escJetson, compu: (...a) => escCaja(...a, 'compu'), unificada: (...a) => escCaja(...a, 'unificada'), workstation: escWorkstation, '4u': escCuatroU, escala: mod ? escEscalaModelo : escEscala, racks: mod ? escRacksModelo : escRacks };
  const escalones = {};
  for (const id of ESCALONES) {
    const x = propio ? V.escalones[id] : id === 'compu' || id === 'unificada' ? fns[id](T, R, k, X) : fns[id](T, R, k, X, L);
    for (const c of x.configs || []) c.estado = estadoDe(T, c);
    const pasan = (x.configs || []).filter((c) => c.estado === 'pasa');
    escalones[id] = { id, ...x, pasa: pasan.length > 0, mejor: pasan[0] || null };
    pasos.push({ paso: 2, id, resultado: x.descartado ? `descartado:${x.descartado}` : pasan.length ? 'pasa' : 'no_pasa', motivo: x.descartado || (pasan.length ? null : (x.configs || []).flatMap((c) => c.fallas.map((f) => `${f.filtro}:${f.porque}`)).filter((v, i, a) => a.indexOf(v) === i)) });
  }

  // 4. el más chico que pasa
  let elegido = ESCALONES.find((id) => escalones[id].pasa) || null;
  pasos.push({ paso: 4, id: 'mas_chico', resultado: elegido });

  // 5. empate: memoria unificada contra workstation
  if (elegido === 'unificada' && escalones.workstation.pasa) {
    const mac = escalones.unificada.mejor;
    const razon = k.Np / k.No, apretada = mac.metricas.ttft.margen < T.margen;
    const gana = razon > 5 || apretada ? 'workstation' : 'unificada';
    pasos.push({ paso: 5, id: 'empate', razon_entrada_salida: razon, ttft_apretada: apretada, resultado: gana });
    L.cta('empate', 'Np ÷ No', { Np: k.Np, No: k.No }, razon, '', { tipo: 'regla', paso: 5 });
    if (gana === 'workstation') { escalones.unificada.tambien = true; elegido = 'workstation'; } else escalones.workstation.tambien = true;
  } else pasos.push({ paso: 5, id: 'empate', resultado: null });

  // la banda: dentro del escalón elegido, lo que pasa y lo que se queda a menos del margen
  const E = elegido ? escalones[elegido] : null;
  const banda = E ? E.configs.filter((c) => c.estado === 'pasa' || c.estado === 'al_limite') : [];
  const mejor = E ? E.mejor : null;

  // 6. el margen en la métrica más apretada
  let si_creces = null;
  const margen = mejor && Object.keys(mejor.metricas).length ? margenDe(mejor) : null;
  if (margen !== null && margen < T.margen) {
    const i = ESCALONES.indexOf(elegido);
    const masGrande = E.configs.find((c) => c.estado === 'pasa' && c !== mejor && margenDe(c) >= T.margen);
    si_creces = masGrande ? { escalon: elegido, config: masGrande } : (() => { const id = ESCALONES.slice(i + 1).find((x) => escalones[x].pasa); return id ? { escalon: id, config: escalones[id].mejor } : null; })();
  }
  pasos.push({ paso: 6, id: 'margen', valor: margen, minimo: T.margen, resultado: margen === null ? null : margen < T.margen ? 'margen_bajo' : 'ok' });

  // las cuentas del equipo elegido (la memoria de cálculo): memoria, prefill, velocidad, Little, la fila y la luz
  if (mejor && vis) cuentasVision(T, R, k, mejor, elegido, L);
  else if (mejor && aud) cuentasAudio(T, R, k, mejor, elegido, L);
  else if (mejor && lor) cuentasLora(T, R, k, mejor, elegido, L);
  else if (mejor && mod && mejor.grande) cuentasModelo(T, R, k, mejor, L);
  else if (mejor) cuentasDe(T, R, k, mejor, elegido, L);
  // un solo prompt ya no cabe en la meta en el 4U, ni partido en 2 o 4 tarjetas (tensor parallel): ninguna cantidad de
  // copias lo arregla; se dice, con el prefill más rápido del 4U contra la meta
  let prompt_solo = null;
  if (!k.lote && k.ttft && (!elegido || ESCALONES.indexOf(elegido) > ESCALONES.indexOf('4u'))) {
    const solos = (escalones['4u'].configs || []).filter((c) => Number.isFinite(c.tpre95)).map((c) => ({ gpu: c.gpu, n: c.n || 1, t: c.tpre95 + k.extra_s + (c.piensa_s || 0) })).sort((a, b) => a.t - b.t);
    if (solos.length && solos[0].t > k.ttft) prompt_solo = { gpu: solos[0].gpu, n: solos[0].n, t: solos[0].t, meta: k.ttft };
  }

  // 1 (otra vez): la API y la renta, lado a lado con el propio (la calculadora «API, nube o servidor propio»)
  const costo = vis ? costosVision(T, R, k, mejor, L) : aud ? costosAudio(T, R, k, mejor, L) : lor ? costosLora(T, R, k, mejor, escalones, L) : mod ? costosModelo(T, R, k, mejor, L) : costos(T, R, k, mejor, L);
  // (un modelo que no se vende por token: la salida «API» es «solo renta»)
  const principal = R.salir === 'si' && !vis ? (lor ? (costo.renta_min ? 'renta' : elegido) : mod && costo.sin_api ? elegido : 'api') : elegido;

  // 7. piloto primero: qué medir, con qué herramienta y cuántas horas de GPU rentada
  const piloto = mod ? pilotoModelo(T, R, k, elegido, mejor, L) : pilotoDe(T, R, k, elegido, mejor, L, costo);
  pasos.push({ paso: 7, id: 'piloto', resultado: piloto.medir });

  const caso = vis || lor || mod ? null : aud ? { id: 'financiera', porque: 'audio' } : k.vit ? { id: 'clinica', porque: 'vlm' } : casoParecido(T, R, k);
  const avisos = [];
  if (aud) {
    if (elegido === 'compu') avisos.push('audio_cpu_cabe');
    if (k.diarizar) avisos.push('diarizar_pesa');
    if (R.salir === 'mx') avisos.push('sin_gpus_en_mexico');
    avisos.push('audio_resumir');
    return { respuestas: R, carga: k, escalones, elegido, principal, mejor, banda, margen, si_creces, costo, piloto, caso, avisos, prompt_solo: null, pasos, cuentas: L.cuentas };
  }
  if (lor) {
    if (escalones.compu.descartado === 'lora_sin_modelo') avisos.push('lora_sin_modelo');
    else {
      if (costo.renta_min && R.salir !== 'si') avisos.push(R.salir === 'no' ? 'lora_renta_si_pudieran' : 'lora_renta');
      if (R.salir === 'no') avisos.push('lora_de_noche');
      if (k.hibrido) avisos.push('lora_hibrido');
    }
    if (R.presupuesto_usd && mejor && mejor.precio && mejor.precio > R.presupuesto_usd) avisos.push('no_alcanza');
    return { respuestas: R, carga: k, escalones, elegido, principal, mejor, banda, margen, si_creces, costo, piloto, caso, avisos, prompt_solo: null, pasos, cuentas: L.cuentas };
  }
  if (k.vit) {
    avisos.push(k.vlm.familia === 'gemma' ? 'vlm_gemma' : 'vlm_qwen');
    // un documento largo: hay equipos chicos que sólo fallan por el tiempo hasta la primera palabra
    const soloTtft = ['workstation', '4u'].flatMap((id) => (escalones[id].configs || []).filter((c) => c.fallas.length && c.fallas.every((f) => f.porque === 'ttft')).map((c) => ({ c, esc: id })))
      .sort((a, b) => a.c.ttft_p95 - b.c.ttft_p95);
    if (soloTtft.length && !['jetson', 'compu', 'unificada', 'workstation'].includes(elegido)) {
      k.vlm.ttft_chico = { t: soloTtft[0].c.ttft_p95, esc: soloTtft[0].esc, etiqueta: soloTtft[0].c.etiqueta };
      avisos.push('vlm_ttft_largo');
    }
  }
  if (k.extras && k.extras.length) avisos.push(R.extras_cuando === k.periodo ? 'extras_chocan' : 'extras_aparte');
  if (vis) {
    if (R.salir !== 'no') avisos.push('vision_nube');
    if (k.red !== undefined && k.red > R.red_mbps * (1 - T.margen)) avisos.push(k.red > R.red_mbps ? 'red_no_alcanza' : 'red_justa');
    if (R.resolucion === '4k') avisos.push('camara_4k');
    if (R.reid) avisos.push('reid_sin_medicion');
    if (R.tarea_v === 'segmentar') avisos.push('segmentar_optimista');
    avisos.push('afinar_detector');
    return { respuestas: R, carga: k, escalones, elegido, principal, mejor, banda, margen, si_creces, costo, piloto, caso, avisos, prompt_solo: null, pasos, cuentas: L.cuentas };
  }
  if (mod) return { ...resultadoModelo(T, R, k, { escalones, elegido, mejor, avisos, costo }), respuestas: R, carga: k, escalones, elegido, principal, mejor, banda, margen, si_creces, costo, piloto, caso, avisos, prompt_solo, pasos, cuentas: L.cuentas };
  if (X.M.moe) avisos.push('moe_optimista');
  if (R.salir === 'mx') avisos.push('sin_gpus_en_mexico');
  if (R.tarea === 'agentes' && !R.prefix_caching) avisos.push('sin_prefix_caching_sobredimensiona');
  if (R.presupuesto_usd && mejor && mejor.precio && mejor.precio > R.presupuesto_usd) avisos.push('no_alcanza');
  if (prompt_solo) avisos.push('un_prompt_pasa_la_meta');
  return { respuestas: R, carga: k, escalones, elegido, principal, mejor, banda, margen, si_creces, costo, piloto, caso, avisos, prompt_solo, pasos, cuentas: L.cuentas };
}

// ---------------------------------------------------------------- las cuentas del equipo elegido
// Las ecuaciones son las de la herramienta de sizing de IA Privada (content/datos/calculadoras/sizing.json, «calculos»)
// escritas con sus símbolos; los valores salen de la misma evaluación que decidió el escalón (c.sz), así que la memoria
// de cálculo dice exactamente lo que se usó. Solo símbolos: sirven igual en español y en inglés.
function cuentasDe(T, R, k, c, elegido, L) {
  const sizing = { tipo: 'calculadora', calc: 'sizing' }, sim = { tipo: 'simulacion' };
  if (c.sz) {
    const s = c.sz, n = s.n;
    if (k.residentes_gb > 0) L.cta('mem_gpu', 'M = M_GPU − M_res', { M_GPU: s.M + k.residentes_gb, M_res: k.residentes_gb }, s.M, 'GB', k.extras && k.extras.length ? { tipo: 'regla' } : { tipo: 'hecho', hecho: 'residentes_rag' });
    const M = k.M || T.modelos[R.modelo];
    if (M.ventana) { const W = M.ventana, N = s.Np + s.No; L.cta('vlm_ventana', 'b_kv′ = b_kv × (1 + L_w × min(w, N) × g_w × d_w ÷ (L × g × d × N))', { b_kv: 2, L_w: W.L, w: W.w, N, g_w: W.g, d_w: W.d, L: s.L, g: s.g, d: s.d }, s.bkv, 'bytes', { tipo: 'hecho', hecho: W.hecho, url: T.vlm.urls[W.hecho] || null }); }
    L.cta('pesos', 'W = (P − E) × bits ÷ 8 + E × 2', { P: s.P, E: s.Et, bits: s.bits }, s.W / 1e9, 'GB', sizing);
    L.cta('kv_token', 'm_tok = 2 × L × g × d × b_kv ÷ 10⁶', { L: s.L, g: s.g, d: s.d, b_kv: s.bkv }, s.mtok / 1e6, 'MB', sizing);
    L.cta('kv_conv', 'kv = m_tok × (Np + No) ÷ 10³', { m_tok: s.mtok / 1e6, Np: s.Np, No: s.No }, (s.mtok * s.Nmax) / 1e9, 'GB', sizing);
    L.cta('caben', 'b_mem = ⌊((1 − f) × n × M − W − M_prog) ÷ kv⌋', { f: s.f, n, M: s.M, W: s.W / 1e9, M_prog: s.prog, kv: (s.mtok * s.Nmax) / 1e9 }, s.bmem, '', sizing);
    if (!k.lote) {
      L.cta('fpre', 'F_pre = (2 × A × 10⁹ × Np + 2 × L × q × d × Np²) ÷ 10¹²', { A: s.A, Np: s.Np, L: s.L, q: s.q, d: s.d }, s.Fpre / 1e12, 'TFLOP', sizing);
      const vars = { F_pre: s.Fpre / 1e12, F: s.pico / 1e12, 'η_c': s.ec, t_mem: s.tpm };
      if (c.frena > 1) vars.k_c = c.frena;
      const comc = { tipo: 'calculadora', calc: 'varias-gpus-comunicacion' };
      if (c.com) {
        // el tensor parallel por PCIe: los all-reduce del prefill (2 por capa, cada uno de Np × h × 2 bytes) y del decode
        const x = c.com;
        L.cta('tp_enlace', 'B_enl = b_carril × 16', { b_carril: x.enl_gbs / 16 }, x.enl_gbs, 'GB/s', { tipo: 'equipo', fuente: 'gpus' });
        L.cta('tp_prefill', 't_com = 2 × L × 2(n − 1) ÷ n × Np × h × 2 ÷ B_enl + 2 × L × α', { L: x.L, n: x.tp, Np: s.Np, h: x.h, B_enl: x.enl_gbs * 1e9, 'α': x.a_us * 1e-6 }, x.prefill_s, 's', comc);
        L.cta('tp_decode', 't_com,d = 2 × L × α + 2 × L × 2(n − 1) ÷ n × h × 2 ÷ B_enl', { L: x.L, n: x.tp, h: x.h, B_enl: x.enl_gbs * 1e9, 'α': x.a_us * 1e-6 }, (x.alfa_s + x.beta_s) * 1000, 'ms', comc);
      }
      const fpre = c.frena > 1 ? 't_pre = max(F_pre ÷ (F × η_c), t_mem) × k_c' : 't_pre = max(F_pre ÷ (F × η_c), t_mem)';
      if (c.com) vars.t_com = c.com.prefill_s;
      if (c.vit) { L.cta('vlm_t_vit', 't_vit = F_vit ÷ (n × F_16 × η_c)', { F_vit: k.vit.flops / 1e12, n: c.vit.n, F_16: c.vit.F16, 'η_c': c.vit.ec }, c.vit.t, 's', k.vit.fuente); vars.t_vit = c.vit.t; }
      L.cta('prefill', `${fpre}${c.com ? ' + t_com' : ''}${c.vit ? ' + t_vit' : ''}`, vars, c.tpre, 's', sizing);
      if (c.com) L.cta('velocidad', 'v₁ = 1000 ÷ (t_W + t_kv + t_com,d)', { t_W: s.a0 * 1000, t_kv: s.a1 * 1000, 't_com,d': (c.com.alfa_s + c.com.beta_s) * 1000 }, c.tok_s_sola, 'tokens/s', sizing);
      else L.cta('velocidad', 'v₁ = 1000 ÷ (t_W + t_kv)', { t_W: s.a0 * 1000, t_kv: s.a1 * 1000 }, c.tok_s_sola, 'tokens/s', sizing);
      L.cta('a_la_vez', 'c = λ × (t_pre + No ÷ v)', { 'λ': s.lam, t_pre: c.vit ? c.tpre : s.tpre, No: s.No, v: s.v }, c.vit ? c.a_la_vez : s.c, '', sizing, { regla: 'little' });
      if (c.vit && c.rho !== undefined) {
        L.cta('vlm_rho', 'ρ = λ × t_pre ÷ k', { 'λ': s.lam, t_pre: c.tpre, k: c.copias }, c.rho, '', sizing, { regla: 'little' });
        const al = c.com ? c.com.alfa_s : 0, be = c.com ? c.com.beta_s : 0;
        L.cta('vlm_blat', 'b_lat = ⌊min((1 − ρ − (a₀ + t_α) × v) ÷ ((a₁ + t_β) × v), (1 − ρ) ÷ (c₁ × v))⌋', { 'ρ': c.rho, 'a₀': s.a0, 't_α': al, 'a₁': s.a1, 't_β': be, v: s.v, 'c₁': s.c1 }, c.blat, '', sizing);
      } else if (c.com) L.cta('tp_blat', 'b_lat = ⌊min((1 − (a₀ + t_α) × v) ÷ ((a₁ + t_β) × v + t_pre × v ÷ No), 1 ÷ (c₁ × v + t_pre × v ÷ No))⌋', { 'a₀': s.a0, 't_α': c.com.alfa_s, 'a₁': s.a1, 't_β': c.com.beta_s, v: s.v, t_pre: c.tpre, No: s.No, 'c₁': s.c1 }, c.blat, '', comc);
      L.cta('lugares', 'S = min(b_mem, b_lat) × k', { b_mem: s.bmem, b_lat: c.blat ?? s.blat, k: c.copias }, c.lugares, '', sizing, { meta: c.a_la_vez ?? s.c });
      L.cta('cola', 'TTFT_cola = p95(λ, k, t_pre)', { 'λ': s.lam, k: c.copias, t_pre: c.tpre }, c.cola_p95, 's', { tipo: 'simulacion', tanda: true });
      const tv = { TTFT_cola: c.cola_p95 };
      let f = 'TTFT₉₅ = TTFT_cola';
      if (c.tpre95 > c.tpre) { f += ' + (t_pre95 − t_pre)'; Object.assign(tv, { t_pre95: c.tpre95, t_pre: c.tpre }); }
      if (k.extra_s) { f += ' + t_x'; tv.t_x = k.extra_s; }
      if (k.Nr) { f += ' + N_r ÷ v'; Object.assign(tv, { N_r: k.Nr, v: k.v }); }
      L.cta('ttft', f, tv, c.ttft_p95, 's', sim, { meta: k.ttft });
      if (Number.isFinite(c.ttft_caida)) L.cta('ttft_caida', 'TTFT₉₅′ = p95(λ, k − 1, t_pre) + Δ', { 'λ': s.lam, k: c.copias, t_pre: c.tpre, 'Δ': c.ttft_p95 - c.cola_p95 }, c.ttft_caida, 's', { tipo: 'simulacion', tanda: true }, { meta: k.ttft });
    } else {
      L.cta('por_hora', 'd_h = trabajos terminados en 1 h', {}, c.por_hora, '', { tipo: 'simulacion', lote: true });
      const a = k.lote.audio_h > 0, rt = (T.lote.rtfx[c.gpu] || [])[0];
      L.cta('noche', a ? 'h = (A ÷ RTFx + D ÷ d_h) × k_pico ÷ k' : 'h = D ÷ d_h × k_pico ÷ k', a ? { A: k.lote.audio_h, RTFx: rt, D: k.lote.trabajos, d_h: c.por_hora, k_pico: k.lote.factor_pico, k: c.copias } : { D: k.lote.trabajos, d_h: c.por_hora, k_pico: k.lote.factor_pico, k: c.copias }, c.noche_pico_h, 'h', { tipo: 'simulacion', lote: true }, { meta: k.lote.ventana_h });
    }
  } else if (c.tok_s) {
    // la Jetson, tu compu y la memoria unificada: una persona a la vez
    const lam = (k.U * k.r) / (k.h * 3600) * k.pk;
    if (c.techo) L.cta('velocidad', 'v₁ = v_techo × η', { v_techo: c.techo, 'η': c.eficiencia }, c.tok_s, 'tokens/s', { tipo: 'equipo', fuente: c.fuente_vel });
    else L.cta('velocidad', 'v₁ = 1000 ÷ t_tok', { t_tok: c.t_token * 1000 }, c.tok_s, 'tokens/s', { tipo: 'equipo', fuente: c.fuente_vel });
    if (c.prefill_s !== undefined) L.cta('prefill', 't_pre = Np ÷ v_lee', { Np: k.Np95, v_lee: k.Np95 / c.prefill_s }, c.prefill_s, 's', { tipo: 'equipo', fuente: c.fuente_vel });
    const dur = (c.prefill_s || 0) + k.No / c.tok_s;
    L.cta('una_a_la_vez', 't_resp = t_pre + No ÷ v₁', { t_pre: c.prefill_s || 0, No: k.No, 'v₁': c.tok_s }, dur, 's', sim);
    L.cta('espera', 'espera = p95(λ, 1, t_resp) − t_resp', { 'λ': lam, t_resp: dur }, c.espera_p95, 's', { tipo: 'simulacion', tanda: true });
    if (c.ttft_p95 !== null && c.ttft_p95 !== undefined) {
      const tv = { espera: c.espera_p95, t_pre: c.prefill_s };
      let f = 'TTFT₉₅ = espera + t_pre';
      if (k.extra_s) { f += ' + t_x'; tv.t_x = k.extra_s; }
      if (k.Nr) { f += ' + N_r ÷ v'; Object.assign(tv, { N_r: k.Nr, v: k.v }); }
      L.cta('ttft', f, tv, c.ttft_p95, 's', sim, { meta: k.ttft });
    }
  }
  if (c.luz && c.luz.v && elegido === '4u') L.cta('luz', 'I = (n × W_GPU + W_resto) ÷ (V × fp)', { n: c.gpus, W_GPU: c.luz.gpu_w, W_resto: c.luz.resto_w, V: c.luz.v, fp: c.luz.fp }, c.luz.amp, 'A', { tipo: 'equipo', equipo: 'enchufalo' }, { meta: c.luz.regla * c.luz.breaker });
}

// ---------------------------------------------------------------- lo que cuesta: API, renta y propio
function costos(T, R, k, mejor, L) {
  const M = k.M || T.modelos[R.modelo], spec = T.calc.tco;
  const gpuId = !mejor ? null : T.gpus.gpus.some((g) => g.id === mejor.gpu) ? mejor.gpu : T.workstation.base_gpu[mejor.gpu] || null;
  const g = gpuId ? T.gpus.gpus.find((x) => x.id === gpuId) : null;
  const dias = T.piloto.dias_mes;
  const U = k.lote ? k.lote.trabajos : k.U, rr = k.lote ? 1 : k.r;
  const base = { ...Object.fromEntries(spec.entradas.map((x) => [x.id, x.valor])), U, r: rr, Np: k.Np, No: k.No, D: dias };
  if (M.api) Object.assign(base, { pi: M.api.pi, po: M.api.po });
  if (g) Object.assign(base, { G: mejor.gpus, K: g.compra_usd, c: (T.renta[gpuId] || {}).usd_h ?? base.c, Wg: g.potencia_w });
  const v = evaluar(spec, base).valores;
  const out = { api: M.api ? v.api : null, api_fuente: M.api, renta: g ? v.rent : null, renta_fuente: g ? T.renta[gpuId] : null, propio: g ? v.prop : null, tokens_mes_millones: v.Mi + v.Mo };
  if (M.api) L.cta('api_mes', 'A = M_e × p_e + M_s × p_s', { M_e: v.Mi, p_e: M.api.pi, M_s: v.Mo, p_s: M.api.po }, v.api, 'US$/mes', { tipo: 'hecho', hecho: M.api.id, url: M.api.url });
  if (g) L.cta('renta_mes', 'R = G × c × h + O', { G: mejor.gpus, c: base.c, h: base.hr, O: base.op }, v.rent, 'US$/mes', { tipo: 'calculadora', calc: 'tco' });
  if (g) L.cta('propio_mes', 'P = K_t × (1 − res) ÷ V + E + O_e + O', { K_t: v.Kt, res: base.res, V: base.V, E: v.luz, O_e: base.oe, O: base.op }, v.prop, 'US$/mes', { tipo: 'calculadora', calc: 'tco' });
  return out;
}

// ---------------------------------------------------------------- piloto primero
function pilotoDe(T, R, k, elegido, mejor, L, costos = null) {
  const medir = k.tarea === 'vision' ? ['fps_sin_perder', 'latencia_cuadro', 'examen_vision'] : k.tarea === 'audio' ? ['rtfx', 'wer', ...(k.diarizar ? ['der'] : [])]
    : k.tarea === 'lora' ? ['memoria_lora', 'horas_lora', 'examen_lora'] : k.lote ? ['ventana', 'examen'] : k.vit ? ['ttft_p95', 'tok_s_n', 'tokens_imagen', 'examen_vlm'] : ['ttft_p95', 'tok_s_n', 'examen'];
  if (k.tarea === 'lora') { const i = medir.indexOf('tumbar_una'); if (i >= 0) medir.splice(i, 1); }
  if (R.caida === 'n1' && k.tarea !== 'lora') medir.push('tumbar_una');
  if (mejor && mejor.sin_medicion) medir.push(...mejor.sin_medicion.filter((x) => !medir.includes(x)));
  // afinar: el piloto es la corrida misma, rentada (la cuenta renta_corrida); no hay otra que pagar antes
  if (k.tarea === 'lora') {
    const rm = costos && costos.renta_min;
    return { medir, horas: rm ? rm.horas * rm.gpus : null, gpu: rm ? rm.gpu : null, costo: rm ? rm.costo : null, dojo: T.piloto.dojo, escalon: elegido, corrida: true };
  }
  // la GPU que se renta para medir: la del escalón (o su hermana de servidor más parecida)
  const gpu = mejor && T.renta[mejor.gpu] ? mejor.gpu : mejor && T.workstation.base_gpu[mejor.gpu] ? T.workstation.base_gpu[mejor.gpu] : null;
  const renta = gpu ? T.renta[gpu] : null;
  const horas = T.piloto.horas;
  const costo = renta ? L.cta('piloto', 'C_p = h_p × c', { h_p: horas, c: renta.usd_h }, horas * renta.usd_h, 'US$', { tipo: 'ficha', ficha: 'fabrica', hecho: 'decidir' }) : null;
  return { medir, horas, gpu, costo, dojo: T.piloto.dojo, escalon: elegido };
}

// ---------------------------------------------------------------- el caso más parecido
// el lote con audio → la financiera; documentos → la clínica; RAG, chat, código y agentes → el más cercano en personas,
// tokens de entrada y meta de TTFT (logaritmos: 200 contra 300 personas pesa lo mismo que 20 contra 30)
export function casoParecido(T, R, k) {
  if (k.lote) return { id: 'financiera', porque: 'lote' };
  if (R.tarea === 'documentos') return { id: 'clinica', porque: 'documentos_largos' };
  const ln = (x) => Math.log(Math.max(x, 1e-9));
  const cands = ['despacho', 'fabrica', 'gobierno', 'saas'].map((id) => {
    const c = T.casos[id].respuestas;
    const d = Math.abs(ln(k.U * k.r) - ln(c.personas * c.preguntas_dia)) + Math.abs(ln(k.Np) - ln(c.entrada)) + Math.abs(ln(k.ttft || 1) - ln(c.ttft_meta || 1));
    return { id, d };
  }).sort((a, b) => a.d - b.d);
  return { id: cands[0].id, porque: 'distancia', distancia: cands[0].d };
}

// ---------------------------------------------------------------- visión: las cuentas del equipo elegido y su costo
function cuentasVision(T, R, k, c, elegido, L) {
  const V = T.vision, x = c.vision, n = c.gpus;
  const vh = (id) => ({ tipo: 'hecho', hecho: id, url: (V.hechos.find((h) => h.id === id) || {}).fuente || null });
  // el decodificador: motores × lo que da cada uno (o, en una Jetson, la hoja de NVIDIA o el pipeline de DeepStream)
  if (x.motores > 1) L.cta('v_dec_cap', 'D_max = n × m × f_motor', { n, m: x.motores, f_motor: x.dec_motor }, x.dec_cap, '', vh(x.dec_hecho), { meta: k.decod });
  else L.cta('v_dec_cap', 'D_max = n × f_dec', { n, f_dec: x.dec_cap / n }, x.dec_cap, '', vh(x.dec_hecho), { meta: k.decod, aviso: x.dec_desde_ds ? 'dec_desde_deepstream' : x.dec_piso ? 'dec_un_motor' : null });
  // la inferencia: el piso de batch 1, DeepStream escalado al tamaño, el cruce de la Jetson y el tracker
  if (x.piso !== undefined) L.cta('v_piso', 'I_b1 = n × 1000 ÷ t_b1', { n, t_b1: x.ms_b1 }, x.piso, '', vh(x.piso_hecho), { aviso: 'piso_batch1' });
  if (x.ds_cap !== undefined) L.cta('v_ds', 'I_ds = n × F_ds × t_T4,s ÷ t_T4,m', { n, F_ds: x.ds_fps, 't_T4,s': V.t4_ms.s, 't_T4,m': V.t4_ms[k.tam] }, x.ds_cap, '', vh(x.ds_hecho), { aviso: 'ds_tamano' });
  if (x.ds_cruce !== undefined) L.cta('v_ds_cruce', 'I_ds = n × F_ds', { n, F_ds: x.ds_cruce / n }, x.ds_cruce, '', vh(x.ds_hecho), { aviso: 'ds_cruce_jetson' });
  if (R.tarea_v === 'seguir' && x.k_tracker) L.cta('v_tracker', 'I = I₀ × F_NvDCF ÷ F_sin', { 'I₀': x.ds_cap ?? x.piso, F_NvDCF: x.k_tracker, F_sin: 1 }, x.cap, '', vh(x.ds_hecho));
  if (x.lat !== undefined) {
    L.cta('v_t_dec', 't_dec = 1000 ÷ f_motor × k_1080', { f_motor: x.dec_motor, k_1080: k.px1080 }, x.t_dec, 'ms', vh(x.dec_hecho));
    L.cta('v_t_lote', 't_lote = 1000 ÷ f', { f: k.fps }, x.t_lote, 'ms', { tipo: 'regla' });
    L.cta('v_t_inf', 't_inf = ⌈N_cam ÷ n⌉ × n_t ÷ (I ÷ n) × 1000', { N_cam: R.camaras, n, n_t: k.teselas, I: x.cap }, x.t_inf, 'ms', x.base === 'ds' ? vh(x.ds_hecho) : vh(x.piso_hecho));
    L.cta('v_latencia', 't = t_dec + t_lote + t_inf', { t_dec: x.t_dec, t_lote: x.t_lote, t_inf: x.t_inf }, x.lat, 'ms', { tipo: 'simulacion' }, { meta: R.latencia_ms, aviso: (R.tarea_v === 'seguir' && !x.k_tracker) || R.reid ? 'tracker_sin_medicion' : null });
  }
  if (c.luz && c.luz.v && elegido === '4u') L.cta('luz', 'I = (n × W_GPU + W_resto) ÷ (V × fp)', { n: c.gpus, W_GPU: c.luz.gpu_w, W_resto: c.luz.resto_w, V: c.luz.v, fp: c.luz.fp }, c.luz.amp, 'A', { tipo: 'equipo', equipo: 'enchufalo' }, { meta: c.luz.regla * c.luz.breaker });
}

function costosVision(T, R, k, mejor, L) {
  const g = mejor && mejor.gpu ? T.gpus.gpus.find((x) => x.id === mejor.gpu) : null;
  const out = { api: null, api_fuente: null, renta: null, renta_fuente: null, propio: null, tokens_mes_millones: null, vision: true };
  if (!g) return out;
  const spec = T.calc.tco;
  const base = { ...Object.fromEntries(spec.entradas.map((x) => [x.id, x.valor])), D: T.piloto.dias_mes, G: mejor.gpus, K: g.compra_usd, c: (T.renta[g.id] || {}).usd_h ?? 0, Wg: g.potencia_w };
  const v = evaluar(spec, base).valores;
  out.renta = T.renta[g.id] ? v.rent : null; out.renta_fuente = T.renta[g.id] || null; out.propio = v.prop;
  if (out.renta !== null) L.cta('renta_mes', 'R = G × c × h + O', { G: mejor.gpus, c: base.c, h: base.hr, O: base.op }, v.rent, 'US$/mes', { tipo: 'calculadora', calc: 'tco' });
  L.cta('propio_mes', 'P = K_t × (1 − res) ÷ V + E + O_e + O', { K_t: v.Kt, res: base.res, V: base.V, E: v.luz, O_e: base.oe, O: base.op }, v.prop, 'US$/mes', { tipo: 'calculadora', calc: 'tco' });
  return out;
}

// ---------------------------------------------------------------- audio: la API por minuto, la renta solo de noche y el propio
function costosAudio(T, R, k, mejor, L) {
  const A = T.audio, spec = T.calc.tco, D = A.dias_mes;
  const out = { api: null, api_fuente: A.fuentes.precio_min, renta: null, renta_fuente: null, propio: null, audio: true, dias: D };
  out.api = L.cta('a_api_mes', 'A_m = A × 60 × D × p', { A: R.audio_dia, D, p: A.precio_min }, R.audio_dia * 60 * D * A.precio_min, 'US$/mes', A.fuentes.precio_min);
  const gpuId = !mejor || !mejor.gpu ? null : T.gpus.gpus.some((g) => g.id === mejor.gpu) ? mejor.gpu : T.workstation.base_gpu[mejor.gpu] || (T.taller.tarjetas[mejor.gpu] || {}).gpu || null;
  const g = gpuId ? T.gpus.gpus.find((x) => x.id === gpuId) : null;
  if (!g) return out;
  // se renta solo lo que dura la noche (como «Rentar 4 L40S solo de noche» de la financiera)
  const hr = mejor.noche_h * D;
  const base = { ...Object.fromEntries(spec.entradas.map((x) => [x.id, x.valor])), D, G: mejor.gpus, K: g.compra_usd, c: (T.renta[gpuId] || {}).usd_h ?? 0, Wg: g.potencia_w, hr };
  const v = evaluar(spec, base).valores;
  if (T.renta[gpuId]) { out.renta = v.rent; out.renta_fuente = T.renta[gpuId]; L.cta('renta_mes', 'R = G × c × h + O', { G: mejor.gpus, c: base.c, h: hr, O: base.op }, v.rent, 'US$/mes', { tipo: 'calculadora', calc: 'tco' }); }
  out.propio = v.prop;
  L.cta('propio_mes', 'P = K_t × (1 − res) ÷ V + E + O_e + O', { K_t: v.Kt, res: base.res, V: base.V, E: v.luz, O_e: base.oe, O: base.op }, v.prop, 'US$/mes', { tipo: 'calculadora', calc: 'tco' });
  return out;
}

// ---------------------------------------------------------------- afinar: una corrida rentada contra comprar el equipo
// La renta: la configuración más barata por corrida, entre las que caben y tienen precio de renta (el 4U y la escala).
function costosLora(T, R, k, mejor, escalones, L) {
  const out = { api: null, renta: null, propio: mejor && mejor.precio ? mejor.precio : null, lora: true, renta_min: null };
  const cands = ['4u', 'escala'].flatMap((id) => (escalones[id].configs || []).map((c) => ({ c, esc: id })))
    .filter(({ c }) => c.horas !== undefined && !c.fallas.some((f) => f.filtro === 'memoria') && T.renta[c.gpu])
    .map(({ c, esc }) => ({ c, esc, costo: c.horas * c.gpus * T.renta[c.gpu].usd_h }))
    .sort((a, b) => a.costo - b.costo);
  if (cands.length) {
    const m = cands[0];
    out.renta_min = { etiqueta: m.c.etiqueta, gpu: m.c.gpu, gpus: m.c.gpus, horas: m.c.horas, costo: m.costo, escalon: m.esc, usd_h: T.renta[m.c.gpu].usd_h, fuente: T.renta[m.c.gpu] };
    out.renta = m.costo; out.renta_fuente = T.renta[m.c.gpu];
    L.cta('renta_corrida', 'C = t × n × c', { t: m.c.horas, n: m.c.gpus, c: T.renta[m.c.gpu].usd_h }, m.costo, 'US$', { tipo: 'calculadora', calc: 'tco' });
  }
  return out;
}

// ================================================================ «Corre tu modelo» (docs/plan-corre-tu-modelo.md, fase 2)
// El camino «modelo»: la misma regla de 7 pasos, con la ficha del modelo en lugar de un preajuste. De la Jetson al 4U, los
// motores de hoy (con la ficha); del DGX para arriba, motor/modelo.mjs (la herramienta de sizing extendida).

// la carga: las conversaciones a la vez (directo o, con «no sé», de las personas con Little), el contexto y los prompts
export function cargaModelo(T, R, r, L) {
  const TM = T.tu_modelo, f = (id) => fuenteDe(T, R, r, id);
  const mm = MO.modeloDe(TM, { modelo: R.modelo, ficha: r.ficha, nombre: r.nombre, api: r.api });
  let peso = MO.pesosDe(mm, R.formato);
  // con uno de los 7 y un formato a mano, los pesos de su preajuste de siempre (los de la calculadora de tareas, no los del
  // conteo del config.json: difieren en la quinta cifra y el resultado tiene que ser el mismo)
  const M0 = mm.en_calculadora ? T.modelos[mm.id] : null;
  if (M0 && peso.id === 'a_mano') { const z = M0.sizing; peso = { ...peso, P: z.P, E: z.Et, gb: Math.max(0, z.P - z.Et) * peso.bits / 8 + z.Et * 2 }; }
  const bkv = Number(R.kv_bits) === 8 ? 1 : 2;
  const k = { tarea: 'modelo', lote: null, extra_s: 0, residentes_gb: 0, Nr: 0, ttft: R.ttft_meta, v: R.vel_meta, extras: [], periodo: 'dia', mm, peso, bkv, No: R.salida };
  if (R.razona) { k.Nr = R.tokens_razon; L.cta('razona', 'No = N_s + N_r', { N_s: R.salida, N_r: R.tokens_razon }, R.salida + R.tokens_razon, 'tokens', f('tokens_razon')); k.No += R.tokens_razon; }
  // la conversación: lo que mide (contexto) o, si es más, el prompt y la respuesta; sin prefix caching cada pregunta
  // vuelve a leer la conversación entera
  k.contexto = Math.max(R.contexto, R.entrada + k.No);
  k.primera = k.contexto - k.No;
  k.Np = R.prefix_caching ? R.entrada : k.primera;
  if (!R.prefix_caching && k.primera > R.entrada) L.cta('m_sin_cache', 'Np = N − No', { N: k.contexto, No: k.No }, k.Np, 'tokens', f('prefix_caching'), { aviso: 'sin_prefix_caching_sobredimensiona' });
  if (R.conocer === 'personas') Object.assign(k, { U: R.personas, r: R.preguntas_dia, h: R.horas, pk: R.pico });
  else {
    // b conversaciones escribiendo a tu meta, cada una pide la siguiente al terminar: λ = b × v ÷ No (Little al revés)
    const lam = L.cta('m_llegadas_b', 'λ = b × v ÷ No', { b: R.a_la_vez, v: R.vel_meta, No: k.No }, (R.a_la_vez * R.vel_meta) / k.No, 'preguntas/s', f('a_la_vez'), { regla: 'little' });
    Object.assign(k, { U: lam * 3600 * R.horas, r: 1, h: R.horas, pk: 1, b_pedido: R.a_la_vez });
  }
  L.cta('llegadas', 'λ = U × r ÷ (h × 3600) × pk', { U: k.U, r: k.r, h: k.h, pk: k.pk }, (k.U * k.r) / (k.h * 3600) * k.pk, 'preguntas/s en el pico', { tipo: 'calculadora', calc: 'sizing' });
  k.Np95 = k.Np;
  k.ctx_max = mm.contexto ? mm.contexto.tokens : null;
  k.M = mSizing(T, mm, peso, k);
  return k;
}

// el «modelo» de la herramienta de sizing para los escalones de hoy (de la Jetson al 4U). Los 7 de la calculadora usan su
// preajuste de siempre; los pesos publicados entran como P′ (los parámetros que, con los bits del formato, dan lo que pesa
// el checkpoint en disco) y el KV de los grupos de capas, como b_kv′ (los bytes que dan el KV de verdad de la conversación)
function mSizing(T, mm, peso, k) {
  const f = mm.ficha, C = f.campos, M0 = mm.en_calculadora ? T.modelos[mm.id] : null;
  const s0 = M0 ? { ...M0.sizing } : (() => {
    const g = f.grupos_kv.find((x) => x.tipo === 'completa') || f.grupos_kv.find((x) => x.tipo === 'ventana');
    const gm = f.grupos_kv.find((x) => x.r !== undefined || x.d !== undefined) || f.grupos_kv[0];
    const L = g ? g.capas : gm.capas, gg = g ? g.g : 1, d = g ? g.d : (gm.r !== undefined ? gm.r + gm.rope : gm.d || C.cabeza.valor) / 2;
    return { P: f.P / 1e9, A: f.A / 1e9, Et: f.E / 1e9, L, g: gg, d, q: C.cabezas.valor };
  })();
  const s = { ...s0, bits: peso.bits };
  if (peso.publicado) { const P2 = ((peso.gb - 2 * s.Et) * 8) / peso.bits + s.Et; s.A = s.A * (P2 / s.P); s.P = P2; }
  else if (peso.id === 'a_mano' && !M0) { s.P = f.P / 1e9; }
  const M = { id: mm.id, sizing: s, moe: !!f.moe, tp: M0 ? M0.tp : { h: C.ancho.valor, L: C.capas.valor },
    api: mm.api ? { id: null, pi: mm.api.entrada, po: mm.api.salida, url: mm.api.url } : M0 && M0.api ? M0.api : null, jetson: M0 ? M0.jetson : null, caja: M0 ? M0.caja : null };
  // el KV de la conversación: con los 7 de siempre, lo de la herramienta escalado al contexto y al formato del KV; con
  // los demás, la suma por grupos de capas (motor/modelo.mjs)
  const lineal = M0 && k.bkv === 2;
  // (no enumerable: el resultado cruza al worker de la página y una función no se clona)
  Object.defineProperty(M, 'bkvDe', { configurable: true, enumerable: false, value: (N) => {
    const Nc = Math.max(k.contexto, N);
    if (M0) return (M0.ventana ? bkvVentana(M0, Nc, k.bkv) : k.bkv) * (Nc / N);
    return MO.kvDe(T.tu_modelo, mm, Nc, k.bkv).bytes / (2 * s.L * s.g * s.d * N);
  } });
  if (lineal && k.contexto === k.Np + k.No && !M0.ventana) delete M.bkvDe;     // la herramienta tal cual: lo mismo que la calculadora de tareas
  return M;
}

// los escalones con medición por modelo (la Jetson, tu compu, la memoria unificada): un modelo fuera de los 7 entra como
// «__tu», con lo que pesa y su KV, y la eficiencia medida en ese equipo (la de un modelo medido, no la del tuyo: se dice)
function inyectar(T, k) {
  const mm = k.mm, f = mm.ficha;
  if (mm.en_calculadora) return T;
  const P = f.P / 1e9, bits = (k.peso.gb * 8) / P, tabla = f.campos.atada.valor ? 0 : f.E / 2 / 1e9;
  const cabezaPara = (D) => { const ctx = D.contextos.find((c) => c >= k.contexto) ?? Math.max(...D.contextos); return MO.kvDe(T.tu_modelo, mm, ctx, 2).bytes / (4 * ctx); };
  const J = T.jetson, CU = T.compu, UN = T.unificada;
  k.M.jetson = { modelo: '__tu', formato: '__tu' };
  k.M.caja = { modelo: '__tu', formato: '__tu' };
  const caja = (D) => ({ ...D, modelos: { ...D.modelos, __tu: { params: P, capas: 1, kv: 1, cabeza: cabezaPara(D) } }, formatos: { ...D.formatos, __tu: { bits, basura: false, k: 1 } } });
  return { ...T, jetson: { ...J, modelos: { ...J.modelos, __tu: { params: P, capas: 1, kv: 1, cabeza: cabezaPara(J), tabla, apilar: false, jetson: true } }, formatos: { ...J.formatos, __tu: { bits } } }, compu: caja(CU), unificada: caja(UN) };
}

// una configuración del DGX para arriba: una o varias copias, cada una en «servidores» servidores con su reparto
function configGrande(T, R, k, X, L, eq, { servidores = 1, nodos = 1, reparto = 'tp', gpus = null } = {}) {
  const TM = T.tu_modelo, mm = k.mm, nG = eq.gpus * servidores, total = gpus ?? eq.gpus * nodos;
  const rack = eq.gpus > 8;
  const etiqueta = rack ? eq.nombre : nodos === 1 ? eq.nombre : servidores === 1 ? `${nodos}×${eq.nombre}` : `${nodos / servidores}×(${servidores}×${eq.nombre}) ${reparto}`;
  const base = { etiqueta, grande: true, equipo: eq.id, gpu: eq.gpu_sensei || eq.gpu, gpus: total, servidores, nodos, reparto, fallas: [], metricas: {}, requisito: eq.enfriamiento === 'líquido' ? 'liquido' : R.lugar === 'colocation' ? null : 'centro_de_datos' };
  const rec = MO.recetaMin(TM, mm, eq.gpu);
  if (rec) base.receta = rec;
  if (rec && rec.gpus > nG) { base.fallas.push({ filtro: 'receta', porque: 'minimo_receta', minimo: rec.gpus, gpus: nG, motor: rec.motor }); return base; }
  const opts = { k, servidores, reparto, bkv: k.bkv, prog: R.programa_gb, pre: mm.en_calculadora ? T.modelos[mm.id].sizing : null };
  const cp = MO.evaluarCopia(T, mm, k.peso, eq, { ...opts, n0: servidores > 1 ? nG : rec ? rec.gpus : 1 });
  const sola = rec ? MO.evaluarCopia(T, mm, k.peso, eq, { ...opts, n0: servidores > 1 ? nG : 1 }).s.n : cp.s.n;   // lo que pide la memoria sola
  // tensor parallel: las GPUs que parten cada capa tienen que dividir las cabezas (con pipeline o expert parallel, las 8 de
  // cada servidor)
  const q = mm.ficha.campos.cabezas.valor, tp = reparto === 'tp' ? cp.s.n : Math.min(8, cp.s.n);
  if (cp.s.cabe && q % tp !== 0) { base.fallas.push({ filtro: 'memoria', porque: 'cabezas', q, n: tp }); return base; }
  const c = evalGpu(T, R, k, X, { gpu: eq.id, gpus: total, n1: cajaSola(R), L, etiqueta, copia: cp });
  Object.assign(c, { ...base, fallas: c.fallas, metricas: c.metricas, n: cp.s.n, n_memoria: sola, tf_s: cp.s.tf, kv_gb: cp.kv.bytes / 1e9, kv_sin_dato: cp.kv.sin_dato, kv_grupos: cp.kv.grupos.map((g) => ({ tipo: g.tipo, capas: g.capas, gb: g.bytes / 1e9, sin_dato: !!g.sin_dato })), cable: cp.cable, at_sin_dato: cp.at.sin_dato });
  if (rec && rec.gpus > sola) c.avisos = [...(c.avisos || []), 'receta_sube'];
  // la banda de la velocidad (5.3) con las conversaciones que de verdad escriben a la vez en cada copia
  const bop = Math.max(1, Math.min(cp.s.b || 1, Math.ceil((k.b_pedido || c.a_la_vez || 1) / Math.max(1, c.copias || 1) - 1e-9)));
  c.banda = cp.banda(bop);
  const med = servidores === 1 && !rack ? MO.medicionPara(TM, mm, eq.id, bop) : null;
  if (med) c.medicion = { id: med.id, tok_s: med.cruce.medida === 'ms_token' ? 1000 / med.valor : med.valor, url: med.url, fecha: med.fecha, condiciones: med.condiciones };
  c.luz = { w: (eq.kw || 0) * 1000 * (rack ? 1 : nodos), kw_dato: !!eq.kw };
  c.precio = eq.precio_usd ? eq.precio_usd * (rack ? 1 : nodos) : null;
  if (!c.precio) c.sin_precio = true;
  if (eq.avisos.length) c.avisos = [...(c.avisos || []), ...eq.avisos];
  return c;
}

// la escala: un servidor de 8 GPUs, el DGX B200 o el DGX B300
function escEscalaModelo(T, R, k, X, L) {
  if (k.lote) return { descartado: 'lote' };
  return { configs: ['dgx_b200', 'dgx_b300'].map((id) => configGrande(T, R, k, X, L, MO.equipoDe(T, id))) };
}

// varios racks: una copia en 1 a 8 servidores (con el reparto que soporte tu motor) y las copias que pida la carga, o un
// rack NVL72 con todo por NVLink
function escRacksModelo(T, R, k, X, L) {
  const TM = T.tu_modelo, mm = k.mm, configs = [];
  for (const id of ['varios_b200', 'varios_b300']) {
    const eq = MO.equipoDe(T, id), maxNodos = 2 * eq.servidores_max;
    let mejor = null, cerca = null;
    for (let s = 1; s <= eq.servidores_max && !mejor; s++) {
      const reps = s === 1 ? ['tp'] : MO.repartosDe(TM, R.motor, !!mm.ficha.moe);
      for (const rep of reps) {
        const uno = configGrande(T, R, k, X, L, eq, { servidores: s, nodos: s, reparto: rep });
        if (uno.fallas.some((x) => x.filtro === 'memoria' || x.filtro === 'receta')) { cerca = cerca || uno; continue; }
        // las copias: las que pide la carga (y una más con N+1), al menos dos servidores en total
        const b = Math.max(1, (uno.lugares || 0) / Math.max(1, uno.copias || 1));
        let copias = Math.max(Math.ceil(2 / s), Math.ceil((uno.a_la_vez || 1) / b) + (cajaSola(R) ? 1 : 0));
        for (; copias * s <= maxNodos; copias++) {
          const c = configGrande(T, R, k, X, L, eq, { servidores: s, nodos: copias * s, reparto: rep });
          cerca = c;
          if (estadoDe(T, c) === 'pasa') { if (!mejor || c.gpus < mejor.gpus || (c.gpus === mejor.gpus && (c.banda?.esperado || 0) > (mejor.banda?.esperado || 0))) mejor = c; break; }
          if (c.fallas.some((x) => x.filtro !== 'metas' || x.porque !== 'lugares')) break;
        }
      }
    }
    const c = mejor || cerca;
    if (c) { if (!mejor) c.fallas.push({ filtro: 'escala', porque: 'mas_alla_del_pod' }); configs.push(c); }
  }
  for (const id of ['gb200_nvl72', 'gb300_nvl72']) configs.push(configGrande(T, R, k, X, L, MO.equipoDe(T, id), { reparto: mm.ficha.moe ? 'ep' : 'tp', gpus: 72 }));
  return { configs: configs.sort((a, b) => a.gpus - b.gpus) };
}

// las cuentas del equipo elegido (del DGX para arriba): la ficha, la memoria por grupos, lo que lee el MoE, la banda
function cuentasModelo(T, R, k, c, L) {
  const s = c.copia || null, mm = k.mm, p = k.peso, TM = T.tu_modelo;
  const spec = { tipo: 'calculadora', calc: 'sizing-modelo' };
  if (p.publicado) L.cta('m_pesos', 'W = W_disco', { W_disco: p.gb }, p.gb, 'GB', { tipo: 'hecho', url: p.url, fecha: p.fecha });
  else L.cta('m_pesos', 'W = (P − E) × bits ÷ 8 + E × 2', { P: p.P, E: p.E, bits: p.bits }, p.gb, 'GB', { tipo: 'calculadora', calc: 'sizing' }, { aviso: 'formato_no_publicado' });
  for (const g of c.kv_grupos || []) L.cta(`m_kv_${g.tipo}`, 'KV_c = L_c × (n_t × ⌈N ÷ z⌉ + n_w × min(w, N)) × b_kv + L_c × S', { L_c: g.capas, N: k.contexto, b_kv: k.bkv }, g.sin_dato ? null : g.gb, 'GB', { tipo: 'calculadora', calc: 'kv-capas' }, g.sin_dato ? { aviso: 'sin_dato' } : {});
  L.cta('m_kv', 'KV = Σ KV_c', {}, c.kv_gb, 'GB', { tipo: 'calculadora', calc: 'kv-capas' }, c.kv_sin_dato ? { aviso: 'kv_piso' } : {});
  L.cta('caben', 'b_mem = ⌊((1 − f) × n × M − W − M_prog) ÷ KV⌋', { n: c.n, W: p.gb, KV: c.kv_gb }, c.caben, '', spec);
  if (mm.ficha.moe) {
    const t = MO.tauDe(T);
    L.cta('m_tau', 'τ = (t_med − (W₁ + K) ÷ (n × B × η_m)) ÷ L_moe', { t_med: t.medicion.cruce.medida === 'ms_token' ? t.medicion.valor : 1000 / t.medicion.valor, 'W₁': t.W1, K: t.K, n: t.n, B: t.B, 'η_m': t.em, L_moe: t.Lm }, t.tau_ms, 'ms', { tipo: 'medicion', hecho: t.medicion.hecho, url: t.medicion.url }, { aviso: 'ajustado_no_medido' });
    L.cta('m_t_fijo', 't_fijo = L_moe × τ', { L_moe: MO.capasMoe(mm.ficha), 'τ': t.tau_ms }, c.tf_s * 1000, 'ms', { tipo: 'calculadora', calc: 'tiempo-fijo' });
    const x = MO.leidoDe(TM, mm, p.gb, c.banda.b);
    L.cta('m_leido', 'W_leido = W_fijo + W_x × (1 − (1 − k ÷ E)^b)', { W_fijo: x.Wf, W_x: x.Wx, k: mm.ficha.moe.por_token, E: mm.ficha.moe.expertos, b: c.banda.b }, x.Wd, 'GB', { tipo: 'calculadora', calc: 'moe-leido' }, { aviso: 'reparto_parejo' });
  }
  if (c.cable) L.cta('m_cable', c.reparto === 'tp_pp' ? 't_PP = (s − 1) × (α + b × h × 2 ÷ B_red)' : c.reparto === 'ep' ? 't_EP = 2 × L_moe × (α + b × k × h × 2 × (n − 1) ÷ n ÷ B_red)' : 't_TP = 2 × L × (α + 2(n − 1) ÷ n × b × h × 2 ÷ B_red)', { 'α': c.cable.alfa_us * 1e-6, B_red: c.cable.gbs * 1e9, s: c.servidores, b: 1 }, (c.cable.t0 + c.cable.tb) * 1000, 'ms', { tipo: 'calculadora', calc: c.reparto === 'tp_pp' ? 'pp' : c.reparto === 'ep' ? 'ep' : 'varias-gpus-comunicacion' }, { aviso: 'alfa_red_supuesto' });
  L.cta('prefill', 't_pre = max(F_pre ÷ (n × F × η_c), t_mem) + t_cable', { n: c.n }, c.tpre, 's', spec);
  L.cta('velocidad', 'v₁ = 1 ÷ (t_W + t_fijo + t_kv + t_cable)', {}, c.tok_s_sola, 'tokens/s', spec);
  L.cta('m_banda', 'v(b) ∈ [v_piso, v_techo]', { b: c.banda.b, v_piso: c.banda.piso, v_esperado: c.banda.esperado, v_techo: c.banda.techo }, c.banda.esperado, 'tokens/s', { tipo: 'calculadora', calc: 'moe-leido' }, c.medicion ? { medicion: c.medicion } : {});
  L.cta('lugares', 'S = min(b_mem, b_lat) × k', { b_mem: c.caben, b_lat: c.blat, k: c.copias }, c.lugares, '', spec, { meta: c.a_la_vez });
  L.cta('cola', 'TTFT_cola = p95(λ, k, t_pre)', { 'λ': c.lam, k: c.copias, t_pre: c.tpre }, c.cola_p95, 's', { tipo: 'simulacion', tanda: true });
  L.cta('ttft', k.Nr ? 'TTFT₉₅ = TTFT_cola + N_r ÷ v' : 'TTFT₉₅ = TTFT_cola', k.Nr ? { TTFT_cola: c.cola_p95, N_r: k.Nr, v: k.v } : { TTFT_cola: c.cola_p95 }, c.ttft_p95, 's', { tipo: 'simulacion' }, { meta: k.ttft });
}

// la renta de una GPU por hora: la de la calculadora (gpus.json y los casos) o, para la B300 y los racks, la más baja de
// gigantes.json → renta
function rentaDe(T, c) {
  if (!c) return null;
  if (T.renta[c.gpu]) return { ...T.renta[c.gpu], gpu: c.gpu };
  const base = T.workstation.base_gpu[c.gpu];
  if (base && T.renta[base]) return { ...T.renta[base], gpu: base };
  const eq = c.grande ? MO.equipoDe(T, c.equipo) : null;
  const rs = eq ? T.tu_modelo.gigantes.renta.filter((x) => x.gpu === eq.gpu).sort((a, b) => a.min - b.min) : [];
  return rs.length ? { usd_h: rs[0].min, hecho: rs[0].hecho, url: rs[0].url, gpu: eq.gpu, proveedor: rs[0].proveedor } : null;
}
function costosModelo(T, R, k, mejor, L) {
  const M = k.M, spec = T.calc.tco, dias = T.piloto.dias_mes;
  const base = { ...Object.fromEntries(spec.entradas.map((x) => [x.id, x.valor])), U: k.U, r: k.r, Np: k.Np, No: k.No, D: dias };
  if (M.api) Object.assign(base, { pi: M.api.pi, po: M.api.po });
  const renta = rentaDe(T, mejor);
  const g = mejor && T.gpus.gpus.find((x) => x.id === (T.gpus.gpus.some((y) => y.id === mejor.gpu) ? mejor.gpu : T.workstation.base_gpu[mejor.gpu]));
  const eq = mejor && mejor.grande ? MO.equipoDe(T, mejor.equipo) : null;
  const K = mejor && mejor.precio ? mejor.precio / mejor.gpus : g ? g.compra_usd : 0;
  const Wg = g ? g.potencia_w : eq && eq.kw ? (eq.kw * 1000) / eq.gpus : base.Wg;
  if (mejor) Object.assign(base, { G: mejor.gpus, K: K || 0, c: renta ? renta.usd_h : 0, Wg });
  const v = evaluar(spec, base).valores;
  const out = { api: M.api ? v.api : null, api_fuente: M.api, renta: mejor && renta ? v.rent : null, renta_fuente: renta, propio: mejor && K ? v.prop : null, tokens_mes_millones: v.Mi + v.Mo, sin_precio_publico: !!(mejor && mejor.grande && !K), sin_api: !M.api };
  if (M.api) L.cta('api_mes', 'A = M_e × p_e + M_s × p_s', { M_e: v.Mi, p_e: M.api.pi, M_s: v.Mo, p_s: M.api.po }, v.api, 'US$/mes', { tipo: 'hecho', url: M.api.url });
  if (out.renta !== null) L.cta('renta_mes', 'R = G × c × h + O', { G: mejor.gpus, c: base.c, h: base.hr, O: base.op }, v.rent, 'US$/mes', { tipo: 'calculadora', calc: 'tco' });
  if (out.propio !== null) {
    L.cta('propio_mes', 'P = K_t × (1 − res) ÷ V + E + O_e + O', { K_t: v.Kt, res: base.res, V: base.V, E: v.luz, O_e: base.oe, O: base.op }, v.prop, 'US$/mes', { tipo: 'calculadora', calc: 'tco' });
    // lo que cuesta cada millón de tokens en el propio, con tu uso (al lado del precio de la API)
    out.propio_millon = out.tokens_mes_millones > 0 ? L.cta('m_propio_millon', 'p_propio = P ÷ (M_e + M_s)', { P: v.prop, M_e: v.Mi, M_s: v.Mo }, v.prop / (v.Mi + v.Mo), 'US$/millón', { tipo: 'calculadora', calc: 'tco' }) : null;
  }
  return out;
}
function pilotoModelo(T, R, k, elegido, mejor, L) {
  const grande = !!(mejor && mejor.grande);
  const medir = grande ? ['tok_s_banda', 'ttft_primera', 'examen_formato'] : ['ttft_p95', 'tok_s_n', 'examen'];
  if (grande && mejor.servidores > 1) medir.push('alfa_red');
  if (R.caida === 'n1') medir.push('tumbar_una');
  if (mejor && mejor.sin_medicion) medir.push(...mejor.sin_medicion.filter((x) => !medir.includes(x)));
  const renta = rentaDe(T, mejor), horas = T.piloto.horas;
  // con un gigante el piloto es rentado: las GPUs de una copia, unas horas
  const gpus = mejor ? (grande ? mejor.n : 1) : null;
  const costo = renta ? L.cta('piloto', 'C_p = h_p × n × c', { h_p: horas, n: gpus, c: renta.usd_h }, horas * gpus * renta.usd_h, 'US$', { tipo: 'ficha', ficha: 'fabrica', hecho: 'decidir' }) : null;
  return { medir, horas, gpu: renta ? renta.gpu : null, gpus, costo, dojo: T.piloto.dojo, escalon: elegido, renta };
}

// lo que el resultado de «Corre tu modelo» lleva además: la ficha, los pesos, la tabla del contexto, la línea de AMD y
// los avisos del camino (el MoE con banda en vez de «optimista»; el formato; la licencia; el KV sin dato)
function resultadoModelo(T, R, k, { escalones, elegido, mejor, avisos, costo }) {
  const mm = k.mm, p = k.peso, TM = T.tu_modelo;
  const grande = !!(mejor && mejor.grande);
  if (mm.ficha.moe) avisos.push(grande || !mejor ? 'moe_banda' : 'moe_optimista');
  if (!p.publicado) avisos.push('formato_no_publicado');
  if (mm.licencia && mm.licencia.condiciones) avisos.push('licencia_condiciones');
  if (mm.propio) avisos.push('motor_lo_soporta');
  if (mm.ficha.grupos_kv.some((g) => MO.kvDe(TM, mm, 1).grupos.find((x) => x.tipo === g.tipo && x.sin_dato))) avisos.push('kv_piso');
  if (mejor && (mejor.avisos || []).includes('receta_sube')) avisos.push('receta_sube');
  if (!mm.en_calculadora && ['jetson', 'compu', 'unificada'].includes(elegido)) avisos.push('sin_medicion_tu_modelo');
  // (con uno de los 7 en la Jetson, tu compu o la memoria unificada, la cuenta corre el formato medido de su preajuste,
  // no el que elegiste: se dice, con los bits de cada uno; revisión final, fase 6)
  if (mm.en_calculadora && ['jetson', 'compu', 'unificada'].includes(elegido)) {
    const pre = k.M[elegido === 'jetson' ? 'jetson' : 'caja'], D = T[elegido];
    const bits = pre && D.formatos[pre.formato] ? D.formatos[pre.formato].bits : null;
    if (bits !== null && Math.abs(bits - p.bits) > 1) { avisos.push('formato_del_escalon'); k.formato_escalon = { usado: bits, tuyo: p.bits }; }
  }
  if (R.salir === 'mx') avisos.push('sin_gpus_en_mexico');
  if (!R.prefix_caching && k.primera > R.entrada) avisos.push('sin_prefix_caching_sobredimensiona');
  if (R.presupuesto_usd && mejor && mejor.precio && mejor.precio > R.presupuesto_usd) avisos.push('no_alcanza');
  if (costo.sin_precio_publico) avisos.push('sin_precio_publico');
  if (R.salir === 'si' && costo.sin_api) avisos.push('solo_renta');
  if (k.ctx_max && k.contexto > k.ctx_max) avisos.push('contexto_pasa_maximo');   // (revisión final, fase 6: antes solo salía «nada pasa»)
  if (!elegido) avisos.push('nada_pasa');
  // la tabla del contexto y la primera lectura del contexto largo, en el equipo elegido (o en el DGX B300 si nada pasa)
  const eqId = grande ? mejor.equipo : 'dgx_b300';
  const eq = MO.equipoDe(T, eqId);
  const servidores = grande && !/nvl72/.test(eqId) ? mejor.servidores : 1;
  const tabla = MO.tablaContexto(T, mm, p, eq, { bkv: k.bkv, prog: R.programa_gb, servidores });
  let primera = null;
  if (grande && k.primera > k.Np) {
    const cp = MO.evaluarCopia(T, mm, p, eq, { k: { ...k, Np: k.primera }, servidores, reparto: mejor.reparto, n0: mejor.n, bkv: k.bkv, prog: R.programa_gb, pre: mm.en_calculadora ? T.modelos[mm.id].sizing : null });
    primera = { tokens: k.primera, s: cp.s.tpre, Fat: cp.at.Fat, F_lineal: 2 * mm.ficha.A * k.primera, frac_atencion: cp.at.Fat / (cp.at.Fat + 2 * mm.ficha.A * k.primera) };
  }
  const amd = MO.lineaAmd(T, mm, p, { k, bkv: k.bkv, prog: R.programa_gb });
  // (fase 3) las precisiones lado a lado (5.1): cada formato con lo que pesa (publicado o estimado), lo que ocupa en el
  // disco (el doble si lo cuantizas tú: el de partida y el tuyo) y cuántas conversaciones de tu contexto caben en el
  // equipo de la tabla del contexto
  const fm = T.tu_modelo.calc['sizing-modelo'].entradas.find((e) => e.id === 'f').valor;
  const util = (1 - fm) * eq.gpus * servidores * eq.M;
  const kvTuyo = MO.kvDe(TM, mm, k.contexto, k.bkv).bytes / 1e9;
  const nativo = MO.pesosDe(mm, 'nativo');
  const vistos = new Set();
  const precisiones = ['nativo', 'bf16', 'fp8', 'int4'].map((fmt) => ({ fmt, w: fmt === R.formato || (fmt === 'nativo' && !R.formato) ? p : MO.pesosDe(mm, fmt) })).filter(({ w }) => { const id = `${w.bits}:${w.publicado ? w.id : 'est'}`; if (vistos.has(id)) return false; vistos.add(id); return true; })
    .map(({ fmt, w }) => ({ formato: fmt, id: w.id, bits: w.bits, gb: w.gb, publicado: !!w.publicado, url: w.url || null, repo: w.repo || null, nativo: fmt === 'nativo', elegido: w === p, disco_gb: w.publicado ? w.gb : w.gb + nativo.gb, caben: util - w.gb - R.programa_gb > 0 ? Math.floor((util - w.gb - R.programa_gb) / kvTuyo) : 0 }));
  return { modelo: { id: mm.id, nombre: mm.nombre, propio: mm.propio, en_calculadora: mm.en_calculadora, P: mm.ficha.P, A: mm.ficha.A, moe: mm.ficha.moe, grupos_kv: mm.ficha.grupos_kv, licencia: mm.licencia, api: mm.api, pesos: p, formatos: mm.formatos, contexto_max: k.ctx_max, tau: mm.ficha.moe ? MO.tauDe(T).tau_ms : null, disco_gb: p.publicado ? p.gb : p.gb + nativo.gb, kv_tuyo_gb: kvTuyo }, contexto_tabla: tabla, contexto_equipo: eqId, contexto_servidores: servidores, primera_lectura: primera, amd, precisiones };
}

// «Corre tu modelo» (docs/plan-corre-tu-modelo.md, sección 4, «Camino 2»): lee el config.json de un modelo de Hugging
// Face y saca su ficha. Sin DOM y sin node:fs: corre igual en el navegador (el texto pegado no sale de ahí) y en las pruebas.
//
// El config.json no trae los parámetros totales ni los activos: se cuentan desde la forma.
//
//   por capa:  atención (según su tipo) + MLP (densa, o expertos × su tamaño + compartidos + el enrutador)
//   más:       la tabla de tokens (vocab × ancho), dos veces si la entrada y la salida no la comparten
//   activos:   la atención + las capas densas + (los k expertos que usa cada token + los compartidos) + la tabla
//
// Lo que NO se cuenta: las capas de predicción de varios tokens (MTP, «nextn»: son para escribir más rápido, no las usa
// el modelo para contestar, y las model cards las dejan fuera del total) y la torre de visión. Las normas, los sesgos y
// las escalas de la cuantización tampoco: pesan menos de 0.1 % del total.
//
// Cada familia que se reconoce tiene su receta, escrita con las formas de los tensores de su checkpoint (los encabezados
// de sus .safetensors, leídos el 2026-12-09). La prueba que la sostiene (tools/prueba.mjs): el conteo reproduce el total
// publicado de cada modelo del catálogo (content/calculadora/modelos.json) a menos de TOLERANCIA. Una familia que no
// está aquí sale «no reconocida»: se enseña lo que sí se leyó y no se inventa un total.

export const TOLERANCIA = 0.05;          // ≈ 5 %: la del plan (sección 4) entre lo contado y lo declarado
export const TOPE_BYTES = 200_000;       // un config.json real pesa de 1 a 30 KB; esto deja de sobra y frena lo absurdo

// Las familias reconocidas: model_type → receta. «nombre» es para la página.
const FAMILIAS = {
  llama: { nombre: 'Llama', receta: densaGqa },
  mistral: { nombre: 'Mistral', receta: densaGqa },
  qwen2: { nombre: 'Qwen2', receta: densaGqa },
  qwen3: { nombre: 'Qwen3', receta: densaGqa },
  qwen3_moe: { nombre: 'Qwen3 MoE', receta: qwen3Moe },
  qwen3_5: { nombre: 'Qwen3.5 / Qwen3.8', receta: qwen35 },
  qwen3_5_text: { nombre: 'Qwen3.5 / Qwen3.8', receta: qwen35 },
  qwen3_5_moe: { nombre: 'Qwen3.5 / Qwen3.8 MoE', receta: qwen35 },
  qwen3_5_moe_text: { nombre: 'Qwen3.5 / Qwen3.8 MoE', receta: qwen35 },
  gpt_oss: { nombre: 'gpt-oss', receta: gptOss },
  minimax_m2: { nombre: 'MiniMax-M2', receta: minimaxM2 },
  deepseek_v3: { nombre: 'DeepSeek-V3', receta: deepseekV3 },
  kimi_k2: { nombre: 'Kimi K2', receta: deepseekV3 },
  glm_moe_dsa: { nombre: 'GLM-5', receta: glm5 },
  mistral_large4: { nombre: 'Mistral Large 4', receta: mistralLarge4 },
  mistral_large4_text: { nombre: 'Mistral Large 4', receta: mistralLarge4 },
  ergo: { nombre: 'Amazon Ergo', receta: ergo },
  deepseek_v4: { nombre: 'DeepSeek-V4', receta: deepseekV4 },
  kimi_k3: { nombre: 'Kimi K3', receta: kimiK3 },
  kimi_linear: { nombre: 'Kimi K3', receta: kimiK3 },
};
export const familiasReconocidas = () => Object.keys(FAMILIAS);

// ---------------------------------------------------------------------------------------------------------------------
// Piezas comunes. Todas en número de parámetros (no bytes).

// atención normal (GQA o MHA): Q y O de q cabezas, K y V de g juegos; «puerta» = Q sale al doble (Qwen3.5/3.8)
const gqa = (h, q, g, d, puerta = false) => h * q * d * (puerta ? 2 : 1) + 2 * h * g * d + q * d * h;
// MLA (DeepSeek): Q por un rango bajo (si hay), K y V comprimidos a r + la parte con posición, y O
function mla(h, { q, ql, nope, rope, v, r }) {
  const qp = ql ? h * ql + ql * q * (nope + rope) : h * q * (nope + rope);
  return qp + h * (r + rope) + r * q * (nope + v) + q * v * h;
}
// MLP con puerta (SwiGLU: gate, up y down) o de dos matrices (up y down)
const mlp = (h, i, mats = 3) => mats * h * i;

// ---------------------------------------------------------------------------------------------------------------------
// Lectura

// un número entero positivo, o null
const entero = (x) => (Number.isInteger(x) && x > 0 ? x : null);
// en las recetas, un dato que hace falta y no está da NaN: el conteo sale inválido y la familia, «no reconocida»
// (con null, JavaScript multiplicaría por 0 y daría un total chico sin avisar)
const req = (x) => (Number.isInteger(x) && x > 0 ? x : NaN);

// la parte de texto del config: los modelos con visión la guardan en «text_config»
function texto(raw) {
  const t = raw.text_config && typeof raw.text_config === 'object' ? raw.text_config : {};
  return { ...raw, ...t, quantization_config: raw.quantization_config || t.quantization_config, auto_map: raw.auto_map };
}

// la primera llave que exista, con su nombre (para decir de dónde salió)
function llave(c, nombres, tipo = entero) {
  for (const n of nombres) { const v = tipo(c[n]); if (v !== null) return { valor: v, llave: n }; }
  return null;
}

// el formato de los pesos, como lo declara el config.json
function formato(c) {
  const qc = c.quantization_config;
  const dtype = typeof c.torch_dtype === 'string' ? c.torch_dtype : typeof c.dtype === 'string' ? c.dtype : null;
  if (!qc || typeof qc !== 'object') return { metodo: null, dtype, bits: dtype && /bfloat16|float16/.test(dtype) ? 16 : null };
  const m = String(qc.quant_method || '').toLowerCase();
  const f = String(qc.format || qc.fmt || '').toLowerCase();
  let bits = null;
  if (m === 'mxfp4' || /mxfp4|nvfp4/.test(f) || qc.load_in_4bit || qc._load_in_4bit || c.expert_dtype === 'fp4') bits = 4;
  else if (m === 'fp8' || /e4m3|float8/.test(f)) bits = 8;
  else if (entero(qc.bits)) bits = qc.bits;
  return { metodo: m || null, formato: f || null, dtype, bits, expertos_fp4: c.expert_dtype === 'fp4' || undefined };
}

// ---------------------------------------------------------------------------------------------------------------------
// Las recetas. Cada una recibe el config ya aplanado y la forma base, y devuelve:
//   capas: [{ atencion: <tipo>, moe: bool }] (una por capa)
//   atencion: { <tipo>: { params, kv } }     (kv: lo que guarda por token, para la fase 2)
//   densa: params de un MLP denso;  moe: { E, k, experto, compartido, router, extra }

function base(c) {
  const L = llave(c, ['num_hidden_layers', 'n_layers', 'num_layers']);
  const h = llave(c, ['hidden_size', 'd_model', 'dim']);
  const q = llave(c, ['num_attention_heads', 'n_heads']);
  const g = llave(c, ['num_key_value_heads', 'n_kv_heads']);
  const d = llave(c, ['head_dim']);
  const V = llave(c, ['vocab_size']);
  const I = llave(c, ['intermediate_size', 'ffn_dim']);
  const ctx = llave(c, ['max_position_embeddings', 'max_seq_len', 'seq_length']);
  return { L, h, q, g, d, V, I, ctx };
}

function densaGqa(c, b) {
  const { L, h, q, g, d } = b;
  return {
    capas: Array.from({ length: L }, (_, i) => ({ atencion: tipoVentana(c, i) ? 'ventana' : 'completa', moe: false })),
    atencion: atencionGqa(c, b),
    densa: mlp(h, b.I),
  };
}
function atencionGqa(c, { h, q, g, d }, puerta = false) {
  const p = gqa(h, q, g, d, puerta);
  return { completa: { params: p, kv: { g, d } }, ventana: { params: p, kv: { g, d, w: req(c.sliding_window) } } };
}
// ¿la capa i es de ventana? (layer_types de transformers, o use_sliding_window con max_window_layers)
function tipoVentana(c, i) {
  if (Array.isArray(c.layer_types)) return /sliding/.test(String(c.layer_types[i]));
  return false;
}

function qwen3Moe(c, b) {
  const { L, h } = b;
  const solo = new Set(Array.isArray(c.mlp_only_layers) ? c.mlp_only_layers : []);
  const paso = entero(c.decoder_sparse_step) || 1;
  const E = req(c.num_experts), k = req(c.num_experts_per_tok), ie = req(c.moe_intermediate_size);
  return {
    capas: Array.from({ length: L }, (_, i) => ({ atencion: 'completa', moe: !solo.has(i) && (i + 1) % paso === 0 })),
    atencion: atencionGqa(c, b),
    densa: mlp(h, b.I),
    moe: { E, k, experto: mlp(h, ie), compartido: 0, router: h * E },
  };
}

// Qwen3.5 y Qwen3.8: capas lineales (Gated DeltaNet) y completas con puerta, densas o MoE
function qwen35(c, b) {
  const { L, h, q, g, d } = b;
  const nk = req(c.linear_num_key_heads), nv = req(c.linear_num_value_heads);
  const dk = req(c.linear_key_head_dim), dv = req(c.linear_value_head_dim), kc = entero(c.linear_conv_kernel_dim) || 4;
  const conv = 2 * nk * dk + nv * dv;
  const lineal = h * conv + h * nv * dv + 2 * h * nv + conv * kc + nv * dv * h;
  const tipos = Array.isArray(c.layer_types) ? c.layer_types : null;
  const intervalo = entero(c.full_attention_interval);
  const esLineal = (i) => (tipos ? /linear/.test(String(tipos[i])) : intervalo ? (i + 1) % intervalo !== 0 : false);
  const E = req(c.num_experts);
  const r = {
    capas: Array.from({ length: L }, (_, i) => ({ atencion: esLineal(i) ? 'lineal' : 'completa', moe: !!E })),
    atencion: {
      completa: { params: gqa(h, q, g, d, c.attn_output_gate !== false), kv: { g, d } },
      lineal: { params: lineal, kv: { tipo: 'gated_deltanet', cabezas: nv, dk, dv, estado: null } },
    },
  };
  if (E) {
    const ie = req(c.moe_intermediate_size), is = entero(c.shared_expert_intermediate_size) || 0;
    r.moe = { E, k: req(c.num_experts_per_tok), experto: mlp(h, ie), compartido: mlp(h, is) + h, router: h * E };
  } else r.densa = mlp(h, b.I);
  return r;
}

// gpt-oss: atención con sumideros que alterna ventana y completa; expertos con puerta (gate_up + down), con sesgo
function gptOss(c, b) {
  const { L, h } = b, E = req(c.num_local_experts), I = b.I;
  return {
    capas: Array.from({ length: L }, (_, i) => ({ atencion: tipoVentana(c, i) ? 'ventana' : 'completa', moe: true })),
    atencion: atencionGqa(c, b),
    moe: { E, k: entero(c.num_experts_per_tok) || req(c.experts_per_token), experto: mlp(h, I), compartido: 0, router: h * E },
  };
}

// MiniMax-M2: atención completa en todas sus capas (attn_type_list = 1) y MoE sin compartidos
function minimaxM2(c, b) {
  const { L, h } = b, E = req(c.num_local_experts);
  const ie = req(c.intermediate_size);   // aquí intermediate_size ES el de cada experto (1,536)
  return {
    capas: Array.from({ length: L }, () => ({ atencion: 'completa', moe: true })),
    atencion: atencionGqa(c, b),
    moe: { E, k: req(c.num_experts_per_tok), experto: mlp(h, ie), compartido: mlp(h, entero(c.shared_intermediate_size) || 0), router: h * E },
  };
}

function formaMla(c, b) {
  return { q: b.q, ql: req(c.q_lora_rank), nope: req(c.qk_nope_head_dim), rope: req(c.qk_rope_head_dim), v: req(c.v_head_dim), r: req(c.kv_lora_rank) };
}
function moeDeepseek(c, h, E, ie) {
  const ns = entero(c.n_shared_experts) || entero(c.num_shared_experts) || 0;
  return { E, k: entero(c.num_experts_per_tok) || req(c.num_experts_per_token), experto: mlp(h, ie), compartido: mlp(h, ns * ie), router: h * E, compartidos: ns };
}

// DeepSeek-V3/R1 y Kimi K2: MLA en todas las capas; las primeras first_k_dense_replace son densas
function deepseekV3(c, b) {
  const { L, h } = b, m = formaMla(c, b), densas = entero(c.first_k_dense_replace) || 0;
  const E = req(c.n_routed_experts), ie = req(c.moe_intermediate_size);
  return {
    capas: Array.from({ length: L }, (_, i) => ({ atencion: 'mla', moe: i >= densas })),
    atencion: { mla: { params: mla(h, m), kv: { r: m.r, rope: m.rope } } },
    densa: mlp(h, b.I),
    moe: moeDeepseek(c, h, E, ie),
  };
}

// GLM-5: MLA con el índice de DeepSeek Sparse Attention (DSA) en todas las capas
function glm5(c, b) {
  const r = deepseekV3(c, b);
  const m = formaMla(c, b), ih = req(c.index_n_heads), id = req(c.index_head_dim);
  const indice = m.ql * ih * id + b.h * id + b.h * ih;     // wq_b, wk y weights_proj del indexer
  r.capas = r.capas.map((x) => ({ ...x, atencion: 'dispersa' }));
  r.atencion = { dispersa: { params: mla(b.h, m) + indice, kv: { r: m.r, rope: m.rope, indice_d: id, elige: req(c.index_topk) } } };
  return r;
}

// Mistral Large 4: MLA sin rango bajo en Q, con índice en las 72 capas; algunas capas reusan el KV de otra
// (kv_source_layers) y el índice de la anterior (indexer_types = shared)
function mistralLarge4(c, b) {
  const { L, h } = b, m = formaMla(c, b), ih = req(c.index_n_heads), id = req(c.index_head_dim);
  const tiposMlp = Array.isArray(c.mlp_layer_types) ? c.mlp_layer_types : null;
  const densas = entero(c.first_k_dense_replace) || 0;
  const fuenteKv = Array.isArray(c.kv_source_layers) ? c.kv_source_layers : null;
  const indice = h * ih * id + h * id + h * ih;
  const E = req(c.n_routed_experts), ie = req(c.moe_intermediate_size);
  return {
    capas: Array.from({ length: L }, (_, i) => ({
      atencion: 'dispersa', moe: tiposMlp ? tiposMlp[i] === 'sparse' : i >= densas,
      kv_propio: fuenteKv ? fuenteKv[i] === i : true,
    })),
    atencion: { dispersa: { params: mla(h, { ...m, ql: null }) + indice, kv: { r: m.r, rope: m.rope, indice_d: id, elige: req(c.index_topk) } } },
    densa: mlp(h, b.I),
    moe: moeDeepseek(c, h, E, ie),
  };
}

// Amazon Ergo: Q, K y V juntos; MLP de dos matrices (sin puerta) en todo: la capa densa, los expertos y el compartido.
// Una capa de cada global_attention_every_n_layers ve todo; las demás, una ventana de local_attention_window.
function ergo(c, b) {
  const { L, h, q, g, d } = b, n = req(c.global_attention_every_n_layers), w = req(c.local_attention_window);
  const densas = entero(c.num_dense_blocks) || 0, E = req(c.num_experts);
  const p = gqa(h, q, g, d);
  return {
    capas: Array.from({ length: L }, (_, i) => ({ atencion: n && (i + 1) % n === 0 ? 'completa' : 'ventana', moe: i >= densas })),
    atencion: { completa: { params: p, kv: { g, d } }, ventana: { params: p, kv: { g, d, w } } },
    densa: mlp(h, entero(c.first_dense_intermediate_size) || b.I, 2),
    moe: { E, k: req(c.num_experts_per_tok), experto: mlp(h, req(c.moe_intermediate_size), 2), compartido: mlp(h, entero(c.shared_intermediate_size) || 0, 2), router: h * E, compartidos: 1 },
  };
}

// DeepSeek-V4: una sola cabeza de KV de head_dim; Q por rango bajo; O agrupada (o_groups × o_lora_rank). Cada capa
// comprime su KV (compress_ratios: 128 o 4) y las de razón 4 llevan además un índice. Todas son MoE.
function deepseekV4(c, b) {
  const { L, h, q } = b, d = req(c.head_dim), ql = req(c.q_lora_rank), rope = req(c.qk_rope_head_dim);
  const og = req(c.o_groups), ol = req(c.o_lora_rank), ih = req(c.index_n_heads), id = req(c.index_head_dim);
  const razones = Array.isArray(c.compress_ratios) ? c.compress_ratios : [];
  const nucleo = h * ql + ql * q * d + h * d + (q * d / og) * (og * ol) + og * ol * h;
  const compresor = (rz) => (rz === 4 ? 2 * h * 2 * d + (2 * h * 2 * id + h * ih + ql * ih * id) : rz ? 2 * h * d : 0);
  const E = req(c.n_routed_experts), ie = req(c.moe_intermediate_size);
  const tipo = (rz) => `comprimida_${rz}`;
  const atencion = {};
  for (const rz of new Set(razones.slice(0, L))) atencion[tipo(rz)] = { params: nucleo + compresor(rz), kv: { d, rope, razon: rz, ventana: req(c.sliding_window), indice_d: rz === 4 ? id : undefined } };
  return {
    capas: Array.from({ length: L }, (_, i) => ({ atencion: tipo(razones[i]), moe: true })),
    atencion,
    moe: moeDeepseek(c, h, E, ie),
  };
}

// Kimi K3: capas lineales (KDA) y MLA con puerta, según linear_attn_config (cuenta desde 1); MoE «latente»: cada experto
// trabaja en routed_expert_hidden_size (3,584) y no en el ancho (7,168), con una proyección de ida y vuelta por capa.
function kimiK3(c, b) {
  const { L, h } = b, la = c.linear_attn_config || {};
  const completas = new Set((Array.isArray(la.full_attn_layers) ? la.full_attn_layers : []).map((x) => x - 1));
  const nh = req(la.num_heads), hd = req(la.head_dim), kc = entero(la.short_conv_kernel_size) || 4;
  const ancho = nh * hd;
  const kda = 4 * h * ancho + ancho * h + h * nh + h * hd + hd * ancho + 3 * ancho * kc;   // q, k, v, g; o; b; f_a, f_b; conv
  const m = formaMla(c, b);
  const gmla = mla(h, m) + (c.mla_use_output_gate ? h * m.q * m.v : 0);
  const lat = entero(c.routed_expert_hidden_size) || h, ie = req(c.moe_intermediate_size), E = req(c.num_experts);
  const ns = entero(c.num_shared_experts) || 0, densas = entero(c.first_k_dense_replace) || 0;
  return {
    capas: Array.from({ length: L }, (_, i) => ({ atencion: completas.has(i) ? 'mla' : 'lineal', moe: i >= densas })),
    atencion: {
      mla: { params: gmla, kv: { r: m.r, rope: m.rope } },
      lineal: { params: kda, kv: { tipo: 'kda', cabezas: nh, dk: hd, dv: hd, estado: null } },
    },
    densa: mlp(h, b.I),
    moe: { E, k: entero(c.num_experts_per_token) || req(c.num_experts_per_tok), experto: mlp(lat, ie), compartido: mlp(h, ns * ie), router: h * E, extra: lat !== h ? 2 * h * lat : 0, latente: lat !== h ? lat : undefined, compartidos: ns },
  };
}

// ---------------------------------------------------------------------------------------------------------------------
// Contar: de la forma (la salida de una receta) a P, A y E. También sirve al camino 3 («a mano»).
export function contar(forma, { h, V, atada }) {
  const E = V * h * (atada ? 1 : 2);
  let atencion = 0, densas = 0, expertos = 0, fijoMoe = 0, activosMoe = 0;
  for (const capa of forma.capas) {
    const a = forma.atencion[capa.atencion];
    atencion += a.params;
    if (capa.moe) {
      const m = forma.moe;
      expertos += m.E * m.experto;
      fijoMoe += m.compartido + m.router + (m.extra || 0);
      activosMoe += m.k * m.experto;
    } else densas += forma.densa;
  }
  const P = atencion + densas + expertos + fijoMoe + E;
  const A = atencion + densas + fijoMoe + activosMoe + E;
  return { P, A, E, partes: { atencion, densas, expertos, fijo_moe: fijoMoe, tabla: E } };
}

// Los grupos de capas para el KV cache (la fase 2 los cuenta): cuántas capas de cada tipo guardan algo
export function gruposKv(forma) {
  const g = {};
  for (const capa of forma.capas) {
    if (capa.kv_propio === false) continue;                  // reusa el KV de otra capa (Mistral Large 4)
    const t = capa.atencion;
    if (!g[t]) g[t] = { tipo: t, capas: 0, ...forma.atencion[t].kv };
    g[t].capas++;
  }
  return Object.values(g);
}

// ---------------------------------------------------------------------------------------------------------------------
// La entrada: el texto pegado. Devuelve la ficha con el origen de cada campo, o lo que se pudo leer y por qué no más.
export function leerConfig(textoPegado, { declarado = null } = {}) {
  if (typeof textoPegado !== 'string' || !textoPegado.trim()) return { ok: false, error: 'vacio' };
  if (textoPegado.length > TOPE_BYTES) return { ok: false, error: 'grande', tope: TOPE_BYTES };
  let raw;
  try { raw = JSON.parse(textoPegado); } catch { return { ok: false, error: 'json' }; }
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return { ok: false, error: 'no_objeto' };
  return fichaDeConfig(raw, { declarado });
}

// desde el objeto ya leído (las pruebas y el catálogo lo usan así)
export function fichaDeConfig(raw, { declarado = null } = {}) {
  const c = texto(raw);
  const tipoModelo = typeof c.model_type === 'string' ? c.model_type : typeof raw.model_type === 'string' ? raw.model_type : null;
  const fam = tipoModelo && Object.prototype.hasOwnProperty.call(FAMILIAS, tipoModelo) ? FAMILIAS[tipoModelo] : null;
  const b0 = base(c);
  // head_dim: si falta, ancho ÷ cabezas
  const dCalc = !b0.d && b0.h && b0.q ? { valor: b0.h.valor / b0.q.valor, llave: null, contado: true } : null;
  const campos = {};
  const poner = (id, x, origen = 'config') => { if (x) campos[id] = { valor: x.valor, origen: x.contado ? 'contado' : origen, llave: x.llave || undefined }; };
  poner('capas', b0.L); poner('ancho', b0.h); poner('cabezas', b0.q); poner('kv', b0.g); poner('cabeza', b0.d || dCalc);
  poner('vocab', b0.V); poner('intermedio', b0.I); poner('contexto', b0.ctx);
  const atada = c.tie_word_embeddings === true;
  campos.atada = { valor: atada, origen: c.tie_word_embeddings === undefined ? 'supuesto' : 'config', llave: 'tie_word_embeddings' };
  const fmt = formato(c);
  const avisos = [];
  if (raw.auto_map || c.auto_map) avisos.push('codigo_propio');   // trae su propio código: el motor de inferencia lo tiene que soportar

  const faltan = ['capas', 'ancho', 'cabezas', 'vocab'].filter((k) => !campos[k]);
  const salida = { ok: true, familia: tipoModelo, nombre_familia: fam ? fam.nombre : null, campos, formato: fmt, avisos, faltan };
  if (!fam) return { ...salida, reconocida: false, porque: tipoModelo ? 'familia_desconocida' : 'sin_model_type' };
  if (faltan.length) return { ...salida, reconocida: false, porque: 'faltan_campos' };

  const b = { L: b0.L.valor, h: b0.h.valor, q: b0.q.valor, g: b0.g ? b0.g.valor : b0.q.valor, d: (b0.d || dCalc).valor, V: b0.V.valor, I: b0.I ? b0.I.valor : null };
  let forma;
  try { forma = fam.receta(c, b); } catch { return { ...salida, reconocida: false, porque: 'receta_fallo' }; }
  // una receta con un número que no se pudo leer (NaN, null) no da un total: no reconocida
  const conteo = contar(forma, { h: b.h, V: b.V, atada });
  if (![conteo.P, conteo.A, conteo.E].every((x) => Number.isFinite(x) && x > 0)) return { ...salida, reconocida: false, porque: 'faltan_campos' };

  const moe = forma.moe ? { expertos: forma.moe.E, por_token: forma.moe.k, compartidos: forma.moe.compartidos ?? (forma.moe.compartido ? 1 : 0), capas_densas: forma.capas.filter((x) => !x.moe).length, latente: forma.moe.latente } : null;
  const ficha = {
    ...salida, reconocida: true,
    P: conteo.P, A: conteo.A, E: conteo.E, partes: conteo.partes,
    moe, grupos_kv: gruposKv(forma),
    origen_P: 'contado', origen_A: 'contado',
  };
  // el cruce con lo que dice la model card (plan, sección 4): si difiere más de la tolerancia, se dice y manda lo declarado
  if (declarado && Number.isFinite(declarado) && declarado > 0) {
    const dif = Math.abs(conteo.P - declarado) / declarado;
    ficha.cruce = { declarado, diferencia: dif, cuadra: dif <= TOLERANCIA };
    if (!ficha.cruce.cuadra) { ficha.P = declarado; ficha.origen_P = 'declarado'; ficha.avisos.push('no_cuadra_con_la_card'); }
  }
  return ficha;
}

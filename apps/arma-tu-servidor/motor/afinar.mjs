// «¿Qué servidor necesito?», afinar con LoRA o QLoRA: la calculadora chica (docs/plan-calculadora-servidor.md, fase 5).
// Sin DOM y sin node:fs; lo llama motor/dimensionar.mjs con las tablas horneadas (T.lora: cada número con su hecho).
//
//   afinar(T, R, r, L, fuenteDe) → { k: la carga, escalones }
//
// La memoria de una GPU (GB):
//   pesos:        QLoRA (P − E) × 4.127 ÷ 8 + E × 2 (las capas lineales en NF4 con doble cuantización; las tablas de
//                 tokens, en 16 bits); LoRA en 16 bits, P × 2
//   entrenables:  N_t = r × capas × Σ (d_entrada + d_salida) de q, k, v, o, gate, up y down; × 16 bytes (Adam)
//   activaciones: sin gradient checkpointing, 34 × s × b × h por capa; con él, 2 × s × b × h por capa más una capa
//                 entera que se recalcula; más los logits en fp32 (4 × s × b × V). Con FlashAttention, sin la matriz de
//                 atención (el término 5as/h del artículo)
//   con n GPUs (FSDP): pesos y Adam se reparten; las activaciones no
// El tiempo: F = (4 + 2 × checkpointing) × A × D — ⅔ de 6·A·D (los pesos congelados no calculan su gradiente) más un
// paso hacia adelante si se recalcula — entre el FP16 de las GPUs × un MFU que es supuesto.
// Entrenar no pide N+1: si se cae, se reanuda desde el último checkpoint.
import * as WS from './workstation.mjs';

export function entrenables(C, rango) {
  const { h, i, L, q, kv, d } = C;
  const porCapa = 2 * (h + q * d) + 2 * (h + kv * d) + 3 * (h + i);
  return { porCapa, n: rango * L * porCapa };
}

export function memoria(T, R, M, C, n) {
  const Lr = T.lora, s = M.sizing;
  const P = s.P, E = s.Et;
  const pesos = R.metodo === 'lora' ? P * 2 : (P - E) * (Lr.nf4_bits / 8) + E * 2;
  const Nt = entrenables(C, R.rango).n;
  const opt = (Lr.adam * Nt) / 1e9;
  const sbh = R.seq * R.micro_lote * C.h, logits = (4 * R.seq * R.micro_lote * C.V) / 1e9;
  const act = (R.checkpointing ? 2 * C.L * sbh + Lr.act[0] * sbh : Lr.act[0] * C.L * sbh) / 1e9 + logits;
  const prog = R.programa_gb ?? M.sizing.prog ?? 2;
  const total = (pesos + opt) / n + act + prog;
  return { pesos, Nt, opt, act, logits, prog, total, sbh };
}

export function afinar(T, R, r, L, fuenteDe) {
  const Lr = T.lora, M = T.modelos[R.modelo], C = Lr.modelos[R.modelo];
  const k = { tarea: 'lora', modelo: R.modelo };
  if (!C) {
    const no = { descartado: 'lora_sin_modelo' };
    return { k, escalones: { jetson: no, compu: no, unificada: no, workstation: no, '4u': no, escala: no, racks: no } };
  }
  const vh = (id) => ({ tipo: 'hecho', hecho: id, url: Lr.urls[id] || null });
  k.D = L.cta('l_tokens', 'D = T_d × 10⁶ × e', { T_d: R.dataset_mtok, e: R.epocas }, R.dataset_mtok * 1e6 * R.epocas, 'tokens', fuenteDe('dataset_mtok'));
  k.F = L.cta('l_flops', R.checkpointing ? 'F = (4 + 2) × A × 10⁹ × D ÷ 10¹⁸' : 'F = 4 × A × 10⁹ × D ÷ 10¹⁸', { A: M.sizing.A, D: k.D }, (4 + (R.checkpointing ? 2 : 0)) * M.sizing.A * 1e9 * k.D / 1e18, '× 10¹⁸ FLOP', vh(Lr.hechos.flops));
  k.mem1 = memoria(T, R, M, C, 1);
  k.hibrido = Lr.hibridos.includes(R.modelo);

  const evalCfg = (c, vram, F16, n) => {
    const m = memoria(T, R, M, C, n);
    c.lora = { ...m, vram, F16, n };
    c.memoria_gb = m.total; c.vram_gb = vram;
    if (m.total > vram) c.fallas.push({ filtro: 'memoria', porque: 'no_cabe', usado_gb: m.total, total_gb: vram });
    if (!F16) { c.sin_medicion = ['tiempo_lora']; return c; }
    c.horas = k.F * 1e18 / (n * F16 * 1e12 * R.mfu) / 3600;
    c.metricas.plazo = { valor: c.horas, meta: R.plazo_h, margen: 1 - c.horas / R.plazo_h };
    if (c.horas > R.plazo_h) c.fallas.push({ filtro: 'metas', porque: 'plazo', valor: c.horas, meta: R.plazo_h });
    return c;
  };

  const escalones = { jetson: { descartado: 'sin_medicion_lora' }, unificada: { descartado: 'sin_medicion_lora' } };
  // tu compu: su tarjeta (la memoria) y, si está en gpus.json, su FP16 (el tiempo)
  const eq = R.tu_compu && R.tu_compu !== 'ninguna' ? T.compu.equipos[R.tu_compu] : null;
  if (!eq) escalones.compu = { descartado: 'no_tienes' };
  else {
    const g = eq.gpu ? T.gpus.gpus.find((x) => x.id === eq.gpu) : null;
    escalones.compu = { configs: [evalCfg({ equipo: R.tu_compu, etiqueta: R.tu_compu, gpu: eq.gpu, gpus: 1, copias: 1, fallas: [], metricas: {} }, eq.vram_gb, g ? g.fp16_tflops_denso : null, 1)] };
  }
  // la workstation: 1 o 2 tarjetas de la torre
  const cfgW = [];
  for (const [tid, t] of Object.entries(T.taller.tarjetas)) {
    const b = T.gpus.gpus.find((g) => g.id === (t.gpu || T.workstation.base_gpu[tid]));
    if (!b) continue;
    for (let n = 1; n <= T.workstation.max; n++) {
      const c = evalCfg({ gpu: tid, gpus: n, copias: n, etiqueta: `${n}×${tid}`, fallas: [], metricas: {}, precio: n * b.compra_usd }, t.vram_gb, t.F, n);
      // la luz de la torre: en la pared (15 A) o en un circuito dedicado (20 A), como en el chat
      const est = { tarjeta: tid, gpus: n, posicion: 'separadas', circuito: 'pared', microondas: false };
      const pared = WS.luz(T.taller, est), ded = WS.luz(T.taller, { ...est, circuito: 'dedicado' });
      c.luz = { w: pared.torre_w, amp: pared.amp, pared: pared.veredicto, dedicado: ded.veredicto };
      if (pared.veredicto !== 'se_enchufa') {
        if (ded.veredicto === 'se_enchufa') c.requisito = 'circuito_dedicado';
        else c.fallas.push({ filtro: 'lugar', porque: 'luz', amp: pared.amp });
      }
      cfgW.push(c);
    }
  }
  escalones.workstation = { configs: cfgW.sort((a, b) => a.precio - b.precio || a.gpus - b.gpus) };
  // el 4U: 1 a 4 tarjetas de servidor
  const Q = T.cuatro_u, cfg4 = [];
  for (const id of Q.gpus) {
    const g = T.gpus.gpus.find((x) => x.id === id);
    for (let n = 1; n <= Q.max; n++) {
      const c = evalCfg({ gpu: id, gpus: n, copias: n, etiqueta: `${n}×${id}`, fallas: [], metricas: {}, precio: n * g.compra_usd + Q.chasis_usd }, g.vram_gb, g.fp16_tflops_denso, n);
      const w = n * g.potencia_w + Q.resto_w, amp = w / (Q.pared.v * Q.fp);
      c.luz = { w, amp, cabe_pared: amp <= Q.regla * Q.pared.breaker, v: Q.pared.v, fp: Q.fp, regla: Q.regla, breaker: Q.pared.breaker, gpu_w: g.potencia_w, resto_w: Q.resto_w };
      if (!c.luz.cabe_pared && R.lugar === 'oficina') c.requisito = 'cuarto';
      cfg4.push(c);
    }
  }
  escalones['4u'] = { configs: cfg4.sort((a, b) => a.precio - b.precio || a.gpus - b.gpus) };
  // la escala: el servidor de 8 B200
  const D = T.escala, gb = T.gpus.gpus.find((g) => g.vram_gb === D.b200.vram_gb && g.ancho_banda_gbs === D.b200.bw);
  if (gb) {
    const c = evalCfg({ gpu: gb.id, gpus: D.gpus, copias: D.gpus, etiqueta: `${D.gpus}×${gb.id}`, fallas: [], metricas: {}, precio: D.gpus * gb.compra_usd, requisito: 'centro_de_datos' }, gb.vram_gb, gb.fp16_tflops_denso, D.gpus);
    escalones.escala = { configs: [c] };
  } else escalones.escala = { descartado: 'sin_datos_modelo' };
  escalones.racks = { descartado: 'desde_cero' };
  return { k, escalones };
}

export function cuentasLora(T, R, k, c, elegido, L) {
  const Lr = T.lora, M = T.modelos[R.modelo], C = Lr.modelos[R.modelo], x = c.lora;
  if (!x) return;
  const vh = (id) => ({ tipo: 'hecho', hecho: id, url: Lr.urls[id] || null });
  const s = M.sizing;
  if (R.metodo === 'lora') L.cta('l_pesos', 'W = P × 2', { P: s.P }, x.pesos, 'GB', { tipo: 'calculadora', calc: 'sizing' });
  else L.cta('l_pesos', 'W = (P − E) × b ÷ 8 + E × 2', { P: s.P, E: s.Et, b: Lr.nf4_bits }, x.pesos, 'GB', vh(Lr.hechos.nf4), { aviso: 'qlora_tablas' });
  L.cta('l_entrenables', 'N_t = r × L × (2 × (h + q × d) + 2 × (h + g × d) + 3 × (h + i))', { r: R.rango, L: C.L, h: C.h, q: C.q, d: C.d, g: C.kv, i: C.i }, x.Nt, 'parámetros', vh(Lr.hechos.lora), k.hibrido ? { aviso: 'lora_hibrido' } : {});
  L.cta('l_adam', 'M_opt = 16 × N_t ÷ 10⁹', { N_t: x.Nt }, x.opt, 'GB', vh(Lr.hechos.adam));
  if (R.checkpointing) L.cta('l_act', 'M_act = (2 × L × s × b × h + 34 × s × b × h + 4 × s × b × V) ÷ 10⁹', { L: C.L, s: R.seq, b: R.micro_lote, h: C.h, V: C.V }, x.act, 'GB', vh(Lr.hechos.act), { aviso: 'activaciones_aprox' });
  else L.cta('l_act', 'M_act = (34 × L × s × b × h + 4 × s × b × V) ÷ 10⁹', { L: C.L, s: R.seq, b: R.micro_lote, h: C.h, V: C.V }, x.act, 'GB', vh(Lr.hechos.act), { aviso: 'activaciones_aprox' });
  if (x.n > 1) L.cta('l_mem', 'M = (W + M_opt) ÷ n + M_act + M_prog', { W: x.pesos, M_opt: x.opt, n: x.n, M_act: x.act, M_prog: x.prog }, x.total, 'GB', { tipo: 'regla' }, { meta: x.vram });
  else L.cta('l_mem', 'M = W + M_opt + M_act + M_prog', { W: x.pesos, M_opt: x.opt, M_act: x.act, M_prog: x.prog }, x.total, 'GB', { tipo: 'regla' }, { meta: x.vram });
  if (c.horas !== undefined) L.cta('l_horas', 't = F × 10¹⁸ ÷ (n × F_16 × 10¹² × MFU) ÷ 3600', { F: k.F, n: x.n, F_16: x.F16, MFU: R.mfu }, c.horas, 'h', { tipo: 'equipo', fuente: 'gpus' }, { meta: R.plazo_h, aviso: 'mfu_supuesto' });
}

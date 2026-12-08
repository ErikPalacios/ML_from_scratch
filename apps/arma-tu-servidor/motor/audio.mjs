// «¿Qué servidor necesito?», transcribir audio por lote (docs/plan-calculadora-servidor.md, fase 5). Sin DOM y sin
// node:fs; lo llama motor/dimensionar.mjs con las tablas horneadas (T.audio: cada número con su hecho).
//
//   audio(T, R, r, L, fuenteDe) → { k: la carga, escalones }   (la regla de selección la aplica dimensionar)
//
// Lo que se cuida:
//   - El RTFx (horas de audio por hora de GPU) es una BANDA, no una medición: los 200× publicados de large-v3-turbo en
//     una A100 se escalan por el ancho de banda (la cota baja) y por el FP16 (la alta), como la ficha de la financiera
//     (85–232× en la L40S). Se dimensiona con la cota baja; la semana 1 del piloto la reemplaza por la medida.
//   - Saber quién habla (diarización con pyannote) puede pesar más que transcribir: 31 s por hora de audio en una H100,
//     escalados a cada GPU igual que Whisper. Con la grabación en estéreo (un canal por persona) no hace falta.
//   - Un volumen chico cabe en CPU con faster-whisper (el modelo small, la tabla de su README): es la salida honesta.
//   - La noche: horas = A × k_pico × (1 ÷ RTFx + 1 ÷ RTFx_d) ÷ n, contra la ventana; con N+1, una noche normal con una
//     GPU menos.
import * as WS from './workstation.mjs';

// la banda de una GPU a partir de la de referencia: × su ancho de banda y × su FP16 (la menor es la cota baja)
export function banda(base, ref, bw, F) {
  const kb = bw / ref.bw, kf = F ? F / ref.F : kb;
  return { lo: base * Math.min(kb, kf), hi: base * Math.max(kb, kf), kb, kf };
}

export function audio(T, R, r, L, fuenteDe) {
  const A = T.audio;
  const fA = (id) => A.fuentes[id];
  const k = { tarea: 'audio', audio_h: R.audio_dia, ventana_h: R.ventana_h, factor_pico: R.factor_pico, diarizar: !!R.diarizar };
  k.pico_h = L.cta('a_pico', 'A_p = A × k_pico', { A: R.audio_dia, k_pico: R.factor_pico }, R.audio_dia * R.factor_pico, 'h', fuenteDe('factor_pico'));
  const n1 = R.caida === 'n1';

  // horas de la noche con n equipos de RTFx R (y, si se diariza, RTFx_d)
  const horas = (aud, rt, rd, n) => (aud * (1 / rt + (k.diarizar ? 1 / rd : 0))) / n;
  const evalUno = (c, rt, rd, n) => {
    c.audio = { rtfx: rt, rtfx_d: rd, n };
    c.noche_h = horas(R.audio_dia, rt.lo, rd && rd.lo, n);
    c.noche_pico_h = horas(k.pico_h, rt.lo, rd && rd.lo, n);
    c.noche_pico_alta_h = horas(k.pico_h, rt.hi, rd && rd.hi, n);
    c.metricas.ventana = { valor: c.noche_pico_h, meta: R.ventana_h, margen: 1 - c.noche_pico_h / R.ventana_h };
    if (c.noche_pico_h > R.ventana_h) c.fallas.push({ filtro: 'metas', porque: 'ventana', valor: c.noche_pico_h, meta: R.ventana_h });
    if (n1) {
      if (n < 2) c.fallas.push({ filtro: 'n1', porque: 'una_sola' });
      else {
        c.noche_caida_h = horas(R.audio_dia, rt.lo, rd && rd.lo, n - 1);
        if (c.noche_caida_h > R.ventana_h) c.fallas.push({ filtro: 'n1', porque: 'ventana_con_una_caida', valor: c.noche_caida_h });
      }
    }
    return c;
  };
  // una GPU: la banda de Whisper (de la A100) y la de pyannote (de la H100)
  const bandas = (bw, F) => ({ rt: banda(A.rtfx_a100, A.a100, bw, F), rd: banda(3600 / A.diar_h100_s, A.h100, bw, F) });
  const memoria = (c, vram) => {
    c.memoria_gb = A.whisper_gb; c.vram_gb = vram;
    if (A.whisper_gb > vram) c.fallas.push({ filtro: 'memoria', porque: 'no_cabe' });
  };

  const escalones = {};
  const sinMedicion = { descartado: 'sin_medicion_audio' };
  escalones.jetson = sinMedicion;
  // la CPU: faster-whisper con el modelo small (sin lote: la cota baja; con batch_size=8: la alta)
  const cpu = { lo: A.cpu.audio_s / A.cpu.s, hi: A.cpu.audio_s / A.cpu.s_lote };
  escalones.compu = n1 ? { descartado: 'caja_sola' } : {
    configs: [(() => {
      const c = { equipo: 'cpu', etiqueta: 'cpu', gpus: 0, copias: 1, fallas: [], metricas: {}, sin_medicion: ['modelo_small'] };
      if (k.diarizar) { c.fallas.push({ filtro: 'medicion', porque: 'sin_diarizacion_cpu' }); c.audio = { rtfx: cpu, n: 1 }; return c; }
      return evalUno(c, cpu, null, 1);
    })()],
  };
  escalones.unificada = sinMedicion;

  // la workstation: 1 o 2 tarjetas de la torre (con su luz, como en el chat)
  const DT = T.taller, cfgW = [];
  if (n1) escalones.workstation = { descartado: 'caja_sola' };
  else {
    for (const [tid, t] of Object.entries(DT.tarjetas)) {
      const b = T.gpus.gpus.find((g) => g.id === (t.gpu || T.workstation.base_gpu[tid]));
      if (!b) continue;
      for (let n = 1; n <= T.workstation.max; n++) {
        const c = { gpu: tid, gpus: n, copias: n, etiqueta: `${n}×${tid}`, fallas: [], metricas: {}, precio: n * b.compra_usd };
        const { rt, rd } = bandas(t.bw, t.F);
        memoria(c, t.vram_gb);
        evalUno(c, rt, rd, n);
        const est = { tarjeta: tid, gpus: n, posicion: 'separadas', circuito: 'pared', microondas: false };
        const pared = WS.luz(DT, est), ded = WS.luz(DT, { ...est, circuito: 'dedicado' });
        c.luz = { w: pared.torre_w, amp: pared.amp, pared: pared.veredicto, dedicado: ded.veredicto };
        if (pared.veredicto !== 'se_enchufa') {
          if (ded.veredicto === 'se_enchufa') c.requisito = 'circuito_dedicado';
          else c.fallas.push({ filtro: 'lugar', porque: 'luz', amp: pared.amp });
        }
        cfgW.push(c);
      }
    }
    escalones.workstation = { configs: cfgW.sort((a, b) => a.gpus - b.gpus || a.precio - b.precio) };
  }

  // el 4U: 1 a 4 tarjetas de servidor
  const Q = T.cuatro_u, cfg4 = [];
  for (const id of Q.gpus) {
    const g = T.gpus.gpus.find((x) => x.id === id);
    for (let n = 1; n <= Q.max; n++) {
      const c = { gpu: id, gpus: n, copias: n, etiqueta: `${n}×${id}`, fallas: [], metricas: {}, precio: n * g.compra_usd + Q.chasis_usd };
      const { rt, rd } = bandas(g.ancho_banda_gbs, g.fp16_tflops_denso);
      memoria(c, g.vram_gb);
      evalUno(c, rt, rd, n);
      const w = n * g.potencia_w + Q.resto_w, amp = w / (Q.pared.v * Q.fp);
      c.luz = { w, amp, cabe_pared: amp <= Q.regla * Q.pared.breaker, v: Q.pared.v, fp: Q.fp, regla: Q.regla, breaker: Q.pared.breaker, gpu_w: g.potencia_w, resto_w: Q.resto_w };
      if (!c.luz.cabe_pared && R.lugar === 'oficina') c.requisito = 'cuarto';
      cfg4.push(c);
    }
  }
  escalones['4u'] = { configs: cfg4.sort((a, b) => a.precio - b.precio || a.gpus - b.gpus) };
  escalones.escala = { descartado: 'audio_escala' };
  escalones.racks = { descartado: 'audio_escala' };
  k.cpu = cpu;
  k.fuentes = { rtfx: fA('rtfx_a100'), diar: fA('diar_h100_s'), cpu: fA('cpu'), whisper: fA('whisper_gb') };
  return { k, escalones };
}

// las cuentas del equipo elegido
export function cuentasAudio(T, R, k, c, elegido, L) {
  const A = T.audio, a = c.audio;
  if (!a) return;
  const gpu = { tipo: 'equipo', fuente: 'gpus' };
  if (c.equipo === 'cpu') {
    L.cta('a_rtfx_cpu', 'RTFx = t_audio ÷ t_cpu', { t_audio: A.cpu.audio_s, t_cpu: A.cpu.s }, a.rtfx.lo, '', k.fuentes.cpu, { aviso: 'whisper_small_cpu' });
    L.cta('a_rtfx_cpu_lote', 'RTFx′ = t_audio ÷ t_cpu,8', { t_audio: A.cpu.audio_s, 't_cpu,8': A.cpu.s_lote }, a.rtfx.hi, '', k.fuentes.cpu);
  } else {
    const b = a.rtfx;
    L.cta('a_rtfx', 'RTFx = R_A100 × min(B ÷ B_A100, F ÷ F_A100)', { R_A100: A.rtfx_a100, B: b.kb * A.a100.bw, B_A100: A.a100.bw, F: b.kf * A.a100.F, F_A100: A.a100.F }, b.lo, '', k.fuentes.rtfx, { aviso: 'rtfx_banda' });
    L.cta('a_rtfx_alta', 'RTFx′ = R_A100 × max(B ÷ B_A100, F ÷ F_A100)', { R_A100: A.rtfx_a100, B: b.kb * A.a100.bw, B_A100: A.a100.bw, F: b.kf * A.a100.F, F_A100: A.a100.F }, b.hi, '', gpu);
    if (k.diarizar) L.cta('a_diar', 'RTFx_d = 3600 ÷ t_H100 × min(B ÷ B_H100, F ÷ F_H100)', { t_H100: A.diar_h100_s, B: a.rtfx_d.kb * A.h100.bw, B_H100: A.h100.bw, F: a.rtfx_d.kf * A.h100.F, F_H100: A.h100.F }, a.rtfx_d.lo, '', k.fuentes.diar, { aviso: 'diarizar_pesa' });
    L.cta('a_memoria', 'M = M_Whisper', { M_Whisper: A.whisper_gb }, A.whisper_gb, 'GB', k.fuentes.whisper, { meta: c.vram_gb });
  }
  const f = k.diarizar ? 'h = A_p × (1 ÷ RTFx + 1 ÷ RTFx_d) ÷ n' : 'h = A_p ÷ RTFx ÷ n';
  const v = k.diarizar ? { A_p: k.pico_h, RTFx: a.rtfx.lo, RTFx_d: a.rtfx_d.lo, n: a.n } : { A_p: k.pico_h, RTFx: a.rtfx.lo, n: a.n };
  L.cta('a_noche', f, v, c.noche_pico_h, 'h', { tipo: 'regla' }, { meta: R.ventana_h });
  if (c.noche_caida_h !== undefined) L.cta('a_caida', k.diarizar ? 'h′ = A × (1 ÷ RTFx + 1 ÷ RTFx_d) ÷ (n − 1)' : 'h′ = A ÷ RTFx ÷ (n − 1)', k.diarizar ? { A: R.audio_dia, RTFx: a.rtfx.lo, RTFx_d: a.rtfx_d.lo, n: a.n } : { A: R.audio_dia, RTFx: a.rtfx.lo, n: a.n }, c.noche_caida_h, 'h', { tipo: 'regla' }, { meta: R.ventana_h });
  if (c.luz && c.luz.v && elegido === '4u') L.cta('luz', 'I = (n × W_GPU + W_resto) ÷ (V × fp)', { n: c.gpus, W_GPU: c.luz.gpu_w, W_resto: c.luz.resto_w, V: c.luz.v, fp: c.luz.fp }, c.luz.amp, 'A', { tipo: 'equipo', equipo: 'enchufalo' }, { meta: c.luz.regla * c.luz.breaker });
}

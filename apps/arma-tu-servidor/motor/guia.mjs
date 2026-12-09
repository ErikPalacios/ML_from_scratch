// «¿Qué servidor necesito?», la guía (docs/plan-calculadora-servidor.md, sección 6 y fase 7): no es un manual de BIOS,
// drivers y vLLM (se pudriría cada mes y alguien lo seguiría sin probarlo). Es un índice más las pruebas de aceptación:
//   - las partes de referencia del escalón que salió, con su precio y la fecha del precio (gpus.json y equipos.json,
//     que son de Sensei, y las fichas de los simuladores);
//   - el índice de lo que la app ya tiene verificado: el armado físico («Ármala», la lista completa de piezas,
//     «Conéctalo»), las estaciones del Dojo con el software probado y la documentación del fabricante, «vigente al» la
//     fecha en que se revisó cada enlace;
//   - las pruebas de aceptación con TUS números: cada una con su umbral (de tus respuestas), cómo medirla y lo que espera
//     la calculadora. Salen del plan de la prueba de carga y del criterio de velocidad de la ficha del despacho (la
//     lección «Pruebas de carga y benchmarks honestos»), de «Enchúfalo», de «El cuarto» y del DGX.
// Sin DOM y sin node:fs: lo usan tools/prueba.mjs, el build (la guía de los típicos, para verla sin JavaScript) y la
// página /calculadora/guia/ en el navegador. Ningún número propio: todos salen de T (T.guia, horneada por
// tools/datos.mjs) o de lo que devolvió dimensionar().
import { comunesDe } from './dimensionar.mjs';
import { evaluar } from '../vendor/ia-privada/evaluar.mjs';
import { autonomiaMin } from './cuarto.mjs';

// ---------------------------------------------------------------- de la URL a las respuestas
// El enlace permanente de la calculadora lleva solo lo que se apartó del típico («?tarea=rag&personas=150»). Aquí se
// lee con el tipo de cada pregunta (un número, sí/no u opción); lo que no es una pregunta se ignora. Devuelve las
// respuestas para dimensionar() y cuáles cambiaste («tuyas»).
export function deConsulta(T, search) {
  const p = new URLSearchParams(search || '');
  const tareaQ = T.comunes.find((q) => q.id === 'tarea');
  const tarea = p.has('tarea') && T.tareas[p.get('tarea')] ? p.get('tarea') : tareaQ.tipico;
  const qs = [...comunesDe(T, tarea), ...(T.tareas[tarea] || [])];
  const r = { tarea }, tuyas = [];
  for (const q of qs) {
    if (q.id === 'tarea' || !p.has(q.id)) continue;
    const s = p.get(q.id);
    let v;
    if (q.tipo === 'si_no') v = s === '1' || s === 'true';
    else if (q.tipo === 'numero') { v = Number(s); if (s.trim() === '' || !Number.isFinite(v) || v < 0) continue; }
    else {
      // una opción: solo las que existen (el modelo, tu compu y las listas de cada pregunta)
      const ok = q.id === 'modelo' || q.id === 'modelo_vlm' ? !!T.modelos[s] : q.id === 'tu_compu' ? s === 'ninguna' || !!(T.compu.equipos || {})[s] : !q.opciones || q.opciones.includes(s);
      if (!ok) continue;
      v = s;
    }
    r[q.id] = v;
    if (v !== q.tipico) tuyas.push(q.id);
  }
  return { r, tuyas };
}

// ---------------------------------------------------------------- las partes de referencia
const gpuDe = (T, id) => T.gpus.gpus.find((g) => g.id === id) || null;
const precioGpu = (T, id) => {
  const g = gpuDe(T, id);
  if (!g || !g.compra_usd) return { usd: null, fuente: null };
  const f = (g.compra_detalle && g.compra_detalle.fuente) || g.fuente || {};
  return { usd: g.compra_usd, fuente: { url: f.url || null, fecha: f.consultado || T.gpus.actualizado || null } };
};
// el servidor armado de un integrador (equipos.json) con esa GPU y esas tarjetas, si lo hay
const integrador = (T, gpu, gpus) => (T.guia.integradores || []).find((s) => s.gpu === gpu && s.gpus === gpus) || null;

function partes(T, x) {
  const m = x.mejor, e = x.elegido, k = x.carga || {}, R = x.respuestas || {};
  const filas = [];
  const fila = (o) => { filas.push({ n: 1, usd: null, fuente: null, ...o, total: o.usd !== null && o.usd !== undefined ? (o.n || 1) * o.usd : null }); };
  if (!m || !e) return { filas, total: null, sim: null };
  const vis = k.tarea === 'vision';
  let sim = null;
  if (e === 'jetson' || (vis && m.vision && m.vision.eq && T.guia.jetson[m.vision.eq])) {
    const id = e === 'jetson' ? m.equipo : m.vision.eq, J = T.guia.jetson[id];
    fila({ id: 'jetson', equipo: id, usd: J ? J.usd : null, fuente: J ? J.fuente : null });
    sim = 'jetson';
  } else if (e === 'compu') {
    fila({ id: 'tu_compu', equipo: m.equipo });
    sim = 'tu-compu';
  } else if (e === 'unificada') {
    const q = (T.unificada.equipos[m.equipo] || {}).gpu, p = precioGpu(T, q);
    fila({ id: 'caja', equipo: m.equipo, ...p });
    sim = 'memoria-unificada';
  } else if (e === 'workstation') {
    const t = T.taller.tarjetas[m.gpu] || {}, base = t.gpu || T.workstation.base_gpu[m.gpu], p = precioGpu(T, base);
    fila({ id: 'gpu', tarjeta: m.gpu, gpu: base, n: m.gpus, ...p, supuesto: !t.gpu });
    fila({ id: 'resto_torre' });
    sim = 'la-torre';
  } else if (e === '4u') {
    const p = precioGpu(T, m.gpu);
    fila({ id: 'gpu', gpu: m.gpu, n: m.gpus, ...p });
    fila({ id: 'chasis', usd: T.cuatro_u.chasis_usd, fuente: T.guia.chasis });
    const s = integrador(T, m.gpu, m.gpus);
    if (s) fila({ id: 'integrador', nombre: s.nombre, usd: s.usd, fuente: s.fuente, alternativa: true });
    sim = 'servidor-de-rack';
  } else if (e === 'escala') {
    const p = precioGpu(T, m.gpu);
    fila({ id: 'gpu_implicita', gpu: m.gpu, n: m.gpus, ...p });
    const s = integrador(T, m.gpu, m.gpus);
    if (s) fila({ id: 'integrador', nombre: s.nombre, usd: s.usd, fuente: s.fuente, alternativa: true });
    sim = 'dgx-por-dentro';
  } else if (e === 'racks') {
    const s = integrador(T, m.gpu, T.fila.gpus_nodo);
    if (s) fila({ id: 'nodos', nombre: s.nombre, n: m.nodos, usd: s.usd, fuente: s.fuente });
    else fila({ id: 'gpu_implicita', gpu: m.gpu, n: m.gpus, ...precioGpu(T, m.gpu) });
    fila({ id: 'resto_fila', gabinetes: m.gabinetes });
    sim = 'fila-de-racks';
  }
  // visión: las cámaras y el disco de la grabación (sin precio en la app: se dice)
  if (vis) {
    if (e === '4u' && filas[0] && filas[0].id === 'gpu') sim = 'vision';
    fila({ id: 'camaras', n: Math.round(k.camaras) });
    if (k.disco_tb) fila({ id: 'disco', tb: k.disco_tb, dias: R.dias });
    sim = 'vision';
  }
  const conPrecio = filas.filter((f) => !f.alternativa && f.total !== null);
  return { filas, total: conPrecio.length ? conPrecio.reduce((a, f) => a + f.total, 0) : null, sim };
}

// ---------------------------------------------------------------- el índice de lo verificado
const TEXTO = ['chat', 'rag', 'documentos', 'agentes', 'codigo', 'vlm'];
function indice(T, x) {
  const G = T.guia, e = x.elegido, k = x.carga || {}, t = k.tarea, m = x.mejor || {};
  const api = x.principal === 'api', renta = x.principal === 'renta';
  // el armado físico: el del escalón (visión, el suyo) y, con el cuarto o el circuito dedicado, «Conéctalo» y el cuarto
  const arm = [...((t === 'vision' ? G.armado.vision : G.armado[e]) || [])];
  if (t === 'vision' && e === '4u') arm.push(...G.armado['4u'].filter((a) => a.sim !== 'servidor-de-rack' || a.ancla === 'lista-completa'));
  if (m.requisito === 'circuito_dedicado' && !arm.some((a) => a.sim === 'enchufalo')) arm.push(...G.armado.conectalo);
  const armado = arm.filter((a, i) => arm.findIndex((b) => b.id === a.id) === i);
  // las estaciones del Dojo: el software probado de cada camino
  const caja = ['jetson', 'compu', 'unificada'].includes(e);
  const ids = [];
  if (TEXTO.includes(t)) ids.push(...(caja ? G.dojo_por.caja : G.dojo_por.servidor));
  if (t === 'rag') ids.push(...G.dojo_por.rag);
  if (t === 'vision') ids.push(...G.dojo_por.vision);
  if (t === 'lora') ids.push(...G.dojo_por.lora);
  if (t === 'audio') ids.push(...G.dojo_por.audio);
  if (api && !ids.length) ids.push(...G.dojo_por.servidor);
  const dojo = [...new Set(ids)].map((id) => G.dojo.find((d) => d.id === id)).filter(Boolean);
  // la documentación del fabricante, «vigente al» la fecha en que se revisó
  const d = [];
  const gpuLinux = ['workstation', '4u', 'escala', 'racks'].includes(e) && !(t === 'audio' && !m.gpu);
  if (e === 'jetson' || (t === 'vision' && m.vision && T.guia.jetson[m.vision.eq])) d.push('jetpack');
  else if (gpuLinux) d.push('driver', 'container_toolkit', 'nvidia_smi');
  if (TEXTO.includes(t)) {
    if (caja) d.push('llamacpp_build', 'llamacpp_server');
    else d.push('vllm_gpu', 'vllm_serve');
    d.push('vllm_bench');
    if (['4u', 'escala', 'racks'].includes(e)) d.push('litellm', 'dcgm_exporter', 'dcgm_diag');
  }
  if (t === 'vision') d.push('deepstream', 'ultralytics_trt');
  if (t === 'audio') { d.push('faster_whisper'); if ((x.respuestas || {}).diarizar) d.push('pyannote'); }
  if (t === 'lora') d.push('peft_quant', 'bitsandbytes');
  if (e === '4u' && !api && !renta) d.push('nut_upsmon');
  if (e === 'escala' || e === 'racks') d.push('dgx_b200');
  if (api && !d.includes('vllm_bench')) d.push('vllm_bench');
  const docs = [...new Set(d)].map((id) => G.docs.find((x2) => x2.id === id)).filter(Boolean);
  return { armado, dojo, docs };
}

// ---------------------------------------------------------------- las pruebas de aceptación
// Cada una: { id, vars (los números del umbral y de cómo medirla), esperado: { valor, cuenta } (lo que dice la
// calculadora y la cuenta de la memoria de donde sale), pasa (si la cuenta dice que pasa: true, false o null si no hay
// cuenta), con: [ids de la documentación o del Dojo] }
function pruebas(T, x) {
  const G = T.guia, P = G.prueba, k = x.carga || {}, m = x.mejor, e = x.elegido, R = x.respuestas || {};
  const out = [];
  const cta = Object.fromEntries((x.cuentas || []).map((c) => [c.id, c]));
  const esperado = (valor, cuenta) => (valor === null || valor === undefined || !Number.isFinite(valor) ? null : { valor, cuenta: cta[cuenta] ? cuenta : null });
  const add = (id, vars, esp = null, pasa = null, con = []) => out.push({ id, vars, esperado: esp, pasa, con });
  const t = k.tarea, api = x.principal === 'api', renta = x.principal === 'renta';
  if (!m && !api && !renta) return out;
  const mt = (m && m.metricas) || {};

  // la prueba de carga abierta (Poisson) a tu hora pico: cuántas peticiones y cuánto dura (la calculadora «¿Cuántas
  // peticiones para un percentil estable?» de IA Privada); a tasas bajas, las que caben en una jornada
  const cargaAbierta = (lam) => {
    let n = P.n, porJornada = false;
    if (n / lam > P.jornada_h * 3600) { n = Math.max(Math.round(lam * P.jornada_h * 3600), 1); porJornada = true; }
    const v = evaluar(T.calc.p95, { qq: P.percentil, n, lam }).valores;
    return { n, porJornada, min: n / lam / 60, horas: n / lam / 3600, banda: 100 * v.m, nmin: v.nmin, alcanza: n >= v.nmin, jornadas: Math.ceil(v.nmin / n) };
  };

  const texto = TEXTO.includes(t);
  if (texto && !k.lote) {
    // la API: la misma prueba contra su endpoint
    const lam = m && m.lam ? m.lam : cta.llegadas ? cta.llegadas.valor : null;
    if (lam) {
      const c = cargaAbierta(lam);
      const vars = { meta: k.ttft, lam, lam_h: lam * 3600, n: c.n, min: c.min, horas: c.horas, rep: P.repeticiones, cal: P.calentamiento, banda: c.banda, nmin: c.nmin, jornadas: c.jornadas, prompt: k.Np, resp: k.No, var: P.variacion, jornada: P.jornada_h };
      const espT = api ? null : m.ttft_p95 !== undefined && m.ttft_p95 !== null ? esperado(m.ttft_p95, 'ttft') : null;
      add(api ? (c.porJornada ? 'api_ttft_jornada' : 'api_ttft') : c.porJornada ? (c.alcanza ? 'ttft_p95_jornada' : 'ttft_p95_dias') : 'ttft_p95', vars, espT, espT ? espT.valor <= k.ttft : null, ['vllm_bench', 'd:vllm']);
    }
    if (!api && m && mt.velocidad) {
      const conv = Math.max(1, Math.ceil(m.a_la_vez || 1));
      add('tok_s_n', { c: conv, v: k.v, tpot: 1000 / k.v, rep: P.repeticiones }, esperado(mt.velocidad.valor, 'velocidad'), mt.velocidad.valor >= k.v, ['vllm_bench', 'd:vllm']);
    }
    // tumbar una copia: con N+1, sus números (la capacidad que queda y el TTFT p95 con una caída); sin N+1, que el
    // servicio siga contestando con las que quedan (dijiste que se puede caer: se acepta que vaya más lento)
    if (!api && m && m.copias > 1) {
      if (R.caida === 'n1' && Number.isFinite(m.ttft_caida)) add('tumbar_una', { copias: m.copias, quedan: m.copias - 1, lam_h: (m.lam || 0) * 3600, lugares: m.lugares_caida, c: m.a_la_vez, meta: k.ttft }, esperado(m.ttft_caida, 'ttft_caida'), m.ttft_caida <= k.ttft, ['d:observabilidad', 'litellm']);
      else add('tumbar_una_sin_n1', { copias: m.copias, quedan: m.copias - 1 }, null, null, ['d:observabilidad', 'litellm']);
    }
  }
  if (texto && k.lote && m) {
    add('ventana', { h: k.lote.ventana_h, trabajos: k.lote.trabajos, factor: k.lote.factor_pico }, esperado(m.noche_pico_h, 'noche'), m.noche_pico_h <= k.lote.ventana_h, ['d:vllm']);
    if (R.caida === 'n1' && Number.isFinite(m.noche_caida_h)) add('ventana_caida', { h: k.lote.ventana_h, copias: m.copias, quedan: m.copias - 1 }, esperado(m.noche_caida_h, 'noche'), m.noche_caida_h <= k.lote.ventana_h);
  }
  if (t === 'vlm' && k.vlm) add('tokens_imagen', { paginas: R.paginas }, esperado(k.vlm.tokens, 'vlm_tokens'), null);
  if (e === 'jetson' && texto) add('prefill_jetson', { prompt: k.Np95, meta: k.ttft }, null, null, ['jetpack']);

  // visión: todas las cámaras sin perder cuadros, la latencia, la red y el disco
  if (t === 'vision' && m) {
    const d = mt.decodificar, i = mt.inferir, l = mt.latencia;
    // (en visión, «valor» es lo que pide tu carga y «meta», lo que da el equipo: la lectura «da X» de la página)
    if (d && i) add('v_sin_perder', { cam: Math.round(k.camaras), fps_cam: R.fps_cam, fps: k.fps, dec: d.valor, dec_cap: d.meta, inf: i.valor, inf_cap: i.meta, min: G.prueba.vision_min }, null, d.valor <= d.meta && i.valor <= i.meta, ['deepstream']);
    if (l) add('v_latencia', { meta: l.meta }, esperado(l.valor, 'v_latencia'), l.valor <= l.meta, ['deepstream']);
    if (k.red !== undefined && k.red !== null) add('v_red', { red: R.red_mbps }, esperado(k.red, 'v_red'), k.red <= R.red_mbps);
    if (k.disco_tb) add('v_disco', { dias: R.dias, tb: k.disco_tb }, esperado(k.disco_tb, 'v_disco'), null);
  }
  // audio por lote: el RTFx con tus grabaciones, la noche del día pico y, con N+1, con una GPU caída
  if (t === 'audio' && m) {
    const lo = cta.a_rtfx ? cta.a_rtfx.valor : cta.a_rtfx_cpu ? cta.a_rtfx_cpu.valor : null;
    if (lo !== null) add('a_rtfx', { lo, hi: cta.a_rtfx_alta ? cta.a_rtfx_alta.valor : cta.a_rtfx_cpu_lote ? cta.a_rtfx_cpu_lote.valor : lo, h: G.prueba.audio_h }, { valor: lo, cuenta: cta.a_rtfx ? 'a_rtfx' : 'a_rtfx_cpu' }, null, ['faster_whisper']);
    if (mt.ventana) add('a_noche', { h: mt.ventana.meta, audio: R.audio_dia, factor: R.factor_pico }, esperado(mt.ventana.valor, 'a_noche'), mt.ventana.valor <= mt.ventana.meta, ['faster_whisper']);
    if (cta.a_caida) add('a_caida', { h: mt.ventana ? mt.ventana.meta : R.ventana_h }, esperado(cta.a_caida.valor, 'a_caida'), mt.ventana ? cta.a_caida.valor <= mt.ventana.meta : null);
  }
  // afinar: la memoria de verdad, las horas y (rentada) lo que cuesta la corrida
  if (t === 'lora') {
    const L = m && m.lora;
    if (L) add('l_memoria', { vram: L.vram }, esperado(cta.l_mem ? cta.l_mem.valor : L.total, 'l_mem'), L.total <= L.vram, ['peft_quant', 'bitsandbytes']);
    if (mt.plazo) add('l_horas', { plazo: mt.plazo.meta }, esperado(mt.plazo.valor, 'l_horas'), mt.plazo.valor <= mt.plazo.meta, ['peft_quant']);
    if (renta && x.costo && x.costo.renta !== null) add('renta_corrida', { usd: x.costo.renta }, esperado(x.costo.renta, 'renta_corrida'), null);
  }

  // la calidad: tu examen (no tiene fórmula: el umbral lo pones tú)
  if (texto) add(api ? 'api_examen' : 'examen', {}, null, null, ['d:evals']);
  if (t === 'lora') add('examen_lora', {}, null, null, ['d:evals']);
  if (t === 'vision') add('examen_vision', {}, null, null, []);
  if (t === 'audio') add(R.diarizar ? 'wer_der' : 'wer', {}, null, null, []);
  if (api) {
    const c = x.costo || {};
    if (c.api !== null && c.api !== undefined) add('api_costo', { usd: c.api, dias: G.prueba.api_dias, semana: (c.api * G.prueba.api_dias) / T.piloto.dias_mes }, null, null);
    return out;
  }

  // la luz: tumbar el circuito A (las dos fuentes N+N) y el apagado del UPS (el 4U en el cuarto); la escala y los racks,
  // con la tabla de NVIDIA de las fuentes del DGX
  if (m && m.luz && e === '4u') {
    const A = G.ab, w = m.luz.w, amp = w / (A.v * A.fp);
    add('circuito_a', { w, fuente_w: A.fuente_w, pct: (100 * w) / A.fuente_w, v: A.v, amp, breaker: A.breaker, limite: A.regla * A.breaker, regla: 100 * A.regla }, { valor: w, cuenta: cta.luz ? 'luz' : null, w: true }, w <= A.fuente_w && amp <= A.regla * A.breaker, ['s:enchufalo']);
    const U = G.ups, min = autonomiaMin({ ups: U }, w);
    add('ups', { w, ups_w: U.w, min, apagar: U.apagar_min, cabe: w <= U.w }, { valor: min, cuenta: null, min: true }, w <= U.w && min > U.apagar_min, ['nut_upsmon', 's:el-cuarto']);
  }
  // la torre en su contacto: a fondo durante la carga continua de la NOM, sin que salte el breaker
  if (m && m.luz && e === 'workstation' && m.luz.amp !== undefined) {
    const A = G.ab, br = m.requisito === 'circuito_dedicado' ? A.dedicado : A.pared;
    add('luz_torre', { w: m.luz.w, amp: m.luz.amp, v: br.v, breaker: br.breaker, limite: A.regla * br.breaker, regla: 100 * A.regla, h: A.continua_h, dedicado: m.requisito === 'circuito_dedicado' }, { valor: m.luz.amp, cuenta: null, amp: true }, m.luz.amp <= A.regla * br.breaker, ['nvidia_smi', 's:enchufalo']);
  }
  if (m && (e === 'escala' || e === 'racks')) {
    const D = G.dgx;
    add('circuito_a_dgx', { psus: D.psus, mitad: D.psus / 2, gpu_w: D.gpu_w_mitad, apaga: D.apaga }, null, null, ['dgx_b200', 's:dgx-por-dentro']);
  }
  return out;
}

// ---------------------------------------------------------------- todo junto
export function guia(T, x) {
  return { partes: partes(T, x), indice: indice(T, x), pruebas: pruebas(T, x), revisado: T.guia.revisado };
}

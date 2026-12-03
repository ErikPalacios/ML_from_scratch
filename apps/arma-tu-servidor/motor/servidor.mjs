// La capa con tiempo del motor: un servidor de varias réplicas (una GPU cada una) detrás de un balanceador.
// Es determinista: todo el azar sale del rng que recibe (motor/azar.mjs, con semilla).
//
//   const e = nuevoEstado({ coef, replicas: 3, conversaciones: 4, reparto: 'azar' });
//   calentar(e, rng)            corre un minuto sin mirar, para que la carga ya esté andando
//   preguntar(e)                llega tu pregunta (la que sigue la pantalla)
//   paso(e, dt, rng)            avanza dt segundos de tiempo simulado
//
// Cada réplica es el paso de apps/taller-ai/kits/ia-privada-vllm/mundo/vllm_dojo.py (el vLLM del Dojo), portado:
//   - batching continuo con chunked prefill: en cada paso, un token para cada conversación que ya escribe y, con lo que
//     sobre del presupuesto (--max-num-batched-tokens, 2,048 en una GPU de menos de 70 GiB como la L40S), un pedazo del
//     prompt de las que leen; entran conversaciones nuevas mientras haya lugar (--max-num-seqs 8, el del despacho);
//   - lo que tarda un paso = el mayor de: leer pesos + KV cache de memoria y hacer los FLOPs del paso, con las
//     eficiencias de la ficha (0.7 de la memoria, 0.5 del cálculo).
// Diferencias con vllm_dojo.py, a propósito y dichas: (1) los FLOPs suman la atención como la herramienta de sizing
// (2·L·h·d por token y por token de contexto en el prefill, 4·L·h·d·contexto en cada token que se escribe), así que un
// prompt solo tarda exactamente el TTFT de la herramienta (2.38 s en una L40S), no ≈ 2.1 s; (2) sin los 2 ms fijos por
// paso, por la misma razón; (3) sin bloques de KV ni preemption, salvo que se le dé «kvTokens» (abajo): en «Hazle una
// pregunta» no hacen falta, porque con ≤ 8 conversaciones de 6,500 tokens el KV cache de una L40S nunca se llena (caben
// 12 por memoria, según la herramienta de sizing); (4) sin
// prefix caching. La cola entre réplicas es la de la lección «De requisitos a hardware»: el balanceador elige una
// réplica al llegar cada pregunta y ahí espera su turno.
//
// La carga: «conversaciones» personas a la vez (tú y las demás). Cada una de las demás pregunta, lee la respuesta
// completa, hace una pausa (de 2 a 8 s al azar, supuesto del reto) y vuelve a preguntar.
//
// Lo que agregó «El servidor del despacho» (simulador 8); sin estas opciones todo queda exactamente como arriba:
//   - reparto «turno» (una pregunta a cada réplica, en orden), además de al azar y a la menos ocupada;
//   - llegadas abiertas: con «llegadas» (λ, preguntas por segundo) las preguntas llegan al azar (Poisson), como en la
//     hora pico de la ficha, en vez de personas que esperan su respuesta;
//   - réplicas caídas (tumbar): el balanceador ya no les manda nada y lo que tenían a medias se pierde;
//   - la memoria del KV cache en bloques de 16 tokens, como vllm_dojo.py: con «kvTokens» (los tokens que caben en la
//     reserva de cada réplica) una conversación entra solo si hay bloques libres, y si a media respuesta se acaban, sale
//     la última que entró (preemption) y después vuelve a leer su prompt con lo que ya había escrito (recompute);
//   - el contexto máximo (--max-model-len): un prompt que ya no cabe se rechaza (HTTP 400), como vLLM 0.34;
//   - un prompt de otro tamaño para una pregunta (el expediente completo).
export const REPARTOS_VIVO = ['azar', 'menos-ocupada', 'turno'];
export const BLOQUE = 16;              // tokens por bloque del KV cache (los de vllm_dojo.py)

export function nuevoEstado({ coef, replicas = 3, conversaciones = 1, reparto = 'menos-ocupada', presupuesto = 2048, maxSeqs = 8, pausa = [2, 8], llegadas = 0, kvTokens = null, maxModelLen = null, vecino = null }) {
  if (!REPARTOS_VIVO.includes(reparto)) throw new Error(`reparto «${reparto}»`);
  const bloques = kvTokens === null ? Infinity : Math.floor(kvTokens / BLOQUE);
  return {
    t: 0, coef, reparto, presupuesto, maxSeqs, pausa, sig: 1, eventos: [], tu: null, turno: 0, llegadas, proxLlegada: null, maxModelLen,
    replicas: Array.from({ length: replicas }, (_, i) => ({ id: i, espera: [], corriendo: [], plan: null, fin: Infinity, ocupada: 0, caida: false, bloques, libres: bloques, preempciones: 0 })),
    // las demás personas: la primera pregunta de cada una cae al azar en el primer medio minuto
    personas: [...Array.from({ length: Math.max(0, conversaciones - 1) }, (_, i) => ({ id: i + 1, proxima: null })),
      // «Los 6 casos» (la startup SaaS): el vecino ruidoso, n documentos a la vez de otro tamaño, uno tras otro sin pausa
      ...(vecino ? Array.from({ length: vecino.n }, (_, i) => ({ id: conversaciones + i, proxima: null, vecino: true, prompt: vecino.prompt, objetivo: vecino.salida })) : [])],
  };
}

const prefillPendiente = (p) => p.computados < p.prompt;
export const pendientes = (r) => r.espera.length + r.corriendo.filter(prefillPendiente).length;
// lo que hay en el KV cache: lo leído mientras lee; después, el prompt y lo escrito (lo escrito antes de una preemption
// ya va dentro del prompt que se volvió a leer)
const contexto = (p) => (prefillPendiente(p) ? p.computados : p.prompt + p.escritos - (p.reescritos || 0));
const bloquesPara = (tokens) => Math.ceil(tokens / BLOQUE);

function elegir(e, rng) {
  const vivas = e.replicas.filter((r) => !r.caida);
  if (!vivas.length) return null;
  if (e.reparto === 'azar') return vivas[rng.randrange(vivas.length)];
  if (e.reparto === 'turno') { const r = vivas[e.turno % vivas.length]; e.turno++; return r; }
  // la menos ocupada: la que tiene menos prompts por leer; en empate, la que tiene menos conversaciones; luego la primera
  let mejor = vivas[0];
  for (const r of vivas.slice(1)) {
    const a = [pendientes(r), r.corriendo.length], b = [pendientes(mejor), mejor.corriendo.length];
    if (a[0] < b[0] || (a[0] === b[0] && a[1] < b[1])) mejor = r;
  }
  return mejor;
}

function terminoPersona(e, rng, p) {
  const per = e.personas.find((x) => x.id === p.persona);
  if (per) per.proxima = per.vecino ? e.t : e.t + rng.uniform(e.pausa[0], e.pausa[1]);
}

function llega(e, rng, persona, prompt = e.coef.Np) {
  const per = persona ? e.personas.find((x) => x.id === persona) : null, vecino = !!(per && per.vecino);
  if (vecino) prompt = per.prompt;
  const nueva = (extra) => ({ id: e.sig++, persona, vecino, replica: null, llegada: e.t, prompt, base: prompt, computados: 0, escritos: 0, objetivo: vecino ? per.objetivo : e.coef.No, admitida: null, primer: null, fin: null, ...extra });
  // un prompt que ya no cabe en el contexto se rechaza antes de llegar a una réplica (vLLM contesta 400); sin réplicas
  // vivas, nadie contesta
  const porque = e.maxModelLen && prompt >= e.maxModelLen ? 'contexto' : null;
  const r = porque ? null : elegir(e, rng);
  if (!r) {
    const p = nueva({ fin: e.t, rechazo: porque || 'caidas' });
    e.eventos.push({ tipo: 'rechazo', t: e.t, id: p.id, porque: p.rechazo, prompt, tu: persona === 0 });
    terminoPersona(e, rng, p);
    return p;
  }
  const p = nueva({ replica: r.id });
  r.espera.push(p);
  e.eventos.push({ tipo: 'llega', t: e.t, id: p.id, replica: r.id, tu: persona === 0, vecino });
  programar(e, r);
  return p;
}

// Sale una conversación del batch por falta de bloques (preemption con recompute, como vLLM): suelta su memoria, vuelve
// al principio de la fila y, cuando entre otra vez, lee de nuevo su prompt con lo que ya había escrito.
function desalojar(e, r, p) {
  r.libres += p.bloques || 0; p.bloques = 0;
  p.prompt = p.base + p.escritos; p.reescritos = p.escritos; p.computados = 0;
  p.preempciones = (p.preempciones || 0) + 1; r.preempciones++;
  r.espera.unshift(p);
  e.eventos.push({ tipo: 'preempt', t: e.t, id: p.id, replica: r.id, tu: p.persona === 0 });
}

function planear(e, r) {
  let presupuesto = e.presupuesto;
  const plan = [];
  for (let i = 0; i < r.corriendo.length && presupuesto > 0;) {
    const p = r.corriendo[i];
    const falta = p.prompt - p.computados;
    const n = falta <= 0 ? 1 : Math.min(falta, presupuesto);
    // los bloques que le faltan para este paso; si no hay, sale la última que entró (puede ser ella misma)
    const necesita = bloquesPara(contexto(p) + n) - (p.bloques || 0);
    let fuera = false;
    while (necesita > r.libres) {
      const v = r.corriendo.pop();
      plan.splice(0, plan.length, ...plan.filter(([q]) => q !== v));
      desalojar(e, r, v);
      if (v === p) { fuera = true; break; }
    }
    if (fuera) continue;
    if (necesita > 0) { r.libres -= necesita; p.bloques = (p.bloques || 0) + necesita; }
    plan.push([p, n]);
    presupuesto -= n;
    i++;
  }
  while (r.espera.length && presupuesto > 0 && r.corriendo.length < e.maxSeqs) {
    const p = r.espera[0];
    const n = Math.min(p.prompt - p.computados, presupuesto);
    const necesita = bloquesPara(p.computados + n);
    if (necesita > r.libres) break;                       // no hay memoria: espera en la fila aunque haya lugar
    r.espera.shift();
    if (p.admitida === null) p.admitida = e.t;
    r.libres -= necesita; p.bloques = necesita;
    r.corriendo.push(p);
    plan.push([p, n]);
    presupuesto -= n;
  }
  return plan;
}

// Lo que tarda un paso: memoria (pesos + KV leído) contra cálculo (FLOPs de los tokens del paso).
export function duracion(coef, plan) {
  const { Wd, mtok, A, L, q, d, pico, B, em, ec } = coef;
  let kv = 0, flops = 0;
  for (const [p, n] of plan) {
    kv += contexto(p) * mtok;
    if (prefillPendiente(p)) { const s = p.computados; flops += 2 * A * 1e9 * n + 2 * L * q * d * ((s + n) ** 2 - s ** 2); }
    else flops += 2 * A * 1e9 + 4 * L * q * d * contexto(p);
  }
  return Math.max((Wd + kv) / (B * 1e9 * em), pico > 0 ? flops / (pico * ec) : Infinity);
}

function programar(e, r) {
  if (r.caida || r.plan || (!r.espera.length && !r.corriendo.length)) return;
  r.plan = planear(e, r);
  if (!r.plan.length) { r.plan = null; return; }
  r.inicio = e.t;
  r.fin = e.t + duracion(e.coef, r.plan);
}

function aplicar(e, r, rng) {
  const plan = r.plan;
  r.ocupada += e.t - r.inicio;
  r.plan = null; r.fin = Infinity;
  for (const [p, n] of plan) {
    if (prefillPendiente(p)) {
      p.computados += n;
      if (prefillPendiente(p)) continue;        // le falta prompt: sigue leyendo en el próximo paso
    }
    p.escritos += 1;                            // el paso que termina el prompt ya escribe el primer token
    if (p.primer === null) { p.primer = e.t; e.eventos.push({ tipo: 'primer', t: e.t, id: p.id, replica: r.id, tu: p.persona === 0 }); }
    if (p.escritos >= p.objetivo) {
      p.fin = e.t;
      r.corriendo.splice(r.corriendo.indexOf(p), 1);
      r.libres += p.bloques || 0; p.bloques = 0;
      e.eventos.push({ tipo: 'fin', t: e.t, id: p.id, replica: r.id, tu: p.persona === 0 });
      terminoPersona(e, rng, p);
    }
  }
  programar(e, r);
}

export function paso(e, dt, rng) {
  for (const per of e.personas) if (per.proxima === null) per.proxima = e.t + rng.uniform(0, 30);
  if (e.llegadas > 0 && e.proxLlegada === null) e.proxLlegada = e.t + rng.expovariate(e.llegadas);
  const hasta = e.t + dt;
  for (;;) {
    let r = null, tr = Infinity;
    for (const x of e.replicas) if (x.fin < tr) { tr = x.fin; r = x; }
    let per = null, tp = Infinity;
    for (const x of e.personas) if (x.proxima !== Infinity && x.proxima < tp) { tp = x.proxima; per = x; }
    const ta = e.llegadas > 0 ? e.proxLlegada : Infinity;
    const tn = Math.min(tr, tp, ta);
    if (tn > hasta) break;
    e.t = tn;
    if (ta <= tr && ta <= tp) { llega(e, rng, null); e.proxLlegada = e.t + rng.expovariate(e.llegadas); }
    else if (tp <= tr) { per.proxima = Infinity; llega(e, rng, per.id); }
    else aplicar(e, r, rng);
  }
  e.t = hasta;
  return e;
}

// Se cae una réplica (o regresa). Lo que tenía a medias se pierde: quien preguntó recibe un error (aquí el balanceador
// no reintenta) y las preguntas nuevas van a las demás.
export function tumbar(e, i, caida = true, rng = null) {
  const r = e.replicas[i];
  if (r.caida === caida) return;
  r.caida = caida;
  if (!caida) { e.eventos.push({ tipo: 'regresa', t: e.t, replica: i }); return; }
  const perdidas = [...r.espera, ...r.corriendo];
  for (const p of perdidas) {
    p.fin = e.t; p.perdida = true; p.bloques = 0;
    e.eventos.push({ tipo: 'perdida', t: e.t, id: p.id, replica: i, tu: p.persona === 0 });
    if (rng) terminoPersona(e, rng, p);
  }
  r.espera = []; r.corriendo = []; r.plan = null; r.fin = Infinity; r.libres = r.bloques;
  e.eventos.push({ tipo: 'caida', t: e.t, replica: i, perdidas: perdidas.length });
}

// La memoria del KV cache de una réplica en este instante: bloques en uso, el total (Infinity = sin límite) y tokens.
export function memoria(r) {
  return { total: r.bloques, usados: r.bloques - r.libres, tokens: (r.bloques - r.libres) * BLOQUE };
}

// Un minuto sin mirar: la carga queda andando antes de que llegue tu pregunta.
export function calentar(e, rng, segundos = 60) { paso(e, segundos, rng); e.eventos.length = 0; return e; }

// Tu pregunta: llega ahora y la sigue la pantalla (persona 0). Con «prompt», un prompt de otro tamaño (el expediente).
export function preguntar(e, rng, prompt) { e.tu = llega(e, rng, 0, prompt); return e.tu; }

// Lo que la telemetría lee de tu pregunta en este instante.
export function lecturaTu(e) {
  const p = e.tu;
  if (!p) return null;
  const r = e.replicas[p.replica];
  const enFila = p.admitida === null ? r.espera.indexOf(p) : -1;
  const delante = p.admitida === null ? r.corriendo.filter(prefillPendiente).length + enFila : 0;
  return {
    replica: p.replica,
    estado: p.fin !== null ? 'listo' : p.primer !== null ? 'escribe' : p.admitida !== null && p.computados > 0 ? 'lee' : prefillPendiente(p) && p.admitida !== null ? 'lee' : 'fila',
    delante,                                                    // prompts que se leen antes que el tuyo en tu réplica
    leido: p.computados / p.prompt,
    ttft: p.primer !== null ? p.primer - p.llegada : e.t - p.llegada,
    ttftListo: p.primer !== null,
    escritos: p.escritos,
    tokS: p.primer !== null && p.escritos > 1 ? (p.escritos - 1) / ((p.fin ?? e.t) - p.primer) : null,
  };
}

// El medidor de la carga: lee los eventos del motor y cuenta, desde el último cambio, cuántas preguntas llegaron a su
// primer token, cuántas esperaron en fila más de «espera_s» (su TTFT pasó del prefill solo por más de eso) y cuántas
// respuestas se escribieron a menos de «lento_tok_s». Es simulación: sirve para las metas, no es el p95 (ese sale de la tanda).
export function crearMedidor({ ttftVacio, espera_s = 1, lento_tok_s = 20, desde = 0 }) {
  return { ttftVacio, espera_s, lento_tok_s, desde, llegada: new Map(), primer: new Map(), total: 0, fila: 0, terminadas: 0, lentas: 0, peorEspera: 0 };
}

export function medir(m, eventos, No) {
  const nuevos = [];
  for (const ev of eventos) {
    if (ev.tipo === 'llega') m.llegada.set(ev.id, ev.t);
    else if (ev.tipo === 'primer' && m.llegada.has(ev.id)) {
      const espera = ev.t - m.llegada.get(ev.id) - m.ttftVacio;
      m.total++; m.primer.set(ev.id, ev.t);
      if (espera > m.espera_s) { m.fila++; nuevos.push({ tipo: 'fila', espera, tu: ev.tu }); }
      m.peorEspera = Math.max(m.peorEspera, espera);
    } else if (ev.tipo === 'fin' && m.primer.has(ev.id)) {
      const v = (No - 1) / (ev.t - m.primer.get(ev.id));
      m.terminadas++;
      if (v < m.lento_tok_s) m.lentas++;
      m.llegada.delete(ev.id); m.primer.delete(ev.id);
    }
  }
  return nuevos;
}

// «Los 6 casos» (la financiera): las horas que tarda el lote de la noche con «gpus» GPUs de un tipo: el audio ÷ lo que
// transcribe cada una (su RTFx, la cota baja o la alta de la ficha) más las llamadas ÷ las que el motor resume por hora
// (una hora de lote cerrado), por el tamaño del día (1 normal, 2 el pico), repartido entre las GPUs.
export function horasNoche(lote, gpu, gpus, cota, factor) {
  const g = lote.por_gpu[gpu];
  return gpus > 0 ? ((lote.audio_h / g.rtfx[cota] + lote.llamadas / g.llamadas_h) * factor) / gpus : Infinity;
}

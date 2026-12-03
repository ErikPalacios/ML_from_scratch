// «Tu compu» y «La caja de memoria unificada»: un modelo en una sola caja, con una sola persona preguntando.
// Sin DOM: lo usan el build, la página (site/caja.js) y tools/prueba.mjs. No trae ninguna cifra propia: todo sale de los
// hechos con fuente del equipo (content/equipos/tu-compu.json y memoria-unificada.json) y de gpus.json, que datosCaja()
// (tools/datos.mjs) ya convirtió en números (D).
//
// Las cuentas (las mismas de las calculadoras de IA Privada «Offload en llama.cpp» y «VRAM»):
//   pesos        W = P × b ÷ 8                 (P parámetros, b bits por peso reales del GGUF)
//   KV cache     m = 2 × L × g × d × 2 bytes   por token (L capas, g juegos de K y V, d números por cabeza), × contexto
//   escribir     cada token lee los pesos y el KV de su capa, de la memoria donde viven:
//                t_token = (lo que vive en la VRAM) ÷ (η_GPU × B_VRAM) + (lo que vive en la RAM) ÷ (η_CPU × B_RAM)
//                        + (lo que se derramó a la memoria compartida) ÷ B_PCIe
//   leer         el prompt se lee en bloques y manda el cálculo (≈ 2 × P operaciones por token): la velocidad de lectura
//                medida con el modelo de referencia, escalada por los parámetros: pp = pp_ref × P_ref ÷ P
// Las η no se suponen (la regla de los números de docs/plan-simulador-servidores.md: el 0.7 fijo no aguanta fuera del
// centro de datos): salen de mediciones publicadas de llama.cpp (llama-bench con el modelo de referencia) en esa misma
// máquina: η = tg_medido ÷ (B ÷ bytes del modelo de referencia). Si en «Tu máquina» hay una medición propia
// (content/banco/mi-compu.json), esa manda.
// Lo que no se cuenta (y la página lo dice): la tabla de entrada se reparte con las capas; el búfer de cálculo es el de
// una medición; la atención del prompt largo (con 6,000 tokens la lectura es más lenta que a 512: estos tiempos son un piso).
// GB = 10⁹ bytes, como las hojas de datos.

export const GB = 1e9;

export const pesosGB = (m, f) => (m.params * 1e9 * f.bits) / 8 / GB;
export const kvGB = (m, contexto) => (2 * m.capas * m.kv * m.cabeza * 2 * contexto) / GB;

// la eficiencia de una memoria, de una medición: lo medido contra el techo de esa memoria con el modelo de referencia
export const eficiencia = (tg, bw, refGB) => tg / (bw / refGB);

// la medición que manda en un equipo: la tuya (si la escribiste) o la publicada
export function medicionDe(D, id) {
  const e = D.equipos[id], mia = D.mias && D.mias[id];
  if (mia && mia.tg && mia.pp) return { tg: mia.tg, pp: mia.pp, fuente: 'tuya', mia };
  return { tg: e.tg, pp: e.pp, fuente: e.medido ? 'publicada' : 'estimada' };
}

// ---------------------------------------------------------------- la memoria
// n capas en la GPU (llama.cpp -ngl), el resto en la RAM; el KV de cada capa vive con su capa.
// En una caja de memoria unificada no hay dos memorias: todo está «en la GPU», y la GPU puede usar hasta su límite.
export function memoria(D, est) {
  const e = D.equipos[est.equipo], m = D.modelos[est.modelo], f = D.formatos[est.formato];
  const L = m.capas, n = e.unificada ? L : Math.max(0, Math.min(L, est.capas ?? L));
  const pesos = pesosGB(m, f), kv = kvGB(m, est.contexto);
  const parte = n / L;
  const gpu = { pesos: pesos * parte, kv: kv * parte, bufer: n > 0 ? D.bufer_gb : 0 };
  const ram = { pesos: pesos - gpu.pesos, kv: kv - gpu.kv };
  const usadoGpu = gpu.pesos + gpu.kv + gpu.bufer;
  const limite = e.unificada ? e.limite_gb : e.vram_gb;
  const derrame = Math.max(0, usadoGpu - limite);
  const usadoRam = ram.pesos + ram.kv;
  return { n, L, pesos, kv, gpu, ram, usadoGpu, limite, total: e.unificada ? e.mem_gb : e.vram_gb, derrame, usadoRam, ram_gb: e.ram_gb || 0, cabeGpu: derrame === 0, cabeRam: !e.ram_gb || usadoRam <= e.ram_gb };
}

// ¿arranca? En Windows el driver derrama a la memoria compartida (no truena); en Linux, o con la política en «Prefer No
// Sysmem Fallback», no hay memoria y llama.cpp se detiene al cargar.
export function arranca(D, est, mem = memoria(D, est)) {
  const e = D.equipos[est.equipo];
  if (!mem.cabeRam) return { ok: false, por: 'ram' };
  if (mem.cabeGpu) return { ok: true };
  if (e.unificada) return { ok: false, por: 'unificada' };
  return est.so === 'windows' ? { ok: true, derrama: true } : { ok: false, por: 'vram' };
}

// ---------------------------------------------------------------- escribir: tokens por segundo
export function escribir(D, est, mem = memoria(D, est)) {
  const e = D.equipos[est.equipo], med = medicionDe(D, est.equipo);
  const bw = e.unificada ? e.mem_bw : e.vram_bw;
  const k = D.formatos[est.formato].k;                // lo que el formato aprovecha de más o de menos (Q8_0 más, Q2_K menos)
  const etaG = eficiencia(med.tg, bw, D.ref.gb) * k;
  const enGpu = Math.max(0, mem.gpu.pesos + mem.gpu.kv - mem.derrame);       // lo derramado ya no está en la VRAM
  const tG = enGpu / (etaG * bw);
  let tR = 0, tP = 0, etaC = null;
  if (!e.unificada) {
    const ram = D.rams[est.ram];
    etaC = eficiencia(D.cpu.tg, D.cpu.bw, D.cpu.gb) * k;
    tR = (mem.ram.pesos + mem.ram.kv) / (etaC * ram.bw);
    // lo derramado: la GPU lo lee de la RAM a través de la ranura, en cada token (sin eficiencia: es una cota, al menos)
    tP = mem.derrame > 0 ? mem.derrame / e.pcie[est.ranura] : 0;
  }
  const t = tG + tR + tP;
  // el techo: todo en la memoria más rápida, sin pérdidas
  const techo = bw / (mem.pesos + mem.kv);
  return { tok_s: 1 / t, t, partes: { gpu: tG, ram: tR, pcie: tP }, etaG, etaC, techo, fuente: med.fuente };
}

// ---------------------------------------------------------------- leer el prompt (TTFT)
// Con capas en la RAM, llama.cpp lee el prompt en la GPU de todos modos: en cada bloque (ubatch) copia por la ranura los
// pesos de las capas que viven en la RAM. Así, la ranura x4 sí pesa al leer un prompt largo con offload.
export function leer(D, est, mem = memoria(D, est), tokens = est.prompt) {
  const e = D.equipos[est.equipo], m = D.modelos[est.modelo], med = medicionDe(D, est.equipo);
  const pp = med.pp * (D.ref.params / m.params);
  const tCalc = tokens / pp;
  let tCopia = 0;
  if (!e.unificada && mem.n < mem.L && tokens >= D.lote_min) tCopia = Math.ceil(tokens / D.ubatch) * (mem.ram.pesos / e.pcie[est.ranura]);
  const tDerrame = !e.unificada && mem.derrame > 0 ? Math.ceil(tokens / D.ubatch) * (mem.derrame / e.pcie[est.ranura]) : 0;
  return { s: tCalc + tCopia + tDerrame, pp, tCalc, tCopia, tDerrame };
}

// ---------------------------------------------------------------- cargar los pesos
// Del disco a la memoria (la primera vez) y, en una GPU, de la RAM a la VRAM por la ranura: va al paso del más lento.
// La segunda vez el archivo ya está en la RAM (la caché del sistema) y solo cuenta la ranura.
export function carga(D, est, mem = memoria(D, est)) {
  const e = D.equipos[est.equipo], disco = D.disco_gbs;
  if (e.unificada) return { primera: mem.pesos / disco, cache: 0, limita: 'disco' };
  const pcie = e.pcie[est.ranura];
  const gpu = mem.gpu.pesos, ram = mem.ram.pesos;
  return { primera: gpu / Math.min(disco, pcie) + ram / disco, cache: gpu / pcie, limita: pcie < disco ? 'ranura' : 'disco' };
}

// ---------------------------------------------------------------- llama-server -np: el contexto se reparte
// Con -np fijo (sin KV unificado), cada lugar recibe contexto ÷ np; un prompt más largo que su lugar → HTTP 400
// (exceed_context_size_error, probado en el Dojo). En la caja de memoria unificada no hay -np: un solo lugar.
export function lugar(D, est, tokens = est.prompt) {
  const porLugar = Math.floor(est.contexto / (est.np || 1));
  return { porLugar, cabe: tokens <= porLugar };
}

// ---------------------------------------------------------------- la fuente de poder
// NVIDIA publica la potencia de sistema que pide cada tarjeta; menos que eso es trabajar fuera de lo que probó.
export function fuente(D, est) {
  const e = D.equipos[est.equipo];
  if (e.unificada || !e.sistema_w) return null;
  return { pide: e.sistema_w, tiene: est.fuente_w, ok: est.fuente_w >= e.sistema_w };
}

// ---------------------------------------------------------------- todo junto: lo que la página pinta
export function correr(D, est) {
  const mem = memoria(D, est), ar = arranca(D, est, mem);
  const lu = lugar(D, est);
  return {
    memoria: mem, arranca: ar, lugar: lu, fuente: fuente(D, est), carga: carga(D, est, mem),
    escribir: ar.ok ? escribir(D, est, mem) : null,
    leer: ar.ok && lu.cabe ? leer(D, est, mem) : null,
    // lo mismo con todo en la GPU, para comparar (¿cuánto se pierde?)
    todoGpu: D.equipos[est.equipo].unificada ? null : escribir(D, { ...est, capas: D.modelos[est.modelo].capas, so: 'linux' }, memoria(D, { ...est, capas: D.modelos[est.modelo].capas })),
    soloCpu: D.equipos[est.equipo].unificada ? null : escribir(D, { ...est, capas: 0 }, memoria(D, { ...est, capas: 0 })),
  };
}

// cuántas capas en la RAM bastan para ir a la mitad (o menos) de la velocidad con todo en la GPU
export function mitad(D, est) {
  const L = D.modelos[est.modelo].capas;
  const todo = escribir(D, { ...est, capas: L }, memoria(D, { ...est, capas: L })).tok_s;
  for (let k = 1; k <= L; k++) {
    const v = escribir(D, { ...est, capas: L - k }, memoria(D, { ...est, capas: L - k })).tok_s;
    if (v <= todo / 2) return { capas_ram: k, L, todo, v };
  }
  return null;
}

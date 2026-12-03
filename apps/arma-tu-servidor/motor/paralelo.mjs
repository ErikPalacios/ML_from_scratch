// Repartir un modelo entre varias GPUs: réplicas o tensor parallel. No escribe ninguna fórmula: evalúa las specs de dos
// calculadoras de la lección «Varias GPUs» de IA Privada (content/datos/calculadoras/, copiadas por el sync) con su
// propio evaluar():
//   - varias-gpus-memoria: los pesos y el KV cache de cada GPU, cuántas conversaciones caben en una copia y si n divide
//     las cabezas de consulta (si no, vLLM no arranca);
//   - varias-gpus-comunicacion: lo que tarda un paso de decode (leer la memoria + los all-reduce) y el prefill de un
//     prompt (el cálculo repartido entre n + los all-reduce de todos sus tokens por el enlace).
// Lo usan motor/workstation.mjs y motor/escala.mjs, en Node y en el navegador. Las specs llegan en D.calc (el build las
// mete en la página tal cual); el modelo se elige por la etiqueta de su preajuste en cada calculadora, o con valores
// propios (el 405B de «La escala», de su config.json); la GPU, con sus números (B, F, V) de un hecho o de gpus.json.
import { evaluar } from '../vendor/ia-privada/evaluar.mjs';

// las entradas de una calculadora: sus valores iniciales, el preajuste del modelo (por etiqueta) y lo que se cambia
export function entradas(spec, modelo, cambios = {}) {
  const v = Object.fromEntries(spec.entradas.map((x) => [x.id, x.valor]));
  const listas = Array.isArray(spec.preajustes) ? spec.preajustes : spec.preajustes ? [spec.preajustes] : [];
  for (const pa of listas) {
    if (pa.datos) continue;                                  // la GPU llega en «cambios»
    if (typeof modelo === 'string') {
      const o = pa.opciones.find((x) => x.label === modelo);
      if (!o) throw new Error(`el modelo «${modelo}» no es un preajuste de «${spec.titulo}»`);
      Object.assign(v, o.valores);
    }
  }
  if (modelo && typeof modelo === 'object') Object.assign(v, modelo);
  for (const [k, x] of Object.entries(cambios)) if (x !== undefined) v[k] = x;
  return v;
}

// la memoria de una copia repartida en n GPUs (tensor parallel de n; n = 1 es una réplica)
//   m = { mem: etiqueta o valores para varias-gpus-memoria, bits }   g = { vram }
export function memoria(D, m, g, n) {
  const r = evaluar(D.calc.mem, entradas(D.calc.mem, m.mem, { n, V: g.vram, ...(m.bits ? { bits: m.bits } : {}) })).valores;
  return { pesos_gb: r.Wt, pesos_gpu_gb: r.Wg, libre_gb: r.libre, conv_gpu_gb: r.convg, caben: r.c, cabezas: r.q, divide: r.q % n === 0, kv_juegos: r.g, util_gb: r.util, prog_gb: r.prog };
}

// el tiempo de un paso de decode y de un prefill con n GPUs en tensor parallel, por un enlace de «enl» GB/s por sentido
//   m = { com: etiqueta o valores para varias-gpus-comunicacion }   g = { bw, F }   o = { n, b, T, enl, frena }
// «frena»: el factor en que baja el reloj de los núcleos (throttling; nvidia-smi: la mitad o menos). Baja el cálculo
// (el prefill) y no la memoria: «core clocks», como en la fábrica de «Los 6 casos». Con tensor parallel, cada capa
// espera a la GPU más lenta del grupo: si una frena, frena la copia entera.
export function tiempos(D, m, g, { n, b, T, enl, frena = 1 }) {
  const v = evaluar(D.calc.com, entradas(D.calc.com, m.com, { n, b, T, enl, B: g.bw, F: g.F / frena })).valores;
  const com_d = n > 1 ? v.tcd : 0, com_p = n > 1 ? v.tcp : 0;
  return {
    paso_ms: v.tm + com_d, leer_mem_ms: v.tm, cable_paso_ms: com_d,
    tok_s: 1000 / (v.tm + com_d),
    prefill_s: (v.tpc + com_p) / 1000, calculo_s: v.tpc / 1000, cable_s: com_p / 1000,
    bytes_prefill: n > 1 ? 2 * v.L * v.fac * v.Np : 0,          // lo que cruza el enlace en el prefill (cada GPU)
    bytes_ar: v.Np,
  };
}

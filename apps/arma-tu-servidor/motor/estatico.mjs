// La capa estática del motor: la telemetría de estado estable. No escribe ninguna fórmula: evalúa las specs de las
// calculadoras de IA Privada (content/datos/calculadoras/, copiadas por apps/trueml/sync.mjs) con su propio evaluar()
// (vendor/ia-privada/evaluar.mjs, la misma función que usa el build de IA Privada). Lo único propio es el adaptador:
// traduce el estado del simulador (nombres largos: «prompt», «gpu», «modelo») a los ids de cada calculadora
// (Np, M, B, F16…), y llena el modelo y la GPU como lo hacen los preajustes de la calculadora.
//
//   estatico(estado, datos) → { sizing: {valores}, velocidad: {valores}, cifras: {…} }
//   datos = { calculadoras: { sizing, velocidad }, gpus }   (los JSON tal cual; el build y las pruebas los leen del disco)
import { evaluar } from '../vendor/ia-privada/evaluar.mjs';

// Estado del simulador → ids de la entrada en las calculadoras (la que no tenga ese id lo ignora). Lo que no está
// aquí toma el valor inicial de cada spec, así que el estado tiene que decir todo lo que difiera entre ellas.
export const NOMBRES = {
  personas: ['U'], preguntas_dia: ['r'], horas: ['h'], pico: ['pk'], velocidad_objetivo: ['v'],
  prompt: ['Np'], respuesta: ['No'], conversaciones: ['b'], programa_gb: ['prog'], margen: ['f'], ef_memoria: ['em'], ef_calculo: ['ec'],
  bits_peso: ['bits'], bytes_kv: ['bkv'], formato_calculo: ['cf'], gpus_por_copia: ['n0', 'n'],
};

// Los derivados de gpus.json que piden los preajustes (los mismos que calcula el build de IA Privada).
function campoGpu(g, campo) {
  if (campo === 'renta_min_usd_hora') { const r = (g.nube || []).filter((x) => x.usd_gpu_hora > 0).sort((a, b) => a.usd_gpu_hora - b.usd_gpu_hora)[0]; return r ? r.usd_gpu_hora : null; }
  return g[campo] ?? null;
}

// Los valores de entrada de una calculadora para un estado.
export function entradasDe(spec, estado, gpus) {
  const v = Object.fromEntries(spec.entradas.map((x) => [x.id, x.valor]));
  const listas = Array.isArray(spec.preajustes) ? spec.preajustes : spec.preajustes ? [spec.preajustes] : [];
  for (const pa of listas) {
    if (pa.datos === 'gpus') {
      const g = gpus.gpus.find((x) => x.id === estado.gpu);
      if (!g) throw new Error(`estado.gpu «${estado.gpu}» no está en gpus.json`);
      for (const [id, campo] of Object.entries(pa.campos)) { const y = campoGpu(g, campo); v[id] = y ?? 0; }   // sin dato: 0, como la calculadora
    } else if (estado.modelo) {
      const o = pa.opciones.find((x) => x.label === estado.modelo);
      if (!o) throw new Error(`estado.modelo «${estado.modelo}» no es un modelo de la calculadora «${spec.titulo}»`);
      Object.assign(v, o.valores);
    }
  }
  for (const [nombre, ids] of Object.entries(NOMBRES)) for (const id of ids) if (estado[nombre] !== undefined && id in v) v[id] = estado[nombre];
  // «Los 6 casos»: las entradas tal cual las pone el enlace a la herramienta de sizing de cada caso (U=60&r=20&…)
  for (const [id, x] of Object.entries(estado.ids || {})) if (id in v) v[id] = x;
  return v;
}

export function estatico(estado, datos) {
  const sz = evaluar(datos.calculadoras.sizing, entradasDe(datos.calculadoras.sizing, estado, datos.gpus)).valores;
  // la velocidad de una conversación sola (b = 1) y con las que caben a buena velocidad
  const vel = (b) => evaluar(datos.calculadoras.velocidad, entradasDe(datos.calculadoras.velocidad, { ...estado, conversaciones: b }, datos.gpus)).valores;
  const v1 = vel(1);
  const g = datos.gpus.gpus.find((x) => x.id === estado.gpu);
  return {
    sizing: sz,
    velocidad: v1,
    cifras: {
      gpu: g.nombre,
      pesos_gb: sz.W / 1e9,                       // memoria de los pesos
      ttft_vacio_s: sz.tpre,                      // el prefill con la GPU libre: TTFT sin fila
      llegadas_s: sz.lam,                         // preguntas por segundo en la hora pico
      a_la_vez: sz.c,                             // conversaciones a la vez en el pico (Little)
      caben_memoria: sz.bmem,                     // conversaciones que caben en la memoria de una copia
      rapidas: sz.blat,                           // conversaciones por copia a la velocidad objetivo
      copias: sz.k,                               // copias (réplicas) que pide el sizing
      gpus_por_copia: sz.n,
      tok_s_sola: 1 / v1.tpaso,                   // tokens/s de una conversación sola en una GPU
      duracion_s: sz.tpre + sz.No / sz.v,         // lo que dura una respuesta a la velocidad objetivo
      prompt: sz.Np, respuesta: sz.No, objetivo_tok_s: sz.v,
    },
    // Lo que necesita el paso del motor para cronometrar cada paso de una réplica (todo sale de la calculadora).
    coef: { Wd: sz.Wd, mtok: sz.mtok, A: sz.A, L: sz.L, q: sz.q, d: sz.d, pico: sz.pico / sz.n, B: sz.B, em: sz.em, ec: sz.ec, No: sz.No, Np: sz.Np },
  };
}

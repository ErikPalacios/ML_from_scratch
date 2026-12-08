// «Visión en tiempo real» (simulador 15): N cámaras → decodificar (NVDEC) → preparar (reescalar a 640) → inferir en
// lotes → seguir objetos (tracker), en una Jetson del borde o en un servidor 4U con 1 a 4 T4 o L4. Sin DOM y sin
// node:fs: lo usan el build (la tabla que se lee sin JavaScript) y el navegador (site/camaras.js).
//
//   flujo(D, e) → la carga, la capacidad de cada etapa, la latencia por cuadro, la red, el disco y lo que falla
//
// D son los números de visión de la calculadora (tools/datos.mjs, datosVision: content/calculadora/vision.json, cada
// uno con su hecho, su fuente y su fecha) más lo propio del simulador (la red de la planta, el lote). Las cuentas son
// las mismas de motor/vision.mjs (la calculadora), con dos perillas más:
//   - el lote: cuántas vueltas de cámaras junta la GPU antes de inferir (1 = un cuadro de cada cámara, lo que pide
//     DeepStream: batch-size = número de fuentes). Con 2 o 4 vueltas espera 2 o 4 intervalos de cuadro. La capacidad
//     no cambia en estas cuentas: la de DeepStream ya es con lote y el piso de Ultralytics es de batch 1.
//   - el tracker se ve como su propia etapa: lo que separa las dos columnas de DeepStream (sin tracker / con NvDCF).
// Lo que no se modela: la fila que se forma cerca del 100 % (aquí la latencia sale sin fila hasta que la etapa se
// satura; arriba del 100 % los cuadros que sobran se pierden o se atrasan sin fin), las teselas y el re-ID.
import { bitrate } from './vision.mjs';

export const PIX = { '1080p': [1920, 1080], '4k': [3840, 2160] };
export const OPCIONES = {
  resolucion: ['1080p', '4k'], codec: ['h264', 'h265'], fps_cam: [10, 15, 30], fps: [1, 2, 5, 10, 15, 30],
  modelo: ['n', 's', 'm', 'l', 'x'], lote: [1, 2, 4], tracker: ['no', 'si'], red: [100, 1000, 10000], dias: [7, 30, 90], disco_tb: [4, 8, 16, 32, 64, 128],
};
export const ETAPAS = ['decodificar', 'inferir', 'latencia', 'red', 'disco'];

// el equipo elegido: una Jetson (siempre una) o n GPUs iguales en el 4U
export function equipoDe(D, e) {
  const E = D.equipos[e.equipo];
  if (!E) return null;
  return { E, n: E.tipo === 'jetson' ? 1 : Math.max(1, Math.min(D.max_gpus, e.gpus || 1)) };
}

export function flujo(D, e) {
  const q = equipoDe(D, e);
  const [w, h] = PIX[e.resolucion] || PIX['1080p'];
  const px = (w * h) / (1920 * 1080);
  const fps = Math.min(e.fps, e.fps_cam);
  const tam = D.tamanos.includes(e.modelo) ? e.modelo : 's';
  const r = { e: { ...e, fps }, px, fps, tam, n: q ? q.n : 0, sin_medicion: [], fallas: [] };
  // ---------------------------------------------------------------- la carga
  r.reescala = px * (1920 * 1080) / (D.entrada * D.entrada);                // píxeles de la cámara ÷ los de la entrada
  r.dec_dem = e.camaras * e.fps_cam * px;                                    // cuadros 1080p por segundo, TODOS
  r.inf_dem = e.camaras * fps;                                               // inferencias por segundo (sin teselas)
  const b = bitrate(D, e.codec, e.resolucion, e.fps_cam);
  r.bitrate = b.mbps; r.bitrate_ref = b;
  r.red_dem = e.camaras * b.mbps;                                            // Mbps
  r.tb_dia = (r.red_dem * 86400) / 8 / 1e6;                                  // TB al día, grabando todo
  r.disco_dem = r.tb_dia * e.dias;
  if (!q) { r.fallas.push('sin_equipo'); return r; }
  const { E, n } = q;
  // ---------------------------------------------------------------- el decodificador (NVDEC)
  const dec = E.nvdec && E.nvdec.fps[e.codec];
  r.dec_cap = dec ? dec * n : 0;
  r.dec_motor = dec ? dec / E.nvdec.motores : 0;
  r.dec_piso = !!(E.nvdec && E.nvdec.piso[e.codec]);
  r.dec_uso = r.dec_cap ? r.dec_dem / r.dec_cap : Infinity;
  // ---------------------------------------------------------------- la inferencia: DeepStream donde NVIDIA dice el modelo; si no, el piso de batch 1
  const ms1 = E.piso ? E.piso.ms[tam] : null;
  r.ms_b1 = ms1;
  let cap = null;
  if (E.ds && E.ds.tamano) { r.base = 'ds'; cap = n * E.ds.fps * (D.t4_ms[E.ds.tamano] / D.t4_ms[tam]); r.sin_medicion.push('tu_modelo'); }
  else if (ms1) { r.base = 'piso'; cap = (n * 1000) / ms1; }
  r.inf_cap_sin = cap;
  r.k_tracker = E.ds ? E.ds.fps_nvdcf / E.ds.fps : null;
  const sigue = e.tracker === 'si';
  if (sigue && !r.k_tracker) r.sin_medicion.push('tracker');
  r.inf_cap = cap !== null && sigue && r.k_tracker ? cap * r.k_tracker : cap;
  r.inf_uso = r.inf_cap ? r.inf_dem / r.inf_cap : Infinity;
  // ---------------------------------------------------------------- lo que se pierde (por segundo)
  // el decodificador va primero: lo que no decodifica no llega a la GPU (los cuadros que se analizan bajan igual)
  const pasaDec = r.dec_uso > 1 ? 1 / r.dec_uso : 1;
  r.perdidos_dec = Math.max(0, r.dec_dem - r.dec_cap) / px;                  // cuadros de cámara por segundo
  r.inf_llega = r.inf_dem * pasaDec;
  r.perdidos_inf = r.inf_cap ? Math.max(0, r.inf_llega - r.inf_cap) : r.inf_llega;
  r.perdidos_analizados = r.inf_dem - Math.min(r.inf_llega, r.inf_cap || 0);  // de los que tocaba analizar
  // ---------------------------------------------------------------- la latencia por cuadro (ms)
  const camGpu = Math.ceil(e.camaras / n), vueltas = e.lote || 1;
  r.cam_gpu = camGpu; r.lote = camGpu * vueltas;
  r.t_dec = r.dec_motor ? (1000 / r.dec_motor) * px : Infinity;
  r.t_espera = (vueltas * 1000) / fps;
  r.t_inf = cap ? (r.lote / (cap / n)) * 1000 : Infinity;
  r.t_trk = sigue && r.k_tracker && cap ? (r.lote / (r.inf_cap / n)) * 1000 - r.t_inf : 0;
  r.lat = r.dec_uso > 1 || r.inf_uso > 1 ? Infinity : r.t_dec + r.t_espera + r.t_inf + r.t_trk;
  r.lat_sin_fila = r.t_dec + r.t_espera + r.t_inf + r.t_trk;
  // ---------------------------------------------------------------- la red de la planta y el disco
  r.red_cap = e.red; r.red_uso = r.red_dem / e.red;
  r.disco_cap = e.disco_tb; r.disco_uso = r.disco_dem / e.disco_tb; r.dias_caben = e.disco_tb / r.tb_dia;
  // ---------------------------------------------------------------- lo que falla, en el orden del camino del cuadro
  if (r.red_uso > 1) r.fallas.push('red');
  if (!r.dec_cap) r.fallas.push('sin_nvdec'); else if (r.dec_uso > 1) r.fallas.push('decodificar');
  if (cap === null) r.fallas.push('sin_inferencia'); else if (r.inf_uso > 1) r.fallas.push('inferir');
  if (!r.fallas.length && r.lat > e.latencia_ms) r.fallas.push('latencia');
  if (e.grabar !== false && r.disco_uso > 1) r.fallas.push('disco');
  r.ok = !r.fallas.length;
  // sin perder cuadros: la red, el decodificador y la GPU aguantan
  r.sin_perder = !r.fallas.some((f) => ['red', 'decodificar', 'inferir', 'sin_nvdec', 'sin_inferencia'].includes(f));
  // la etapa más apretada (la que se satura primero si creces)
  const usos = { red: r.red_uso, decodificar: r.dec_uso, inferir: r.inf_uso };
  r.cuello = Object.entries(usos).sort((a, b2) => b2[1] - a[1])[0][0];
  return r;
}

// cuántas cámaras caben (sin perder cuadros, con la latencia bajo la meta) con todo lo demás igual
export function caben(D, e, max = 512) {
  let lo = 0;
  for (let c = 1; c <= max; c++) { const r = flujo(D, { ...e, camaras: c, grabar: false }); if (r.ok) lo = c; else if (r.sin_perder === false) break; }
  return lo;
}

// el lugar más cercano de una lista (la precarga desde la calculadora redondea a las opciones del simulador)
export function cercano(lista, v) { return lista.reduce((a, x) => (Math.abs(x - v) < Math.abs(a - v) ? x : a), lista[0]); }

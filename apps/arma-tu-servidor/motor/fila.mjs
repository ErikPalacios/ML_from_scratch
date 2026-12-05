// «La fila de racks» (simulador 13): las cuentas del pod, las mismas en Node (tools/prueba.mjs, el build) y en el
// navegador (site/pod.js). Servir usa el motor de turnos de siempre (motor/servidor.mjs, una réplica por GPU); aquí va lo
// que no es servir:
//   - dominio(D, falla, est): qué se cae con cada falla (un servidor, un gabinete, una PDU, una hoja, un spine) al servir
//     y al entrenar. Al servir, cada GPU es una réplica y la red entre servidores casi no se usa; al entrenar, todas las
//     GPUs son un solo trabajo y cualquier pieza que se cae lo detiene (NCCL aborta el grupo entero);
//   - entrenar(D, est): lo que tarda un paso de entrenamiento con todo el pod (el cálculo, 6 × parámetros × tokens, contra
//     el all-reduce por los rieles, con la fórmula de nccl-tests), con los rieles completos o con un servidor a medias;
//   - energia(D, est): los kW de cada gabinete contra lo que da cada PDU (A y B, y una sola si se cae la otra), las fuentes
//     de cada servidor que quedan con un busway caído, y el aire (lo que mueven los servidores contra lo que pide NVIDIA
//     por kW) o la puerta con agua.
// Ningún número propio: todo llega en D (tools/datos.mjs, datosFila) desde hechos con fuente.

// ---------------------------------------------------------------- qué se cae
// Los servidores van en orden: gabinete de cómputo 0 (sus 4), gabinete 1… Cada servidor tiene «gpus» réplicas.
export const FALLAS = ['ninguna', 'servidor', 'gabinete', 'pdu', 'hoja', 'spine'];
// est.ab: 'bien' (la mitad de las fuentes a A y la mitad a B) o 'misma' (todas a la A)
export function dominio(D, falla, est = {}) {
  const N = D.nodos, G = D.gpus_nodo, por = D.por_rack;
  let nodos = [];                                   // los servidores que dejan de servir
  if (falla === 'servidor') nodos = [0];
  else if (falla === 'gabinete') nodos = Array.from({ length: por }, (_, i) => i);
  else if (falla === 'pdu' && est.ab === 'misma') nodos = Array.from({ length: por }, (_, i) => i);
  const vivos = N - nodos.length;
  // entrenar: un solo trabajo con todas las GPUs; se detiene con cualquier pieza que se caiga en su camino
  // (una PDU con A y B bien puestos no lo detiene: las fuentes de la otra mitad siguen)
  const paraEntrenar = falla === 'servidor' || falla === 'gabinete' || falla === 'hoja' || (falla === 'pdu' && est.ab === 'misma');
  return {
    falla, nodos, vivos, replicas: vivos * G, perdidas: nodos.length * G, frac: nodos.length / N,
    servir: nodos.length ? 'pierde' : 'nada',
    entrenar: paraEntrenar ? 'se_detiene' : falla === 'spine' ? 'sigue_menos' : 'sigue',
  };
}
// qué réplica (GPU) es de qué servidor
export const servidorDe = (D, replica) => Math.floor(replica / D.gpus_nodo);
export const gabineteDe = (D, servidor) => Math.floor(servidor / D.por_rack);

// ---------------------------------------------------------------- entrenar
// est.rieles: 'bien' | 'mitad' (un servidor con la mitad de sus fibras: el anillo entero va a su paso)
export function entrenar(D, est = {}) {
  const T = D.entrenar, n = est.nodos ?? D.nodos;
  const gpus = n * D.gpus_nodo;
  // el cálculo de un paso: 6 × parámetros × tokens (la regla de Kaplan et al.) entre lo que hacen las GPUs a su MFU
  const flops = 6 * T.params * T.tokens_paso;
  const comp_s = flops / (gpus * T.F * T.mfu);
  // el all-reduce de los gradientes entre los servidores, por los rieles: cada servidor manda y recibe 2(n−1)/n veces
  // los gradientes (nccl-tests: busBW = algBW × 2(n−1)/n), a lo que dan sus rieles juntos
  const S = T.params * T.bytes;
  const rieles = est.rieles === 'mitad' ? D.rieles / 2 : D.rieles;
  const bw = rieles * D.enlace_gbs * 1e9;           // bytes/s de un servidor hacia la red
  const comm_s = n > 1 ? ((2 * (n - 1)) / n) * S / bw : 0;
  return { gpus, comp_s, comm_s, paso_s: comp_s + comm_s, frac_comm: comm_s / (comp_s + comm_s), S_gb: S / 1e9, bw_gbs: bw / 1e9, flops };
}
// cuántas interrupciones al mes le tocarían al pod, a la tasa de Meta (Llama 3) por GPU
export function interrupciones(D, gpus = D.nodos * D.gpus_nodo) {
  const M = D.meta;
  const porGpuDia = M.interrupciones / (M.dias * M.gpus);
  return { por_dia: porGpuDia * gpus, dias_entre: 1 / (porGpuDia * gpus) };
}

// ---------------------------------------------------------------- la energía y el aire
// est: { pdu: 'grande' | 'chica', ab: 'bien' | 'misma', caido: null | 'a' | 'b', aire: 'contencion' | 'aire' | 'denso' | 'agua' }
// «denso»: 4 DGX por gabinete con aire; «agua»: los 8 servidores en un gabinete con líquido (cada uno, lo de un DGX B200)
export function porGabinete(D, aire) { return aire === 'denso' ? D.por_denso : aire === 'agua' ? D.por_liquido : D.por_rack; }
export function energia(D, est = {}) {
  const E = D.energia;
  const nodo_w = D.nodo_w, por = porGabinete(D, est.aire);
  const rack_w = por * nodo_w;
  // con líquido, el gabinete lleva en cada lado las PDU que hagan falta para cargar todo él solo (como el de Supermicro)
  const pdu1 = est.pdu === 'chica' ? E.pdu_chica_w : E.pdu_w;
  const pdusLado = est.aire === 'agua' ? Math.ceil(rack_w / pdu1) : 1;
  const pdu_w = pdu1 * pdusLado;
  // A y B: con las fuentes repartidas, cada PDU lleva la mitad; con todas en la A, la A lleva todo y la B nada
  const misma = est.ab === 'misma';
  let a = misma ? rack_w : rack_w / 2, b = misma ? 0 : rack_w / 2;
  // se cae un busway: cada servidor pierde los cordones de ese lado. Con 5 de sus 6 fuentes sigue igual; si pierde 2 o 3
  // cordones, cada GPU queda topada (la tabla de NVIDIA para el DGX B200); si pierde 4 o más, se apaga
  const P = D.psu;
  const perdidos = est.caido ? (misma ? (est.caido === 'a' ? D.fuentes : 0) : D.fuentes / 2) : 0;
  const fuentesVivas = D.fuentes - perdidos;
  const apagado = perdidos >= P.apaga;
  const topado = !apagado && perdidos >= P.topa;
  const nodoCon = apagado ? 0 : topado ? nodo_w - D.gpus_nodo * (P.gpu_w - P.tope_w) : nodo_w;
  const daNodo = nodoCon;
  const rackCon = por * nodoCon;
  if (est.caido === 'a') { a = 0; b = misma ? 0 : rackCon; }
  else if (est.caido === 'b') { a = misma ? rack_w : rackCon; b = 0; }
  const pct = (w) => (100 * w) / pdu_w;
  // el aire: lo que mueven los servidores (su hoja de datos) y lo que NVIDIA pide por kW
  const cfm = por * D.aire.cfm_nodo, cfm_kw = (rack_w / 1000) * D.aire.cfm_kw;
  return {
    por, gabinetes: Math.ceil(D.nodos / por), rack_w, fila_w: D.nodos * nodo_w + E.red_w, pdu_w, pdu1_w: pdu1, pdus_lado: pdusLado, a, b, pct_a: pct(a), pct_b: pct(b), sobre: Math.max(pct(a), pct(b)) > 100,
    fuentes_vivas: fuentesVivas, da_nodo: daNodo, nodo_frac: nodoCon / nodo_w, gpu_frac: topado ? P.tope_w / P.gpu_w : apagado ? 0 : 1, apagado, topado,
    cfm, cfm_kw, amp: (w) => w / (Math.sqrt(3) * E.v * E.fp),
    toneladas: rack_w / D.aire.tonelada_w,
    // con líquido: lo que se lleva el agua (hasta lo que captura) contra lo que aguanta la CDU del gabinete
    cdu_pct: (100 * rack_w * D.liquido.captura) / D.liquido.cdu_w, aire_resto_w: rack_w * (1 - D.liquido.captura),
  };
}

// «El DGX por dentro» (simulador 13), parte B: «Mueve los datos». Las cuentas de los caminos por dentro del servidor,
// las mismas en Node (tools/prueba.mjs, el build) y en el navegador (site/caminos.js). Cuatro viajes:
//   - cargar(D, est): los pesos de un modelo a las 8 GPUs, desde los U.2 (RAID 0), desde el almacenamiento de red (por
//     las BlueField-3) o desde la RAM (el page cache), con o sin GPUDirect Storage (sin GDS, los datos se detienen en
//     un búfer de la RAM: la RAM los escribe y los vuelve a leer);
//   - juntar(D, est): el all-reduce de tensor parallel al leer un prompt (2 por capa, Megatron), por NVLink y los
//     NVSwitch o por PCIe y los CPUs (cruzando el UPI); cada GPU manda y recibe 2(n−1)/n veces el mensaje (nccl-tests);
//   - hablar(D, est): mandar los pesos de las 8 GPUs a otro DGX, cada GPU por su ConnectX-7 (PXB, GPUDirect RDMA) o
//     con el trabajo usando solo las 4 tarjetas del CPU 1 (las GPUs 0 a 3 cruzan al otro CPU: SYS, y comparten tarjeta);
//   - guardar(D, est): un checkpoint (los pesos, o pesos con el estado de Adam: 16 bytes por parámetro, ZeRO) a los U.2
//     o a la red.
// El tiempo de cada viaje es el de su tramo más angosto (el cuello de botella): bytes ÷ GB/s, el mejor caso (sin la
// latencia ni lo que se pierde en el software). Las fallas: un U.2 muerto (el RAID 0 se pierde entero), una
// BlueField-3 caída (la mitad del camino a la red) o una GPU que se cae del bus (Xid 79: un trabajo de 8 no corre).
// Ningún número propio: todo llega en D (tools/datos.mjs, datosCaminos) desde hechos con fuente.

export const VIAJES = ['cargar', 'juntar', 'hablar', 'guardar'];
export const FALLAS = ['ninguna', 'u2', 'bf3', 'gpu'];
export const OPCIONES = { origen: ['u2', 'red', 'ram'], gds: ['si', 'no'], enlace: ['nvlink', 'pcie'], tarjetas: ['propia', 'cpu1'], destino: ['u2', 'red'], que: ['pesos', 'adam'] };

// el factor del anillo (nccl-tests: busBW = algBW × 2(n−1)/n)
export const anillo = (n) => (2 * (n - 1)) / n;
export const bytesModelo = (D, id) => { const m = D.modelos[id]; return m.params * m.bytes_param; };

// los tramos de cada camino: { id, gbs (GB/s; null si no hay número: solo se cruza), escena: lo que se ilumina }
const T = {
  u2: (D, k = 'lee') => ({ id: 'u2', gbs: D.u2.n * D.u2[`${k}_gbs`], escena: ['u2'] }),
  almacen: (D) => ({ id: 'almacen', gbs: D.red.almacen_gbs, escena: ['red_bf3'] }),
  bf3: (D, vivas) => ({ id: 'bf3', gbs: vivas * D.red.puertos * D.red.puerto_gbs, escena: ['bf3'] }),
  // sin GDS, la RAM escribe los datos en su búfer y los vuelve a leer: le toca el doble
  rebote: (D) => ({ id: 'ram', gbs: D.ram.gbs / 2, escena: ['ram'] }),
  ram: (D) => ({ id: 'ram', gbs: D.ram.gbs, escena: ['ram'] }),
  // las 8 GPUs a la vez, cada una por su propio PCIe x16
  pcie8: (D) => ({ id: 'pcie', gbs: D.gpus * D.pcie_gbs, escena: ['pcie_0', 'pcie_1'] }),
  pcie1: (D, escena = ['pcie_0', 'pcie_1']) => ({ id: 'pcie', gbs: D.pcie_gbs, escena }),
  nvlink: (D) => ({ id: 'nvlink', gbs: D.nvlink_gbs, escena: ['nvlink', 'nvswitch'] }),
  upi: () => ({ id: 'upi', gbs: null, escena: ['upi'] }),
  cx7: (D, gbs, escena) => ({ id: 'cx7', gbs, escena }),
};
const cuelloDe = (tramos) => tramos.filter((t) => t.gbs !== null).reduce((a, t) => (!a || t.gbs < a.gbs ? t : a), null);
// lo que se cae con cada falla, pintado en rojo en la escena
export const caidosDe = (falla) => ({ u2: ['u2_caido'], bf3: ['bf3_caida'], gpu: ['gpu_caida'] })[falla] || [];

function fin(D, est, r) {
  const c = cuelloDe(r.tramos);
  const por = r.por_gpu ?? r.bytes;            // los bytes que pasan por el tramo más angosto
  const s = r.ok && c ? por / (c.gbs * 1e9) : null;
  return { viaje: est.viaje, falla: est.falla || 'ninguna', caidos: caidosDe(est.falla), ...r, cuello: c ? c.id : null, cuello_gbs: c ? c.gbs : null, cuello_escena: c ? c.escena : [], s };
}

// ---------------------------------------------------------------- 1. cargar el modelo
export function cargar(D, est) {
  const bytes = bytesModelo(D, est.modelo), gds = est.gds !== 'no' && est.origen !== 'ram';
  const vivas = est.falla === 'bf3' ? D.red.bf3 - 1 : D.red.bf3;
  let tramos, camino;
  if (est.origen === 'u2') { tramos = [T.u2(D, 'lee')]; camino = ['u2', 'u2_bus']; }
  else if (est.origen === 'red') { tramos = [T.almacen(D), T.bf3(D, vivas)]; camino = ['red_bf3', 'bf3', 'bf3_bus']; }
  else { tramos = [T.ram(D)]; camino = ['ram', 'cpus']; }
  if (est.origen !== 'ram' && !gds) { tramos.push(T.rebote(D)); camino.push('cpus', 'ram'); }
  tramos.push(T.pcie8(D)); camino.push('pcie_0', 'pcie_1', 'gpus');
  const porque = est.falla === 'gpu' ? 'gpu' : est.origen === 'u2' && est.falla === 'u2' ? 'raid0' : bytes > D.hbm_gb * 1e9 ? 'no_cabe' : null;
  // lo que mueve la RAM: nada con GDS; con el búfer, escribirlo y leerlo; desde el page cache, leerlo una vez
  const ram_bytes = est.origen === 'ram' ? bytes : gds ? 0 : 2 * bytes;
  return fin(D, est, { ok: !porque, porque, bytes, tramos, camino: [...new Set(camino)], gds, ram_bytes, por_gpu: bytes, vivas });
}

// ---------------------------------------------------------------- 2. juntar entre las GPUs (tensor parallel)
export function juntar(D, est) {
  const m = D.modelos[est.modelo], n = D.gpus;
  const msg = D.tp.prompt * m.hidden * D.tp.act_bytes;     // las activaciones del prompt, por cada all-reduce
  const veces = D.tp.ar_capa * m.capas;                    // 2 por capa al leer el prompt
  const por_gpu = veces * anillo(n) * msg;                 // lo que manda (y recibe) cada GPU
  const nv = est.enlace !== 'pcie';
  const tramos = nv ? [T.nvlink(D)] : [T.pcie1(D), T.upi()];
  const camino = nv ? ['gpus', 'nvlink', 'nvswitch'] : ['gpus', 'pcie_0', 'pcie_1', 'cpus', 'upi'];
  const porque = est.falla === 'gpu' ? 'gpu' : null;
  return fin(D, est, { ok: !porque, porque, bytes: veces * msg, msg, veces, por_gpu, tramos, camino });
}

// ---------------------------------------------------------------- 3. hablar con otro DGX
export function hablar(D, est) {
  const bytes = bytesModelo(D, est.modelo), por_gpu = bytes / D.gpus;
  const propia = est.tarjetas !== 'cpu1';
  // con las 4 tarjetas del CPU 1 para las 8 GPUs, cada tarjeta lleva a dos
  const comparten = propia ? 1 : D.gpus / (D.cx7_n / 2);
  const tramos = propia
    ? [T.pcie1(D, ['pcie_red_0', 'pcie_red_1']), T.cx7(D, D.cx7_gbs, ['cx7'])]
    : [T.pcie1(D, ['pcie_0', 'pcie_red_1']), T.upi(), T.cx7(D, D.cx7_gbs / comparten, ['cx7'])];
  const camino = propia ? ['gpus', 'pcie_red_0', 'pcie_red_1', 'cx7', 'densilink_0', 'densilink_1', 'red_osfp_0', 'red_osfp_1', 'osfp']
    : ['gpus', 'pcie_0', 'cpus', 'upi', 'cx1_bus', 'pcie_red_1', 'cx7', 'densilink_1', 'red_osfp_1', 'osfp'];
  const porque = est.falla === 'gpu' ? 'gpu' : null;
  return fin(D, est, { ok: !porque, porque, bytes, por_gpu, tramos, camino, comparten, gdr: propia ? D.gpus : D.gpus / 2, tarjetas: propia ? D.cx7_n : D.cx7_n / 2 });
}

// ---------------------------------------------------------------- 4. guardar un checkpoint
export function guardar(D, est) {
  const m = D.modelos[est.modelo];
  const bytes = est.que === 'adam' ? m.params * D.adam_bytes : bytesModelo(D, est.modelo);
  const gds = est.gds !== 'no';
  const vivas = est.falla === 'bf3' ? D.red.bf3 - 1 : D.red.bf3;
  const tramos = [T.pcie8(D)], camino = ['gpus', 'pcie_0', 'pcie_1'];
  if (!gds) { tramos.push(T.rebote(D)); camino.push('cpus', 'ram'); }
  if (est.destino === 'red') { tramos.push(T.bf3(D, vivas), T.almacen(D)); camino.push('bf3_bus', 'bf3', 'red_bf3'); }
  else { tramos.push(T.u2(D, 'escribe')); camino.push('u2_bus', 'u2'); }
  // el estado de Adam de un modelo que no cabe en las GPUs: ese entrenamiento no se hace en un solo DGX
  const porque = bytes > D.hbm_gb * 1e9 ? 'no_cabe' : est.falla === 'gpu' ? 'gpu' : est.destino !== 'red' && est.falla === 'u2' ? 'raid0' : null;
  return fin(D, est, { ok: !porque, porque, bytes, tramos, camino, gds, ram_bytes: gds ? 0 : 2 * bytes, por_gpu: bytes, vivas, cabe_u2: bytes <= D.u2.n * D.u2.tb * 1e12 });
}

export function viaje(D, est) {
  return est.viaje === 'juntar' ? juntar(D, est) : est.viaje === 'hablar' ? hablar(D, est) : est.viaje === 'guardar' ? guardar(D, est) : cargar(D, est);
}

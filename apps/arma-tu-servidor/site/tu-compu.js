// La escena 3D de «Tu compu»: una computadora de escritorio abierta sobre la mesa, con UNA tarjeta de video de las que
// la gente ya tiene (RTX 2060, RTX 3060 12 GB, RTX 4090 o RTX 5090), su RAM, su fuente y el monitor.
// El motor (luz, materiales, despiece, elegir, vistas, mouse) vive en motor3d.js; aquí solo se construyen las piezas.
// No inventa medidas: salen de content/equipos/tu-compu.json (D.equipo.medidas, en milímetros). El gabinete, la mesa y
// el monitor son de utilería (tamaños comunes, sin modelo); el largo y el grosor de cada tarjeta son aproximados, y lo
// dice su nota.
// Coordenadas: x a lo largo del gabinete (atrás → frente), y hacia arriba (la mesa en 0) y z hacia ti. El gabinete
// se ve por su lado de vidrio: la tarjeta madre al fondo, y la GPU sale hacia ti desde su ranura.
// Lo que se mueve (lo pinta site/caja.js con lo que dice motor/caja.mjs, sin hacer cuentas):
//   - las capas del modelo: placas delgadas frente al vidrio, en dos pilas: las que viven en la VRAM (sobre la GPU) y
//     las que viven en la RAM (sobre los módulos), más las que se derramaron a la memoria compartida (ámbar);
//   - un token que recorre las capas, más lento donde la memoria es más lenta (la parte del tiempo de cada memoria);
//   - la GPU en la ranura de arriba (x16, del procesador) o en la de abajo (x4, del chipset).
import { crearEquipo3D } from './motor3d.js';

export function crear(contenedor, D, opciones) { return crearEquipo3D(contenedor, D, opciones, construir); }

function construir(K) {
  const { THREE, V3, MT, std, M, caja, cil, copias, placa, ventilador, pieza, sub, cordon } = K;
  const G = M.gabinete, TM = M.tarjeta, MN = M.monitor, ME = M.mesa, F = M.fuente, R = M.ram, CPU = M.cpu, CP = M.capas;
  const madera = std(0xb08a62, 0.8, 0.0), maderaOsc = std(0x8a6a4a, 0.85, 0.0);

  // ================================================================= la mesa
  const mesa = pieza('mesa', { dist: 0 });
  caja(ME.ancho, ME.grosor, ME.fondo, madera, 0, -ME.grosor / 2, 0, mesa);
  caja(ME.ancho, 4, 3, maderaOsc, 0, -ME.grosor / 2, ME.fondo / 2 + 1.5, mesa);

  // ================================================================= el gabinete (la torre), con su lado de vidrio hacia ti
  const x0 = G.x, xA = x0 - G.largo / 2, xF = x0 + G.largo / 2, zB = G.z - G.ancho / 2, zV = G.z + G.ancho / 2;
  const gabinete = pieza('gabinete', { dist: 0 });
  caja(G.largo, G.alto, 2, MT.chapaIn, x0, G.alto / 2, zB + 1, gabinete);                         // la bandeja (el fondo)
  caja(G.largo, 2, G.ancho, MT.malla, x0, G.alto - 1, G.z, gabinete);                              // el techo (con su filtro de malla)
  caja(G.largo, 2, G.ancho, MT.chapa, x0, 1, G.z, gabinete);                                       // el piso
  caja(2, G.alto, G.ancho, MT.malla, xF - 1, G.alto / 2, G.z, gabinete);                           // el frente (malla)
  caja(G.largo, 30, G.ancho - 4, MT.chapaIn, x0 + 20, F.alto + 16, G.z, gabinete);                 // la cubierta de la fuente
  for (const x of [xA + 20, xF - 20]) for (const z of [zB + 20, zV - 20]) cil(10, 8, MT.goma, x, -4 + 4, z, gabinete, { seg: 10 });
  const vidrio = caja(G.largo - 4, G.alto - 4, 2, MT.vidrio, x0, G.alto / 2, zV, gabinete);
  vidrio.userData.solo = true;
  // los ventiladores del frente (meten aire) y el de atrás (lo saca)
  for (const y of [G.alto * 0.62, G.alto * 0.32]) { const v = ventilador(120, 25, { rpm: 900 }); v.rotation.y = Math.PI / 2; v.position.set(xF - 16, y, G.z); gabinete.add(v); }
  { const v = ventilador(120, 25, { rpm: 900 }); v.rotation.y = Math.PI / 2; v.position.set(xA + 16, G.alto - 90, G.z - 10); gabinete.add(v); }

  // ================================================================= la tarjeta madre, con el procesador, la RAM, el disco y las ranuras
  const xT = xA + 12 + TM.ancho / 2, yT = G.alto - 14 - TM.alto / 2, zT = zB + 8;
  const tarjeta = pieza('tarjeta', { sale: [0, 0, 1], dist: 0 });
  caja(TM.ancho, TM.alto, 1.6, MT.pcb, xT, yT, zT, tarjeta);
  caja(30, 40, 22, MT.plata, xA + 18, G.alto - 70, zT + 12, tarjeta);                              // los puertos de atrás
  const yTop = yT + TM.alto / 2;
  // el procesador con su disipador de torre
  const cpu = pieza('cpu', { sale: [0, 0, 1], dist: 140, padre: tarjeta });
  const pC = V3(xT - 10, yTop - CPU.desde_arriba, zT);
  caja(CPU.zocalo, CPU.zocalo, 6, MT.negro, pC.x, pC.y, zT + 3, cpu);
  caja(CPU.disipador_ancho, CPU.disipador_alto, CPU.disipador_fondo, MT.alu, pC.x, pC.y, zT + 8 + CPU.disipador_fondo / 2, cpu);
  { const v = ventilador(120, 25, { rpm: 1100 }); v.rotation.y = Math.PI / 2; v.position.set(pC.x - CPU.disipador_ancho / 2 - 13, pC.y, zT + 8 + CPU.disipador_fondo / 2); cpu.add(v); }
  // la RAM: dos módulos de pie, a la derecha del procesador (hacia el frente)
  const ram = pieza('ram', { sale: [0, 0, 1], dist: 120, padre: tarjeta });
  const xR = pC.x + CPU.disipador_ancho / 2 + 22;
  copias(R.grosor, R.alto, R.sale, MT.pcbVerde, [0, 1].map((k) => [xR + k * 16, pC.y, zT + R.sale / 2 + 2]), ram);
  copias(R.grosor + 1.2, R.alto - 8, R.sale - 10, MT.aluOsc, [0, 1].map((k) => [xR + k * 16, pC.y, zT + R.sale / 2 + 4]), ram);
  copias(6, R.alto + 10, 8, MT.negro, [0, 1, 2, 3].map((k) => [xR + k * 8 - 4, pC.y, zT + 4]), tarjeta);     // las 4 ranuras
  // las ranuras PCIe: la de arriba (x16, cableada al procesador) y la de abajo (x4, del chipset)
  const ySlot = (k) => pC.y - CPU.disipador_alto / 2 - TM.slot_primera - k * TM.slot_paso;
  const slots = { x16: ySlot(0), x4: ySlot(TM.slot_x4) };
  caja(89, 8, 8, MT.negro, xA + 12 + 89 / 2 + 36, slots.x16, zT + 5, tarjeta);
  caja(89, 8, 8, MT.negro, xA + 12 + 89 / 2 + 36, slots.x4, zT + 5, tarjeta);
  caja(22, 8, 8, MT.plasticoGris, xA + 12 + 22 / 2 + 36, slots.x4, zT + 5.2, tarjeta);          // su parte que sí tiene contactos (x4)
  // la parte de atrás: una sola placa con los huecos del ventilador, del panel de puertos y de la fuente, y las tapas
  // perforadas de las ranuras por fuera (la lámina de la tarjeta queda detrás de la suya)
  {
    const hueco = (y0, y1, z0, z1, r = 3) => [-((z0 + z1) / 2 - G.z), (y0 + y1) / 2 - G.alto / 2, z1 - z0, y1 - y0, r];
    const tras = placa(G.ancho, G.alto, 2, [
      hueco(G.alto - 148, G.alto - 32, G.z - 68, G.z + 48, 14),                   // el ventilador de atrás
      hueco(G.alto - 92, G.alto - 48, zT + 1, zT + 23, 2),                        // el panel de puertos
      hueco(8, 4 + F.alto - 2, G.z - 4 - F.ancho / 2 + 4, G.z - 4 + F.ancho / 2 - 4), // la fuente
    ], MT.chapa);
    tras.rotation.y = Math.PI / 2; tras.position.set(xA + 1, G.alto / 2, G.z); gabinete.add(tras);
    for (let k = 0; k < 7; k++) {
      const y = ySlot(k) - TM.slot_paso / 2 + 4;
      if (y - TM.slot_paso / 2 > F.alto + 34) caja(1, TM.slot_paso - 3, 100, MT.rejillaNegra, xA - 0.5, y, zT + 62, gabinete);
    }
  }
  // el disco NVMe, entre las dos ranuras
  const nvme = pieza('nvme', { sale: [0, 0, 1], dist: 60, padre: tarjeta });
  caja(80, 22, 2, MT.pcbVerde, xA + 12 + 80 / 2 + 50, (slots.x16 + slots.x4) / 2 + 6, zT + 2.5, nvme);
  copias(14, 12, 1, MT.chip, [[xA + 85, 0, 0], [xA + 110, 0, 0]].map(([x]) => [x, (slots.x16 + slots.x4) / 2 + 6, zT + 4]), nvme);

  // ================================================================= la fuente de poder, abajo atrás
  const fuente = pieza('fuente', { sale: [-1, 0, 0], dist: 120 });
  caja(F.largo, F.alto, F.ancho, MT.negro, xA + 4 + F.largo / 2, 4 + F.alto / 2, G.z - 4, fuente);
  caja(2, 26, 32, MT.plastico, xA + 2, 4 + F.alto / 2, G.z + 20, fuente);                         // la entrada de corriente

  // ================================================================= las tarjetas de video (una a la vez, la que eliges)
  // la tarjeta cuelga de su ranura: su placa de circuito sale hacia ti y sus ventiladores miran hacia abajo
  const gpu = pieza('gpu', { sale: [0, 0, 1], dist: 160 });
  const GP = M.gpus, cuerpos = {};
  const matCara = { 'rtx-2060': MT.gpuCara, 'rtx-3060': MT.gpu, 'rtx-4090': MT.gpuCara, 'rtx-5090': MT.gpuCara };
  for (const [id, g] of Object.entries(GP)) {
    const s = sub(gpu, [0, 0, 1], 0);
    const xG = xA + 12 + g.largo / 2, alto = g.grueso, zG = zT + 8 + g.ancho / 2;
    // (el cuerpo se dibuja con la orilla de arriba en y = 0; luego se sube a su ranura)
    caja(g.largo, alto - 3, g.ancho, matCara[id] || MT.gpu, xG, -alto / 2, zG, s);
    caja(g.largo - 6, 2, g.ancho - 6, MT.pcb, xG, -1, zG, s);
    caja(2, alto + 6, g.ancho, MT.rejillaPlata, xA + 4, -alto / 2, zG, s);                         // la lámina de atrás (perforada)
    caja(g.largo - 20, 1.2, 4, MT.oro, xG - 10, 1, zT + 6, s);                                    // los contactos
    const nV = g.ventiladores, d = Math.min(g.ancho - 14, (g.largo - 20) / nV - 8);
    for (let k = 0; k < nV; k++) {
      const v = ventilador(d, 10, { rpm: 1500 }); v.rotation.x = Math.PI / 2;
      v.position.set(xA + 14 + (k + 0.5) * ((g.largo - 20) / nV), -alto - 4, zG); s.add(v);
    }
    // el conector de corriente en su orilla de arriba
    caja(g.conector_ancho, 10, 12, MT.negro, xA + 12 + g.largo * 0.6, 4, zG + g.ancho / 2 - 10, s);
    cuerpos[id] = { s, g, punta: V3(xA + 12 + g.largo * 0.6, 8, zG + g.ancho / 2 - 10), salida: V3(xA - 2, -alto / 2, zG - g.ancho / 2 + 20) };
  }

  // ================================================================= el monitor, el teclado y el mouse
  const monitor = pieza('monitor', { sale: [0, 0, -1], dist: 120 });
  const pM = V3(MN.x, MN.pie_alto + MN.alto / 2, MN.z);
  caja(MN.ancho, MN.alto, MN.grosor, MT.negro, pM.x, pM.y, pM.z, monitor);
  const pantalla = caja(MN.ancho - 16, MN.alto - 20, 1, std(0x1b2a44, 0.3, 0.05), pM.x, pM.y + 4, pM.z + MN.grosor / 2 + 0.2, monitor);
  pantalla.userData.solo = true;
  caja(40, MN.pie_alto, 24, MT.plastico, pM.x, MN.pie_alto / 2, pM.z - 10, monitor);
  caja(MN.base_ancho, 6, MN.base_fondo, MT.plastico, pM.x, 3, pM.z - 10, monitor);
  const teclado = pieza('teclado', { sale: [0, 0, 1], dist: 80 });
  {
    const TC = M.teclado, pT = V3(TC.x, TC.alto / 2, TC.z);
    caja(TC.ancho, TC.alto, TC.fondo, MT.plastico, pT.x, pT.y, pT.z, teclado);
    const teclas = [];
    for (let f = 0; f < 5; f++) for (let c = 0; c < 14; c++) teclas.push([pT.x - TC.ancho / 2 + 12 + c * ((TC.ancho - 24) / 13), TC.alto + 1, pT.z - TC.fondo / 2 + 14 + f * ((TC.fondo - 24) / 4)]);
    copias(15, 3, 15, MT.plasticoGris, teclas, teclado);
  }

  // ================================================================= las capas del modelo: placas frente al vidrio
  // Una pila sobre la GPU (las que viven en la VRAM) y otra sobre la RAM (las que viven ahí). Son instancias (una sola
  // llamada de dibujo para todas), y su color dice dónde vive cada capa.
  const capas = new THREE.Group(); capas.userData.solo = true; K.raiz.add(capas);
  const maxL = CP.max;
  const matCapa = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.9 });
  const placas = new THREE.InstancedMesh(new THREE.BoxGeometry(CP.ancho, 1, CP.fondo), matCapa, maxL);
  capas.add(placas);
  const matToken = new THREE.MeshBasicMaterial({ color: 0xffffff });
  const token = new THREE.Mesh(new THREE.BoxGeometry(CP.ancho + 8, 3, CP.fondo + 8), matToken);
  token.visible = false; capas.add(token);
  const COLORES = { gpu: new THREE.Color(0x3fb76b), ram: new THREE.Color(0x4a8fe0), derrame: new THREE.Color(0xf0a020) };
  const zC = zV + CP.frente;
  const pilaGpu = V3(xA + 12 + 110, 0, zC), pilaRam = V3(xR + 8, 0, zC);
  let estado = null, faseT = 0, marcar = null, vivasDe = null, gpuActual = null, ranuraActual = 'x16';

  function ponerGpu(id, ranura) {
    for (const [k, c] of Object.entries(cuerpos)) c.s.visible = k === id;
    const c = cuerpos[id]; if (!c) return;
    c.s.position.y = slots[ranura] + 4;
    gpuActual = id; ranuraActual = ranura;
  }
  // dónde va la placa k de una pila de n: de abajo hacia arriba, desde la altura base de la pila
  const alto = (L) => Math.min(CP.alto_max / L, CP.paso_max);
  function base(pila) { return pila === 'gpu' ? CP.base_gpu : CP.base_ram; }
  function lugarPlaca(pila, k, L) { const p = pila === 'gpu' ? pilaGpu : pilaRam; return V3(p.x, base(pila) + (k + 0.5) * alto(L), p.z); }
  function pintarCapas() {
    if (!estado) { placas.count = 0; token.visible = false; return; }
    const { L, n, derramadas } = estado;
    const h = alto(L), m4 = new THREE.Matrix4(), esc = new THREE.Matrix4();
    placas.count = L;
    for (let i = 0; i < L; i++) {
      const enGpu = i < n, pila = enGpu ? 'gpu' : 'ram', k = enGpu ? i : i - n;
      const p = lugarPlaca(pila, k, L);
      esc.makeScale(1, Math.max(0.6, h * 0.45), 1);
      m4.makeTranslation(p.x, p.y, p.z).multiply(esc);
      placas.setMatrixAt(i, m4);
      // las últimas capas de la GPU que no cupieron en la VRAM se derramaron a la memoria compartida (Windows)
      placas.setColorAt(i, enGpu && i >= n - derramadas ? COLORES.derrame : enGpu ? COLORES.gpu : COLORES.ram);
    }
    placas.instanceMatrix.needsUpdate = true;
    if (placas.instanceColor) placas.instanceColor.needsUpdate = true;
  }
  // el token: recorre las capas de abajo hacia arriba, primero la pila de la GPU y luego la de la RAM, y tarda en cada
  // tramo la parte del tiempo de cada memoria (lo dice el motor: partes.gpu, partes.ram, partes.pcie)
  function moverToken(ahora) {
    if (!estado || !estado.escribe) { token.visible = false; return; }
    const { L, n, partes } = estado;
    const total = partes.gpu + partes.ram + partes.pcie;
    if (!(total > 0)) { token.visible = false; return; }
    faseT = (ahora % CP.vuelta_ms) / CP.vuelta_ms;
    const fG = (partes.gpu + partes.pcie) / total;
    let pila, k;
    if (faseT < fG || n === L) { pila = 'gpu'; k = Math.min(n - 1, Math.floor((faseT / Math.max(fG, 1e-6)) * n)); }
    else { pila = 'ram'; k = Math.min(L - n - 1, Math.floor(((faseT - fG) / (1 - fG)) * (L - n))); }
    if (n === 0) { pila = 'ram'; k = Math.min(L - 1, Math.floor(faseT * L)); }
    const p = lugarPlaca(pila, Math.max(0, k), L);
    token.position.copy(p); token.visible = true;
    matToken.color.set(pila === 'gpu' ? 0xd9ffe6 : 0xdbe9ff);
  }
  function etiquetas() {
    if (!vivasDe) return;
    if (!estado) { vivasDe([]); return; }
    const { L, n, textos } = estado;
    vivasDe([
      ...(n ? [{ p: V3(pilaGpu.x, CP.base_gpu + n * alto(L) + 14, pilaGpu.z), texto: textos.gpu, clase: estado.derramadas ? 'is-ambar' : 'is-verde' }] : []),
      ...(L - n ? [{ p: V3(pilaRam.x, CP.base_ram + (L - n) * alto(L) + 14, pilaRam.z), texto: textos.ram, clase: 'is-azul' }] : []),
      { p: V3(xA + 70, slots[ranuraActual] - 4, zT + 14), texto: textos.ranura, clase: '' },
    ]);
  }

  // ================================================================= los cables: la corriente de la GPU y el video al monitor
  {
    const c = cuerpos['rtx-2060'];
    const pF = V3(xA + 4 + F.largo * 0.8, 4 + F.alto, G.z + 10);
    const pG = c.punta.clone().setY(slots.x16 + 4 + 8);
    cordon('gpu_corriente', [pF, V3(pF.x + 10, F.alto + 40, G.z + 20), V3(pG.x, pG.y + 30, pG.z), pG], 3, MT.negro, { clavija: [14, 8, 12] });
    const pS = c.salida.clone().setY(slots.x16 + 4 - c.g.grueso / 2);
    cordon('video', [pS, V3(xA - 40, pS.y, pS.z), V3(xA - 80, 2, G.z - 60), V3(MN.x + 60, 2, MN.z - 40), V3(MN.x + 40, MN.pie_alto + 40, MN.z - MN.grosor / 2 - 2)], 2.4, MT.negro, { clavija: [18, 6, 12] });
  }

  // ---------------------------------------------------------------- las vistas (en mm)
  ponerGpu('rtx-2060', 'x16');
  const cajaGab = [V3(xA - 10, 0, zB - 10), V3(xF + 10, G.alto + 10, zC + CP.fondo)];
  return {
    vistas: {
      mesa: { caja: [V3(MN.x - MN.ancho / 2 - 20, 0, MN.z - 40), V3(xF + 20, Math.max(G.alto, CP.base_gpu + CP.alto_max) + 20, M.teclado.z + M.teclado.fondo / 2)], dir: V3(0.15, 0.45, 1) },
      dentro: { caja: cajaGab, dir: V3(0.1, 0.25, 1) },
      capas: { caja: [V3(pilaGpu.x - 60, CP.base_ram - 20, zC - 40), V3(pilaRam.x + 60, CP.base_gpu + CP.alto_max + 30, zC + 40)], dir: V3(0.05, 0.2, 1) },
      gpu: { caja: [V3(xA, slots.x4 - 80, zT), V3(xA + 330, slots.x16 + 30, zT + 160)], dir: V3(0.2, -0.35, 1) },
      ranuras: { caja: [V3(xA, slots.x4 - 30, zT - 4), V3(xA + 160, slots.x16 + 30, zT + 30)], dir: V3(0.25, 0.2, 1) },
    },
    vistaInicial: 'mesa',
    tapas: [vidrio],
    vidrios: [],
    caja: ['mesa', 'gabinete'],
    encuadre: ['gabinete', 'tarjeta', 'gpu', 'cpu', 'ram', 'fuente'],
    dirDespiece: V3(0.3, 0.5, 1),
    alGirar: (ahora) => { moverToken(ahora); },
    api: ({ marcarSucio, vivas }) => {
      marcar = marcarSucio; vivasDe = vivas;
      return {
        // lo que pinta site/caja.js: { gpu, ranura, L, n, derramadas, escribe, partes, textos }
        caja: (e) => {
          estado = e;
          if (e) ponerGpu(e.gpu, e.ranura);
          pintarCapas(); etiquetas(); if (!e || !e.escribe) token.visible = false;
          marcar();
        },
        get estadoCaja() { return estado ? { ...estado, gpuVisible: gpuActual, ranura: ranuraActual, placas: placas.count, token: token.visible } : null; },
      };
    },
  };
}

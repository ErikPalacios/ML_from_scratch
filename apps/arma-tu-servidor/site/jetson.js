// La escena 3D de «Tu primera IA en una Jetson»: el kit de desarrollo Jetson Orin Nano Super sobre una mesa, conectado
// como el primer día: su fuente, un monitor por DisplayPort, un teclado por USB y el cable de red a tu router.
// El motor (luz, materiales, despiece, elegir, vistas, mouse) vive en motor3d.js; aquí solo se construyen las piezas.
// No inventa medidas: salen de content/equipos/jetson.json (D.equipo.medidas, en milímetros). El tamaño de la tarjeta,
// del módulo y del disco son de sus fichas; dónde va cada puerto en la orilla es aproximado, sobre la foto de NVIDIA,
// y lo dice su nota.
// Coordenadas: x a lo ancho de la mesa (izquierda → derecha), y hacia arriba (la mesa en 0) y z hacia ti.
// Lo que dibuja:
//   - la tarjeta portadora (carrier board) sobre sus patas, con los puertos en la orilla de atrás (corriente, DisplayPort,
//     4 USB-A, red y USB-C), el conector de 40 pines y, abajo, las ranuras M.2 con el disco NVMe y la tarjeta Wi-Fi;
//   - el módulo Jetson (la computadora de verdad: el chip con su memoria) en su zócalo, con la microSD por debajo, y
//     encima su disipador con el ventilador;
//   - la fuente de corriente, el monitor, el teclado y el router, cada uno con su cable.
import { crearEquipo3D } from './motor3d.js';

export function crear(contenedor, D, opciones) { return crearEquipo3D(contenedor, D, opciones, construir); }

function construir(K) {
  const { THREE, V3, MT, std, M, caja, cil, copias, ventilador, conector, pieza, cordon, cables } = K;
  const P = M.portadora, MO = M.modulo, DS = M.disipador, SD = M.microsd, NV = M.nvme, WF = M.wifi, F = M.fuente, MN = M.monitor, TC = M.teclado, RT = M.router;
  const madera = std(0xb08a62, 0.8, 0.0), maderaOsc = std(0x8a6a4a, 0.85, 0.0);

  // ================================================================= la mesa
  const mesa = pieza('mesa', { dist: 0 });
  const ME = M.mesa;
  caja(ME.ancho, ME.grosor, ME.fondo, madera, 0, -ME.grosor / 2, 0, mesa);
  caja(ME.ancho, 4, 3, maderaOsc, 0, -ME.grosor / 2, ME.fondo / 2 + 1.5, mesa);

  // ================================================================= la tarjeta portadora (carrier board)
  // centrada en x = 0, con su orilla de puertos atrás (z negativo)
  const yP = P.patas;                                    // la cara de abajo de la tarjeta
  const yS = yP + P.grosor;                              // la cara de arriba
  const zA = -P.fondo / 2, zF = P.fondo / 2, xI = -P.ancho / 2, xD = P.ancho / 2;
  const portadora = pieza('portadora', { dist: 0 });
  caja(P.ancho, P.grosor, P.fondo, MT.pcb, 0, yP + P.grosor / 2, 0, portadora);
  for (const x of [xI + 4, xD - 4]) for (const z of [zA + 4, zF - 4]) cil(2.6, yP, MT.goma, x, yP / 2, z, portadora, { seg: 10 });
  // los puertos en la orilla de atrás: cada uno con su ancho, alto y su x (de la ficha, aproximados sobre la foto)
  const PU = P.puertos;
  const puerto = (k) => PU.find((p) => p.id === k);
  const enOrilla = (p, mat, extra = 0) => caja(p.ancho, p.alto, p.fondo, mat, p.x, yS + p.alto / 2, zA + p.fondo / 2 - 1 + extra, portadora);
  enOrilla(puerto('dc'), MT.negro); cil(2.2, 2, MT.hueco, puerto('dc').x, yS + puerto('dc').alto / 2, zA - 1.2, portadora, { eje: 'z', seg: 14 });
  enOrilla(puerto('dp'), MT.plata); caja(puerto('dp').ancho - 3, puerto('dp').alto - 2, 1, MT.hueco, puerto('dp').x, yS + puerto('dp').alto / 2, zA - 1.4, portadora);
  for (const id of ['usb1', 'usb2']) {
    const p = puerto(id);
    enOrilla(p, MT.plata);
    for (const k of [0, 1]) caja(p.ancho - 2, 2, 1, MT.usb3, p.x, yS + p.alto * (k ? 0.72 : 0.28), zA - 1.4, portadora);
  }
  enOrilla(puerto('rj45'), MT.plata); caja(puerto('rj45').ancho - 4, puerto('rj45').alto - 4, 1, MT.hueco, puerto('rj45').x, yS + puerto('rj45').alto / 2, zA - 1.4, portadora);
  caja(2.2, 1.6, 0.6, MT.led, puerto('rj45').x - 5, yS + puerto('rj45').alto - 2, zA - 1.6, portadora);
  enOrilla(puerto('usbc'), MT.plata); caja(puerto('usbc').ancho - 2, puerto('usbc').alto - 1.4, 1, MT.hueco, puerto('usbc').x, yS + puerto('usbc').alto / 2, zA - 1.4, portadora);
  // el zócalo del módulo (SO-DIMM de 260 pines): una ranura negra a lo ancho
  const zMod = zF - MO.desde_frente - MO.fondo / 2, xMod = MO.x;
  caja(MO.ancho + 4, 5, 6, MT.negro, xMod, yS + 2.5, zMod + MO.fondo / 2 - 2, portadora);
  // los pines de botones («Button Header»: no hay botón de encendido; con un puente cambia el arranque solo), en la orilla del frente
  caja(15, 2.5, 5, MT.negro, xI + 20, yS + 1.25, zF - 4, portadora);
  // chips de la tarjeta (el de red, el de USB, el regulador) y los capacitores
  copias(6, 1.2, 6, MT.chip, [[xD - 22, yS + 0.6, zA + 20], [xD - 36, yS + 0.6, zA + 22], [xI + 24, yS + 0.6, zA + 20]], portadora);
  copias(2, 2.4, 2, MT.plasticoGris, Array.from({ length: 10 }, (_, k) => [xI + 8 + k * 2.6, yS + 1.2, zA + 30]), portadora);

  // ---------------------------------------------------------------- el conector de 40 pines (GPIO), en la orilla de la izquierda
  const gpio = pieza('gpio', { sale: [0, 1, 0], dist: 0, padre: portadora });
  {
    const G = P.gpio, c = conector(2, 20, 2.54, { alto: 8.5, mat: MT.negro, seguro: false, pinMat: MT.oro });
    c.rotation.x = -Math.PI / 2; c.rotation.z = Math.PI / 2;
    c.position.set(G.x, yS, G.z); gpio.add(c);
  }

  // ---------------------------------------------------------------- abajo: el disco NVMe y la tarjeta Wi-Fi en sus M.2
  const yAbajo = yP - 0.2;
  const nvme = pieza('nvme', { sale: [0, -1, 0.4], dist: 70, padre: portadora });
  {
    const x0 = NV.x, z0 = NV.z;
    caja(NV.largo, NV.grosor, NV.ancho, MT.pcbVerde, x0, yAbajo - NV.grosor / 2 - 1.2, z0, nvme);
    copias(10, 1, 14, MT.chip, [[x0 - 18, yAbajo - NV.grosor - 1.6, z0], [x0 + 2, yAbajo - NV.grosor - 1.6, z0], [x0 + 22, yAbajo - NV.grosor - 1.6, z0]], nvme);
    caja(6, 3, NV.ancho, MT.negro, x0 - NV.largo / 2 - 1, yAbajo - 1.5, z0, nvme);           // la ranura M.2
    cil(1.6, 3, MT.oro, x0 + NV.largo / 2 - 2, yAbajo - 1.5, z0, nvme, { seg: 8 });           // su tornillo
  }
  const wifi = pieza('wifi', { sale: [0, -1, -0.4], dist: 60, padre: portadora });
  {
    caja(WF.largo, 1, WF.ancho, MT.pcbVerde, WF.x, yAbajo - 1.7, WF.z, wifi);
    caja(WF.largo - 8, 1.2, WF.ancho - 6, MT.plata, WF.x + 2, yAbajo - 2.8, WF.z, wifi);      // su blindaje
    for (const s of [-1, 1]) cil(1, 1.2, MT.oro, WF.x + WF.largo / 2 - 4, yAbajo - 3.2, WF.z + s * 5, wifi, { seg: 8 });   // las antenas (sus conectores)
  }

  // ================================================================= el módulo Jetson Orin Nano (la computadora)
  const yM = yS + MO.alto;                               // el módulo va paralelo a la tarjeta, sobre su zócalo
  const modulo = pieza('modulo', { sale: [0, 1, 0.5], dist: 80, padre: portadora });
  caja(MO.ancho, 1.2, MO.fondo, MT.pcbVerde, xMod, yM, zMod, modulo);
  caja(MO.chip, 1.4, MO.chip, MT.chip, xMod - 6, yM + 1.3, zMod + 2, modulo);             // el chip Orin (CPU y GPU)
  copias(10, 1, 12, MT.chip, [[xMod + 16, yM + 1.1, zMod - 8], [xMod + 16, yM + 1.1, zMod + 9]], modulo);   // la memoria LPDDR5
  copias(MO.ancho - 6, 0.4, 2, MT.oro, [[xMod, yM - 0.7, zMod + MO.fondo / 2 - 1]], modulo);                // los contactos del borde
  // la microSD: entra por debajo del módulo, en su ranura (se ve de lado)
  const microsd = pieza('microsd', { sale: [-1, 0, 0], dist: 45, padre: modulo });
  caja(SD.largo, SD.grosor, SD.ancho, MT.negro, xMod - MO.ancho / 2 + SD.largo / 2 - SD.asoma, yM - 1.2, zMod - 6, microsd);
  caja(2, SD.grosor + 0.1, SD.ancho - 2, MT.plasticoGris, xMod - MO.ancho / 2 - SD.asoma + 1, yM - 1.2, zMod - 6, microsd);
  caja(12, 2.2, SD.ancho + 2, MT.plata, xMod - MO.ancho / 2 + 6, yM - 1.6, zMod - 6, modulo);   // la ranura

  // ---------------------------------------------------------------- el disipador con su ventilador
  const disipador = pieza('disipador', { sale: [0, 1, 0], dist: 130, padre: modulo });
  {
    const y0 = yM + 2.2;
    caja(DS.ancho, 2.4, DS.fondo, MT.aluOsc, xMod, y0 + 1.2, zMod, disipador);
    const aletas = Math.floor(DS.ancho / 2.6);
    copias(0.9, DS.alto - 4, DS.fondo - 2, MT.alu, Array.from({ length: aletas }, (_, k) => [xMod - DS.ancho / 2 + 1.3 + k * 2.6, y0 + 2.4 + (DS.alto - 4) / 2, zMod]), disipador);
    const v = ventilador(DS.ventilador, DS.ventilador_grueso, { rpm: 1400 });
    v.rotation.x = -Math.PI / 2; v.position.set(xMod, y0 + DS.alto + DS.ventilador_grueso / 2, zMod); disipador.add(v);
  }

  // ================================================================= la fuente, el monitor, el teclado y el router
  // la fuente de corriente: un eliminador sobre la mesa, a la izquierda
  const fuente = pieza('fuente', { sale: [-1, 0, 0], dist: 40 });
  const pF = V3(F.x, F.alto / 2, F.z);
  caja(F.largo, F.alto, F.ancho, MT.negro, pF.x, pF.y, pF.z, fuente);
  caja(F.largo - 10, 0.6, F.ancho - 10, MT.plastico, pF.x, F.alto + 0.3, pF.z, fuente);
  // el monitor (atrás) con su pie
  const monitor = pieza('monitor', { sale: [0, 0, -1], dist: 120 });
  const pM = V3(MN.x, MN.pie_alto + MN.alto / 2, MN.z);
  caja(MN.ancho, MN.alto, MN.grosor, MT.negro, pM.x, pM.y, pM.z, monitor);
  const pantalla = caja(MN.ancho - 16, MN.alto - 20, 1, std(0x1b2a44, 0.3, 0.05), pM.x, pM.y + 4, pM.z + MN.grosor / 2 + 0.2, monitor);
  pantalla.userData.solo = true;
  caja(40, MN.pie_alto, 24, MT.plastico, pM.x, MN.pie_alto / 2, pM.z - 10, monitor);
  caja(MN.base_ancho, 6, MN.base_fondo, MT.plastico, pM.x, 3, pM.z - 10, monitor);
  // el teclado (adelante)
  const teclado = pieza('teclado', { sale: [0, 0, 1], dist: 80 });
  {
    const pT = V3(TC.x, TC.alto / 2, TC.z);
    caja(TC.ancho, TC.alto, TC.fondo, MT.plastico, pT.x, pT.y, pT.z, teclado);
    const teclas = [];
    for (let f = 0; f < 5; f++) for (let c = 0; c < 14; c++) teclas.push([pT.x - TC.ancho / 2 + 12 + c * ((TC.ancho - 24) / 13), TC.alto + 1, pT.z - TC.fondo / 2 + 14 + f * ((TC.fondo - 24) / 4)]);
    copias(15, 3, 15, MT.plasticoGris, teclas, teclado);
  }
  // el router de tu casa (a la derecha)
  const router = pieza('router', { sale: [1, 0, 0], dist: 60 });
  caja(RT.ancho, RT.alto, RT.fondo, MT.blanco, RT.x, RT.alto / 2, RT.z, router);
  copias(1, 2, 2, MT.led, [0, 1, 2, 3].map((k) => [RT.x - RT.ancho / 2 + 20 + k * 10, RT.alto * 0.6, RT.z + RT.fondo / 2 + 0.2]), router);
  for (const s of [-1, 1]) cil(3, 70, MT.blanco, RT.x + s * (RT.ancho / 2 - 12), RT.alto + 35, RT.z - RT.fondo / 2 + 6, router, { seg: 10 });

  // ================================================================= los cables
  // de una orilla del puerto, por la mesa, a la otra pieza. Los puntos van en milímetros.
  const atras = (p, d = 0) => V3(p.x, yS + p.alto / 2, zA - 3 - d);
  const sobreMesa = (x, z, h = 4) => V3(x, h, z);
  const negro = MT.negro, gris = std(0x2f6fd6, 0.6, 0.05);
  {
    const p = atras(puerto('dc'));
    cordon('corriente', [p, atras(puerto('dc'), 25), sobreMesa(p.x - 30, zA - 60), sobreMesa(pF.x + F.largo / 2 + 60, pF.z + 20), V3(pF.x + F.largo / 2 + 4, F.alto / 2, pF.z)], 1.8, negro, { clavija: [5.5, 5.5, 12] });
  }
  {
    const p = atras(puerto('dp'));
    cordon('video', [p, atras(puerto('dp'), 30), sobreMesa(p.x - 10, zA - 90), sobreMesa(pM.x - 40, pM.z + 40), V3(pM.x - 60, MN.pie_alto + 30, pM.z - MN.grosor / 2 - 2)], 2.4, negro, { clavija: [18, 6, 12] });
  }
  {
    const p = atras(puerto('usb1'));
    cordon('teclado_usb', [V3(p.x, yS + puerto('usb1').alto * 0.28, zA - 3), V3(p.x, yS + 3, zA - 30), sobreMesa(p.x + 40, zA - 50), sobreMesa(TC.x + TC.ancho / 2 + 50, TC.z - 20), V3(TC.x + TC.ancho / 2 - 20, TC.alto / 2 + 2, TC.z - TC.fondo / 2 - 2)], 1.6, negro, { clavija: [12, 4.5, 14] });
  }
  {
    const p = atras(puerto('rj45'));
    cordon('red', [p, atras(puerto('rj45'), 30), sobreMesa(p.x + 30, zA - 70), sobreMesa(RT.x - RT.ancho / 2 - 40, RT.z), V3(RT.x - RT.ancho / 2 - 2, RT.alto / 2, RT.z)], 2.2, gris, { clavija: [12, 10, 16] });
  }

  // la memoria USB con el instalador (Jetson ISO), en el USB de abajo del segundo par
  const memoria = pieza('memoria', { sale: [0, 0, -1], dist: 50, padre: portadora });
  {
    const MU = M.memoria, p = puerto('usb2'), y = yS + p.alto * 0.28;
    caja(MU.metal, 4.5, MU.metal, MT.plata, p.x, y, zA - 3 + 2 - MU.metal / 2 + 6, memoria);
    caja(MU.ancho, MU.alto, MU.largo, std(0xd8343a, 0.5, 0.05), p.x, y, zA - 3 - MU.largo / 2 + 2 - MU.metal / 2 + 6, memoria);
  }
  // el cable del ventilador: de la orilla del disipador a su conector de 4 pines en la tarjeta
  {
    const H = P.ventilador, xV = xMod + DS.ancho / 2 - 6, yV = yM + 2.2 + DS.alto + DS.ventilador_grueso / 2;
    caja(H.ancho, H.alto, H.fondo, MT.blanco, H.x, yS + H.alto / 2, H.z, portadora);
    cordon('ventilador', [V3(xV, yV, zMod - 8), V3(xV + 6, yV + 2, zMod - 14), V3(H.x + 4, yS + 10, H.z + 2), V3(H.x, yS + H.alto + 0.4, H.z)], 0.9, MT.negro, { clavija: [H.ancho - 1, 3, 4] });
  }

  // ================================================================= «Ármala»: lo propio de la Jetson
  // El kit llega con el módulo y su disipador puestos; aquí se ven entrar para saber qué es cada cosa. La microSD entra
  // de lado, en la ranura de abajo del módulo; el NVMe, por abajo de la tarjeta (la mesa se esconde para verlo); los
  // cables, por la orilla de atrás, y la corriente al final: el kit se prende solo al conectarla.
  // Al encender: la luz de la tarjeta y, si llega la imagen, la pantalla del monitor.
  const luz = caja(2.4, 1.2, 1.6, MT.led, P.luz.x, yS + 0.6, P.luz.z, portadora);
  luz.userData.solo = true; luz.visible = false;
  const pantallaOn = std(0x2a6fd8, 0.35, 0.05);
  if (pantallaOn.emissive) { pantallaOn.emissive = new THREE.Color(0x1d4fb0); pantallaOn.emissiveIntensity = 0.9; }
  const pantallaOff = pantalla.material;
  const ponPantalla = (on) => { pantalla.material = on ? pantallaOn : pantallaOff; pantalla.userData.m0 = pantalla.material; };
  // la falla de la corriente: un cargador USB-C (el de un celular o una laptop) en el USB-C, que solo es de datos
  {
    const p = puerto('usbc'), a = V3(p.x, yS + p.alto / 2, zA - 3);
    cordon('corriente_usbc', [a, V3(p.x, yS + 2, zA - 30), sobreMesa(p.x + 40, zA - 80), sobreMesa(RT.x - RT.ancho / 2 - 30, RT.z + RT.fondo / 2 + 40)], 1.6, MT.blanco, { clavija: [8.4, 2.6, 10] });
    cables.corriente_usbc.grupo.visible = false;
    K.TX.cables.corriente_usbc = K.TX.cables.corriente;
  }
  const OBJ = { modulo, disipador, microsd, nvme, memoria, mesa, portadora, wifi, gpio, fuente, monitor, teclado, router };
  const abajo = V3(0.25, -0.9, 0.55);
  const armado = {
    obj: OBJ,
    siempre: ['mesa', 'portadora', 'wifi', 'gpio', 'fuente', 'monitor', 'teclado', 'router'],
    gira: { disipador: 'ventilador' },
    atras: ['video', 'teclado_usb', 'red', 'corriente'],
    dirFrente: V3(0.45, 0.8, 1), dirAtras: V3(0.3, 1.8, 0.55),          // los cables, casi desde arriba: desde atrás estorba el monitor
    // se encuadra la tarjeta (con lo que espera fuera), no el cable entero hasta el monitor o el router
    verCable: false,
    verTambien: () => new THREE.Box3().setFromObject(portadora),
    dirDe: (id) => ({ microsd: V3(-1, 0.45, 0.55), nvme: abajo, ventilador: V3(0.6, 0.9, 0.6) })[id] || null,
    // la microSD espera a un lado de su ranura; el módulo, arriba de su zócalo; el NVMe, debajo de la tarjeta
    metaActual: (id) => ({ microsd: V3(-45, 0, 0), modulo: V3(0, 60, 25), disipador: V3(0, 60, 0), nvme: V3(0, -40, 20) })[id] || null,
    visibles: (v, P, idAct) => {
      // el NVMe se pone por abajo: se esconde lo que estorba al mirar desde ahí
      for (const o of [mesa, monitor, teclado, router, fuente]) o.visible = idAct !== 'nvme';
      const usbc = v.hecho.corriente === 'usbc';
      cables.corriente_usbc.grupo.visible = usbc;
      if (usbc) cables.corriente.grupo.visible = false;
    },
    soltar: () => { mesa.visible = true; luz.visible = false; ponPantalla(false); cables.corriente_usbc.grupo.visible = false; },
    // (la memoria USB se quita al terminar de instalar; al volver a armar, aplicarArmado la pone otra vez)
    alEncender: (e) => { luz.visible = !!(e && e.giran.luz); ponPantalla(!!(e && e.giran.pantalla)); if (e && e.giran.usbFuera) memoria.visible = false; },
    estado: () => ({ mesa: mesa.visible, luz: luz.visible, pantalla: pantalla.material === pantallaOn, usbc: cables.corriente_usbc.grupo.visible }),
  };

  // ---------------------------------------------------------------- las vistas (en mm) y lo que el motor necesita saber
  const altoK = yM + DS.alto + DS.ventilador_grueso + 4;
  return {
    vistas: {
      mesa: { caja: [V3(-170, 0, -110), V3(190, 60, TC.z + TC.fondo / 2)], dir: V3(0.3, 0.8, 1) },
      todo: { caja: [V3(F.x - F.largo / 2 - 20, 0, MN.z - 40), V3(RT.x + RT.ancho / 2 + 20, MN.pie_alto + MN.alto, TC.z + TC.fondo / 2 + 20)], dir: V3(0.25, 0.75, 1) },
      jetson: { caja: [V3(xI - 6, 0, zA - 14), V3(xD + 6, altoK, zF + 4)], dir: V3(0.5, 0.75, 1) },
      puertos: { caja: [V3(xI - 4, 0, zA - 16), V3(xD + 4, yS + 18, zA + 16)], dir: V3(0.15, 0.35, -1) },
      modulo: { caja: [V3(xMod - MO.ancho / 2 - 8, yS, zMod - MO.fondo / 2 - 4), V3(xMod + MO.ancho / 2 + 4, altoK, zMod + MO.fondo / 2 + 4)], dir: V3(-0.5, 0.9, 0.7) },
      arranque: { caja: [V3(-MN.ancho / 2 - 10, 0, MN.z - 20), V3(MN.ancho / 2 + 10, MN.pie_alto + MN.alto, zF + 10)], dir: V3(0.2, 0.55, 1) },
      abajo: { caja: [V3(xI - 4, -2, zA - 4), V3(xD + 4, yS, zF + 4)], dir: V3(0.2, -0.9, 0.6) },
    },
    vistaInicial: 'mesa',
    // al arrancarla: la Jetson y el monitor, para ver la pantalla prenderse
    vistaEncender: 'arranque',
    // por abajo, la mesa estorba: se esconde mientras se mira desde ahí
    alVer: (v) => { mesa.visible = v !== 'abajo'; },
    caja: ['mesa'],
    encuadre: ['portadora', 'modulo', 'disipador', 'nvme', 'wifi', 'microsd'],
    dirDespiece: V3(0.4, 0.8, 1),
    armado,
    api: () => ({
      // para las pruebas: la caja (en mm) de una pieza
      cajaPieza: (id) => { const b = new THREE.Box3().setFromObject(K.piezas[id]); return { min: b.min.divideScalar(0.01).toArray().map(Math.round), max: b.max.divideScalar(0.01).toArray().map(Math.round) }; },
    }),
  };
}

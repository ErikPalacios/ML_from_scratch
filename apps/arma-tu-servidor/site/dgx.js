// La escena 3D de «El DGX por dentro» (simulador 13): un NVIDIA DGX B200 de 10U en su rack, pieza por pieza y cable
// por cable. El motor (luz, materiales, cables, despiece, elegir, vistas, «Ármalo») vive en motor3d.js. El tamaño del
// chasis es de NVIDIA; dónde va cada pieza por dentro es aproximado (de las figuras de la guía y del manual de
// servicio, que no dan cotas): lo dice content/equipos/dgx.json (medidas.nota) y la página.
// Coordenadas, en mm: x crece del frente hacia atrás, y hacia arriba (el piso del rack en 0) y z a lo ancho. Visto de
// frente, +z es la derecha; visto desde atrás, +z es la izquierda (por eso la PSU0 y el OSFP1 quedan en +z).
// Lo que dibuja:
//   - el rack con la repisa fija, las dos PDU (A roja, B azul), el switch de administración y la charola de la fibra;
//   - el chasis con sus orejas, la tapa, el midplane (con las barras de energía de abajo, aproximadas) y el panel;
//   - al frente: el bisel, los 20 módulos de ventilador (dos ventiladores en fila cada uno), los 8 U.2 y la consola;
//   - la bandeja de GPUs (arriba): la HGX B200 con las 8 B200 en dos filas de cuatro, sus disipadores, los 2 NVSwitch
//     en medio y las pistas NVLink (9 enlaces de cada GPU a cada NVSwitch);
//   - la bandeja de la tarjeta madre (en medio): 2 CPUs con sus disipadores, los 32 DIMMs, los deflectores, los 2
//     switches PCIe, los 2 módulos de red (4 ConnectX-7 cada uno) con sus 4 cables DensiLink a la placa de los OSFP, el
//     TPM, la pila, las cuatro ranuras (2 BlueField-3, la de 100 GbE y el riser de las M.2), el BMC y los puertos;
//   - las 6 fuentes abajo atrás (PSU0 a PSU5) y sus cordones C19, tres a cada PDU;
//   - las bandejas salen por atrás (control «Las bandejas»): así se ve la tarjeta madre, que va debajo de las GPUs.
import { crearEquipo3D } from './motor3d.js';

export function crear(contenedor, D, opciones) { return crearEquipo3D(contenedor, D, opciones, construir); }

export function construir(K) {
  const { THREE, V3, MT, std, raiz, M, caja, cil, copias, placa, ventilador, pieza, sub, piezas, piezaDe, haz, cables, CONN, curva, juntar, grupoCable } = K;
  const R = M.rack, CH = M.chasis, FR = M.frente, GT = M.gpu_tray, MB = M.mb_tray, F = M.fuente, U = R.u;
  const yU = (k) => 10 + (k - 1) * U;
  const XF = -3, XB = XF + 860;                         // la cara de los postes de adelante y la de los de atrás
  const X0 = 0, X1 = CH.fondo, Y0 = yU(R.dgx_u), Y1 = Y0 + CH.alto, Z0 = -CH.ancho / 2, Z1 = CH.ancho / 2;
  const XM = M.midplane.x;                              // la cara de atrás del midplane: aquí empiezan las bandejas
  const top = yU(R.unidades + 1);
  // materiales propios: el dorado del bisel, el verde de NVLink y el aqua de la fibra
  const dorado = std(0xc8a565, 0.45, 0.6), nvl = std(0x76b900, 0.4, 0.05, { emissive: 0x2c4a00 }), pci = std(0x7a5cff, 0.45, 0.05, { emissive: 0x1d1240 });
  const fibra = std(0x2fb7c9, 0.5, 0.05), cobreRed = std(0xe0a030, 0.5, 0.05), negroCable = std(0x16171b, 0.7, 0.05);
  const ledVerde = MT.led, ledAmbar = MT.ledAmbar, ledApagado = std(0x2a2c30, 0.6, 0.05);
  // un manojo de tubos en un solo objeto (una llamada de dibujo): las pistas NVLink, la fibra, los DensiLink…
  const manojo = (id, curvas, mat, { padre = raiz, punta = 6 } = {}) => {
    const g = grupoCable(id, padre), partes = [];
    for (const c of curvas) {
      const cu = curva(c.pts), N = Math.max(16, Math.min(90, Math.round(cu.getLength() / 10)));
      partes.push({ g: new THREE.TubeGeometry(cu, N, c.r, 6, false) });
      if (punta) for (const [u, s] of [[0, 1], [1, -1]]) {
        const p = cu.getPointAt(u), t = cu.getTangentAt(u).multiplyScalar(s), m = new THREE.Matrix4().makeBasis(...base(t)).setPosition(p.clone().addScaledVector(t, punta / 2));
        partes.push({ g: new THREE.BoxGeometry(c.r * 3.4, c.r * 3.4, punta), m });
      }
    }
    const m = new THREE.Mesh(juntar(partes), mat); m.userData.cable = id; g.add(m);
    for (const c of curvas) cables[id].hilos.push(null);
    cables[id].puntas = [curvas[0].pts[0].clone(), curvas[0].pts[curvas[0].pts.length - 1].clone()];
    cables[id].curvas = curvas.map((c) => c.pts);     // («Hazlo trabajar» ilumina estos mismos caminos)
    return m;
  };
  function base(t) { const z = t.clone().normalize(), a = Math.abs(z.y) < 0.9 ? V3(0, 1, 0) : V3(1, 0, 0), x = a.clone().cross(z).normalize(), y = z.clone().cross(x); return [x, y, z]; }

  // ================================================================= el rack: postes, repisa, PDU, switch y charola
  const rack = pieza('rack', { dist: 0 });
  for (const x of [XF, XB]) for (const s of [-1, 1]) {
    const zP = s * (R.hueco + R.panel) / 4, anchoP = (R.panel - R.hueco) / 2;
    caja(2, top, anchoP, MT.zincOsc, x + 1, top / 2, zP, rack);
    caja(R.poste_fondo, top, 2, MT.zincOsc, x + (x === XF ? 1 : -1) * R.poste_fondo / 2, top / 2, s * (R.panel / 2 - 1), rack);
    const ag = []; for (let k = 0; k < R.unidades; k++) for (const hh of R.agujeros) ag.push([x + (x === XF ? -0.2 : 2.2), 10 + k * U + hh, zP]);
    copias(0.6, R.agujero, R.agujero, MT.hueco, ag, rack);
  }
  for (const y of [5, top + 5]) { for (const s of [-1, 1]) caja(XB - XF, 10, 40, MT.chapa, (XF + XB) / 2, y, s * (R.panel / 2 - 20), rack); for (const x of [XF, XB]) caja(40, 10, R.panel, MT.chapa, x + (x === XF ? 20 : -20), y, 0, rack); }
  const repisa = pieza('repisa', { sale: [-1, 0, 0], dist: 260 });
  for (const s of [-1, 1]) {
    caja(XB - XF - 4, 3, 40, MT.zinc, (XF + XB) / 2, Y0 - 1.5, s * (CH.ancho / 2 - 14), repisa);              // la repisa (un ángulo de cada lado)
    caja(XB - XF - 4, 30, 3, MT.zinc, (XF + XB) / 2, Y0 + 12, s * (CH.ancho / 2 + 3), repisa);
    for (const x of [XF + 3, XB - 3]) caja(3, 60, (R.panel - CH.ancho) / 2 + 12, MT.zinc, x, Y0 + 20, s * (R.panel / 2 - 14), repisa);
  }
  const PD = R.pdu, xPdu = X1 + 95;
  const pdus = ['a', 'b'].map((l) => {
    const g = pieza(`pdu_${l}`, { sale: [0, 0, l === 'a' ? 1 : -1], dist: 160 });
    const z = (l === 'a' ? 1 : -1) * (R.panel / 2 + 70), y0 = 40;
    caja(PD.fondo, PD.alto, PD.ancho, l === 'a' ? MT.rojo : MT.azul, xPdu, y0 + PD.alto / 2, z, g);
    const sal = Array.from({ length: PD.c19 }, (_, k) => [xPdu - PD.fondo / 2 - 2, y0 + 70 + k * 80, z]);
    copias(4, 26, 32, MT.negro, sal, g); copias(1, 14, 20, MT.hueco, sal.map((p) => [p[0] - 2.2, p[1], p[2]]), g);
    caja(2, 16, 30, MT.ledAzul, xPdu - PD.fondo / 2 - 1, y0 + PD.alto - 30, z, g);
    caja(60, 40, 50, MT.negro, xPdu, 20, z, g);                                                          // su clavija al piso
    return { g, z, sal };
  });
  const sw = pieza('switch_adm', { sale: [0, 1, 0], dist: 120 });
  const ySw = yU(R.switch_u) + 0.6;
  caja(300, U - 1.5, R.hueco - 10, MT.chapa, XB - 150, ySw + U / 2, 0, sw);
  const pSw = Array.from({ length: 24 }, (_, k) => [XB + 0.6, ySw + (k % 2 ? 12 : 30), -180 + Math.floor(k / 2) * 30]);
  copias(1, 12, 14, MT.hueco, pSw, sw);
  const charola = pieza('charola', { sale: [0, 1, 0], dist: 200 });
  const yCh = top + 90, amarillo = std(0xf2c230, 0.5, 0.05);
  caja(560, 5, 180, amarillo, XB + 340, yCh, 0, charola);
  for (const s of [-1, 1]) caja(560, 60, 5, amarillo, XB + 340, yCh + 30, s * 90, charola);

  // ================================================================= el chasis (10U), el midplane y el panel
  const chasis = pieza('chasis', { dist: 0 });
  const P = CH.pared;
  caja(X1 - X0, P, CH.ancho, MT.chapa, (X0 + X1) / 2, Y0 + P / 2, 0, chasis);
  for (const z of [Z0, Z1]) caja(X1 - X0, CH.alto, P, MT.chapa, (X0 + X1) / 2, Y0 + CH.alto / 2, z + (z < 0 ? P / 2 : -P / 2), chasis);
  // las orejas, con los 8 tornillos al rack (4 de cada lado)
  const oreja = (CH.orejas - CH.ancho) / 2;
  for (const s of [-1, 1]) {
    caja(3, CH.alto - 4, oreja, MT.chapa, X0 - 1.5, Y0 + CH.alto / 2, s * (CH.ancho / 2 + oreja / 2), chasis);
    for (const y of [40, 150, 300, 400]) cil(4, 5, MT.plata, X0 - 4, Y0 + y, s * (CH.ancho / 2 + oreja / 2), chasis, { eje: 'x', seg: 10 });
  }
  // la tapa de arriba (se quita para ver adentro)
  const tapa = new THREE.Mesh(new THREE.BoxGeometry(X1 - X0 - 4, 1.5, CH.ancho), MT.chapa);
  tapa.position.set((X0 + X1) / 2, Y1 - 0.75, 0); chasis.add(tapa);
  // la jaula de las fuentes (abajo atrás) y el frente de la franja de abajo
  caja(F.largo + 10, 2, CH.ancho - 4, MT.chapaIn, X1 - F.largo / 2 - 5, Y0 + F.alto + 8, 0, chasis);
  const midplane = pieza('midplane', { sale: [0, 1, 0], dist: 520, padre: chasis });
  {
    // la placa con sus huecos para el aire (aproximado) y sus conectores: las bandejas atrás, los U.2 adelante
    const huecos = [];
    for (let i = 0; i < 6; i++) for (let j = 0; j < 5; j++) huecos.push([-CH.ancho / 2 + 40 + i * 73, -CH.alto / 2 + 140 + j * 58, 46, 34, 4]);
    const mp = placa(CH.ancho - 6, CH.alto - 8, M.midplane.grueso, huecos, MT.pcbVerde); mp.rotation.y = Math.PI / 2; mp.position.set(XM - M.midplane.grueso / 2, Y0 + CH.alto / 2, 0); midplane.add(mp);
    const conGpu = Array.from({ length: 8 }, (_, k) => [XM + 6, Y0 + GT.y0 + 30, -190 + k * 54]);
    const conMb = Array.from({ length: 6 }, (_, k) => [XM + 6, Y0 + MB.y0 + 40, -180 + k * 72]);
    copias(12, 24, 40, MT.negro, [...conGpu, ...conMb], midplane);
    // las barras de energía: de la distribución de atrás (frente a las fuentes) al midplane, por el piso (aproximado)
    const xPdb = X1 - F.largo - 12;
    caja(10, F.alto + 4, CH.ancho - 8, MT.pcbVerde, xPdb, Y0 + F.alto / 2 + 4, 0, midplane);
    for (const s of [-1, 1]) caja(xPdb - XM, 8, 30, MT.cobre, (xPdb + XM) / 2, Y0 + 14 + (s > 0 ? 18 : 0), s * 60, midplane);
  }
  // el panel del frente: encendido (con su luz), ID (azul) y la luz de falla, en la oreja derecha
  const panel = pieza('panel', { sale: [-1, 0, 0], dist: 40, padre: chasis });
  const zPanel = CH.ancho / 2 + oreja / 2, xPanel = X0 - 3.5;
  cil(5, 3, MT.plata, xPanel, Y1 - 28, zPanel, panel, { eje: 'x', seg: 20 });
  cil(4, 3, MT.plastico, xPanel, Y1 - 50, zPanel, panel, { eje: 'x', seg: 16 });
  caja(1, 5, 5, MT.plastico, xPanel, Y1 - 68, zPanel, panel);
  const luzBoton = new THREE.Mesh(new THREE.TorusGeometry(5.6, 1, 6, 24), ledApagado); luzBoton.rotation.y = Math.PI / 2; luzBoton.position.set(xPanel - 1.6, Y1 - 28, zPanel); luzBoton.userData.solo = true; panel.add(luzBoton);
  const luzId = new THREE.Mesh(new THREE.BoxGeometry(1, 3, 3), MT.ledAzul); luzId.position.set(xPanel - 1.6, Y1 - 50, zPanel); luzId.userData.solo = true; luzId.visible = false; panel.add(luzId);
  const luzFalla = new THREE.Mesh(new THREE.BoxGeometry(1, 4, 4), ledApagado); luzFalla.position.set(xPanel - 1.2, Y1 - 68, zPanel); luzFalla.userData.solo = true; panel.add(luzFalla);

  // ================================================================= el frente: bisel, ventiladores, U.2 y consola
  const yVent = Y0 + FR.franja, altoFila = (Y1 - 2 - yVent) / 4, anchoCol = CH.ancho / 5;
  const bisel = pieza('bisel', { sale: [-1, 0, 0], dist: 240, padre: chasis });
  {
    const yB = (yVent + Y1) / 2, altoB = Y1 - yVent;
    caja(4, altoB, CH.ancho, dorado, X0 - FR.bisel + 2, yB, 0, bisel);
    for (const s of [-1, 1]) caja(FR.bisel, altoB, 10, MT.chapa, X0 - FR.bisel / 2, yB, s * (CH.ancho / 2 - 5), bisel);   // las manijas de los lados
    const hoyos = []; for (let i = 0; i < 34; i++) for (let j = 0; j < 26; j++) hoyos.push([X0 - FR.bisel - 0.2, yVent + 10 + j * ((altoB - 20) / 25), Z0 + 22 + i * ((CH.ancho - 44) / 33)]);
    copias(1, 7, 7, MT.hueco, hoyos, bisel);
  }
  const ventiladores = pieza('ventiladores', { sale: [-1, 0, 0], dist: 220, padre: chasis });
  const modulos = [];
  for (let r = 0; r < 4; r++) for (let c = 0; c < 5; c++) {
    const falta = r === 2 && c === 2;             // el 3-3: el que se deja fuera en «Ármalo»
    const g = falta ? sub(ventiladores, [-1, 0, 0], 0) : ventiladores;
    const y = yVent + (r + 0.5) * altoFila, z = Z0 + (c + 0.5) * anchoCol, fondo = FR.fondo_ventilador, lado = Math.min(altoFila, anchoCol) - 8;
    for (const [dy, dz, w, h] of [[lado / 2 + 1, 0, lado + 6, 3], [-lado / 2 - 1, 0, lado + 6, 3], [0, lado / 2 + 1, 3, lado], [0, -lado / 2 - 1, 3, lado]]) caja(fondo, h, w === lado + 6 ? anchoCol - 4 : 3, MT.negro, X0 + 2 + fondo / 2, y + dy, z + dz, g);
    caja(3, 10, 14, MT.verde, X0 + 2, y + lado / 2 - 8, z - lado / 2 + 10, g);                                 // el botón para soltarlo
    const v = ventilador(lado - 4, 26, { rpm: 3600, aspas: 7 }); v.rotation.y = -Math.PI / 2; v.position.set(X0 + 20, y, z); g.add(v);
    // el de atrás (SPD_FAN_SYSn_R): sin aspas que giren, para no gastar llamadas de dibujo
    const aro = new THREE.Mesh(new THREE.TorusGeometry((lado - 4) * 0.46, 1.6, 6, 28), MT.ventilador); aro.rotation.y = Math.PI / 2; aro.position.set(X0 + fondo - 18, y, z); g.add(aro);
    cil((lado - 4) * 0.17, 20, MT.ventilador, X0 + fondo - 18, y, z, g, { eje: 'x', seg: 16 });
    if (falta) modulos.falta = g;
    modulos.push({ y, z });
  }
  const u2 = pieza('u2', { sale: [-1, 0, 0], dist: 200, padre: chasis });
  const U2P = FR.u2, bahias = [];
  {
    const cols = (lado) => (lado < 0 ? [Z0 + 14 + 41, Z0 + 14 + 41 + 84] : [Z1 - 14 - 41 - 84, Z1 - 14 - 41]);
    for (const lado of [-1, 1]) for (const [fi, y] of [[0, Y0 + 54], [1, Y0 + 12]]) for (const [ci, z] of cols(lado).entries()) bahias.push({ y, z, n: (lado < 0 ? 0 : 2) + ci + fi * 4 });
    for (const b of bahias) {
      caja(4, 38, 80, MT.negro, X0 + 4, b.y + 19, b.z, u2);                                                // el frente de la charola
      caja(2, 6, 60, MT.zinc, X0 + 1.5, b.y + 30, b.z, u2);                                                // su palanca
      caja(U2P.largo, U2P.alto, U2P.ancho, MT.aluOsc, X0 + 6 + U2P.largo / 2 + 20, b.y + 19, b.z, u2);       // el disco
      caja(1, 3, 3, MT.led, X0 + 1.8, b.y + 8, b.z + 32, u2);
    }
  }
  const consola = pieza('consola', { sale: [-1, 0, 0], dist: 150, padre: chasis });
  {
    const zc = 0, ancho = FR.consola;
    caja(50, FR.franja - 16, ancho, MT.chapaIn, X0 + 27, Y0 + FR.franja / 2, zc, consola);
    caja(2, FR.franja - 16, ancho, MT.chapa, X0 + 1, Y0 + FR.franja / 2, zc, consola);
    for (const z of [-40, -18]) caja(2, 7, 14, MT.usb3, X0, Y0 + 52, z, consola);                       // 2 USB
    caja(2, 10, 32, MT.azul, X0, Y0 + 30, 22, consola);                                                  // la VGA
    copias(1, 2, 2, MT.hueco, Array.from({ length: 12 }, (_, k) => [X0 - 0.2, Y0 + 62 + (k % 3) * 4, 30 + Math.floor(k / 3) * 4]), consola);   // el sensor de temperatura
    for (const s of [-1, 1]) cil(3, 4, MT.plata, X0, Y0 + 72, zc + s * (ancho / 2 - 10), consola, { eje: 'x', seg: 10 });   // sus 2 tornillos
  }

  // ================================================================= la bandeja de GPUs (arriba; sale por atrás)
  const gpuG = sub(raiz, [0, 0, 0], 0);
  const yG = Y0 + GT.y0, yPcb = yG + 4;
  const bandejaGpu = pieza('bandeja_gpu', { sale: [1, 0, 0], dist: 0, padre: gpuG });
  {
    caja(X1 - XM - 4, 2, CH.ancho - 6, MT.zincOsc, (XM + X1) / 2 + 2, yG + 1, 0, bandejaGpu);
    for (const s of [-1, 1]) caja(X1 - XM - 4, GT.alto, 2, MT.zincOsc, (XM + X1) / 2 + 2, yG + GT.alto / 2, s * (CH.ancho / 2 - 4), bandejaGpu);
    // atrás, la rejilla por donde sale el aire caliente y las manijas
    caja(3, GT.alto, CH.ancho - 6, MT.chapa, X1 - 1.5, yG + GT.alto / 2, 0, bandejaGpu);
    const rej = []; for (let i = 0; i < 22; i++) for (let j = 0; j < 12; j++) rej.push([X1 + 0.2, yG + 14 + j * 19, Z0 + 26 + i * 18.4]);
    copias(1, 13, 13, MT.hueco, rej, bandejaGpu);
    for (const s of [-1, 1]) caja(16, GT.alto - 60, 14, MT.zinc, X1 + 8, yG + GT.alto / 2, s * (CH.ancho / 2 - 22), bandejaGpu);
  }
  const hgx = pieza('hgx', { sale: [0, 1, 0], dist: 260, padre: gpuG });
  const xFila = [XM + 175, XM + 555], xSw = (xFila[0] + xFila[1]) / 2, zGpu = [-165, -55, 55, 165];
  {
    caja(X1 - XM - 40, 1.6, CH.ancho - 20, MT.pcb, (XM + X1) / 2 - 10, yPcb, 0, hgx);
    caja(14, 22, CH.ancho - 60, MT.negro, XM + 16, yPcb + 11, 0, hgx);                                   // los conectores al midplane
    copias(10, 2, 10, MT.chip, Array.from({ length: 8 }, (_, k) => [XM + 40, yPcb + 1.5, -175 + k * 50]), hgx);   // los retimers PCIe
  }
  const nvswitch = pieza('nvswitch', { sale: [0, 1, 0], dist: 160, padre: hgx });
  for (const s of [-1, 1]) {
    caja(GT.nvswitch, 4, GT.nvswitch, MT.chip, xSw, yPcb + 2.8, s * 80, nvswitch);
    caja(GT.nvswitch + 20, 6, GT.nvswitch + 10, MT.cobre, xSw, yPcb + 8, s * 80, nvswitch);
    copias(GT.nvswitch + 20, 70, 0.8, MT.alu, Array.from({ length: 16 }, (_, k) => [xSw, yPcb + 46, s * 80 - 30 + k * 4]), nvswitch);
  }
  const gpus = pieza('gpus', { sale: [0, 1, 0], dist: 200, padre: gpuG });
  const disip = pieza('disipadores_gpu', { sale: [0, 1, 0], dist: 330, padre: gpuG });
  const G = GT.gpu, GPUS = [];
  for (let k = 0; k < 8; k++) {
    const x = xFila[Math.floor(k / 4)], z = zGpu[k % 4];
    GPUS.push({ x, z });
    const gg = k === 3 ? sub(gpus, [0, 1, 0], 0) : gpus, dd = k === 3 ? sub(disip, [0, 1, 0], 0) : disip;
    if (k === 3) { GPUS.g3 = gg; GPUS.d3 = dd; }
    caja(G.x, 2, G.z, MT.pcbVerde, x, yPcb + 2.8, z, gg);                                                  // el módulo SXM
    caja(76, 3, 76, MT.plata, x, yPcb + 5.3, z, gg);                                                       // el chip con su HBM, bajo la tapa
    caja(G.x - 6, 6, G.z - 4, MT.negro, x, yPcb + 6.5, z, gg);                                             // el marco
    // el disipador: base de cobre y aletas paralelas al aire (del frente hacia atrás)
    caja(G.x + 16, 8, G.z - 6, MT.cobre, x, yPcb + 14, z, dd);
    caja(G.x + 16, 3, G.z - 6, MT.aluOsc, x, yPcb + 18 + GT.disipador - 14, z, dd);                         // su tapa de arriba
  }
  copias(GT.gpu.x + 16, GT.disipador - 14, 0.8, MT.alu, GPUS.flatMap((g, k) => (k === 3 ? [] : Array.from({ length: 26 }, (_, i) => [g.x, yPcb + 18 + (GT.disipador - 14) / 2, g.z - 43 + i * 3.44]))), disip);
  copias(GT.gpu.x + 16, GT.disipador - 14, 0.8, MT.alu, Array.from({ length: 26 }, (_, i) => [GPUS[3].x, yPcb + 18 + (GT.disipador - 14) / 2, GPUS[3].z - 43 + i * 3.44]), GPUS.d3);
  // las pistas NVLink: de cada GPU a cada NVSwitch (9 enlaces a cada uno), sobre la placa
  const yTr = yPcb + 1.2;
  manojo('nvlink', GPUS.flatMap((g) => [-1, 1].map((s) => {
    const xa = g.x + (g.x < xSw ? 1 : -1) * (G.x / 2 + 4), xb = xSw + (g.x < xSw ? -1 : 1) * (GT.nvswitch / 2 + 2);
    return { pts: [V3(xa, yTr, g.z + s * 18), V3((xa * 2 + xb) / 3, yTr, g.z + s * 18), V3((xa + xb * 2) / 3, yTr, s * 80 + (g.z - s * 80) * 0.25), V3(xb, yTr, s * 80 + (g.z > s * 80 ? 10 : -10))], r: 2.4 };
  })), nvl, { padre: gpuG, punta: 0 });

  // ================================================================= la bandeja de la tarjeta madre (en medio; sale por atrás)
  const mbG = sub(raiz, [0, 0, 0], 0);
  const yM = Y0 + MB.y0, yMb = yM + 4;
  const bandejaMb = pieza('bandeja_mb', { sale: [1, 0, 0], dist: 0, padre: mbG });
  const xLev = X1 + 10;
  {
    caja(X1 - XM - 4, 2, CH.ancho - 6, MT.zincOsc, (XM + X1) / 2 + 2, yM + 1, 0, bandejaMb);
    for (const s of [-1, 1]) caja(X1 - XM - 4, MB.alto, 2, MT.zincOsc, (XM + X1) / 2 + 2, yM + MB.alto / 2, s * (CH.ancho / 2 - 4), bandejaMb);
    caja(X1 - XM - 20, 1.6, CH.ancho - 16, MT.pcb, (XM + X1) / 2 - 4, yMb, 0, bandejaMb);                    // la tarjeta madre
    caja(14, 50, CH.ancho - 60, MT.negro, XM + 14, yMb + 26, 0, bandejaMb);                                   // los conectores al midplane
    copias(10, 2, 10, MT.chip, Array.from({ length: 6 }, (_, k) => [XM + 40, yMb + 1.5, -150 + k * 60]), bandejaMb);   // los retimers
    // las palancas de expulsión (atrás, a los lados) con sus tornillos verdes
    for (const s of [-1, 1]) { caja(14, 60, 24, MT.zinc, xLev, yM + 40, s * (CH.ancho / 2 - 18), bandejaMb); cil(4, 8, MT.verde, xLev + 8, yM + 64, s * (CH.ancho / 2 - 18), bandejaMb, { eje: 'x', seg: 12 }); }
    // los dos risers de las ranuras (atrás, a los lados)
    for (const s of [-1, 1]) caja(120, 100, 3, MT.pcbVerde, X1 - 170, yMb + 52, s * 128, bandejaMb);
    caja(3, 18, CH.ancho - 6, MT.chapa, X1 - 1.5, yM + 9, 0, bandejaMb);                                      // el marco de atrás (abajo)
  }
  const tapaMb = sub(bandejaMb, [0, 1, 0], 0);
  const lidMb = new THREE.Mesh(new THREE.BoxGeometry(X1 - XM - 10, 1.5, CH.ancho - 6), MT.zinc);
  lidMb.position.set((XM + X1) / 2, yM + MB.alto - 0.75, 0); lidMb.userData.armable = true; tapaMb.add(lidMb);
  const mapa = new THREE.Mesh(new THREE.BoxGeometry(150, 0.6, 110), MT.blanco); mapa.position.set(XM + 200, yM + MB.alto + 0.2, 0); mapa.userData.armable = true; tapaMb.add(mapa);
  // los CPUs (CPU0 en −z, CPU1 en +z), sus disipadores y los 32 DIMMs: dos bancos de 8 junto a cada CPU
  const xCpu = XM + 190, zCpu = [-112, 112];
  const cpus = pieza('cpus', { sale: [0, 1, 0], dist: 180, padre: mbG });
  for (const z of zCpu) { caja(MB.cpu.x + 16, 5, MB.cpu.z + 20, MT.negro, xCpu, yMb + 3, z, cpus); caja(MB.cpu.x, 4, MB.cpu.z, MT.plata, xCpu, yMb + 7, z, cpus); }
  const disCpu = pieza('disipadores_cpu', { sale: [0, 1, 0], dist: 240, padre: mbG });
  for (const z of zCpu) caja(110, 6, 72, MT.cobre, xCpu, yMb + 12, z, disCpu);
  copias(110, MB.disipador_cpu - 8, 0.8, MT.alu, zCpu.flatMap((z) => Array.from({ length: 20 }, (_, i) => [xCpu, yMb + 15 + (MB.disipador_cpu - 8) / 2, z - 34 + i * 3.6])), disCpu);
  const DM = MB.dimm, paso = 7.6, ranuras = [];
  for (const z of zCpu) for (const s of [-1, 1]) for (let i = 0; i < 8; i++) ranuras.push(z + s * (MB.cpu.z / 2 + 14 + i * paso));
  const dimms = pieza('dimms', { sale: [0, 1, 0], dist: 160, padre: mbG });
  copias(DM.largo + 4, 5, 5, MT.negro, ranuras.map((z) => [xCpu, yMb + 3.3, z]), dimms);
  const kEsp = 9;                                   // el DIMM especial (CPU0, canal B): el que queda flojo o de otro número de parte
  copias(DM.largo, DM.alto, 1.3, MT.pcbVerde, ranuras.filter((_, k) => k !== kEsp).map((z) => [xCpu, yMb + 6 + DM.alto / 2, z]), dimms);
  copias(10, 7, 0.6, MT.chip, ranuras.filter((_, k) => k !== kEsp).flatMap((z) => [-50, -25, 0, 25, 50].map((dx) => [xCpu + dx, yMb + 6 + DM.alto / 2, z + 0.9])), dimms);
  const dimmEsp = sub(dimms, [0, 1, 0], 0);
  const dimmBien = new THREE.Mesh(new THREE.BoxGeometry(DM.largo, DM.alto, 1.3), MT.pcbVerde); dimmBien.position.set(xCpu, yMb + 6 + DM.alto / 2, ranuras[kEsp]); dimmBien.userData.solo = true; dimmEsp.add(dimmBien);
  const dimmOtro = new THREE.Mesh(new THREE.BoxGeometry(DM.largo, DM.alto, 1.3), std(0x2a4f8a, 0.5, 0.1)); dimmOtro.position.copy(dimmBien.position); dimmOtro.userData.solo = true; dimmOtro.visible = false; dimmEsp.add(dimmOtro);
  const deflectores = pieza('deflectores', { sale: [0, 1, 0], dist: 200, padre: mbG });
  for (const z of zCpu) for (const s of [-1, 1]) {
    const zc = z + s * (MB.cpu.z / 2 + 14 + 3.5 * paso);
    caja(DM.largo + 30, 2, 8 * paso + 6, MT.plastico, xCpu, yMb + 6 + DM.alto + 6, zc, deflectores);
    caja(DM.largo + 30, DM.alto + 6, 1.5, MT.plastico, xCpu, yMb + 6 + (DM.alto + 6) / 2, zc + s * (4 * paso + 3), deflectores);
  }
  // los dos switches PCIe (Broadcom PEX89072), entre los CPUs y la red
  const pcieSw = pieza('pcie_sw', { sale: [0, 1, 0], dist: 120, padre: mbG });
  const xPsw = XM + 300;
  for (const z of [-70, 70]) { caja(40, 3, 40, MT.chip, xPsw, yMb + 2.5, z, pcieSw); caja(50, 18, 50, MT.aluOsc, xPsw, yMb + 13, z, pcieSw); }
  // los dos módulos de red: 4 ConnectX-7 cada uno (el 0 del lado del CPU0, el 1 del lado del CPU1)
  const xMod = XM + 430, zMod = [-125, 125];
  const modRed = pieza('modulos_red', { sale: [0, 1, 0], dist: 220, padre: mbG });
  for (const z of zMod) {
    caja(170, 3, 150, MT.chapaIn, xMod, yMb + 4, z, modRed);
    caja(166, 1.6, 146, MT.pcbVerde, xMod, yMb + 6.5, z, modRed);
    for (const s of [-1, 1]) caja(170, 32, 2, MT.chapaIn, xMod, yMb + 20, z + s * 75, modRed);
  }
  const cxs = zMod.flatMap((z) => [-1, 1].flatMap((a) => [-1, 1].map((b) => [xMod + a * 42, z + b * 36])));
  copias(28, 3, 28, MT.chip, cxs.map(([x, z]) => [x, yMb + 8.8, z]), modRed);
  copias(40, 22, 1, MT.alu, cxs.flatMap(([x, z]) => Array.from({ length: 10 }, (_, i) => [x, yMb + 21, z - 18 + i * 4])), modRed);
  // la placa de los OSFP (al centro de atrás) con sus 4 jaulas; el TPM va debajo
  const osfp = pieza('osfp', { sale: [0, 1, 0], dist: 180, padre: mbG });
  const xOs = X1 - 60, zOs = [71, 24, -24, -71], yOs = yMb + 92;            // OSFP1 a OSFP4, de +z a −z (de izquierda a derecha, visto desde atrás)
  caja(116, 1.6, 200, MT.pcbVerde, xOs, yOs - 14, 0, osfp);
  for (const z of zOs) { caja(84, 18, 26, MT.zinc, X1 - 42, yOs, z, osfp); caja(1, 12, 20, MT.hueco, X1 + 0.6, yOs, z, osfp); }
  for (const s of [-1, 1]) caja(6, 26, 4, MT.zincOsc, xOs - 50, yOs - 26, s * 96, osfp);
  const tpm = pieza('tpm', { sale: [0, 1, 0], dist: 120, padre: mbG });
  caja(28, 2, 18, MT.pcbVerde, xOs, yMb + 6, 0, tpm); caja(8, 2, 8, MT.chip, xOs, yMb + 7.5, 0, tpm);
  const bateria = pieza('bateria', { sale: [0, 1, 0], dist: 100, padre: mbG });
  cil(10, 3.2, MT.plata, XM + 600, yMb + 3, 190, bateria, { seg: 24 }); cil(11, 2, MT.negro, XM + 600, yMb + 1.5, 190, bateria, { seg: 24 });
  // las cuatro ranuras: 1 y 2 abajo (BlueField-3), 3 arriba a la izquierda (100 GbE) y 4 arriba a la derecha (las M.2)
  const xCard = X1 - 100, yAbajo = yMb + 26, yArriba = yMb + 66, zIzq = 168, zDer = -168;
  const tarjeta = (g, z, y, largo, puertos) => {
    caja(largo, 1.6, 64, MT.pcbVerde, X1 - 8 - largo / 2, y, z, g);
    caja(3, 18, 66, MT.zinc, X1 - 1.5, y + 6, z, g);                                                             // su placa de atrás
    for (const [dz, w, mat] of puertos) caja(30, 10, w, mat, X1 - 14, y + 6, z + dz, g);
  };
  const bf3 = pieza('bf3', { sale: [1, 0, 0], dist: 260, padre: mbG });
  for (const z of [zIzq, zDer]) {
    tarjeta(bf3, z, yAbajo, 168, [[-15, 20, MT.zinc], [15, 20, MT.zinc]]);                                          // 2 QSFP112
    caja(90, 18, 56, MT.alu, X1 - 110, yAbajo + 10, z, bf3);
    caja(8, 8, 14, MT.negro, X1 - 172, yAbajo + 5, z + 18, bf3);                                                     // su conector de corriente
    for (const dz of [-12, -4]) caja(3, 2, 3, MT.oro, X1 - 40, yAbajo + 2, z + dz, bf3);                             // los dos IPEX
  }
  const nic100 = pieza('nic100', { sale: [1, 0, 0], dist: 240, padre: mbG });
  tarjeta(nic100, zIzq, yArriba, 150, [[-15, 18, MT.zinc], [15, 18, MT.zinc]]);
  caja(50, 12, 40, MT.alu, X1 - 90, yArriba + 7, zIzq, nic100);
  const m2 = pieza('m2', { sale: [1, 0, 0], dist: 240, padre: mbG });
  tarjeta(m2, zDer, yArriba, 150, []);
  for (const dz of [-14, 14]) { caja(110, 2.2, 22, MT.pcbVerde, X1 - 90, yArriba + 2, zDer + dz, m2); copias(14, 1.6, 12, MT.chip, [-35, -15, 5, 25].map((dx) => [X1 - 90 + dx, yArriba + 3.6, zDer + dz]), m2); }
  // el BMC (su chip) y los puertos de abajo atrás
  const bmc = pieza('bmc', { sale: [0, 1, 0], dist: 100, padre: mbG });
  caja(20, 2, 20, MT.chip, XM + 600, yMb + 2, 0, bmc); caja(30, 1, 30, MT.pcbVerde, XM + 600, yMb + 0.8, 0, bmc);
  const puertos = pieza('puertos', { sale: [1, 0, 0], dist: 60, padre: mbG });
  const yIO = yM + 10, xIO = X1 + 0.5;
  const IO = { usb: [118, 104], vga: 82, bmc: 54, lan: 30, uid: 12, pwr: 2, rst: -8, display: -36, com: -80 };
  for (const z of IO.usb) caja(2, 7, 14, MT.usb3, xIO, yIO, z, puertos);
  caja(2, 9, 30, MT.azul, xIO, yIO, IO.vga, puertos);
  for (const z of [IO.bmc, IO.lan]) { caja(2, 13, 16, MT.negro, xIO, yIO + 2, z, puertos); caja(1, 9, 12, MT.hueco, xIO + 1, yIO + 2, z, puertos); }
  for (const z of [IO.uid, IO.pwr, IO.rst]) cil(3, 3, MT.plastico, xIO, yIO, z, puertos, { eje: 'x', seg: 12 });
  caja(2, 12, 40, MT.negro, xIO, yIO + 1, IO.display, puertos);
  caja(2, 10, 30, MT.chapaIn, xIO, yIO, IO.com, puertos);
  const display = new THREE.Mesh(new THREE.BoxGeometry(1, 8, 34), std(0x3a0d0d, 0.6, 0.05, { emissive: 0xff2a1a, emissiveIntensity: 0.0 })); display.position.set(xIO + 1.4, yIO + 1, IO.display); display.userData.solo = true; puertos.add(display);
  // los cables de adentro de la bandeja: los DensiLink (módulos → OSFP), la corriente y los IPEX de cada BlueField-3
  // (sus conectores siguen a la bandeja: en la mesa o adentro, el marco de «Ármalo» cae donde está)
  const conMovil = (id, p, n, cols, paso) => { CONN[id] = { n, ca: V3(0, 0, 1), fa: V3(0, 1, 0), cols, filas: 1, paso }; Object.defineProperty(CONN[id], 'p', { get: () => p.clone().applyMatrix4(mbG.matrix) }); };
  manojo('densilink', zOs.map((z) => {
    const zm = z > 0 ? zMod[1] : zMod[0];
    const a = V3(xMod + 86, yMb + 14, zm + (z > 0 ? (z > 40 ? 30 : -30) : (z < -40 ? -30 : 30)));
    return { pts: [a, V3(a.x + 30, yMb + 40, a.z), V3(xOs - 60, yOs - 4, z * 0.9), V3(xOs - 32, yOs, z)], r: 3.4 };
  }), negroCable, { padre: mbG });
  conMovil('densilink0', V3(xOs - 32, yOs, zOs[0]), V3(-1, 0, 0), 1, 10);
  manojo('bf3_corriente', [zIzq, zDer].map((z) => ({ pts: [V3(X1 - 230, yMb + 6, z + 18), V3(X1 - 210, yMb + 20, z + 18), V3(X1 - 190, yAbajo + 5, z + 18), V3(X1 - 176, yAbajo + 5, z + 18)], r: 2.2 })), negroCable, { padre: mbG });
  conMovil('bf3_corriente0', V3(X1 - 176, yAbajo + 5, zIzq + 18), V3(-1, 0, 0), 2, 6);
  const blanco = std(0xe8e8e8, 0.5, 0.05);
  manojo('ipex', [zIzq, zDer].flatMap((z) => [-12, -4].map((dz) => ({ pts: [V3(X1 - 40, yAbajo + 3, z + dz), V3(X1 - 60, yAbajo + 14, z + dz), V3(X1 - 120, yMb + 8, z - 40 * Math.sign(z) + dz), V3(X1 - 140, yMb + 3, z - 50 * Math.sign(z) + dz)], r: 0.9 }))), blanco, { padre: mbG, punta: 3 });
  conMovil('ipex0', V3(X1 - 40, yAbajo + 3, zIzq - 8), V3(0, 1, 0), 2, 3);

  // ================================================================= las 6 fuentes (abajo atrás): PSU0 en +z … PSU5 en −z
  const fuentes = pieza('fuentes', { sale: [1, 0, 0], dist: 300, padre: chasis });
  const PSU = [], yF = Y0 + 4 + F.alto / 2;
  for (let k = 0; k < 6; k++) {
    const z = Z1 - 3 - F.ancho / 2 - k * (F.ancho + 0.4), g = sub(fuentes, [1, 0, 0], 0);
    caja(F.largo, F.alto, F.ancho - 1, MT.zincOsc, X1 - F.largo / 2 + 4, yF, z, g);
    caja(3, F.alto - 4, F.ancho - 6, MT.malla, X1 + 5, yF, z, g);
    caja(16, 10, 22, MT.negro, X1 + 12, yF + 12, z + 18, g);                                                     // la manija negra
    caja(4, 6, 10, MT.verde, X1 + 7, yF + 14, z - 6, g);                                                         // la pestaña verde
    caja(4, 24, 26, MT.negro, X1 + 6, yF - 4, z - 20, g); caja(1, 14, 18, MT.hueco, X1 + 8.2, yF - 4, z - 20, g);   // la entrada C20
    const leds = [0, 1].map((i) => { const l = new THREE.Mesh(new THREE.BoxGeometry(1, 3, 3), ledApagado); l.position.set(X1 + 6.6, yF - 12 + i * 6, z + 26); l.userData.solo = true; g.add(l); return l; });
    PSU.push({ g, z, leds, entrada: V3(X1 + 9, yF - 4, z - 20) });
  }

  // ================================================================= los cables de afuera
  // la corriente: PSU0–2 a la PDU A y PSU3–5 a la PDU B, cada cordón con sus tres hilos (línea, neutro y tierra)
  const cordones = { a: [], b: [] };
  PSU.forEach((f, k) => {
    const l = k < 3 ? 'a' : 'b', p = pdus[l === 'a' ? 0 : 1], o = p.sal[k % 3], e = V3(o[0] - 4, o[1], o[2]);
    const id = `corriente_${l}`, antes = cables[id] ? cables[id].grupo.children.length : 0;
    const zMid = (f.entrada.z + p.z) / 2;
    haz(id, [f.entrada.clone(), f.entrada.clone().add(V3(22, 0, 0)), V3(X1 + 34, f.entrada.y + 20 + (k % 3) * 14, zMid), V3(e.x - 40, e.y, e.z), V3(e.x - 14, e.y, e.z), e],
      { n0: V3(1, 0, 0), ca: V3(0, 0, 1), fa: V3(0, 1, 0), cols: 3, filas: 1, paso: 4.4, pines: D_PINES(id), r: 2.1, fin: true });
    cordones[l].push(cables[id].grupo.children.slice(antes));
    if (k === 0 || k === 3) CONN[`${id}0`] = { p: f.entrada.clone(), n: V3(1, 0, 0), ca: V3(0, 0, 1), fa: V3(0, 1, 0), cols: 3, filas: 1, paso: 4.4 };
  });
  function D_PINES(id) { return K.PINES[id].pines; }
  // la red de cómputo: un cable por OSFP (dos enlaces de 400 Gb/s en cada uno), hacia la charola y las hojas de la fila
  const subeA = (p, z, k) => [p, p.clone().add(V3(30, 0, 0)), V3(X1 + 60 + k * 6, Y1 + 40, z * 0.8), V3(XB + 60, top + 20, z * 0.5), V3(XB + 80 + k * 10, yCh + 4, z * 0.4)];
  const pOs = zOs.map((z) => V3(X1 + 1, yOs, z));
  manojo('red_osfp', pOs.map((p, k) => ({ pts: subeA(p, p.z, k), r: 3 })), fibra);
  CONN.red_osfp0 = { p: pOs[0].clone(), n: V3(1, 0, 0), ca: V3(0, 0, 1), fa: V3(0, 1, 0), cols: 2, filas: 1, paso: 10 };
  const pBf = [zIzq, zDer].flatMap((z) => [-15, 15].map((dz) => V3(X1 + 1, yAbajo + 6, z + dz)));
  manojo('red_bf3', pBf.map((p, k) => ({ pts: subeA(p, p.z, k + 4), r: 2.4 })), cobreRed);
  CONN.red_bf30 = { p: pBf[0].clone(), n: V3(1, 0, 0), ca: V3(0, 0, 1), fa: V3(0, 1, 0), cols: 2, filas: 1, paso: 10 };
  // la red del BMC y la del sistema (10 GbE): RJ45 de 8 hilos al switch de administración (abajo del DGX), por atrás
  const rj = (id, z, zSw) => {
    const p = V3(X1 + 2, yIO + 2, z);
    haz(id, [p, p.clone().add(V3(24, 0, 0)), V3(X1 + 40, (p.y + ySw) / 2, z * 0.9), V3(XB + 30, ySw + 14, zSw), V3(XB + 12, ySw + 12, zSw), V3(XB + 2, ySw + 12, zSw)],
      { n0: V3(1, 0, 0), ca: V3(0, 0, 1), fa: V3(0, 1, 0), cols: 8, filas: 1, paso: 1.5, pines: D_PINES(id), r: 0.7, fin: true });
    CONN[id] = { p, n: V3(1, 0, 0), ca: V3(0, 0, 1), fa: V3(0, 1, 0), cols: 8, filas: 1, paso: 1.5 };
  };
  rj('red_bmc', IO.bmc, -120);
  rj('red_lan', IO.lan, -90);
  // las pistas PCIe: de cada CPU (por su switch) al midplane y a sus cuatro GPUs; y de cada ConnectX-7 a su GPU
  const yMpG = yG + 30, yMpM = yMb + 30;
  manojo('pcie', GPUS.map((g, k) => {
    const zc = zCpu[k < 4 ? 0 : 1], zs = zc < 0 ? -70 : 70;
    return { pts: [V3(xCpu - 50, yMb + 4, zc), V3(xPsw, yMb + 6, zs), V3(XM + 30, yMpM, zs + (g.z - zs) * 0.3), V3(XM + 8, yMpG - 20, g.z * 0.9), V3(XM + 30, yPcb + 1.5, g.z), V3(g.x - G.x / 2, yPcb + 1.5, g.z + 30)], r: 1.8 };
  }), pci, { punta: 0 });
  manojo('pcie_red', GPUS.map((g, k) => {
    const zm = zMod[k < 4 ? 0 : 1], c = cxs[(k < 4 ? 0 : 4) + (k % 4)];
    return { pts: [V3(c[0], yMb + 10, c[1]), V3(xMod - 100, yMb + 8, zm), V3(XM + 24, yMpM + 20, zm * 0.6), V3(XM + 10, yMpG - 10, g.z * 0.8), V3(XM + 40, yPcb + 1.5, g.z - 20), V3(g.x - G.x / 2, yPcb + 1.5, g.z - 30)], r: 1.5 };
  }), std(0x3a8fd8, 0.45, 0.05, { emissive: 0x0c2a48 }), { punta: 0 });

  // ================================================================= «Hazlo trabajar»: los caminos de los datos, iluminados
  // Cada tramo de un camino es un tubo o una caja que brilla «a rayos X» (se ve a través de todo, sin luz): los tubos
  // siguen las mismas curvas de las pistas y cables de arriba (PCIe, NVLink, DensiLink, la fibra) o un dibujo
  // aproximado donde NVIDIA no publica la ruta (del U.2 y de las BlueField-3 a los CPUs, el UPI entre los CPUs). Las
  // cajas envuelven las piezas por donde pasan los datos. Unos puntos (una sola malla de instancias) corren por los
  // tubos encendidos en el sentido del viaje. Todo apagado hasta que el panel llama caminos(); una llamada de dibujo
  // por tubo o caja encendida.
  const COLOR_C = { ok: 0x2fc8ff, cuello: 0xffa31a, caido: 0xff3b30 };
  const rx = (opacity) => new THREE.MeshBasicMaterial({ color: COLOR_C.ok, transparent: true, opacity, depthTest: false, depthWrite: false });
  const CAM = {};                                   // id → { m: malla, padre, curvas (en las coordenadas de su padre), gpu: 'fin'|'inicio'|null, raizNivel }
  const sinToque = (m) => { m.userData.solo = true; m.raycast = () => {}; m.renderOrder = 20; m.visible = false; return m; };
  const tuboC = (id, curvas, padre, r, gpu) => {
    const cs = curvas.map((pts) => curva(pts));
    const g = juntar(cs.map((cu) => ({ g: new THREE.TubeGeometry(cu, Math.max(16, Math.min(80, Math.round(cu.getLength() / 12))), r, 6, false) })));
    const m = sinToque(new THREE.Mesh(g, rx(0.8))); padre.add(m);
    CAM[id] = { m, padre, curvas: cs, gpu, raizNivel: padre === raiz };
  };
  const cajaC = (id, g, b = null, margen = 6) => {
    if (!b) { g.updateWorldMatrix(true, true); b = new THREE.Box3().setFromObject(g); b.applyMatrix4(g.matrixWorld.clone().invert()); }
    const t = b.getSize(V3()).addScalar(2 * margen), c = b.getCenter(V3());
    const m = sinToque(new THREE.Mesh(new THREE.BoxGeometry(t.x, Math.max(t.y, 24), t.z), rx(0.3))); m.position.copy(c); g.add(m);
    CAM[id] = { m, padre: g, curvas: [], gpu: null, raizNivel: false };
  };
  const mitad = (id, ks) => cables[id].curvas.filter((_, k) => ks.includes(k));
  // las pistas y cables que ya están (las GPUs 0–3 son del CPU 0; los OSFP 3 y 4 son de las GPUs 0–3)
  tuboC('nvlink', cables.nvlink.curvas, gpuG, 4, null);
  tuboC('pcie_0', mitad('pcie', [0, 1, 2, 3]), raiz, 3.6, 'fin');
  tuboC('pcie_1', mitad('pcie', [4, 5, 6, 7]), raiz, 3.6, 'fin');
  tuboC('pcie_red_0', mitad('pcie_red', [0, 1, 2, 3]), raiz, 3.2, 'fin');
  tuboC('pcie_red_1', mitad('pcie_red', [4, 5, 6, 7]), raiz, 3.2, 'fin');
  tuboC('densilink_0', mitad('densilink', [2, 3]), mbG, 5, 'inicio');
  tuboC('densilink_1', mitad('densilink', [0, 1]), mbG, 5, 'inicio');
  tuboC('red_osfp_0', mitad('red_osfp', [2, 3]), raiz, 4.6, 'inicio');
  tuboC('red_osfp_1', mitad('red_osfp', [0, 1]), raiz, 4.6, 'inicio');
  tuboC('red_bf3', cables.red_bf3.curvas, raiz, 4, 'inicio');
  // lo dibujado (aproximado): de cada lado de los U.2 a su CPU, por el midplane; de cada BlueField-3 a su CPU; el UPI
  tuboC('u2_bus', [-1, 1].map((s) => [V3(X0 + 120, Y0 + 50, s * 150), V3(XM - 60, Y0 + 60, s * 140), V3(XM + 20, yMb + 14, s * 100), V3(xPsw, yMb + 10, s * 70), V3(xCpu + 40, yMb + 8, zCpu[s < 0 ? 0 : 1])]), raiz, 5, 'fin');
  tuboC('bf3_bus', [zDer, zIzq].map((z, i) => [V3(X1 - 130, yAbajo + 4, z), V3(X1 - 260, yMb + 16, z * 0.9), V3(xPsw + 40, yMb + 12, zCpu[i] * 1.1), V3(xCpu + 50, yMb + 8, zCpu[i])]), mbG, 4.4, 'fin');
  tuboC('upi', [-20, 20].map((dx) => [V3(xCpu + dx, yMb + 10, zCpu[0] + 46), V3(xCpu + dx, yMb + 36, 0), V3(xCpu + dx, yMb + 10, zCpu[1] - 46)]), mbG, 3.4, null);
  tuboC('cx1_bus', cxs.slice(4).map(([x, z]) => [V3(xCpu + 40, yMb + 8, zCpu[1]), V3((xCpu + x) / 2, yMb + 30, (zCpu[1] + z) / 2), V3(x, yMb + 12, z)]), mbG, 3, 'inicio');
  // las piezas por donde pasan los datos, y las que se caen
  for (const [id, g] of [['u2', u2], ['ram', dimms], ['cpus', cpus], ['gpus', gpus], ['nvswitch', nvswitch], ['bf3', bf3], ['cx7', modRed], ['osfp', osfp]]) cajaC(id, g);
  { const b = bahias[0]; cajaC('u2_caido', u2, new THREE.Box3(V3(X0 + 2, b.y, b.z - 40), V3(X0 + 26 + U2P.largo, b.y + 38, b.z + 40)), 4); }
  cajaC('bf3_caida', bf3, new THREE.Box3(V3(X1 - 180, yAbajo - 4, zDer - 34), V3(X1, yAbajo + 22, zDer + 34)), 4);
  cajaC('gpu_caida', GPUS.g3, new THREE.Box3(V3(GPUS[3].x - G.x / 2, yPcb, GPUS[3].z - G.z / 2), V3(GPUS[3].x + G.x / 2, yPcb + GT.disipador + 10, GPUS[3].z + G.z / 2)), 4);
  // los puntos que corren por los tubos
  const PULSOS = 72;
  const pulsos = new THREE.InstancedMesh(new THREE.SphereGeometry(6, 10, 8), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.95, depthTest: false, depthWrite: false }), PULSOS);
  sinToque(pulsos); pulsos.count = 0; raiz.add(pulsos);
  let camEst = null, camEtq = null, camPedido = null;
  const oculto = new THREE.Matrix4().makeScale(0, 0, 0);
  function moverPulsos(ahora) {
    if (!camEst || !camEst.mueve) { pulsos.visible = false; return; }
    const lista = camEst.ids.filter((id) => CAM[id].curvas.length && CAM[id].m.visible).flatMap((id) => CAM[id].curvas.map((cu, i) => ({ cu, c: CAM[id], i })));
    const porCurva = Math.max(1, Math.min(3, Math.floor(PULSOS / Math.max(1, lista.length))));
    const w = V3(), m4 = new THREE.Matrix4();
    let n = 0;
    for (const { cu, c, i } of lista) for (let k = 0; k < porCurva && n < PULSOS; k++) {
      const largo = cu.getLength(), vel = 260;                       // mm por segundo
      let u = ((ahora / 1000) * vel / largo + k / porCurva + i * 0.137) % 1;
      // el sentido: hacia las GPUs (cargar), desde ellas (guardar, hablar) o de ida y vuelta (juntar)
      const haciaFin = camEst.hacia === 'ambos' || !c.gpu ? i % 2 === 0 : (camEst.hacia === 'gpus') === (c.gpu === 'fin');
      if (!haciaFin) u = 1 - u;
      c.padre.localToWorld(w.copy(cu.getPointAt(u))); raiz.worldToLocal(w);
      pulsos.setMatrixAt(n++, m4.makeTranslation(w.x, w.y, w.z));
    }
    for (let k = n; k < pulsos.count; k++) pulsos.setMatrixAt(k, oculto);
    pulsos.count = n; pulsos.instanceMatrix.needsUpdate = true; pulsos.visible = n > 0;
  }
  // s: { ids, cuello, caidos, hacia: 'gpus'|'fuera'|'ambos', mueve, etiqueta } o null para apagar todo
  let marcarC = null, vivasC = null;
  function caminos(s) {
    camPedido = s;                                   // (al armar se apaga; al volver, se prende lo último que pidió el panel)
    camEst = s && !armV ? { ids: [], cuello: [], caidos: [], hacia: 'gpus', mueve: true, ...s } : null;
    for (const [id, c] of Object.entries(CAM)) {
      const e = !camEst ? null : camEst.caidos.includes(id) ? 'caido' : camEst.cuello.includes(id) ? 'cuello' : camEst.ids.includes(id) ? 'ok' : null;
      c.m.visible = !!e && !(fuera && c.raizNivel);
      if (e) { c.m.material.color.setHex(COLOR_C[e]); c.m.material.opacity = c.curvas.length ? (e === 'ok' ? 0.75 : 0.95) : (e === 'ok' ? 0.22 : 0.42); }
    }
    // la etiqueta del tramo más angosto (o de lo caído), en el centro de lo que brilla
    camEtq = null;
    if (camEst && camEst.etiqueta) {
      const c = CAM[camEst.etiqueta.donde];
      if (c && c.m.visible) { raiz.updateMatrixWorld(true); const b = new THREE.Box3().setFromObject(c.m), p = raiz.worldToLocal(b.getCenter(V3())); camEtq = { p: p.add(V3(0, 40, 0)), texto: camEst.etiqueta.texto, clase: camEst.etiqueta.clase || '' }; }
    }
    vivasC && vivasC(camEtq ? [camEtq] : []);
    moverPulsos(performance.now());
    if (marcarC) marcarC();
  }

  // ================================================================= «El modelo gigante» (simulador 16): la memoria de cada GPU
  // Sobre cada una de las 8 GPUs, una columna «a rayos X» del alto del disipador: la memoria de la GPU completa. Abajo,
  // los pesos (con el programa); encima, el KV de las conversaciones que caben; lo que ya no cabe, en rojo arriba de la
  // línea de lo usable. Cuatro mallas de instancias (el hueco, los pesos, el KV y lo que rebasa): cuatro llamadas de
  // dibujo para las 8 GPUs. Todo apagado hasta que el panel llama gigante().
  const HC = GT.disipador, colX = G.x * 0.62, colZ = G.z * 0.62, yCol = yPcb + 20;
  const rxG = (color, opacity) => new THREE.MeshBasicMaterial({ color, transparent: true, opacity, depthTest: false, depthWrite: false });
  const columnas = Object.fromEntries([['hueco', 0xffffff, 0.12], ['pesos', 0x7a5cff, 0.85], ['kv', 0x76b900, 0.85], ['rebasa', 0xff3b30, 0.9]].map(([id, c, o]) => {
    const m = sinToque(new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), rxG(c, o), 8));
    m.renderOrder = id === 'hueco' ? 19 : 21; gpuG.add(m);
    return [id, m];
  }));
  let gigEst = null;
  const m4G = new THREE.Matrix4();
  // una barra de la GPU k, de y0 a y1 (en fracciones del alto de la columna)
  const barra = (m, k, y0, y1) => {
    const g = GPUS[k], h = Math.max(0, y1 - y0) * HC;
    m.setMatrixAt(k, h > 0.2 ? m4G.compose(V3(g.x, yCol + (y0 * HC) + h / 2, g.z), new THREE.Quaternion(), V3(colX, h, colZ)) : oculto);
  };
  // s: { gpus: [{ pesos, kv, util, total } en GB, o null], etiqueta: { texto, clase, gpu }, nvlink, cam } o null para
  // apagar. cam (la parte B): un camino de «Hazlo trabajar» en vez del NVLink (la fibra hacia la otra caja, la GPU caída o
  // el NVLink solo, sin columnas: columnas: false), con su propia etiqueta al lado de la de la GPU
  function gigante(s) {
    gigEst = s && !armV ? s : null;
    for (const m of Object.values(columnas)) m.visible = !!gigEst && gigEst.columnas !== false;
    if (!gigEst) { caminos(null); vivasC && vivasC([]); if (marcarC) marcarC(); return; }
    if (gigEst.columnas === false) { caminos(gigEst.cam || null); if (marcarC) marcarC(); return; }
    gigEst.gpus.forEach((x, k) => {
      if (!x) { for (const id of ['pesos', 'kv', 'rebasa']) barra(columnas[id], k, 0, 0); barra(columnas.hueco, k, 0, 1); return; }
      const T0 = x.total, u = x.util / T0, p = x.pesos / T0, q = (x.pesos + x.kv) / T0;
      barra(columnas.hueco, k, 0, 1);
      barra(columnas.pesos, k, 0, Math.min(p, u));
      barra(columnas.kv, k, Math.min(p, u), Math.min(q, u));
      barra(columnas.rebasa, k, u, Math.min(Math.max(p, q), 1.3));
    });
    for (const m of Object.values(columnas)) m.instanceMatrix.needsUpdate = true;
    caminos(gigEst.cam !== undefined ? gigEst.cam : gigEst.nvlink ? { ids: ['nvlink', 'nvswitch'], hacia: 'ambos', mueve: true } : null);
    // la etiqueta, arriba de la GPU que se pide (o de la primera), y la del camino si trae
    const etqs = camEtq ? [camEtq] : [];
    if (gigEst.etiqueta) {
      const g = GPUS[gigEst.etiqueta.gpu || 0], p = V3(g.x, yCol + HC * 1.08, g.z);
      gpuG.updateMatrixWorld(true); gpuG.localToWorld(p); raiz.worldToLocal(p);
      etqs.push({ p, texto: gigEst.etiqueta.texto, clase: gigEst.etiqueta.clase || '' });
    }
    vivasC && vivasC(etqs);
    if (marcarC) marcarC();
  }

  // ================================================================= sacar las bandejas (recorrer) y «Ármalo»
  const DX_GPU = 560, DX_MB = 1330;
  const deBandejas = ['red_osfp', 'red_bf3', 'red_lan', 'red_bmc', 'pcie', 'pcie_red'];
  let fuera = false;
  // la mesa de atrás: ahí se arman las bandejas antes de meterlas
  const MESA_Y = 720, MESA_X = 1350;
  const enMesa = { gpu: V3(MESA_X, MESA_Y - (Y0 + GT.y0), -270), mb: V3(MESA_X, MESA_Y - (Y0 + MB.y0), 270) };
  const mesa = new THREE.Group(); mesa.userData.raiz = true; raiz.add(mesa); mesa.visible = false;
  { const mt = std(0x8a6a4a, 0.75, 0.05), xm = (XM + X1) / 2 + MESA_X;
    caja(X1 - XM + 120, 24, 1120, mt, xm, MESA_Y - 12, 0, mesa);
    for (const dx of [-1, 1]) for (const dz of [-1, 1]) caja(40, MESA_Y - 24, 40, mt, xm + dx * ((X1 - XM) / 2 + 20), (MESA_Y - 24) / 2, dz * 520, mesa); }
  const dentroDe = (o, g) => { while (o) { if (o === g) return true; o = o.parent; } return false; };
  const OBJ = { repisa, chasis, hgx, gpus, disipadores_gpu: disip, bandeja_gpu: gpuG, cpus, disipadores_cpu: disCpu, dimms, modulos_red: modRed, tpm, osfp, bateria, bf3, nic100, m2, deflectores,
    tapa_mb: tapaMb, bandeja_mb: mbG, u2, consola, ventiladores, bisel, fuentes };
  let armV = null, encendida = null;
  const enMesaGpu = (P) => P.bandeja_gpu !== 'ok', enMesaMb = (P) => P.bandeja_mb !== 'ok';
  const armado = {
    obj: OBJ,
    siempre: ['bandeja_gpu', 'bandeja_mb'],
    gira: { ventiladores: 'fans' },
    atras: ['hgx', 'gpus', 'disipadores_gpu', 'bandeja_gpu', 'cpus', 'disipadores_cpu', 'dimms', 'modulos_red', 'densilink', 'tpm', 'osfp', 'bateria', 'bf3', 'bf3_corriente', 'ipex', 'nic100', 'm2', 'deflectores', 'tapa_mb', 'bandeja_mb',
      'fuentes', 'corriente_a', 'corriente_b', 'red_osfp', 'red_bf3', 'red_lan', 'red_bmc'],
    dirFrente: V3(-1, 0.55, 0.6), dirAtras: V3(1, 0.5, 0.55),
    // lo que se arma sobre la mesa se mira desde arriba y de lado
    dirDe: (id) => (['hgx', 'gpus', 'disipadores_gpu', 'cpus', 'disipadores_cpu', 'dimms', 'modulos_red', 'densilink', 'tpm', 'osfp', 'bateria', 'deflectores', 'tapa_mb'].includes(id) ? V3(0.5, 1.3, 0.3)
      : ['bf3', 'bf3_corriente', 'ipex', 'nic100', 'm2'].includes(id) ? V3(1, 0.9, 0.2) : null),
    esDe: (id, m) => {
      if (id === 'tapa_mb') return dentroDe(m, tapaMb);
      if (id === 'bandeja_gpu') return piezaDe(m) === 'bandeja_gpu';
      if (id === 'bandeja_mb') return piezaDe(m) === 'bandeja_mb' && !dentroDe(m, tapaMb);
      if (id === 'chasis') return piezaDe(m) === 'chasis';
      return piezaDe(m) === id;
    },
    metaActual: (id) => ({ repisa: V3(-200, 0, 0), chasis: V3(-420, 0, 0), bandeja_gpu: V3(380, 0, 0), bandeja_mb: V3(420, 0, 0), u2: V3(-160, 0, 0), consola: V3(-140, 0, 0), ventiladores: V3(-180, 0, 0), bisel: V3(-160, 0, 0), fuentes: V3(260, 0, 0), tapa_mb: V3(0, 120, 0) })[id] || null,
    metas: (P, idAct) => {
      K.meta(gpuG).copy(enMesaGpu(P) && idAct !== 'bandeja_gpu' ? enMesa.gpu : V3());
      K.meta(mbG).copy(enMesaMb(P) && idAct !== 'bandeja_mb' ? enMesa.mb : V3());
      if (P.gpus === 'medio') K.meta(GPUS.g3).set(0, 7, 0); else K.meta(GPUS.g3).set(0, 0, 0);
      if (P.gpus === 'medio') K.meta(GPUS.d3).set(0, 7, 0); else K.meta(GPUS.d3).set(0, 0, 0);
      K.meta(dimmEsp).set(0, P.dimms === 'medio' ? 9 : 0, 0);
    },
    visibles: (v, P, idAct) => {
      armV = v;
      if (camEst) caminos(camPedido);
      mesa.visible = enMesaGpu(P) || enMesaMb(P);
      modulos.falta.visible = P.ventiladores !== '19';
      dimmOtro.visible = P.dimms === 'mezcla'; dimmBien.visible = P.dimms !== 'mezcla';
      // las fuentes que se pusieron (con 4: PSU0–3; con 2: PSU0–1) y sus cordones
      const n = P.fuentes === '4' ? 4 : P.fuentes === '2' ? 2 : 6;
      PSU.forEach((f, k) => { f.g.visible = k < n; });
      for (const l of ['a', 'b']) cordones[l].forEach((ms, i) => { const k = l === 'a' ? i : i + 3; for (const m of ms) m.visible = k < n; });
      // las pistas vienen en las placas: se ven cuando las dos bandejas están en su lugar
      const dentro = P.bandeja_gpu === 'ok' && P.bandeja_mb === 'ok';
      cables.pcie.grupo.visible = dentro; cables.pcie_red.grupo.visible = dentro;
      cables.nvlink.grupo.visible = P.hgx === 'ok';
    },
    soltar: () => {
      armV = null;
      if (camPedido) caminos(camPedido); mesa.visible = false; modulos.falta.visible = true; dimmOtro.visible = false; dimmBien.visible = true;
      PSU.forEach((f) => { f.g.visible = true; });
      for (const l of ['a', 'b']) for (const ms of cordones[l]) for (const m of ms) m.visible = true;
      lidMb.visible = false; mapa.visible = false;
      ponerBandejas();
    },
    verTambien: (P) => {
      const b = new THREE.Box3();
      if (enMesaGpu(P)) b.expandByObject(bandejaGpu);
      if (enMesaMb(P)) b.expandByObject(bandejaMb);
      return b.isEmpty() ? null : b;
    },
    // al encenderlo: la luz del botón (espera, POST, encendido), la de falla, las de cada fuente y el display de atrás
    alEncender: (e) => { encendida = e && e.giran; pintarLuces(0); },
    estado: () => ({ mesa: mesa.visible, modulo33: modulos.falta.visible, fuentes: PSU.filter((f) => f.g.visible).length, gpu3: K.meta(GPUS.g3).y, luz: luzBoton.material === ledVerde, falla: luzFalla.material === ledAmbar,
      psuLuz: PSU.filter((f) => f.leds[0].material === ledVerde).length, tapaMb: tapaMb.visible && lidMb.visible }),
  };
  function pintarLuces(ahora) {
    const e = encendida;
    const parpadeo = (hz) => Math.floor((ahora / 1000) * hz * 2) % 2 === 0;
    const on = !e ? false : e.luz === 'on' ? true : e.luz === 'post' ? parpadeo(4) : e.luz === 'espera' || e.luz === 'bmc' ? parpadeo(1) : false;
    luzBoton.material = on ? ledVerde : ledApagado;
    luzFalla.material = e && e.falla ? ledAmbar : ledApagado;
    PSU.forEach((f, k) => { const v = !!(e && e.psus && e.psus[k]); f.leds[0].material = v ? ledVerde : ledApagado; f.leds[1].material = v && e.luz !== 'espera' && e.luz !== 'bmc' && e.luz !== 'off' ? ledVerde : ledApagado; });
    display.material.emissiveIntensity = e && (e.luz === 'post' || e.luz === 'on') ? 1.2 : 0;
  }
  function ponerBandejas() {
    K.meta(gpuG).set(fuera ? DX_GPU : 0, 0, 0);
    K.meta(mbG).set(fuera ? DX_MB : 0, 0, 0);
    for (const id of deBandejas) cables[id].grupo.visible = !fuera;
    if (camPedido) caminos(camPedido);
  }
  lidMb.visible = false; mapa.visible = false;

  // ---------------------------------------------------------------- las vistas (en mm)
  const cajaMb = (dx) => [V3(XM + dx - 20, yM - 10, Z0 - 10), V3(X1 + dx + 40, yM + MB.alto, Z1 + 10)];
  return {
    vistas: {
      adentro: { caja: [V3(X0 - 30, Y0, Z0 - 20), V3(X1 + 30, Y1, Z1 + 20)], dir: V3(-0.5, 1.45, 0.6) },
      frente: { caja: [V3(X0 - 40, Y0 - 10, Z0 - 30), V3(X0 + 60, Y1 + 10, Z1 + 30)], dir: V3(-1, 0.22, 0.38) },
      gpus: { caja: [V3(XM, yG, Z0), V3(X1 + 20, yG + GT.alto, Z1)], dir: V3(-0.2, 1.25, 0.32) },
      madre: { caja: cajaMb(DX_MB), dir: V3(0.25, 1.25, 0.35) },
      red: { caja: [V3(X1 + DX_MB - 330, yM - 10, Z0 - 10), V3(X1 + DX_MB + 40, yM + MB.alto, Z1 + 10)], dir: V3(1, 0.75, 0.45) },
      atras: { caja: [V3(X1 - 80, 0, -R.panel / 2 - 110), V3(xPdu + 60, Y1 + 40, R.panel / 2 + 110)], dir: V3(1, 0.35, 0.55) },
      rack: { caja: [V3(XF - 60, 0, -R.panel / 2 - 110), V3(XB + 360, yCh + 70, R.panel / 2 + 110)], dir: V3(-1, 0.45, 0.85) },
    },
    vistaInicial: 'adentro',
    vistaEncender: 'frente',
    tapas: [tapa, lidMb, mapa],
    caja: ['chasis', 'rack', 'repisa', 'switch_adm', 'charola'],
    encuadre: ['chasis', 'bandeja_gpu', 'bandeja_mb', 'fuentes', 'ventiladores'],
    dirDespiece: V3(-0.7, 0.9, 0.75),
    armado,
    // la tapa de la bandeja se ve al armar en cuanto se pone (en recorrer va con «La tapa»)
    alTapar: (on) => { const ok = armV && armV.piezas.tapa_mb === 'ok'; lidMb.visible = on || !!ok; mapa.visible = on || !!ok; },
    // la tarjeta madre va debajo de las GPUs: para verla, las bandejas salen por atrás
    alVer: (nombre) => {
      if (armV || !(nombre === 'madre' || nombre === 'red') || fuera) return;
      const b = document.querySelector('[data-rieles="fuera"]');
      if (b) b.click(); else { fuera = true; ponerBandejas(); }
    },
    alGirar: (ahora) => { if (encendida) pintarLuces(ahora); if (camEst && camEst.mueve) moverPulsos(ahora); },
    api: ({ marcarSucio, vivas }) => {
      marcarC = marcarSucio; vivasC = vivas;
      return {
      rieles: (sacar) => { fuera = !!sacar; if (!armV) ponerBandejas(); marcarSucio(); },
      // «Hazlo trabajar»: iluminar un camino (o null para apagarlo) y, para las pruebas, lo que se ve
      caminos: (s) => caminos(s),
      // «El modelo gigante»: las columnas de memoria de las 8 GPUs (o null) y, para las pruebas, lo que se ve
      gigante: (s) => gigante(s),
      estadoGigante: () => ({ visible: columnas.pesos.visible, gpus: gigEst && gigEst.gpus ? gigEst.gpus.filter(Boolean).length : 0, rebasa: gigEst && gigEst.gpus ? gigEst.gpus.filter((x) => x && x.pesos + x.kv > x.util).length : 0, caminos: Object.keys(CAM).filter((id) => CAM[id].m.visible) }),
      estadoCaminos: () => ({ visibles: Object.keys(CAM).filter((id) => CAM[id].m.visible), cuello: Object.keys(CAM).filter((id) => CAM[id].m.visible && CAM[id].m.material.color.getHex() === COLOR_C.cuello),
        caidos: Object.keys(CAM).filter((id) => CAM[id].m.visible && CAM[id].m.material.color.getHex() === COLOR_C.caido), pulsos: pulsos.visible ? pulsos.count : 0, etiqueta: camEtq && camEtq.texto }),
      get fuera() { return fuera; },
      // para las pruebas: la caja (en mm) de una pieza
      cajaPieza: (id) => { const b = new THREE.Box3().setFromObject(piezas[id]); return { min: b.min.divideScalar(0.01).toArray().map(Math.round), max: b.max.divideScalar(0.01).toArray().map(Math.round) }; },
      };
    },
  };
}

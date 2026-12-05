// La escena 3D de «La fila de racks» (simulador 13): un pod de 16 DGX B200 en una fila de cinco gabinetes de un centro
// de datos. El motor (luz, materiales, despiece, elegir, vistas, mouse, «Ármala») vive en motor3d.js. Las medidas salen
// de content/equipos/fila.json (D.equipo.medidas, en milímetros); lo aproximado lo dice su nota.
// Coordenadas: x a lo largo de la fila, y hacia arriba (el piso falso en 0) y z del pasillo frío (z < 0, el frente de
// los gabinetes) al pasillo caliente (z > 0, atrás, donde van los cables).
// Lo que dibuja:
//   - el piso falso con sus losetas (las perforadas, en el pasillo frío) y los cinco gabinetes de 48U (sin puertas, como pide NVIDIA);
//   - dos DGX B200 en cada gabinete de cómputo (con sus seis fuentes, sus cuatro jaulas OSFP y sus puertos atrás) y,
//     en el del centro, las ocho hojas (una por riel), los cuatro spines y los dos switches de la red de entrada; arriba
//     de cada gabinete de cómputo, su switch de administración;
//   - la contención del pasillo caliente, los dos busways (A y B) con su caja de derivación sobre cada gabinete, las
//     PDU A y B de cada uno y la charola amarilla de la fibra;
//   - cada cable: los cordones de las fuentes (la mitad a A y la mitad a B), la fibra de cada riel (un color por riel:
//     la GPU n de cada servidor va a la hoja n), el cobre entre hojas y spines, la administración y la red de entrada;
//   - el líquido (solo si el panel lo pide): al final de la fila, las mismas 64 GPUs en un solo gabinete (8 servidores
//     de 4U con placas frías, su CDU y los colectores: el frío, azul; el caliente, rojo).
// No calcula nada: pinta lo que le pasa el panel (site/pod.js) con escena.fila(), y en «Ármala», lo que diga armado.js.
import { crearEquipo3D } from './motor3d.js';

export function crear(contenedor, D, opciones) { return crearEquipo3D(contenedor, D, opciones, construir); }

// un color por riel (la fibra y la luz de su hoja): el riel n junta la GPU n de cada servidor
export const RIELES = [0x2f6fd6, 0x2fb36d, 0xe0a020, 0x8a4fd0, 0x47b8e0, 0xd8608a, 0x9aa84a, 0xc07a4a];
// la luz de cada servidor: libre, trabajando, lleno, caído, apagado
const LUZ = { libre: 0x2fb36d, trabaja: 0x4aa3ff, lleno: 0xffb02e, caido: 0xff3b30, apagado: 0x2a2d33, ok: 0x2fb36d };

export function construir(K) {
  const { THREE, V3, MT, std, raiz, M, caja, cil, copias, pieza, piezas, piezaDe, cables, juntar, grupoCable } = K;
  const R = M.rack, F = M.fila, N = M.nodo, A = M.arriba, PD = M.pdu, U = R.u;
  const n = F.orden.length;
  const xc = (i) => (i - (n - 1) / 2) * R.ancho;            // el centro de cada gabinete
  const ZF = -R.fondo / 2, ZB = R.fondo / 2;                // el frente (pasillo frío) y atrás (pasillo caliente)
  const yU = (k) => R.zocalo + (k - 1) * U;                 // el borde de abajo de la unidad k (desde abajo, desde 1)
  const TOP = R.zocalo + R.unidades * U + R.techo;           // lo alto del gabinete
  const X0 = xc(0) - R.ancho / 2, X1 = xc(n - 1) + R.ancho / 2;
  const PAS = F.pasillo;
  const computo = F.orden.map((id, i) => ({ id, i })).filter((r) => r.id !== 'red');
  const iRed = F.orden.indexOf('red');
  const ZRF = ZF + 70;                                       // el riel de montaje de adelante
  const ZNB = ZRF + N.fondo;                                 // donde termina cada servidor (su cara de atrás)
  const ZSW = ZB - 90;                                       // la cara de atrás (los puertos) de los switches

  // ================================================================= el piso falso, con las losetas
  const piso = pieza('piso', { dist: 0 });
  const PX0 = X0 - PAS, PX1 = X1 + PAS * 1.6, PZ0 = ZF - PAS * 1.4, PZ1 = ZB + PAS * 1.2;
  caja(PX1 - PX0, 30, PZ1 - PZ0, std(0xc9ccd2, 0.85, 0.05), (PX0 + PX1) / 2, -15, (PZ0 + PZ1) / 2, piso);
  {
    const L = F.loseta, lineas = [];
    for (let x = Math.ceil(PX0 / L) * L; x <= PX1; x += L) lineas.push([x, 0.6, (PZ0 + PZ1) / 2, 'z']);
    for (let z = Math.ceil(PZ0 / L) * L; z <= PZ1; z += L) lineas.push([(PX0 + PX1) / 2, 0.6, z, 'x']);
    copias(4, 1, PZ1 - PZ0, MT.plasticoGris, lineas.filter((l) => l[3] === 'z'), piso);
    copias(PX1 - PX0, 1, 4, MT.plasticoGris, lineas.filter((l) => l[3] === 'x'), piso);
    // las perforadas: dos filas frente a cada gabinete (por ahí sube el aire frío)
    const perf = [], hoyos = [];
    for (let i = 0; i < n; i++) for (const z of [ZF - L / 2, ZF - L * 1.5]) {
      perf.push([xc(i), 1, z]);
      for (let a = 0; a < 9; a++) for (let b = 0; b < 9; b++) hoyos.push([xc(i) - 240 + a * 60, 1.8, z - 240 + b * 60]);
    }
    copias(L - 8, 2, L - 8, std(0xaeb3bb, 0.6, 0.3), perf, piso);
    copias(26, 0.6, 26, MT.hueco, hoyos, piso);
  }

  // ================================================================= los gabinetes (48U, 600 × 1,200 mm)
  const gab = pieza('gabinetes', { dist: 0 });
  const altoU = R.unidades * U;
  for (let i = 0; i < n; i++) {
    const x = xc(i);
    for (const sx of [-1, 1]) for (const z of [ZF, ZB]) caja(R.poste, TOP, R.poste, MT.chapa, x + sx * (R.ancho / 2 - R.poste / 2), TOP / 2, z + (z === ZF ? 1 : -1) * R.poste / 2, gab);
    for (const y of [R.zocalo / 2, TOP - R.techo / 2]) {
      caja(R.ancho, y < 100 ? R.zocalo : R.techo, R.poste, MT.chapa, x, y, ZF + R.poste / 2, gab);
      caja(R.ancho, y < 100 ? R.zocalo : R.techo, R.poste, MT.chapa, x, y, ZB - R.poste / 2, gab);
      for (const sx of [-1, 1]) caja(R.poste, y < 100 ? R.zocalo : R.techo, R.fondo, MT.chapa, x + sx * (R.ancho / 2 - R.poste / 2), y, 0, gab);
    }
    caja(R.ancho - 8, 6, R.fondo - 8, MT.chapaIn, x, TOP - 3, 0, gab);                          // el techo del gabinete
    // los rieles de montaje de 19 pulgadas (adelante y atrás), con la numeración de las U implícita en sus agujeros
    for (const z of [ZRF, ZB - 70]) for (const sx of [-1, 1]) caja((R.panel - R.hueco) / 2, altoU, 3, MT.zincOsc, x + sx * (R.panel + R.hueco) / 4, R.zocalo + altoU / 2, z, gab);
  }
  // los lados solo en las puntas de la fila (entre gabinetes unidos no hay lados)
  for (const s of [-1, 1]) caja(4, TOP - R.zocalo, R.fondo - 2 * R.poste, MT.chapa, s === -1 ? X0 + 2 : X1 - 2, (TOP + R.zocalo) / 2, 0, gab);
  const ag = [];
  for (let i = 0; i < n; i++) for (let k = 0; k < R.unidades; k++) for (const sx of [-1, 1]) for (const h of [6.35, 22.225, 38.1]) ag.push([xc(i) + sx * (R.panel + R.hueco) / 4, yU(k + 1) + h, ZRF - 2]);
  copias(5, 4, 1, MT.hueco, ag, gab);
  // (sin puertas: NVIDIA no las recomienda, estorban al aire; pod_rack_sin_puertas)

  // ================================================================= los 16 DGX B200 (10U), cuatro por gabinete de cómputo
  const nodosG = pieza('nodos', { sale: [0, 0, -1], dist: 900 });
  const NODOS = [];
  for (const r of computo) N.u0.forEach((u, j) => NODOS.push({ rack: r.i, j, x: xc(r.i), y0: yU(u) + 2 }));
  const zc = (ZRF + ZNB) / 2;
  for (const nd of NODOS) {
    caja(N.ancho, N.alto, N.fondo, MT.chapa, nd.x, nd.y0 + N.alto / 2, zc, nodosG);
    caja(R.panel, N.alto, 6, MT.gpuCara, nd.x, nd.y0 + N.alto / 2, ZRF - 3, nodosG);                 // el frente con sus orejas
    caja(N.ancho - 4, N.alto - 6, 4, MT.chapaIn, nd.x, nd.y0 + N.alto / 2, ZNB + 2, nodosG);           // la cara de atrás
  }
  // la rejilla del frente (por donde entra el aire), las fuentes, las jaulas OSFP y los puertos de atrás (aproximado)
  copias(R.panel - 70, 7, 2, MT.hueco, NODOS.flatMap((nd) => Array.from({ length: 18 }, (_, k) => [nd.x, nd.y0 + 90 + k * 17, ZRF - 6.5])), nodosG);
  const fuenteXY = (nd, k) => [nd.x - N.ancho / 2 + 40 + k * ((N.ancho - 80) / (N.fuentes - 1)), nd.y0 + 34];
  copias(62, 50, 8, MT.plasticoGris, NODOS.flatMap((nd) => Array.from({ length: N.fuentes }, (_, k) => [...fuenteXY(nd, k), ZNB + 6])), nodosG);
  copias(12, 8, 4, MT.rojo, NODOS.flatMap((nd) => Array.from({ length: N.fuentes }, (_, k) => [fuenteXY(nd, k)[0] + 18, nd.y0 + 66, ZNB + 9])), nodosG);
  const jaulaXY = (nd, c) => [nd.x - 130 + c * 60, nd.y0 + N.alto * 0.62];
  copias(28, 16, 10, MT.zinc, NODOS.flatMap((nd) => Array.from({ length: N.osfp }, (_, c) => [...jaulaXY(nd, c), ZNB + 7])), nodosG);
  const bmcXY = (nd) => [nd.x + 170, nd.y0 + N.alto * 0.62];
  const bfXY = (nd, k) => [nd.x + 110 + k * 26, nd.y0 + N.alto * 0.45];
  copias(16, 13, 8, MT.hueco, NODOS.flatMap((nd) => [[...bmcXY(nd), ZNB + 6], [...bfXY(nd, 0), ZNB + 6], [...bfXY(nd, 1), ZNB + 6]]), nodosG);
  // la luz de cada servidor (la pinta el panel: libre, trabajando, lleno, caído)
  const luces = new THREE.InstancedMesh(new THREE.BoxGeometry(R.hueco - 60, 9, 3), new THREE.MeshBasicMaterial({ color: 0xffffff }), NODOS.length);
  { const m4 = new THREE.Matrix4(); NODOS.forEach((nd, k) => { m4.makeTranslation(nd.x, nd.y0 + N.alto - 26, ZRF - 8); luces.setMatrixAt(k, m4); luces.setColorAt(k, new THREE.Color(LUZ.libre)); }); luces.instanceMatrix.needsUpdate = true; }
  luces.userData.solo = true;
  nodosG.add(luces);

  // ================================================================= el gabinete de red: las 8 hojas (una por riel) y los 2 spines
  const RD = M.red, xR = xc(iRed);
  const sw = (id, u0, cuantos, sale) => {
    const g = pieza(id, { sale, dist: 700 });
    const lista = Array.from({ length: cuantos }, (_, k) => ({ y0: yU(u0 + k) + 0.6 }));
    for (const s of lista) {
      caja(R.hueco - 8, U - 1.5, RD.fondo, MT.chapa, xR, s.y0 + U / 2, ZSW - RD.fondo / 2, g);
      caja(R.panel, U - 1.5, 4, MT.chapa, xR, s.y0 + U / 2, ZRF - 2, g);                              // las orejas (adelante)
    }
    // las jaulas OSFP atrás (donde llega la fibra y el cobre)
    copias(11, 12, 6, MT.zinc, lista.flatMap((s) => Array.from({ length: RD.puertos }, (_, k) => [xR - 200 + (k % 16) * 26.5, s.y0 + (k < 16 ? 12 : 31), ZSW + 3])), g);
    return { g, lista };
  };
  const HOJAS = sw('hojas', RD.hojas_u0, 8, [0, 0, -1]);
  const SPINES = sw('spines', RD.spines_u0, RD.spines, [0, 0, -1]);
  const ENTRADA = sw('entrada_sw', RD.entrada_u0, 2, [0, 0, -1]);
  // la luz de cada switch (al frente): verde, o roja si el panel lo tumba
  const lucesSw = new THREE.InstancedMesh(new THREE.BoxGeometry(60, 8, 3), new THREE.MeshBasicMaterial({ color: 0xffffff }), 8 + RD.spines);
  { const m4 = new THREE.Matrix4(); [...HOJAS.lista, ...SPINES.lista].forEach((s, k) => { m4.makeTranslation(xR - 150, s.y0 + U / 2, ZRF - 5); lucesSw.setMatrixAt(k, m4); lucesSw.setColorAt(k, new THREE.Color(k < 8 ? RIELES[k] : LUZ.ok)); }); lucesSw.instanceMatrix.needsUpdate = true; }
  lucesSw.userData.solo = true;
  HOJAS.g.add(lucesSw);

  // ---------------------------------------------------------------- los switches de arriba de cada gabinete de cómputo
  const torG = pieza('tor', { sale: [0, 0, -1], dist: 500 });
  const TOR = computo.flatMap((r) => M.tor.u.map((u, k) => ({ x: xc(r.i), y0: yU(u) + 0.6, k, rack: r.i })));   // el de administración (SN2201)
  for (const t of TOR) {
    caja(R.hueco - 8, U - 1.5, M.tor.fondo, MT.chapa, t.x, t.y0 + U / 2, ZSW - M.tor.fondo / 2, torG);
    caja(R.panel, U - 1.5, 4, MT.chapa, t.x, t.y0 + U / 2, ZRF - 2, torG);
  }
  copias(12, 10, 6, MT.hueco, TOR.flatMap((t) => Array.from({ length: 24 }, (_, k) => [t.x - 190 + (k % 12) * 30, t.y0 + (k < 12 ? 12 : 30), ZSW + 3])), torG);

  // ================================================================= la energía: dos busways arriba del pasillo caliente
  const yBus = TOP + A.busway;
  const busway = (id, z, mat) => {
    const g = pieza(id, { sale: [0, 1, 0], dist: 500 });
    caja(X1 - X0 + 2 * PAS, 150, 110, MT.zincOsc, (X0 + X1) / 2 + PAS / 2, yBus, z, g);
    caja(X1 - X0 + 2 * PAS, 14, 112, mat, (X0 + X1) / 2 + PAS / 2, yBus + 40, z, g);                   // su franja de color (A rojo, B azul)
    // la caja de derivación sobre cada gabinete
    const [w, h, d] = A.derivacion;
    for (let i = 0; i < n; i++) caja(w, h, d, MT.plasticoGris, xc(i) + (id === 'busway_a' ? -90 : 90), yBus - 75 - h / 2, z, g);
    // los soportes al techo
    for (let k = 0; k <= n + 1; k++) caja(20, 600, 20, MT.zincOsc, X0 + k * R.ancho, yBus + 375, z, g);
    return g;
  };
  const zBA = ZB + A.busway_z[0], zBB = ZB + A.busway_z[1];
  busway('busway_a', zBA, MT.rojo);
  busway('busway_b', zBB, MT.azul);
  const derivY = yBus - 75 - A.derivacion[1];

  // ---------------------------------------------------------------- las PDU A y B de cada gabinete (atrás, verticales)
  const zPdu = ZB - 40;
  const pduX = (i, l) => xc(i) + (l === 'a' ? -1 : 1) * (R.ancho / 2 - R.poste - PD.ancho / 2 - 4);
  const salida = (i, l, k) => V3(pduX(i, l), PD.y0 + 120 + k * ((PD.alto - 240) / (PD.c19 - 1)), zPdu + PD.fondo / 2 + 4);
  const lucesPdu = [];
  for (const l of ['a', 'b']) {
    const g = pieza(`pdus_${l}`, { sale: [0, 0, 1], dist: 400 });
    for (let i = 0; i < n; i++) {
      caja(PD.ancho, PD.alto, PD.fondo, l === 'a' ? MT.rojo : MT.azul, pduX(i, l), PD.y0 + PD.alto / 2, zPdu, g);
      lucesPdu.push({ x: pduX(i, l), y: PD.y0 + PD.alto - 30, l, i });
    }
    copias(26, 26, 6, MT.negro, Array.from({ length: n }, (_, i) => Array.from({ length: PD.c19 }, (_, k) => salida(i, l, k).toArray())).flat(), g);
  }
  const lucesP = new THREE.InstancedMesh(new THREE.BoxGeometry(30, 14, 4), new THREE.MeshBasicMaterial({ color: 0xffffff }), lucesPdu.length);
  { const m4 = new THREE.Matrix4(); lucesPdu.forEach((p, k) => { m4.makeTranslation(p.x, p.y, zPdu + PD.fondo / 2 + 6); lucesP.setMatrixAt(k, m4); lucesP.setColorAt(k, new THREE.Color(LUZ.ok)); }); lucesP.instanceMatrix.needsUpdate = true; }
  lucesP.userData.solo = true;
  piezas.pdus_a.add(lucesP);

  // ================================================================= la contención del pasillo caliente (techo y puertas)
  const cont = pieza('contencion', { sale: [0, 1, 0], dist: 700 });
  const vidrio = std(0xb8c8d8, 0.1, 0.1, { transparent: true, opacity: 0.18, depthWrite: false });
  const ZC1 = ZB + PAS;
  const panelesC = new THREE.Mesh(juntar([
    { g: new THREE.BoxGeometry(X1 - X0, 6, PAS), m: new THREE.Matrix4().makeTranslation((X0 + X1) / 2, TOP + 3, (ZB + ZC1) / 2) },
    { g: new THREE.BoxGeometry(X1 - X0, TOP, 6), m: new THREE.Matrix4().makeTranslation((X0 + X1) / 2, TOP / 2, ZC1) },
    ...[X0, X1].map((x) => ({ g: new THREE.BoxGeometry(6, TOP, PAS), m: new THREE.Matrix4().makeTranslation(x, TOP / 2, (ZB + ZC1) / 2) })),
  ]), vidrio);
  panelesC.userData.solo = true;
  cont.add(panelesC);
  for (const x of [X0, X1]) for (const z of [ZB, ZC1]) caja(30, TOP, 30, MT.zincOsc, x, TOP / 2, z, cont);
  for (const x of [X0, X1]) caja(30, 30, PAS, MT.zincOsc, x, TOP, (ZB + ZC1) / 2, cont);
  caja(X1 - X0, 30, 30, MT.zincOsc, (X0 + X1) / 2, TOP, ZC1, cont);
  for (const x of [X0, X1]) caja(10, 60, 200, MT.zincOsc, x + (x === X0 ? -8 : 8), 1100, (ZB + ZC1) / 2, cont);   // las manijas de las puertas

  // ================================================================= la charola de la fibra (amarilla), arriba de la fila
  const charola = pieza('charola', { sale: [0, 1, 0], dist: 300 });
  const yCh = TOP + A.charola, zCh = ZB - 120, amarillo = std(0xf2c230, 0.5, 0.05);
  caja(X1 - X0 - 40, 6, 170, amarillo, (X0 + X1) / 2, yCh, zCh, charola);
  for (const s of [-1, 1]) caja(X1 - X0 - 40, 70, 6, amarillo, (X0 + X1) / 2, yCh + 35, zCh + s * 85, charola);
  for (let i = 0; i < n; i++) caja(150, A.charola - 10, 6, amarillo, xc(i), TOP + (A.charola - 10) / 2, zCh + 80, charola);   // la bajada a cada gabinete

  const curva = (pts) => new THREE.CatmullRomCurve3(pts, false, 'centripetal');
  // ================================================================= el líquido, para comparar: las mismas 64 GPUs en un gabinete
  // (8 servidores HGX B200 de 4U con placas frías, la CDU abajo y los dos colectores atrás, el frío azul y el caliente rojo)
  const LQ = M.liquido, liqG = pieza('liquido', { sale: [1, 0, 0], dist: 500 });
  const xL = X1 + PAS * 0.9 + R.ancho / 2;
  for (const sx of [-1, 1]) for (const z of [ZF, ZB]) caja(R.poste, TOP, R.poste, MT.chapa, xL + sx * (R.ancho / 2 - R.poste / 2), TOP / 2, z + (z === ZF ? 1 : -1) * R.poste / 2, liqG);
  for (const y of [R.zocalo / 2, TOP - R.techo / 2]) caja(R.ancho, 50, R.fondo, MT.chapa, xL, y, 0, liqG);
  const servLq = Array.from({ length: LQ.n }, (_, k) => yU(LQ.u0 + k * LQ.u) + 1);
  for (const y of servLq) {
    caja(R.hueco - 8, LQ.u * U - 3, LQ.fondo, MT.chapa, xL, y + (LQ.u * U) / 2, ZRF + LQ.fondo / 2, liqG);
    caja(R.panel, LQ.u * U - 3, 6, MT.gpuCara, xL, y + (LQ.u * U) / 2, ZRF - 3, liqG);
  }
  caja(R.hueco - 8, LQ.cdu_u * U - 3, LQ.fondo, MT.blanco, xL, yU(LQ.cdu_u0) + (LQ.cdu_u * U) / 2, ZRF + LQ.fondo / 2, liqG);   // la CDU de 4U
  const zMan = ZRF + LQ.fondo + 90;
  const lqTubos = (mat, dx) => {
    const partes = [{ g: new THREE.CylinderGeometry(22, 22, servLq[LQ.n - 1] - yU(LQ.cdu_u0) + 200, 12), m: new THREE.Matrix4().makeTranslation(xL + dx, (servLq[LQ.n - 1] + yU(LQ.cdu_u0)) / 2 + 100, zMan) }];
    for (const y of servLq) for (const k of [-1, 1]) {
      const cu = curva([V3(xL + dx, y + 60 + k * 30, zMan), V3(xL + dx * 0.6, y + 60 + k * 30, zMan - 40), V3(xL + dx * 0.4, y + 60 + k * 30, ZRF + LQ.fondo + 4)]);
      partes.push({ g: new THREE.TubeGeometry(cu, 8, 7, 6, false) });
    }
    const m = new THREE.Mesh(juntar(partes), mat); liqG.add(m); m.userData.solo = true; return m;
  };
  lqTubos(std(0x2f6fd6, 0.4, 0.2), -140); lqTubos(std(0xd8342c, 0.4, 0.2), 140);

  // ================================================================= los cables
  // Un cable de aquí es un manojo (las 128 fibras de los rieles, los 48 cordones a la PDU A…): cada hilo es un tubo y todos
  // juntos son un solo objeto (una llamada de dibujo). Cada manojo es un cable de content/equipos/fila.json.
  function manojo(id, rutas, r, mat, { colores = null, padre = null } = {}) {
    const g = grupoCable(id);
    const partes = rutas.map((pts, k) => {
      const cu = curva(pts), seg = Math.max(12, Math.min(60, Math.round(cu.getLength() / 60)));
      return { g: new THREE.TubeGeometry(cu, seg, r, 5, false), color: colores ? new THREE.Color(colores[k]) : null };
    });
    const m = new THREE.Mesh(juntar(partes), mat);
    m.userData.cable = id;
    (padre || g).add(m);
    if (!padre) { cables[id].hilos.push(...rutas.map(() => null)); cables[id].puntas = [rutas[0][0].clone(), rutas[0][rutas[0].length - 1].clone()]; }
    return m;
  }
  const conColor = std(0xffffff, 0.55, 0.05, { vertexColors: true });

  // ---------------------------------------------------------------- la corriente: de la caja de derivación a la PDU
  for (const l of ['a', 'b']) {
    const z = l === 'a' ? zBA : zBB;
    manojo(`corriente_${l}`, Array.from({ length: n }, (_, i) => {
      const xd = xc(i) + (l === 'a' ? -90 : 90), top = V3(pduX(i, l), PD.y0 + PD.alto, zPdu);
      return [V3(xd, derivY, z), V3(xd, derivY - 200, z - 30), V3(top.x, TOP + 120, zPdu + 60), V3(top.x, TOP - 60, zPdu), top];
    }), 9, l === 'a' ? MT.rojo : MT.azul);
  }
  // ---------------------------------------------------------------- los cordones de las fuentes: 3 a la PDU A y 3 a la B
  // (en «Ármala», si los de B se conectan a la A, se ven los «mal»: todos a la misma PDU)
  const cordones = (l, mal = false) => {
    const rutas = [];
    NODOS.forEach((nd) => {
      const j = nd.j;
      for (let k = 0; k < 3; k++) {
        const f = l === 'a' ? k : k + 3;
        const [x, y] = fuenteXY(nd, f);
        const destino = mal ? 'a' : l;
        const s = salida(nd.rack, destino, Math.min(PD.c19 - 1, j * 3 + k));
        const p0 = V3(x, y, ZNB + 12);
        rutas.push([p0, V3(x, y, ZNB + 60), V3((x + s.x) / 2, (y + s.y) / 2, ZNB + 110), V3(s.x, s.y, s.z + 40), s]);
      }
    });
    return rutas;
  };
  manojo('fuentes_a', cordones('a'), 4, MT.negro);
  manojo('fuentes_b', cordones('b'), 4, MT.negro);
  const fuentesMal = manojo('fuentes_b', cordones('b', true), 4, MT.negro, { padre: cables.fuentes_b.grupo });
  fuentesMal.visible = false;

  // ---------------------------------------------------------------- los rieles: la GPU n de cada servidor, a la hoja n
  // Cada jaula OSFP lleva dos puertos (dos rieles). La fibra sube por atrás del gabinete, corre por la charola y baja
  // al gabinete de red, a la hoja de su riel. «cruzado»: una fibra en la hoja de al lado; «mitad»: cada servidor con
  // la mitad de sus fibras.
  const puertoHoja = (k, nodo) => { const s = HOJAS.lista[k]; return V3(xR - 200 + (nodo % 16) * 26.5, s.y0 + 12, ZSW + 8); };
  const rutaRiel = (nd, idx, k, hoja = k) => {
    const [cx, cy] = jaulaXY(nd, Math.floor(k / 2));
    const p0 = V3(cx + (k % 2 ? 7 : -7), cy, ZNB + 12);
    const xs = nd.x + 150 + (k - 3.5) * 5, zs = ZB - 150 - (idx % 4) * 6;
    const xb = xR - 230 + hoja * 6 - (nd.rack > iRed ? -30 : 0);
    const dest = puertoHoja(hoja, idx);
    return [p0, V3(p0.x, p0.y, ZNB + 70), V3(xs, p0.y + 40, zs), V3(xs, TOP - 40, zs), V3(xs, yCh + 15, zCh - 40 + k * 8), V3(xb, yCh + 15, zCh - 40 + k * 8), V3(xb, TOP - 40, zs + 30), V3(xb, dest.y + 60, ZSW + 70), V3(dest.x, dest.y, ZSW + 60), dest];
  };
  const rielesDe = (modo) => {
    const rutas = [], colores = [];
    NODOS.forEach((nd, idx) => {
      for (let k = 0; k < 8; k++) {
        if (modo === 'mitad' && k % 2) continue;
        const hoja = modo === 'cruzado' && idx === 5 && k === 3 ? 4 : k;
        rutas.push(rutaRiel(nd, idx, k, hoja));
        colores.push(modo === 'cruzado' && idx === 5 && k === 3 ? 0xff3b30 : RIELES[k]);
      }
    });
    return { rutas, colores };
  };
  const RB = rielesDe('bien');
  const rielesBien = manojo('rieles', RB.rutas, 2.6, conColor, { colores: RB.colores });
  const rielesVar = {};
  for (const modo of ['cruzado', 'mitad']) { const x = rielesDe(modo); rielesVar[modo] = manojo('rieles', x.rutas, 2.6, conColor, { colores: x.colores, padre: cables.rieles.grupo }); rielesVar[modo].visible = false; }
  const matFibra = conColor;

  // ---------------------------------------------------------------- de cada hoja a los dos spines (cobre, DAC)
  {
    const rutas = [];
    HOJAS.lista.forEach((h, k) => {
      for (let m = 0; m < 32; m++) {
        const sp = SPINES.lista[m % RD.spines];
        const p0 = V3(xR - 200 + (m % 16) * 26.5, h.y0 + (m < 16 ? 12 : 31), ZSW + 8);
        const q = k * 4 + Math.floor(m / RD.spines);
        const p1 = V3(xR - 200 + (q % 16) * 26.5, sp.y0 + (q < 16 ? 12 : 31), ZSW + 8);
        rutas.push([p0, V3(p0.x, p0.y + 10, ZSW + 60 + k * 4), V3((p0.x + p1.x) / 2 + 160, (p0.y + p1.y) / 2, ZSW + 110), V3(p1.x, p1.y - 10, ZSW + 60), p1]);
      }
    });
    manojo('hoja_spine', rutas, 3, MT.negro);
  }
  // ---------------------------------------------------------------- la administración (BMC) y la red de entrada: al switch de arriba
  const torDe = (rack, k) => TOR.find((t) => t.rack === rack && t.k === k);
  const alTor = (p, t, dx) => { const d = V3(t.x - 190 + dx, t.y0 + 12, ZSW + 8); return [p, V3(p.x, p.y, ZNB + 50), V3(t.x - 250 + dx / 3, p.y + 30, ZB - 110), V3(t.x - 250 + dx / 3, d.y - 40, ZB - 110), V3(d.x, d.y, ZSW + 50), d]; };
  manojo('bmc', NODOS.map((nd) => alTor(V3(...bmcXY(nd), ZNB + 10), torDe(nd.rack, 0), nd.j * 30)), 2.8, MT.azul);
  // la red de entrada (de cada BlueField-3 al switch de entrada del gabinete de red), por la misma charola
  const puertoEntrada = (k, i) => { const s = ENTRADA.lista[k]; return V3(xR - 200 + (i % 16) * 26.5, s.y0 + 12, ZSW + 8); };
  manojo('entrada', NODOS.flatMap((nd, idx) => [0, 1].map((k) => {
    const [x, y] = bfXY(nd, k), p0 = V3(x, y, ZNB + 12), dest = puertoEntrada(k, idx), xs = nd.x + 210 + k * 6, zs = ZB - 170, xb = xR + 230 + k * 8;
    return [p0, V3(x, y, ZNB + 60), V3(xs, y + 30, zs), V3(xs, yCh + 30, zCh + 60), V3(xb, yCh + 30, zCh + 60), V3(xb, dest.y + 60, ZSW + 80), V3(dest.x, dest.y, ZSW + 60), dest];
  })), 2.8, MT.verde);

  // ================================================================= lo que pasa: lo manda el panel con fila()
  let marcar = null, vivasDe = null, ultimo = null, liquido = false, armV = null;
  const etiquetaRack = (i) => V3(xc(i), TOP + 80, ZF);
  function ponerLuces(lista, inst, colores) { lista.forEach((c, k) => inst.setColorAt(k, new THREE.Color(colores[c] ?? c))); inst.instanceColor.needsUpdate = true; }
  function verLiquido(on) { liqG.visible = on; }
  function aplicar(s) {
    ultimo = s;
    if (s.nodos) ponerLuces(s.nodos, luces, LUZ);
    if (s.switches) ponerLuces(s.switches.map((x, k) => (x === 'caido' ? LUZ.caido : x === 'apagado' ? LUZ.apagado : k < 8 ? RIELES[k] : LUZ.ok)), lucesSw, {});
    if (s.pdus) ponerLuces(s.pdus.map((x) => (x === 'caido' ? LUZ.caido : x === 'apagado' ? LUZ.apagado : x === 'alto' ? LUZ.lleno : LUZ.ok)), lucesP, {});
    // el tráfico entre servidores (entrenar): la fibra brilla con su color
    matFibra.emissive = new THREE.Color(s.trafico ? 0x3d7bff : 0x000000);
    matFibra.emissiveIntensity = s.trafico ? 0.25 + 0.5 * s.trafico : 0;
    liquido = !!s.liquido;
    if (!armV) verLiquido(liquido);
    const L = s.etiquetas || [];
    vivasDe && vivasDe(L.map((e) => ({ p: e.donde === 'rack' ? etiquetaRack(e.i) : e.donde === 'liquido' ? V3(xL, TOP + 80, ZF) : V3(xR, TOP + 260, ZF), texto: e.texto, clase: e.clase || '' })));
    marcar && marcar();
  }

  // ================================================================= «Ármala»: lo propio de la fila
  const OBJ = { gabinetes: gab, entrada_sw: ENTRADA.g, contencion: cont, busway_a: piezas.busway_a, busway_b: piezas.busway_b, pdus_a: piezas.pdus_a, pdus_b: piezas.pdus_b,
    hojas: HOJAS.g, spines: SPINES.g, tor: torG, nodos: nodosG, charola };
  const armado = {
    obj: OBJ,
    gira: {},
    atras: ['pdus_a', 'pdus_b', 'corriente_a', 'corriente_b', 'fuentes_a', 'fuentes_b', 'rieles', 'hoja_spine', 'bmc', 'entrada', 'contencion'],
    dirFrente: V3(0.4, 0.45, -1), dirAtras: V3(0.35, 0.6, 1),
    dist: (id) => ({ nodos: 900, hojas: 600, spines: 600, tor: 500, gabinetes: 0 })[id] ?? 300,
    metaActual: (id) => ({ gabinetes: V3(0, 0, -1600), busway_a: V3(0, 500, 0), busway_b: V3(0, 500, 0), contencion: V3(0, 600, 0), charola: V3(0, 400, 0), pdus_a: V3(0, 0, 500), pdus_b: V3(0, 0, 500) })[id] || null,
    visibles: (v) => {
      armV = v;
      verLiquido(false);
      const malB = v.hecho.fuentes_b === 'a';
      fuentesMal.visible = malB; cables.fuentes_b.grupo.children.forEach((m) => { if (m !== fuentesMal) m.visible = !malB; });
      const modo = v.hecho.rieles || 'bien';
      rielesBien.visible = modo === 'bien'; rielesVar.cruzado.visible = modo === 'cruzado'; rielesVar.mitad.visible = modo === 'mitad';
      // sin la contención, las puertas del pasillo caliente no están
      piezas.contencion.visible = v.piezas.contencion === 'si' || (v.actual && v.actual.id === 'contencion');
      // las luces: apagadas hasta encender
      ponerLuces(NODOS.map(() => 'apagado'), luces, LUZ);
      ponerLuces([...HOJAS.lista, ...SPINES.lista].map(() => LUZ.apagado), lucesSw, {});
      ponerLuces(lucesPdu.map(() => LUZ.apagado), lucesP, {});
    },
    soltar: () => {
      armV = null;
      fuentesMal.visible = false; cables.fuentes_b.grupo.children.forEach((m) => { if (m !== fuentesMal) m.visible = true; });
      rielesBien.visible = true; rielesVar.cruzado.visible = false; rielesVar.mitad.visible = false;
      verLiquido(liquido);
      if (ultimo) aplicar(ultimo); else { ponerLuces(NODOS.map(() => 'libre'), luces, LUZ); ponerLuces([...HOJAS.lista, ...SPINES.lista].map((s, k) => (k < 8 ? RIELES[k] : LUZ.ok)), lucesSw, {}); ponerLuces(lucesPdu.map(() => LUZ.ok), lucesP, {}); }
    },
    // al encender: las luces de lo que tiene corriente, y lo que se cae
    alEncender: (e) => {
      if (!e) { ponerLuces(NODOS.map(() => 'apagado'), luces, LUZ); ponerLuces([...HOJAS.lista, ...SPINES.lista].map(() => LUZ.apagado), lucesSw, {}); ponerLuces(lucesPdu.map(() => LUZ.apagado), lucesP, {}); return; }
      const G = e.giran || {};
      ponerLuces(NODOS.map((nd) => (G.nodos === false ? 'apagado' : G[`rack_${nd.rack}`] === 'caido' ? 'caido' : G.nodos ? (G.calor ? 'lleno' : 'libre') : 'apagado')), luces, LUZ);
      ponerLuces([...HOJAS.lista, ...SPINES.lista].map((s, k) => (!G.red ? LUZ.apagado : G.riel_mal === k ? LUZ.caido : k < 8 ? RIELES[k] : LUZ.ok)), lucesSw, {});
      ponerLuces(lucesPdu.map((p) => (G[`pdu_${p.l}`] === 'caido' ? LUZ.caido : G[`pdu_${p.l}`] === 'alto' ? LUZ.lleno : G[`pdu_${p.l}`] ? LUZ.ok : LUZ.apagado)), lucesP, {});
    },
    estado: () => ({ mal: fuentesMal.visible, rieles: rielesBien.visible ? 'bien' : rielesVar.cruzado.visible ? 'cruzado' : rielesVar.mitad.visible ? 'mitad' : 'no', contencion: piezas.contencion.visible, liquido: liqG.visible }),
  };

  // ---------------------------------------------------------------- las vistas (en mm)
  const vistas = {
    fila: { caja: [V3(X0 - 200, 0, ZF - PAS), V3(xL + R.ancho / 2, yBus + 100, ZC1)], dir: V3(0.55, 0.5, -1) },
    frente: { caja: [V3(X0, 0, ZF - 200), V3(X1, TOP, ZF + 100)], dir: V3(0.12, 0.18, -1) },
    atras: { caja: [V3(X0, 0, ZB - 300), V3(X1, yBus + 80, ZB + 250)], dir: V3(0.25, 0.4, 1) },
    red: { caja: [V3(xR - R.ancho / 2, yU(RD.hojas_u0) - 200, ZB - 300), V3(xR + R.ancho / 2, TOP + A.charola + 80, ZB + 200)], dir: V3(0.3, 0.25, 1) },
    arriba: { caja: [V3(X0, TOP - 200, ZF), V3(xL + R.ancho / 2, yBus + 120, ZC1)], dir: V3(0.25, 1.6, 0.55) },
    liquido: { caja: [V3(xL - R.ancho / 2 - 100, 0, ZF - 100), V3(xL + R.ancho / 2 + 100, TOP + 80, ZB + 100)], dir: V3(0.7, 0.35, 1) },
    servidor: { caja: [V3(xc(0) - R.ancho / 2, yU(N.u0) - 40, ZF - 80), V3(xc(0) + R.ancho / 2, yU(N.u0 + N.u) + 40, ZF + 200)], dir: V3(0.45, 0.3, -1) },
  };
  return {
    vistas,
    vistaInicial: 'fila',
    vistaEncender: 'atras',
    vidrios: [cont],
    caja: ['gabinetes', 'contencion'],
    encuadre: ['gabinetes', 'nodos', 'hojas', 'busway_a', 'busway_b'],
    dirDespiece: V3(0.5, 0.6, -1),
    armado,
    api: (ctx) => {
      marcar = ctx.marcarSucio;
      vivasDe = ctx.vivas;
      verLiquido(false);
      if (ultimo) aplicar(ultimo);
      return {
        fila: (s) => aplicar(s),
        // para las pruebas: la luz de cada servidor y de cada switch, y si se ve el líquido
        estadoFila: () => ({ nodos: NODOS.map((_, k) => { const c = new THREE.Color(); luces.getColorAt(k, c); return '#' + c.getHexString(); }), switches: Array.from({ length: 8 + RD.spines }, (_, k) => { const c = new THREE.Color(); lucesSw.getColorAt(k, c); return '#' + c.getHexString(); }), liquido: liqG.visible, trafico: matFibra.emissiveIntensity }),
        cajaPieza: (id) => { const b = new THREE.Box3().setFromObject(piezas[id]); return { min: b.min.divideScalar(0.01).toArray().map(Math.round), max: b.max.divideScalar(0.01).toArray().map(Math.round) }; },
      };
    },
  };
}

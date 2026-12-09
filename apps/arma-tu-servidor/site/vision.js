// La escena 3D de «Visión en tiempo real» (simulador 15): una línea de producción con su banda, las cámaras IP colgadas
// de una viga, el gabinete de pared del borde (el switch PoE y una Jetson) y, del otro lado de un muro cortado, el cuarto
// de servidores con un rack y el servidor 4U (sin tapa: se ven sus tarjetas T4 o L4) con los discos de la grabación.
// El motor (luz, materiales, despiece, elegir, vistas, mouse) vive en motor3d.js; aquí solo se construyen las piezas.
// Las medidas salen de content/equipos/vision.json (milímetros); la planta, la viga, el gabinete y el rack son utilería.
// Coordenadas: x a lo largo de la línea (y hacia el cuarto), y hacia arriba (el piso en 0), z hacia ti.
//
// «Hazla trabajar» (site/camaras.js) llama vision(s): cuántas cámaras se ven, a dónde va el video (la Jetson o el
// servidor), cuántas tarjetas lleva el servidor y cómo va cada etapa. Los cuadros del video son unas placas que corren
// por los cables de las cámaras al switch y del switch al equipo; frente al equipo se apilan en fila, y si una etapa no
// alcanza, los que sobran caen en rojo. La subida, el equipo y los discos se encienden en verde, ámbar o rojo.
import { crearEquipo3D } from './motor3d.js';

export function crear(contenedor, D, opciones) { return crearEquipo3D(contenedor, D, opciones, construir); }

const COLOR = { ok: 0x2fc8ff, verde: 0x34c759, ambar: 0xffa31a, rojo: 0xff3b30 };

function construir(K) {
  const { THREE, V3, MT, std, M, raiz, caja, cil, copias, pieza, sub, cables, grupoCable, curva, juntar } = K;
  const PI = M.piso, MU = M.muro, BA = M.banda, VG = M.viga, CA = M.camara, GA = M.gabinete, SW = M.switch, JE = M.jetson, RK = M.rack, SV = M.servidor, GP = M.gpu, DI = M.disco;
  const concreto = std(0x9c9c98, 0.95, 0), pared = std(0xcfccc3, 0.9, 0), amarillo = std(0xe2b31c, 0.6, 0.1), banda = std(0x26272b, 0.85, 0.05);
  const carton = std(0xb8915c, 0.85, 0), azul = std(0x2d6cdf, 0.6, 0.05), acero = std(0x6f757e, 0.5, 0.6);

  // ================================================================= el piso y el muro cortado (de utilería, sin pieza)
  const fondo = new THREE.Group(); fondo.userData.raiz = true; raiz.add(fondo);
  caja(PI.x1 - PI.x0, 20, PI.z1 - PI.z0, concreto, (PI.x0 + PI.x1) / 2, -10, (PI.z0 + PI.z1) / 2, fondo);
  // la pared del fondo de la planta (baja, para ver) y el muro hacia el cuarto, cortado a media altura
  caja(MU.x - PI.x0, 1400, MU.grosor, pared, (PI.x0 + MU.x) / 2, 700, PI.z0 - MU.grosor / 2, fondo);
  caja(MU.grosor, 1100, PI.z1 - PI.z0 - 900, pared, MU.x, 550, (PI.z0 + PI.z1) / 2 - 450, fondo);
  caja(PI.x1 - MU.x, 1400, MU.grosor, pared, (MU.x + PI.x1) / 2, 700, PI.z0 - MU.grosor / 2, fondo);
  // las rayas amarillas del pasillo junto a la línea
  for (const z of [BA.ancho / 2 + 450, -BA.ancho / 2 - 450]) caja(BA.x1 - BA.x0 + 400, 2, 60, amarillo, (BA.x0 + BA.x1) / 2, 1, z, fondo);

  // ================================================================= la banda transportadora, con cajas que pasan
  const bandaP = pieza('banda', { sale: [0, 0, 1], dist: 0 });
  const xB = (BA.x0 + BA.x1) / 2, largoB = BA.x1 - BA.x0;
  caja(largoB, 40, BA.ancho, banda, xB, BA.alto - 20, 0, bandaP);
  for (const s of [-1, 1]) caja(largoB, 90, 40, acero, xB, BA.alto - 30, s * (BA.ancho / 2 + 20), bandaP);
  for (let x = BA.x0 + 200; x < BA.x1; x += 900) for (const s of [-1, 1]) caja(50, BA.alto - 60, 50, acero, x, (BA.alto - 60) / 2, s * (BA.ancho / 2 - 20), bandaP);
  for (const x of [BA.x0, BA.x1]) cil(55, BA.ancho, acero, x, BA.alto - 40, 0, bandaP, { eje: 'z', seg: 16 });
  // las cajas: una malla de instancias que avanza sobre la banda
  const CAJAS = 9, cajaL = 380, cajaA = 260;
  const cajas = new THREE.InstancedMesh(new THREE.BoxGeometry(cajaL, cajaA, 320), carton, CAJAS);
  cajas.userData.solo = true; bandaP.add(cajas);
  const m4 = new THREE.Matrix4();
  const moverCajas = (t) => {
    for (let i = 0; i < CAJAS; i++) {
      const u = (((t / 1000) * 260) / largoB + i / CAJAS) % 1;
      cajas.setMatrixAt(i, m4.makeTranslation(BA.x0 + 150 + u * (largoB - 300), BA.alto + cajaA / 2, (i % 3 - 1) * 60));
    }
    cajas.instanceMatrix.needsUpdate = true;
  };
  moverCajas(0);

  // ================================================================= las vigas: la primera siempre; con más de 16 cámaras, hasta 4 filas
  const zV = -300, xV0 = BA.x0, xV1 = BA.x1;
  const FILAS = CA.filas, POR_FILA = CA.por_fila, NC = CA.max;
  const zFila = (k) => zV - k * CA.entre_filas;
  const vigaP = pieza('viga', { sale: [0, 1, 0], dist: 0 });
  const vigas = [];
  for (let k = 0; k < FILAS; k++) {
    const g = k ? sub(vigaP) : vigaP, z = zFila(k);
    caja(xV1 - xV0 + 200, VG.alto, VG.ancho, acero, (xV0 + xV1) / 2, VG.y + VG.alto / 2, z, g);
    // (las filas de atrás comparten un poste por lado; la primera trae los suyos con su base)
    copias(120, VG.y, 120, acero, [[xV0 - 60, VG.y / 2, z], [xV1 + 60, VG.y / 2, z]], g);
    if (!k) copias(400, 16, 400, acero, [[xV0 - 60, 8, z], [xV1 + 60, 8, z]], g);
    if (k) { g.userData.solo = true; g.visible = false; vigas.push(g); }
  }

  // ================================================================= las cámaras: mallas de instancias (soporte, cuerpo, lente y su luz)
  const camP = pieza('camaras', { sale: [0, -1, 0.4], dist: 260 });
  const yCam = VG.y - 170, inclin = -0.62;                                // miran hacia la banda, hacia abajo y al frente
  const geoSop = new THREE.BoxGeometry(30, 170, 30), geoCuerpo = new THREE.CylinderGeometry(CA.diametro / 2, CA.diametro / 2, CA.largo, 18), geoLente = new THREE.CylinderGeometry(CA.diametro / 2 - 8, CA.diametro / 2 - 8, 8, 18);
  const geoLuz = new THREE.CylinderGeometry(CA.diametro / 2 + 1, CA.diametro / 2 + 1, 10, 18);
  geoCuerpo.rotateX(Math.PI / 2); geoLente.rotateX(Math.PI / 2); geoLuz.rotateX(Math.PI / 2);
  const mallaCam = (geo, mat) => { const im = new THREE.InstancedMesh(geo, mat, NC); camP.add(im); return im; };
  const sopM = mallaCam(geoSop, MT.blanco), cuerpoM = mallaCam(geoCuerpo, MT.blanco), lenteM = mallaCam(geoLente, MT.hueco);
  // la luz de cada cámara (verde si el PoE le alcanza, roja si no prende): solo al trabajar o al arrancarla armada
  const luzCamM = new THREE.InstancedMesh(geoLuz, new THREE.MeshBasicMaterial({ color: 0xffffff }), NC);
  luzCamM.userData.solo = true; luzCamM.raycast = () => {}; luzCamM.visible = false; camP.add(luzCamM);
  const rot = new THREE.Matrix4().makeRotationX(inclin), colorV = new THREE.Color(COLOR.verde), colorR = new THREE.Color(COLOR.rojo);
  // dónde va cada cámara: hasta 16, en la primera viga como siempre; con más, repartidas en filas de hasta POR_FILA
  const lugares = (n) => {
    if (n <= CA.cada_max) return Array.from({ length: n }, (_, i) => ({ x: CA.x0 + i * CA.cada, z: zV, fila: 0 }));
    const filas = Math.min(FILAS, Math.ceil(n / POR_FILA)), porFila = Math.ceil(n / filas), paso = (xV1 - xV0 - 200) / porFila;
    return Array.from({ length: n }, (_, i) => { const k = Math.floor(i / porFila), j = i % porFila; return { x: xV0 + 100 + (j + 0.5) * paso, z: zFila(k), fila: k }; });
  };
  let lugarCam = lugares(CA.cada_max), nCam = 0;
  const tubosCam = { n: -1, malla: null };
  function ponerCamaras(n) {
    n = Math.max(1, Math.min(NC, n));
    if (n === nCam) return;
    nCam = n; lugarCam = lugares(n);
    lugarCam.forEach(({ x, z }, i) => {
      sopM.setMatrixAt(i, m4.makeTranslation(x, VG.y - 85, z));
      const base = new THREE.Matrix4().makeTranslation(x, yCam, z + 30).multiply(rot);
      cuerpoM.setMatrixAt(i, base);
      const frente = base.clone().multiply(new THREE.Matrix4().makeTranslation(0, 0, CA.largo / 2 + 2));
      lenteM.setMatrixAt(i, frente);
      luzCamM.setMatrixAt(i, base.clone().multiply(new THREE.Matrix4().makeTranslation(0, 0, CA.largo / 2 - 6)));
    });
    for (const im of [sopM, cuerpoM, lenteM, luzCamM]) { im.count = n; im.instanceMatrix.needsUpdate = true; im.computeBoundingSphere && im.computeBoundingSphere(); }
    const filas = 1 + Math.max(...lugarCam.map((l) => l.fila));
    vigas.forEach((g, k) => { g.visible = k + 1 < filas; });
    cablesCamaras(n);
    ponerSwitches(Math.ceil(n / SW.puertos));
  }
  // cuántas prenden (el PoE): las primeras «prenden» en verde y las demás en rojo; null = sin luz
  function luzCamaras(prenden) {
    luzCamM.visible = prenden !== null && prenden !== undefined;
    if (!luzCamM.visible) return;
    for (let i = 0; i < nCam; i++) luzCamM.setColorAt(i, i < prenden ? colorV : colorR);
    luzCamM.instanceColor.needsUpdate = true;
  }

  // ================================================================= el gabinete de pared: los switches PoE, el NVR y la Jetson
  const zG = PI.z0 + GA.fondo / 2, xG = GA.x, yG0 = GA.y, yG1 = GA.y + GA.alto;
  const gabP = pieza('gabinete', { sale: [0, 0, 1], dist: 0 });
  const t = 12;
  caja(GA.ancho, t, GA.fondo, MT.chapa, xG, yG1 - t / 2, zG, gabP); caja(GA.ancho, t, GA.fondo, MT.chapa, xG, yG0 + t / 2, zG, gabP);
  for (const s of [-1, 1]) caja(t, GA.alto, GA.fondo, MT.chapa, xG + s * (GA.ancho / 2 - t / 2), (yG0 + yG1) / 2, zG, gabP);
  caja(GA.ancho, GA.alto, t, MT.chapaIn, xG, (yG0 + yG1) / 2, PI.z0 + t / 2, gabP);
  // los rieles de 19 pulgadas y una repisa para la Jetson
  copias(16, GA.alto - 40, 16, acero, [-1, 1].map((s) => [xG + s * 232, (yG0 + yG1) / 2, zG + GA.fondo / 2 - 40]), gabP);
  const yRepisa = yG0 + 180;
  caja(GA.ancho - 40, 6, GA.fondo - 60, acero, xG, yRepisa, zG, gabP);
  // los switches (1U cada uno, de arriba hacia abajo): uno por cada 16 cámaras
  const swP = pieza('switch', { sale: [0, 0, 1], dist: 260 });
  const ySwDe = (s) => yG1 - 120 - s * SW.u, zSw = zG + GA.fondo / 2 - 30 - SW.fondo / 2;
  const puerto = (s, p) => V3(xG - 190 + (p % 8) * 22, ySwDe(s) + (p < 8 ? 7 : -7), zSw + SW.fondo / 2 + 2);
  const switches = [];
  const verdeLed = std(0x34c759, 0.4, 0, { emissive: 0x1a7a30 });
  for (let s = 0; s < CA.max / SW.puertos; s++) {
    const g = s ? sub(swP) : swP, y = ySwDe(s);
    caja(SW.ancho, SW.alto, SW.fondo, MT.chapa, xG, y, zSw, g);
    copias(13, 13, 2, MT.hueco, Array.from({ length: SW.puertos }, (_, i) => { const p = puerto(s, i); return [p.x, p.y, p.z - 1]; }), g);
    copias(4, 3, 1, verdeLed, Array.from({ length: SW.puertos }, (_, i) => [xG - 197 + (i % 8) * 22, y + (i < 8 ? 15 : -15), zSw + SW.fondo / 2 + 1.5]), g);
    caja(24, 16, 2, MT.hueco, xG + 150, y, zSw + SW.fondo / 2 + 1, g);                          // la subida
    if (s) { g.visible = false; switches.push(g); }
  }
  function ponerSwitches(k) { switches.forEach((g, i) => { g.visible = i + 1 < k; }); }
  const ySw = ySwDe(0);
  // el NVR (2U), abajo de los switches: graba el video de las cámaras sin pasar por el servidor
  const nvrP = pieza('nvr', { sale: [0, 0, 1], dist: 240 });
  const yN = yG0 + 330, zN = zG + GA.fondo / 2 - 30 - SW.fondo / 2;
  caja(SW.ancho, 86, SW.fondo + 40, MT.chapa, xG, yN, zN - 20, nvrP);
  copias(96, 30, 3, MT.plastico, [0, 1, 2, 3].map((k) => [xG - 150 + k * 100, yN, zN + SW.fondo / 2 + 1.5]), nvrP);
  copias(5, 5, 1, std(0x2fc8ff, 0.4, 0, { emissive: 0x1a6a90 }), [0, 1, 2, 3].map((k) => [xG - 115 + k * 100, yN + 10, zN + SW.fondo / 2 + 3.2]), nvrP);
  const nvrMira = V3(xG, yN, zN);
  // la Jetson sobre su repisa (la tarjeta del kit con su disipador)
  const jeP = pieza('jetson', { sale: [0, 0, 1], dist: 260 });
  const xJ = xG - 120, zJ = zG + 40, yJ = yRepisa + 3;
  caja(JE.ancho, 1.6, JE.fondo, MT.pcb, xJ, yJ + 6, zJ, jeP);
  copias(5.2, 5, 5.2, MT.goma, [-44, 44].flatMap((dx) => [-34, 34].map((dz) => [xJ + dx, yJ + 2.5, zJ + dz])), jeP);
  caja(70, 28, 46, MT.alu, xJ + 6, yJ + 22, zJ + 4, jeP);
  copias(2, 22, 44, MT.aluOsc, Array.from({ length: 10 }, (_, i) => [xJ - 22 + i * 6, yJ + 47, zJ + 4]), jeP);
  caja(16, 14, 18, MT.plata, xJ + 30, yJ + 14, zJ - JE.fondo / 2 + 9, jeP);                       // el puerto de red
  const jetsonMira = V3(xJ, yJ + 40, zJ);

  // ================================================================= el cuarto: el rack y los servidores 4U (sin tapa)
  const rkP = pieza('rack', { sale: [1, 0, 0], dist: 0 });
  const xR = RK.x, zR = RK.z, zRf = zR + RK.fondo / 2, zRa = zR - RK.fondo / 2;
  copias(40, RK.alto, 40, MT.chapa, [xR - RK.ancho / 2 + 20, xR + RK.ancho / 2 - 20].flatMap((x) => [zRf - 20, zRa + 20].map((z) => [x, RK.alto / 2, z])), rkP);
  copias(RK.ancho, 40, RK.fondo, MT.chapa, [20, RK.alto - 20].map((y) => [xR, y, zR]), rkP);
  const ySv = [520, 520 - SV.alto - 40];                                  // el primero y, abajo, el segundo (con más de 4 tarjetas)
  const yS0 = ySv[0], yS1 = yS0 + SV.alto, zSf = zRf - 30, zSa = zSf - SV.fondo, zSc = (zSf + zSa) / 2;
  const svP = pieza('servidor', { sale: [0, 0, 1], dist: 300 });
  const gpP = pieza('gpus', { sale: [0, 1, 0], dist: 220 });
  const diP = pieza('discos', { sale: [0, 0, 1], dist: 180 });
  const tarjetas = [], segundos = [];
  ySv.forEach((y0, k) => {
    const sv = k ? sub(svP) : svP, gp = k ? sub(gpP) : gpP, di = k ? sub(diP) : diP;
    if (k) segundos.push(sv, gp, di);
    caja(SV.ancho, 4, SV.fondo, MT.chapa, xR, y0 + 2, zSc, sv);
    copias(4, SV.alto, SV.fondo, MT.chapa, [-1, 1].map((s) => [xR + s * (SV.ancho / 2 - 2), y0 + SV.alto / 2, zSc]), sv);
    caja(SV.ancho, SV.alto, 4, MT.chapa, xR, y0 + SV.alto / 2, zSa + 2, sv);
    caja(SV.ancho + 40, SV.alto, 8, MT.chapaIn, xR, y0 + SV.alto / 2, zSf, sv);                    // el frente, con sus orejas
    // por dentro: la tarjeta madre, el CPU con su disipador, la RAM y los ventiladores del medio
    caja(SV.ancho - 40, 3, 330, MT.pcb, xR, y0 + 10, zSa + 190, sv);
    caja(90, 60, 90, MT.alu, xR + 90, y0 + 45, zSa + 230, sv);
    copias(8, 34, 130, MT.pcbVerde, Array.from({ length: 8 }, (_, i) => [xR + 20 + i * 12 - (i >= 4 ? 140 : 0), y0 + 30, zSa + 230]), sv);
    copias(80, 80, 38, MT.ventilador, [-150, -50, 50, 150].map((x) => [xR + x, y0 + 50, zSf - 260]), sv);
    // las tarjetas (de bajo perfil): paradas en sus ranuras, atrás a la izquierda
    for (let i = 0; i < 4; i++) {
      const g = sub(gp); g.userData.raiz = true;
      const x = xR - 170 + i * 42, z = zSa + 110;
      caja(GP.grueso, GP.alto, GP.largo, MT.gpu, x, y0 + 14 + GP.alto / 2, z, g);
      caja(GP.grueso + 1, 8, GP.largo - 20, std(0x76b900, 0.5, 0.1), x, y0 + 14 + GP.alto - 6, z, g);
      caja(2, GP.alto + 10, 20, MT.plata, x, y0 + 14 + GP.alto / 2, zSa + 6, g);
      tarjetas.push(g);
    }
    // los discos de la grabación, en las bahías del frente (dos filas de cuatro)
    const posD = [];
    for (let f = 0; f < 2; f++) for (let c = 0; c < 4; c++) posD.push([xR - 165 + c * (DI.ancho + 8), y0 + 45 + f * (DI.alto + 30), zSf + 6]);
    copias(DI.ancho, DI.alto + 20, 10, MT.plastico, posD, di);
    copias(DI.ancho - 30, 6, 2, verdeLed, posD.map(([x, y, z]) => [x, y + DI.alto / 2, z + 6]), di);
  });
  const ponerSegundo = (on) => { for (const g of segundos) g.visible = on; };
  ponerSegundo(false);
  const servidorMira = V3(xR - 100, yS1 + 30, zSa + 110);

  // ================================================================= los cables
  // cada cámara: subir a su viga, ir por encima hasta el final, cruzar al gabinete y bajar a su puerto (switch s, puerto p)
  const yTop = VG.y + VG.alto + 12, xFin = xV1 + 140;
  const rutaCam = (i, { x, z }) => {
    const s = Math.floor(i / SW.puertos), p = i % SW.puertos, dz = ((i % 24) - 12) * 4, xb = xG - 210 + p * 24 + s * 3, pu = puerto(s, p);
    return [V3(x, yCam + 40, z + 10), V3(x, VG.y - 20, z + 50), V3(x + 20, yTop, z + dz), V3(xFin, yTop, z + dz), V3(xb, yTop, PI.z0 + 160 + p * 4), V3(xb, yG1 + 60, PI.z0 + 160), V3(xb, pu.y, zSw + SW.fondo / 2 + 40), pu];
  };
  const gPoe = grupoCable('poe');
  cables.poe.hilos.push(null);
  let curvasCam = [];
  // los cables de todas las cámaras en una sola malla (una llamada de dibujo), rehecha cuando cambia cuántas hay
  function cablesCamaras(n) {
    if (tubosCam.n === n) return;
    tubosCam.n = n;
    curvasCam = lugarCam.map((l, i) => curva(rutaCam(i, l)));
    const partes = curvasCam.map((cu) => ({ g: new THREE.TubeGeometry(cu, n > 32 ? 36 : 60, 3.2, 5, false) }));
    if (tubosCam.malla) { gPoe.remove(tubosCam.malla); tubosCam.malla.geometry.dispose(); }
    const m = new THREE.Mesh(juntar(partes), azul);
    m.userData.cable = 'poe'; gPoe.add(m); tubosCam.malla = m;
    cables.poe.puntas = [puerto(0, 0).clone(), curvasCam[0].getPointAt(0)];
    if (marcar) marcar();
  }
  let marcar = null;
  ponerCamaras(CA.cada_max);
  // del switch a la Jetson, dentro del gabinete
  const cuJ = curva([V3(xG + 120, ySw - 4, zSw + SW.fondo / 2 + 2), V3(xG + 120, ySw - 60, zSw + SW.fondo / 2 + 50), V3(xJ + 30, yJ + 60, zJ - JE.fondo / 2 - 40), V3(xJ + 30, yJ + 14, zJ - JE.fondo / 2 - 2)]);
  K.cordon('jetson_red', cuJ.getPoints(12), 3.4, std(0x2a2a2a, 0.6, 0.05), { clavija: [14, 12, 22] });
  // del switch al NVR, por el frente del gabinete
  K.cordon('nvr_red', [V3(xG + 100, ySw - 4, zSw + SW.fondo / 2 + 2), V3(xG + 100, ySw - 40, zSw + SW.fondo / 2 + 60), V3(xG + 230, yN + 60, zN + SW.fondo / 2 + 60), V3(xG + 190, yN, zN + SW.fondo / 2 + 20), V3(xG + 190, yN, zN + SW.fondo / 2 + 2)], 3.4, std(0x2a2a2a, 0.6, 0.05), { clavija: [14, 12, 22] });
  // la subida: del switch por la charola del techo, cruza el muro y baja al servidor por atrás
  const yC = M.charola.y;
  const ptsS = [V3(xG + 150, ySw, zSw + SW.fondo / 2 + 2), V3(xG + 150, ySw + 40, zSw + SW.fondo / 2 + 60), V3(xG + 150, yG1 + 80, PI.z0 + 300), V3(xG + 150, yC, PI.z0 + 300), V3(MU.x, yC, PI.z0 + 300), V3(xR - 120, yC, zRa - 120), V3(xR - 120, yS1 + 120, zRa - 120), V3(xR - 120, (yS0 + yS1) / 2, zSa - 30), V3(xR - 120, (yS0 + yS1) / 2, zSa)];
  K.cordon('subida', ptsS, 4.5, std(0xd99a1a, 0.6, 0.05), { clavija: [14, 12, 22] });
  const cuS = curva(ptsS);
  // la charola de la subida (utilería)
  const charola = new THREE.Group(); charola.userData.raiz = true; raiz.add(charola);
  { const ch = std(0x8d939b, 0.5, 0.6);
    caja(MU.x - (xG + 150) + 200, 10, 220, ch, (xG + 150 + MU.x) / 2, yC - 40, PI.z0 + 300, charola);
    const L = Math.hypot(xR - 120 - MU.x, zRa - 120 - (PI.z0 + 300)), a = Math.atan2(zRa - 120 - (PI.z0 + 300), xR - 120 - MU.x);
    const tr = caja(L, 10, 220, ch, (MU.x + xR - 120) / 2, yC - 40, (PI.z0 + 300 + zRa - 120) / 2, charola); tr.rotation.y = -a; }

  // ================================================================= «Hazla trabajar»: los cuadros que corren y la fila
  const rx = (color, opacity) => new THREE.MeshBasicMaterial({ color, transparent: true, opacity, depthTest: false, depthWrite: false });
  const sinToque = (m) => { m.userData.solo = true; m.raycast = () => {}; m.renderOrder = 20; m.visible = false; return m; };
  // los cuadros: placas de 16:9 que viajan; una malla para los buenos y otra para los que se pierden
  const PLACAS = 96;
  const geoPlaca = new THREE.BoxGeometry(64, 36, 4);
  const placas = sinToque(new THREE.InstancedMesh(geoPlaca, rx(0xffffff, 0.95), PLACAS)); raiz.add(placas);
  const rojas = sinToque(new THREE.InstancedMesh(geoPlaca, rx(COLOR.rojo, 0.95), 24)); raiz.add(rojas);
  placas.count = 0; rojas.count = 0;
  // lo que se enciende: la subida, el cable a la Jetson, el equipo (la Jetson o las tarjetas) y los discos (o el NVR)
  const tubo = (cu, r) => sinToque(new THREE.Mesh(new THREE.TubeGeometry(cu, 120, r, 6, false), rx(COLOR.ok, 0.7)));
  const luzSubida = tubo(cuS, 9); raiz.add(luzSubida);
  const luzJet = tubo(cuJ, 7); raiz.add(luzJet);
  const envolver = (b, margen) => { const s = b.getSize(V3()).addScalar(2 * margen), c = b.getCenter(V3()); const m = sinToque(new THREE.Mesh(new THREE.BoxGeometry(s.x, s.y, s.z), rx(COLOR.ok, 0.28))); m.position.copy(c); raiz.add(m); return m; };
  raiz.updateMatrixWorld(true);
  const cajaDeObj = (o) => { const b = new THREE.Box3().setFromObject(o); return b.applyMatrix4(raiz.matrixWorld.clone().invert()); };
  const luzJetson = envolver(cajaDeObj(jeP), 12);
  const luzTarjetas = ySv.map((y0) => envolver(new THREE.Box3(V3(xR - 190, y0 + 10, zSa + 20), V3(xR - 30, y0 + 30 + GP.alto, zSa + 200)), 10));
  const luzDiscos = envolver(new THREE.Box3(V3(xR - 225, yS0 + 30, zSf), V3(xR + 225, yS0 + 130, zSf + 14)), 8);
  const luzNvr = envolver(new THREE.Box3(V3(xG - SW.ancho / 2, yN - 43, zN - SW.fondo / 2 - 20), V3(xG + SW.ancho / 2, yN + 43, zN + SW.fondo / 2 + 4)), 8);
  // la fila de cuadros frente al equipo: hasta 10 placas apiladas
  const FILA = 10;
  let est = null, vivasV = null, armadoV = null;
  const colorDe = (u) => (u > 1 ? COLOR.rojo : u > 0.8 ? COLOR.ambar : COLOR.verde);
  const oculto = new THREE.Matrix4().makeScale(0, 0, 0), q = new THREE.Quaternion(), w = V3(), uno = V3(1, 1, 1);
  const ejeK = [V3(1, 0.4, 0).normalize(), V3(0.3, 1, 0.5).normalize(), V3(0, 0.6, 1).normalize()];
  function mover(ahora) {
    moverCajas(ahora);
    if (!est) { placas.visible = rojas.visible = false; return; }
    const s = ahora / 1000;
    let n = 0, nr = 0;
    const poner = (p, mira) => { q.setFromRotationMatrix(new THREE.Matrix4().lookAt(p, mira, V3(0, 1, 0))); placas.setMatrixAt(n++, m4.compose(p, q, uno)); };
    const destino = est.destino === 'jetson' ? cuJ : cuS;
    // de cada cámara que prende al switch: una placa por cable, a su ritmo (hasta 40 cables con placa)
    const conPlaca = Math.min(est.prenden ?? nCam, nCam), cada = Math.max(1, Math.ceil(conPlaca / 40));
    for (let i = 0; i < conPlaca && n < PLACAS - 30; i += cada) { const u = (s * 0.18 + i * 0.137) % 1; const p = curvasCam[i].getPointAt(u); poner(p, curvasCam[i].getPointAt(Math.min(1, u + 0.01))); }
    if (est.destino) {
      // del switch al equipo: tantas como cámaras (hasta 14); si la red no alcanza, solo pasa la parte que cabe
      const enSubida = Math.min(14, Math.max(2, Math.round(conPlaca * 0.9)));
      const pasan = est.red > 1 ? Math.max(1, Math.round(enSubida / est.red)) : enSubida;
      for (let k = 0; k < pasan && n < PLACAS - FILA; k++) { const u = (s * (est.destino === 'jetson' ? 0.5 : 0.12) + k / pasan) % 1; poner(destino.getPointAt(u), destino.getPointAt(Math.min(1, u + 0.01))); }
    }
    // la fila frente al equipo: llena según la etapa más ocupada del equipo
    const uso = Math.max(est.dec, est.inf), alto = est.destino ? Math.min(FILA, Math.round(Math.min(uso, 1.25) * (FILA - 2))) : 0;
    const base = est.destino === 'jetson' ? V3(xJ - 70, yJ + 8, zJ + 40) : V3(xR - 110, yS1 + 18, zSa + 110);
    for (let k = 0; k < alto && n < PLACAS; k++) { w.copy(base).add(V3(0, k * 14, 0)); q.setFromAxisAngle(V3(1, 0, 0), -Math.PI / 2); placas.setMatrixAt(n++, m4.compose(w, q, uno)); }
    // los que se pierden: caen en rojo junto al switch (la red) o junto al equipo (decodificar o inferir)
    const caen = est.red > 1 ? 'switch' : est.destino && uso > 1 ? 'equipo' : null;
    if (caen) {
      const desde = caen === 'switch' ? V3(xG + 150, ySw - 40, zSw + SW.fondo / 2 + 80) : base.clone().add(V3(60, FILA * 14, 0));
      const piso = caen === 'switch' ? 0 : ySv[1] - 120;
      const cuantas = Math.min(24, Math.round(6 * Math.min(3, (caen === 'switch' ? est.red : uso) - 1 + 0.6)));
      for (let k = 0; k < cuantas; k++) {
        const f = (s * 0.7 + k / cuantas) % 1;
        w.copy(desde).add(V3(((k * 37) % 90) - 45, -f * f * (desde.y - piso), ((k * 53) % 80) - 40 + f * 60));
        q.setFromAxisAngle(ejeK[k % 3], f * 5 + k); rojas.setMatrixAt(nr++, m4.compose(w, q, uno));
      }
    }
    for (let k = n; k < placas.count; k++) placas.setMatrixAt(k, oculto);
    placas.count = n; rojas.count = nr;
    placas.instanceMatrix.needsUpdate = true; rojas.instanceMatrix.needsUpdate = true;
    placas.visible = n > 0; rojas.visible = nr > 0;
  }
  // cómo se ve el equipo: cuántas cámaras (y switches), cuántas tarjetas y servidores, y si está el NVR
  function acomodar(L) {
    ponerCamaras(L.camaras);
    tarjetas.forEach((g, i) => { g.visible = i < L.gpus; });
    ponerSegundo(L.gpus > 4);
    nvrP.visible = L.nvr;
    if (cables.nvr_red) cables.nvr_red.grupo.visible = L.nvr;
  }
  const L0 = { camaras: CA.cada_max, gpus: 4, nvr: true };
  // las luces y los cuadros (s: lo de abajo), sin mover cómo está armado
  function luces(s) {
    est = s ? { camaras: 8, destino: 'jetson', gpus: 1, red: 0, dec: 0, inf: 0, disco: 0, graba: 'servidor', etiquetas: [], prenden: null, ...s } : null;
    const encender = (m, on, u, op) => { m.visible = !!(est && on); if (m.visible) { m.material.color.setHex(colorDe(u)); m.material.opacity = op; } };
    const jet = est && est.destino === 'jetson', srv = est && est.destino === 'servidor', nvr = est && est.graba === 'nvr';
    encender(luzSubida, srv, est ? est.red : 0, 0.75);
    encender(luzJet, jet, est ? est.red : 0, 0.75);
    encender(luzJetson, jet, est ? Math.max(est.dec, est.inf) : 0, 0.3);
    luzTarjetas.forEach((m, k) => encender(m, srv && (k === 0 || est.gpus > 4), est ? Math.max(est.dec, est.inf) : 0, 0.3));
    encender(luzDiscos, srv && !nvr, est ? est.disco : 0, 0.3);
    encender(luzNvr, nvr, est ? est.disco : 0, 0.3);
    luzCamaras(est ? (est.prenden ?? nCam) : null);
    // las etiquetas: en el equipo, en la subida, en los discos (o el NVR), en las cámaras (el PoE)
    const lugar = { equipo: jet ? jetsonMira.clone().add(V3(0, 120, 0)) : servidorMira.clone().add(V3(0, 160, 0)), red: jet ? V3(xG + 150, yG1 + 140, zSw) : cuS.getPointAt(0.45).add(V3(0, 80, 0)),
      disco: nvr ? nvrMira.clone().add(V3(0, -140, 160)) : jet ? V3(xG, yG0 - 80, zG + 200) : V3(xR, yS0 - 60, zSf + 60), poe: V3((xV0 + xV1) / 2, VG.y + 320, zV) };
    vivasV && vivasV(est ? est.etiquetas.filter((e) => lugar[e.donde]).map((e) => ({ p: lugar[e.donde], texto: e.texto, clase: e.clase || '' })) : []);
    mover(performance.now());
    if (marcar) marcar();
  }
  // s: { camaras, prenden, destino: 'jetson'|'servidor', gpus, graba: 'servidor'|'nvr', red, dec, inf, disco (usos: 1 = lleno), etiquetas: [{ donde, texto, clase }] } o null
  // (el último estado que pidió el panel: al salir de «Ármala» la escena vuelve a él, no al de siempre)
  let ultimoV = null;
  function vision(s) {
    ultimoV = s;
    acomodar(s ? { camaras: s.camaras, gpus: s.destino === 'servidor' ? s.gpus : 0, nvr: s.graba === 'nvr' } : L0);
    luces(s);
  }

  // ================================================================= «Ármala»: 16 cámaras, un switch, el NVR, la Jetson y un 4U con una T4
  const OBJ = { banda: bandaP, viga: vigaP, gabinete: gabP, rack: rkP, camaras: camP, switch: swP, nvr: nvrP, jetson: jeP, servidor: svP, gpus: gpP, discos: diP };
  const armado = {
    obj: OBJ,
    siempre: ['banda', 'viga', 'gabinete', 'rack'],
    gira: {},
    atras: ['servidor', 'gpus', 'discos', 'subida'],
    dirFrente: V3(0.35, 0.45, 1), dirAtras: V3(0.6, 0.6, 1),
    dirDe: (id) => ({ camaras: V3(0.2, 0.3, 1), poe: V3(0.4, 0.5, 1), gpus: V3(0.2, 1.1, 0.75) })[id] || null,
    metas: (P) => { K.meta(tarjetas[0]).set(0, P.gpus === 'medio' ? 9 : 0, 0); },
    visibles: (v, P) => {
      armadoV = v;
      acomodar({ camaras: CA.cada_max, gpus: P.gpus && P.gpus !== 'no' ? 1 : (v.actual && v.actual.id === 'gpus' ? 1 : 0), nvr: true });
      nvrP.visible = P.nvr === 'ok' || (v.actual && v.actual.id === 'nvr');
      cables.nvr_red.grupo.visible = v.cables.nvr_red === 'si';
      luces(null);
    },
    soltar: () => { armadoV = null; vision(ultimoV); },
    // al arrancarla: qué cámaras prenden (el PoE) y, si hay a dónde, los cuadros corriendo
    alEncender: (e) => { luces(e && e.giran && e.giran.camaras ? e.giran : null); },          // (giran: lo que armado.js, encenderVision, pone en cada fase)
    estado: () => ({ camaras: cuerpoM.count, luces: luzCamM.visible ? Array.from({ length: nCam }, (_, i) => { const c = new THREE.Color(); luzCamM.getColorAt(i, c); return c.getHex() === colorV.getHex() ? 1 : 0; }).reduce((a, b) => a + b, 0) : null,
      tarjetas: tarjetas.filter((g) => g.visible).length, tarjeta0_y: K.meta(tarjetas[0]).y, nvr: nvrP.visible, nvr_red: cables.nvr_red.grupo.visible, placas: placas.visible ? placas.count : 0 }),
  };

  // ---------------------------------------------------------------- las vistas (en mm)
  return {
    vistas: {
      planta: { caja: [V3(PI.x0 + 200, 0, PI.z0), V3(PI.x1 - 200, VG.y + 200, PI.z1 - 600)], dir: V3(0.35, 0.65, 1) },
      camaras: { caja: [V3(xV0, BA.alto, zV - 200), V3(xV1, VG.y + VG.alto + 40, zV + 400)], dir: V3(0.15, 0.25, 1) },
      borde: { caja: [V3(xG - GA.ancho / 2 - 60, yG0 - 40, PI.z0), V3(xG + GA.ancho / 2 + 60, yG1 + 120, zG + GA.fondo / 2 + 60)], dir: V3(0.15, 0.2, 1) },
      cuarto: { caja: [V3(MU.x, 0, zRa - 200), V3(xR + RK.ancho / 2 + 100, M.charola.y + 100, zRf + 300)], dir: V3(0.55, 0.55, 1) },
      servidor: { caja: [V3(xR - SV.ancho / 2 - 20, yS0 - 20, zSa - 20), V3(xR + SV.ancho / 2 + 20, yS1 + 140, zSf + 30)], dir: V3(0.2, 1.1, 0.75) },
    },
    vistaInicial: 'planta',
    vistaEncender: 'planta',
    caja: ['banda', 'viga', 'gabinete', 'rack'],
    encuadre: ['camaras', 'switch', 'jetson', 'servidor', 'gpus', 'discos'],
    dirDespiece: V3(0.35, 0.65, 1),
    alGirar: (ahora) => { mover(ahora); },
    armado,
    api: ({ marcarSucio, vivas }) => {
      marcar = marcarSucio; vivasV = vivas;
      return {
        vision: (s) => vision(s),
        // para las pruebas: lo que hay en la escena de «Hazla trabajar»
        estadoVision: () => ({ camaras: cuerpoM.count, filas: 1 + vigas.filter((g) => g.visible).length, switches: 1 + switches.filter((g) => g.visible).length, tarjetas: tarjetas.filter((g) => g.visible).length, segundo: segundos[0].visible,
          nvr: nvrP.visible, luces_rojas: luzCamM.visible ? nCam - (est && est.prenden !== null ? est.prenden : nCam) : 0,
          placas: placas.visible ? placas.count : 0, rojas: rojas.visible ? rojas.count : 0, subida: luzSubida.visible ? luzSubida.material.color.getHex() : null, jetson: luzJetson.visible ? luzJetson.material.color.getHex() : null,
          discos: luzDiscos.visible ? luzDiscos.material.color.getHex() : luzNvr.visible ? luzNvr.material.color.getHex() : null, tubos: curvasCam.length }),
      };
    },
  };
}

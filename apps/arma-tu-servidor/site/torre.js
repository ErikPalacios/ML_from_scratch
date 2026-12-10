// La escena 3D de «La torre de dos GPUs»: una workstation de IA real, pieza por pieza y cable por cable. El motor
// (luz, materiales, cables hilo por hilo, despiece, elegir, vistas, mouse, «Ármala») vive en motor3d.js; aquí solo se
// construyen las piezas de la torre. No inventa medidas: todas salen de content/equipos/torre.json
// (D.equipo.medidas, en milímetros, cada una con su fuente en la ficha). Lo que dibuja:
//   - el gabinete con sus tapas, la bandeja de la tarjeta madre con sus ojales, la cubierta de la fuente, los
//     ventiladores y las 9 ranuras de expansión;
//   - la tarjeta madre con el socket, los 8 zócalos de RAM, las 7 ranuras PCIe, los M.2, el chip de administración
//     (BMC) y cada conector en su lugar; el CPU con su disipador, la RAM, los discos, las dos GPUs y la fuente;
//   - cada cable hilo por hilo, del enchufe de la fuente al conector de la pieza, por detrás de la bandeja como en una
//     torre armada de verdad. Al elegir un cable, sus hilos toman el color de su función (12 V, tierra, sentido…).
import { crearEquipo3D } from './motor3d.js';
import { tarjetaWRX90 } from './wrx90.js';

export function crear(contenedor, D, opciones) { return crearEquipo3D(contenedor, D, opciones, construir); }
export const crearTorre = crear;

export function construir(K) {
  const { THREE, V3, MT, std, raiz, M, PINES, caja, cil, copias, placa, ventilador, conector, pieza, piezas, piezaDe, haz, cordon, CONN } = K;
  const marcarTocable = () => {};          // el motor vuelve tocable todo lo que se ve
  // ================================================================= el gabinete
  const G = M.gabinete;            // largo (x: frente → atrás), alto (y), ancho (z)
  const X0 = -G.largo / 2, X1 = G.largo / 2, Z0 = -G.ancho / 2, Z1 = G.ancho / 2, Y0 = 0, Y1 = G.alto;
  const PARED = 1.2;
  const gab = pieza('gabinete', { dist: 0 });
  // patas y piso
  for (const x of [X0 + 40, X1 - 40]) for (const z of [Z0 + 25, Z1 - 25]) caja(50, G.patas, 30, MT.goma, x, -G.patas / 2, z, gab);
  caja(G.largo, PARED, G.ancho, MT.chapa, 0, Y0, 0, gab);
  // el filtro del piso (bajo la fuente)
  caja(G.largo * 0.55, 0.6, G.ancho * 0.7, MT.filtro, X1 - G.largo * 0.3, Y0 - 0.8, 0, gab);
  // la tapa de arriba, con su malla
  caja(G.largo, PARED, G.ancho, MT.chapa, 0, Y1, 0, gab);
  caja(G.largo * 0.8, 0.6, G.ancho * 0.75, MT.malla, 0, Y1 + 0.9, 0, gab);
  // el frente: la puerta y el panel con sus botones y puertos (arriba, en la orilla)
  const frente = new THREE.Group(); gab.add(frente);
  caja(PARED * 3, G.alto - 8, G.ancho, MT.chapa, X0 - 6, G.alto / 2, 0, frente);
  caja(PARED, G.alto - 30, G.ancho - 30, MT.filtro, X0 + 2, G.alto / 2 - 5, 0, frente);
  // las orillas (el esqueleto)
  for (const [y, z] of [[Y0, Z0], [Y0, Z1], [Y1, Z0], [Y1, Z1]]) caja(G.largo, 8, 8, MT.chapa, 0, y + (y === Y0 ? 4 : -4), z + (z === Z0 ? 4 : -4), gab);
  for (const [x, z] of [[X0, Z0], [X0, Z1], [X1, Z0], [X1, Z1]]) caja(8, G.alto, 8, MT.chapa, x + (x === X0 ? 4 : -4), G.alto / 2, z + (z === Z0 ? 4 : -4), gab);

  // las tapas laterales: la izquierda (de vidrio, la que se quita para ver) y la derecha (de acero, detrás de la bandeja)
  const tapaIzq = new THREE.Mesh(new THREE.BoxGeometry(G.largo - 6, G.alto - 6, 4), MT.vidrio);
  tapaIzq.position.set(0, G.alto / 2, Z1 + 2); gab.add(tapaIzq);
  const tapaDer = new THREE.Mesh(new THREE.BoxGeometry(G.largo - 6, G.alto - 6, 1.2), MT.chapa);
  tapaDer.position.set(0, G.alto / 2, Z0 - 0.6); gab.add(tapaDer);

  // ================================================================= la bandeja de la tarjeta madre, con sus ojales
  const MB = M.madre;
  const zT = Z0 + G.bandeja;                       // la bandeja (detrás de ella van los cables)
  const zB = zT + MB.poste;                        // la tarjeta madre, sobre sus postes
  const zS = zB + 1.6;                             // la cara de arriba de la tarjeta
  const xR = X1 - MB.desde_atras, yT = Y1 - MB.desde_arriba;
  const B = (u, v, h = 0) => V3(xR - u, yT - v, zS + h);
  const YC = G.cubierta;                           // la altura de la cubierta de la fuente
  const xOjal = xR - MB.fondo - 26;                // la columna de ojales, delante de la orilla de la tarjeta
  const OJALES = [[xOjal, yT - 120, 22, 64], [xOjal, yT - 200, 22, 64], [xOjal, yT - 270, 22, 50], [xR - 92, yT + 19, 120, 16], [xR - 300, YC + 48, 60, 18], [xR - 30, YC + 48, 60, 18]];
  {
    const w = X1 - (X0 + 40), h = Y1 - YC - 4, cx = (X1 + X0 + 40) / 2, cy = (Y1 + YC) / 2;
    const sk = B(MB.socket.u, MB.socket.v);
    const huecos = [[sk.x - cx, sk.y - cy, 150, 130, 10], ...OJALES.map(([x, y, a, b]) => [x - cx, y - cy, a, b, 8])];
    const bandeja = placa(w, h, 1.2, huecos, MT.chapaIn);
    bandeja.position.set(cx, cy, zT); gab.add(bandeja);
    // las gomas de los ojales (un marco negro alrededor de cada uno)
    for (const [x, y, a, b] of OJALES) for (const [dx, dy, ww, hh] of [[0, b / 2, a, 2.5], [0, -b / 2, a, 2.5], [a / 2, 0, 2.5, b], [-a / 2, 0, 2.5, b]]) caja(ww, hh, 3, MT.goma, x + dx, y + dy, zT + 0.6, gab);
  }
  // la cubierta de la fuente (con sus recortes para los cables) y las 9 ranuras de expansión de atrás
  {
    const largo = X1 - X0 - 30, cx = (X1 + X0 + 30) / 2;
    const tapa = placa(largo, G.ancho - 2, 1.2, [[xR - 300 - cx, -20, 70, 60, 8], [20 - cx + 10, 10, 80, 70, 8]], MT.chapa);
    tapa.rotation.x = -Math.PI / 2; tapa.position.set(cx, YC, 0); gab.add(tapa);
    caja(largo, YC, 1.2, MT.chapa, cx, YC / 2, Z1 - 12, gab);
  }
  const PASO = MB.pcie.paso;
  const ySlot = (k) => yT - MB.pcie.v1 - (k - 1) * PASO;          // la altura de la ranura k de la tarjeta
  for (let k = 1; k <= G.ranuras; k++) {
    const y = ySlot(k) - 8;
    if (!M.gpu.ranuras.some((s) => k === s || k === s + 1)) caja(1.2, PASO - 0.8, 118, MT.rejillaNegra, X1 - 2, y, zS + 61, gab);   // tapa ciega (perforada)
  }
  // la trasera: una lámina con sus recortes (el ventilador, el panel de puertos, las 9 ranuras y la fuente), entre las
  // orillas del esqueleto. Los recortes no se enciman: el del ventilador empieza junto al del panel de puertos y el de
  // las ranuras, debajo de él.
  {
    const yc = G.alto / 2, VA = M.ventilador;
    const hueco = (y0, y1, z0, z1, r = 4) => [-((z0 + z1) / 2), (y0 + y1) / 2 - yc, z1 - z0, y1 - y0, r];
    const yIo0 = yT - 171, yIo1 = yT - 13;                                   // el panel de puertos (I/O)
    const ySl1 = Math.min(ySlot(1) - 8 + PASO / 2, yIo0 - 6), ySl0 = ySlot(G.ranuras) - 8 - PASO / 2;
    const tras = placa(G.ancho - 16, G.alto - 16, 1.2, [
      hueco(yIo0, yIo1, zS - 1, zS + 45, 2),
      hueco(VA.atras_y - 60, VA.atras_y + 60, zS + 50, Math.min(Z1 - 14, zS + 75 + 64), 14),
      hueco(ySl0, ySl1, zS + 1, zS + 121, 2),
      hueco(12, 8 + M.fuente.alto, -M.fuente.ancho / 2 + 3, M.fuente.ancho / 2 - 3, 3),           // la fuente (de 10 mm a 10 + su alto)
    ], MT.chapa);
    tras.rotation.y = Math.PI / 2; tras.position.set(X1 - 0.6, yc, 0); gab.add(tras);
  }

  // ================================================================= el panel de arriba (botones y puertos)
  const panel = pieza('panel', { sale: [0, 1, 0], dist: 60, padre: gab });
  {
    const y = Y1 + PARED / 2 + 0.2, x0 = X0 + 34;
    cil(7, 3, MT.plata, x0, y, 0, panel, { seg: 28 });                       // encendido
    cil(1.2, 3.2, MT.ledAzul, x0, y + 0.3, 0, panel, { seg: 12 });
    cil(3.5, 3, MT.plastico, x0, y, 26, panel);                              // reinicio
    for (const [k, z] of [[0, -22], [1, -36], [2, -50], [3, -64]]) caja(14, 2, 6.5, k < 2 ? MT.usb3 : MT.negro, x0 + 2, y, z, panel);
    caja(9, 2, 4, MT.negro, x0 + 2, y, 46, panel);                           // USB-C
    for (const z of [62, 74]) cil(2.8, 2, MT.negro, x0, y, z, panel);
  }

  // ================================================================= la fuente
  const F = M.fuente;
  const fuente = pieza('fuente', { sale: [1, 0, 0], dist: 260, padre: raiz });
  const xF0 = X1 - 8 - F.largo, xF1 = X1 - 8, yF = 10 + F.alto / 2;
  caja(F.largo, F.alto, F.ancho, MT.negro, (xF0 + xF1) / 2, yF, 0, fuente);
  { // la rejilla del ventilador de abajo (toma aire por el filtro del piso)
    const v = ventilador(135, 14, { marco: MT.noctuaMarco, aspa: MT.noctua, rpm: 500 });
    v.rotation.x = Math.PI / 2; v.position.set((xF0 + xF1) / 2, 10 - 0.5, 0); fuente.add(v);
  }
  // los enchufes de los cables modulares (miran al frente) y, atrás, la entrada C19 con su interruptor
  const ENCHUFES = {
    atx24: { y: 66, z: -42, cols: 12, filas: 2, paso: 4.2 },
    eps1: { y: 30, z: -50, cols: 4, filas: 2, paso: 4.2 }, eps2: { y: 30, z: -28, cols: 4, filas: 2, paso: 4.2 },
    pcie8a: { y: 30, z: -6, cols: 4, filas: 2, paso: 4.2 }, pcie8b: { y: 30, z: 16, cols: 4, filas: 2, paso: 4.2 },
    gpu1_12v: { y: 66, z: 8, cols: 6, filas: 2, paso: 3 }, gpu2_12v: { y: 66, z: 36, cols: 6, filas: 2, paso: 3 },
  };
  for (const e of Object.values(ENCHUFES)) {
    const c = conector(e.filas, e.cols, e.paso, { alto: 8, mat: MT.plastico, seguro: false });
    c.rotation.y = -Math.PI / 2; c.position.set(xF0 - 0.2, e.y, e.z); fuente.add(c);
  }
  caja(1, 30, 40, MT.negro, xF1 + 4.6, yF + 10, 40, fuente);                                     // la entrada C19
  caja(2, 14, 20, MT.hueco, xF1 + 5.4, yF + 10, 40, fuente);
  caja(3, 12, 8, MT.plastico, xF1 + 5.4, yF + 10, 8, fuente);                                     // el interruptor
  marcarTocable(fuente);

  // ================================================================= los ventiladores del gabinete
  const VT = M.ventilador;
  const vents = pieza('ventiladores', { dist: 0 });
  const ventFrente = VT.frente_y.map((y) => {
    const s = new THREE.Group(); s.userData.sale = V3(-1, 0, 0).multiplyScalar(110);
    const v = ventilador(VT.lado, VT.grueso, { rpm: 700 }); v.rotation.y = -Math.PI / 2; s.add(v);
    s.position.set(X0 + 22, y, 0); vents.add(s); return s;
  });
  const ventAtras = (() => {
    const s = new THREE.Group(); s.userData.sale = V3(1, 0, 0).multiplyScalar(110);
    const v = ventilador(VT.lado, VT.grueso, { rpm: 700 }); v.rotation.y = -Math.PI / 2; s.add(v);
    s.position.set(X1 - 16, VT.atras_y, zS + 75); vents.add(s); return s;
  })();
  marcarTocable(vents);

  // ================================================================= la tarjeta madre, el CPU, la RAM, el disco y las GPUs (wrx90.js)
  const T = tarjetaWRX90(K, { xR, yT, zT, xAtras: X1 - 10 });
  const { madre, pSk, pasta, tapaM2, LUZ, dimms, gpus } = T;

  // ================================================================= el disipador del CPU (NH-U14S TR5-SP6)
  const DS = M.disipador, GP = M.gpu;
  const disipador = pieza('disipador', { sale: [0, 0, 1], dist: 300, padre: madre });
  {
    const z0 = zS + 11.2;
    caja(DS.base_h, DS.base_w, 6, MT.cobre, pSk.x, pSk.y, z0 + 3, disipador);       // la base de cobre (56 × 70 mm)
    caja(DS.base_h + 10, DS.base_w + 30, 3, MT.plata, pSk.x, pSk.y, z0 + 7.5, disipador);
    // 6 tubos de calor que suben de la base a las aletas
    for (let k = 0; k < 6; k++) cil(3, DS.alto - 12, MT.cobre, pSk.x + (k % 2 ? 9 : -9), pSk.y - 25 + k * 10, z0 + (DS.alto - 12) / 2, disipador, { eje: 'z', seg: 10 });
    // la torre de aletas: placas paralelas a la tarjeta, por donde pasa el aire de frente a atrás
    const zF0 = z0 + 32, zF1 = zS + DS.alto;
    copias(DS.fondo, DS.ancho, 0.5, MT.alu, Array.from({ length: Math.floor((zF1 - zF0) / 2.2) }, (_, i) => [pSk.x, pSk.y, zF0 + i * 2.2]), disipador);
    caja(DS.fondo, DS.ancho, 1.2, MT.plata, pSk.x, pSk.y, zF1, disipador);
    // los dos NF-A15: uno empuja aire por el frente de las aletas y el otro lo saca por atrás
    for (const s of [-1, 1]) {
      const v = ventilador(DS.ventilador, DS.ventilador_grueso, { marco: MT.noctuaMarco, aspa: MT.noctua, rpm: 800 });
      v.rotation.y = Math.PI / 2;
      v.position.set(pSk.x + s * (DS.fondo / 2 + DS.ventilador_grueso / 2 + 1), pSk.y, zS + DS.alto - DS.ventilador / 2 + 4); disipador.add(v);
    }
  }

  // ================================================================= el contacto de la pared (127 V) y el cable de red
  const contacto = pieza('contacto', { dist: 0 });
  { const x = X1 + 300; caja(2, 300, 360, MT.chapaIn, x + 6, 150, 0, contacto).material = std(0x8a8f98, 0.9, 0.0, { transparent: true, opacity: 0.25 });
    caja(4, 120, 72, MT.blanco, x, 300, 0, contacto);
    for (const y of [272, 328]) { caja(1, 9, 2.2, MT.hueco, x - 2.2, y + 4, -6, contacto); caja(1, 11, 2.2, MT.hueco, x - 2.2, y + 4, 6, contacto); cil(2.6, 1, MT.hueco, x - 2.2, y - 9, 0, contacto, { eje: 'x' }); } }
  marcarTocable(contacto);

  // ================================================================= los cables, hilo por hilo
  // Cada cable: una curva del conector de la pieza al enchufe de la fuente (u otra punta), y sus hilos en la misma
  // rejilla que los pines del conector, llevados a lo largo de la curva sin torcerse (transporte paralelo).
  const zDet = Z0 + 14;              // detrás de la bandeja
  const enchufe = (id) => { const e = ENCHUFES[id]; return V3(xF0 - 8, e.y, e.z); };
  const sube = (c, h = 24) => c.p.clone().addScaledVector(c.n, h);
  // de un conector de la tarjeta a la fuente: sube, va al ojal, cruza la bandeja, baja por detrás y entra en la fuente
  function aLaFuente(id, conn, ojal, { porArriba = false } = {}) {
    const c = CONN[conn], e = enchufe(id), E = ENCHUFES[id];
    const pts = [c.p.clone(), sube(c, 18), sube(c, 26).setX(porArriba ? c.p.x : (c.p.x + ojal[0]) / 2).setY(porArriba ? (c.p.y + ojal[1]) / 2 : c.p.y)];
    pts.push(V3(ojal[0], ojal[1], zS + 14), V3(ojal[0], ojal[1], zT - 10));
    if (porArriba) pts.push(V3(ojal[0] + 40, ojal[1] - 60, zDet), V3(xF0 + 60, YC + 60, zDet));
    else pts.push(V3(ojal[0], (ojal[1] + YC) / 2, zDet + 2));
    pts.push(V3(porArriba ? xF0 - 20 : ojal[0] + 10, YC - 30, zDet + 6), V3(xF0 - 45, E.y + 4, E.z - 6), V3(xF0 - 22, E.y, E.z), e);
    haz(id, pts, { n0: c.n, ca: c.ca, fa: c.fa, cols: c.cols, filas: c.filas, paso: c.paso, pines: PINES[id].pines, r: c.paso > 4 ? 1.25 : 1.15, fin: true });
  }
  aLaFuente('atx24', 'atx24', [xOjal, yT - 120]);
  aLaFuente('pcie8a', 'pcie8a', [xOjal, yT - 200]);
  aLaFuente('pcie8b', 'pcie8b', [xOjal, yT - 200 - 12]);
  aLaFuente('eps1', 'eps1', [xR - 92 - 22, yT + 19], { porArriba: true });
  aLaFuente('eps2', 'eps2', [xR - 92 + 22, yT + 19], { porArriba: true });
  // de la punta de cada GPU baja a la cubierta, pasa por su recorte y entra en la fuente
  gpus.forEach((g, i) => {
    const id = `gpu${i + 1}_12v`, c = CONN[id], e = enchufe(id), E = ENCHUFES[id];
    const xc = 10 + 30 * i;
    haz(id, [c.p.clone(), sube(c, 16), sube(c, 34).setY(c.p.y - 6), V3(xc - 10, (c.p.y + YC) / 2, c.p.z - 20 - i * 8), V3(xc, YC + 10, 10 + i * 14), V3(xc + 10, YC - 30, 14 + i * 12), V3(xF0 - 45, E.y + 6, E.z), V3(xF0 - 22, E.y, E.z), e],
      { n0: c.n, ca: c.ca, fa: c.fa, cols: 6, filas: 2, paso: 3, pines: PINES[id].pines, r: 1.25, fin: true });
  });
  // los ventiladores a sus conectores de la tarjeta (4 hilos: tierra, 12 V, vueltas y PWM)
  {
    const c = CONN.cpu_fan, pf = V3(pSk.x - DS.fondo / 2 - DS.ventilador_grueso, pSk.y + DS.ventilador / 2 - 12, zS + DS.alto - 20);
    haz('cpu_fan', [c.p.clone(), sube(c, 12), V3(c.p.x, c.p.y - 4, zS + 60), V3(pf.x + 10, yT - 2, zS + 100), pf], { n0: c.n, ca: c.ca, fa: c.fa, cols: 4, filas: 1, paso: 2.54, pines: PINES.cpu_fan.pines, r: 0.6 });
    ventFrente.forEach((s, i) => {
      const k = CONN[`cha_fan${i}`], p = s.position.clone().add(V3(10, -VT.lado / 2 + 10, -40));
      haz('cha_fan', [k.p.clone(), sube(k, 12), V3(k.p.x - 30, k.p.y, zS + 20), V3(p.x + 40, p.y + 10, zS + 10), p], { n0: k.n, ca: k.ca, fa: k.fa, cols: 4, filas: 1, paso: 2.54, pines: PINES.cha_fan.pines, r: 0.6 });
    });
    const k = CONN.cha_fan2, p = ventAtras.position.clone().add(V3(-12, VT.lado / 2 - 14, -VT.lado / 2 + 14));
    haz('cha_fan', [k.p.clone(), sube(k, 12), V3(k.p.x, k.p.y + 6, zS + 30), p], { n0: k.n, ca: k.ca, fa: k.fa, cols: 4, filas: 1, paso: 2.54, pines: PINES.cha_fan.pines, r: 0.6 });
  }
  // del panel de arriba: bajan por el frente, por detrás de la bandeja, y salen por los ojales de abajo
  {
    const xP = X0 + 34, yP = Y1 - 4, abajo = YC + 48;
    const panelA = (id, conn, ojalX, { r = 0.55, filas, cols, paso, pines } = {}) => {
      const c = CONN[conn];
      const pts = [c.p.clone(), sube(c, 14), V3(c.p.x, abajo + 6, zS + 18), V3(ojalX, abajo, zS + 10), V3(ojalX, abajo, zT - 10), V3(xOjal - 20, abajo + 60, zDet + 4), V3(xOjal - 30, Y1 - 60, zDet + 4), V3(xP + 30, Y1 - 30, zDet + 10), V3(xP + 6, yP - 16, -30), V3(xP + 4, yP - 6, -20)];
      if (pines) haz(id, pts, { n0: c.n, ca: c.ca, fa: c.fa, cols, filas, paso, pines, r });
      else cordon(id, pts, r, MT.negro);
    };
    panelA('f_panel', 'f_panel', xR - 300, { filas: 2, cols: 4, paso: 2.54, pines: PINES.f_panel.pines });
    panelA('audio', 'audio', xR - 30, { r: 2.4 });
    const usb = (id, conn, filas, cols, paso, r) => {
      const c = CONN[conn];
      const pts = [c.p.clone(), sube(c, 12), V3(c.p.x - 10, c.p.y, zS + 22), V3(xOjal, yT - 270, zS + 12), V3(xOjal, yT - 270, zT - 10), V3(xOjal - 30, Y1 - 60, zDet + 6), V3(xP + 30, Y1 - 30, zDet + 10), V3(xP + 6, yP - 16, -40), V3(xP + 4, yP - 6, -32)];
      if (filas) haz(id, pts, { n0: c.n, ca: c.ca, fa: c.fa, cols, filas, paso, pines: PINES[id].pines, r });
      else cordon(id, pts, r, MT.negro);
    };
    usb('usb3', 'usb3', 2, 10, 2.0, 0.55);
    usb('usbc', 'usbc', 0, 0, 0, 2.6);
  }
  // el cable de corriente (C19 a la clavija de pared) y los de red, por atrás
  {
    const xI = xF1 + 6, yI = yF + 10;
    cordon('corriente', [V3(xI, yI, 40), V3(xI + 30, yI, 40), V3(xI + 70, -6, 30), V3(X1 + 220, -6, 0), V3(X1 + 262, 120, 0), V3(X1 + 278, 262, 0), V3(X1 + 296, 268, 0)], 4.5, MT.negro);
    const red = (id, v, z, color) => cordon(id, [V3(xR + 14, yT - v, zS + 12), V3(xR + 40, yT - v, zS + 12), V3(X1 + 90, yT - v - 60, z), V3(X1 + 130, 40, z), V3(X1 + 160, -6, z), V3(X1 + 250, -6, z - 30)], 2.6, std(color, 0.6, 0.05));
    red('red10g', 100, -40, 0x3a6fd8);
    red('red_bmc', 136, -62, 0xd8a13a);
  }

  // ================================================================= «Ármala»: lo propio de la torre
  // La tarjeta madre se arma fuera del gabinete (frente a la tapa abierta) y luego entra a sus postes; el disco se
  // pone con el disipador grande levantado; con 4 módulos solo se ven 4; las luces de 8 pines se prenden si faltan.
  const esPasta = (o) => { while (o) { if (o.userData.pasta) return true; o = o.parent; } return false; };
  const OBJ = { cpu: piezas.cpu, pasta, disipador: piezas.disipador, ram: piezas.ram, disco: piezas.disco, madre: piezas.madre, fuente: piezas.fuente, gpu1: piezas.gpu1, gpu2: piezas.gpu2 };
  const FUERA_MADRE = V3(-560, -170, 250);      // sobre «la mesa»: delante y a un lado del gabinete
  const DIMM_4 = { '4bien': [0, 1, 4, 5], '4mal': [0, 1, 2, 3] };     // letras aproximadas: A1–D1 arriba, E1–H1 abajo
  const armado = {
    obj: OBJ,
    siempre: ['madre'],
    gira: { fuente: 'fuente', ventiladores: 'cha', disipador: 'cpu', gpu1: 'gpu1', gpu2: 'gpu2', madre: 'chipset' },
    atras: ['fuente', 'corriente', 'red10g', 'red_bmc'],
    puntaFinal: ['corriente'],
    qcode: B(300, 8, 3),
    esDe: (id, m) => (id === 'pasta' ? esPasta(m) : piezaDe(m) === id && !esPasta(m)),
    dist: (id) => (id === 'disipador' ? 220 : id === 'fuente' ? 260 : 150),
    metas: (P, idAct) => {
      if (P.madre !== 'ok') K.meta(piezas.madre).copy(FUERA_MADRE);
      if (idAct === 'disco') K.meta(tapaM2).copy(tapaM2.userData.sale);
    },
    visibles: (v, P, idAct) => {
      pasta.visible = idAct === 'pasta' || (P.pasta && P.pasta !== 'no' && P.disipador === 'no');
      const solo = DIMM_4[P.ram];
      dimms.forEach((d, k) => { d.visible = !solo || solo.includes(k); });
      const conCorriente = v.cables.corriente === 'si';
      LUZ.pcie8.visible = conCorriente && v.cables.pcie8a !== 'si';
      LUZ.eps.visible = conCorriente && (v.cables.eps1 !== 'si' || v.cables.eps2 !== 'si');
    },
    soltar: () => { pasta.visible = false; for (const d of dimms) d.visible = true; for (const l of Object.values(LUZ)) l.visible = false; },
    // mientras la tarjeta está afuera, se ve completa (con lo que ya tiene puesto)
    verTambien: (P) => { if (P.madre === 'ok') return null; const bm = new THREE.Box3(); piezas.madre.traverse((m) => { if (m.isMesh && piezaDe(m) === 'madre') bm.expandByObject(m); }); return bm; },
    estado: () => ({ dimms: dimms.filter((d) => d.visible).length, luces: { pcie8: LUZ.pcie8.visible, eps: LUZ.eps.visible } }),
  };

  // ---------------------------------------------------------------- las vistas (en mm) y lo que el motor necesita saber
  return {
    vistas: {
      abierta: { caja: [V3(xR - MB.fondo - 40, 0, Z0), V3(X1 + 10, Y1, Z1)], dir: V3(0.42, 0.22, 1) },
      frente: { caja: [V3(X0 - 10, -10, Z0), V3(X1, Y1 + 10, Z1)], dir: V3(-1, 0.32, 0.5) },
      atras: { caja: [V3(X1 - 160, -10, Z0), V3(X1 + 310, Y1, Z1)], dir: V3(1, 0.22, 0.6) },
      madre: { caja: [V3(xR - 300, yT - 180, zS), V3(xR + 10, yT + 20, zS + 170)], dir: V3(0.15, 0.25, 1) },
      gpus: { caja: [V3(X1 - 300, ySlot(GP.ranuras[1]) - 45, zS), V3(X1 + 5, ySlot(GP.ranuras[0]) + 10, zS + 115)], dir: V3(-0.32, 0.28, 1) },
      bandeja: { caja: [V3(X0, YC, Z0), V3(X1, Y1, Z1)], dir: V3(0.35, 0.22, -1) },
    },
    vistaInicial: 'abierta',
    tapas: [tapaIzq, tapaDer],
    vidrios: [tapaIzq],
    caja: ['gabinete', 'panel'],
    encuadre: ['gabinete', 'madre', 'fuente', 'ventiladores'],
    armado,
  };
}

// La escena 3D de «El servidor de rack»: las mismas piezas de la torre (la tarjeta WRX90E con su CPU, su RAM, su disco y
// las dos GPUs, de wrx90.js) acostadas en un chasis de 4U, sobre sus rieles, en un rack de 19 pulgadas con dos PDU.
// El motor (luz, materiales, cables hilo por hilo, despiece, elegir, vistas, mouse) vive en motor3d.js. No inventa
// medidas: todas salen de content/equipos/rack.json (D.equipo.medidas, en milímetros); lo aproximado lo dice su nota.
// Coordenadas: x crece del frente hacia atrás, y hacia arriba (el piso del rack en 0) y z a lo ancho.
// Lo que dibuja:
//   - el rack: cuatro postes con sus agujeros cuadrados (tres por U), el switch arriba y las dos PDU atrás, cada una con
//     su cable a su propio circuito (A y B);
//   - los rieles: el de afuera en los postes y el de adentro en el chasis, que sale con el servidor;
//   - el chasis con su tapa, sus orejas, las bahías hot-swap con su backplane, la pared de ventiladores hot-swap, los
//     dos ventiladores de atrás, las dos fuentes hot-swap con su tarjeta de distribución (PDB);
//   - la tarjeta madre acostada con su disipador de 4U y las dos GPUs paradas en sus ranuras;
//   - cada cable: los de adentro van con el servidor; los de afuera (corriente y red) se quedan en el rack.
import { crearEquipo3D } from './motor3d.js';
import { tarjetaWRX90 } from './wrx90.js';

export function crear(contenedor, D, opciones) { return crearEquipo3D(contenedor, D, opciones, construir); }

function construir(K) {
  const { THREE, V3, MT, std, raiz, M, PINES, caja, cil, copias, placa, ventilador, conector, pieza, sub, piezas, haz, cordon, cables, CONN } = K;
  const R = M.rack, C = M.chasis, U = R.u;

  // ================================================================= el rack (19 pulgadas, postes con agujeros)
  const rack = pieza('rack', { dist: 0 });
  const altoRack = R.unidades * U;
  const XF = -C.fondo / 2, XB = XF + R.fondo;            // la cara de los postes de adelante y la de los de atrás
  const zPoste = (R.hueco + R.panel) / 4;                 // el centro de la pestaña de cada poste (entre el hueco y el panel)
  const anchoPestana = (R.panel - R.hueco) / 2;
  for (const x of [XF, XB]) for (const s of [-1, 1]) {
    const z = s * zPoste;
    caja(2, altoRack + 20, anchoPestana, MT.zincOsc, x + 1, altoRack / 2 + 10, z, rack);              // la pestaña con los agujeros
    caja(R.poste_fondo, altoRack + 20, 2, MT.zincOsc, x + (x === XF ? 1 : -1) * R.poste_fondo / 2, altoRack / 2 + 10, s * (R.panel / 2 - 1), rack);   // el lado del poste
    // tres agujeros cuadrados por U (EIA-310), donde entran las tuercas enjauladas
    const ag = [];
    for (let k = 0; k < R.unidades; k++) for (const h of R.agujeros) ag.push([x + (x === XF ? -0.2 : 2.2), 10 + k * U + h, z]);
    copias(0.6, R.agujero, R.agujero, MT.hueco, ag, rack);
  }
  // el marco de abajo y el de arriba (unen los cuatro postes)
  for (const y of [5, altoRack + 15]) for (const s of [-1, 1]) caja(R.fondo, 10, 40, MT.chapa, (XF + XB) / 2, y, s * (R.panel / 2 - 20), rack);
  for (const x of [XF, XB]) for (const y of [5, altoRack + 15]) caja(40, 10, R.panel, MT.chapa, x + (x === XF ? 20 : -20), y, 0, rack);
  const yU = (k) => 10 + (k - 1) * U;                     // el borde de abajo de la unidad k (contadas desde abajo, desde 1)

  // ---------------------------------------------------------------- el switch (1U) arriba del servidor
  const sw = pieza('switch', { sale: [-1, 0, 0], dist: 200 });
  {
    const y0 = yU(R.switch_u) + 0.5, h = U - 1;
    caja(R.switch.fondo, h, R.hueco - 10, MT.chapa, XF + R.switch.fondo / 2, y0 + h / 2, 0, sw);
    caja(3, h, R.panel - 2, MT.chapa, XF - 1.5, y0 + h / 2, 0, sw);                                    // sus orejas
    const pts = [];
    for (let k = 0; k < 24; k++) pts.push([XF - 3.2, y0 + (k % 2 ? 11 : 27), -170 + Math.floor(k / 2) * 18]);
    copias(1, 12, 14, MT.hueco, pts, sw);
    copias(0.6, 2, 2, MT.led, pts.map((p) => [p[0] - 0.4, p[1] + 8, p[2] - 4]), sw);
  }

  // ---------------------------------------------------------------- las dos PDU (atrás, una de cada lado) y sus circuitos
  const PD = R.pdu;
  const pdus = ['a', 'b'].map((l, i) => {
    const g = pieza(`pdu_${l}`, { sale: [0, 0, i ? 1 : -1], dist: 120 });
    const z = (i ? 1 : -1) * (R.panel / 2 + PD.ancho / 2 + 4), x = XB + 30, y0 = 30;
    caja(PD.fondo, PD.alto, PD.ancho, i ? MT.azul : MT.rojo, x, y0 + PD.alto / 2, z, g);
    caja(PD.fondo + 2, PD.alto - 40, PD.ancho - 8, MT.negro, x + 1, y0 + PD.alto / 2, z, g);
    // las salidas: C13 (las chicas) y C19 (las grandes), mirando hacia atrás
    const c13 = [], c19 = [];
    for (let k = 0; k < PD.c13; k++) c13.push([x + PD.fondo / 2 + 1.5, y0 + 60 + k * 32, z]);
    for (let k = 0; k < PD.c19; k++) c19.push([x + PD.fondo / 2 + 1.5, y0 + 60 + PD.c13 * 32 + 20 + k * 40, z]);
    copias(3, 18, 24, MT.negro, c13, g); copias(3.4, 24, 30, MT.negro, c19, g);
    copias(0.6, 9, 14, MT.hueco, c13.map((p) => [p[0] + 1.6, p[1], p[2]]), g); copias(0.6, 13, 20, MT.hueco, c19.map((p) => [p[0] + 1.8, p[1], p[2]]), g);
    caja(1, 14, 24, MT.ledAzul, x + PD.fondo / 2 + 1, y0 + PD.alto - 40, z, g);       // la pantallita que dice cuánta corriente pasa
    return { g, x, z, y0, c13, c19 };
  });
  const circuitos = pieza('circuitos', { dist: 0 });
  for (const [i, p] of pdus.entries()) { caja(80, 6, 60, MT.blanco, p.x + 160, 3, p.z * 1.25, circuitos); caja(4, 40, 30, i ? MT.azul : MT.rojo, p.x + 160, 26, p.z * 1.25, circuitos); }

  // ================================================================= el servidor: chasis, rieles y todo lo de adentro
  // va en un grupo que sale hacia el frente sobre los rieles (los cables de adentro van con él)
  const servidor = sub(raiz, [0, 0, 0], 0);
  const X0 = XF, X1 = XF + C.fondo, yC = yU(R.servidor_u) + 0.5, Y0 = yC, Y1 = yC + C.alto, Z0 = -C.ancho / 2, Z1 = C.ancho / 2;
  const P = C.pared;
  const chasis = pieza('chasis', { dist: 0, padre: servidor });
  caja(C.fondo, P, C.ancho, MT.zinc, (X0 + X1) / 2, Y0 + P / 2, 0, chasis);                            // el piso
  for (const z of [Z0, Z1]) caja(C.fondo, C.alto, P, MT.zinc, (X0 + X1) / 2, Y0 + C.alto / 2, z + (z === Z0 ? P / 2 : -P / 2), chasis);   // los lados
  // las orejas del frente, con su asa y su tornillo de mano
  for (const s of [-1, 1]) {
    caja(3, C.alto - 2, (R.panel - C.ancho) / 2, MT.chapa, X0 - 1.5, Y0 + C.alto / 2, s * (C.ancho / 2 + (R.panel - C.ancho) / 4), chasis);
    cil(4, 10, MT.plata, X0 - 6, Y0 + C.alto - 20, s * (C.ancho / 2 + (R.panel - C.ancho) / 4), chasis, { eje: 'x', seg: 12 });
    caja(14, C.alto * 0.6, 8, MT.chapa, X0 - 9, Y0 + C.alto / 2, s * (C.ancho / 2 - 8), chasis);       // el asa
  }
  // la tapa de arriba (se quita para ver adentro)
  const tapa = new THREE.Mesh(new THREE.BoxGeometry(C.fondo - 4, 1.2, C.ancho), MT.zinc);
  tapa.position.set((X0 + X1) / 2 + 2, Y1 - 0.6, 0); servidor.add(tapa);

  // ---------------------------------------------------------------- los rieles: el de afuera en los postes, el de adentro en el chasis
  const RL = R.riel;
  const rieles = pieza('rieles', { dist: 0 });
  const rielesDentro = new THREE.Group(); rielesDentro.userData.pieza = 'rieles'; rielesDentro.userData.raiz = true; servidor.add(rielesDentro);
  for (const s of [-1, 1]) {
    const z = s * (C.ancho / 2 + RL.grueso / 2);
    caja(XB - XF, RL.alto, RL.grueso * 0.45, MT.zincOsc, (XF + XB) / 2, Y0 + C.alto / 2, z + s * RL.grueso * 0.28, rieles);
    for (const x of [XF, XB]) caja(30, RL.alto + 20, 2, MT.zincOsc, x + (x === XF ? 15 : -15), Y0 + C.alto / 2, s * (R.hueco / 2 - 1), rieles);
    caja(C.fondo - 40, RL.alto * 0.7, RL.grueso * 0.4, MT.plata, (X0 + X1) / 2 + 10, Y0 + C.alto / 2, z - s * RL.grueso * 0.25, rielesDentro);
    copias(2, 6, 1, MT.hueco, [0, 1, 2, 3, 4].map((k) => [X0 + 60 + k * 120, Y0 + C.alto / 2, z - s * RL.grueso * 0.47]), rielesDentro);
  }

  // ---------------------------------------------------------------- el frente: bahías hot-swap, sus discos, el backplane y el panel
  const BH = M.bahias;
  const bahias = pieza('bahias', { sale: [-1, 0, 0], dist: 160, padre: servidor });
  const zBahia = (k) => Z0 + BH.z0 + BH.ancho_525 * BH.n_525 + 12 + k * BH.paso + BH.paso / 2;
  for (let k = 0; k < BH.n; k++) {
    const t = bahias;                                                                                // (todas juntas: una llamada de dibujo por material)
    const z = zBahia(k), yc = Y0 + C.alto / 2;
    caja(BH.largo, BH.alto, BH.grueso, MT.negro, X0 + 4 + BH.largo / 2, yc, z, t);                  // la charola con su disco
    caja(3, BH.alto - 4, BH.grueso - 2, MT.chapa, X0 + 2, yc, z, t);                                   // su frente con rejilla
    caja(1, 30, 5, MT.rojo, X0 + 0.2, yc + BH.alto / 2 - 30, z, t);                                    // la palanca para sacarla
    caja(0.6, 3, 3, MT.led, X0 + 0.2, yc - BH.alto / 2 + 10, z - 4, t);                                // las dos lucecitas: actividad
    caja(0.6, 3, 3, MT.ledAzul, X0 + 0.2, yc - BH.alto / 2 + 10, z + 4, t);                             // y falla o «localízame»
  }
  // las bahías de 5.25" (vacías, con su tapa)
  for (let k = 0; k < BH.n_525; k++) caja(3, C.alto - 20, BH.ancho_525 - 3, MT.chapa, X0 + 1.5, Y0 + C.alto / 2, Z0 + BH.z0 + k * BH.ancho_525 + BH.ancho_525 / 2, chasis);
  const xBP = X0 + 4 + BH.largo + 6;
  const backplane = pieza('backplane', { sale: [0, 1, 0], dist: 140, padre: servidor });
  {
    const zA = zBahia(0) - BH.paso / 2, zZ = zBahia(BH.n - 1) + BH.paso / 2;
    caja(1.6, C.alto - 30, zZ - zA, MT.pcbVerde, xBP, Y0 + C.alto / 2, (zA + zZ) / 2, backplane);
    for (let k = 0; k < BH.n; k++) caja(6, 14, BH.grueso - 8, MT.negro, xBP - 3, Y0 + C.alto / 2, zBahia(k), backplane);   // un conector por disco
    // atrás, la entrada de corriente del backplane (donde llega el cable de la PDB)
    // atrás, sus dos entradas de corriente de 4 pines (12 V, dos tierras y 5 V)
    for (const [k, dz] of [[0, 30], [1, 90]]) {
      const c = conector(1, 4, 5.08, { alto: 8, mat: MT.blanco, seguro: false });
      c.rotation.y = Math.PI / 2; const pc = V3(xBP + 0.8, Y0 + 30, zZ - dz); c.position.copy(pc); backplane.add(c);
      CONN[`bp_corriente${k}`] = { p: pc.clone().add(V3(8, 0, 0)), n: V3(1, 0, 0), ca: V3(0, 0, -1), fa: V3(0, 1, 0), cols: 4, filas: 1, paso: 5.08 };
    }
  }
  const panel = pieza('panel', { sale: [-1, 0, 0], dist: 60, padre: servidor });
  {
    const z = Z1 - BH.panel / 2 - 6, x = X0 - 0.4;
    caja(3, C.alto - 20, BH.panel, MT.negro, X0 + 1.5, Y0 + C.alto / 2, z, panel);
    cil(6, 3, MT.plata, x, Y0 + C.alto - 30, z, panel, { eje: 'x', seg: 24 });                   // encendido
    cil(3, 3, MT.plastico, x, Y0 + C.alto - 52, z, panel, { eje: 'x' });                         // reinicio
    [MT.led, MT.ledAzul, MT.led, MT.led, MT.ledRojo, MT.ledAmbar].forEach((m, k) => caja(0.8, 4, 4, m, x, Y0 + 70 - k * 9, z, panel));   // las luces
  }

  // ---------------------------------------------------------------- la pared de ventiladores hot-swap (a la mitad) y los de atrás
  const VP = M.ventiladores.pared, VA = M.ventiladores.atras;
  const xPared = xBP + 10 + VP.grueso / 2 + 4;
  const ventiladores = pieza('ventiladores', { dist: 0, padre: servidor });
  caja(2, C.alto - 4, C.ancho - 2 * P, MT.zincOsc, xPared - VP.grueso / 2 - 3, Y0 + C.alto / 2, 0, ventiladores);   // el marco de la pared
  const modulosPared = [];
  for (let k = 0; k < VP.n; k++) {
    const m = k ? modulosPared.grupo : (modulosPared.grupo = sub(ventiladores, [0, 1, 0], 140));       // salen hacia arriba, sin herramientas
    const z = Z0 + (C.ancho / VP.n) * (k + 0.5);
    caja(VP.grueso + 6, VP.lado + 8, VP.lado + 8, MT.negro, xPared, Y0 + VP.lado / 2 + 12, z, m);
    const v = ventilador(VP.lado, VP.grueso, { rpm: 2200, aspas: 7 }); v.rotation.y = Math.PI / 2; v.position.set(xPared + 4, Y0 + VP.lado / 2 + 12, z); m.add(v);
    caja(VP.grueso + 4, 10, 18, MT.rojo, xPared, Y0 + VP.lado + 22, z, m);                            // la lengüeta para jalarlo
    modulosPared.push({ x: xPared, y: Y0 + 20, z });
  }
  const ventAtras = pieza('ventiladores_atras', { sale: [1, 0, 0], dist: 90, padre: servidor });
  const modulosAtras = [];
  for (let k = 0; k < VA.n; k++) {
    const z = Z0 + VA.z0 + k * (VA.lado + 6), y = Y1 - VA.lado / 2 - 8;
    const v = ventilador(VA.lado, VA.grueso, { rpm: 2000 }); v.rotation.y = Math.PI / 2; v.position.set(X1 - VA.grueso / 2 - 2, y, z); ventAtras.add(v);
    modulosAtras.push({ x: X1 - VA.grueso - 4, y: y - VA.lado / 2 + 6, z });
  }

  // ================================================================= la tarjeta madre acostada (la misma de la torre)
  // Su grupo la gira: lo que en la torre es «arriba» (y) aquí es a lo ancho (z) y lo que sale de la tarjeta (z) aquí sube.
  const MB = M.madre;
  const placa0 = new THREE.Group(); placa0.rotation.x = -Math.PI / 2;
  placa0.position.set(0, Y0 + P, Z0 + MB.desde_lado); servidor.add(placa0);
  placa0.updateMatrix();
  const antes = new Set(Object.keys(CONN));
  const xR = X1 - MB.desde_atras;
  const T = tarjetaWRX90(K, { xR, yT: 0, zT: 0, xAtras: X1 - 10, padre: placa0 });
  const { madre, pSk, B, zS, gpus } = T;
  // los conectores de la tarjeta, de sus coordenadas a las del servidor (para que los cables lleguen a ellos)
  const aServidor = (p) => p.clone().applyMatrix4(placa0.matrix), giro = (v) => v.clone().applyQuaternion(placa0.quaternion);
  for (const [id, c] of Object.entries(CONN)) if (!antes.has(id)) Object.assign(c, { p: aServidor(c.p), n: giro(c.n), ca: giro(c.ca), fa: giro(c.fa) });
  // los postes de la tarjeta van al piso del chasis: el piso de la «bandeja» de la torre aquí es el del chasis

  // ---------------------------------------------------------------- el disipador de 4U (dos ventiladores de 92 mm, en fila)
  const DS = M.disipador;
  const disipador = pieza('disipador', { sale: [0, 0, 1], dist: 220, padre: madre });
  {
    const z0 = zS + 11.2;
    caja(DS.base, DS.base, 6, MT.cobre, pSk.x, pSk.y, z0 + 3, disipador);
    for (let k = 0; k < 4; k++) cil(3, DS.alto - 20, MT.cobre, pSk.x - 18 + k * 12, pSk.y, z0 + (DS.alto - 20) / 2, disipador, { eje: 'z', seg: 10 });
    // las aletas: placas paralelas a la tarjeta, por donde el aire pasa del frente hacia atrás
    const zF0 = z0 + 30, zF1 = zS + DS.alto;
    copias(DS.aletas_fondo, DS.ancho, 0.5, MT.alu, Array.from({ length: Math.floor((zF1 - zF0) / 2.2) }, (_, i) => [pSk.x, pSk.y, zF0 + i * 2.2]), disipador);
    caja(DS.aletas_fondo, DS.ancho, 1.2, MT.plata, pSk.x, pSk.y, zF1, disipador);
    for (const s of [-1, 1]) {
      const v = ventilador(DS.ventilador, DS.ventilador_grueso, { marco: MT.noctuaMarco, aspa: MT.noctua, rpm: 1400 });
      v.rotation.y = Math.PI / 2;
      v.position.set(pSk.x + s * (DS.aletas_fondo / 2 + DS.ventilador_grueso / 2 + 1), pSk.y, zS + DS.alto - DS.ventilador / 2 - 2); disipador.add(v);
    }
  }

  // ---------------------------------------------------------------- la trasera: el hueco de los puertos, las ranuras, las fuentes y los ventiladores
  const gz = Z0 + MB.desde_lado, yBase = Y0 + P + MB.poste + 1.6;
  const zRan = (k) => gz + MB.pcie.v1 + (k - 1) * MB.pcie.paso - 10;            // la tapita de la ranura k, delante de su tarjeta
  {
    const hz = (z0, z1, y0, y1) => [-(z0 + z1) / 2, (y0 + y1) / 2 - (Y0 + C.alto / 2), z1 - z0, y1 - y0, 3];
    const huecos = [
      hz(gz + 10, gz + 165, yBase - 2, yBase + 50),                                                  // el panel de puertos de la tarjeta
      hz(zRan(1) - 12, zRan(7) + 14, yBase + 4, yBase + 124),                                        // las ranuras de expansión
      hz(Z1 - P - M.fuente.ancho - 4, Z1 - P - 1, Y0 + P + 3, Y0 + P + 2 * M.fuente.alto + 8),        // las dos fuentes
      ...[0, 1].map((k) => { const z = Z0 + VA.z0 + k * (VA.lado + 6); return hz(z - VA.lado / 2 + 4, z + VA.lado / 2 - 4, Y1 - VA.lado - 4, Y1 - 12); }),
    ];
    const tras = placa(C.ancho - 2, C.alto - 2, 1.2, huecos, MT.zinc);
    tras.rotation.y = Math.PI / 2; tras.position.set(X1 - 0.6, Y0 + C.alto / 2, 0); chasis.add(tras);
    // las tapitas ciegas de las ranuras que no usan las GPUs
    for (let k = 1; k <= MB.pcie.ranuras; k++) if (!M.gpu.ranuras.some((r) => k === r || k === r + 1)) caja(1.2, 118, MB.pcie.paso - 2, MT.zincOsc, X1 - 1, yBase + 64, zRan(k), chasis);
  }

  // ================================================================= las fuentes hot-swap y su PDB (atrás, de un lado)
  const F = M.fuente;
  const zF = Z1 - P - F.ancho / 2 - 2;                    // las dos, una sobre otra, junto a la pared
  const xF0 = X1 - F.largo, xPdb = xF0 - F.pdb / 2;
  const fuentes = [0, 1].map((i) => {
    const g = pieza(`fuente${i + 1}`, { sale: [1, 0, 0], dist: 220 + i * 30, padre: servidor });
    const y = Y0 + P + 4 + F.alto / 2 + i * (F.alto + 2);
    caja(F.largo, F.alto, F.ancho, MT.zincOsc, X1 - F.largo / 2 + 4, y, zF, g);
    caja(4, F.alto - 4, F.ancho - 4, MT.malla, X1 + 4, y, zF, g);                                    // la rejilla de atrás
    const v = ventilador(F.alto - 6, 4, { rpm: 1800 }); v.rotation.y = Math.PI / 2; v.position.set(X1 + 6.5, y, zF - F.ancho / 2 + F.alto / 2); g.add(v);
    caja(4, F.alto * 0.55, 30, MT.negro, X1 + 6, y, zF + F.ancho / 2 - 22, g);                        // la entrada de corriente
    caja(4, F.alto * 0.35, 20, MT.hueco, X1 + 7, y, zF + F.ancho / 2 - 22, g);
    caja(14, 8, F.ancho * 0.6, MT.verde, X1 + 12, y + F.alto / 2 - 6, zF - 6, g);                     // la palanca verde (para sacarla)
    caja(0.8, 4, 4, MT.led, X1 + 6.5, y - F.alto / 2 + 7, zF + F.ancho / 2 - 50, g);
    return { g, y, inlet: V3(X1 + 9, y, zF + F.ancho / 2 - 22) };
  });
  const pdb = pieza('pdb', { sale: [0, 1, 0], dist: 160, padre: servidor });
  caja(F.pdb, F.alto * 2 + 8, F.ancho + 4, MT.zincOsc, xPdb, Y0 + P + F.alto + 6, zF, pdb);
  caja(2, F.alto * 2, F.ancho, MT.pcbVerde, xPdb - F.pdb / 2 - 1, Y0 + P + F.alto + 6, zF, pdb);
  // las salidas de la PDB: de aquí salen, fijos, los cables hacia la tarjeta, las GPUs y el backplane
  const salida = (k) => V3(xPdb - F.pdb / 2 - 2, Y0 + P + 14 + (k % 4) * 18, zF - F.ancho / 2 + 8 + Math.floor(k / 4) * 22);

  // ================================================================= los cables de adentro (van con el servidor)
  const dentro = { padre: servidor };
  const sube = (c, h = 24) => c.p.clone().addScaledVector(c.n, h);
  const yPiso = Y0 + P + 6;                               // los cables corren por el piso, junto a la pared de las fuentes
  const aLaPdb = (id, conn, k, { porLado = 0 } = {}) => {
    const c = CONN[conn], e = salida(k), hz = zF - F.ancho / 2 - 14 - porLado;
    haz(id, [c.p.clone(), sube(c, 14), sube(c, 26).setZ(Math.min(c.p.z + 30, hz)), V3(c.p.x - 10, yPiso + 30, hz), V3(e.x - 40, yPiso + 10, hz), V3(e.x - 14, e.y, e.z), e],
      { n0: c.n, ca: c.ca, fa: c.fa, cols: c.cols, filas: c.filas, paso: c.paso, pines: PINES[id].pines, r: c.paso > 4 ? 1.2 : 1.1, ...dentro });
  };
  aLaPdb('atx24', 'atx24', 0);
  aLaPdb('eps1', 'eps1', 1, { porLado: 6 });
  aLaPdb('eps2', 'eps2', 2, { porLado: 12 });
  // los dos PCIE_8P_PWR de la tarjeta se quedan sin cable: la PDB ya no tiene salidas de 8 pines (lo dice la página)
  // a la punta de cada GPU: corre por el piso hacia el frente y sube a su conector
  gpus.forEach((g, i) => {
    const id = `gpu${i + 1}_12v`, c = CONN[id], e = salida(4 + i);
    haz(id, [c.p.clone(), sube(c, 14), sube(c, 26).setY(yPiso + 40), V3(c.p.x - 34, yPiso + 6, c.p.z), V3(c.p.x - 30, yPiso + 6, zF - F.ancho / 2 - 30 - i * 8), V3(e.x - 40, yPiso + 6, zF - F.ancho / 2 - 30 - i * 8), V3(e.x - 14, e.y, e.z), e],
      { n0: c.n, ca: c.ca, fa: c.fa, cols: 6, filas: 2, paso: 3, pines: PINES[id].pines, r: 1.2, ...dentro });
  });
  // la corriente del backplane: de la PDB, por el piso, hasta atrás del backplane
  for (const k of [0, 1]) { const c = CONN[`bp_corriente${k}`], e = salida(6 + k), zc = zF - F.ancho / 2 - 50 - k * 10;
    haz('bp_corriente', [c.p.clone(), sube(c, 16), V3(c.p.x + 30, yPiso + 4, c.p.z), V3(xPared + 30, yPiso + 4, zc), V3(e.x - 40, yPiso + 4, zc), V3(e.x - 14, e.y, e.z), e],
      { n0: c.n, ca: c.ca, fa: c.fa, cols: 4, filas: 1, paso: 5.08, pines: PINES.bp_corriente.pines, r: 1.2, ...dentro }); }
  // los ventiladores: los del disipador a CPU_FAN, los de la pared a CHA_FAN1–4 y los dos de atrás, juntos, a CHA_FAN5
  {
    const c = CONN.cpu_fan;
    const pfS = aServidor(V3(pSk.x - DS.aletas_fondo / 2 - DS.ventilador_grueso, pSk.y + DS.ventilador / 2 - 8, zS + DS.alto - 14));
    haz('cpu_fan', [c.p.clone(), sube(c, 12), V3(c.p.x, Y0 + 70, c.p.z), V3(pfS.x - 6, pfS.y, pfS.z)], { n0: c.n, ca: c.ca, fa: c.fa, cols: 4, filas: 1, paso: 2.54, pines: PINES.cpu_fan.pines, r: 0.6, ...dentro });
    modulosPared.forEach((m, i) => {
      const k = CONN[`cha_fan${i}`];
      haz('cha_fan', [k.p.clone(), sube(k, 10), V3(k.p.x - 20, Y0 + 30, k.p.z), V3(m.x + 30, Y0 + 14, m.z), V3(m.x + 10, m.y, m.z)], { n0: k.n, ca: k.ca, fa: k.fa, cols: 4, filas: 1, paso: 2.54, pines: PINES.cha_fan.pines, r: 0.6, ...dentro });
    });
    const k = CONN[`cha_fan${VP.n}`];
    modulosAtras.forEach((m) => haz('cha_fan_atras', [k.p.clone(), sube(k, 10), V3(k.p.x + 20, Y0 + 40, (k.p.z + m.z) / 2), V3(m.x - 20, m.y, m.z), V3(m.x, m.y, m.z)], { n0: k.n, ca: k.ca, fa: k.fa, cols: 4, filas: 1, paso: 2.54, pines: PINES.cha_fan_atras.pines, r: 0.6, ...dentro }));
  }
  // el panel del frente: sus hilos corren por el piso, junto a la pared, hasta F_PANEL
  { const c = CONN.f_panel, zP = Z1 - BH.panel / 2 - 6;
    haz('f_panel', [c.p.clone(), sube(c, 10), V3(c.p.x - 20, yPiso + 2, Z1 - 40), V3(xPared + 20, yPiso + 2, Z1 - 12), V3(X0 + 30, yPiso + 2, zP), V3(X0 + 8, Y0 + 50, zP)],
      { n0: c.n, ca: c.ca, fa: c.fa, cols: 4, filas: 2, paso: 2.54, pines: PINES.f_panel.pines, r: 0.55, ...dentro }); }

  // ================================================================= los cables de afuera (se quedan en el rack)
  // corriente: la fuente 1 a la PDU A y la fuente 2 a la PDU B; cada PDU a su circuito
  const negro = std(0x16171b, 0.7, 0.05);
  fuentes.forEach((f, i) => {
    const p = pdus[i], o = p.c13[2 + i * 2] || p.c13[0], e = V3(o[0] + 3, o[1], o[2]);
    const zMedio = (p.z + f.inlet.z) / 2;
    cordon(`corriente_${'ab'[i]}`, [f.inlet.clone(), f.inlet.clone().add(V3(26, 0, 0)), V3(XB - 10, f.y - 20, zMedio), V3(e.x + 40, e.y - 10, p.z * 0.9), V3(e.x + 14, e.y, e.z), e], 3.4, negro, { clavija: [16, 12, 26] });
  });
  pdus.forEach((p, i) => cordon(`entrada_${'ab'[i]}`, [V3(p.x, p.y0 - 2, p.z), V3(p.x, 14, p.z), V3(p.x + 80, 8, p.z * 1.15), V3(p.x + 160, 14, p.z * 1.25), V3(p.x + 160, 40, p.z * 1.25)], 5, i ? std(0x2f6fd6, 0.6, 0.05) : std(0xc8372d, 0.6, 0.05)));
  // la red: dos de 10 Gb y la del BMC, de los puertos de atrás al switch (por atrás, subiendo por el poste)
  const ySw = yU(R.switch_u) + U / 2;
  const red = (id, v, zSw, color) => {
    const p = aServidor(B(-14, v, 12));
    cordon(id, [p, p.clone().add(V3(24, 0, 0)), V3(XB - 30, p.y + 20, p.z), V3(XB - 30, ySw, zSw), V3(XF + R.switch.fondo + 4, ySw, zSw), V3(XF + R.switch.fondo - 6, ySw, zSw)], 2.6, std(color, 0.6, 0.05));
  };
  red('red10g', 100, -60, 0x3a6fd8);
  red('red_bmc', 136, -120, 0xd8a13a);
  const afuera = ['corriente_a', 'corriente_b', 'red10g', 'red_bmc'];

  // ---------------------------------------------------------------- las vistas (en mm)
  const Ys = (k) => yU(k);
  const top = Ys(R.switch_u + 1);
  // sacarlo sobre los rieles: el servidor sale hacia el frente; los cables de afuera se desconectan (hay que soltarlos)
  let fuera = false;
  return {
    vistas: {
      adentro: { caja: [V3(X0 - 20, Y0, Z0), V3(X1 + 20, Y1, Z1)], dir: V3(-0.55, 1.1, 0.75) },
      rack: { caja: [V3(XF - 40, 0, -R.panel / 2 - 70), V3(XB + 220, top, R.panel / 2 + 70)], dir: V3(-1, 0.42, 0.85) },
      frente: { caja: [V3(X0 - 20, Y0 - 10, Z0 - 30), V3(X0 + 60, Y1 + 10, Z1 + 30)], dir: V3(-1, 0.25, 0.32) },
      madre: { caja: [V3(xR - 340, Y0, Z0), V3(X1, Y0 + 150, Z0 + MB.ancho + 30)], dir: V3(-0.25, 1.2, 0.35) },
      atras: { caja: [V3(X1 - 60, 0, -R.panel / 2 - 70), V3(XB + 200, Y1 + 40, R.panel / 2 + 70)], dir: V3(1, 0.35, 0.55) },
      pdu: { caja: [V3(XB - 40, 0, -R.panel / 2 - 90), V3(XB + 220, top, R.panel / 2 + 90)], dir: V3(1, 0.3, 0.2) },
    },
    vistaInicial: 'adentro',
    tapas: [tapa],
    caja: ['chasis', 'rack', 'rieles', 'switch'],
    encuadre: ['chasis', 'madre', 'bahias', 'ventiladores', 'fuente1', 'fuente2'],
    dirDespiece: V3(-0.7, 0.9, 0.7),
    api: ({ marcarSucio }) => ({
      // el servidor sale hacia el frente sobre sus rieles (o vuelve a entrar)
      rieles: (sacar) => {
        fuera = !!sacar;
        K.meta(servidor).set(fuera ? -C.fondo * R.sale : 0, 0, 0);
        for (const id of afuera) cables[id].grupo.visible = !fuera;
        marcarSucio();
      },
      get fuera() { return fuera; },
      // para las pruebas: la caja (en mm) de una pieza
      cajaPieza: (id) => { const b = new THREE.Box3().setFromObject(piezas[id]); return { min: b.min.divideScalar(0.01).toArray().map(Math.round), max: b.max.divideScalar(0.01).toArray().map(Math.round) }; },
    }),
  };
}

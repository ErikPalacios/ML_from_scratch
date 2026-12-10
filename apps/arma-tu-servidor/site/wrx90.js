// La tarjeta madre de los equipos de IA de la app (ASUS Pro WS WRX90E-SAGE SE) con lo que lleva encima: el socket con
// el CPU y la pasta, los 8 zócalos con su RAM, las 7 ranuras PCIe, el disco M.2 bajo el disipador del chipset, el
// panel de puertos, el BMC, cada conector en su lugar (CONN) y las dos GPUs en sus ranuras. La usan la torre y el
// rack: es la misma tarjeta con las mismas piezas; cada equipo pone su disipador y la coloca en su gabinete.
// Coordenadas de la tarjeta (como en la torre): x crece hacia atrás (la orilla de los puertos en xR), y hacia arriba
// (la orilla de arriba en yT) y z sale de la tarjeta (la bandeja en zT). El rack la acuesta girando su grupo.
// Las medidas salen de content/equipos/<id>.json: medidas.madre, medidas.gpu; los conectores son aproximados sobre
// la foto de ASUS (el manual no da cotas) y lo dice la ficha.
export function tarjetaWRX90(K, { xR, yT, zT, xAtras, padre = K.raiz }) {
  const { THREE, V3, MT, std, M, caja, cil, copias, ventilador, conector, pieza, CONN } = K;
  const MB = M.madre;
  const zB = zT + MB.poste;                        // la tarjeta madre, sobre sus postes
  const zS = zB + 1.6;                             // la cara de arriba de la tarjeta
  const B = (u, v, h = 0) => V3(xR - u, yT - v, zS + h);
  const PASO = MB.pcie.paso;
  const ySlot = (k) => yT - MB.pcie.v1 - (k - 1) * PASO;          // la altura de la ranura k de la tarjeta
  // ================================================================= la tarjeta madre
  const madre = pieza('madre', { sale: [0, 0, 1], dist: 170, padre });
  caja(MB.fondo, MB.ancho, 1.6, MT.pcb, xR - MB.fondo / 2, yT - MB.ancho / 2, zB + 0.8, madre);
  // los postes (los tornillos que la separan de la bandeja), en los agujeros de la norma
  for (const [u, v] of [[10, 10], [10, 155], [10, 295], [160, 10], [160, 155], [160, 295], [240, 155], [320, 10], [320, 155], [320, 295]]) cil(3, MB.poste, MT.oro, xR - u, yT - v, zT + MB.poste / 2, madre, { seg: 6 });
  // el socket sTR5 con su marco
  const SK = MB.socket, pSk = B(SK.u, SK.v);
  caja(SK.w + 22, SK.h + 26, 5, MT.plata, pSk.x, pSk.y, zS + 2.5, madre);
  caja(SK.w, SK.h, 5.4, MT.negro, pSk.x, pSk.y, zS + 2.6, madre);
  // los zócalos de RAM: 4 arriba y 4 abajo del socket, acostados (como en la foto de ASUS)
  const DM = MB.dimm;
  const dimmsV = [0, 1, 2, 3].map((k) => DM.arriba_v + k * DM.paso).concat([0, 1, 2, 3].map((k) => DM.abajo_v + k * DM.paso));
  for (const v of dimmsV) {
    const p = B(DM.u, v);
    caja(DM.largo + 10, 5.6, 7, MT.negro, p.x, p.y, zS + 3.5, madre);
    for (const s of [-1, 1]) caja(4, 6, 10, MT.plasticoGris, p.x + s * (DM.largo / 2 + 6), p.y, zS + 5, madre);
  }
  // las ranuras PCIe (con su refuerzo de metal) y lo de alrededor
  for (let k = 1; k <= MB.pcie.ranuras; k++) {
    const p = B(MB.pcie.u0 + MB.pcie.largo / 2, MB.pcie.v1 + (k - 1) * PASO);
    caja(MB.pcie.largo, 7.5, 11, MT.negro, p.x, p.y, zS + 5.5, madre);
    caja(MB.pcie.largo + 2, 8.4, 9, MT.plata, p.x, p.y, zS + 4.5, madre).scale.set(1, 1, 1);
    caja(4, 7.6, 12, MT.plasticoGris, p.x - MB.pcie.largo / 2 - 2, p.y, zS + 6, madre);
  }
  // los disipadores de los reguladores (VRM), el del panel de puertos y el grande del chipset con su ventilador
  { const p = B(22, 92); caja(44, 176, 42, MT.aluOsc, p.x, p.y, zS + 21, madre); }
  { const p = B(56, 100); caja(26, 150, 36, MT.alu, p.x, p.y, zS + 18, madre); copias(24, 1, 8, MT.aluOsc, Array.from({ length: 30 }, (_, i) => [p.x, p.y - 72 + i * 5, zS + 37]), madre); }
  { const p = B(248, 92); caja(28, 172, 40, MT.alu, p.x, p.y, zS + 20, madre); copias(26, 1, 8, MT.aluOsc, Array.from({ length: 34 }, (_, i) => [p.x, p.y - 82 + i * 5, zS + 41]), madre); }
  for (const v of [56, 96, 136]) { const p = B(284, v); caja(30, 36, 22, MT.aluOsc, p.x, p.y, zS + 11, madre); }
  const CH = MB.chipset;
  const tapaM2 = new THREE.Group(); tapaM2.userData.sale = V3(0, 0, 1).multiplyScalar(70); madre.add(tapaM2);
  { const p = B((CH.u0 + CH.u1) / 2, (CH.v0 + CH.v1) / 2); caja(CH.u1 - CH.u0, CH.v1 - CH.v0, 14, MT.aluOsc, p.x, p.y, zS + 7, tapaM2);
    const f = ventilador(40, 8, { rpm: 1400 }); const q = B(CH.u1 - 30, CH.v0 + 40); f.position.set(q.x, q.y, zS + 15); tapaM2.add(f); }
  // el panel de puertos de atrás (pieza «io») y el chip del BMC
  const io = pieza('io', { sale: [1, 0, 0], dist: 40, padre: madre });
  { const x = xR + 4;
    caja(26, 168, 44, MT.negro, x - 10, yT - 92, zS + 22, io);
    const puertos = [[18, 'usb'], [34, 'usb'], [50, 'usbc'], [66, 'usb'], [82, 'vga'], [100, 'rj'], [118, 'rj'], [136, 'rj'], [154, 'audio']];
    for (const [v, t] of puertos) {
      if (t === 'rj') { caja(18, 16, 15, MT.plata, x + 4, yT - v, zS + 12, io); caja(1, 12, 11, MT.hueco, x + 13.2, yT - v, zS + 12, io); caja(0.6, 2, 2, MT.led, x + 13.4, yT - v + 6, zS + 5, io); caja(0.6, 2, 2, MT.ledAmbar, x + 13.4, yT - v + 6, zS + 19, io); }
      else if (t === 'usb') for (const h of [8, 26]) { caja(16, 6, 14, MT.plata, x + 4, yT - v, zS + h, io); caja(1, 3, 11, MT.usb3, x + 12.4, yT - v, zS + h, io); }
      else if (t === 'usbc') for (const h of [8, 22]) caja(10, 4, 9, MT.plata, x + 4, yT - v, zS + h, io);
      else if (t === 'vga') caja(10, 9, 30, MT.usb3, x + 4, yT - v, zS + 18, io);
      else for (const h of [10, 24]) cil(3, 10, MT.negro, x + 4, yT - v, zS + h, io, { eje: 'x' });
    }
  }
  const bmc = pieza('bmc', { sale: [0, 0, 1], dist: 40, padre: madre });
  { const p = B(MB.bmc.u, MB.bmc.v); caja(19, 19, 2, MT.chip, p.x, p.y, zS + 1, bmc); caja(6, 6, 0.4, MT.plata, p.x, p.y, zS + 2.2, bmc); }
  // la pila del CMOS, el código Q y los conectores de la tarjeta
  { const p = B(281, 24); cil(10, 3.2, MT.plata, p.x, p.y, zS + 1.6, madre, { eje: 'z', seg: 24 }); }
  // los conectores (la mitad que va soldada a la tarjeta): ATX de 24, 2 EPS, 2 PCIe de 8 (y los 2 que solo usan dos fuentes)
  const header = (id, p, cols, filas, paso, { girado = false, mat = MT.negro, alto = 10 } = {}) => {
    const c = conector(filas, cols, paso, { alto, mat });
    if (girado) c.rotation.z = Math.PI / 2;
    c.position.copy(p); madre.add(c);
    // los ejes del conector en el mundo de la escena: columnas y filas (para que los hilos entren donde van)
    const ca = girado ? V3(0, 1, 0) : V3(1, 0, 0), fa = girado ? V3(-1, 0, 0) : V3(0, 1, 0);
    CONN[id] = { p: p.clone().add(V3(0, 0, alto)), n: V3(0, 0, 1), ca, fa, cols, filas, paso };
    return c;
  };
  header('atx24', B(MB.atx24.u, MB.atx24.v), 12, 2, 4.2, { girado: true });
  MB.eps.forEach((e, i) => header(`eps${i + 1}`, B(e.u, e.v), 4, 2, 4.2));
  MB.pcie8.forEach((e, i) => header(`pcie8${'ab'[i]}`, B(e.u, e.v), 4, 2, 4.2, { girado: true }));
  MB.pcie_cpu.forEach((e) => header('pcie_cpu', B(e.u, e.v), 4, 2, 4.2));
  const LUZ = {};
  for (const [k, u, v] of [['pcie8', MB.pcie8[0].u - 14, MB.pcie8[0].v], ['eps', MB.eps[0].u - 16, MB.eps[0].v + 14]]) {
    const l = new THREE.Group(); l.userData.raiz = true; madre.add(l);
    const p = B(u, v); caja(3, 3, 1.4, new THREE.MeshBasicMaterial({ color: 0xff3b30 }), p.x, p.y, zS + 0.7, l);
    l.visible = false; LUZ[k] = l;
  }
  header('cpu_fan', B(MB.cpu_fan.u, MB.cpu_fan.v), 4, 1, 2.54, { mat: MT.blanco, alto: 7 });
  MB.cha_fan.forEach((e, i) => header(`cha_fan${i}`, B(e.u, e.v), 4, 1, 2.54, { mat: MT.blanco, alto: 7, girado: e.u > 300 }));
  header('f_panel', B(MB.f_panel.u, MB.f_panel.v), 5, 2, 2.54, { alto: 7 });
  header('usb3', B(MB.usb3.u, MB.usb3.v), 10, 2, 2.0, { girado: true, mat: MT.usb3, alto: 9 });
  header('usbc', B(MB.usbc.u, MB.usbc.v), 6, 1, 1.5, { girado: true, alto: 7 });
  header('audio', B(MB.audio.u, MB.audio.v), 5, 2, 2.54, { alto: 7 });
  // el código Q (dos dígitos) junto a la pila
  { const p = B(300, 8); caja(16, 10, 2, MT.negro, p.x, p.y, zS + 1, madre); caja(12, 6, 0.4, MT.ledAmbar, p.x, p.y, zS + 2.2, madre); }

  // ================================================================= el CPU, el disipador y la RAM
  const cpu = pieza('cpu', { sale: [0, 0, 1], dist: 150, padre: madre });
  caja(72, 78, 2.5, MT.pcbVerde, pSk.x, pSk.y, zS + 6.5, cpu);
  caja(62, 70, 3.5, MT.plata, pSk.x, pSk.y, zS + 9.5, cpu);
  // la pasta térmica: una gota gris en el centro del CPU (solo se ve al armarla)
  const pasta = new THREE.Group(); pasta.userData.sale = V3(0, 0, 0); pasta.userData.pasta = true; cpu.add(pasta);
  cil(9, 1.2, std(0x9aa0a6, 0.5, 0.05), pSk.x, pSk.y, zS + 11.8, pasta, { eje: 'z', seg: 18 });
  pasta.visible = false;

  const ram = pieza('ram', { sale: [0, 0, 1], dist: 90, padre: madre });
  const dimms = dimmsV.map((v, k) => {
    const p = B(DM.u, v), g = new THREE.Group(); ram.add(g);
    g.userData.raiz = true; g.userData.dimm = k;
    caja(DM.largo, 1.2, DM.alto, MT.pcbVerde, p.x, p.y, zS + 4 + DM.alto / 2, g);
    // los chips de DRAM de los dos lados, el registro (RCD) al centro y el PMIC
    const chips = [];
    for (let k = 0; k < 10; k++) { const x = p.x - DM.largo / 2 + 8 + k * 12.2 + (k >= 5 ? 6 : 0); for (const s of [-1, 1]) chips.push([x, p.y + s * 1.2, zS + 4 + 17]); }
    copias(9.5, 1.2, 11, MT.chip, chips, g);
    caja(9, 1.4, 7, MT.chip, p.x, p.y + 1.2, zS + 4 + 12, g);
    copias(1.2, 1.3, 2.5, MT.oro, Array.from({ length: 30 }, (_, i) => [p.x - DM.largo / 2 + 4 + i * 4.3, p.y, zS + 5.5]), g);
    return g;
  });

  // ================================================================= el disco NVMe (debajo del disipador del chipset)
  const disco = pieza('disco', { sale: [0, 0, 1], dist: 110, padre: madre });
  { const p = B(MB.m2.u, MB.m2.v); caja(80, 22, 2.3, MT.negro, p.x, p.y, zS + 2.2, disco); copias(9, 11, 1.2, MT.chip, [[p.x - 22, p.y, zS + 3.9], [p.x - 4, p.y, zS + 3.9], [p.x + 14, p.y, zS + 3.9]], disco); caja(4, 22, 0.6, MT.oro, p.x + 41, p.y, zS + 2.2, disco); }

  // ================================================================= las dos GPUs
  const GP = M.gpu;
  const gpus = GP.ranuras.map((ranura, i) => {
    const id = `gpu${i + 1}`;
    const g = pieza(id, { sale: [0, i ? -0.35 : 0.35, 1], dist: 240, padre: madre });
    const yPcb = ySlot(ranura) + 2;                         // la tarjeta (su circuito) a la altura de la ranura
    const xa = xAtras, xf = xa - GP.largo;                 // de la placa de atrás a la punta
    const y0 = yPcb - GP.grueso, zA = zS + 3, zB2 = zA + GP.alto;
    const xm = (xa + xf) / 2, ym = (y0 + yPcb) / 2, zm = (zA + zB2) / 2;
    caja(GP.largo - 4, GP.grueso - 3, GP.alto - 8, MT.gpu, xm - 2, ym - 1.5, zm + 3, g);        // la carcasa
    caja(GP.largo - 4, 1.4, GP.alto - 8, MT.gpuCara, xm - 2, yPcb - 0.2, zm + 3, g);          // la placa de atrás (backplate)
    // el canto que se ve desde el lado abierto: negro con su franja plateada
    caja(GP.largo - 40, 5, 0.8, MT.plata, xm - 6, ym + 6, zm + 3 + (GP.alto - 8) / 2 + 0.4, g);
    caja(36, 9, 0.8, MT.gpuCara, xf + 30, ym - 6, zm + 3 + (GP.alto - 8) / 2 + 0.4, g);
    caja(80, 1.4, 6, MT.oro, B(MB.pcie.u0 + MB.pcie.largo / 2, 0).x, yPcb - 1, zS + 1, g);  // los contactos que entran en la ranura
    // la turbina: toma aire por la cara de abajo, cerca de la punta, y lo saca por la placa de atrás
    const turb = ventilador(72, 4, { marco: MT.gpu, aspa: MT.aspa, aspas: 11, rpm: 1100 });
    turb.rotation.x = Math.PI / 2; turb.position.set(xf + 52, y0 - 0.2, zm + 2); g.add(turb);
    // la placa de atrás, con sus 4 DisplayPort y la rejilla por donde sale el aire caliente
    caja(1.2, GP.grueso, GP.alto + 8, MT.plata, xa + 4, ym, zm + 2, g);
    copias(1.4, 6, 3.5, MT.negro, [0, 1, 2, 3].map((k) => [xa + 4.8, ym + (k % 2 ? 8 : -8), zA + 10 + Math.floor(k / 2) * 14]), g);
    caja(0.6, GP.grueso - 10, 64, MT.rejillaPlata, xa + 4.9, ym, zA + 74, g);                    // la rejilla perforada de la salida
    // el 12V-2x6 en la punta (según la guía de NVIDIA para la Max-Q): mira al frente del gabinete
    const c = conector(2, 6, 3, { alto: 8, mat: MT.negro });
    c.rotation.y = -Math.PI / 2; c.rotation.z = Math.PI / 2;
    const pc = V3(xf - 0.2, ym + 2, zB2 - 22); c.position.copy(pc); g.add(c);
    CONN[`${id}_12v`] = { p: pc.clone().add(V3(-8, 0, 0)), n: V3(-1, 0, 0), ca: V3(0, 0, 1), fa: V3(0, 1, 0), cols: 6, filas: 2, paso: 3 };
    // el tornillo que la sujeta al gabinete
    for (const dy of [-PASO / 2, PASO / 2]) cil(2.6, 6, MT.plata, xAtras + 11, ym + dy, zm + 58, g, { eje: 'x', seg: 10 });
    return g;
  });
  return { madre, B, pSk, pasta, tapaM2, LUZ, dimms, gpus, ySlot, PASO, zS, zB };
}

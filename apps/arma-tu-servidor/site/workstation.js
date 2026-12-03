// La escena 3D de «La workstation» (simulador 6): la misma torre del simulador 5 (torre.js, sobre motor3d.js),
// ahora sirviendo un modelo. Lo propio:
//   - las tarjetas: las dos de la torre (ranuras 1 y 5) y una copia en la ranura 3, para tener 1, 2 separadas (1 y 5),
//     2 pegadas (1 y 3) o 3 (1, 3 y 5); cada tarjeta se ve con su enfriamiento: la turbina de la Max-Q, dos
//     ventiladores abajo (la RTX 5090) o sin ventilador (la Server Edition, pasiva);
//   - un brillo por tarjeta según lo que le pasa a toda carga (verde bien, ámbar frena, rojo se apaga, gris sin luz) y
//     una etiqueta viva encima;
//   - el aire caliente que sale de cada una (puntitos: por la placa de atrás con turbina; hacia arriba, contra la de
//     arriba, con ventiladores; nada con la pasiva), con una sola llamada de dibujo;
//   - el camino de los datos entre las GPUs con tensor parallel: de una ranura al CPU y a la otra (PCIe, sin NVLink),
//     que se prende mientras se lee un prompt;
//   - el microondas en el mismo contacto de la pared, con su cable.
// No calcula nada: pinta lo que le pasa el panel (site/taller.js) con escena.taller().
import { crearEquipo3D } from './motor3d.js';
import { construir as construirTorre } from './torre.js';

export function crear(contenedor, D, opciones) { return crearEquipo3D(contenedor, D, opciones, construir); }

const COLOR = { bien: 0x2fb36d, frena: 0xe0a020, apaga: 0xd93a3a, sin_luz: 0x8a8f98 };
const CLASE = { bien: 'is-verde', frena: 'is-ambar', apaga: 'is-rojo', sin_luz: 'is-gris' };

function construir(K) {
  const { THREE, V3, MT, std, raiz, M, caja, cil, pieza, piezas, cordon, cables } = K;
  const cfg = construirTorre(K);
  const PASO = M.madre.pcie.paso, G = M.gabinete, MW = M.microondas;
  const X1 = G.largo / 2;
  // ================================================================= la tercera tarjeta: una copia de la de arriba, dos ranuras abajo
  const g1 = piezas.gpu1, g2 = piezas.gpu2;
  const g3 = g1.clone(true);
  g3.userData = { pieza: 'gpu1', sale: g1.userData.sale.clone() };
  g3.position.y -= 2 * PASO;
  g1.parent.add(g3);
  const todas = [g1, g3, g2];                 // de arriba abajo: ranuras 1, 3 y 5
  // la caja más grande de cada tarjeta (su carcasa): de ahí salen el brillo, los ventiladores y el aire
  const carcasa = (g) => { let mayor = null, vol = 0; for (const o of g.children) { if (!o.isMesh || !o.geometry.parameters) continue; const { width = 0, height = 0, depth = 0 } = o.geometry.parameters, v = width * height * depth; if (v > vol) { vol = v; mayor = o; } } return mayor; };
  const turbinas = todas.map((g) => { const l = []; g.traverse((o) => { if (o.userData.rotor && o.parent && o.parent !== g) l.push(o.parent); }); return l; });
  const matVent = std(0x1b1d22, 0.6, 0.1), matAro = std(0xb9bec7, 0.35, 0.8);
  const extras = todas.map((g) => {
    const c = carcasa(g), p = c.position, { width: L, height: A, depth: P } = c.geometry.parameters;
    // dos ventiladores abajo (la cara de abajo de la tarjeta), como una tarjeta de juego: un disco y su aro
    const vents = new THREE.Group();
    for (const dx of [-L * 0.25, L * 0.22]) {
      const d = new THREE.Mesh(new THREE.CylinderGeometry(P * 0.36, P * 0.36, 1.2, 24), matVent);
      d.position.set(p.x + dx, p.y - A / 2 - 0.8, p.z); vents.add(d);
      const a = new THREE.Mesh(new THREE.TorusGeometry(P * 0.37, 1.4, 6, 28), matAro);
      a.rotation.x = Math.PI / 2; a.position.set(p.x + dx, p.y - A / 2 - 1.2, p.z); vents.add(a);
    }
    vents.userData.solo = true; vents.traverse((o) => { o.userData.solo = true; });
    g.add(vents);
    // el brillo: una caja transparente sobre la carcasa
    const b = new THREE.Mesh(c.geometry.clone(), new THREE.MeshBasicMaterial({ color: COLOR.bien, transparent: true, opacity: 0.36, depthWrite: false }));
    b.position.copy(p); b.scale.set(1.03, 1.12, 1.06); b.userData.solo = true; b.visible = false; b.raycast = () => {};
    g.add(b);
    // la caja de la carcasa en coordenadas de la tarjeta (el motor junta después las cajas por material y esta se va)
    return { vents, brillo: b, min: V3(p.x - L / 2, p.y - A / 2, p.z - P / 2), max: V3(p.x + L / 2, p.y + A / 2, p.z + P / 2) };
  });
  // de la tarjeta al espacio de la escena (en mm)
  const enEscena = (g, v) => raiz.worldToLocal(g.localToWorld(v.clone()));
  const cajaDe = (i) => { const g = todas[i], x = extras[i]; return new THREE.Box3().setFromPoints([enEscena(g, x.min), enEscena(g, x.max)]); };

  // ================================================================= el microondas, en una mesita junto al contacto de la pared
  const micro = pieza('microondas', { sale: [0, 0, 1], dist: 140 });
  const mx = X1 + MW.x, mz = MW.z, yMesa = MW.mesa;
  caja(MW.ancho + 80, 18, MW.fondo + 60, std(0x8a6a4a, 0.8, 0.05), mx, yMesa - 9, mz, micro);                   // la mesa
  for (const [dx, dz] of [[-1, -1], [-1, 1], [1, -1], [1, 1]]) caja(16, yMesa - 18, 16, std(0x6b5238, 0.8, 0.05), mx + dx * (MW.ancho / 2 + 20), (yMesa - 18) / 2, mz + dz * (MW.fondo / 2 + 10), micro);
  caja(MW.ancho, MW.alto, MW.fondo, MT.blanco, mx, yMesa + MW.alto / 2, mz, micro);                            // el cuerpo
  caja(MW.ancho * 0.62, MW.alto * 0.7, 2, std(0x1b1d22, 0.2, 0.1), mx - MW.ancho * 0.12, yMesa + MW.alto / 2, mz + MW.fondo / 2 + 1, micro);   // la puerta
  const luzMicro = new THREE.Mesh(new THREE.BoxGeometry(MW.ancho * 0.6, MW.alto * 0.62, 1), new THREE.MeshBasicMaterial({ color: 0x2a2c31 }));
  luzMicro.position.set(mx - MW.ancho * 0.12, yMesa + MW.alto / 2, mz + MW.fondo / 2 + 2.2); micro.add(luzMicro);
  const pantallaMicro = new THREE.Mesh(new THREE.BoxGeometry(MW.ancho * 0.16, 22, 1), new THREE.MeshBasicMaterial({ color: 0x222428 }));
  pantallaMicro.position.set(mx + MW.ancho * 0.33, yMesa + MW.alto * 0.72, mz + MW.fondo / 2 + 1.5); micro.add(pantallaMicro);
  // su cable: de atrás del microondas al contacto de abajo (el de la torre va en el de arriba)
  const xC = X1 + 300;
  const matCableMicro = std(0x1b1b1f, 0.6, 0.05);
  cordon('cable_microondas', [V3(mx + MW.ancho / 2 - 40, yMesa + 40, mz - MW.fondo / 2), V3(mx + MW.ancho / 2 - 40, yMesa + 10, mz - MW.fondo / 2 - 40), V3(xC - 60, 60, mz - MW.fondo / 2 - 40), V3(xC - 40, 230, -60), V3(xC - 14, 232, 0)], 4, matCableMicro, { clavija: [12, 9, 20] });

  // ================================================================= el camino entre las GPUs: ranura → CPU → ranura (PCIe)
  const matCamino = new THREE.MeshBasicMaterial({ color: 0x47b8e0, transparent: true, opacity: 0.85, depthWrite: false });
  let camino = null;
  function ponerCamino(usadas) {
    if (camino) { camino.parent.remove(camino); camino.geometry.dispose(); camino = null; }
    if (usadas.length < 2) return;
    raiz.updateMatrixWorld(true);
    const cpu = raiz.worldToLocal(new THREE.Box3().setFromObject(piezas.cpu).getCenter(V3()));
    const pts = [];
    usadas.forEach((g, i) => {
      const c = cajaDe(todas.indexOf(g)).getCenter(V3());
      const contacto = V3(cpu.x + 40, c.y + 20, c.z - 30);
      if (i > 0) pts.push(V3(cpu.x, cpu.y - 30, cpu.z + 20));
      pts.push(contacto);
    });
    camino = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 40, 2.2, 6, false), matCamino);
    camino.userData.solo = true; camino.raycast = () => {};
    raiz.add(camino);
  }

  // ================================================================= el aire caliente: puntitos (una sola llamada de dibujo)
  const MAX = 120;
  const puntos = new THREE.InstancedMesh(new THREE.SphereGeometry(4, 6, 4), new THREE.MeshBasicMaterial({ color: 0xff8a50, transparent: true, opacity: 0.7, depthWrite: false }), MAX);
  puntos.count = 0; puntos.raycast = () => {}; puntos.frustumCulled = false; raiz.add(puntos);
  const m4 = new THREE.Matrix4();
  let soplan = [], t0 = 0, fase = 0;               // [{ boca, dir, abre }]
  function moverAire(ahora) {
    if (!soplan.length) return;
    const dt = t0 ? Math.min(0.1, (ahora - t0) / 1000) : 0; t0 = ahora; fase += dt;
    let n = 0;
    const POR = Math.floor(MAX / soplan.length);
    for (const s of soplan) for (let j = 0; j < POR && n < MAX; j++) {
      const u = ((j / POR) + fase * 0.5) % 1;
      const abre = (((j * 37) % 11) - 5) / 5;
      const p = s.boca.clone().addScaledVector(s.dir, u * s.largo).addScaledVector(s.abre, abre * u * 40);
      m4.makeTranslation(p.x, p.y, p.z); puntos.setMatrixAt(n++, m4);
    }
    puntos.count = n; puntos.instanceMatrix.needsUpdate = true;
  }

  // ================================================================= lo que pasa: lo manda el panel con taller()
  const ORDEN = { sola: [g1], separadas: [g1, g2], pegadas2: [g1, g3], pegadas3: [g1, g3, g2] };
  let marcar = null, vivasDe = null, ultimo = null, matCable12 = null;
  function aplicar(s) {
    ultimo = s;
    const clave = s.gpus === 1 ? 'sola' : s.gpus >= 3 ? 'pegadas3' : s.posicion === 'pegadas' ? 'pegadas2' : 'separadas';
    const usadas = ORDEN[clave];
    for (const g of todas) g.visible = usadas.includes(g);
    // el cable de corriente de la GPU 2 solo va con la tarjeta de la ranura 5
    if (cables.gpu2_12v) cables.gpu2_12v.grupo.visible = usadas.includes(g2);
    // el enfriamiento de cada tarjeta
    todas.forEach((g, i) => {
      for (const t of turbinas[i]) t.visible = s.enfriado === 'turbina';
      extras[i].vents.visible = s.enfriado === 'ventiladores';
      extras[i].brillo.visible = false;
    });
    // el brillo y la etiqueta de cada una
    raiz.updateMatrixWorld(true);
    const lista = usadas.map((g, i) => {
      const e = s.botado ? 'sin_luz' : (s.estados[i] || 'bien'), x = extras[todas.indexOf(g)];
      x.brillo.material.color.setHex(COLOR[e]); x.brillo.visible = true;
      const b = cajaDe(todas.indexOf(g));
      const c = V3((b.min.x + b.max.x) / 2, b.max.y, b.max.z);
      return { p: c.add(V3(-40, 6, 10)), texto: (s.etiquetas.gpus || [])[i] || '', clase: CLASE[e] };
    });
    // el contacto y el microondas
    lista.push({ p: V3(xC - 10, 360, 0), texto: s.etiquetas.contacto, clase: s.botado ? 'is-rojo' : s.veredicto === 'electricista' ? 'is-ambar' : s.veredicto === 'se_bota' ? 'is-rojo' : 'is-verde' });
    micro.visible = s.conMicro;
    cables.cable_microondas.grupo.visible = s.conMicro;
    luzMicro.material.color.setHex(s.microondas && !s.botado ? 0xffd27a : 0x2a2c31);
    pantallaMicro.material.color.setHex(s.botado ? 0x222428 : s.microondas ? 0x4aa3ff : 0x3a6f4a);
    if (s.conMicro && s.microondas) lista.push({ p: V3(mx, yMesa + MW.alto + 40, mz), texto: s.etiquetas.micro, clase: s.botado ? 'is-gris' : 'is-ambar' });
    vivasDe && vivasDe(lista);
    // el camino entre las GPUs (tensor parallel): se ve con 2 o más en TP, más fuerte mientras se lee un prompt
    ponerCamino(s.modo === 'tp' && !s.botado ? usadas : []);
    matCamino.opacity = s.leyendo ? 0.95 : 0.35;
    matCamino.color.setHex(s.leyendo ? 0xffb02e : 0x47b8e0);
    // el aire caliente: solo con carga (leyendo o escribiendo) y con luz
    soplan = [];
    if (s.carga && !s.botado) usadas.forEach((g, i) => {
      const e = s.estados[i];
      if (e === 'apaga') return;
      const b = cajaDe(todas.indexOf(g));
      const mn = b.min, mxv = b.max;
      if (s.enfriado === 'turbina') soplan.push({ boca: V3(mxv.x + 6, (mn.y + mxv.y) / 2, (mn.z + mxv.z) / 2), dir: V3(1, 0.15, 0).normalize(), abre: V3(0, 0.6, 1).normalize(), largo: 160 });
      else if (s.enfriado === 'ventiladores') soplan.push({ boca: V3((mn.x + mxv.x) / 2, mn.y - 4, (mn.z + mxv.z) / 2), dir: V3(0, 1, 0.08).normalize(), abre: V3(1, 0, 0.3).normalize(), largo: 2.4 * PASO + 40 });
    });
    if (!soplan.length) puntos.count = 0;
    marcar && marcar();
  }

  // ---------------------------------------------------------------- las vistas (las de la torre, más la del contacto)
  raiz.updateMatrixWorld(true);
  const vistas = {
    ...cfg.vistas,
    luz: { caja: [V3(X1 - 120, 0, Math.min(-200, mz - MW.fondo / 2 - 60)), V3(X1 + 320, Math.max(380, yMesa + MW.alto + 60), Math.max(220, mz + MW.fondo / 2 + 40))], dir: V3(1, 0.35, 0.55) },
  };
  const apiT = cfg.api;
  return {
    ...cfg,
    vistas,
    vistaInicial: 'gpus',
    armado: undefined,
    encuadre: [...cfg.encuadre],
    alGirar: (ahora) => { cfg.alGirar && cfg.alGirar(ahora); moverAire(ahora); },
    api: (ctx) => {
      marcar = ctx.marcarSucio; vivasDe = ctx.vivas;
      const base = apiT ? apiT(ctx) : {};
      if (ultimo) aplicar(ultimo);
      return Object.defineProperties(base, {
        taller: { enumerable: true, value: (s) => aplicar(s) },
        // para las pruebas: qué tarjetas se ven, de qué color brilla cada una y si se ve el camino
        estadoTaller: { enumerable: true, value: () => ({ visibles: todas.map((g) => g.visible), brillos: extras.map((x) => (x.brillo.visible ? '#' + x.brillo.material.color.getHexString() : null)), vents: extras.map((x) => x.vents.visible), camino: !!camino, aire: puntos.count, micro: micro.visible }) },
      });
    },
  };
}

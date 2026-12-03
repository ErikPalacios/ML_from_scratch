// La escena 3D de «La torre de dos GPUs»: una workstation de IA real, pieza por pieza y cable por cable, con three.js
// empaquetado en vendor/ (sin CDN: abre sin conexión). No inventa medidas: todas salen de content/equipos/torre.json
// (D.equipo.medidas, en milímetros, cada una con su fuente en la ficha). Lo que dibuja:
//   - el gabinete con sus tapas, la bandeja de la tarjeta madre con sus ojales, la cubierta de la fuente, los
//     ventiladores y las 9 ranuras de expansión;
//   - la tarjeta madre con el socket, los 8 zócalos de RAM, las 7 ranuras PCIe, los M.2, el chip de administración
//     (BMC) y cada conector en su lugar; el CPU con su disipador, la RAM, los discos, las dos GPUs y la fuente;
//   - cada cable hilo por hilo, del enchufe de la fuente al conector de la pieza, por detrás de la bandeja como en una
//     torre armada de verdad. Al elegir un cable, sus hilos toman el color de su función (12 V, tierra, sentido…).
// Las piezas se pueden despiezar (cada una sale en la dirección en que se instala), quitar las tapas y mirar desde
// seis vistas; con el mouse se gira y se acerca. Se dibuja solo cuando algo cambia o gira, y nunca fuera de pantalla.
import * as THREE from './vendor/three/three-0.170.0-2.min.js';

const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const facil = (u) => (u < 0.5 ? 2 * u * u : 1 - (-2 * u + 2) ** 2 / 2);
const ESCALA = 0.01;            // la escena va en milímetros; el mundo, en unidades de 10 cm

// Colores de los hilos por función (los de la norma ATX en los cables de colores; aquí se usan al elegir un cable)
const HILO = { v12: 0xF2C230, gnd: 0x1B1B1F, v5: 0xD8342C, v33: 0xF07D1A, v5sb: 0x8A4FD0, pson: 0x2E9E4F, pwrok: 0x9AA0A8, n12: 0x2F6FD6, nc: 0xE8E8E8, sen: 0x47B8E0, dat: 0x6FC3A0, pwm: 0x2F6FD6, tach: 0x2E9E4F, sw: 0xE8E8E8, led: 0x2E9E4F };

export function crearTorre(contenedor, D, { alTocar, quieto = false } = {}) {
  const EQ = D.equipo, M = EQ.medidas, TX = D.textos;
  const canvas = document.createElement('canvas');
  canvas.className = 'escena3d';
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: (window.devicePixelRatio || 1) < 2, alpha: true, powerPreference: 'low-power' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  renderer.setClearColor(0x000000, 0);
  contenedor.prepend(canvas);
  const capaHtml = document.createElement('div');
  capaHtml.className = 'escena3d__etiquetas';
  contenedor.appendChild(capaHtml);

  let sucio = true, cuadros = 0;
  const scene = new THREE.Scene();
  const camara = new THREE.PerspectiveCamera(30, 1, 0.05, 60);
  const raiz = new THREE.Group();
  raiz.scale.setScalar(ESCALA);
  scene.add(raiz);

  // ---------------------------------------------------------------- luz (se ajusta al tema claro u oscuro)
  const luzHemi = new THREE.HemisphereLight(0xffffff, 0x8088a8, 2.2);
  const luzSol = new THREE.DirectionalLight(0xffffff, 2.2);
  luzSol.position.set(4, 9, 7);
  const luzRelleno = new THREE.DirectionalLight(0xdfe6ff, 1.3);
  luzRelleno.position.set(-6, 3, -4);
  const luzLado = new THREE.DirectionalLight(0xffffff, 1.2);
  luzLado.position.set(1, 2, 9);
  scene.add(luzHemi, luzSol, luzRelleno, luzLado);
  let oscuro = false;
  function pintar() {
    const bg = new THREE.Color((getComputedStyle(document.documentElement).getPropertyValue('--tm-bg') || '#EDEFF7').trim());
    oscuro = bg.r + bg.g + bg.b < 1.2;
    luzHemi.intensity = oscuro ? 2.6 : 2.2;
    luzSol.intensity = oscuro ? 2.8 : 2.4;
    sucio = true;
  }

  // ---------------------------------------------------------------- materiales (colores reales de las piezas)
  // sin mapa de entorno, un metal de verdad se ve negro: el «metal» aquí es poco, y el brillo lo da la rugosidad
  const std = (color, rough = 0.6, metal = 0.1, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: Math.max(0.3, rough), metalness: Math.min(0.25, metal * 0.35), ...extra });
  const MT = {
    chapa: std(0x2b2f37, 0.55, 0.45),          // el acero negro del gabinete
    chapaIn: std(0x3a3f49, 0.7, 0.4),
    vidrio: std(0x9fb4c8, 0.05, 0.1, { transparent: true, opacity: 0.16, depthWrite: false }),
    filtro: std(0x2a2d33, 0.9, 0.1),
    pcb: std(0x2c3a33, 0.55, 0.1),             // la tarjeta madre (fibra de vidrio con máscara oscura)
    pcbVerde: std(0x1d5a3a, 0.5, 0.1),         // la RAM y el disco
    negro: std(0x121317, 0.55, 0.1),
    plastico: std(0x24262b, 0.5, 0.05),
    plasticoGris: std(0x8a8f98, 0.5, 0.05),
    blanco: std(0xe9e6df, 0.5, 0.05),
    alu: std(0xb9bec7, 0.35, 0.8),             // aluminio de los disipadores
    aluOsc: std(0x5a606a, 0.45, 0.7),
    cobre: std(0xc07a4a, 0.3, 0.9),
    oro: std(0xd4a640, 0.3, 0.9),
    chip: std(0x18191c, 0.35, 0.1),
    plata: std(0xd7d9dd, 0.25, 0.9),
    gpu: std(0x26282e, 0.4, 0.55),            // la carcasa de la GPU
    gpuCara: std(0x3d4047, 0.35, 0.75),
    goma: std(0x0f0f11, 0.9, 0.0),
    hueco: std(0x050506, 1, 0),
    ventilador: std(0x2b2d33, 0.6, 0.05),
    aspa: std(0x3a3d44, 0.55, 0.05),
    noctua: std(0x6b4a3c, 0.6, 0.05),          // las aspas marrones de Noctua
    noctuaMarco: std(0xd9c7b0, 0.6, 0.05),
    led: new THREE.MeshBasicMaterial({ color: 0x5ce08a }),
    ledAzul: new THREE.MeshBasicMaterial({ color: 0x4aa3ff }),
    ledAmbar: new THREE.MeshBasicMaterial({ color: 0xffb02e }),
    usb3: std(0x2f6fd6, 0.5, 0.05),
    malla: std(0x2e3138, 0.8, 0.3),
  };
  const matHilo = {};
  const hiloMat = (k) => (matHilo[k] ||= std(HILO[k] ?? 0x1b1b1f, 0.6, 0.05));
  const forro = std(0x16171b, 0.75, 0.05);     // el hilo negro de los cables modulares
  const conColores = std(0xffffff, 0.6, 0.05, { vertexColors: true });   // el mismo cable, con cada hilo del color de su función

  // ---------------------------------------------------------------- ayudantes de geometría
  // juntar muchas geometrías en una sola (una llamada de dibujo en vez de cientos). BufferGeometry y su atributo de
  // Float32 salen del prototipo de BoxGeometry, para no rehacer el paquete de three.js solo por ellas.
  const BufferGeometry = Object.getPrototypeOf(THREE.BoxGeometry);
  const Atributo = new THREE.BoxGeometry().attributes.position.constructor;
  function juntar(partes /* [{ g, m: Matrix4, color?: Color }] */) {
    const planas = partes.map(({ g, m, color }) => { const q = g.index ? g.toNonIndexed() : g.clone(); if (m) q.applyMatrix4(m); return { q, color }; });
    const n = planas.reduce((a, { q }) => a + q.attributes.position.count, 0);
    const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3), conColor = planas.some((p) => p.color), col = conColor ? new Float32Array(n * 3) : null;
    let o = 0;
    for (const { q, color } of planas) {
      const c = q.attributes.position.count;
      pos.set(q.attributes.position.array, o * 3); nor.set(q.attributes.normal.array, o * 3);
      if (col) for (let i = 0; i < c; i++) { col[(o + i) * 3] = color ? color.r : 0.1; col[(o + i) * 3 + 1] = color ? color.g : 0.1; col[(o + i) * 3 + 2] = color ? color.b : 0.1; }
      o += c; q.dispose();
    }
    const out = new BufferGeometry();
    out.setAttribute('position', new Atributo(pos, 3)); out.setAttribute('normal', new Atributo(nor, 3));
    if (col) out.setAttribute('color', new Atributo(col, 3));
    out.computeBoundingSphere(); out.computeBoundingBox();
    return out;
  }
  const tocables = [];
  const giratorios = [];                       // aspas de ventiladores: { obj, eje, rpm }
  const caja = (w, h, d, mat, x, y, z, padre) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat); m.position.set(x, y, z); padre.add(m); return m; };
  const cil = (r, h, mat, x, y, z, padre, { eje = 'y', seg = 20, r2 = r } = {}) => {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r2, h, seg), mat);
    if (eje === 'x') m.rotation.z = Math.PI / 2; else if (eje === 'z') m.rotation.x = Math.PI / 2;
    m.position.set(x, y, z); padre.add(m); return m;
  };
  // muchas copias de una misma caja (aletas, pines, chips): una sola llamada de dibujo
  function copias(w, h, d, mat, posiciones, padre) {
    const im = new THREE.InstancedMesh(new THREE.BoxGeometry(w, h, d), mat, posiciones.length);
    const m4 = new THREE.Matrix4();
    posiciones.forEach((p, i) => { m4.makeTranslation(p[0], p[1], p[2]); im.setMatrixAt(i, m4); });
    im.instanceMatrix.needsUpdate = true;
    padre.add(im);
    return im;
  }
  // una placa con agujeros (la bandeja con sus ojales, la cubierta de la fuente): un rectángulo extruido
  function placa(w, h, grosor, huecos, mat) {
    const s = new THREE.Shape();
    s.moveTo(-w / 2, -h / 2); s.lineTo(w / 2, -h / 2); s.lineTo(w / 2, h / 2); s.lineTo(-w / 2, h / 2); s.lineTo(-w / 2, -h / 2);
    for (const [cx, cy, hw, hh, r = 6] of huecos) {
      const p = new THREE.Path(), x0 = cx - hw / 2, y0 = cy - hh / 2, x1 = cx + hw / 2, y1 = cy + hh / 2, rr = Math.min(r, hw / 2, hh / 2);
      p.moveTo(x0 + rr, y0); p.lineTo(x1 - rr, y0); p.quadraticCurveTo(x1, y0, x1, y0 + rr); p.lineTo(x1, y1 - rr); p.quadraticCurveTo(x1, y1, x1 - rr, y1);
      p.lineTo(x0 + rr, y1); p.quadraticCurveTo(x0, y1, x0, y1 - rr); p.lineTo(x0, y0 + rr); p.quadraticCurveTo(x0, y0, x0 + rr, y0);
      s.holes.push(p);
    }
    const g = new THREE.ExtrudeGeometry(s, { depth: grosor, bevelEnabled: false, curveSegments: 4 });
    g.translate(0, 0, -grosor / 2);
    return new THREE.Mesh(g, mat);
  }
  // un ventilador: marco cuadrado, aro, cubo y aspas que giran. Mira hacia +z en su grupo.
  function ventilador(lado, grueso, { marco = MT.ventilador, aspa = MT.aspa, aspas = 7, rpm = 900 } = {}) {
    const g = new THREE.Group();
    const r = lado * 0.47, b = (lado - 2 * r) / 2 + 3;
    for (const [w, h, x, y] of [[lado, b, 0, lado / 2 - b / 2], [lado, b, 0, -lado / 2 + b / 2], [b, lado, lado / 2 - b / 2, 0], [b, lado, -lado / 2 + b / 2, 0]]) caja(w, h, grueso, marco, x, y, 0, g);
    const aro = new THREE.Mesh(new THREE.TorusGeometry(r, 2.2, 6, 40), marco); g.add(aro);
    cil(lado * 0.17, grueso * 0.8, marco, 0, 0, 0, g, { eje: 'z', seg: 24 });
    const rotor = new THREE.Group();
    rotor.userData.rotor = true;
    for (let k = 0; k < aspas; k++) {
      const a = new THREE.Mesh(new THREE.BoxGeometry(r * 0.78, lado * 0.16, 1.4), aspa);
      a.position.set(Math.cos((k / aspas) * Math.PI * 2) * r * 0.55, Math.sin((k / aspas) * Math.PI * 2) * r * 0.55, 0);
      a.rotation.z = (k / aspas) * Math.PI * 2; a.rotation.x = 0.5;
      rotor.add(a);
    }
    g.add(rotor);
    giratorios.push({ obj: rotor, rpm });
    // las 4 aspas del soporte (los brazos que sostienen el motor)
    return g;
  }
  // un conector: cuerpo con su rejilla de pines (filas × columnas al paso dado) y su seguro. Los pines miran a +z.
  function conector(filas, cols, paso, { alto = 12, mat = MT.blanco, seguro = true, pinMat = MT.hueco } = {}) {
    const g = new THREE.Group();
    const w = cols * paso + 2, h = filas * paso + 2;
    caja(w, h, alto, mat, 0, 0, alto / 2, g);
    const pos = [];
    for (let f = 0; f < filas; f++) for (let c = 0; c < cols; c++) pos.push([(c - (cols - 1) / 2) * paso, (f - (filas - 1) / 2) * paso, alto + 0.05]);
    copias(paso * 0.62, paso * 0.62, 0.2, pinMat, pos, g);
    if (seguro) caja(Math.min(5, w * 0.4), 1.6, alto * 0.7, mat, 0, h / 2 + 0.8, alto * 0.55, g);
    return g;
  }

  // ---------------------------------------------------------------- las piezas: grupos que se despiezan
  // cada pieza: su grupo, su lugar armado y la dirección (y distancia) en que sale al despiezar
  const piezas = {};
  function pieza(id, { sale = [0, 0, 1], dist = 120, padre = raiz } = {}) {
    const g = new THREE.Group();
    g.name = id;
    g.userData.pieza = id;
    g.userData.sale = V3(...sale).normalize().multiplyScalar(dist);
    padre.add(g);
    piezas[id] = g;
    return g;
  }
  const marcarTocable = (g) => { g.traverse((o) => { if (o.isMesh) tocables.push(o); }); };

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
  // la trasera con su recorte para el panel de la tarjeta madre, las ranuras de expansión y la fuente
  caja(PARED, G.alto, G.ancho, MT.chapaIn, X1, G.alto / 2, 0, gab).visible = false;    // la trasera se arma por partes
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
    if (!M.gpu.ranuras.some((s) => k === s || k === s + 1)) caja(1.2, PASO - 2, 22, MT.chapaIn, X1 - 2, y, zS + 60, gab);   // tapa ciega
  }
  // la trasera: la placa con el recorte del panel de puertos y el de la fuente
  caja(1.2, Y1 - (yT + 4), G.ancho - 16, MT.chapa, X1 - 0.6, (Y1 + yT + 4) / 2, 0, gab);
  caja(1.2, yT - 200 - (ySlot(G.ranuras) - 30), 40, MT.chapa, X1 - 0.6, (yT - 200 + ySlot(G.ranuras) - 30) / 2, Z1 - 30, gab);
  caja(1.2, ySlot(G.ranuras) - 30 - 100, G.ancho - 16, MT.chapa, X1 - 0.6, (ySlot(G.ranuras) - 30 + 100) / 2, 0, gab);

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

  // ================================================================= la tarjeta madre
  const madre = pieza('madre', { sale: [0, 0, 1], dist: 170 });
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
  const CONN = {};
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
  const DS = M.disipador;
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
    const xa = X1 - 10, xf = xa - GP.largo;                 // de la placa de atrás a la punta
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
    copias(1.4, 3, 24, MT.hueco, Array.from({ length: 5 }, (_, k) => [xa + 4.8, ym - 12 + k * 6, zA + 70]), g);
    // el 12V-2x6 en la punta (según la guía de NVIDIA para la Max-Q): mira al frente del gabinete
    const c = conector(2, 6, 3, { alto: 8, mat: MT.negro });
    c.rotation.y = -Math.PI / 2; c.rotation.z = Math.PI / 2;
    const pc = V3(xf - 0.2, ym + 2, zB2 - 22); c.position.copy(pc); g.add(c);
    CONN[`${id}_12v`] = { p: pc.clone().add(V3(-8, 0, 0)), n: V3(-1, 0, 0), ca: V3(0, 0, 1), fa: V3(0, 1, 0), cols: 6, filas: 2, paso: 3 };
    // el tornillo que la sujeta al gabinete
    for (const dy of [-PASO / 2, PASO / 2]) cil(2.6, 6, MT.plata, X1 + 1, ym + dy, zm + 58, g, { eje: 'x', seg: 10 });
    return g;
  });

  // ================================================================= el contacto de la pared (127 V) y el cable de red
  const contacto = pieza('contacto', { dist: 0 });
  { const x = X1 + 300; caja(2, 300, 360, MT.chapaIn, x + 6, 150, 0, contacto).material = std(0x8a8f98, 0.9, 0.0, { transparent: true, opacity: 0.25 });
    caja(4, 120, 72, MT.blanco, x, 300, 0, contacto);
    for (const y of [272, 328]) { caja(1, 9, 2.2, MT.hueco, x - 2.2, y + 4, -6, contacto); caja(1, 11, 2.2, MT.hueco, x - 2.2, y + 4, 6, contacto); cil(2.6, 1, MT.hueco, x - 2.2, y - 9, 0, contacto, { eje: 'x' }); } }
  marcarTocable(contacto);

  // ================================================================= los cables, hilo por hilo
  // Cada cable: una curva del conector de la pieza al enchufe de la fuente (u otra punta), y sus hilos en la misma
  // rejilla que los pines del conector, llevados a lo largo de la curva sin torcerse (transporte paralelo).
  const capaCables = new THREE.Group(); raiz.add(capaCables);
  const cables = {};                 // id → { grupo, hilos: [{ mesh, f }] }
  const zDet = Z0 + 14;              // detrás de la bandeja
  function curva(puntos) { return new THREE.CatmullRomCurve3(puntos, false, 'centripetal'); }
  function haz(id, puntos, { n0, ca, fa, cols, filas, paso, pines, r = 1.1, fin = null }) {
    const g = cables[id]?.grupo || new THREE.Group();
    if (!cables[id]) { g.userData.cable = id; capaCables.add(g); cables[id] = { grupo: g, hilos: [] }; }
    const cu = curva(puntos), largo = cu.getLength(), N = Math.max(24, Math.min(150, Math.round(largo / 8)));
    const P = cu.getSpacedPoints(N);
    const T = P.map((p, i) => P[Math.min(N, i + 1)].clone().sub(P[Math.max(0, i - 1)]).normalize());
    T[0].copy(n0);
    let a = ca.clone(), b = fa.clone();
    const A = [a.clone()], Bv = [b.clone()];
    for (let i = 1; i <= N; i++) {
      const q = new THREE.Quaternion().setFromUnitVectors(T[i - 1], T[i]);
      a.applyQuaternion(q); b.applyQuaternion(q); A.push(a.clone()); Bv.push(b.clone());
    }
    const tubos = [];
    pines.forEach((f, k) => {
      if (f === 'nc') return;
      const fila = Math.floor(k / cols), col = k % cols;
      const da = (col - (cols - 1) / 2) * paso, db = (fila - (filas - 1) / 2) * paso;
      const pts = P.map((p, i) => p.clone().addScaledVector(A[i], da).addScaledVector(Bv[i], db));
      tubos.push({ g: new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), N, r, 4, false), color: new THREE.Color(HILO[f] ?? 0x1b1b1f) });
      cables[id].hilos.push(f);
    });
    // todos los hilos del haz en un solo objeto: negro normalmente, de colores al elegir el cable
    const m = new THREE.Mesh(juntar(tubos), forro);
    m.userData.cable = id; m.userData.colores = true; g.add(m); tocables.push(m);
    // las dos clavijas del cable (la que entra en la pieza y la del otro lado), también juntas
    const clavija = (p, t, aa, bb) => {
      const w = cols * paso + 1.6, h = filas * paso + 1.6;
      const basis = new THREE.Matrix4().makeBasis(aa.clone().normalize(), bb.clone().normalize(), t.clone().normalize());
      basis.setPosition(p.clone().addScaledVector(t, 6.5));
      return { g: new THREE.BoxGeometry(w, h, 13), m: basis };
    };
    const ks = [clavija(P[0], T[0], A[0], Bv[0])];
    if (fin) ks.push(clavija(P[N], T[N].clone().negate(), A[N], Bv[N]));
    const k = new THREE.Mesh(juntar(ks), MT.plastico); k.userData.cable = id; g.add(k); tocables.push(k);
    return g;
  }
  // un cable redondo de una sola pieza (el de corriente, el de red, el USB-C, el de audio)
  function cordon(id, puntos, r, mat) {
    const g = cables[id]?.grupo || new THREE.Group();
    if (!cables[id]) { g.userData.cable = id; capaCables.add(g); cables[id] = { grupo: g, hilos: [] }; }
    const cu = curva(puntos), N = Math.max(30, Math.min(160, Math.round(cu.getLength() / 8)));
    const m = new THREE.Mesh(new THREE.TubeGeometry(cu, N, r, 8, false), mat);
    m.userData.cable = id; g.add(m); tocables.push(m); cables[id].hilos.push(null);
    cables[id].puntas = [puntos[0].clone(), puntos[puntos.length - 1].clone()];
    for (const [p, q] of [[puntos[0], puntos[1]], [puntos[puntos.length - 1], puntos[puntos.length - 2]]]) {
      const t = q.clone().sub(p).normalize(), k = new THREE.Mesh(new THREE.BoxGeometry(r * 3.2, r * 3.2, 18), mat);
      k.quaternion.setFromUnitVectors(V3(0, 0, 1), t); k.position.copy(p).addScaledVector(t, 9); k.userData.cable = id; g.add(k); tocables.push(k);
    }
    return g;
  }
  const PINES = Object.fromEntries(EQ.cables.map((c) => [c.id, c]));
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

  // ================================================================= las piezas que se tocan
  for (const id of ['madre', 'cpu', 'disipador', 'ram', 'disco', 'io', 'bmc', 'panel', 'gpu1', 'gpu2']) marcarTocable(piezas[id]);
  marcarTocable(gab);
  // a qué pieza pertenece un objeto: la pieza más cercana hacia arriba
  const piezaDe = (o) => { while (o) { if (o.userData.pieza) return o.userData.pieza; o = o.parent; } return null; };
  const esPasta = (o) => { while (o) { if (o.userData.pasta) return true; o = o.parent; } return false; };
  const cableDe = (o) => { while (o) { if (o.userData.cable) return o.userData.cable; o = o.parent; } return null; };

  // ---------------------------------------------------------------- juntar las piezas: una llamada de dibujo por material
  // Cada «raíz» (una pieza, un grupo que se despieza aparte o el rotor de un ventilador) junta sus cajas del mismo
  // material en un solo objeto, en sus coordenadas. Las tapas y las copias (aletas, pines) se quedan como están.
  tapaIzq.userData.solo = true; tapaDer.userData.solo = true;
  {
    raiz.updateMatrixWorld(true);
    const esRaiz = (o) => o.userData.pieza || o.userData.sale || o.userData.rotor || o.userData.raiz;
    const raices = new Map();
    raiz.traverse((o) => {
      if (!o.isMesh || o.isInstancedMesh || o.userData.solo || o.userData.cable) return;
      let r = o.parent; while (r && r !== raiz && !esRaiz(r)) r = r.parent;
      if (!r || r === raiz) return;
      if (!raices.has(r)) raices.set(r, new Map());
      const porMat = raices.get(r);
      if (!porMat.has(o.material)) porMat.set(o.material, []);
      porMat.get(o.material).push(o);
    });
    for (const [r, porMat] of raices) {
      const inv = r.matrixWorld.clone().invert();
      for (const [material, lista] of porMat) {
        if (lista.length < 2) continue;
        const m = new THREE.Mesh(juntar(lista.map((o) => ({ g: o.geometry, m: inv.clone().multiply(o.matrixWorld) }))), material);
        r.add(m);
        for (const o of lista) { o.parent.remove(o); o.geometry.dispose(); }
      }
    }
    tocables.length = 0;
    raiz.traverse((o) => { if (o.isMesh) tocables.push(o); });
  }

  // ---------------------------------------------------------------- lo que se mueve al despiezar
  const moviles = [];
  raiz.traverse((o) => { if (o.userData.sale && o !== raiz) moviles.push({ o, base: o.position.clone(), sale: o.userData.sale, off: V3(), meta: V3() }); });
  let kDesp = 0, kDespVer = 0, verCables = true, tapasPuestas = false;
  let arm = null;                    // al armar: la vista de armado.js ({ piezas, cables, actual }); al recorrer, null
  // el despiece: cada pieza sale DESPIECE veces su distancia; con las piezas fuera, el gabinete se vuelve transparente
  const DESPIECE = 2;
  let gabTransp = false;
  function aplicarDespiece() {
    for (const m of moviles) m.o.position.copy(m.base).addScaledVector(m.sale, kDespVer * DESPIECE).add(m.off);
    capaCables.visible = arm ? true : verCables && kDespVer < 0.02;
    const t = !arm && kDespVer > 0.02;
    if (t !== gabTransp) { gabTransp = t; pintarSeleccion(); }
    sucio = true;
  }
  // encuadrar todo lo despiezado (al soltar el control), desde donde se está mirando
  function encuadrarDespiece() {
    if (arm || kDesp < 0.05) { if (!arm && kDesp < 0.05 && vista === null) ponerVista('abierta'); return; }
    const antes = kDespVer; kDespVer = kDesp; aplicarDespiece(); raiz.updateMatrixWorld(true);
    const b = new THREE.Box3();
    for (const id of ['gabinete', 'madre', 'fuente', 'ventiladores']) b.expandByObject(piezas[id]);
    kDespVer = antes; aplicarDespiece();
    // desde una vista fija, se mira de frente y de lado: las piezas salen hacia la tapa abierta y así se separan a lo ancho
    const dir = vista !== null ? V3(-0.8, 0.45, 0.85) : camara.position.clone().sub(mira);
    irA(destinoCaja(b.min, b.max, dir));
    vista = null;
  }
  function aplicarTapas() { tapaIzq.visible = tapasPuestas; tapaDer.visible = tapasPuestas; panel.visible = true; sucio = true; }

  // ---------------------------------------------------------------- elegir: lo demás se vuelve transparente
  const fantasmas = new Map();
  const fantasma = (m) => { if (!fantasmas.has(m)) { const f = m.clone(); f.transparent = true; f.opacity = 0.09; f.depthWrite = false; fantasmas.set(m, f); } return fantasmas.get(m); };
  const todos = [];
  raiz.traverse((o) => { if (o.isMesh) { o.userData.m0 = o.material; todos.push(o); } });
  let sel = null;
  const vidriosGab = new Map();
  const vidrioGab = (m) => { if (!vidriosGab.has(m)) { const f = m.clone(); f.transparent = true; f.opacity = 0.14; f.depthWrite = false; vidriosGab.set(m, f); } return vidriosGab.get(m); };
  const esGab = (o) => o !== tapaIzq && !cableDe(o) && ['gabinete', 'panel'].includes(piezaDe(o));
  function pintarSeleccion() {
    for (const o of todos) {
      const base = gabTransp && esGab(o) ? vidrioGab(o.userData.m0) : o.userData.m0;
      if (!sel) { o.material = base; continue; }
      const mio = sel.tipo === 'pieza' ? (piezaDe(o) === sel.id && !cableDe(o)) : cableDe(o) === sel.id;
      const vidrio = o === tapaIzq;
      o.material = mio ? (sel.tipo === 'cable' && o.userData.colores ? conColores : base) : vidrio ? o.userData.m0 : fantasma(o.userData.m0);
    }
    sucio = true;
  }
  function cajaDe(s) {
    const b = new THREE.Box3();
    raiz.updateMatrixWorld(true);
    for (const o of todos) {
      const mio = s.tipo === 'pieza' ? (piezaDe(o) === s.id && !cableDe(o)) : cableDe(o) === s.id;
      if (mio && o.visible) b.expandByObject(o);
    }
    return b.isEmpty() ? null : b;
  }

  // ---------------------------------------------------------------- etiquetas HTML (nítidas a cualquier tamaño)
  const etiqueta = (cls) => { const d = document.createElement('span'); d.className = `etq ${cls}`; d.hidden = true; capaHtml.appendChild(d); return d; };
  const etqSel = etiqueta('etq--parte etq--sel'), etqHover = etiqueta('etq--parte');
  let ancho = 1, alto = 1;
  const proyectar = (v) => { const p = v.clone().project(camara); return { x: (p.x * 0.5 + 0.5) * ancho, y: (-p.y * 0.5 + 0.5) * alto, dentro: p.z < 1 && Math.abs(p.x) < 1.05 && Math.abs(p.y) < 1.05 }; };
  const ponerEtq = (el, v) => { const p = proyectar(v); el.style.transform = `translate(${p.x.toFixed(1)}px, ${p.y.toFixed(1)}px) translate(-50%, -120%)`; el.hidden = !p.dentro; };
  let puntoSel = null, puntoHover = null;
  const nombreDe = (s) => (s.tipo === 'pieza' ? TX.piezas[s.id] : TX.cables[s.id]) || s.id;

  // ---------------------------------------------------------------- la cámara: vistas, órbita y enfoque
  const MM = (x, y, z) => V3(x * ESCALA, y * ESCALA, z * ESCALA);
  const VISTAS = {
    abierta: { caja: [MM(xR - MB.fondo - 40, 0, Z0), MM(X1 + 10, Y1, Z1)], dir: V3(0.42, 0.22, 1) },
    frente: { caja: [MM(X0 - 10, -10, Z0), MM(X1, Y1 + 10, Z1)], dir: V3(-1, 0.32, 0.5) },
    atras: { caja: [MM(X1 - 160, -10, Z0), MM(X1 + 310, Y1, Z1)], dir: V3(1, 0.22, 0.6) },
    madre: { caja: [MM(xR - 300, yT - 180, zS), MM(xR + 10, yT + 20, zS + 170)], dir: V3(0.15, 0.25, 1) },
    gpus: { caja: [MM(X1 - 300, ySlot(GP.ranuras[1]) - 45, zS), MM(X1 + 5, ySlot(GP.ranuras[0]) + 10, zS + 115)], dir: V3(-0.32, 0.28, 1) },
    bandeja: { caja: [MM(X0, YC, Z0), MM(X1, Y1, Z1)], dir: V3(0.35, 0.22, -1) },
  };
  let vista = 'abierta';
  const mira = V3(0, 3, 0);
  let tween = null, margen = { izq: 0, der: 0, arr: 0, aba: 0 };
  function desplazar0(cam) {
    cam.aspect = ancho / alto;
    const ox = (margen.der - margen.izq) / 2, oy = (margen.aba - margen.arr) / 2;
    if (ox || oy) cam.setViewOffset(ancho, alto, ox, oy, ancho, alto); else cam.clearViewOffset();
    cam.updateProjectionMatrix();
  }
  function destinoCaja(a, b, dirIn) {
    const centro = a.clone().add(b).multiplyScalar(0.5), dir = dirIn.clone().normalize();
    const esquinas = [];
    for (const x of [a.x, b.x]) for (const y of [a.y, b.y]) for (const z of [a.z, b.z]) esquinas.push(V3(x, y, z));
    const prueba = new THREE.PerspectiveCamera(camara.fov, camara.aspect, 0.01, 200);
    desplazar0(prueba);
    const x0 = -1 + (2 * margen.izq) / ancho, x1 = 1 - (2 * margen.der) / ancho, y0 = -1 + (2 * margen.aba) / alto, y1 = 1 - (2 * margen.arr) / alto;
    const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, hx = ((x1 - x0) / 2) * 0.92, hy = ((y1 - y0) / 2) * 0.88;
    const cabe = (d) => {
      prueba.position.copy(centro).addScaledVector(dir, d); prueba.lookAt(centro); prueba.updateMatrixWorld();
      return esquinas.every((q) => { const p = q.clone().project(prueba); return Math.abs(p.x - cx) <= hx && Math.abs(p.y - cy) <= hy && p.z < 1; });
    };
    let lo = 0.3, hi = 60;
    for (let i = 0; i < 30; i++) { const m = (lo + hi) / 2; if (cabe(m)) hi = m; else lo = m; }
    return { pos: centro.clone().addScaledVector(dir, hi), mira: centro };
  }
  function irA(d, animar = true) {
    if (!animar || quieto) { camara.position.copy(d.pos); mira.copy(d.mira); camara.lookAt(mira); sucio = true; return; }
    tween = { p0: camara.position.clone(), m0: mira.clone(), p1: d.pos, m1: d.mira, t0: performance.now(), dur: 750 };
    sucio = true;
  }
  function ponerVista(nombre, animar = true) {
    if (!VISTAS[nombre]) return;
    vista = nombre;
    const v = VISTAS[nombre];
    irA(destinoCaja(v.caja[0], v.caja[1], v.dir), animar);
  }
  function moverCamara(ahora) {
    if (!tween) return;
    const u = Math.min(1, (ahora - tween.t0) / tween.dur), k = facil(u);
    camara.position.lerpVectors(tween.p0, tween.p1, k); mira.lerpVectors(tween.m0, tween.m1, k); camara.lookAt(mira);
    if (u >= 1) tween = null;
    sucio = true;
  }
  function medir(animar = false) {
    const r = contenedor.getBoundingClientRect();
    ancho = Math.max(1, Math.round(r.width)); alto = Math.max(1, Math.round(r.height));
    renderer.setSize(ancho, alto, false);
    desplazar0(camara);
    if (vista) ponerVista(vista, animar); else sucio = true;
  }
  function margenes(m) {
    const n = { izq: Math.round(m.izq || 0), der: Math.round(m.der || 0), arr: Math.round(m.arr || 0), aba: Math.round(m.aba || 0) };
    if (n.izq === margen.izq && n.der === margen.der && n.arr === margen.arr && n.aba === margen.aba) return;
    margen = n; medir(true);
  }
  function girar(dx, dy) {
    const o = camara.position.clone().sub(mira), r = o.length();
    let theta = Math.atan2(o.x, o.z), phi = Math.acos(Math.min(1, Math.max(-1, o.y / r)));
    theta -= dx * 0.006; phi = Math.min(2.4, Math.max(0.12, phi - dy * 0.006));
    camara.position.set(mira.x + r * Math.sin(phi) * Math.sin(theta), mira.y + r * Math.cos(phi), mira.z + r * Math.sin(phi) * Math.cos(theta));
    camara.lookAt(mira); vista = null; sucio = true;
  }
  function desplazar(dx, dy) {
    const r = camara.position.distanceTo(mira), k = r * 0.0016;
    const der = V3().setFromMatrixColumn(camara.matrixWorld, 0), arr = V3().setFromMatrixColumn(camara.matrixWorld, 1);
    const d = der.multiplyScalar(-dx * k).add(arr.multiplyScalar(dy * k));
    camara.position.add(d); mira.add(d); vista = null; sucio = true;
  }
  function acercar(factor) {
    const o = camara.position.clone().sub(mira), r = Math.min(30, Math.max(0.25, o.length() * factor));
    camara.position.copy(mira).add(o.setLength(r)); vista = null; sucio = true;
  }

  // ---------------------------------------------------------------- el mouse: girar, mover, acercar y tocar
  const ray = new THREE.Raycaster(), puntero = new THREE.Vector2();
  let abajo = null, arrastre = null;
  function tocado(ev) {
    const r = canvas.getBoundingClientRect();
    puntero.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(puntero, camara);
    if (arm && golpe.visible) { const g = ray.intersectObject(golpe, false)[0]; if (g) return { s: { tipo: 'armar' }, p: g.point.clone().divideScalar(ESCALA) }; }
    const hit = ray.intersectObjects(tocables, false).find((h) => h.object.visible && h.object.material.opacity > 0.5 && (!h.object.parent || visibleArriba(h.object)));
    if (!hit) return null;
    const c = cableDe(hit.object);
    if (c) return { s: { tipo: 'cable', id: c }, p: hit.point.clone().divideScalar(ESCALA) };
    const p = piezaDe(hit.object);
    return p ? { s: { tipo: 'pieza', id: p }, p: hit.point.clone().divideScalar(ESCALA) } : null;
  }
  const visibleArriba = (o) => { while (o) { if (!o.visible) return false; o = o.parent; } return true; };
  canvas.addEventListener('pointerdown', (ev) => {
    abajo = { x: ev.clientX, y: ev.clientY };
    if (ev.pointerType === 'mouse') { arrastre = { x: ev.clientX, y: ev.clientY, mover: ev.button === 2 || ev.shiftKey, movio: false }; canvas.setPointerCapture(ev.pointerId); }
  });
  let ultimoHover = 0;
  canvas.addEventListener('pointermove', (ev) => {
    if (arrastre) {
      const dx = ev.clientX - arrastre.x, dy = ev.clientY - arrastre.y;
      if (!arrastre.movio && Math.hypot(ev.clientX - abajo.x, ev.clientY - abajo.y) < 5) return;
      arrastre.movio = true; arrastre.x = ev.clientX; arrastre.y = ev.clientY; tween = null;
      if (arrastre.mover || ev.shiftKey) desplazar(dx, dy); else girar(dx, dy);
      canvas.classList.add('is-arrastra');
      etqHover.hidden = true;
      return;
    }
    if (ev.pointerType !== 'mouse') return;
    const ahora = performance.now();
    if (ahora - ultimoHover < 60) return;
    ultimoHover = ahora;
    const t = tocado(ev);
    puntoHover = t && !(sel && t.s.tipo === sel.tipo && t.s.id === sel.id) ? t : null;
    if (puntoHover) etqHover.textContent = nombreDe(puntoHover.s);
    sucio = true;
  });
  canvas.addEventListener('pointerleave', () => { puntoHover = null; etqHover.hidden = true; });
  const soltar = () => { arrastre = null; canvas.classList.remove('is-arrastra'); };
  canvas.addEventListener('pointercancel', soltar);
  canvas.addEventListener('lostpointercapture', soltar);
  canvas.addEventListener('contextmenu', (ev) => ev.preventDefault());
  canvas.addEventListener('wheel', (ev) => { ev.preventDefault(); tween = null; acercar(Math.exp(ev.deltaY * (ev.deltaMode === 1 ? 0.05 : 0.0015))); }, { passive: false });
  canvas.addEventListener('dblclick', () => ponerVista('abierta'));
  canvas.addEventListener('pointerup', (ev) => {
    if (!abajo || Math.hypot(ev.clientX - abajo.x, ev.clientY - abajo.y) > 8) return;
    const t = tocado(ev);
    if (arm) { if (t && t.s.tipo === 'armar' && alTocar) alTocar(t.s); return; }
    if (!t) { if (sel && alTocar) alTocar(null); return; }
    if (alTocar) alTocar(t.s);
    puntoSel = t.p;
    elegir(t.s, { enfocar: false, punto: t.p });
  });

  function elegir(s, { enfocar = true, punto = null } = {}) {
    sel = s ? { tipo: s.tipo, id: s.id } : null;
    pintarSeleccion();
    etqSel.hidden = !sel;
    if (!sel) { puntoSel = null; return; }
    etqSel.textContent = nombreDe(sel);
    const b = cajaDe(sel);
    puntoSel = punto || (b ? b.getCenter(V3()).divideScalar(ESCALA) : null);
    if (enfocar && b) {
      const dir = camara.position.clone().sub(mira);
      // las piezas de detrás de la bandeja y los cables se miran desde donde se ven
      irA(destinoCaja(b.min.clone().addScalar(-0.15), b.max.clone().addScalar(0.15), dir.lengthSq() ? dir : V3(0.4, 0.3, 1)));
      vista = null;
    }
  }


  // ================================================================= «Ármala»: las piezas empiezan fuera y entran en orden
  // La vista sale de armado.js: qué piezas están puestas, qué cables conectados (o a medias) y cuál es el paso actual.
  // La tarjeta madre se arma fuera del gabinete (frente a la tapa abierta) y luego entra a sus postes; la pieza del paso
  // actual espera fuera, en la dirección por la que se instala, y un marco azul marca dónde va. Tocarla (o el marco)
  // hace el paso. Las piezas que faltan no se ven. Al encender, solo giran los ventiladores que tienen energía.
  const movilDe = new Map(moviles.map((m) => [m.o, m]));
  const OBJ = { cpu: piezas.cpu, pasta, disipador: piezas.disipador, ram: piezas.ram, disco: piezas.disco, madre: piezas.madre, fuente: piezas.fuente, gpu1: piezas.gpu1, gpu2: piezas.gpu2 };
  const FUERA_MADRE = V3(-560, -170, 250);      // sobre «la mesa»: delante y a un lado del gabinete
  const DIMM_4 = { '4bien': [0, 1, 4, 5], '4mal': [0, 1, 2, 3] };     // letras aproximadas: A1–D1 arriba, E1–H1 abajo
  const GIRA = { fuente: 'fuente', ventiladores: 'cha', disipador: 'cpu', gpu1: 'gpu1', gpu2: 'gpu2', madre: 'chipset' };
  for (const g of giratorios) g.pieza = piezaDe(g.obj);
  let encendida = null, intento = null;
  const capaMarcas = new THREE.Group(); raiz.add(capaMarcas);
  const matMarca = new THREE.MeshBasicMaterial({ color: 0x3d7bff, transparent: true, opacity: 0.9, depthTest: false });
  const matFalla = new THREE.MeshBasicMaterial({ color: 0xff3b30, transparent: true, opacity: 0.95, depthTest: false });
  const golpe = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial({ visible: false }));
  golpe.visible = false; raiz.add(golpe);
  const enMm = (b) => new THREE.Box3(b.min.clone().divideScalar(ESCALA), b.max.clone().divideScalar(ESCALA));
  // las 12 aristas de una caja (en mm), en un solo objeto que se dibuja encima de todo
  function marco(b, mat) {
    const sz = b.getSize(V3()), c = b.getCenter(V3()), t = Math.max(1.2, Math.min(3, sz.length() / 120)), partes = [];
    for (const eje of ['x', 'y', 'z']) for (const a of [-0.5, 0.5]) for (const bb of [-0.5, 0.5]) {
      const d = eje === 'x' ? [sz.x + t, t, t, 0, a * sz.y, bb * sz.z] : eje === 'y' ? [t, sz.y + t, t, a * sz.x, 0, bb * sz.z] : [t, t, sz.z + t, a * sz.x, bb * sz.y, 0];
      partes.push({ g: new THREE.BoxGeometry(d[0], d[1], d[2]), m: new THREE.Matrix4().makeTranslation(c.x + d[3], c.y + d[4], c.z + d[5]) });
    }
    const m = new THREE.Mesh(juntar(partes), mat); m.renderOrder = 10; capaMarcas.add(m); return m;
  }
  function limpiarMarcas() { for (const m of [...capaMarcas.children]) { capaMarcas.remove(m); m.geometry.dispose(); } }
  // dónde se conecta un cable: su conector en la tarjeta (o en la GPU), o la punta del cordón
  function cajaConector(id) {
    const c = CONN[id] || CONN[`${id}0`], b = new THREE.Box3();
    if (c) {
      const w = (c.cols * c.paso) / 2 + 3, h = (c.filas * c.paso) / 2 + 3;
      for (const sa of [-w, w]) for (const sb of [-h, h]) for (const sn of [-4, 16]) b.expandByPoint(c.p.clone().addScaledVector(c.ca, sa).addScaledVector(c.fa, sb).addScaledVector(c.n, sn));
      return b;
    }
    const pt = cables[id] && cables[id].puntas && cables[id].puntas[id === 'corriente' ? 1 : 0];
    return pt ? new THREE.Box3(pt.clone().addScalar(-12), pt.clone().addScalar(12)) : null;
  }
  // la caja (en mm) de una pieza, ya en el lugar que le toca según las metas
  function cajaPieza(id) {
    const o = OBJ[id], b = new THREE.Box3();
    o.updateMatrixWorld(true);
    o.traverse((m) => { if (m.isMesh && !m.userData.solo && (id === 'pasta' ? esPasta(m) : piezaDe(m) === (id === 'pasta' ? 'cpu' : id) && !esPasta(m))) b.expandByObject(m); });
    return b.isEmpty() ? null : enMm(b);
  }
  // calcula con las posiciones finales (las metas), sin esperar la animación
  function conMetas(fn, sinOff = null) {
    const antes = moviles.map((m) => m.off.clone());
    for (const m of moviles) m.off.copy(m.o === sinOff ? V3() : m.meta);
    aplicarDespiece(); raiz.updateMatrixWorld(true);
    const r = fn();
    moviles.forEach((m, i) => m.off.copy(antes[i])); aplicarDespiece();
    return r;
  }
  const brillos = new Map();
  const brillo = (m) => { if (!brillos.has(m)) { const f = m.clone(); if (f.emissive) { f.emissive = new THREE.Color(0x3d7bff); f.emissiveIntensity = 0.35; } brillos.set(m, f); } return brillos.get(m); };
  let destino = null;               // { caja: lo que hay que mirar, dir }
  function aplicarArmado(v) {
    arm = v;
    limpiarMarcas(); golpe.visible = false; destino = null;
    if (!v) {
      for (const m of moviles) { m.meta.set(0, 0, 0); if (quieto) m.off.set(0, 0, 0); }
      for (const o of Object.values(OBJ)) o.visible = true;
      pasta.visible = false;
      for (const d of dimms) d.visible = true;
      for (const c of Object.values(cables)) { c.grupo.visible = true; c.grupo.position.set(0, 0, 0); }
      for (const l of Object.values(LUZ)) l.visible = false;
      for (const o of todos) o.material = o.userData.m0;
      encendida = null; intento = null; capaIntento.visible = false;
      aplicarDespiece(); return;
    }
    if (sel) { sel = null; pintarSeleccion(); etqSel.hidden = true; }
    kDesp = 0; kDespVer = 0;
    const P = v.piezas, actual = v.actual, idAct = actual && !actual.cable ? actual.id : null;
    // las metas: la tarjeta fuera hasta su paso; la pieza actual, fuera por donde se instala
    for (const m of moviles) m.meta.set(0, 0, 0);
    if (P.madre !== 'ok') movilDe.get(piezas.madre).meta.copy(FUERA_MADRE);
    if (idAct) {
      const m = movilDe.get(OBJ[idAct]);
      const d = m.sale.lengthSq() ? m.sale.clone().setLength(Math.min(m.sale.length(), idAct === 'disipador' ? 220 : idAct === 'fuente' ? 260 : 150)) : V3(0, 0, 45);
      m.meta.copy(d);
      if (idAct === 'disco') movilDe.get(tapaM2).meta.copy(tapaM2.userData.sale);
    }
    // qué se ve
    for (const [id, o] of Object.entries(OBJ)) if (id !== 'madre') o.visible = id === idAct || (P[id] && P[id] !== 'no');
    piezas.madre.visible = true;
    pasta.visible = idAct === 'pasta' || (P.pasta && P.pasta !== 'no' && P.disipador === 'no');
    const solo = DIMM_4[P.ram];
    dimms.forEach((d, k) => { d.visible = !solo || solo.includes(k); });
    for (const [id, c] of Object.entries(cables)) {
      const e = v.cables[id] || 'no';
      c.grupo.visible = e === 'si' || e === 'medio';
      const cn = CONN[id] || CONN[`${id}0`];
      c.grupo.position.set(0, 0, 0);
      if (e === 'medio' && cn) c.grupo.position.addScaledVector(cn.n, 5);
    }
    const conCorriente = v.cables.corriente === 'si';
    LUZ.pcie8.visible = conCorriente && v.cables.pcie8a !== 'si';
    LUZ.eps.visible = conCorriente && (v.cables.eps1 !== 'si' || v.cables.eps2 !== 'si');
    // la pieza actual brilla; lo demás, normal
    for (const o of todos) o.material = idAct && (idAct === 'pasta' ? esPasta(o) : piezaDe(o) === idAct && !esPasta(o)) && !cableDe(o) ? brillo(o.userData.m0) : o.userData.m0;
    // el marco de destino y la caja que se puede tocar
    if (actual) conMetas(() => {
      const meta = actual.cable ? cajaConector(actual.cable) : conMetas(() => cajaPieza(idAct), OBJ[idAct]);
      const aqui = actual.cable ? meta : cajaPieza(idAct);
      if (meta) {
        marco(meta.clone().expandByScalar(actual.cable ? 1 : 3), matMarca);
        const u = meta.clone().union(aqui || meta).expandByScalar(actual.cable ? 10 : 4);
        golpe.position.copy(u.getCenter(V3())); golpe.scale.copy(u.getSize(V3())); golpe.visible = true;
        let ver = u.clone();
        if (actual.cable && cables[actual.cable]) ver.union(enMm(new THREE.Box3().setFromObject(cables[actual.cable].grupo)));
        // mientras la tarjeta está afuera, se ve completa (con lo que ya tiene puesto)
        if (P.madre !== 'ok') { const bm = new THREE.Box3(); piezas.madre.traverse((m) => { if (m.isMesh && piezaDe(m) === 'madre') bm.expandByObject(m); }); ver.union(enMm(bm)); }
        destino = { caja: ver, cable: !!actual.cable };
      }
    });
    aplicarDespiece();
  }
  // mirar el paso actual: lo que se mueve y a dónde va
  function enfocarArmado(animar = true) {
    if (!arm) return;
    const id = arm.actual && arm.actual.id;
    const atras = ['fuente', 'corriente', 'red10g', 'red_bmc'].includes(id);
    let caja = destino && destino.caja;
    if (!caja) caja = conMetas(() => enMm(new THREE.Box3().setFromObject(piezas.gabinete)));
    const a = caja.min.clone().multiplyScalar(ESCALA), b = caja.max.clone().multiplyScalar(ESCALA);
    const pad = V3(0.25, 0.25, 0.25);
    irA(destinoCaja(a.sub(pad), b.add(pad), atras ? V3(1, 0.3, 0.75) : V3(0.45, 0.35, 1)), animar);
    vista = null;
  }
  // un intento equivocado: la clavija suelta sobre el conector que no es, rebota y no entra
  const capaIntento = new THREE.Group(); raiz.add(capaIntento); capaIntento.visible = false;
  function ponerIntento(it) {
    for (const m of [...capaIntento.children]) { capaIntento.remove(m); if (m.geometry) m.geometry.dispose(); }
    intento = null; capaIntento.visible = false;
    if (!it) { sucio = true; return; }
    const c = CONN[it.en]; if (!c) return;
    const k = new THREE.Mesh(new THREE.BoxGeometry(c.cols * c.paso + 1.6, c.filas * c.paso + 1.6, 13), MT.plastico);
    k.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(c.ca, c.fa, c.n));
    capaIntento.add(k);
    const b = cajaConector(it.en); const f = marco(b.expandByScalar(2), matFalla); capaMarcas.remove(f); capaIntento.add(f);
    intento = { k, c, t0: performance.now() };
    capaIntento.visible = true; sucio = true;
  }
  function moverIntento(ahora) {
    if (!intento) return;
    const u = ((ahora - intento.t0) / 1000) % 1.6, rebote = u < 0.5 ? facil(u / 0.5) : u < 0.7 ? 1 - (u - 0.5) * 1.5 : 0.7 * (1 - facil(Math.min(1, (u - 0.7) / 0.9)));
    intento.k.position.copy(intento.c.p).addScaledVector(intento.c.n, 30 - 20 * rebote + 6.5);
    sucio = true;
  }
  // encenderla: qué ventiladores giran, el código Q y las marcas rojas de lo que falló
  const etqQ = etiqueta('etq--qcode');
  const pQ = B(300, 8, 3);
  function ponerEncendida(e) {
    encendida = e ? { giran: e.giran || {}, codigo: e.codigo || null } : null;
    limpiarMarcas();
    if (e && e.fallas) for (const id of e.fallas) { const b = cajaConector(id) || (OBJ[id] && cajaPieza(id)); if (b) marco(b.expandByScalar(3), matFalla); }
    etqQ.hidden = true; sucio = true;
  }

  // ---------------------------------------------------------------- tema, tamaño y visibilidad
  pintar();
  aplicarTapas();
  aplicarDespiece();
  medir();
  ponerVista('abierta', false);
  const ro = new ResizeObserver(() => medir());
  ro.observe(contenedor);
  const mo = new MutationObserver(() => pintar());
  mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  const mq = matchMedia('(prefers-color-scheme: dark)');
  const alCambiarSistema = () => pintar();
  mq.addEventListener('change', alCambiarSistema);
  let enPantalla = true;
  const verSiSeVe = () => { const r = contenedor.getBoundingClientRect(); const v = r.bottom > 0 && r.top < innerHeight && r.width > 0 && !document.hidden; if (v && !enPantalla) sucio = true; enPantalla = v; };

  // ---------------------------------------------------------------- cada cuadro: el despiece suave, los ventiladores
  let antes = performance.now(), ultimoGiro = 0, vivo = true;
  function cuadro(ahora) {
    if (!vivo) return;
    requestAnimationFrame(cuadro);
    verSiSeVe();
    if (!enPantalla) return;
    const dt = Math.min(0.1, (ahora - antes) / 1000); antes = ahora;
    moverCamara(ahora);
    moverIntento(ahora);
    { let mov = false; for (const m of moviles) { if (m.off.distanceToSquared(m.meta) > 0.01) { if (quieto) m.off.copy(m.meta); else m.off.lerp(m.meta, Math.min(1, dt * 5)); if (m.off.distanceToSquared(m.meta) < 0.01) m.off.copy(m.meta); mov = true; } } if (mov) aplicarDespiece(); }
    if (Math.abs(kDespVer - kDesp) > 0.001) { kDespVer += (kDesp - kDespVer) * (quieto ? 1 : Math.min(1, dt * 8)); if (Math.abs(kDespVer - kDesp) < 0.002) kDespVer = kDesp; aplicarDespiece(); }
    // los ventiladores giran despacio (a ~30 cuadros por segundo), salvo con movimiento reducido
    if (!quieto && !arrastre && ahora - ultimoGiro > 42) {
      const k = (ahora - ultimoGiro) / 1000; ultimoGiro = ahora;
      if (arm && capaMarcas.children.length) matMarca.opacity = 0.55 + 0.4 * Math.abs(Math.sin(ahora / 380));
      for (const g of giratorios) if (!arm || (encendida && encendida.giran[GIRA[g.pieza]])) g.obj.rotation.z += (g.rpm / 60) * 2 * Math.PI * k * 0.12;
      sucio = true;
    }
    if (!sucio) return;
    sucio = false;
    if (sel && puntoSel) ponerEtq(etqSel, puntoSel.clone().multiplyScalar(ESCALA)); else etqSel.hidden = true;
    if (puntoHover) ponerEtq(etqHover, puntoHover.clone().multiplyScalar(ESCALA)); else etqHover.hidden = true;
    if (encendida && encendida.codigo) { etqQ.textContent = encendida.codigo; ponerEtq(etqQ, pQ.clone().multiplyScalar(ESCALA)); } else etqQ.hidden = true;
    renderer.render(scene, camara);
    cuadros++;
  }
  requestAnimationFrame(cuadro);

  // para las pruebas (tools/check.mjs): dibuja un cuadro y cuenta los pixeles pintados
  function muestra() {
    renderer.render(scene, camara);
    const gl = renderer.getContext(), w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
    const px = new Uint8Array(w * h * 4);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    let pintados = 0; const colores = new Set();
    for (let i = 0; i < px.length; i += 4 * 37) if (px[i + 3] > 0) { pintados++; colores.add((px[i] >> 4) << 8 | (px[i + 1] >> 4) << 4 | (px[i + 2] >> 4)); }
    return { w, h, pintados: pintados / (px.length / (4 * 37)), colores: colores.size, cuadros, cables: Object.keys(cables).sort(), hilos: Object.values(cables).reduce((a, c) => a + c.hilos.length, 0), objetos: (() => { let n = 0; raiz.traverse((o) => { if (o.isMesh) n++; }); return n; })(), llamadas: renderer.info.render.calls, triangulos: renderer.info.render.triangles };
  }
  // dónde queda un punto de una pieza en la pantalla (para que las pruebas la toquen)
  function enPantallaDe(s) { const b = cajaDe(s); if (!b) return null; const p = proyectar(b.getCenter(V3())); return { x: p.x, y: p.y, dentro: p.dentro }; }
  function destruir() {
    vivo = false;
    ro.disconnect(); mo.disconnect(); mq.removeEventListener('change', alCambiarSistema);
    renderer.dispose(); canvas.remove(); capaHtml.remove();
  }

  return {
    vista: ponerVista, elegir, margenes, girar: (dx, dy) => { tween = null; girar(dx, dy); }, acercar,
    tapas: (on) => { tapasPuestas = !!on; aplicarTapas(); },
    cables: (on) => { verCables = !!on; aplicarDespiece(); },
    encuadrarDespiece,
    despiece: (k) => { kDesp = Math.max(0, Math.min(1, Number(k) || 0)); if (quieto) { kDespVer = kDesp; aplicarDespiece(); } sucio = true; },
    muestra, enPantallaDe, destruir,
    // «Ármala»: la vista del armado (o null para recorrer), mirar el paso, un intento equivocado y el encendido
    armado: (v) => { aplicarArmado(v); if (!v) aplicarTapas(); else { tapaIzq.visible = false; tapaDer.visible = false; } sucio = true; },
    enfocarArmado, intento: ponerIntento,
    encendida: (e) => ponerEncendida(e),
    codigo: (c) => { if (encendida) { encendida.codigo = c; sucio = true; } },
    get armando() { return !!arm; },
    estadoArmado: () => ({ visibles: Object.fromEntries(Object.entries(OBJ).map(([k, o]) => [k, o.visible])), dimms: dimms.filter((d) => d.visible).length, cables: Object.fromEntries(Object.entries(cables).map(([k, c]) => [k, c.grupo.visible])), luces: { pcie8: LUZ.pcie8.visible, eps: LUZ.eps.visible }, marcas: capaMarcas.children.length, intento: !!intento, giran: giratorios.filter((g) => !arm || (encendida && encendida.giran[GIRA[g.pieza]])).length, codigo: encendida && encendida.codigo }),
    enPantallaGolpe: () => { if (!golpe.visible) return null; raiz.updateMatrixWorld(true); const p = proyectar(golpe.getWorldPosition(V3())); return { x: p.x, y: p.y, dentro: p.dentro }; },
    get cuadros() { return cuadros; }, get vistaActual() { return vista; },
  };
}

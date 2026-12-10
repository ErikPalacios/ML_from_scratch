// El motor de los equipos en 3D a detalle («La torre de dos GPUs», «El servidor de rack»): three.js empaquetado en
// vendor/ (sin CDN: abre sin conexión). Aquí vive todo lo que no depende del equipo:
//   - el lienzo, la luz que sigue al tema, los materiales con los colores reales de las piezas;
//   - los ayudantes de geometría (cajas, cilindros, copias, placas con huecos, ventiladores, conectores) y
//     `juntar()`, que hace de cientos de cajas una sola llamada de dibujo;
//   - los cables hilo por hilo: `haz()` lleva cada hilo en la rejilla de su conector a lo largo de la curva sin
//     torcerse (transporte paralelo) y `cordon()` es un cable redondo de una pieza;
//   - el despiece, elegir (lo demás se vuelve transparente), las etiquetas, las vistas, el mouse, «Ármala» (marcos,
//     piezas que esperan fuera, intentos que no entran, el encendido) y el cuadro que se dibuja solo cuando algo cambia.
// Cada equipo (torre.js, rack.js) solo construye sus piezas con `construir(K)` y devuelve su configuración: vistas,
// tapas, qué es «la caja» que se vuelve transparente al despiezar y, si se arma, los ganchos de «Ármala».
// No inventa medidas: todas salen de content/equipos/<id>.json (D.equipo.medidas, en milímetros).
import * as THREE from './vendor/three/three-0.170.0-3.min.js';

export const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const facil = (u) => (u < 0.5 ? 2 * u * u : 1 - (-2 * u + 2) ** 2 / 2);
const ESCALA = 0.01;            // la escena va en milímetros; el mundo, en unidades de 10 cm
// El render: un cuarto de luz hecho en código que se refleja en el metal (mapa de entorno), el tono de cine (ACES) y,
// en compu, sombras suaves con un piso invisible que solo recibe la sombra. `?render=antes` deja el de antes (sin
// entorno, sin tono, sin sombras y con el metal recortado) para comparar.
const RENDER_ANTES = typeof location !== 'undefined' && /[?&]render=antes\b/.test(location.search);

// Colores de los hilos por función (los de la norma ATX en los cables de colores; aquí se usan al elegir un cable)
const HILO = { v12: 0xF2C230, gnd: 0x1B1B1F, v5: 0xD8342C, v33: 0xF07D1A, v5sb: 0x8A4FD0, pson: 0x2E9E4F, pwrok: 0x9AA0A8, n12: 0x2F6FD6, nc: 0xE8E8E8, sen: 0x47B8E0, dat: 0x6FC3A0, pwm: 0x2F6FD6, tach: 0x2E9E4F, sw: 0xE8E8E8, led: 0x2E9E4F, fase: 0x6b4a2a, neutro: 0x2f6fd6, tierra: 0x3f9e4a };

export function crearEquipo3D(contenedor, D, { alTocar, quieto = false } = {}, construir) {
  const EQ = D.equipo, TX = D.textos;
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
  const camara = new THREE.PerspectiveCamera(30, 1, 0.05, 160);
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
  // con el entorno, la luz de relleno la pone el cuarto que se refleja: las lámparas bajan
  const kLuz = RENDER_ANTES ? { hemi: 1, sol: 1, relleno: 1 } : { hemi: 0.5, sol: 1.15, relleno: 0.4 };
  function pintar() {
    const bg = new THREE.Color((getComputedStyle(document.documentElement).getPropertyValue('--tm-bg') || '#EDEFF7').trim());
    const oscuro = bg.r + bg.g + bg.b < 1.2;
    luzHemi.intensity = (oscuro ? 2.6 : 2.2) * kLuz.hemi;
    luzSol.intensity = (oscuro ? 2.8 : 2.4) * kLuz.sol;
    luzRelleno.intensity = 1.3 * kLuz.relleno;
    luzLado.intensity = 1.2 * kLuz.relleno;
    sucio = true;
  }
  // las sombras cuestan: solo en compu (en el celular no), y el equipo puede apagarlas (un cuarto con techo)
  const SOMBRAS = !RENDER_ANTES && !(window.matchMedia && matchMedia('(pointer: coarse)').matches);
  if (!RENDER_ANTES) {
    // el tono «Neutral» de Khronos: comprime los brillos sin lavar los colores (ACES y AgX volvían blanco el beige de
    // Noctua y pálidos los cables)
    renderer.toneMapping = THREE.NeutralToneMapping;
    renderer.toneMappingExposure = 1;
    const pmrem = new THREE.PMREMGenerator(renderer), cuartoLuz = new THREE.RoomEnvironment();
    scene.environment = pmrem.fromScene(cuartoLuz, 0.04).texture;
    scene.environmentIntensity = 0.75;
    cuartoLuz.dispose(); pmrem.dispose();
  }
  if (SOMBRAS) {
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    luzSol.castShadow = true;
    luzSol.shadow.mapSize.set(1024, 1024);
    luzSol.shadow.bias = -0.0004;
    luzSol.shadow.normalBias = 0.015;
    luzSol.shadow.radius = 3;
  }

  // ---------------------------------------------------------------- materiales (colores reales de las piezas)
  // con el mapa de entorno el metal refleja el cuarto de luz y se usa tal cual; sin él (?render=antes) un metal de
  // verdad se ve negro: ahí el «metal» es poco, y el brillo lo da la rugosidad
  const std = RENDER_ANTES
    ? (color, rough = 0.6, metal = 0.1, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: Math.max(0.3, rough), metalness: Math.min(0.25, metal * 0.35), ...extra })
    : (color, rough = 0.6, metal = 0.1, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: metal, ...extra });
  const MT = {
    // el acero del gabinete va pintado: con el entorno, la pintura no es metal (solo un poco de brillo)
    chapa: RENDER_ANTES ? std(0x2b2f37, 0.55, 0.45) : std(0x2b2f37, 0.5, 0.12),   // el acero negro del gabinete
    chapaIn: RENDER_ANTES ? std(0x3a3f49, 0.7, 0.4) : std(0x3a3f49, 0.65, 0.08),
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
    gpu: RENDER_ANTES ? std(0x26282e, 0.4, 0.55) : std(0x26282e, 0.42, 0.35),            // la carcasa de la GPU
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
    ledRojo: new THREE.MeshBasicMaterial({ color: 0xff3b30 }),
    usb3: std(0x2f6fd6, 0.5, 0.05),
    malla: std(0x2e3138, 0.8, 0.3),
    zinc: std(0xa9aeb5, 0.45, 0.8),            // el acero galvanizado de los chasis de servidor y los rieles
    zincOsc: std(0x7c828b, 0.5, 0.8),
    rojo: std(0xc8372d, 0.5, 0.05),            // las palancas y lengüetas que se tocan (hot-swap)
    verde: std(0x3f9e4a, 0.5, 0.05),
    azul: std(0x2f6fd6, 0.5, 0.05),
  };
  // las rejillas perforadas: un cuadro de 128 px con agujeros redondos en tresbolillo (uno en cada esquina y uno al
  // centro) que se repite cada `paso` milímetros sobre las coordenadas en mm de las cajas. Lo blanco toma el color
  // del material; los agujeros, casi negros (el hueco de atrás).
  function rejilla(paso, hueco = 0.33) {
    const N = 128, lienzo = document.createElement('canvas'); lienzo.width = lienzo.height = N;
    const x = lienzo.getContext('2d');
    x.fillStyle = '#fff'; x.fillRect(0, 0, N, N); x.fillStyle = '#0b0b0d';
    for (const [cx, cy] of [[0, 0], [N, 0], [0, N], [N, N], [N / 2, N / 2]]) { x.beginPath(); x.arc(cx, cy, N * hueco, 0, Math.PI * 2); x.fill(); }
    const t = new THREE.CanvasTexture(lienzo);
    t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(1 / paso, 1 / paso);
    t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    return t;
  }
  // las pistas de la tarjeta: un cuadro de 64 mm con pistas en ángulos de 0°, 45° y 90° y sus vías, un poco más
  // claras que la máscara (lo blanco toma el color del material). Sale igual en cada visita (semilla fija) y se repite
  // sin costura: cada trazo se dibuja también corrido un cuadro a cada lado.
  function pistas() {
    const N = 256, lienzo = document.createElement('canvas'); lienzo.width = lienzo.height = N;
    const x = lienzo.getContext('2d');
    let s = 7; const azar = () => ((s = (s * 16807) % 2147483647) / 2147483647);
    x.fillStyle = '#d2d2d2'; x.fillRect(0, 0, N, N);
    const trazo = (f) => { for (const dx of [-N, 0, N]) for (const dy of [-N, 0, N]) { x.save(); x.translate(dx, dy); f(); x.restore(); } };
    x.strokeStyle = '#f4f4f4'; x.lineCap = 'round';
    for (let k = 0; k < 46; k++) {
      let px = Math.round(azar() * N / 4) * 4, py = Math.round(azar() * N / 4) * 4;
      const pts = [[px, py]];
      for (let t = 0; t < 3; t++) { const a = Math.floor(azar() * 8) * Math.PI / 4, l = 12 + azar() * 50; px += Math.round(Math.cos(a) * l); py += Math.round(Math.sin(a) * l); pts.push([px, py]); }
      x.lineWidth = azar() < 0.8 ? 1.2 : 2.6;
      trazo(() => { x.beginPath(); x.moveTo(...pts[0]); for (const p of pts.slice(1)) x.lineTo(...p); x.stroke(); });
      const [vx, vy] = pts[pts.length - 1];
      trazo(() => { x.fillStyle = '#ffffff'; x.beginPath(); x.arc(vx, vy, 2.2, 0, Math.PI * 2); x.fill(); x.fillStyle = '#6a6a6a'; x.beginPath(); x.arc(vx, vy, 0.9, 0, Math.PI * 2); x.fill(); });
    }
    const t = new THREE.CanvasTexture(lienzo);
    t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(1 / 64, 1 / 64);
    t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    return t;
  }
  if (!RENDER_ANTES) {
    MT.malla = std(0x4a4f58, 0.6, 0.35, { map: rejilla(5) });           // la malla de acero del frente y de la tapa
    MT.filtro = std(0x3a3e46, 0.85, 0.1, { map: rejilla(2.2, 0.3) });  // el filtro de polvo (malla fina)
    const p = pistas();
    MT.pcb = std(0x34443c, 0.55, 0.1, { map: p });                     // la máscara se aclara un poco: la textura la multiplica
    MT.pcbVerde = std(0x226a45, 0.5, 0.1, { map: p });
  }
  // el acero perforado: el frente de las charolas de disco (negro) y la salida de aire en la placa de una GPU (plata)
  MT.rejillaNegra = RENDER_ANTES ? MT.chapa : std(0x30343c, 0.5, 0.15, { map: rejilla(4, 0.36) });
  MT.rejillaPlata = RENDER_ANTES ? MT.plata : std(0xd7d9dd, 0.3, 0.85, { map: rejilla(3.2, 0.34) });
  // la espuma metálica dorada del frente y de atrás de la DGX Spark: poros chicos y muy juntos
  MT.espumaOro = RENDER_ANTES ? std(0xc9ad78, 0.4, 0.6) : std(0xd4b882, 0.6, 0.4, { map: rejilla(1.4, 0.22) });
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
    const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3), uv = new Float32Array(n * 2), conColor = planas.some((p) => p.color), col = conColor ? new Float32Array(n * 3) : null;
    let o = 0;
    for (const { q, color } of planas) {
      const c = q.attributes.position.count;
      pos.set(q.attributes.position.array, o * 3); nor.set(q.attributes.normal.array, o * 3);
      if (q.attributes.uv) uv.set(q.attributes.uv.array, o * 2);         // las rejillas perforadas las necesitan
      if (col) for (let i = 0; i < c; i++) { col[(o + i) * 3] = color ? color.r : 0.1; col[(o + i) * 3 + 1] = color ? color.g : 0.1; col[(o + i) * 3 + 2] = color ? color.b : 0.1; }
      o += c; q.dispose();
    }
    const out = new BufferGeometry();
    out.setAttribute('position', new Atributo(pos, 3)); out.setAttribute('normal', new Atributo(nor, 3)); out.setAttribute('uv', new Atributo(uv, 2));
    if (col) out.setAttribute('color', new Atributo(col, 3));
    out.computeBoundingSphere(); out.computeBoundingBox();
    return out;
  }
  const tocables = [];
  const giratorios = [];                       // aspas de ventiladores: { obj, rpm, pieza }
  // una caja con las orillas redondeadas: un bisel de un paso cuyas normales pasan suaves de una cara a la otra, así
  // cada orilla atrapa un hilo de luz del entorno como en una pieza de verdad (con orillas rectas todo se ve de
  // cartón). Las cajas delgadas (lámina, pines, etiquetas) quedan rectas. Sus coordenadas de textura van en
  // milímetros, para que una rejilla perforada se repita a su tamaño real en cualquier caja.
  function cajaGeo(w, h, d) {
    const H = [w / 2, h / 2, d / 2], menor = Math.min(w, h, d);
    const r = RENDER_ANTES || menor < 2.5 ? 0 : Math.min(2.5, menor * 0.16), I = H.map((x) => x - r);
    const pos = [], nor = [], uv = [];
    const tri = (...v) => {          // v: [punto, normal] ×3; el orden se voltea si la cara quedó mirando hacia adentro
      const [a, b, c] = v.map((x) => x[0]), e1 = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], e2 = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
      const cr = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]];
      const s = [0, 1, 2].map((k) => v[0][1][k] + v[1][1][k] + v[2][1][k]);
      if (cr[0] * s[0] + cr[1] * s[1] + cr[2] * s[2] < 0) v = [v[0], v[2], v[1]];
      for (const [p, n] of v) { pos.push(...p); nor.push(...n); uv.push(...(n[0] ? [p[2], p[1]] : n[1] ? [p[0], p[2]] : [p[0], p[1]])); }
    };
    const cuad = (a, b, c, e) => { tri(a, b, c); tri(a, c, e); };
    const eje = (k, s) => [0, 1, 2].map((i) => (i === k ? s : 0));
    const punto = (k, vk, i, vi, j, vj) => { const p = [0, 0, 0]; p[k] = vk; p[i] = vi; p[j] = vj; return p; };
    for (let k = 0; k < 3; k++) {
      const i = (k + 1) % 3, j = (k + 2) % 3;
      for (const s of [-1, 1]) {           // las 6 caras, sin la orilla
        const n = eje(k, s), q = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => [punto(k, s * H[k], i, a * I[i], j, b * I[j]), n]);
        cuad(...q);
      }
      if (!r) continue;
      for (const si of [-1, 1]) for (const sj of [-1, 1]) {       // las 12 orillas: una tira de la cara i a la cara j
        const ni = eje(i, si), nj = eje(j, sj);
        const lado = (sk) => [[punto(i, si * H[i], j, sj * I[j], k, sk * I[k]), ni], [punto(i, si * I[i], j, sj * H[j], k, sk * I[k]), nj]];
        const [a0, b0] = lado(-1), [a1, b1] = lado(1);
        cuad(a0, a1, b1, b0);
      }
    }
    if (r) for (const sx of [-1, 1]) for (const sy of [-1, 1]) for (const sz of [-1, 1]) {   // las 8 esquinas
      const S = [sx, sy, sz];
      tri(...[0, 1, 2].map((k) => [[0, 1, 2].map((a) => S[a] * (a === k ? H[a] : I[a])), eje(k, S[k])]));
    }
    const g = new BufferGeometry();
    g.setAttribute('position', new Atributo(new Float32Array(pos), 3)); g.setAttribute('normal', new Atributo(new Float32Array(nor), 3)); g.setAttribute('uv', new Atributo(new Float32Array(uv), 2));
    g.parameters = { width: w, height: h, depth: d };      // como BoxGeometry: hay escenas que buscan la carcasa por su volumen
    g.computeBoundingSphere(); g.computeBoundingBox();
    return g;
  }
  const caja = (w, h, d, mat, x, y, z, padre) => { const m = new THREE.Mesh(cajaGeo(w, h, d), mat); m.position.set(x, y, z); padre.add(m); return m; };
  const cil = (r, h, mat, x, y, z, padre, { eje = 'y', seg = 20, r2 = r } = {}) => {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r2, h, seg), mat);
    if (eje === 'x') m.rotation.z = Math.PI / 2; else if (eje === 'z') m.rotation.x = Math.PI / 2;
    m.position.set(x, y, z); padre.add(m); return m;
  };
  // muchas copias de una misma caja (aletas, pines, chips): una sola llamada de dibujo
  function copias(w, h, d, mat, posiciones, padre) {
    // hasta 64 copias, con la misma caja de borde redondo y UV en mm que caja() (las rejillas salen a su tamaño);
    // las de cientos (los agujeros de un frente), una caja simple: el canto no se ve y cuesta 4 veces más triángulos
    const im = new THREE.InstancedMesh(posiciones.length <= 64 ? cajaGeo(w, h, d) : new THREE.BoxGeometry(w, h, d), mat, posiciones.length);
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
    const aro = new THREE.Mesh(new THREE.TorusGeometry(r, Math.min(2.2, lado * 0.025), 6, 40), marco); g.add(aro);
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
  // un grupo que se despieza aparte dentro de una pieza (un ventilador hot-swap, una tapa)
  function sub(padre, sale = [0, 0, 0], dist = 0) { const g = new THREE.Group(); g.userData.sale = V3(...sale).normalize().multiplyScalar(dist); padre.add(g); return g; }
  const piezaDe = (o) => { while (o) { if (o.userData.pieza) return o.userData.pieza; o = o.parent; } return null; };
  const cableDe = (o) => { while (o) { if (o.userData.cable) return o.userData.cable; o = o.parent; } return null; };

  // ---------------------------------------------------------------- los cables, hilo por hilo
  // Cada cable: una curva del conector de la pieza a su otra punta, y sus hilos en la misma rejilla que los pines del
  // conector, llevados a lo largo de la curva sin torcerse (transporte paralelo).
  // los cables van en una capa; un equipo puede poner cables en la capa de un grupo que se mueve (el servidor que sale
  // sobre sus rieles lleva sus cables de adentro), con los puntos en las coordenadas de ese grupo
  const capaCables = new THREE.Group(); raiz.add(capaCables);
  const capas = [capaCables], capaEn = new Map([[raiz, capaCables]]);
  const cables = {};                 // id → { grupo, hilos: [...], puntas? }
  const CONN = {};                   // id → { p, n, ca, fa, cols, filas, paso }: cada conector, con su punto y sus ejes
  const curva = (puntos) => new THREE.CatmullRomCurve3(puntos, false, 'centripetal');
  const grupoCable = (id, padre = raiz) => {
    if (!cables[id]) {
      let capa = capaEn.get(padre);
      if (!capa) { capa = new THREE.Group(); padre.add(capa); capaEn.set(padre, capa); capas.push(capa); }
      const g = new THREE.Group(); g.userData.cable = id; capa.add(g); cables[id] = { grupo: g, hilos: [] };
    }
    return cables[id].grupo;
  };
  function haz(id, puntos, { n0, ca, fa, cols, filas, paso, pines, r = 1.1, fin = null, padre = raiz }) {
    const g = grupoCable(id, padre);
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
  // un cable redondo de una sola pieza (el de corriente, el de red, el USB-C, el de audio); `clavija` = [ancho, alto, largo]
  function cordon(id, puntos, r, mat, { clavija = null, padre = raiz } = {}) {
    const g = grupoCable(id, padre);
    const cu = curva(puntos), N = Math.max(30, Math.min(160, Math.round(cu.getLength() / 8)));
    const m = new THREE.Mesh(new THREE.TubeGeometry(cu, N, r, 8, false), mat);
    m.userData.cable = id; g.add(m); tocables.push(m); cables[id].hilos.push(null);
    cables[id].puntas = [puntos[0].clone(), puntos[puntos.length - 1].clone()];
    for (const [p, q] of [[puntos[0], puntos[1]], [puntos[puntos.length - 1], puntos[puntos.length - 2]]]) {
      const t = q.clone().sub(p).normalize(), [w, h, l] = clavija || [r * 3.2, r * 3.2, 18];
      const k = new THREE.Mesh(new THREE.BoxGeometry(w, h, l), mat);
      k.quaternion.setFromUnitVectors(V3(0, 0, 1), t); k.position.copy(p).addScaledVector(t, l / 2); k.userData.cable = id; g.add(k); tocables.push(k);
    }
    return g;
  }
  const PINES = Object.fromEntries(EQ.cables.map((c) => [c.id, c]));

  // ================================================================= el equipo construye sus piezas
  let movilDe = new Map();
  const K = {
    THREE, V3, MT, std, raiz, M: EQ.medidas, EQ, TX, PINES, caja, cajaGeo, cil, copias, placa, ventilador, conector, pieza, sub, piezas,
    piezaDe, cableDe, haz, cordon, cables, CONN, curva, juntar, giratorios, facil, grupoCable,
    meta: (o) => movilDe.get(o).meta,
  };
  const cfg = construir(K);
  const TAPAS = cfg.tapas || [], VIDRIOS = new Set(cfg.vidrios || []), CAJA = new Set(cfg.caja || []);

  // ---------------------------------------------------------------- juntar las piezas: una llamada de dibujo por material
  // Cada «raíz» (una pieza, un grupo que se despieza aparte o el rotor de un ventilador) junta sus cajas del mismo
  // material en un solo objeto, en sus coordenadas. Las tapas y las copias (aletas, pines) se quedan como están.
  for (const t of TAPAS) t.userData.solo = true;
  {
    raiz.updateMatrixWorld(true);
    const esRaiz = (o) => o.userData.pieza || o.userData.sale || o.userData.rotor || o.userData.raiz;
    const raices = new Map();
    raiz.traverse((o) => {
      // una caja oculta (`.visible = false`) se queda aparte: juntada con las demás se vería
      if (!o.isMesh || o.isInstancedMesh || o.userData.solo || o.userData.cable || !o.visible) return;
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
  for (const g of giratorios) g.pieza = piezaDe(g.obj);

  // ---------------------------------------------------------------- las sombras: la luz encuadra el equipo y un piso las recibe
  if (SOMBRAS && cfg.sombras !== false) {
    raiz.updateMatrixWorld(true);
    const b = new THREE.Box3().setFromObject(raiz), c = b.getCenter(V3()), t = b.getSize(V3()), r = t.length() * 0.6;
    luzSol.target.position.copy(c); scene.add(luzSol.target);
    luzSol.position.copy(c).addScaledVector(V3(4, 9, 7).normalize(), r * 2);
    const sc = luzSol.shadow.camera;
    sc.left = -r; sc.right = r; sc.top = r; sc.bottom = -r; sc.near = r * 0.5; sc.far = r * 3.5; sc.updateProjectionMatrix();
    raiz.traverse((o) => { if (o.isMesh && !o.material.transparent && !o.material.isMeshBasicMaterial && o.material.visible !== false) { o.castShadow = true; o.receiveShadow = true; } });
    // el piso invisible: solo se ve la sombra que cae en él
    const piso = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShadowMaterial({ opacity: 0.2, depthWrite: false }));
    piso.rotation.x = -Math.PI / 2;
    piso.position.set(c.x, b.min.y - 0.002, c.z);
    piso.scale.set(Math.max(t.x, t.z) * 4, Math.max(t.x, t.z) * 4, 1);
    scene.add(piso);
    // el mapa de sombras solo se vuelve a dibujar cuando algo se mueve, aparece o se vuelve transparente: girar la
    // cámara no lo cambia (ni las aspas de los ventiladores, que giran siempre)
    renderer.shadowMap.autoUpdate = false;
    renderer.shadowMap.needsUpdate = true;
  } else luzSol.castShadow = false;
  const enRotor = new Set();
  for (const g of giratorios) g.obj.traverse((o) => enRotor.add(o));
  let firmaSombra = null;
  function revisarSombras() {
    if (!luzSol.castShadow) return;
    raiz.updateMatrixWorld();
    let f = 0, i = 0;
    raiz.traverse((o) => {
      if (enRotor.has(o)) return;
      i++;
      const e = o.matrixWorld.elements;
      f += (o.visible ? 1 : 7) * i + (o.castShadow ? 3 : 0) + e[12] * 1.3 + e[13] * 1.7 + e[14] * 1.1 + e[0] * 0.9 + e[5] * 0.7 + e[10] * 0.5 + e[1] * 0.3;
    });
    if (f !== firmaSombra) { firmaSombra = f; renderer.shadowMap.needsUpdate = true; }
  }

  // ---------------------------------------------------------------- lo que se mueve al despiezar
  const moviles = [];
  raiz.traverse((o) => { if (o.userData.sale && o !== raiz) moviles.push({ o, base: o.position.clone(), sale: o.userData.sale, off: V3(), meta: V3() }); });
  movilDe = new Map(moviles.map((m) => [m.o, m]));
  let kDesp = 0, kDespVer = 0, verCables = true, tapasPuestas = false;
  let arm = null;                    // al armar: la vista de armado.js ({ piezas, cables, actual }); al recorrer, null
  // el despiece: cada pieza sale DESPIECE veces su distancia; con las piezas fuera, la caja se vuelve transparente
  const DESPIECE = 2;
  let gabTransp = false;
  function aplicarDespiece() {
    for (const m of moviles) m.o.position.copy(m.base).addScaledVector(m.sale, kDespVer * DESPIECE).add(m.off);
    for (const c of capas) c.visible = arm ? true : verCables && kDespVer < 0.02;
    const t = !arm && kDespVer > 0.02;
    if (t !== gabTransp) { gabTransp = t; pintarSeleccion(); }
    if (cfg.alDespiezar) cfg.alDespiezar(kDespVer);
    sucio = true;
  }
  // encuadrar todo lo despiezado (al soltar el control), desde donde se está mirando
  function encuadrarDespiece() {
    if (arm || kDesp < 0.05) { if (!arm && kDesp < 0.05 && vista === null) ponerVista(cfg.vistaInicial); return; }
    const antes = kDespVer; kDespVer = kDesp; aplicarDespiece(); raiz.updateMatrixWorld(true);
    const b = new THREE.Box3();
    for (const id of cfg.encuadre) b.expandByObject(piezas[id]);
    kDespVer = antes; aplicarDespiece();
    // desde una vista fija, se mira de frente y de lado: las piezas salen hacia la tapa abierta y así se separan a lo ancho
    const dir = vista !== null ? (cfg.dirDespiece || V3(-0.8, 0.45, 0.85)) : camara.position.clone().sub(mira);
    irA(destinoCaja(b.min, b.max, dir));
    vista = null;
  }
  function aplicarTapas() { for (const t of TAPAS) t.visible = tapasPuestas && !arm; if (cfg.alTapar) cfg.alTapar(tapasPuestas && !arm); sucio = true; }

  // ---------------------------------------------------------------- elegir: lo demás se vuelve transparente
  const fantasmas = new Map();
  const fantasma = (m) => { if (!fantasmas.has(m)) { const f = m.clone(); f.transparent = true; f.opacity = 0.09; f.depthWrite = false; fantasmas.set(m, f); } return fantasmas.get(m); };
  const todos = [];
  raiz.traverse((o) => { if (o.isMesh) { o.userData.m0 = o.material; todos.push(o); } });
  let sel = null;
  const vidriosGab = new Map();
  const vidrioGab = (m) => { if (!vidriosGab.has(m)) { const f = m.clone(); f.transparent = true; f.opacity = 0.14; f.depthWrite = false; vidriosGab.set(m, f); } return vidriosGab.get(m); };
  const esVidrio = (o) => { while (o) { if (VIDRIOS.has(o)) return true; o = o.parent; } return false; };
  const esGab = (o) => !esVidrio(o) && !cableDe(o) && CAJA.has(piezaDe(o));
  function pintarSeleccion() {
    for (const o of todos) {
      const base = gabTransp && esGab(o) ? vidrioGab(o.userData.m0) : o.userData.m0;
      if (!sel) { o.material = base; continue; }
      const mio = sel.tipo === 'pieza' ? (piezaDe(o) === sel.id && !cableDe(o)) : cableDe(o) === sel.id;
      o.material = mio ? (sel.tipo === 'cable' && o.userData.colores ? conColores : base) : esVidrio(o) ? o.userData.m0 : fantasma(o.userData.m0);
    }
    if (luzSol.castShadow) for (const o of todos) if (o.userData.sombra === undefined ? (o.userData.sombra = o.castShadow) : o.userData.sombra) o.castShadow = !o.material.transparent;
    sucio = true;
  }
  function cajaDe(s) {
    const b = new THREE.Box3();
    raiz.updateMatrixWorld(true);
    for (const o of todos) {
      const mio = s.tipo === 'pieza' ? (piezaDe(o) === s.id && !cableDe(o)) : cableDe(o) === s.id;
      if (mio && visibleArriba(o)) b.expandByObject(o);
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
  const MM = (p) => p.clone().multiplyScalar(ESCALA);
  const VISTAS = Object.fromEntries(Object.entries(cfg.vistas).map(([k, v]) => [k, { caja: [MM(v.caja[0]), MM(v.caja[1])], dir: v.dir }]));
  let vista = cfg.vistaInicial;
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
    let lo = 0.3, hi = 140;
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
    if (cfg.alVer) cfg.alVer(nombre);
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
    const o = camara.position.clone().sub(mira), r = Math.min(80, Math.max(0.25, o.length() * factor));
    camara.position.copy(mira).add(o.setLength(r)); vista = null; sucio = true;
  }

  // ---------------------------------------------------------------- el mouse: girar, mover, acercar y tocar
  const ray = new THREE.Raycaster(), puntero = new THREE.Vector2();
  let abajo = null, arrastre = null;
  const golpe = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial({ visible: false }));
  golpe.visible = false; raiz.add(golpe);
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
      arrastre.movio = true; arrastre.x = ev.clientX; arrastre.y = ev.clientY; ultimoArrastre = performance.now(); tween = null;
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
    puntoHover = t && t.s.tipo !== 'armar' && !(sel && t.s.tipo === sel.tipo && t.s.id === sel.id) ? t : null;
    if (puntoHover) etqHover.textContent = nombreDe(puntoHover.s);
    sucio = true;
  });
  canvas.addEventListener('pointerleave', () => { puntoHover = null; etqHover.hidden = true; });
  const soltar = () => { arrastre = null; canvas.classList.remove('is-arrastra'); };
  canvas.addEventListener('pointercancel', soltar);
  canvas.addEventListener('lostpointercapture', soltar);
  canvas.addEventListener('contextmenu', (ev) => ev.preventDefault());
  canvas.addEventListener('wheel', (ev) => { ev.preventDefault(); tween = null; acercar(Math.exp(ev.deltaY * (ev.deltaMode === 1 ? 0.05 : 0.0015))); }, { passive: false });
  // girar con dos arrastres seguidos (arrastras, sueltas, vuelves a arrastrar) el navegador lo cuenta como doble clic:
  // la cámara saltaba a la vista inicial a media vuelta. Solo cuenta el doble clic si no se acaba de arrastrar.
  let ultimoArrastre = -1e9;
  canvas.addEventListener('dblclick', () => { if (performance.now() - ultimoArrastre < 900) return; ponerVista(cfg.vistaInicial); });
  canvas.addEventListener('pointerup', (ev) => {
    if (!abajo || Math.hypot(ev.clientX - abajo.x, ev.clientY - abajo.y) > 8 || (arrastre && arrastre.movio)) return;   // un arrastre que regresa cerca de donde empezó no es un toque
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
      irA(destinoCaja(b.min.clone().addScalar(-0.15), b.max.clone().addScalar(0.15), dir.lengthSq() ? dir : V3(0.4, 0.3, 1)));
      vista = null;
    }
  }

  // ================================================================= «Ármala»: las piezas empiezan fuera y entran en orden
  // La vista sale de armado.js: qué piezas están puestas, qué cables conectados (o a medias) y cuál es el paso actual.
  // La pieza del paso actual espera fuera, en la dirección por la que se instala, y un marco azul marca dónde va.
  // Tocarla (o el marco) hace el paso. Las piezas que faltan no se ven. Al encender, solo giran los ventiladores que
  // tienen energía. Lo propio de cada equipo (qué piezas, qué esperan fuera, luces) llega en cfg.armado.
  const AC = cfg.armado || null;
  const OBJ = AC ? AC.obj : {};
  const esDe = (id, m) => (AC && AC.esDe ? AC.esDe(id, m) : piezaDe(m) === id);
  let encendida = null, intento = null;
  const capaMarcas = new THREE.Group(); raiz.add(capaMarcas);
  const matMarca = new THREE.MeshBasicMaterial({ color: 0x3d7bff, transparent: true, opacity: 0.9, depthTest: false });
  const matFalla = new THREE.MeshBasicMaterial({ color: 0xff3b30, transparent: true, opacity: 0.95, depthTest: false });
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
  // dónde se conecta un cable: su conector (en la tarjeta, la GPU…), o la punta del cordón
  function cajaConector(id) {
    const c = CONN[id] || CONN[`${id}0`], b = new THREE.Box3();
    if (c) {
      const w = (c.cols * c.paso) / 2 + 3, h = (c.filas * c.paso) / 2 + 3;
      for (const sa of [-w, w]) for (const sb of [-h, h]) for (const sn of [-4, 16]) b.expandByPoint(c.p.clone().addScaledVector(c.ca, sa).addScaledVector(c.fa, sb).addScaledVector(c.n, sn));
      return b;
    }
    const pt = cables[id] && cables[id].puntas && cables[id].puntas[(AC && AC.puntaFinal || []).includes(id) ? 1 : 0];
    return pt ? new THREE.Box3(pt.clone().addScalar(-12), pt.clone().addScalar(12)) : null;
  }
  // la caja (en mm) de una pieza, ya en el lugar que le toca según las metas
  function cajaPieza(id) {
    const o = OBJ[id], b = new THREE.Box3();
    o.updateMatrixWorld(true);
    o.traverse((m) => { if (m.isMesh && (!m.userData.solo || m.userData.armable) && esDe(id, m)) b.expandByObject(m); });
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
  let destino = null;               // { caja: lo que hay que mirar, cable }
  const capaIntento = new THREE.Group(); raiz.add(capaIntento); capaIntento.visible = false;
  function aplicarArmado(v) {
    arm = v;
    limpiarMarcas(); golpe.visible = false; destino = null;
    if (!v) {
      for (const m of moviles) { m.meta.set(0, 0, 0); if (quieto) m.off.set(0, 0, 0); }
      for (const o of Object.values(OBJ)) o.visible = true;
      for (const c of Object.values(cables)) { c.grupo.visible = true; c.grupo.position.set(0, 0, 0); }
      if (AC && AC.soltar) AC.soltar();          // después de los cables: el equipo puede esconder alguno (el rack, el de la PDU equivocada)
      for (const o of todos) o.material = o.userData.m0;
      encendida = null; intento = null; capaIntento.visible = false;
      aplicarDespiece(); return;
    }
    if (sel) { sel = null; pintarSeleccion(); etqSel.hidden = true; }
    kDesp = 0; kDespVer = 0;
    const P = v.piezas, actual = v.actual, idAct = actual && !actual.cable ? actual.id : null;
    // las metas: la pieza actual, fuera por donde se instala (y lo que el equipo diga, como la tarjeta «sobre la mesa»)
    for (const m of moviles) m.meta.set(0, 0, 0);
    if (AC.metas) AC.metas(P, idAct);
    if (idAct) {
      const m = movilDe.get(OBJ[idAct]);
      const lejos = AC.dist ? AC.dist(idAct) : 150;
      // el equipo puede decir dónde espera la pieza (el servidor, a medio salir sobre sus rieles); si no, sale por donde se instala
      const propia = AC.metaActual && AC.metaActual(idAct, P);
      m.meta.copy(propia || (m.sale.lengthSq() ? m.sale.clone().setLength(Math.min(m.sale.length(), lejos)) : V3(0, 0, 45)));
    }
    // qué se ve: lo puesto, la pieza actual y lo que el equipo deja siempre a la vista
    for (const [id, o] of Object.entries(OBJ)) o.visible = (AC.siempre || []).includes(id) || id === idAct || (P[id] && P[id] !== 'no');
    for (const [id, c] of Object.entries(cables)) {
      const e = v.cables[id] || 'no';
      c.grupo.visible = e === 'si' || e === 'medio';
      const cn = CONN[id] || CONN[`${id}0`];
      c.grupo.position.set(0, 0, 0);
      if (e === 'medio' && cn) c.grupo.position.addScaledVector(cn.n, 5);
    }
    if (AC.visibles) AC.visibles(v, P, idAct);          // después de los cables: el equipo puede cambiar cuál se ve
    // la pieza actual brilla; lo demás, normal
    for (const o of todos) o.material = idAct && esDe(idAct, o) && !cableDe(o) ? brillo(o.userData.m0) : o.userData.m0;
    // el marco de destino y la caja que se puede tocar
    if (actual) conMetas(() => {
      const meta = actual.cable ? cajaConector(actual.cable) : conMetas(() => cajaPieza(idAct), OBJ[idAct]);
      const aqui = actual.cable ? meta : cajaPieza(idAct);
      if (meta) {
        marco(meta.clone().expandByScalar(actual.cable ? 1 : 3), matMarca);
        const u = meta.clone().union(aqui || meta).expandByScalar(actual.cable ? 10 : 4);
        golpe.position.copy(u.getCenter(V3())); golpe.scale.copy(u.getSize(V3())); golpe.visible = true;
        const ver = u.clone();
        // (el equipo puede pedir que no se encuadre el cable entero: la Jetson, cuyos cables llegan hasta el monitor y el router)
        if (actual.cable && cables[actual.cable] && AC.verCable !== false) ver.union(enMm(new THREE.Box3().setFromObject(cables[actual.cable].grupo)));
        const extra = AC.verTambien && AC.verTambien(P);
        if (extra) ver.union(enMm(extra));
        destino = { caja: ver, cable: !!actual.cable };
      }
    });
    aplicarDespiece();
  }
  // mirar el paso actual: lo que se mueve y a dónde va
  function enfocarArmado(animar = true) {
    if (!arm) return;
    const id = arm.actual && arm.actual.id;
    const atras = (AC.atras || []).includes(id);
    let c = destino && destino.caja;
    if (!c) c = conMetas(() => enMm(new THREE.Box3().setFromObject(piezas[cfg.encuadre[0]])));
    const a = c.min.clone().multiplyScalar(ESCALA), b = c.max.clone().multiplyScalar(ESCALA);
    const pad = V3(0.25, 0.25, 0.25);
    const propia = AC.dirDe && AC.dirDe(id);          // el equipo puede pedir otra dirección para un paso (el rack: de lado, no a través del rack)
    irA(destinoCaja(a.sub(pad), b.add(pad), propia || (atras ? (AC.dirAtras || V3(1, 0.3, 0.75)) : (AC.dirFrente || V3(0.45, 0.35, 1)))), animar);
    vista = null;
  }
  // un intento equivocado: la clavija suelta sobre el conector que no es, rebota y no entra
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
    // (si el conector queda lejos de lo que se está viendo, «mirar» acerca la cámara a él, con ese margen en mm)
    if (it.mirar) { const bb = cajaConector(it.en).expandByScalar(it.mirar); irA(destinoCaja(bb.min.multiplyScalar(ESCALA), bb.max.multiplyScalar(ESCALA), AC.dirFrente || V3(0.45, 0.35, 1))); vista = null; }
  }
  function moverIntento(ahora) {
    if (!intento) return;
    const u = ((ahora - intento.t0) / 1000) % 1.6, rebote = u < 0.5 ? facil(u / 0.5) : u < 0.7 ? 1 - (u - 0.5) * 1.5 : 0.7 * (1 - facil(Math.min(1, (u - 0.7) / 0.9)));
    intento.k.position.copy(intento.c.p).addScaledVector(intento.c.n, 30 - 20 * rebote + 6.5);
    sucio = true;
  }
  // encenderlo: qué ventiladores giran, el código Q y las marcas rojas de lo que falló
  const etqQ = etiqueta('etq--qcode');
  function ponerEncendida(e) {
    encendida = e ? { giran: e.giran || {}, codigo: e.codigo || null } : null;
    limpiarMarcas();
    if (AC && AC.alEncender) AC.alEncender(encendida);
    if (e && e.fallas) for (const id of e.fallas) { const b = cajaConector(id) || (OBJ[id] && cajaPieza(id)); if (b) marco(b.expandByScalar(3), matFalla); }
    etqQ.hidden = true; sucio = true;
  }
  const gira = (g) => !arm || (encendida && AC && encendida.giran[AC.gira[g.pieza]]);
  // etiquetas vivas sobre la escena (los amperes de cada circuito en «Enchúfalo»): [{ p: punto en mm, texto, clase }]
  const vivas = [];
  function ponerVivas(lista) {
    while (vivas.length < lista.length) vivas.push({ el: etiqueta('etq--viva'), p: null });
    vivas.forEach((v, i) => {
      const x = lista[i];
      v.p = x ? x.p : null;
      if (x) { v.el.textContent = x.texto; v.el.className = `etq etq--viva ${x.clase || ''}`; } else v.el.hidden = true;
    });
    sucio = true;
  }

  // ---------------------------------------------------------------- tema, tamaño y visibilidad
  pintar();
  aplicarTapas();
  aplicarDespiece();
  medir();
  ponerVista(cfg.vistaInicial, false);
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
    // el tiempo de verdad, hasta 0.25 s por cuadro: en una máquina lenta (o con sombras en un GPU débil) lo que se mueve
    // llega a tiempo aunque se vea a saltos; al volver de otra pestaña no brinca más de un cuarto de segundo
    const dt = Math.min(0.25, (ahora - antes) / 1000); antes = ahora;
    moverCamara(ahora);
    moverIntento(ahora);
    { let mov = false; for (const m of moviles) { if (m.off.distanceToSquared(m.meta) > 0.01) { if (quieto) m.off.copy(m.meta); else m.off.lerp(m.meta, Math.min(1, dt * 5)); if (m.off.distanceToSquared(m.meta) < 0.01) m.off.copy(m.meta); mov = true; } } if (mov) aplicarDespiece(); }
    if (Math.abs(kDespVer - kDesp) > 0.001) { kDespVer += (kDesp - kDespVer) * (quieto ? 1 : Math.min(1, dt * 8)); if (Math.abs(kDespVer - kDesp) < 0.002) kDespVer = kDesp; aplicarDespiece(); }
    // los ventiladores giran despacio (a ~24 cuadros por segundo), salvo con movimiento reducido
    if (!quieto && !arrastre && ahora - ultimoGiro > 42) {
      const k = (ahora - ultimoGiro) / 1000; ultimoGiro = ahora;
      if (arm && capaMarcas.children.length) matMarca.opacity = 0.55 + 0.4 * Math.abs(Math.sin(ahora / 380));
      for (const g of giratorios) if (gira(g)) g.obj.rotation.z += (g.rpm / 60) * 2 * Math.PI * k * 0.12;
      if (cfg.alGirar) cfg.alGirar(ahora);
      sucio = true;
    }
    if (!sucio) return;
    sucio = false;
    if (sel && puntoSel) ponerEtq(etqSel, puntoSel.clone().multiplyScalar(ESCALA)); else etqSel.hidden = true;
    if (puntoHover) ponerEtq(etqHover, puntoHover.clone().multiplyScalar(ESCALA)); else etqHover.hidden = true;
    if (encendida && encendida.codigo && AC && AC.qcode) { etqQ.textContent = encendida.codigo; ponerEtq(etqQ, AC.qcode.clone().multiplyScalar(ESCALA)); } else etqQ.hidden = true;
    for (const v of vivas) if (v.p) ponerEtq(v.el, v.p.clone().multiplyScalar(ESCALA)); else v.el.hidden = true;
    revisarSombras();
    renderer.render(scene, camara);
    cuadros++;
  }
  requestAnimationFrame(cuadro);

  // para las pruebas (tools/check.mjs): dibuja un cuadro y cuenta los pixeles pintados
  function muestra() {
    revisarSombras();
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

  const api = {
    vista: ponerVista, elegir, margenes, girar: (dx, dy) => { tween = null; girar(dx, dy); }, acercar,
    tapas: (on) => { tapasPuestas = !!on; aplicarTapas(); },
    cables: (on) => { verCables = !!on; aplicarDespiece(); },
    encuadrarDespiece,
    despiece: (k) => { kDesp = Math.max(0, Math.min(1, Number(k) || 0)); if (quieto) { kDespVer = kDesp; aplicarDespiece(); } sucio = true; },
    muestra, enPantallaDe, destruir,
    // «Ármala»: la vista del armado (o null para recorrer), mirar el paso, un intento equivocado y el encendido
    armado: (v) => { aplicarArmado(v); aplicarTapas(); sucio = true; },
    enfocarArmado, intento: ponerIntento, vivas: ponerVivas,
    encendida: (e) => ponerEncendida(e),
    codigo: (c) => { if (encendida) { encendida.codigo = c; sucio = true; } },
    get armando() { return !!arm; },
    estadoArmado: () => ({ visibles: Object.fromEntries(Object.entries(OBJ).map(([k, o]) => [k, o.visible])), cables: Object.fromEntries(Object.entries(cables).map(([k, c]) => [k, c.grupo.visible])), marcas: capaMarcas.children.length, intento: !!intento, giran: giratorios.filter(gira).length, codigo: encendida && encendida.codigo, ...(AC && AC.estado ? AC.estado() : {}) }),
    enPantallaGolpe: () => { if (!golpe.visible) return null; raiz.updateMatrixWorld(true); const p = proyectar(golpe.getWorldPosition(V3())); return { x: p.x, y: p.y, dentro: p.dentro }; },
    get cuadros() { return cuadros; }, get vistaActual() { return vista; }, get vistaInicial() { return cfg.vistaInicial; }, get vistaEncender() { return cfg.vistaEncender || null; },
  };
  // lo propio del equipo (el rack: sacar el servidor sobre sus rieles), con sus getters vivos
  if (cfg.api) Object.defineProperties(api, Object.getOwnPropertyDescriptors(cfg.api({ marcarSucio: () => { sucio = true; }, aplicarDespiece, vivas: (l) => ponerVivas(l) })));
  return api;
}

// El motor de «Proyectos de visión»: un estudio de noche en 3D donde cada pieza llega volando a su lugar conforme lees
// los pasos. Es aparte de motor3d.js (los simuladores): aquí hay partículas, haces de luz y resplandor (bloom), y la
// escena siempre es oscura, en los dos temas, para que la luz del láser y de las lámparas se vea.
//
// Cada proyecto (site/proyectos/<id>.js) exporta `escala` (mm → mundo) y `construir(K)`, que devuelve:
//   { vistas: { nombre: { caja: [V3 min, V3 max], dir: V3 } }, vistaInicial, cuadro(t, dt, S), alJugar?(escena), estado?() }
// y registra sus piezas con K.pieza(id, …) y sus cables con K.cable(id, …). La página dice qué se ve en cada tarjeta:
//   { modo: 'armar' | 'vivo' | 'despiece', hasta: <índice del paso>, vista, etiquetas: [ids], accion }
// S, lo que recibe cuadro(): { modo, accion, tAccion (s desde que empezó la acción), juego (lo que calculó el motor
// de números), k (0–1, qué tan armado está), listo(id) (0–1, qué tanto llegó esa pieza) }.
import * as THREE from '../vendor/three/three-0.170.0-proy1.min.js';

export const V3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const facil = (u) => (u < 0.5 ? 4 * u * u * u : 1 - (-2 * u + 2) ** 3 / 2);
const llega = (u) => 1 - (1 - u) ** 4;                       // entra rápido y se asienta despacio
const tope = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));

export function crearProyecto3D(contenedor, { construir, escala = 0.01 }, { nombres = {}, quieto = false, alTocar = () => {}, alConstruir = null } = {}) {
  const canvas = document.createElement('canvas');
  canvas.className = 'proy3d__lienzo';
  const dedo = !!(window.matchMedia && matchMedia('(pointer: coarse)').matches);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, dedo ? 1.4 : 1.75));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  contenedor.prepend(canvas);
  const capa = document.createElement('div'); capa.className = 'proy3d__etiquetas'; contenedor.appendChild(capa);

  const scene = new THREE.Scene();
  const FONDO = new THREE.Color(0x070b1a);
  scene.background = FONDO; scene.fog = new THREE.Fog(FONDO, 34, 90);
  const camara = new THREE.PerspectiveCamera(32, 1, 0.05, 220);
  const raiz = new THREE.Group(); raiz.scale.setScalar(escala); scene.add(raiz);

  // ------------------------------------------------------------------ la luz del estudio
  const pmrem = new THREE.PMREMGenerator(renderer), cuartoLuz = new THREE.RoomEnvironment();
  scene.environment = pmrem.fromScene(cuartoLuz, 0.04).texture; scene.environmentIntensity = 0.42;
  cuartoLuz.dispose(); pmrem.dispose();
  const sol = new THREE.DirectionalLight(0xfff1dc, 2.4); sol.position.set(9, 16, 10);
  const contra = new THREE.DirectionalLight(0x5f86ff, 0.85); contra.position.set(-12, 7, -11);
  const hemi = new THREE.HemisphereLight(0x9db4ff, 0x10131f, 0.55);
  scene.add(sol, sol.target, contra, hemi);
  if (!dedo) {
    renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    sol.castShadow = true; sol.shadow.mapSize.set(2048, 2048); sol.shadow.bias = -0.0004; sol.shadow.normalBias = 0.02;
    const c = sol.shadow.camera; c.left = -16; c.right = 16; c.top = 16; c.bottom = -16; c.near = 1; c.far = 60;
  }

  // ------------------------------------------------------------------ materiales
  const std = (color, rough = 0.55, metal = 0.1, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: metal, ...extra });
  const brilla = (color, fuerza = 2.2, extra = {}) => { const c = new THREE.Color(color).multiplyScalar(fuerza); return new THREE.MeshBasicMaterial({ color: c, toneMapped: false, ...extra }); };
  // luz que se suma (haces, planos de láser, conos de visión): no tapa ni hace sombra
  const haz = (color, opacidad = 0.25, extra = {}) => new THREE.MeshBasicMaterial({ color, transparent: true, opacity: opacidad, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide, toneMapped: false, ...extra });
  const lienzoTex = (w, h, dibujar, repetir = null) => {
    const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d'); dibujar(x, w, h);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
    if (repetir) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repetir); }
    return Object.assign(t, { lienzo: c, x, redibujar: (f) => { f(x, w, h); t.needsUpdate = true; } });
  };
  const azar = (semilla = 7) => { let s = semilla; return () => ((s = (s * 16807) % 2147483647) / 2147483647); };
  const pistas = lienzoTex(256, 256, (x, N) => {
    const r = azar(11); x.fillStyle = '#cfcfcf'; x.fillRect(0, 0, N, N); x.strokeStyle = '#fff'; x.lineCap = 'round';
    for (let k = 0; k < 60; k++) { let px = Math.round(r() * 64) * 4, py = Math.round(r() * 64) * 4; x.lineWidth = r() < 0.8 ? 1.2 : 3; x.beginPath(); x.moveTo(px, py); for (let j = 0; j < 3; j++) { const a = Math.floor(r() * 8) * Math.PI / 4, l = 12 + r() * 50; px += Math.cos(a) * l; py += Math.sin(a) * l; x.lineTo(px, py); } x.stroke(); }
  }, [2, 2]);
  const cepillo = lienzoTex(256, 256, (x, N) => { const r = azar(5); x.fillStyle = '#ddd'; x.fillRect(0, 0, N, N); for (let k = 0; k < 900; k++) { x.fillStyle = `rgba(${r() < 0.5 ? '255,255,255' : '120,120,120'},${0.05 + r() * 0.12})`; x.fillRect(0, r() * N, N, 1); } }, [1, 1]);
  const seguridad = lienzoTex(128, 128, (x, N) => { x.fillStyle = '#e8b414'; x.fillRect(0, 0, N, N); x.fillStyle = '#15161a'; for (let k = -2; k < 4; k++) { x.beginPath(); x.moveTo(k * 64, N); x.lineTo(k * 64 + 32, N); x.lineTo(k * 64 + 32 + N, 0); x.lineTo(k * 64 + N, 0); x.fill(); } }, [1, 1]);
  const MT = {
    acero: std(0xaeb4bd, 0.34, 0.92, { map: cepillo }), aceroOsc: std(0x5b616c, 0.42, 0.85), alu: std(0xc6cbd3, 0.3, 0.88), aluNegro: std(0x23262d, 0.42, 0.55),
    chapa: std(0x343a46, 0.5, 0.35), plastico: std(0x1c1f26, 0.5, 0.05), gris: std(0x868d99, 0.55, 0.1), blanco: std(0xe6e7ea, 0.45, 0.05),
    goma: std(0x111216, 0.92, 0), cobre: std(0xc87f4c, 0.28, 0.95), oro: std(0xd9ae48, 0.26, 0.95), chip: std(0x131418, 0.3, 0.15),
    pcb: std(0x1f6b48, 0.5, 0.12, { map: pistas }), pcbAzul: std(0x214a86, 0.5, 0.12, { map: pistas }), pcbNegra: std(0x3a4049, 0.5, 0.12, { map: pistas }),
    vidrio: new THREE.MeshPhysicalMaterial({ color: 0x9fc4ff, roughness: 0.05, metalness: 0, transparent: true, opacity: 0.22, clearcoat: 1, depthWrite: false }),
    lente: new THREE.MeshPhysicalMaterial({ color: 0x0b1230, roughness: 0.04, metalness: 0.2, clearcoat: 1, clearcoatRoughness: 0.02 }),
    amarillo: std(0xe8b414, 0.5, 0.1), naranja: std(0xe8641e, 0.5, 0.1), rojo: std(0xc8322b, 0.5, 0.08), azul: std(0x2f6fd6, 0.5, 0.08), verde: std(0x2f9e58, 0.5, 0.08),
    banda: std(0x20232a, 0.85, 0.05), concreto: std(0x3a3f4c, 0.95, 0), carton: std(0xb98f5a, 0.85, 0), seguridad: std(0xffffff, 0.55, 0.1, { map: seguridad }),
    ledVerde: brilla(0x3dff96), ledRojo: brilla(0xff3b30), ledAzul: brilla(0x4aa3ff), ledAmbar: brilla(0xffb02e), luzBlanca: brilla(0xffffff, 3),
  };

  // ------------------------------------------------------------------ geometría
  const cajaGeo = (w, h, d, bisel) => {
    const m = Math.min(w, h, d), b = bisel ?? Math.min(m * 0.12, 3); if (b <= 0.02 * m) return new THREE.BoxGeometry(w, h, d);
    const f = new THREE.Shape(), x = w / 2 - b, y = h / 2 - b;
    f.moveTo(-x, -y); f.lineTo(x, -y); f.lineTo(x, y); f.lineTo(-x, y); f.lineTo(-x, -y);
    const g = new THREE.ExtrudeGeometry(f, { depth: d - 2 * b, bevelEnabled: true, bevelThickness: b, bevelSize: b, bevelSegments: 2, steps: 1 });
    g.translate(0, 0, -(d - 2 * b) / 2); return g;
  };
  const pon = (m, x, y, z, padre) => { m.position.set(x, y, z); m.castShadow = m.receiveShadow = !(m.material.transparent || m.material.isMeshBasicMaterial); padre.add(m); return m; };
  const caja = (w, h, d, mat, x, y, z, padre, bisel) => pon(new THREE.Mesh(cajaGeo(w, h, d, bisel), mat), x, y, z, padre);
  const cil = (r, h, mat, x, y, z, padre, { eje = 'y', seg = 32, r2 = r, abierto = false } = {}) => { const g = new THREE.CylinderGeometry(r2, r, h, seg, 1, abierto); if (eje === 'x') g.rotateZ(-Math.PI / 2); if (eje === 'z') g.rotateX(Math.PI / 2); return pon(new THREE.Mesh(g, mat), x, y, z, padre); };
  const esfera = (r, mat, x, y, z, padre, seg = 24) => pon(new THREE.Mesh(new THREE.SphereGeometry(r, seg, Math.ceil(seg * 0.7)), mat), x, y, z, padre);
  const torno = (perfil, mat, x, y, z, padre, seg = 40) => pon(new THREE.Mesh(new THREE.LatheGeometry(perfil.map(([a, b]) => new THREE.Vector2(a, b)), seg), mat), x, y, z, padre);
  const copias = (geo, mat, puestos, padre) => { const m = new THREE.InstancedMesh(geo, mat, puestos.length), M = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), s = V3(1, 1, 1); puestos.forEach((p, i) => { const [x, y, z, rx = 0, ry = 0, rz = 0] = p; m.setMatrixAt(i, M.compose(V3(x, y, z), q.setFromEuler(e.set(rx, ry, rz)), s)); }); m.castShadow = m.receiveShadow = !mat.transparent && !mat.isMeshBasicMaterial; padre.add(m); return m; };
  const tubo = (puntos, r, mat, padre, seg = 48, lados = 10) => { const c = new THREE.CatmullRomCurve3(puntos, false, 'centripetal'); const m = new THREE.Mesh(new THREE.TubeGeometry(c, seg, r, lados, false), mat); m.castShadow = !mat.transparent && !mat.isMeshBasicMaterial; padre.add(m); return Object.assign(m, { curva: c }); };
  const tornillos = (r, puestos, padre, eje = 'y') => { const g = new THREE.CylinderGeometry(r, r, r * 0.9, 6); if (eje === 'z') g.rotateX(Math.PI / 2); if (eje === 'x') g.rotateZ(Math.PI / 2); return copias(g, MT.aceroOsc, puestos, padre); };
  // la rejilla de un tubo de perfil de aluminio ranurado (40 × 40), el esqueleto de casi cualquier celda
  const perfil = (largo, x, y, z, padre, eje = 'y', lado = 40) => { const g = new THREE.Group(), d = { x: [largo, lado, lado], y: [lado, largo, lado], z: [lado, lado, largo] }[eje]; caja(...d, MT.alu, 0, 0, 0, g, 1.5); const r = lado * 0.2, e = 0.6; for (const s of [-1, 1]) { if (eje !== 'x') caja(e, eje === 'y' ? largo * 0.999 : r, eje === 'z' ? largo * 0.999 : r, MT.aluNegro, s * lado / 2, 0, 0, g, 0); if (eje !== 'y') caja(eje === 'x' ? largo * 0.999 : r, e, eje === 'z' ? largo * 0.999 : r, MT.aluNegro, 0, s * lado / 2, 0, g, 0); if (eje !== 'z') caja(eje === 'x' ? largo * 0.999 : r, eje === 'y' ? largo * 0.999 : r, e, MT.aluNegro, 0, 0, s * lado / 2, g, 0); } g.position.set(x, y, z); padre.add(g); return g; };
  // una cámara industrial (29 × 29 mm el cuerpo clásico): mira hacia −y de su grupo; gírala entera
  const camaraInd = (padre, { lado = 29, largo = 42, lente = 34, rLente = 15, mat = MT.aluNegro } = {}) => {
    const g = new THREE.Group(); padre.add(g);
    caja(lado, largo, lado, mat, 0, largo / 2, 0, g, 1.5);
    for (let k = 0; k < 4; k++) caja(lado + 0.8, 1.2, lado + 0.8, MT.aceroOsc, 0, largo * (0.3 + k * 0.14), 0, g, 0);
    cil(rLente * 0.95, 5, MT.alu, 0, -2.5, 0, g); cil(rLente, lente, MT.plastico, 0, -5 - lente / 2, 0, g);
    for (const k of [0.3, 0.62]) cil(rLente + 0.9, lente * 0.16, MT.goma, 0, -5 - lente * k, 0, g, { seg: 40 });
    cil(rLente * 0.8, 1, MT.lente, 0, -5 - lente - 0.2, 0, g); cil(rLente * 0.35, 10, MT.gris, 0, largo + 5, 0, g); caja(3, 1, 3, MT.ledVerde, lado * 0.3, largo + 0.5, lado * 0.3, g, 0);
    return g;
  };
  const particulas = (n, { tam = 6, color = 0xffffff, opacidad = 1, suma = true } = {}, padre = raiz) => {
    const g = new THREE.BufferGeometry(), pos = new Float32Array(n * 3), col = new Float32Array(n * 3); const c0 = new THREE.Color(color);
    for (let i = 0; i < n; i++) { pos[i * 3 + 1] = -1e6; col[i * 3] = c0.r; col[i * 3 + 1] = c0.g; col[i * 3 + 2] = c0.b; }
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3).setUsage(THREE.DynamicDrawUsage)); g.setAttribute('color', new THREE.BufferAttribute(col, 3).setUsage(THREE.DynamicDrawUsage));
    const punto = lienzoTex(32, 32, (x) => { const d = x.createRadialGradient(16, 16, 0, 16, 16, 16); d.addColorStop(0, '#fff'); d.addColorStop(0.45, 'rgba(255,255,255,.85)'); d.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = d; x.fillRect(0, 0, 32, 32); });
    const m = new THREE.Points(g, new THREE.PointsMaterial({ size: tam * escala, map: punto, vertexColors: true, transparent: true, opacity: opacidad, depthWrite: false, sizeAttenuation: true, toneMapped: false, blending: suma ? THREE.AdditiveBlending : 1 }));
    m.frustumCulled = false; padre.add(m); const tmp = new THREE.Color();
    return { malla: m, n, pos, col, poner(i, x, y, z, color2, fuerza = 1) { pos[i * 3] = x; pos[i * 3 + 1] = y; pos[i * 3 + 2] = z; if (color2 !== undefined) { tmp.set(color2); col[i * 3] = tmp.r * fuerza; col[i * 3 + 1] = tmp.g * fuerza; col[i * 3 + 2] = tmp.b * fuerza; } }, quitar(i) { pos[i * 3 + 1] = -1e6; }, listo() { g.attributes.position.needsUpdate = true; g.attributes.color.needsUpdate = true; } };
  };
  const lineas = (max, color = 0xffffff, opacidad = 0.8, padre = raiz) => { const g = new THREE.BufferGeometry(), pos = new Float32Array(max * 6); g.setAttribute('position', new THREE.BufferAttribute(pos, 3).setUsage(THREE.DynamicDrawUsage)); g.setDrawRange(0, 0); const m = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color, transparent: true, opacity: opacidad, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false })); m.frustumCulled = false; padre.add(m); return { malla: m, poner(lista) { const n = Math.min(max, lista.length); for (let i = 0; i < n; i++) { const [a, b] = lista[i]; pos.set([a.x, a.y, a.z, b.x, b.y, b.z], i * 6); } g.setDrawRange(0, n * 2); g.attributes.position.needsUpdate = true; } }; };
  // una pantalla encendida (tablero, monitor): se dibuja con el contexto 2D y se vuelve a dibujar cuando quieras
  const pantalla = (w, h, px, dibujar, padre) => { const t = lienzoTex(px, Math.round(px * h / w), dibujar); const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: t, toneMapped: false })); padre.add(m); return Object.assign(m, { redibujar: t.redibujar }); };

  // ------------------------------------------------------------------ piezas y cables que llegan
  const piezas = {}, cables = {};
  // desde: de dónde llega volando (mm, relativo); sale: hacia dónde se aparta en el despiece (mm); giro: con cuánto giro entra
  function pieza(id, { desde = [0, 900, 0], sale = [0, 0, 0], giro = [0, 0, 0], padre = raiz } = {}) {
    if (piezas[id]) return piezas[id].g;
    const g = new THREE.Group(), base = new THREE.Group(); padre.add(base); base.add(g); g.userData.pieza = id;
    piezas[id] = { id, g, base, desde: V3(...desde), sale: V3(...sale), giro, k: 0, meta: 0, espera: 0, etq: null };
    return g;
  }
  function cable(id, puntos, r = 3, mat = MT.goma, padre = raiz) {
    const m = tubo(puntos, r, mat, padre, 80, 8), n = m.geometry.index.count;
    const pulso = new THREE.Mesh(new THREE.SphereGeometry(r * 1.7, 12, 8), brilla(0x7fd4ff, 2.5)); pulso.visible = false; padre.add(pulso);
    cables[id] = { id, m, n, curva: m.curva, k: 0, meta: 0, espera: 0, pulso, activo: false, color: null };
    m.userData.cable = id; return cables[id];
  }
  const nombrar = (id) => nombres[id] || id;
  const piso = (lado = 60000) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(lado, lado), std(0x141a2e, 0.72, 0.15)); m.rotation.x = -Math.PI / 2; m.receiveShadow = true; raiz.add(m);
    const g = lienzoTex(256, 256, (x, N) => { x.clearRect(0, 0, N, N); x.strokeStyle = 'rgba(120,150,255,.55)'; x.lineWidth = 2; x.strokeRect(0, 0, N, N); x.strokeStyle = 'rgba(120,150,255,.16)'; x.lineWidth = 1; for (let k = 1; k < 4; k++) { x.beginPath(); x.moveTo(k * 64, 0); x.lineTo(k * 64, N); x.moveTo(0, k * 64); x.lineTo(N, k * 64); x.stroke(); } }, [lado / (4 / escala), lado / (4 / escala)]);
    const r = new THREE.Mesh(new THREE.PlaneGeometry(lado, lado), new THREE.MeshBasicMaterial({ map: g, transparent: true, opacity: 0.22, depthWrite: false })); r.rotation.x = -Math.PI / 2; r.position.y = 0.02 / escala; raiz.add(r); return m; };

  const K = { THREE, V3, MT, std, brilla, haz, lienzoTex, azar, tope, facil, llega, raiz, scene, escala, caja, cajaGeo, cil, esfera, torno, copias, tubo, tornillos, perfil, camaraInd, particulas, lineas, pantalla, pieza, piezas, cable, cables, piso, luces: { sol, contra, hemi }, dedo, quieto };
  const cfg = construir(K);
  if (alConstruir) alConstruir(K, cfg);      // el visor del Dojo (kits/vision-mundo/visor) agrega aquí la acción que mueve tu programa

  // ------------------------------------------------------------------ el resplandor
  let composer = null, bloom = null;
  if (!dedo) {
    composer = new THREE.EffectComposer(renderer, new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4 }));
    composer.addPass(new THREE.RenderPass(scene, camara));
    bloom = new THREE.UnrealBloomPass(new THREE.Vector2(256, 256), cfg.resplandor ?? 0.5, 0.5, 1.15); composer.addPass(bloom); composer.addPass(new THREE.OutputPass());
  }

  // ------------------------------------------------------------------ la cámara
  let ancho = 1, alto = 1; const mira = V3(), esf = { r: 20, th: 0.6, ph: 1.1 };
  let vista = null, tw = null, tocada = 0;
  const cajaMundo = (v) => new THREE.Box3(v.caja[0].clone().min(v.caja[1]).multiplyScalar(escala), v.caja[0].clone().max(v.caja[1]).multiplyScalar(escala));
  function destino(nombre) {
    const v = cfg.vistas[nombre] || cfg.vistas[cfg.vistaInicial], b = cajaMundo(v), c = b.getCenter(V3()), d = v.dir.clone().normalize();
    const fv = Math.tan(camara.fov * Math.PI / 360), fh = fv * camara.aspect, der = V3().crossVectors(V3(0, 1, 0), d).normalize(), arr = V3().crossVectors(d, der);
    let r = 0; for (let i = 0; i < 8; i++) { const p = V3(i & 1 ? b.max.x : b.min.x, i & 2 ? b.max.y : b.min.y, i & 4 ? b.max.z : b.min.z).sub(c), f = p.dot(d); r = Math.max(r, Math.abs(p.dot(der)) / fh + f, Math.abs(p.dot(arr)) / fv + f); }
    return { c, r: r * 1.08, th: Math.atan2(d.x, d.z), ph: Math.acos(tope(d.y, -1, 1)) };
  }
  function ponerVista(nombre, animar = true) {
    if (!cfg.vistas[nombre]) nombre = cfg.vistaInicial; vista = nombre; const q = destino(nombre);
    let dth = q.th - esf.th; dth = Math.atan2(Math.sin(dth), Math.cos(dth));
    if (!animar || quieto) { mira.copy(q.c); Object.assign(esf, { r: q.r, th: q.th, ph: q.ph }); tw = null; return; }
    tw = { t0: performance.now(), dur: 1500, a: { c: mira.clone(), ...esf }, b: { ...q, th: esf.th + dth } }; tocada = 0;
  }
  // tocar una pieza de la lista: la cámara se acerca a ella sin perder de vista lo que la rodea
  function enfocar(id) {
    const p = piezas[id]; if (!p || p.k < 0.7) return; const b = new THREE.Box3().setFromObject(p.g), q = destino(vista); if (b.isEmpty()) return;
    const r = tope(b.getSize(V3()).length() * 2.1, q.r * 0.3, q.r); let dth = q.th - esf.th; dth = Math.atan2(Math.sin(dth), Math.cos(dth));
    if (quieto) { mira.copy(b.getCenter(V3())); Object.assign(esf, { r, th: q.th, ph: q.ph }); return; }
    tw = { t0: performance.now(), dur: 1100, a: { c: mira.clone(), ...esf }, b: { c: b.getCenter(V3()), r, th: esf.th + dth, ph: q.ph } }; tocada = 0;
  }
  const deriva = () => (quieto || tocada ? 0 : Math.sin(performance.now() / 5200) * 0.07);
  function ponCamara(ahora) {
    if (tw) { const u = tope((ahora - tw.t0) / tw.dur), e = facil(u), z = (a, b) => a + (b - a) * e; mira.lerpVectors(tw.a.c, tw.b.c, e); esf.r = z(tw.a.r, tw.b.r) * (1 + 0.1 * Math.sin(Math.PI * u)); esf.th = z(tw.a.th, tw.b.th); esf.ph = z(tw.a.ph, tw.b.ph); if (u >= 1) tw = null; }
    const th = esf.th + deriva(), s = Math.sin(esf.ph);
    camara.position.set(mira.x + esf.r * s * Math.sin(th), Math.max(0.15, mira.y + esf.r * Math.cos(esf.ph)), mira.z + esf.r * s * Math.cos(th)); camara.lookAt(mira);
    sol.target.position.copy(mira); sol.position.copy(mira).add(V3(9, 16, 10));
  }
  const dedos = new Map(); let mov = 0;
  canvas.addEventListener('pointerdown', (e) => { dedos.set(e.pointerId, [e.clientX, e.clientY]); mov = 0; if (e.pointerType === 'mouse') canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointermove', (e) => { const p = dedos.get(e.pointerId); if (!p) return; const dx = e.clientX - p[0], dy = e.clientY - p[1]; mov += Math.abs(dx) + Math.abs(dy); tw = null; tocada = 1;
    if (dedos.size === 2) { const o = [...dedos.entries()].find(([k]) => k !== e.pointerId)[1], antes = Math.hypot(p[0] - o[0], p[1] - o[1]), ya = Math.hypot(e.clientX - o[0], e.clientY - o[1]); acercar(antes / Math.max(20, ya)); } else { esf.th -= dx * 0.006; if (e.pointerType === 'mouse') esf.ph = tope(esf.ph - dy * 0.005, 0.12, 1.55); }
    dedos.set(e.pointerId, [e.clientX, e.clientY]); });
  const suelta = (e) => { if (dedos.delete(e.pointerId) && mov < 6 && e.type === 'pointerup') tocar(e); };
  canvas.addEventListener('pointerup', suelta); canvas.addEventListener('pointercancel', suelta); canvas.addEventListener('dblclick', () => ponerVista(vista));
  canvas.addEventListener('wheel', (e) => { if (!e.ctrlKey && !e.metaKey) return; e.preventDefault(); acercar(Math.exp(tope(e.deltaY, -60, 60) * 0.006)); }, { passive: false });
  function acercar(f) { tw = null; tocada = 1; esf.r = tope(esf.r * f, 1.2, 80); }
  const rayo = new THREE.Raycaster();
  function tocar(ev) { const r = canvas.getBoundingClientRect(); rayo.setFromCamera(new THREE.Vector2(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1), camara);
    const h = rayo.intersectObject(raiz, true).find((x) => { let o = x.object; if (o.isPoints || o.isLineSegments || (o.material && o.material.blending === THREE.AdditiveBlending)) return false; while (o) { if (!o.visible) return false; if (o.userData.pieza) { x.id = o.userData.pieza; return true; } o = o.parent; } return false; });
    elegida = S.elegida = h ? h.id : null; alTocar(elegida); }

  // ------------------------------------------------------------------ qué se ve (cada tarjeta de la página lo dice)
  const S = { modo: 'vivo', accion: null, tAccion: 0, juego: null, k: 1, listo: (id) => (piezas[id] ? piezas[id].k : cables[id] ? cables[id].k : 0) };
  let elegida = null, etiquetas = new Set(), desp = 0, despMeta = 0, tAccion0 = 0;
  function mostrar({ modo = 'armar', puestas = null, nuevas = [], vista: v, etiquetas: et = [], accion = null } = {}, animar = true) {
    const todas = puestas === null, ahora = performance.now(), ani = animar && !quieto; let n = 0;
    const orden = (id) => { const i = nuevas.indexOf(id); return i < 0 ? 0 : i; };
    for (const p of [...Object.values(piezas), ...Object.values(cables)]) {
      const si = todas || puestas.has(p.id) ? 1 : 0; if (p.meta !== si) { p.meta = si; p.espera = ani && si ? ahora + (nuevas.length ? orden(p.id) * 420 : (n++ % 12) * 60) : 0; }
      if (!ani) p.k = si;
    }
    if (accion !== S.accion || modo !== S.modo || modo === 'armar') { tAccion0 = ahora; }   // en el armado cada tarjeta empieza su acción de cero
    S.modo = modo; S.accion = accion; despMeta = modo === 'despiece' ? 1 : 0; if (!ani) desp = despMeta;
    etiquetas = new Set(et); elegida = S.elegida = null; S.k = todas ? 1 : puestas.size / Math.max(1, Object.keys(piezas).length);
    if (v) ponerVista(v, ani);
  }
  const etqs = {};
  function pintarEtiquetas() {
    const quiere = new Set([...etiquetas, ...(elegida ? [elegida] : [])]);
    for (const id of Object.keys(etqs)) if (!quiere.has(id)) etqs[id].hidden = true;
    const puestos = [];
    for (const id of quiere) { const p = piezas[id]; if (!p) continue; let e = etqs[id]; if (!e) { e = etqs[id] = document.createElement('span'); e.className = 'proy3d__etq'; e.textContent = nombrar(id); capa.appendChild(e); }
      if (p.k < 0.7) { e.hidden = true; continue; }
      const b = new THREE.Box3().setFromObject(p.g), m = b.getCenter(V3()), s = V3(m.x, b.max.y, m.z).project(camara), c = m.project(camara), x = (c.x * 0.5 + 0.5) * ancho; let y = (-c.y * 0.5 + 0.5) * alto; const sube = Math.abs(s.y - c.y) * 0.5 * alto; if (c.z > 1 || x < 0 || x > ancho || y < 0 || y > alto) { e.hidden = true; continue; }
      e.hidden = false; if (sube < alto * 0.16) y -= sube + 15;               // arriba de la pieza, para no taparla; en las muy grandes, encima
      y = tope(y, 58, alto - 64); const w = e.offsetWidth / 2 + 4, xx = tope(x, w, ancho - w); for (const [px, py, pw] of puestos) if (Math.abs(px - xx) < pw + w && Math.abs(py - y) < 26) y = py + 27; puestos.push([xx, y, w]);
      e.classList.toggle('is-elegida', id === elegida); e.style.transform = `translate(${xx.toFixed(1)}px,${tope(y, 14, alto - 14).toFixed(1)}px) translate(-50%,-50%)`; }
  }

  // ------------------------------------------------------------------ el reloj
  let vivo = true, enPantalla = true, antes = performance.now(), cuadros = 0, t = 0, lento = 0;
  function medir() { const r = contenedor.getBoundingClientRect(); ancho = Math.max(2, r.width); alto = Math.max(2, r.height); renderer.setSize(ancho, alto, false); if (composer) { composer.setPixelRatio(renderer.getPixelRatio()); composer.setSize(ancho, alto); } camara.aspect = ancho / alto; camara.updateProjectionMatrix(); if (vista && !tocada) ponerVista(vista, false); }
  const ro = new ResizeObserver(medir); ro.observe(contenedor);
  const io = new IntersectionObserver((e) => { enPantalla = e[e.length - 1].isIntersecting; }); io.observe(contenedor);
  function avanzar(ahora, dt) {
    t += dt; S.tAccion = (ahora - tAccion0) / 1000; desp += (despMeta - desp) * Math.min(1, dt * 4);
    for (const p of Object.values(piezas)) {
      if (ahora >= p.espera && p.k !== p.meta) p.k = p.meta > p.k ? Math.min(1, p.k + dt / 1.15) : Math.max(0, p.k - dt / 0.45);
      const e = llega(p.k); p.base.visible = p.k > 0.001; p.base.position.copy(p.desde).multiplyScalar(1 - e).addScaledVector(p.sale, desp);
      p.base.rotation.set(p.giro[0] * (1 - e), p.giro[1] * (1 - e), p.giro[2] * (1 - e));
    }
    for (const c of Object.values(cables)) {
      if (ahora >= c.espera && c.k !== c.meta) c.k = c.meta > c.k ? Math.min(1, c.k + dt / 1.6) : Math.max(0, c.k - dt / 0.4);
      const v = c.k * (1 - Math.min(1, desp * 1.6)); c.m.visible = v > 0.01; c.m.geometry.setDrawRange(0, Math.floor((c.n * facil(tope(v))) / 48) * 48);
      const pul = c.activo && c.k > 0.98 && desp < 0.05; c.pulso.visible = pul; if (pul) { const u = (t * (c.ritmo || 0.5)) % 1; c.pulso.position.copy(c.curva.getPointAt(u)); if (c.color !== null) c.pulso.material.color.set(c.color).multiplyScalar(2.5); }
    }
    if (cfg.cuadro) cfg.cuadro(t, dt, S);
  }
  renderer.info.autoReset = false;
  function dibujar(ahora) { renderer.info.reset(); ponCamara(ahora); if (composer) composer.render(); else renderer.render(scene, camara); pintarEtiquetas(); cuadros++; }
  function cuadro(ahora) {
    if (!vivo) return; requestAnimationFrame(cuadro);
    const dt = tope((ahora - antes) / 1000, 0, 0.05), real = ahora - antes; antes = ahora; if (!enPantalla || document.hidden) return;
    // con «menos movimiento» solo cambia al pasar de tarjeta o al mover un control: el reloj de la acción corre, sin cámara ni vuelos
    avanzar(ahora, quieto ? 0 : dt); dibujar(ahora);
    // si la tarjeta gráfica no puede, se quita el resplandor y luego la definición
    lento = real > 42 ? lento + 1 : Math.max(0, lento - 1); if (lento > 50) { lento = 0; if (composer) composer = null; else if (renderer.getPixelRatio() > 1) { renderer.setPixelRatio(1); medir(); } }
  }
  medir(); ponerVista(cfg.vistaInicial, false); mostrar({ modo: 'vivo', puestas: null, vista: cfg.vistaInicial }, false); requestAnimationFrame(cuadro);

  return {
    mostrar, vista: ponerVista, acercar, girar: (dx) => { tw = null; tocada = 1; esf.th += dx; },
    jugar(j) { S.juego = j; if (cfg.alJugar) cfg.alJugar(j, S); },
    elegir: (id) => { elegida = S.elegida = id; if (piezas[id]) enfocar(id); },
    get cuadros() { return cuadros; }, get dibujos() { return renderer.info.render.calls; }, get triangulos() { return renderer.info.render.triangles; }, vistas: Object.keys(cfg.vistas), piezas: Object.keys(piezas), cables: Object.keys(cables),
    // para las capturas y las pruebas: adelantar n segundos de golpe, sin esperar al reloj
    adelantar(seg = 2) { const paso = 1 / 30; let a = performance.now(); if (tw) { tw = null; ponerVista(vista, false); } for (const p of [...Object.values(piezas), ...Object.values(cables)]) p.espera = 0; for (let k = 0; k < seg / paso; k++) { a += paso * 1000; tAccion0 -= paso * 1000; avanzar(performance.now(), paso); } dibujar(performance.now()); },
    estado: () => ({ modo: S.modo, accion: S.accion, vista, visibles: Object.values(piezas).filter((p) => p.meta).length, cables: Object.values(cables).filter((c) => c.meta).length, ...(cfg.estado ? cfg.estado() : {}) }),
    muestra() { dibujar(performance.now()); const c = document.createElement('canvas'); c.width = 64; c.height = 40; const x = c.getContext('2d'); x.drawImage(canvas, 0, 0, 64, 40); const d = x.getImageData(0, 0, 64, 40).data, s = new Set(); for (let i = 0; i < d.length; i += 4) s.add(`${d[i] >> 4},${d[i + 1] >> 4},${d[i + 2] >> 4}`); return s.size; },
    destruir() { vivo = false; ro.disconnect(); io.disconnect(); renderer.dispose(); canvas.remove(); capa.remove(); },
  };
}

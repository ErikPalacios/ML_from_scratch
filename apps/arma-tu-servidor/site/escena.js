// La escena 3D de «Hazle una pregunta»: el despacho y su servidor, con three.js empaquetado en vendor/ (sin CDN: abre
// sin conexión). Solo LEE el estado del motor (motor/servidor.mjs): no calcula tiempos ni inventa números. Lo que dibuja:
//   - el cuarto: 3 escritorios con hasta 9 lugares, las personas (tecleando mientras escriben su pregunta), sus monitores
//     (esperando en ámbar, recibiendo en verde) y el tuyo, donde se escribe la respuesta;
//   - el cable: preguntas que viajan como luz azul (la tuya, naranja) hasta el balanceador y de ahí a una GPU, y tokens
//     de respuesta que regresan en verde al escritorio de quien preguntó;
//   - el servidor 4U sacado del rack sobre sus rieles, abierto, con sus GPUs: la fila de prompts flotando delante de
//     cada una, la barra del prefill sobre la tarjeta, y un panel por GPU con fila, lectura, tokens/s y memoria;
//   - el reloj de la pared, que marca el tiempo simulado.
// Se dibuja solo cuando algo cambia (o se mueve) y nunca fuera de pantalla. La cámara es fija por vista (Todo, Oficina,
// Servidor): sin órbita libre, que en el celular le roba el scroll a la página.
import * as THREE from './vendor/three/three-0.170.0-2.min.js';

const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const facil = (u) => (u < 0.5 ? 2 * u * u : 1 - (-2 * u + 2) ** 2 / 2);

// ---------------------------------------------------------------- la distribución del despacho (metros, aprox.)
const FILAS_Z = [-2.75, -0.85, 1.05];           // los 3 escritorios, del fondo al frente
const DESK_X = -4.0, ASIENTOS_X = [-0.9, 0, 0.9];
// el orden de los lugares: tú al centro del escritorio del frente; luego los demás
const LUGARES = [[2, 1], [2, 0], [2, 2], [1, 0], [1, 1], [1, 2], [0, 0], [0, 1], [0, 2]];
// un rack bajo (sin los equipos de relleno de abajo): el servidor queda al ras del piso y el balanceador encima
const RACK = { x: 3.3, z: -1.75, w: 1.3, h: 1.45, d: 1.2 };
const CHASIS = { y: 0.1, h: 0.42, z0: -1.75, z1: 0.1, w: 1.22 };
const GPU_X = [2.9, 3.3, 3.7];
const BAL = { y: 0.88 };
// el cuarto del servidor en grande: el rack, el chasis y los paneles se dibujan a escala SALA.s, con el servidor abierto
// llenando su cuarto, apoyado sobre el piso elevado. Las medidas de
// RACK, CHASIS, GPU_X y BAL son las de antes de escalar: W() lleva un punto de esas medidas a las del cuarto.
const SALA = { s: 2.2, x: 2.4, y: 0.03, z: -2.6 };       // dónde queda la base del rack: x, z y la altura del piso elevado
const W = (x, y, z) => (typeof x === 'object' ? W(x.x, x.y, x.z) : V3(SALA.x + (x - 3.3) * SALA.s, SALA.y + y * SALA.s, SALA.z + (z + 1.75) * SALA.s));

export function crearEscena(contenedor, D, { alTocar } = {}) {
  const canvas = document.createElement('canvas');
  canvas.className = 'escena3d';
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: (window.devicePixelRatio || 1) < 2, alpha: true, powerPreference: 'low-power' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
  renderer.setClearColor(0x000000, 0);
  contenedor.prepend(canvas);
  const capaHtml = document.createElement('div');
  capaHtml.className = 'escena3d__etiquetas';
  contenedor.appendChild(capaHtml);

  let sucio = true, cuadros = 0;
  const scene = new THREE.Scene();
  const camara = new THREE.PerspectiveCamera(32, 1, 0.1, 80);
  const N = D.reto.estado.replicas;
  const TX = D.textos.escena;

  // ---------------------------------------------------------------- colores del tema (se repintan al cambiar el tema)
  const css = () => getComputedStyle(document.documentElement);
  const ROLES = {
    piso: '--surface-2', pared: '--tm-card', borde: '--rule-strong', tinta: '--tm-ink', tenue: '--tm-ink3', mesa: '--tm-card',
    metal: '--tm-mon', azul: '--b', verde: '--g', amarillo: '--yt', naranja: '--o', morado: '--p', marino: '--navy', fondo: '--tm-bg',
  };
  const mats = {};      // rol → [materiales]
  const mat = (rol, { basico = false, opacidad = 1, extra = {} } = {}) => {
    const m = basico ? new THREE.MeshBasicMaterial({ ...extra }) : new THREE.MeshLambertMaterial({ ...extra });
    if (opacidad < 1) { m.transparent = true; m.opacity = opacidad; m.depthWrite = false; }
    (mats[rol] ||= []).push(m);
    return m;
  };
  const fijo = (hex, opts = {}) => new THREE.MeshLambertMaterial({ color: hex, ...opts });
  let C = {};
  let oscuro = false;
  function pintar() {
    const s = css();
    C = Object.fromEntries(Object.entries(ROLES).map(([k, v]) => [k, (s.getPropertyValue(v) || '#888').trim()]));
    const bg = new THREE.Color(C.fondo);
    oscuro = bg.r + bg.g + bg.b < 1.2;
    for (const [rol, lista] of Object.entries(mats)) for (const m of lista) m.color.set(rolColor(rol));
    luzHemi.intensity = oscuro ? 1.6 : 2.2;
    luzSol.intensity = oscuro ? 1.6 : 2.4;
    paneles.forEach((p) => { p.firma = ''; });
    monitorTu.firma = '';
    sucio = true;
  }
  // algunos roles se derivan: la pared un poco más oscura que la tarjeta, el piso de la oficina un poco más cálido
  function rolColor(rol) {
    const c = new THREE.Color();
    if (rol === 'piso') return c.set(C.piso).offsetHSL(0, 0, oscuro ? 0.02 : -0.03);
    if (rol === 'piso2') return c.set(C.piso).offsetHSL(0, 0, oscuro ? 0.06 : -0.08);
    if (rol === 'pared') return c.set(C.pared).offsetHSL(0, 0, oscuro ? 0.03 : -0.02);
    if (rol === 'mesa') return c.set(oscuro ? '#2A355F' : '#F3EBDD');
    if (rol === 'metal2') return c.set(C.metal).offsetHSL(0, 0, oscuro ? 0.12 : 0.18);
    if (rol === 'cable') return c.set(oscuro ? '#4A5A99' : '#2B3563');
    return c.set(C[rol] || '#888');
  }

  const luzHemi = new THREE.HemisphereLight(0xffffff, 0x8890b0, 2);
  const luzSol = new THREE.DirectionalLight(0xffffff, 2);
  luzSol.position.set(3, 8, 6);
  scene.add(luzHemi, luzSol);

  // ---------------------------------------------------------------- ayudantes de geometría
  const tocables = [];
  const caja = (w, h, d, material, x, y, z, padre = scene) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material);
    m.position.set(x, y, z);
    padre.add(m);
    return m;
  };
  const tocable = (obj, info) => { obj.userData.info = info; tocables.push(obj); return obj; };

  // ---------------------------------------------------------------- el cuarto
  caja(7.6, 0.06, 6.6, mat('piso'), -3.7, -0.03, -0.9);                       // piso de la oficina
  caja(4.6, 0.1, 6.6, mat('piso2'), 2.3, -0.02, -0.9);                        // piso elevado del cuarto del servidor
  for (let i = 0; i < 5; i++) caja(0.012, 0.004, 6.6, mat('borde', { opacidad: 0.5 }), 0.8 + i * 0.8, 0.035, -0.9);
  for (let i = 0; i < 8; i++) caja(4.6, 0.004, 0.012, mat('borde', { opacidad: 0.5 }), 2.3, 0.035, -3.9 + i * 0.8);
  caja(12.2, 2.8, 0.12, mat('pared'), -1.4, 1.4, -4.26);                      // pared del fondo
  caja(0.12, 2.8, 6.6, mat('pared'), -7.56, 1.4, -0.9);                       // pared izquierda
  // la ventana del fondo, con su luz
  caja(2.6, 1.2, 0.02, mat('azul', { basico: true, opacidad: 0.22 }), -5.0, 1.7, -4.19);
  for (const dx of [-1.3, 0, 1.3]) caja(0.05, 1.24, 0.04, mat('borde'), -5.0 + dx, 1.7, -4.18);
  for (const dy of [-0.6, 0.6]) caja(2.64, 0.05, 0.04, mat('borde'), -5.0, 1.7 + dy, -4.18);
  // la mampara de vidrio entre la oficina y el cuarto del servidor
  caja(0.03, 2.5, 5.0, mat('azul', { basico: true, opacidad: 0.08 }), 0, 1.25, -1.75);
  caja(0.06, 0.06, 5.0, mat('borde'), 0, 2.5, -1.75);
  caja(0.06, 2.5, 0.06, mat('borde'), 0, 1.25, 0.75);
  // la planta de la esquina
  const maceta = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.17, 0.42, 14), fijo(0xC8703F));
  maceta.position.set(-7.0, 0.21, 1.9); scene.add(maceta);
  const hoja = fijo(0x2FAE7A);
  [[0, 0.75, 0, 0.32], [0.16, 0.95, 0.08, 0.24], [-0.14, 1.0, -0.05, 0.22], [0.02, 1.2, 0.02, 0.18]].forEach(([dx, y, dz, r]) => {
    const s = new THREE.Mesh(new THREE.SphereGeometry(r, 12, 9), hoja); s.position.set(-7.0 + dx, y, 1.9 + dz); scene.add(s);
  });
  // el reloj de la pared: marca el tiempo SIMULADO (la manecilla larga da una vuelta por minuto simulado)
  const reloj = new THREE.Group();
  reloj.position.set(-2.2, 2.05, -4.19);
  const caratula = new THREE.Mesh(new THREE.CircleGeometry(0.26, 32), mat('pared', { basico: true }));
  const aro = new THREE.Mesh(new THREE.RingGeometry(0.26, 0.3, 32), mat('tinta', { basico: true }));
  reloj.add(caratula, aro);
  for (let k = 0; k < 12; k++) { const t = caja(0.015, 0.05, 0.005, mat('tinta', { basico: true }), Math.sin(k * Math.PI / 6) * 0.21, Math.cos(k * Math.PI / 6) * 0.21, 0.005, reloj); t.rotation.z = -k * Math.PI / 6; }
  const manecilla = (largo, grueso, rol) => { const g = new THREE.Group(); const m = caja(grueso, largo, 0.006, mat(rol, { basico: true }), 0, largo / 2 - 0.02, 0.01 + grueso * 0.1, g); m.renderOrder = 2; reloj.add(g); return g; };
  const manoMin = manecilla(0.15, 0.03, 'tinta'), manoSeg = manecilla(0.21, 0.012, 'naranja');
  scene.add(reloj);

  // ---------------------------------------------------------------- escritorios, personas y monitores
  const ropa = [0x3D5AFE, 0x7A69EE, 0x17B386, 0xE8AE36, 0x5A6699, 0xC9461C, 0x2B9FD6, 0x9C4FB8, 0x3D9970];
  const piel = [0xE8B48C, 0xC68B5E, 0x8D5A3B, 0xF1C9A5, 0xB07850, 0xD9A27A, 0x7A4A2E, 0xEBC19A, 0xA96B45];
  const pantallas = {
    apagado: mat('metal', { basico: true }),
    escribe: new THREE.MeshBasicMaterial({ color: 0x9FB2FF }),
    espera: new THREE.MeshBasicMaterial({ color: 0xFFC857 }),
    lee: new THREE.MeshBasicMaterial({ color: 0x5BE0B5 }),
  };
  const lineasTex = (() => {      // unas líneas de texto genéricas para los monitores que reciben respuesta
    const c = document.createElement('canvas'); c.width = 128; c.height = 80;
    const g = c.getContext('2d'); g.fillStyle = '#0B3B30'; g.fillRect(0, 0, 128, 80);
    g.fillStyle = '#5BE0B5'; for (let i = 0; i < 6; i++) g.fillRect(10, 10 + i * 11, 40 + ((i * 37) % 70), 5);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
  })();
  pantallas.lee = new THREE.MeshBasicMaterial({ map: lineasTex });

  for (const z of FILAS_Z) {
    caja(2.9, 0.05, 0.82, mat('mesa'), DESK_X, 0.74, z);
    for (const [dx, dz] of [[-1.38, -0.34], [1.38, -0.34], [-1.38, 0.34], [1.38, 0.34]]) caja(0.05, 0.72, 0.05, mat('metal2'), DESK_X + dx, 0.36, z + dz);
    caja(2.8, 0.3, 0.02, mat('metal2'), DESK_X, 0.55, z - 0.38);
  }

  const lugares = LUGARES.map(([fila, asiento], k) => {
    const z = FILAS_Z[fila], x = DESK_X + ASIENTOS_X[asiento];
    const g = new THREE.Group(); g.position.set(x, 0, z); scene.add(g);
    // monitor sobre su base
    caja(0.08, 0.16, 0.06, mat('metal'), 0, 0.84, -0.22, g);
    caja(0.22, 0.015, 0.14, mat('metal'), 0, 0.775, -0.22, g);
    caja(0.64, 0.4, 0.035, mat('metal'), 0, 1.12, -0.24, g);
    const pantalla = new THREE.Mesh(new THREE.PlaneGeometry(0.58, 0.34), pantallas.apagado);
    pantalla.position.set(0, 1.12, -0.221); g.add(pantalla);
    caja(0.42, 0.018, 0.13, mat('tenue'), 0, 0.775, 0.05, g);           // teclado
    // silla
    const silla = new THREE.Group(); silla.position.set(0, 0, 0.62); g.add(silla);
    caja(0.46, 0.06, 0.44, mat('marino'), 0, 0.46, 0, silla);
    caja(0.46, 0.5, 0.06, mat('marino'), 0, 0.74, 0.22, silla);
    caja(0.04, 0.42, 0.04, mat('metal2'), 0, 0.22, 0, silla);
    // la persona: cuerpo, cabeza y brazos que teclean
    const p = new THREE.Group(); p.position.set(0, 0, 0.6); g.add(p);
    const camisa = new THREE.MeshLambertMaterial({ color: k === 0 ? 0xEC6A3F : ropa[k % ropa.length] });
    const cuerpo = new THREE.Mesh(new THREE.CapsuleGeometry(0.17, 0.32, 4, 10), camisa); cuerpo.position.set(0, 0.8, 0.02); p.add(cuerpo);
    const cabeza = new THREE.Mesh(new THREE.SphereGeometry(0.12, 14, 10), new THREE.MeshLambertMaterial({ color: piel[k % piel.length] })); cabeza.position.set(0, 1.2, 0.02); p.add(cabeza);
    const pelo = new THREE.Mesh(new THREE.SphereGeometry(0.125, 14, 8, 0, Math.PI * 2, 0, Math.PI / 2), fijo(k % 3 === 1 ? 0x6B4A2B : 0x1E1A1A)); pelo.position.set(0, 1.22, 0.04); p.add(pelo);
    const brazos = [-1, 1].map((s) => {
      const b = new THREE.Group(); b.position.set(s * 0.19, 0.98, 0.02); p.add(b);
      const a = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.08, 0.42), camisa); a.position.set(0, -0.12, -0.18); a.rotation.x = 0.5; b.add(a);
      return b;
    });
    p.visible = false;
    tocable(cuerpo, k === 0 ? 'tu' : 'personas'); tocable(cabeza, k === 0 ? 'tu' : 'personas'); tocable(pantalla, k === 0 ? 'tu' : 'personas');
    return { g, p, pantalla, brazos, cabeza, fila, x, z, escala: 0, estado: 'apagado', fase: k * 1.7, monitor: V3(x, 1.12, z - 0.2) };
  });

  // tu monitor: aquí se escribe la respuesta (una textura que se redibuja solo cuando cambia el texto)
  const monitorTu = (() => {
    const c = document.createElement('canvas'); c.width = 512; c.height = 300;
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
    const m = new THREE.MeshBasicMaterial({ map: t });
    lugares[0].pantalla.material = m;
    return { c, g: c.getContext('2d'), t, firma: '' };
  })();
  function dibujarMonitorTu(texto, estado) {
    const firma = `${texto.length}|${estado}|${oscuro}`;
    if (firma === monitorTu.firma) return;
    monitorTu.firma = firma;
    const { g, c } = monitorTu;
    g.fillStyle = '#0B1026'; g.fillRect(0, 0, c.width, c.height);
    g.fillStyle = '#1B2450'; g.fillRect(0, 0, c.width, 34);
    g.fillStyle = '#FFC857'; g.font = '600 18px ui-monospace, Menlo, monospace'; g.fillText(estado.slice(0, 44), 14, 23);
    g.font = '19px system-ui, sans-serif';
    const lineas = [];
    const envolver = (s, color) => {
      let l = '';
      for (const w of s.split(/(\s+)/)) { if (g.measureText(l + w).width > c.width - 28) { lineas.push([l, color]); l = w.trimStart(); } else l += w; }
      if (l) lineas.push([l, color]);
    };
    envolver(`${TX.tu}: ${D.pregunta}`, '#8F9BC9');
    if (texto) envolver(texto, '#E6EAFB');
    const caben = 10, desde = Math.max(0, lineas.length - caben);
    lineas.slice(desde).forEach(([l, color], i) => { g.fillStyle = color; g.fillText(l, 14, 60 + i * 24); });
    monitorTu.t.needsUpdate = true;
    sucio = true;
  }

  // ---------------------------------------------------------------- el rack, el balanceador y el servidor 4U
  const sala = new THREE.Group();
  sala.position.set(SALA.x - 3.3 * SALA.s, SALA.y, SALA.z + 1.75 * SALA.s); sala.scale.setScalar(SALA.s);
  scene.add(sala);
  const rack = new THREE.Group(); sala.add(rack);
  {
    const { x, z, w, h, d } = RACK, m = mat('metal');
    for (const [dx, dz] of [[-w / 2, -d / 2], [w / 2, -d / 2], [-w / 2, d / 2], [w / 2, d / 2]]) caja(0.06, h, 0.06, m, x + dx, h / 2, z + dz, rack);
    caja(w + 0.06, 0.06, d + 0.06, m, x, h, z, rack);
    caja(w + 0.06, 0.08, d + 0.06, m, x, 0.04, z, rack);
    caja(w, h, 0.02, mat('metal2'), x, h / 2, z - d / 2, rack);                  // fondo
    caja(0.02, h, d, mat('metal2'), x - w / 2, h / 2, z, rack);                  // costado
    // equipos de relleno en el rack (switch, NAS) para que se vea habitado
    for (const [y, alto] of [[1.16, 0.18]]) {
      caja(w - 0.1, alto, d - 0.1, mat('marino'), x, y, z, rack);
      for (let k = 0; k < 6; k++) caja(0.04, 0.02, 0.01, k % 2 ? mat('verde', { basico: true }) : mat('azul', { basico: true }), x - 0.45 + k * 0.12, y + alto / 2 - 0.05, z + d / 2 - 0.04, rack);
    }
  }
  // el balanceador: una caja 1U con sus puertos y luces
  const balanceador = caja(RACK.w - 0.1, 0.14, RACK.d - 0.1, mat('morado'), RACK.x, BAL.y, RACK.z, rack);
  tocable(balanceador, 'balanceador');
  const ledsBal = Array.from({ length: N }, (_, k) => { const l = caja(0.06, 0.035, 0.01, new THREE.MeshBasicMaterial({ color: 0x3D5AFE }), RACK.x - 0.12 + k * 0.18, BAL.y, RACK.z + RACK.d / 2 - 0.04, rack); l.userData.brillo = 0; return l; });
  caja(0.1, 0.06, 0.01, mat('tinta', { basico: true }), RACK.x - 0.42, BAL.y, RACK.z + RACK.d / 2 - 0.04, rack);
  // el servidor, sacado del rack sobre sus rieles y sin tapa, para ver lo que tiene adentro. Del frente hacia atrás:
  // los discos NVMe, la pared de ventiladores, las GPUs, las CPUs con su RAM, y atrás la tarjeta de red y las fuentes.
  const chasis = new THREE.Group(); sala.add(chasis);
  const C0 = CHASIS, xc = RACK.x, zc = (C0.z0 + C0.z1) / 2, largo = C0.z1 - C0.z0, xi = xc - C0.w / 2, xd = xc + C0.w / 2;
  const PARTES = {};       // nombre de la pieza → dónde va su etiqueta (las que se ven de cerca)
  caja(C0.w, 0.03, largo, mat('metal'), xc, C0.y, zc, chasis);                                          // fondo
  for (const s of [-1, 1]) caja(0.03, C0.h, largo, mat('metal2'), xc + s * C0.w / 2, C0.y + C0.h / 2, zc, chasis);   // costados
  caja(C0.w, C0.h, 0.03, mat('metal2'), xc, C0.y + C0.h / 2, C0.z0, chasis);                            // atrás
  caja(C0.w, C0.h, 0.05, mat('metal'), xc, C0.y + C0.h / 2, C0.z1, chasis);                              // frente
  for (const s of [-1, 1]) { const r = caja(0.04, 0.03, largo + 0.3, mat('borde'), xc + s * (C0.w / 2 + 0.03), C0.y - 0.02, zc - 0.15, chasis); tocable(r, 'gpu'); }  // rieles
  PARTES.rieles = V3(xd + 0.05, C0.y - 0.02, C0.z1 - 0.15);
  // la tarjeta madre
  const madre = caja(C0.w - 0.08, 0.01, largo - 0.1, new THREE.MeshLambertMaterial({ color: 0x1F5E4A }), xc, C0.y + 0.022, zc, chasis);
  tocable(madre, 'cpu');
  PARTES.madre = V3(xc + 0.42, C0.y + 0.03, -1.0);
  // los discos NVMe en el frente, con su luz de actividad
  const ledsDisco = [];
  for (let k = 0; k < 8; k++) {
    const x = xi + 0.1 + k * 0.145;
    tocable(caja(0.12, 0.1, 0.012, mat('marino'), x, C0.y + 0.29, C0.z1 + 0.03, chasis), 'discos');
    ledsDisco.push(caja(0.02, 0.012, 0.006, new THREE.MeshBasicMaterial({ color: 0x17B386 }), x + 0.035, C0.y + 0.26, C0.z1 + 0.038, chasis));
  }
  for (let k = 0; k < 8; k++) caja(0.1, 0.012, 0.01, mat('tenue', { basico: true }), xi + 0.1 + k * 0.145, C0.y + 0.1 + (k % 2) * 0.05, C0.z1 + 0.03, chasis);
  PARTES.discos = V3(xc, C0.y + 0.42, C0.z1 + 0.04);
  // la pared de ventiladores: giran más rápido cuando las GPUs trabajan (las L40S no traen ventilador propio)
  const ventiladores = Array.from({ length: 5 }, (_, k) => {
    const x = xi + 0.13 + k * 0.24, y = C0.y + 0.2, z = C0.z1 - 0.12;
    tocable(caja(0.22, 0.3, 0.07, mat('metal'), x, y, z, chasis), 'ventiladores');
    const rotor = new THREE.Group(); rotor.position.set(x, y, z - 0.04); chasis.add(rotor);
    for (let a = 0; a < 3; a++) { const aspa = caja(0.18, 0.04, 0.008, mat('tenue'), 0, 0, 0, rotor); aspa.rotation.z = (a * Math.PI) / 3; }
    return rotor;
  });
  PARTES.ventiladores = V3(xi + 0.13, C0.y + 0.42, C0.z1 - 0.12);
  // las GPUs: cada una con su barra de prefill encima y su fila de prompts flotando delante
  const gpus = GPU_X.slice(0, N).map((x, k) => {
    const zg0 = -0.95, zg1 = C0.z1 - 0.26, lg = zg1 - zg0, zm = (zg0 + zg1) / 2, ytop = C0.y + 0.4;
    const cuerpo = caja(0.1, 0.36, lg, fijo(0xC9CDD8), x, C0.y + 0.21, zm, chasis);
    caja(0.104, 0.3, lg * 0.92, fijo(0x2A2F45), x, C0.y + 0.21, zm, chasis);
    caja(0.106, 0.04, lg * 0.3, new THREE.MeshBasicMaterial({ color: 0x76B900 }), x, C0.y + 0.33, zm + lg * 0.25, chasis);   // franja verde de la marca
    caja(0.03, 0.05, lg * 0.9, fijo(0xB08D2E), x, C0.y + 0.04, zm, chasis);                                                  // conector PCIe
    const riel = caja(0.05, 0.012, lg, mat('marino'), x, ytop + 0.01, zm, chasis);
    const lee = caja(0.056, 0.02, lg, new THREE.MeshBasicMaterial({ color: 0xFFC857 }), x, ytop + 0.016, zm, chasis);
    lee.visible = false;
    tocable(cuerpo, 'gpu'); tocable(riel, 'prefill'); tocable(lee, 'prefill');
    const fila = Array.from({ length: 6 }, (_, i) => { const f = caja(0.075, 0.05, 0.075, new THREE.MeshLambertMaterial({ color: 0x3D5AFE }), x, ytop + 0.14, C0.z1 + 0.1 + i * 0.1, chasis); f.visible = false; tocable(f, 'fila'); return f; });
    return { x, zg0, zg1, lg, zm, ytop, cuerpo, lee, fila, puerta: V3(x, C0.y + 0.06, zg0) };
  });
  // las dos CPUs con su disipador y sus módulos de RAM a los lados
  const zcpu = -1.22;
  for (const [k, x] of [[0, xc - 0.3], [1, xc + 0.3]]) {
    tocable(caja(0.2, 0.03, 0.2, fijo(0x8C93A8), x, C0.y + 0.04, zcpu, chasis), 'cpu');
    const dis = caja(0.18, 0.12, 0.18, fijo(0xC2C8D6), x, C0.y + 0.115, zcpu, chasis); tocable(dis, 'cpu');
    for (let a = 0; a < 6; a++) caja(0.18, 0.1, 0.006, fijo(0x9AA2B8), x, C0.y + 0.18, zcpu - 0.075 + a * 0.03, chasis);
    for (const s of [-1, 1]) for (let r = 0; r < 4; r++) tocable(caja(0.012, 0.09, 0.26, fijo(r % 2 ? 0x2E7D5B : 0x3D5AFE), x + s * (0.13 + r * 0.022), C0.y + 0.07, zcpu, chasis), 'ram');
    if (k === 0) { PARTES.cpu = V3(x, C0.y + 0.26, zcpu); PARTES.ram = V3(x - 0.2, C0.y + 0.2, zcpu + 0.12); }
  }
  // atrás: la tarjeta de red (donde entra el cable del balanceador) y las dos fuentes de poder
  const nic = caja(0.02, 0.16, 0.24, fijo(0x1F6E8C), xi + 0.12, C0.y + 0.12, -1.55, chasis); tocable(nic, 'red');
  const puertoNic = V3(xi + 0.12, C0.y + 0.2, -1.43);
  PARTES.red = V3(xi + 0.12, C0.y + 0.3, -1.55);
  const ledsFuente = [];
  for (let k = 0; k < 2; k++) {
    const x = xd - 0.12 - k * 0.2;
    tocable(caja(0.18, 0.16, 0.3, mat('marino'), x, C0.y + 0.1, C0.z0 + 0.17, chasis), 'fuentes');
    for (let a = 0; a < 5; a++) caja(0.16, 0.006, 0.01, mat('tenue', { basico: true }), x, C0.y + 0.05 + a * 0.025, C0.z0 + 0.325, chasis);
    ledsFuente.push(caja(0.025, 0.025, 0.01, new THREE.MeshBasicMaterial({ color: 0x17B386 }), x + 0.05, C0.y + 0.15, C0.z0 + 0.326, chasis));
  }
  PARTES.fuentes = V3(xd - 0.22, C0.y + 0.3, C0.z0 + 0.17);
  // las pistas PCIe: de la tarjeta de red, por la tarjeta madre, a cada GPU (por donde la pregunta llega a su GPU)
  const pistaMat = new THREE.MeshBasicMaterial({ color: 0xD8B24A });
  const pistas = gpus.map((gp) => {
    const curva = new THREE.CatmullRomCurve3([puertoNic.clone(), puertoNic.clone().setY(C0.y + 0.04), V3(xi + 0.2, C0.y + 0.03, -1.4), V3(gp.x, C0.y + 0.03, -1.4), V3(gp.x, C0.y + 0.03, gp.zg0 - 0.04), gp.puerta].map((v) => W(v)), false, 'catmullrom', 0.05);
    scene.add(new THREE.Mesh(new THREE.TubeGeometry(curva, 40, 0.007 * SALA.s, 4, false), pistaMat));
    return curva;
  });

  // ---------------------------------------------------------------- los paneles: lo que pasa en cada GPU, en grande
  const paneles = gpus.map((gp, k) => {
    const c = document.createElement('canvas'); c.width = 240 * 1.5; c.height = 330 * 1.5;
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
    // más anchos que la separación de las tarjetas: se abren en abanico encima del rack, en el mismo orden
    const m = new THREE.Mesh(new THREE.PlaneGeometry(0.5, 0.69), new THREE.MeshBasicMaterial({ map: t, transparent: true }));
    m.position.set(RACK.x + (k - (N - 1) / 2) * 0.55, RACK.h + 0.5, -0.55 - Math.abs(k - (N - 1) / 2) * 0.12);
    m.rotation.y = -(k - (N - 1) / 2) * 0.22;
    m.renderOrder = 3;
    sala.add(m);
    tocable(m, 'panel');
    return { c, g: c.getContext('2d'), t, m, firma: '', k };
  });
  const redondo = (g, x, y, w, h, r) => { g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath(); };
  const MEM = D.memoria, GB = 1e9;
  const reservaKv = (MEM.caben * MEM.tokens_conv * MEM.kv_token_b) / GB;
  function dibujarPanel(p, s) {
    const firma = JSON.stringify(s) + oscuro;
    if (firma === p.firma) return;
    p.firma = firma;
    const { g, c } = p, W = 240, P = TX.panel;
    g.setTransform(c.width / 240, 0, 0, c.width / 240, 0, 0);
    g.clearRect(0, 0, W, 330);
    redondo(g, 3, 3, W - 6, 330 - 6, 18);
    g.fillStyle = oscuro ? 'rgba(14,21,48,.92)' : 'rgba(255,255,255,.94)'; g.fill();
    g.lineWidth = 3; g.strokeStyle = s.tuya ? '#EC6A3F' : (oscuro ? '#33406E' : '#C9CEE0'); g.stroke();
    const tinta = oscuro ? '#EEF1FB' : '#0E1530', tenue = oscuro ? '#8C95BD' : '#5A6385', pista = oscuro ? '#232C52' : '#E3E6F0';
    g.fillStyle = tinta; g.font = '800 30px system-ui, sans-serif'; g.fillText(TX.gpu.replace('{n}', p.k + 1), 18, 44);
    const etiqueta = (txt, y) => { g.fillStyle = tenue; g.font = '700 15px ui-monospace, Menlo, monospace'; g.fillText(txt.toUpperCase(), 18, y); };
    // fila
    etiqueta(P.fila, 80);
    if (!s.fila) { g.fillStyle = tenue; g.font = '600 18px system-ui'; g.fillText(P.nadie, 18, 104); }
    for (let i = 0; i < Math.min(s.fila, 7); i++) { g.beginPath(); g.arc(28 + i * 28, 98, 10, 0, Math.PI * 2); g.lineWidth = 4; g.strokeStyle = s.tuya === 'fila' && i === Math.min(s.fila, 7) - 1 ? '#EC6A3F' : '#3D5AFE'; g.stroke(); }
    if (s.fila > 7) { g.fillStyle = tinta; g.font = '700 18px system-ui'; g.fillText(`+${s.fila - 7}`, 210, 104); }
    // lectura del prompt
    etiqueta(P.lee, 140);
    redondo(g, 18, 150, W - 36, 18, 9); g.fillStyle = pista; g.fill();
    if (s.lee !== null) { redondo(g, 18, 150, Math.max(18, (W - 36) * s.lee), 18, 9); g.fillStyle = s.tuya === 'lee' ? '#EC6A3F' : '#FFC857'; g.fill(); g.fillStyle = tinta; g.font = '700 15px ui-monospace, Menlo, monospace'; g.fillText(`${Math.round(s.lee * 100)} %`, W - 70, 144); }
    // las que escriben y sus tokens por segundo
    etiqueta(P.escriben, 200);
    for (let i = 0; i < 8; i++) { g.beginPath(); g.arc(28 + i * 26, 218, 9, 0, Math.PI * 2); g.fillStyle = i < s.escriben ? (s.tuya === 'escribe' && i === s.escriben - 1 ? '#EC6A3F' : '#17B386') : pista; g.fill(); }
    g.fillStyle = tinta; g.font = '800 20px ui-monospace, Menlo, monospace'; g.fillText(s.tokS ? `${s.tokS} tok/s` : P.nadie, 18, 254);
    // la memoria: pesos, programa, KV cache en uso y la reserva de KV que queda libre
    etiqueta(P.memoria, 286);
    const x0 = 18, ancho = W - 36, y = 296, alto = 20, tot = MEM.total_gb;
    redondo(g, x0, y, ancho, alto, 6); g.fillStyle = pista; g.fill();
    let x = x0;
    const tramo = (gb, color) => { const w = (ancho * gb) / tot; g.fillStyle = color; g.fillRect(x, y, w, alto); x += w; };
    g.save(); redondo(g, x0, y, ancho, alto, 6); g.clip();
    tramo(MEM.pesos_gb, '#3D5AFE'); tramo(MEM.programa_gb, '#7A69EE'); tramo(s.kvGb, '#17B386');
    g.fillStyle = oscuro ? 'rgba(91,224,181,.22)' : 'rgba(23,179,134,.22)'; g.fillRect(x, y, (ancho * Math.max(0, reservaKv - s.kvGb)) / tot, alto);
    g.restore();
    g.fillStyle = tenue; g.font = '600 13px ui-monospace, Menlo, monospace';
    g.fillText(`${(MEM.pesos_gb + MEM.programa_gb + s.kvGb).toFixed(1)} / ${tot} GB`, W - 128, 286);
    p.t.needsUpdate = true;
    sucio = true;
  }

  // ---------------------------------------------------------------- los cables y las rutas de los paquetes de luz
  const cableMat = mat('cable');
  const tubo = (pts, r = 0.02) => { const curva = new THREE.CatmullRomCurve3(pts, false, 'catmullrom', 0.08); const m = new THREE.Mesh(new THREE.TubeGeometry(curva, Math.max(24, pts.length * 12), r, 6, false), cableMat); scene.add(m); tocable(m, 'cable'); return curva; };
  const zFila = (f) => FILAS_Z[f] - 0.25;
  const XC = -0.45, ZT = -0.85;          // el tronco cruza la mampara por debajo, a la altura del escritorio de en medio
  const cablesFila = FILAS_Z.map((_, f) => tubo([V3(DESK_X + 1.4, 0.76, zFila(f)), V3(DESK_X + 1.5, 0.5, zFila(f)), V3(DESK_X + 1.5, 0.04, zFila(f)), V3(XC, 0.04, zFila(f)), V3(XC, 0.04, (zFila(f) + ZT) / 2), V3(XC + 0.02, 0.04, ZT)]));
  // el tronco cruza el piso del cuarto del servidor por un lado del rack y sube al puerto del balanceador
  const puertoBal = W(RACK.x - 0.4, BAL.y, RACK.z + RACK.d / 2 + 0.02), ladoRack = W(RACK.x - RACK.w / 2, 0, 0).x - 0.18;
  const tronco = tubo([V3(XC, 0.04, ZT), V3(0.3, 0.04, ZT - 0.1), V3(ladoRack, 0.04, puertoBal.z + 0.25), V3(ladoRack, puertoBal.y - 0.35, puertoBal.z + 0.2), V3(ladoRack + 0.25, puertoBal.y, puertoBal.z + 0.08), puertoBal], 0.026);
  const parche = tubo([V3(RACK.x - 0.4, BAL.y, RACK.z + RACK.d / 2 + 0.02), V3(RACK.x - 0.3, BAL.y - 0.1, -1.05), V3(puertoNic.x + 0.05, BAL.y - 0.23, -1.3), V3(puertoNic.x, puertoNic.y + 0.04, puertoNic.z + 0.02), puertoNic].map((v) => W(v)), 0.016 * SALA.s);
  // una ruta por lugar y por GPU: del monitor al borde del escritorio, el cable de su fila, el tronco, el parche a la
  // tarjeta de red y la pista PCIe hasta la GPU. «tramos» dice en qué fracción de la ruta empieza cada parte.
  const rutas = lugares.map((l) => pistas.map((pista) => {
    const c = new THREE.CurvePath();
    c.add(new THREE.LineCurve3(V3(l.x, 0.8, l.z - 0.05), V3(DESK_X + 1.4, 0.78, zFila(l.fila))));
    c.add(cablesFila[l.fila]); c.add(tronco); c.add(parche); c.add(pista);
    const L = c.getCurveLengths(), tot = L[L.length - 1];
    c.tramos = { balanceador: L[2] / tot, red: L[3] / tot };
    return c;
  }));

  // los paquetes de luz: un depósito de esferas que se reciclan. Los tuyos (y los de los demás cuando hay pocos) llevan
  // una etiqueta que los sigue: «Tu pregunta», «→ GPU 2», «Respuesta · 37 tokens».
  const geoPaq = new THREE.SphereGeometry(1, 10, 8);
  const colPaq = { pregunta: new THREE.MeshBasicMaterial({ color: 0x3D5AFE }), tu: new THREE.MeshBasicMaterial({ color: 0xEC6A3F }), token: new THREE.MeshBasicMaterial({ color: 0x17B386 }), tutoken: new THREE.MeshBasicMaterial({ color: 0x17B386 }) };
  const halo = new THREE.MeshBasicMaterial({ color: 0x8FA2FF, transparent: true, opacity: 0.35, depthWrite: false });
  const deposito = [], vivos = [], etqLibres = [];
  const S = TX.senales, gpuNombre = (k) => TX.gpu.replace('{n}', k + 1);
  function lanzar(lugar, gpu, tipo, durS, { tuyo = false, tokens = 0 } = {}) {
    if (vivos.length > 160) return;
    const m = deposito.pop() || (() => { const x = new THREE.Mesh(geoPaq, colPaq.pregunta); const h = new THREE.Mesh(geoPaq, halo); h.scale.setScalar(1.9); x.add(h); scene.add(x); return x; })();
    m.material = colPaq[tipo];
    m.scale.setScalar(tipo === 'tu' ? 0.06 : tipo === 'token' ? (tuyo ? 0.036 : 0.028) : 0.045);
    m.children[0].visible = tipo !== 'token' || tuyo;
    m.visible = true;
    const v = { m, ruta: rutas[lugar][gpu], t0: performance.now(), dur: durS * 1000, vuelta: tipo === 'token', gpu, tuyo, tokens, etq: null, pasoBal: false };
    vivos.push(v);
    sucio = true;
  }
  function textoPaquete(v, f) {
    if (v.vuelta) return v.tuyo ? S.respuesta.replace('{n}', v.tokens) : S.respuesta_otra;
    const base = v.tuyo ? S.pregunta : S.pregunta_otra;
    return f >= v.ruta.tramos.balanceador ? `${base} → ${gpuNombre(v.gpu)}` : base;
  }
  function moverPaquetes(ahora) {
    const etiquetar = vivos.length <= 6;
    // de tus tokens, solo el más reciente lleva etiqueta (si no, se amontonan)
    let ultimoTuyo = null;
    for (const v of vivos) if (v.vuelta && v.tuyo && (!ultimoTuyo || v.t0 > ultimoTuyo.t0)) ultimoTuyo = v;
    for (let i = vivos.length - 1; i >= 0; i--) {
      const v = vivos[i], u = (ahora - v.t0) / v.dur;
      if (u >= 1) {
        v.m.visible = false; deposito.push(v.m); vivos.splice(i, 1);
        if (v.etq) { v.etq.hidden = true; etqLibres.push(v.etq); v.etq = null; }
        continue;
      }
      const f = v.vuelta ? 1 - facil(u) : facil(u);
      // CurvePath.getPointAt puede dar null justo al final (sus dos sumas de longitud redondean distinto)
      const punto = v.ruta.getPointAt(Math.min(0.999, Math.max(0, f)));
      if (punto) v.m.position.copy(punto);
      if (!v.vuelta && !v.pasoBal && f >= v.ruta.tramos.balanceador) { v.pasoBal = true; const l = ledsBal[v.gpu]; if (l) l.userData.brillo = 1; }
      const conEtq = (v.tuyo && (!v.vuelta || v === ultimoTuyo)) || (etiquetar && !v.vuelta);
      if (conEtq && !v.etq) { v.etq = etqLibres.pop() || etiqueta('', 'etq--senal'); }
      if (!conEtq && v.etq) { v.etq.hidden = true; etqLibres.push(v.etq); v.etq = null; }
      if (v.etq) {
        const txt = textoPaquete(v, f);
        if (v.etq.textContent !== txt) v.etq.textContent = txt;
        v.etq.className = `etq etq--senal${v.vuelta ? ' etq--resp' : v.tuyo ? ' etq--tuya' : ''}`;
      }
    }
  }
  function ponerEtqPaquetes() { for (const v of vivos) if (v.etq) ponerEtq(v.etq, v.m.position.clone().add(V3(0, 0.13, 0)), -100); }

  // ---------------------------------------------------------------- etiquetas HTML (nítidas a cualquier tamaño)
  const etiqueta = (txt, cls) => { const d = document.createElement('span'); d.className = `etq ${cls || ''}`; d.textContent = txt; capaHtml.appendChild(d); return d; };
  const etqTu = etiqueta(TX.tu, 'etq--tu');
  const etqBal = etiqueta('', 'etq--bal');
  const etqTuGpu = etiqueta('', 'etq--tugpu'); etqTuGpu.hidden = true;
  const etqGente = etiqueta('', 'etq--gente'); etqGente.hidden = true;
  const etqPartes = Object.fromEntries(Object.entries(PARTES).map(([k, v]) => [k, { el: etiqueta(TX.partes[k] || k, 'etq--parte'), v }]));
  const marcador = document.createElement('span'); marcador.className = 'escena3d__marca'; marcador.hidden = true; capaHtml.appendChild(marcador);
  const proyectar = (v) => { const p = v.clone().project(camara); return { x: (p.x * 0.5 + 0.5) * ancho, y: (-p.y * 0.5 + 0.5) * alto, dentro: p.z < 1 && Math.abs(p.x) < 1.05 && Math.abs(p.y) < 1.05 }; };
  const ponerEtq = (el, v, dy = -50) => { const p = proyectar(v); el.style.transform = `translate(${p.x.toFixed(1)}px, ${p.y.toFixed(1)}px) translate(-50%, ${dy}%)`; el.hidden = !p.dentro; };

  // ---------------------------------------------------------------- la cámara: tres vistas fijas
  // cada vista: la caja que tiene que caber completa y de dónde se mira; la distancia se busca para el tamaño del lienzo
  const VISTAS = {
    todo: { caja: [[-7.6, 0, -4.3], [4.6, 5.1, 2.2]], dir: V3(0.22, 0.55, 1) },
    oficina: { caja: [[-5.2, 0.7, -0.6], [-2.8, 1.45, 1.9]], dir: V3(0.15, 0.62, 1) },
    servidor: { caja: [W(2.45, 0.05, -1.8).toArray(), W(4.15, RACK.h + 0.85, 0.4).toArray()], dir: V3(-0.34, 0.5, 1) },
  };
  let vista = 'todo', ancho = 1, alto = 1;
  const mira = V3(-1.5, 0.75, -0.6);
  let tween = null;
  function destino(nombre) {
    const v = VISTAS[nombre], [a, b] = v.caja;
    const centro = V3((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2);
    const dir = v.dir.clone().normalize();
    const esquinas = [];
    for (const x of [a[0], b[0]]) for (const y of [a[1], b[1]]) for (const z of [a[2], b[2]]) esquinas.push(V3(x, y, z));
    const prueba = new THREE.PerspectiveCamera(camara.fov, camara.aspect, 0.1, 200);
    desplazar0(prueba);
    // el hueco libre entre los paneles flotantes, en coordenadas de pantalla (-1 a 1)
    const x0 = -1 + (2 * margen.izq) / ancho, x1 = 1 - (2 * margen.der) / ancho, y0 = -1 + (2 * margen.aba) / alto, y1 = 1 - (2 * margen.arr) / alto;
    const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, hx = ((x1 - x0) / 2) * 0.94, hy = ((y1 - y0) / 2) * 0.9;
    const cabe = (d) => {
      prueba.position.copy(centro).addScaledVector(dir, d); prueba.lookAt(centro); prueba.updateMatrixWorld();
      return esquinas.every((q) => { const p = q.clone().project(prueba); return Math.abs(p.x - cx) <= hx && Math.abs(p.y - cy) <= hy && p.z < 1; });
    };
    let lo = 0.5, hi = 60;
    for (let i = 0; i < 30; i++) { const m = (lo + hi) / 2; if (cabe(m)) hi = m; else lo = m; }
    return { pos: centro.clone().addScaledVector(dir, hi), mira: centro };
  }
  function ponerVista(nombre, animar = true) {
    if (!VISTAS[nombre]) return;
    vista = nombre;
    const d = destino(nombre);
    if (!animar) { camara.position.copy(d.pos); mira.copy(d.mira); camara.lookAt(mira); sucio = true; return; }
    tween = { p0: camara.position.clone(), m0: mira.clone(), p1: d.pos, m1: d.mira, t0: performance.now(), dur: 750 };
    sucio = true;
  }
  function moverCamara(ahora) {
    if (!tween) return;
    const u = Math.min(1, (ahora - tween.t0) / tween.dur), k = facil(u);
    camara.position.lerpVectors(tween.p0, tween.p1, k);
    mira.lerpVectors(tween.m0, tween.m1, k);
    camara.lookAt(mira);
    if (u >= 1) tween = null;
    sucio = true;
  }
  // los paneles que flotan encima (en pixeles desde cada borde): la cámara corre el centro de la imagen al hueco libre
  let margen = { izq: 0, der: 0, arr: 0, aba: 0 };
  function desplazar0(cam) {
    cam.aspect = ancho / alto;
    const ox = (margen.der - margen.izq) / 2, oy = (margen.aba - margen.arr) / 2;
    if (ox || oy) cam.setViewOffset(ancho, alto, ox, oy, ancho, alto); else cam.clearViewOffset();
    cam.updateProjectionMatrix();
  }
  function medir(animar = false) {
    const r = contenedor.getBoundingClientRect();
    ancho = Math.max(1, Math.round(r.width)); alto = Math.max(1, Math.round(r.height));
    renderer.setSize(ancho, alto, false);
    desplazar0(camara);
    ponerVista(vista, animar);
  }
  function margenes(m) {
    const n = { izq: Math.round(m.izq || 0), der: Math.round(m.der || 0), arr: Math.round(m.arr || 0), aba: Math.round(m.aba || 0) };
    if (n.izq === margen.izq && n.der === margen.der && n.arr === margen.arr && n.aba === margen.aba) return;
    margen = n;
    medir(true);
  }

  // ---------------------------------------------------------------- tocar una pieza: su explicación
  const ray = new THREE.Raycaster(), puntero = new THREE.Vector2();
  let abajo = null;
  canvas.addEventListener('pointerdown', (ev) => {
    abajo = { x: ev.clientX, y: ev.clientY };
    // con el mouse: arrastrar gira alrededor de lo que se mira; con el botón derecho o Shift, desplaza
    if (ev.pointerType === 'mouse') { arrastre = { x: ev.clientX, y: ev.clientY, mover: ev.button === 2 || ev.shiftKey, movio: false }; canvas.setPointerCapture(ev.pointerId); }
  });
  // ---------------------------------------------------------------- mover y acercar con el mouse (en el celular no:
  // un dedo sigue moviendo la página, y las vistas fijas cambian la cámara)
  let arrastre = null;
  const ALTURA_MIN = 0.12, ALTURA_MAX = 1.5;
  function girar(dx, dy) {
    const o = camara.position.clone().sub(mira), r = o.length();
    let theta = Math.atan2(o.x, o.z), phi = Math.acos(Math.min(1, Math.max(-1, o.y / r)));
    theta -= dx * 0.006; phi = Math.min(ALTURA_MAX, Math.max(ALTURA_MIN, phi - dy * 0.006));
    camara.position.set(mira.x + r * Math.sin(phi) * Math.sin(theta), mira.y + r * Math.cos(phi), mira.z + r * Math.sin(phi) * Math.cos(theta));
    camara.lookAt(mira);
  }
  function desplazar(dx, dy) {
    const r = camara.position.distanceTo(mira), k = (r * 0.0016);
    const der = V3().setFromMatrixColumn(camara.matrixWorld, 0), arr = V3().setFromMatrixColumn(camara.matrixWorld, 1);
    const d = der.multiplyScalar(-dx * k).add(arr.multiplyScalar(dy * k));
    camara.position.add(d); mira.add(d);
  }
  function acercar(factor) {
    const o = camara.position.clone().sub(mira), r = Math.min(40, Math.max(0.6, o.length() * factor));
    camara.position.copy(mira).add(o.setLength(r));
  }
  canvas.addEventListener('pointermove', (ev) => {
    if (!arrastre) return;
    const dx = ev.clientX - arrastre.x, dy = ev.clientY - arrastre.y;
    if (!arrastre.movio && Math.hypot(ev.clientX - abajo.x, ev.clientY - abajo.y) < 5) return;
    arrastre.movio = true; arrastre.x = ev.clientX; arrastre.y = ev.clientY; ultimoArrastre = performance.now();
    tween = null;
    if (arrastre.mover || ev.shiftKey) desplazar(dx, dy); else girar(dx, dy);
    canvas.classList.add('is-arrastra');
    sucio = true;
  });
  const soltar = () => { arrastre = null; canvas.classList.remove('is-arrastra'); };
  canvas.addEventListener('pointercancel', soltar);
  canvas.addEventListener('lostpointercapture', soltar);
  canvas.addEventListener('contextmenu', (ev) => ev.preventDefault());
  canvas.addEventListener('wheel', (ev) => { ev.preventDefault(); tween = null; acercar(Math.exp(ev.deltaY * (ev.deltaMode === 1 ? 0.05 : 0.0015))); sucio = true; }, { passive: false });
  // girar con dos arrastres seguidos (arrastras, sueltas, vuelves a arrastrar) el navegador lo cuenta como doble clic:
  // la cámara saltaba a la vista inicial a media vuelta. Solo cuenta el doble clic si no se acaba de arrastrar.
  let ultimoArrastre = -1e9;
  canvas.addEventListener('dblclick', () => { if (performance.now() - ultimoArrastre < 900) return; ponerVista(vista); });
  canvas.addEventListener('pointerup', (ev) => {
    if (!abajo || Math.hypot(ev.clientX - abajo.x, ev.clientY - abajo.y) > 8 || (arrastre && arrastre.movio)) return;   // un arrastre que regresa cerca de donde empezó no es un toque
    const r = canvas.getBoundingClientRect();
    puntero.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(puntero, camara);
    const hit = ray.intersectObjects(tocables, false).find((h) => h.object.visible);
    if (!hit) return;
    let info = hit.object.userData.info;
    if (info === 'panel') { const v = hit.uv ? 1 - hit.uv.y : 0.5; info = v < 0.36 ? 'fila' : v < 0.54 ? 'prefill' : v < 0.8 ? 'tokens' : 'memoria'; }
    if (alTocar) alTocar(info, { x: ev.clientX - r.left, y: ev.clientY - r.top });
  });
  // dónde apunta cada explicación (para el marcador y para elegir la vista)
  const PUNTOS = {
    personas: { v: () => lugares[3].p.getWorldPosition(V3()).add(V3(0, 1.2, 0)), vista: 'oficina' },
    tu: { v: () => lugares[0].monitor, vista: 'oficina' },
    cable: { v: () => tronco.getPointAt(0.35), vista: 'todo' },
    balanceador: { v: () => W(RACK.x, BAL.y + 0.08, RACK.z + RACK.d / 2), vista: 'servidor' },
    fila: { v: () => W(gpus[0].x, gpus[0].ytop + 0.12, CHASIS.z1 + 0.12), vista: 'servidor' },
    prefill: { v: () => W(gpus[0].x, gpus[0].ytop + 0.03, gpus[0].zm), vista: 'servidor' },
    tokens: { v: () => paneles[1].m.getWorldPosition(V3()).add(V3(0, -0.12, 0)), vista: 'servidor' },
    memoria: { v: () => paneles[0].m.getWorldPosition(V3()).add(V3(0, -0.34, 0)), vista: 'servidor' },
    gpu: { v: () => W(gpus[1].x, gpus[1].ytop, gpus[1].zm), vista: 'servidor' },
    ...Object.fromEntries(['cpu', 'ram', 'discos', 'red', 'ventiladores', 'fuentes'].map((k) => [k, { v: () => W(PARTES[k]), vista: 'servidor' }])),
  };
  let marcado = null;
  function marcar(info, { cambiarVista = true } = {}) {
    marcado = info && PUNTOS[info] ? info : null;
    if (marcado && cambiarVista && PUNTOS[marcado].vista !== vista && !(marcado === 'cable')) ponerVista(PUNTOS[marcado].vista);
    marcador.hidden = !marcado;
    sucio = true;
    return vista;
  }

  // ---------------------------------------------------------------- tema, tamaño y visibilidad
  pintar();
  medir();
  const ro = new ResizeObserver(() => { medir(); sucio = true; });
  ro.observe(contenedor);
  const mo = new MutationObserver(() => pintar());
  mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  const mq = matchMedia('(prefers-color-scheme: dark)');
  const alCambiarSistema = () => pintar();
  mq.addEventListener('change', alCambiarSistema);
  // ¿se ve el lienzo? se mira su posición en cada cuadro (más confiable que un IntersectionObserver con la escena a
  // pantalla completa); fuera de pantalla no se dibuja, y al volver se dibuja de nuevo
  let enPantalla = true;
  const verSiSeVe = () => { const r = contenedor.getBoundingClientRect(); const v = r.bottom > 0 && r.top < innerHeight && r.width > 0; if (v && !enPantalla) sucio = true; enPantalla = v; };

  // ---------------------------------------------------------------- cada cuadro: leer el motor y mover lo que cambió
  let antes = performance.now(), ultimoPanel = 0;
  const escritosVistos = new Map();
  // hay 9 lugares: con más conversaciones, las personas de más comparten los lugares 2 a 9 (y una etiqueta lo dice)
  const lugarDe = (persona) => (persona < lugares.length ? persona : 1 + ((persona - 1) % (lugares.length - 1)));

  function cuadro(e, eventos, ahora, ctx) {
    const dt = Math.min(0.1, (ahora - antes) / 1000); antes = ahora;
    const corre = ctx.velocidad > 0;
    // lo que tarda un paquete en recorrer el cable (en segundos reales): en cámara lenta, despacio para seguirlo
    const viaje = ctx.velocidad < 1 ? Math.min(12, Math.max(1.6, 0.34 / ctx.velocidad)) : ctx.velocidad >= 10 ? 0.55 : 1.1;
    const pocos = ctx.velocidad >= 600;

    // quién pregunta qué: persona → su pregunta en curso
    const dePersona = new Map();
    for (const r of e.replicas) for (const p of r.espera) dePersona.set(p.persona, p);
    for (const r of e.replicas) for (const p of r.corriendo) dePersona.set(p.persona, p);
    if (e.tu && e.tu.fin === null) dePersona.set(0, e.tu);

    // las preguntas que acaban de salir: un paquete de luz del monitor de quien pregunta a su GPU
    if (!pocos) for (const ev of eventos) {
      if (ev.tipo !== 'llega') continue;
      const r = e.replicas[ev.replica];
      const p = r.espera.find((x) => x.id === ev.id) || r.corriendo.find((x) => x.id === ev.id);
      const persona = p ? p.persona : ev.tu ? 0 : 1;
      lanzar(lugarDe(persona), ev.replica, persona === 0 ? 'tu' : 'pregunta', viaje, { tuyo: persona === 0 });
    }
    // los tokens que salen: un paquete verde de regreso cada tantos tokens (más espaciados a más velocidad; en cámara
    // lenta, uno por token)
    const cada = ctx.velocidad < 1 ? 1 : Math.max(4, Math.round(5 * Math.max(1, ctx.velocidad)));
    const siguen = new Set();
    for (const r of e.replicas) for (const p of r.corriendo) {
      siguen.add(p.id);
      if (p.primer === null) continue;
      const visto = escritosVistos.get(p.id) ?? 0;
      if (p.escritos - visto >= cada) { escritosVistos.set(p.id, p.escritos); if (!pocos) lanzar(lugarDe(p.persona), r.id, 'token', viaje * 0.9, { tuyo: p.persona === 0, tokens: p.escritos }); }
      else if (!escritosVistos.has(p.id)) escritosVistos.set(p.id, p.escritos);
    }
    for (const id of escritosVistos.keys()) if (!siguen.has(id)) escritosVistos.delete(id);

    // las personas: aparecen según «conversaciones»; teclean mientras escriben su pregunta
    lugares.forEach((l, k) => {
      const activa = k < ctx.conversaciones;
      const objetivo = activa ? 1 : 0;
      if (Math.abs(l.escala - objetivo) > 0.001) { l.escala += (objetivo - l.escala) * Math.min(1, dt * 9); if (Math.abs(l.escala - objetivo) < 0.01) l.escala = objetivo; l.p.scale.setScalar(Math.max(0.001, l.escala)); l.p.visible = l.escala > 0.01; sucio = true; }
      let estado = 'apagado';
      if (activa) {
        const p = dePersona.get(k);
        if (p) estado = p.primer !== null ? 'lee' : 'espera';
        else if (k > 0) { const per = e.personas.find((x) => x.id === k); estado = per && per.proxima !== null && per.proxima > e.t ? 'escribe' : 'apagado'; }
        else estado = e.tu && e.tu.fin !== null ? 'lee' : 'escribe';
      }
      if (k > 0 && estado !== l.estado) { l.pantalla.material = pantallas[estado]; sucio = true; }
      l.estado = estado;
      // tecleo y respiración: solo con el reloj andando
      if (l.p.visible && corre) {
        l.fase += dt * (estado === 'escribe' ? 14 : 2.2);
        const amp = estado === 'escribe' ? 0.16 : 0.03;
        l.brazos[0].rotation.x = Math.sin(l.fase) * amp; l.brazos[1].rotation.x = Math.sin(l.fase + Math.PI) * amp;
        l.cabeza.rotation.x = estado === 'lee' || estado === 'espera' ? -0.12 : Math.sin(l.fase * 0.3) * 0.04;
        sucio = true;
      }
    });

    // las GPUs: la fila delante, la barra del prefill encima y el panel con todo
    const resumen = ctx.resumen;
    resumen.forEach((s, k) => {
      const gp = gpus[k];
      if (!gp) return;
      gp.fila.forEach((f, i) => {
        const ver = i < s.fila;
        if (f.visible !== ver) { f.visible = ver; sucio = true; }
        const tuyo = s.tuya === 'fila' && i === Math.min(s.fila, 6) - 1;
        const col = tuyo ? 0xEC6A3F : 0x3D5AFE;
        if (f.material.color.getHex() !== col) { f.material.color.setHex(col); sucio = true; }
      });
      const leyendo = s.lee !== null;
      if (gp.lee.visible !== leyendo) { gp.lee.visible = leyendo; sucio = true; }
      if (leyendo) {
        const u = Math.max(0.04, s.lee);
        gp.lee.scale.z = u; gp.lee.position.z = gp.zg0 + (gp.lg * u) / 2;
        gp.lee.material.color.setHex(s.tuya === 'lee' ? 0xEC6A3F : 0xFFC857);
        gp.cuerpo.material.emissive?.setHex(0x332200);
        sucio = true;
      } else gp.cuerpo.material.emissive?.setHex(0x000000);
    });
    if (ahora - ultimoPanel > 160) {
      ultimoPanel = ahora;
      ctx.gpus.forEach((g, k) => { if (paneles[k]) dibujarPanel(paneles[k], g); });
      dibujarMonitorTu(ctx.respuesta || '', ctx.estadoTu || '');
    }

    // los ventiladores giran con la carga; el balanceador parpadea con cada pregunta; el reloj marca el tiempo simulado
    if (corre) {
      const ocupadas = e.replicas.filter((r) => r.plan).length;
      const giro = dt * (4 + 26 * (ocupadas / N));
      ventiladores.forEach((v) => { v.rotation.z += giro; });
      sucio = true;
    }
    ledsBal.forEach((l, k) => {
      if (l.userData.brillo > 0) { l.userData.brillo = Math.max(0, l.userData.brillo - dt * 3); sucio = true; }
      l.material.color.setRGB(0.24 + 0.76 * l.userData.brillo, 0.35 + 0.55 * l.userData.brillo, 1);
    });
    const tSeg = e.t % 60, tMin = (e.t / 60) % 60;
    const aSeg = -(tSeg / 60) * Math.PI * 2, aMin = -(tMin / 60) * Math.PI * 2;
    if (manoSeg.rotation.z !== aSeg) { manoSeg.rotation.z = aSeg; manoMin.rotation.z = aMin; sucio = true; }

    moverPaquetes(ahora);
    moverCamara(ahora);

    // dibujar solo si algo cambió y si la escena está en pantalla
    verSiSeVe();
    if (!sucio || !enPantalla || document.hidden) return;
    renderer.render(scene, camara);
    cuadros++;
    sucio = vivos.length > 0 || !!tween;
    // etiquetas y marcador encima del lienzo
    ponerEtq(etqTu, lugares[0].p.getWorldPosition(V3()).add(V3(0, 1.5, 0.05)));
    etqTu.hidden = etqTu.hidden || lugares[0].escala < 0.5 || vista === 'oficina';
    etqBal.textContent = ctx.reparto === 'azar' ? TX.balanceador_azar : TX.balanceador_ocupada;
    ponerEtq(etqBal, W(RACK.x - RACK.w / 2 - 0.05, BAL.y + 0.15, RACK.z + RACK.d / 2));
    const demas = ctx.conversaciones - lugares.length;
    if (demas > 0) { etqGente.textContent = TX.gente.replace('{n}', demas); ponerEtq(etqGente, V3(DESK_X, 1.85, FILAS_Z[0] - 0.4)); } else etqGente.hidden = true;
    if (marcado) ponerEtq(marcador, PUNTOS[marcado].v());
    ponerEtqPaquetes();
    // dónde va tu pregunta: una etiqueta sobre su GPU mientras está en fila, se lee o se escribe
    const l = ctx.tu;
    const tuViaja = vivos.some((v) => v.tuyo && !v.vuelta);
    if (l && l.estado !== 'listo' && gpus[l.replica] && !tuViaja) {
      const gp = gpus[l.replica];
      etqTuGpu.textContent = l.estado === 'fila' ? S.tu_fila : l.estado === 'lee' ? S.tu_lee.replace('{pct}', `${Math.round(l.leido * 100)} %`) : S.tu_escribe;
      ponerEtq(etqTuGpu, W(gp.x, gp.ytop + 0.12, gp.zm), -120);
    } else etqTuGpu.hidden = true;
    // los nombres de las piezas del servidor: solo de cerca
    const cerca = vista === 'servidor' || camara.position.distanceTo(W(RACK.x, 0.6, -0.7)) < 4.2 * SALA.s;
    for (const { el, v } of Object.values(etqPartes)) { if (cerca) ponerEtq(el, W(v), -100); else el.hidden = true; }
  }

  // para las pruebas (tools/check.mjs): dibuja un cuadro y cuenta los pixeles pintados
  function muestra() {
    renderer.render(scene, camara);
    const gl = renderer.getContext(), w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
    const px = new Uint8Array(w * h * 4);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    let pintados = 0; const colores = new Set();
    for (let i = 0; i < px.length; i += 4 * 37) if (px[i + 3] > 0) { pintados++; colores.add((px[i] >> 4) << 8 | (px[i + 1] >> 4) << 4 | (px[i + 2] >> 4)); }
    return { w, h, pintados: pintados / (px.length / (4 * 37)), colores: colores.size, cuadros };
  }

  function destruir() {
    ro.disconnect(); mo.disconnect(); mq.removeEventListener('change', alCambiarSistema);
    renderer.dispose(); canvas.remove(); capaHtml.remove();
  }

  return { cuadro, vista: ponerVista, marcar, muestra, destruir, margenes, get cuadros() { return cuadros; }, get vistaActual() { return vista; }, get camaraPos() { return camara.position.toArray().map((x) => Math.round(x * 1000) / 1000); } };
}

// La escena 3D del láser, la misma de «Arma tu servidor», pero movida por tu programa. escena/ es una copia exacta:
// aquí solo se le agrega una acción más, «tu_codigo», y la nube con los puntos que tú mandas.
import { crearProyecto3D } from './escena/proyectos/motor.js';
import * as laser from './escena/proyectos/laser-soldadura.js';
import { COL, CADA, EMPUJA } from './flujo.js';

const FILAS = 1300, ALZA = 66, LARGAS = 1001, ANCHAS = 61;       // perfiles que caben en una nube, qué tan alto flota (mm), y la malla de la pieza real
const COLOR = { bien: '#4dffa6', mal: '#ff6a5c', duda: '#ffc24d', real: '#cfe0ff' };
export const colorDe = (p) => (p.veredicto && p.pasa ? 'bien' : p.veredicto && /^(NG|MALA)$/.test(p.veredicto.resultado) ? 'mal' : 'duda');

const VS = `attribute vec3 aCol; attribute float aNace; uniform float uS,uAlza,uEscY,uAlto,uTam,uOp; varying vec4 vC;
  void main(){ if (position.y < -900.) { gl_Position = vec4(2., 2., 2., 1.); gl_PointSize = 0.; return; }
    float d = max(0., uS - aNace), k = 1. - pow(1. - clamp(d / 46., 0., 1.), 3.);
    vec3 p = vec3(position.x, .8 + position.y * mix(1., uEscY, k) + uAlza * k, position.z);
    vec4 m = modelViewMatrix * vec4(p, 1.); gl_Position = projectionMatrix * m; gl_PointSize = max(1.15, uTam * uAlto * projectionMatrix[1][1] * .5 / -m.z);
    vC = vec4(mix(aCol, vec3(2.4, .7, .45), exp(-d / 9.) * .85), uOp); }`;
const FS = 'varying vec4 vC; void main(){ vec2 q = gl_PointCoord - .5; if (dot(q, q) > .25) discard; gl_FragColor = vC; if (gl_FragColor.a < .02) discard;\n#include <colorspace_fragment>\n}';

export const largoDe = (p) => (p.a === undefined ? 0 : p.b - p.a);

export function crearEscena(contenedor, M, { quieto = false } = {}) {
  let K, T, orig; const op = { altura: 4, vista: 'nube' }, nubes = [], reales = [], letras = [];
  const mod = (n) => ((n % 4) + 4) % 4, xDe = (p) => M.S - CADA * p.n;
  // de un lugar a lo ancho (mm) al renglón de la malla de la pieza real
  const enMalla = (z) => { const a = Math.min(30, Math.abs(z)), u = a < 8.5 ? (a / 8.5) * 0.72 : 0.72 + ((a - 8.5) / 21.5) * 0.28; return 30 + Math.sign(z) * u * 30; };
  // la altura de la pieza real; s: mm desde su orilla de adelante
  function alturaReal(p, s, z) {
    if (!p || !p.real || s < -0.01 || s > p.largo + 0.01 || Math.abs(z) > 75) return -6; s = Math.max(0, s);
    const i = Math.min(LARGAS - 1.001, (s / p.largo) * (LARGAS - 1)), j = Math.min(59.999, enMalla(z)), a = Math.floor(i), b = Math.floor(j), u = i - a, w = j - b, R = p.real;
    return (R[a * 61 + b] * (1 - w) + R[a * 61 + b + 1] * w) * (1 - u) + (R[(a + 1) * 61 + b] * (1 - w) + R[(a + 1) * 61 + b + 1] * w) * u;
  }

  function construir(k, cfg) {
    K = k; T = cfg.taller; orig = cfg.cuadro; const { V3 } = K, { YS, Y } = T;
    // cuatro piezas reales y cuatro nubes: las que caben en la banda
    for (let q = 0; q < 4; q++) { const g = placa(); T.geoPlaca.push(g); reales.push(g); nubes.push(nube()); }
    T.ACC.tu_codigo = {
      foto: 0, get cerca() { return op.vista !== 'celda'; },
      celda: { caja: [V3(-760, 60, -470), V3(780, 1130, 520)], dir: V3(0.5, 0.42, 1) },
      nube: { caja: [V3(-60, Y + 4, -62), V3(300, Y + 118, 70)], dir: V3(1, 0.52, 0.7) },
      linea: { caja: [V3(0, YS + 50, -22), V3(46, YS + 78, 22)], dir: V3(1, 0.3, 0.22) },
      salida: { caja: [V3(60, 120, -420), V3(760, 1130, 520)], dir: V3(0.2, 0.52, 1) },
      f: accion,
    };
    cfg.cuadro = (t, dt, S) => { orig(t, dt, S); despues(dt); };
  }

  // la franja del cordón, con la malla que manda mundo_laser.py y los colores de acero quemado de la escena original
  function placa() {
    const { THREE } = K, g = new THREE.BufferGeometry(), nz = ANCHAS, de = T.geoPlaca[0].attributes, n = LARGAS * nz + 4 * nz, P = new Float32Array(n * 3), C = new Float32Array(n * 3), U = new Float32Array(n * 2), X = [];
    g.userData.base = de.color.array.slice(0, nz * 3); let o = 0; const mete = (x, y, z, c, u) => { P.set([x, y, z], o * 3); C.set(c, o * 3); U.set(u, o * 2); o++; };
    for (let i = 0; i < LARGAS; i++) for (let j = 0; j < nz; j++) { const x = -150 + (300 * i) / (LARGAS - 1), z = de.position.getZ(j); mete(x, 0, z, [0, 0, 0], [(x + 150) / 300, z / 60 + 0.5]); if (i && j) { const a = i * nz + j; X.push(a - nz - 1, a - nz, a - 1, a - nz, a, a - 1); } }
    for (const s of [-1, 1]) { const b = o; for (let j = 0; j < nz; j++) { const z = de.position.getZ(j); mete(s * 150, 0, z, [0.3, 0.31, 0.33], [0, 0.02]); mete(s * 150, -6, z, [0.3, 0.31, 0.33], [0, 0.02]); if (j) { const a = b + j * 2; X.push(...(s > 0 ? [a - 2, a, a - 1, a, a + 1, a - 1] : [a - 2, a - 1, a, a, a - 1, a + 1])); } } }
    g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('color', new THREE.BufferAttribute(C, 3)); g.setAttribute('uv', new THREE.BufferAttribute(U, 2)); g.setIndex(X); return g;
  }

  // ---------------------------------------------------------------- la nube con tus puntos
  function nube() {
    const { THREE, raiz, escala } = K, n = FILAS * COL, g = new THREE.BufferGeometry(), at = (k, t) => { const a = new THREE.BufferAttribute(new Float32Array(n * t), t).setUsage(THREE.DynamicDrawUsage); g.setAttribute(k, a); return a; };
    const N = { pos: at('position', 3), col: at('aCol', 3), nace: at('aNace', 1), filas: 0, antes: null, p: null, mapa: document.createElement('canvas') }; N.mapa.width = 300; N.mapa.height = COL; N.x = N.mapa.getContext('2d');
    N.u = { uS: { value: 0 }, uAlza: { value: ALZA }, uEscY: { value: 4 }, uAlto: { value: 800 }, uTam: { value: 0.5 * escala }, uOp: { value: 1 } };
    N.m = new THREE.Points(g, new THREE.ShaderMaterial({ uniforms: N.u, vertexShader: VS, fragmentShader: FS, transparent: true, depthWrite: true, toneMapped: false })); N.m.frustumCulled = false; N.m.visible = false; g.setDrawRange(0, 0); g.computeBoundingSphere(); raiz.add(N.m);
    const v2 = new THREE.Vector2(); N.m.onBeforeRender = (r) => { N.u.uAlto.value = r.getDrawingBufferSize(v2).y; }; return N;
  }
  function empieza(p) {
    if (!p) { nubes.forEach((N) => { N.p = null; N.m.visible = false; }); return; }
    const N = nubes[mod(p.n)]; Object.assign(N, { p, filas: 0, antes: null }); N.m.geometry.setDrawRange(0, 0); N.x.clearRect(0, 0, 300, COL);
    if (!p.real) return;
    const g = reales[mod(p.n)], a = g.attributes.position, c = g.attributes.color, base = g.userData.base, nz = ANCHAS, negra = (s, z) => p.manchas.some(([s0, s1, y0, y1]) => s >= s0 && s <= s1 && z > y0 && z < y1);
    for (let i = 0; i < LARGAS; i++) for (let j = 0; j < nz; j++) { const o = i * nz + j, k = negra(((LARGAS - 1 - i) / (LARGAS - 1)) * p.largo, a.getZ(o)) ? 0.05 : 1; a.setY(o, p.real[(LARGAS - 1 - i) * nz + j] + 0.02); c.setXYZ(o, base[j * 3] * k, base[j * 3 + 1] * k, base[j * 3 + 2] * k); }
    for (let e = 0; e < 2; e++) for (let j = 0; j < nz; j++) a.setY(LARGAS * nz + e * 2 * nz + j * 2, p.real[(e ? 0 : LARGAS - 1) * nz + j] + 0.02);
    a.needsUpdate = c.needsUpdate = true; g.computeVertexNormals(); g.computeBoundingSphere();
  }
  function fila(p, f) {
    // tu largo: del primer al último perfil donde se ve placa y no la banda vacía, que está 6 mm abajo
    let hay = 0; for (let j = 0; j < COL; j++) if (f.z[j] > -3) hay++; if (hay > COL / 3) { if (p.a === undefined) p.a = f.s; p.b = f.s + 0.4; }
    const N = nubes[mod(p.n)]; if (N.p !== p || N.filas >= FILAS) return;
    const q = N.filas++, P = N.pos.array, C = N.col.array, B = N.nace.array, { y, z } = f, ini = p.real ? 152 : 150, x = ini - f.s, nace = M.S, img = N.x.createImageData(1, COL);
    for (let j = 0; j < COL; j++) {
      const o = q * COL + j, h = z[j]; B[o] = nace; P[o * 3] = x; P[o * 3 + 2] = Number.isFinite(y[j]) ? y[j] : 0;
      if (!Number.isFinite(h) || !Number.isFinite(y[j])) { P[o * 3 + 1] = -999; continue; }
      P[o * 3 + 1] = h; const a = z[Math.max(0, j - 1)], b = z[Math.min(COL - 1, j + 1)], w = y[Math.min(COL - 1, j + 1)] - y[Math.max(0, j - 1)], gz = Number.isFinite(b - a) && Math.abs(w) > 0.05 ? (b - a) / w : 0, d = N.antes ? h - N.antes.z[j] : 0, dx = N.antes ? f.s - N.antes.s : 1, gx = Number.isFinite(d) && dx > 0 ? -d / dx : 0;
      const luz = K.tope((1 - 1.5 * gz - 1.2 * gx) / Math.sqrt(1 + 4 * gz * gz + 4 * gx * gx), 0.16, 1.5) * 0.8, k = T.colorDe(h); for (let m = 0; m < 3; m++) { C[o * 3 + m] = k[m] * luz; img.data[j * 4 + m] = 255 * Math.min(1, k[m] * luz) ** 0.5; } img.data[j * 4 + 3] = 255;
    }
    for (const a of [N.pos, N.col, N.nace]) { a.addUpdateRange(q * COL * a.itemSize, COL * a.itemSize); a.needsUpdate = true; }
    N.m.geometry.setDrawRange(0, N.filas * COL); const c = 299 - Math.floor((f.s - (p.real ? 2 : 0)) * 300 / (p.largo || 300)); if (c >= 0 && c < 300) { N.x.putImageData(img, c, 0); N.x.putImageData(img, Math.max(0, c - 1), 0); }
    N.antes = { z, s: f.s };
  }

  // ---------------------------------------------------------------- lo que hace la celda en cada cuadro
  function accion(t, E) {
    const { V3, tope } = K, { YS, XE } = T, ult = M.piezas[M.piezas.length - 1], ahora = performance.now() / 1000, prendida = M.estado === 'corriendo' || M.v > 0;
    E.s = M.S; E.nubes = []; E.sinVision = true; E.rueda = M.S; E.sol = 0.72; E.laser = prendida ? 1 : 0; E.cono = prendida ? 0.55 : 0; E.plcVivo = prendida; E.pc = prendida ? 0x3dff96 : 0xffb02e;
    if (op.vista === 'linea') { E.cono *= 0.3; E.abanico = 0.5; }
    const de = (n) => M.piezas.find((p) => p.n === n), aqui = M.piezas.find((p) => Math.abs(xDe(p)) <= 150);
    E.tipo = (n) => 6 + mod(n); E.lin = aqui ? (z) => alturaReal(aqui, 150 - xDe(aqui), z) : () => -6;
    let luz = prendida ? [0, 0, 1] : [0, 0, 0];
    for (const p of M.piezas) {
      const x = xDe(p), te = p.tEmpuje ? ahora - p.tEmpuje : -1; p.te = te; if (te >= 0) E.emp = Math.max(E.emp, T.golpe(te));
      if ((p.veredicto || p.muda) && !(p.veredicto && p.pasa) && x < 700 && te < 1.6) luz = colorDe(p) === 'mal' ? [1, 0, 0] : [0, 1, 0];
      if (p.destino === 'aparta' && x > PULSO0 && x < XE) E.pulsos.push(['c_empujador', (x - PULSO0) / (XE - PULSO0)]);
    }
    E.luz = luz;
    E.mueve = (n) => { const p = de(n); if (!p || !p.real) return { fuera: true }; if (p.te >= 0) return T.caida(p.te); return xDe(p) > 896 ? { fuera: true } : null; };
    // el marco: ahí debe caber la pieza si tu medida es buena. Mide lo que mide la pieza real
    for (const p of M.piezas) {
      const N = nubes[mod(p.n)], x = xDe(p); if (!p.real || p.te >= 0 || N.p !== p || x < -150 || x > EMPUJA + 160) continue;
      const y = YS + 0.8 + ALZA, a = Math.max(x - 150, 0), b = x + 150, k = tope((560 - x) / 90), W = 34, g = op.vista === 'linea' ? 0.18 : 0.42, c = COLOR.real, linea = (u, v, gr = g, col = c, f = 0.75) => T.ray(u, v, gr, col, f * k);
      if (b - a < 2) continue;
      T.lam(V3(a, y, -W), V3(b, y, -W), V3(b, y, W), V3(a, y, W), 0x3f7dff, 0.09 * k); linea(V3(a, y, -W), V3(b, y, -W)); linea(V3(a, y, W), V3(b, y, W)); linea(V3(b, y, -W), V3(b, y, W)); if (x >= 150) linea(V3(x - 150, y, -W), V3(x - 150, y, W));
      if (op.vista === 'linea') continue;
      for (let mm = 0; mm <= 300; mm += 10) { const xx = b - mm; if (xx < a) break; linea(V3(xx, y, W), V3(xx, y, W + (mm % 50 ? 2.5 : 6)), 0.3); }
      // dos reglas: la blanca es la pieza real; la de color, lo que salió de tu cuenta
      const tuya = p.largo && p.acabo ? largoDe(p) : null; if (tuya === null || p !== ult) continue;
      const bien = Math.abs(tuya - p.largo) <= 2, cT = bien ? COLOR.bien : COLOR.mal, z1 = W + 14, z2 = W + 26; for (const [z, l, col] of [[z1, p.largo, c], [z2, tuya, cT]]) { linea(V3(b, y, z), V3(b - l, y, z), 0.7, col, 1.3); for (const xx of [b, b - l]) linea(V3(xx, y, z - 3), V3(xx, y, z + 3), 0.7, col, 1.3); }
      if (!bien) { T.let3(`${p.largo.toFixed(0)} mm`, V3(b - p.largo + 22, y + 9, z1 + 4), 12, c, k); T.let3(`${tuya.toFixed(0)} mm`, V3(b - tuya / 2, y - 6, z2 + 8), 14, cT, k); }
    }
    for (const p of M.piezas) { const x = xDe(p); if (p !== ult && !p.veredicto && !p.muda) continue; if ((p.veredicto || p.muda) && x < 600 && (p.te < 0 || p.te < 0.3)) { const t9 = p.pasa ? 'OK' : colorDe(p) === 'mal' ? 'NG' : '?'; T.let3(t9, V3(x, YS + ALZA + 58, 0), 30, COLOR[colorDe(p)], tope((600 - x) / 60)); } }
  }
  const PULSO0 = 340;

  let lento = 1;
  function despues(dt) {
    const { escala } = K, { YS } = T;
    for (const N of nubes) {
      const p = N.p; if (!p || !M.piezas.includes(p) || !N.filas) { N.m.visible = false; continue; }
      const x = xDe(p), c = p.te >= 0 ? T.caida(p.te) : null, o = p.te >= 0 ? Math.max(0, 1 - p.te / 0.45) : K.tope((720 - x) / 120); N.m.visible = o > 0.02; N.m.position.set(c && !c.fuera ? c.x : x, YS, c && !c.fuera ? c.z : 0); N.u.uS.value = M.S; N.u.uEscY.value = op.altura; N.u.uOp.value = o; N.u.uTam.value = (op.vista === 'linea' ? 0.36 : 0.62) * escala;
    }
    for (const c of Object.values(T.cables)) if (M.estado !== 'corriendo' && !M.v) c.activo = false;
    // la pantalla del operador: tu mapa de alturas visto desde arriba
    lento += dt; T.hmi.visible = true; if (lento < 0.09) return; lento = 0;
    const p = M.piezas[M.piezas.length - 1], N = p && nubes[mod(p.n)];
    T.hmi.redibujar((c, w, h) => {
      c.fillStyle = '#060b1c'; c.fillRect(0, 0, w, h); const texto = (s, x, y, t, col, al = 'left') => { c.font = `800 ${t}px ui-monospace, Menlo, monospace`; c.fillStyle = col; c.textAlign = al; c.textBaseline = 'middle'; c.fillText(s, x, y); };
      if (!p) { texto('esperando', w / 2, h / 2 - 30, 60, '#8fa3d8', 'center'); texto('tu programa', w / 2, h / 2 + 40, 60, '#8fa3d8', 'center'); return; }
      texto(p.nombre.slice(0, 24), 24, 50, 42, '#fff'); c.strokeStyle = 'rgba(140,170,255,.4)'; c.lineWidth = 3; c.strokeRect(24, 96, w - 48, 250); c.imageSmoothingEnabled = true; c.drawImage(N.mapa, 0, COL * 0.12, 300, COL * 0.76, 24, 96, w - 48, 250);
      const col = COLOR[p.veredicto || p.muda ? (p.muda ? 'duda' : colorDe(p)) : 'real']; texto(p.muda ? 'SIN RESPUESTA' : p.veredicto ? p.veredicto.resultado : `${largoDe(p).toFixed(0)} mm`, w / 2, h - 82, 88, col, 'center');
    });
  }

  const E3 = crearProyecto3D(contenedor, laser, { quieto, alConstruir: construir });
  const ver = (vista, animar = true) => { op.vista = vista; E3.mostrar({ modo: 'vivo', accion: 'tu_codigo', vista }, animar); };
  ver('nube', false);
  return { E3, K, ver, empieza, fila, alturaReal, color: (h) => `rgb(${T.colorDe(h).map((v) => Math.round(255 * Math.min(1, v) ** 0.5)).join(',')})`, vistas: () => T.ACC.tu_codigo, altura: (k) => { op.altura = k; }, get vista() { return op.vista; } };
}

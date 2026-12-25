// «El láser que mide soldaduras»: una mesa con banda, dos placas soldadas que avanzan, un láser de línea que cae a plomo
// y una cámara inclinada que ve cómo esa línea se dobla con la altura. Cada disparo del encoder agrega un renglón a la
// nube de puntos. x: avance de la banda; y: arriba; z: a lo ancho. Todo en milímetros.
export const escala = 0.01;

export function construir(K) {
  const { V3, MT, std, brilla, haz, raiz, caja, cil, copias, tornillos, perfil, camaraInd, particulas, pantalla, pieza, cable, piso, THREE, tope } = K;
  piso(); const Y = 420, L = 1500, W = 340;             // la altura de la banda, su largo y su ancho
  // ---------------------------------------------------------------- la banda
  const mesa = pieza('banda', { desde: [0, -500, 0] });
  for (const s of [-1, 1]) { perfil(L, 0, Y - 40, s * (W / 2 + 26), mesa, 'x'); for (const x of [-L / 2 + 60, 0, L / 2 - 60]) perfil(Y - 60, x, (Y - 60) / 2, s * (W / 2 + 26), mesa, 'y'); }
  for (const x of [-L / 2 + 60, L / 2 - 60]) perfil(W + 12, x, 110, 0, mesa, 'z');
  caja(L - 40, 6, W, MT.banda, 0, Y - 3, 0, mesa, 1); for (const x of [-L / 2 + 20, L / 2 - 20]) cil(34, W, MT.aceroOsc, x, Y - 34, 0, mesa, { eje: 'z' });
  const motorB = new THREE.Group(); motorB.position.set(L / 2 - 20, Y - 34, W / 2 + 120); mesa.add(motorB); cil(46, 120, MT.azul, 0, 0, 20, motorB, { eje: 'z' }); caja(96, 96, 50, MT.aluNegro, 0, 0, -50, motorB); copias(new THREE.BoxGeometry(4, 100, 100), MT.azul, Array.from({ length: 9 }, (_, i) => [0, 0, 20, 0, 0, (i * Math.PI) / 9]), motorB);
  // ---------------------------------------------------------------- las placas soldadas: la altura de la soldadura en cada punto
  const LP = 420, ANCHO = 220, falta = (x) => Math.exp(-(((x - 62) / 26) ** 2)), poro = (x, z) => -7 * Math.exp(-(((x + 88) / 7) ** 2 + ((z - 3) / 7) ** 2));
  const alt = (x, z) => { const r = 1 - (z / 17) ** 2; return (r > 0 ? 7.5 * Math.sqrt(r) * (1 - 0.95 * falta(x)) + 0.55 * Math.sin(x * 0.42 - (z * z) / 60) * r : 0) + poro(x, z); };
  const placaG = pieza('placas', { desde: [-900, 260, 0] }), movil = new THREE.Group(); placaG.add(movil);
  for (const s of [-1, 1]) caja(LP, 12, ANCHO / 2 - 1, MT.acero, 0, Y + 6, s * (ANCHO / 4), movil, 1);
  const gc = new THREE.PlaneGeometry(LP, 40, 260, 34); gc.rotateX(-Math.PI / 2); { const p = gc.attributes.position; for (let i = 0; i < p.count; i++) p.setY(i, Y + 12 + alt(p.getX(i), p.getZ(i))); gc.computeVertexNormals(); }
  const cordon = new THREE.Mesh(gc, std(0x8f8a86, 0.34, 0.85)); cordon.castShadow = cordon.receiveShadow = true; movil.add(cordon);
  // el color del calor alrededor de la soldadura
  for (const s of [-1, 1]) [[0x35508f, 7, 0.55], [0x7a4a86, 6, 0.5], [0xb98343, 7, 0.45]].reduce((z, [c, w, o]) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(LP, w), std(c, 0.3, 0.8, { transparent: true, opacity: o, polygonOffset: true, polygonOffsetFactor: -1 })); m.rotation.x = -Math.PI / 2; m.position.set(0, Y + 12.3, s * (z + w / 2)); movil.add(m); return z + w; }, 20);
  // ---------------------------------------------------------------- el arco que sostiene la óptica
  const arco = pieza('arco', { desde: [0, 700, 0], sale: [0, 120, -260] }), YA = Y + 520;
  for (const s of [-1, 1]) perfil(YA, 0, YA / 2, s * (W / 2 + 74), arco, 'y'); perfil(W + 188, 0, YA + 20, 0, arco, 'z'); perfil(330, 185, YA + 20, 0, arco, 'x');
  for (const s of [-1, 1]) { caja(60, 6, 60, MT.aluNegro, 0, 3, s * (W / 2 + 74), arco); tornillos(6, [[-20, 8, s * (W / 2 + 74) - 20], [20, 8, s * (W / 2 + 74) + 20]], arco); }
  // ---------------------------------------------------------------- el láser de línea, a plomo
  const las = pieza('laser', { desde: [0, 500, 300], sale: [-190, 60, 0], giro: [0, 2, 0] }), YL = Y + 360;
  caja(46, 90, 46, MT.aluNegro, 0, YL + 45, 0, las); for (let k = 0; k < 6; k++) caja(54, 3, 54, MT.aluNegro, 0, YL + 30 + k * 10, 0, las, 0.5); cil(15, 24, MT.oro, 0, YL - 12, 0, las); cil(11, 2, brilla(0xff2a2a, 3), 0, YL - 24.5, 0, las); caja(14, 110, 40, MT.alu, 0, YL + 145, 0, las); caja(1, 26, 26, MT.amarillo, -23.6, YL + 60, 0, las, 0);
  const YS = Y + 12, medio = 120, planoG = new THREE.BufferGeometry(); planoG.setAttribute('position', new THREE.BufferAttribute(new Float32Array([0, YL - 24, 0, 0, YS, -medio, 0, YS, medio]), 3));
  const plano = new THREE.Mesh(planoG, haz(0xff1c1c, 0.17)); raiz.add(plano);
  const NZ = 220, linG = new THREE.BufferGeometry(), linP = new Float32Array(NZ * 2 * 3); linG.setAttribute('position', new THREE.BufferAttribute(linP, 3)); { const ix = []; for (let i = 0; i < NZ - 1; i++) ix.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2); linG.setIndex(ix); }
  const linea = new THREE.Mesh(linG, brilla(0xff2020, 3.4, { side: THREE.DoubleSide })); linea.frustumCulled = false; raiz.add(linea);
  // ---------------------------------------------------------------- la cámara, inclinada, con su filtro
  const cam = pieza('camara', { desde: [600, 500, 0], sale: [240, 90, 0], giro: [0, -2, 0.5] }), mira = V3(0, YS, 0); let angulo = 35;
  const cuerpo = new THREE.Group(); cam.add(cuerpo); const ci = camaraInd(cuerpo, { lado: 34, largo: 52, lente: 44, rLente: 18 }); cil(19, 5, brilla(0xff3b30, 0.7), 0, -54, 0, ci); caja(14, 14, 90, MT.alu, 0, 40, -50, ci);
  const D = 330, conoG = new THREE.BufferGeometry(); conoG.setAttribute('position', new THREE.BufferAttribute(new Float32Array(9), 3)); const vision = new THREE.Mesh(conoG, haz(0x4aa3ff, 0.12)); raiz.add(vision);
  function ponAngulo(a) { angulo = a; const t = (a * Math.PI) / 180, p = V3(Math.sin(t) * D, YS + Math.cos(t) * D, 0); cuerpo.position.copy(p); cuerpo.rotation.set(0, 0, -t); const o = p.clone().lerp(mira, 0.17); conoG.attributes.position.array.set([o.x, o.y, 0, 0, YS, -medio * 0.86, 0, YS, medio * 0.86]); conoG.attributes.position.needsUpdate = true; } ponAngulo(35);
  // ---------------------------------------------------------------- el encoder, el gabinete y la pantalla
  const enc = pieza('encoder', { desde: [-300, 200, 400], sale: [-60, 0, 200] }), rueda = new THREE.Group(); rueda.position.set(-420, Y + 33, W / 2 - 20); enc.add(rueda); cil(33, 16, MT.goma, 0, 0, 0, rueda, { eje: 'z' }); cil(24, 18, MT.alu, 0, 0, 0, rueda, { eje: 'z' }); copias(new THREE.BoxGeometry(6, 40, 19), MT.aceroOsc, [[0, 0, 0], [0, 0, 0, 0, 0, Math.PI / 2]], rueda); cil(29, 54, MT.aluNegro, -420, Y + 33, W / 2 + 26, enc, { eje: 'z' }); caja(20, 90, 12, MT.alu, -420, Y + 70, W / 2 + 26, enc);
  const gab = pieza('gabinete', { desde: [0, 0, -900], sale: [0, 0, -260] }), XG = -470, ZG = -W / 2 - 190; caja(380, 500, 160, MT.chapa, XG, Y + 130, ZG, gab, 4); caja(350, 470, 4, std(0x565d6b, 0.6, 0.3), XG, Y + 130, ZG + 80, gab); for (const x of [-1, 1]) perfil(Y + 380, XG + x * 150, (Y + 380) / 2, ZG - 100, gab, 'y');
  for (const y of [240, 40]) caja(330, 7, 6, MT.alu, XG, Y + y, ZG + 86, gab, 0.5);
  const cerebro = pieza('computo', { desde: [0, 0, 700], sale: [0, 40, 260] }); caja(170, 100, 60, MT.aluNegro, XG + 60, Y + 245, ZG + 118, cerebro); copias(new THREE.BoxGeometry(4, 96, 22), MT.aluNegro, Array.from({ length: 16 }, (_, i) => [XG - 16 + i * 10, Y + 245, ZG + 156]), cerebro); caja(4, 4, 2, MT.ledVerde, XG + 130, Y + 200, ZG + 149, cerebro, 0);
  const plc = pieza('plc', { desde: [0, 0, 700], sale: [0, -40, 230] }); caja(90, 100, 74, MT.gris, XG - 110, Y + 45, ZG + 122, plc); for (let k = 0; k < 8; k++) caja(5, 5, 2, k % 3 ? MT.ledVerde : MT.ledAmbar, XG - 142 + k * 9, Y + 70, ZG + 160, plc, 0); caja(62, 100, 74, MT.plastico, XG - 28, Y + 45, ZG + 122, plc); caja(56, 26, 6, MT.verde, XG - 110, Y + 10, ZG + 160, plc);
  const tele = pieza('pantalla', { desde: [500, 500, 0], sale: [120, 90, 0] }), XT = 440, ZT = -W / 2 - 130; perfil(Y + 260, XT, (Y + 260) / 2, ZT - 30, tele, 'y'); caja(420, 262, 26, MT.plastico, XT, Y + 330, ZT, tele, 5);
  const perfilTx = pantalla(400, 242, 640, () => {}, tele); perfilTx.position.set(XT, Y + 330, ZT + 14);
  const torre = pieza('torreta', { desde: [0, 500, 0], sale: [60, 140, 0] }); cil(9, 60, MT.alu, XT + 160, Y + 491, ZT, torre); const luces = [0xff3b30, 0xffb02e, 0x3dff96].map((c, i) => { const m = cil(20, 34, brilla(c, 0.2), XT + 160, Y + 610 - i * 36, ZT, torre); m.userData.c = c; return m; });
  // ---------------------------------------------------------------- los cables
  const oc = V3(Math.sin(0.61) * 400, YS + Math.cos(0.61) * 400, 0);
  cable('c_camara', [oc, V3(230, YA + 60, -60), V3(40, YA + 60, -W / 2 - 74), V3(-200, Y + 480, ZG), V3(XG + 100, Y + 400, ZG + 60), V3(XG + 90, Y + 297, ZG + 118)], 4, MT.azul);
  cable('c_laser', [V3(0, YL + 92, 20), V3(-20, YA + 70, -20), V3(-60, YA + 50, -W / 2 - 60), V3(-260, Y + 440, ZG + 20), V3(XG - 20, Y + 380, ZG + 100), V3(XG - 28, Y + 96, ZG + 124)], 3.4, MT.rojo);
  cable('c_encoder', [V3(-420, Y + 33, W / 2 + 54), V3(-440, Y - 20, W / 2 + 90), V3(-560, 90, 120), V3(-560, 90, ZG + 40), V3(XG - 130, Y - 160, ZG + 110), V3(XG - 120, Y - 8, ZG + 124)], 3.4, MT.goma);
  cable('c_red', [V3(XG + 100, Y + 194, ZG + 124), V3(XG + 90, Y + 140, ZG + 170), V3(XG - 60, Y + 130, ZG + 176), V3(XG - 90, Y + 97, ZG + 150)], 3, MT.verde);
  // ---------------------------------------------------------------- la nube: un renglón por disparo, flota arriba de la placa ya medida
  const RX = 150, RZ = 90, nube = particulas(RX * RZ, { tam: 3.6, opacidad: 0.95 }), Cc = new THREE.Color(), YN = 128, zDe = (j) => (j / (RZ - 1) - 0.5) * 150;
  const colorAlt = (h) => { const u = tope((h + 5) / 13); return Cc.setHSL(0.66 - 0.66 * u, 1, 0.5).getHex(); };
  const VEL = 62, ciclo = LP + 420; let puesto = -1, xPl = 0, malo = false;
  function dibPantalla(x0, dentro) { perfilTx.redibujar((c, w, h) => { c.fillStyle = '#060a18'; c.fillRect(0, 0, w, h); c.strokeStyle = 'rgba(120,150,255,.18)'; for (let k = 0; k <= 8; k++) { c.beginPath(); c.moveTo((k * w) / 8, 0); c.lineTo((k * w) / 8, h); c.moveTo(0, (k * h) / 8); c.lineTo(w, (k * h) / 8); c.stroke(); } c.strokeStyle = malo && dentro ? '#ff5b4d' : '#4dffa6'; c.lineWidth = 5; c.shadowColor = c.strokeStyle; c.shadowBlur = 14; c.beginPath(); for (let i = 0; i <= 160; i++) { const z = (i / 160 - 0.5) * 80, y = dentro ? alt(x0, z) : -14; c.lineTo((i * w) / 160, h * 0.72 - y * 15 * Math.sin((angulo * Math.PI) / 180) / 0.57); } c.stroke(); c.shadowBlur = 0; }); }
  let tPant = 0;
  return {
    vistas: {
      celda: { caja: [V3(-700, 60, -330), V3(640, Y + 560, 260)], dir: V3(0.55, 0.42, 1) }, optica: { caja: [V3(-140, Y - 20, -150), V3(330, Y + 440, 150)], dir: V3(0.35, 0.16, 1) },
      linea: { caja: [V3(-120, Y, -90), V3(150, Y + 150, 90)], dir: V3(0.9, 0.62, 0.8) }, nube: { caja: [V3(-330, Y, -110), V3(330, Y + 210, 110)], dir: V3(0.3, 0.75, 1) }, gabinete: { caja: [V3(XG - 210, Y - 130, ZG), V3(XG + 210, Y + 390, ZG + 120)], dir: V3(0.3, 0.12, 1) },
    }, vistaInicial: 'celda', resplandor: 0.5,
    alJugar(j) { if (j && j.angulo) ponAngulo(j.angulo); },
    cuadro(t, dt, S) {
      const vivo = S.modo === 'vivo', rayo = S.modo !== 'despiece' && S.listo('laser') > 0.97 && (vivo || S.listo('c_laser') > 0.97); plano.visible = linea.visible = rayo; vision.visible = S.modo !== 'despiece' && S.listo('camara') > 0.97 && (vivo || rayo);
      const u = vivo ? (t * VEL) % ciclo : 0; xPl = vivo ? u - ciclo / 2 : -260 * (1 - S.k) - 0; movil.position.x = xPl; if (vivo) rueda.rotation.z = -(t * VEL) / 33;
      const x0 = -xPl, dentro = Math.abs(x0) < LP / 2;                      // el punto de la placa que está bajo el láser
      for (let i = 0; i < NZ; i++) { const z = (i / (NZ - 1) - 0.5) * medio * 2, enPlaca = dentro && Math.abs(z) < ANCHO / 2, y = enPlaca ? YS + (Math.abs(z) < 20 ? alt(x0, z) : 0) + 0.7 : Y + 0.7; for (const s of [0, 1]) linP.set([(s ? 1 : -1) * 0.9, y, z], (i * 2 + s) * 3); } linG.attributes.position.needsUpdate = true;
      malo = dentro && (falta(x0) > 0.4 || Math.abs(x0 + 88) < 7);
      nube.malla.visible = vivo; if (vivo) { const r = Math.floor(((x0 * -1 + LP / 2) / LP) * RX); if (!dentro && u < 60 && puesto >= 0) { for (let i = 0; i < nube.n; i++) nube.quitar(i); puesto = -1; }
        const hecho = tope(dentro ? RX - Math.floor(((x0 + LP / 2) / LP) * RX) : x0 > 0 ? 0 : RX, 0, RX); for (let q = 0; q < RX; q++) { const x = LP / 2 - ((q + 0.5) / RX) * LP; for (let j = 0; j < RZ; j++) { const i = q * RZ + j; if (q >= hecho) { nube.quitar(i); continue; } const z = zDe(j), h = Math.abs(z) < 20 ? alt(x, z) : 0, nuevo = Math.min(1, (hecho - q) / 8); nube.poner(i, x + xPl, YS + h * 2.2 + YN * llega(nuevo), z, colorAlt(h), 0.75 + 1.4 * (1 - nuevo)); } } puesto = r; nube.listo(); }
      tPant += dt; if (tPant > 0.06 || S.quieto) { tPant = 0; dibPantalla(x0, dentro); } luces.forEach((m, i) => { const on = vivo && (i === 0 ? malo : i === 2 ? !malo : false); m.material.color.set(m.userData.c).multiplyScalar(on ? 3 : 0.16); }); for (const c of Object.values(K.cables)) { c.activo = vivo; c.ritmo = c.id === 'c_encoder' ? 1.1 : 0.45; }
    }, estado: () => ({ angulo, malo }),
  };
  function llega(u) { return 1 - (1 - u) ** 3; }
}

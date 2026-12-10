// La escena 3D de «El cuarto» (simulador 9): el mismo cuarto de TI de «Enchúfalo» (enchufalo.js, sobre motor3d.js), ya
// conectado como se debe (dos circuitos de 220 V, A y B, con sus PDU), y lo que le falta al cuarto para pasar el fin de
// semana: el UPS en el piso junto al rack (entre el contacto A y la PDU A), su cable de señal al servidor, los dos
// minisplits en la pared, la rejilla del aire del edificio, el sensor de temperatura al frente del rack y el cable del
// puerto de la BMC al switch. Lo propio de esta escena:
//   - qué se ve según lo que eliges (sin UPS, UPS sin señal, el aire que hay) y de qué color va cada cable;
//   - el aire que sale de cada aparato que está prendido (puntitos azules; con movimiento reducido no se ven);
//   - las etiquetas vivas: la temperatura (como banda) en el sensor, la batería en el UPS, cada aparato y la BMC.
// No calcula nada: pinta lo que le pasa el panel (site/cuarto-panel.js) con escena.cuarto(). Las medidas del UPS son
// las del fabricante; el lugar de cada cosa en el cuarto y el tamaño de los minisplits son aproximados (su nota).
import { crearEquipo3D } from './motor3d.js';
import { construir as construirEnchufalo } from './enchufalo.js';

export function crear(contenedor, D, opciones) { return crearEquipo3D(contenedor, D, opciones, construir); }

const VERDE = 0x2e9e4f, AMBAR = 0xe0a020, ROJO = 0xd8342c, GRIS = 0x5a5f69, AZUL = 0x2f6fd6;

export function construir(K) {
  const { THREE, V3, MT, std, raiz, M, caja, copias, pieza, cordon, cables, piezas } = K;
  const cfg = construirEnchufalo(K);
  const I = cfg.interno, Q = M.cuarto, ZW = I.ZW;

  // ================================================================= el UPS: una torre en el piso, junto al rack
  const UP = Q.ups;
  const ups = pieza('ups', { sale: [0, 0, 1], dist: 160 });
  const ux = UP.x, uz = UP.z;
  caja(UP.ancho, UP.alto, UP.fondo, MT.negro, ux, UP.alto / 2, uz, ups);
  caja(UP.ancho - 16, UP.alto - 40, 3, MT.plastico, ux, UP.alto / 2 + 6, uz + UP.fondo / 2 + 1.5, ups);          // el frente
  caja(UP.ancho - 36, UP.alto * 0.5, 1, MT.rejillaNegra, ux, 40 + UP.alto * 0.25, uz + UP.fondo / 2 + 3.2, ups); // por donde entra el aire
  const pantallaUps = new THREE.Mesh(new THREE.BoxGeometry(UP.ancho * 0.55, 34, 1), new THREE.MeshBasicMaterial({ color: 0x4aa3ff }));
  pantallaUps.position.set(ux, UP.alto - 70, uz + UP.fondo / 2 + 3.2); ups.add(pantallaUps);
  const luzUps = new THREE.Mesh(new THREE.BoxGeometry(8, 8, 1), new THREE.MeshBasicMaterial({ color: 0x5ce08a }));
  luzUps.position.set(ux, UP.alto - 120, uz + UP.fondo / 2 + 3.2); ups.add(luzUps);
  const atrasUps = V3(ux, 120, uz - UP.fondo / 2);                       // donde entra y sale la corriente
  const usbUps = V3(ux + UP.ancho / 2 - 30, 220, uz - UP.fondo / 2);       // el puerto de la señal (USB o la tarjeta de red)

  // ================================================================= los minisplits (la unidad de adentro), arriba en la pared
  const MS = Q.minisplit;
  const minis = MS.x.map((x, i) => {
    const g = pieza(`minisplit_${i + 1}`, { sale: [0, 0, 1], dist: 120 });
    const z = ZW + MS.fondo / 2 + 10;
    caja(MS.ancho, MS.alto, MS.fondo, MT.blanco, x, MS.y, z, g);
    caja(MS.ancho - 60, 16, 6, MT.plasticoGris, x, MS.y - MS.alto / 2 + 20, z + MS.fondo / 2, g);              // la aleta por donde sopla
    const luz = new THREE.Mesh(new THREE.BoxGeometry(10, 6, 1), new THREE.MeshBasicMaterial({ color: 0x4aa3ff }));
    luz.position.set(x + MS.ancho / 2 - 50, MS.y - 4, z + MS.fondo / 2 + 1); g.add(luz);
    return { g, luz, boca: V3(x, MS.y - MS.alto / 2 + 14, z + MS.fondo / 2 + 4) };
  });

  // ================================================================= la rejilla del aire del edificio (el aire central)
  const RJ = Q.rejilla;
  const rejilla = pieza('rejilla', { sale: [0, 0, 1], dist: 60 });
  caja(RJ.ancho, RJ.alto, 10, MT.plasticoGris, RJ.x, RJ.y, ZW + 5, rejilla);
  copias(RJ.ancho - 20, 5, 4, MT.hueco, Array.from({ length: 5 }, (_, k) => [RJ.x, RJ.y - RJ.alto / 2 + 15 + k * ((RJ.alto - 30) / 4), ZW + 11]), rejilla);
  const bocaRejilla = V3(RJ.x, RJ.y - 10, ZW + 20);

  // ================================================================= el sensor de temperatura, al frente del rack (por donde entra el aire)
  const SE = Q.sensor;
  const sensor = pieza('sensor', { sale: [1, 0, 0], dist: 60 });
  const ps = V3(I.XF + 8, SE.y, I.zc + SE.dz);
  caja(10, 60, 40, MT.blanco, ps.x, ps.y, ps.z, sensor);
  const luzSensor = new THREE.Mesh(new THREE.BoxGeometry(1, 6, 6), new THREE.MeshBasicMaterial({ color: 0x5ce08a }));
  luzSensor.position.set(ps.x + 5.5, ps.y + 18, ps.z); sensor.add(luzSensor);

  // ================================================================= los cables nuevos
  const mat = {};
  const tubo = (id, puntos, r, color) => { mat[id] = std(color, 0.6, 0.05); cordon(id, puntos, r, mat[id], { clavija: [14, 10, 22] }); };
  const yP = 12, p0 = I.pdus[0], CA = I.CA;
  // el contacto A al UPS, y el UPS a la PDU A (en lugar del cable de la PDU A al contacto)
  tubo('ups_entrada', [V3(CA.x, CA.y, CA.z + 2), V3(CA.x, CA.y - 40, CA.z + 2), V3(CA.x, yP + 30, ZW + 40), V3(CA.x + 60, yP, ZW + 160), V3(ux - 80, yP, uz - UP.fondo / 2 - 120), atrasUps.clone().add(V3(0, -90, -40)), atrasUps.clone()], 5, 0x1b1b1f);
  tubo('ups_salida', [atrasUps.clone().add(V3(40, 0, 0)), atrasUps.clone().add(V3(40, -60, -60)), V3(ux + 60, yP, uz - UP.fondo / 2 - 160), V3(p0.x, yP + 4, p0.z + 60), V3(p0.x, yP + 6, p0.z), V3(p0.x, p0.y0 - 2, p0.z)], 5, 0x1b1b1f);
  // la señal: del UPS a un USB atrás del servidor
  const usbServidor = V3(I.X0 - 2, I.Y0 + 40, I.Z0 + 200);
  tubo('senal_ups', [usbUps.clone(), usbUps.clone().add(V3(0, 0, -60)), V3(ux, yP + 4, uz - UP.fondo / 2 - 200), V3(I.X0 - 140, yP + 4, usbServidor.z), V3(I.X0 - 60, usbServidor.y, usbServidor.z), usbServidor.clone()], 2.4, AZUL);
  // la BMC: su puerto de red atrás del servidor, por arriba del rack, al switch
  const bmcServidor = V3(I.X0 - 2, I.Y0 + 90, I.Z0 + 120);
  const ySw = I.yU(M.rack.switch_u) + M.rack.u / 2, pSw = V3(I.XF + 1, ySw, I.zc - 150);
  tubo('bmc_red', [bmcServidor.clone(), bmcServidor.clone().add(V3(-60, 0, 0)), V3(I.X0 - 80, I.alto + 40, bmcServidor.z), V3(I.XF - 40, I.alto + 40, pSw.z), V3(I.XF + 30, ySw + 30, pSw.z), pSw.clone()], 2.6, VERDE);

  // ================================================================= el aire: puntitos que salen de cada aparato prendido (una sola llamada de dibujo)
  const MAX = 150;
  const puntos = new THREE.InstancedMesh(new THREE.SphereGeometry(7, 6, 4), new THREE.MeshBasicMaterial({ color: 0x7cc4ff, transparent: true, opacity: 0.75, depthWrite: false }), MAX);
  puntos.count = 0; puntos.raycast = () => {}; puntos.frustumCulled = false; raiz.add(puntos);
  const m4 = new THREE.Matrix4();
  let soplan = [];                                     // [{ boca: V3, dir: V3 }]
  let t0 = 0, fase = 0;
  function moverAire(ahora) {
    const dt = t0 ? Math.min(0.1, (ahora - t0) / 1000) : 0; t0 = ahora; fase += dt;
    let n = 0;
    const POR = Math.floor(MAX / Math.max(1, soplan.length));
    for (const s of soplan) {
      for (let j = 0; j < POR && n < MAX; j++) {
        const u = ((j / POR) + fase * 0.35) % 1;          // cada puntito avanza y vuelve a salir (dibujo, no física)
        const abre = (((j * 37) % 11) - 5) / 5;           // se abre en abanico
        const p = s.boca.clone().addScaledVector(s.dir, u * 1100).add(V3(abre * u * 260, -u * u * 260, 0));
        m4.makeTranslation(p.x, p.y, p.z); puntos.setMatrixAt(n++, m4);
      }
    }
    puntos.count = n; puntos.instanceMatrix.needsUpdate = true;
  }
  const alGirarE = cfg.alGirar;

  // ================================================================= lo que pasa: lo manda el panel con cuarto()
  let ultimo = null, ctxE = null, apiE = null, vivasDe = null, marcar = null;
  const claseTemp = { bien: 'is-verde', fuera: 'is-ambar', peligro: 'is-rojo', nada: 'is-gris' };
  function aplicar(s) {
    ultimo = s;
    if (!apiE) return;
    // la corriente del cuarto: A y B a 220 V; con apagón, sin luz (los breakers siguen arriba)
    const f = s.fuentes;
    apiE.electrico({
      instalacion: 'ab220', sinRed: !s.luz, botados: {}, etiquetas: { a: '', b: '' },
      r: { circuitos: [{ id: 'a', vivo: s.luz, pct: 0, amp: 0 }, { id: 'b', vivo: s.luz, pct: 0, amp: 0 }], fuentes: [{ w: f[0] ? 1 : 0, luz: f[0] }, { w: f[1] ? 1 : 0, luz: f[1] }], prendido: s.prendido },
    });
    // el UPS: si no hay, la PDU A va directo a su contacto
    const conUps = s.ups !== 'no';
    ups.visible = conUps;
    cables.entrada_a.grupo.visible = !conUps;
    cables.ups_entrada.grupo.visible = conUps; cables.ups_salida.grupo.visible = conUps;
    cables.senal_ups.grupo.visible = s.ups === 'senal';
    mat.ups_entrada.color.setHex(s.luz ? VERDE : GRIS);
    mat.ups_salida.color.setHex(conUps && s.upsDa ? (s.luz ? VERDE : AMBAR) : GRIS);
    pantallaUps.material.color.setHex(!conUps ? 0x222428 : s.upsDa ? (s.luz ? 0x4aa3ff : 0xffb02e) : 0x222428);
    luzUps.material.color.setHex(!conUps ? 0x222428 : s.upsDa ? (s.luz ? 0x5ce08a : 0xffb02e) : 0xff3b30);
    // el aire: cada minisplit (prendido, apagado o descompuesto) y la rejilla del edificio
    const A = s.aparatos;
    minis.forEach((m, i) => {
      const a = A[`m${i + 1}`];
      m.g.visible = !!a;
      if (!a) return;
      m.luz.material.color.setHex(a.estado === 'sopla' ? 0x4aa3ff : a.estado === 'roto' ? 0xff3b30 : 0x222428);
    });
    soplan = [];
    minis.forEach((m, i) => { const a = A[`m${i + 1}`]; if (a && a.estado === 'sopla') soplan.push({ boca: m.boca.clone(), dir: V3(0.25, -0.5, 1).normalize() }); });
    if (A.edificio && A.edificio.estado === 'sopla') soplan.push({ boca: bocaRejilla.clone(), dir: V3(0.5, -0.35, 1).normalize() });
    if (!soplan.length) puntos.count = 0;
    // el sensor: verde, ámbar fuera de lo recomendado, rojo donde el chasis ya no promete
    luzSensor.material.color.setHex({ bien: 0x5ce08a, fuera: 0xffb02e, peligro: 0xff3b30, nada: 0x222428 }[s.temp.estado] || 0x5ce08a);
    sensor.visible = true;
    // la BMC: verde en su VLAN de gestión, ámbar en la red de la oficina, rojo con salida a internet
    mat.bmc_red.color.setHex({ vlan: VERDE, oficina: AMBAR, internet: ROJO }[s.bmc] || VERDE);
    // la luz del servidor: ámbar con throttling
    if (s.prendido && s.throttling) I.luzServidor.material.color.setHex(0xffb02e);
    // las etiquetas vivas
    const L = s.etiquetas, lista = [
      { p: ps.clone().add(V3(30, 420, 0)), texto: L.sensor, clase: claseTemp[s.temp.estado] || '' },
      { p: V3(I.XF + 20, I.Y0 + M.chasis.alto / 2, I.zc + M.rack.panel / 2 + 40), texto: L.servidor, clase: s.prendido ? (s.throttling ? 'is-ambar' : 'is-verde') : 'is-rojo' },
      { p: V3(I.xc, I.alto + 260, I.zc - M.rack.panel / 2), texto: L.bmc, clase: { vlan: 'is-verde', oficina: 'is-ambar', internet: 'is-rojo' }[s.bmc] },
    ];
    if (conUps) lista.push({ p: V3(ux, UP.alto * 0.6, uz + UP.fondo / 2 + 20), texto: L.ups, clase: s.upsDa ? (s.luz ? 'is-verde' : 'is-ambar') : 'is-gris' });
    minis.forEach((m, i) => { const a = A[`m${i + 1}`]; if (a) lista.push({ p: V3(MS.x[i], MS.y - MS.alto, ZW + 200), texto: L[`m${i + 1}`], clase: a.estado === 'sopla' ? 'is-verde' : a.estado === 'roto' ? 'is-rojo' : 'is-gris' }); });
    if (A.edificio) lista.push({ p: V3(RJ.x, RJ.y - RJ.alto * 1.5, ZW + 200), texto: L.edificio, clase: A.edificio.estado === 'sopla' ? 'is-verde' : 'is-gris' });
    vivasDe && vivasDe(lista);
    marcar && marcar();
  }

  // ---------------------------------------------------------------- las vistas (en mm)
  const vistas = {
    // el de «Enchúfalo», más alto (los minisplits y la rejilla) y más hacia el cuarto (el UPS)
    cuarto: { caja: [cfg.vistas.cuarto.caja[0].clone(), V3(cfg.vistas.cuarto.caja[1].x, Math.max(MS.y + MS.alto / 2, RJ.y + RJ.alto / 2) + 160, Math.max(cfg.vistas.cuarto.caja[1].z, uz + UP.fondo / 2 + 40))], dir: cfg.vistas.cuarto.dir },
    aire: { caja: [V3(MS.x[0] - MS.ancho / 2 - 100, 0, ZW), V3(I.XF + 60, MS.y + MS.alto, I.zc + M.rack.panel / 2 + 60)], dir: V3(0.1, 0.25, 1) },
    ups: { caja: [V3(I.XB - 80, 0, I.zc - M.rack.panel / 2 - 60), V3(ux + UP.ancho / 2 + 60, I.alto + 60, uz + UP.fondo / 2 + 40)], dir: V3(-0.6, 0.45, 1) },
    rack: cfg.vistas.rack,
  };
  return {
    ...cfg,
    vistas,
    vistaInicial: 'cuarto',
    armado: undefined,
    encuadre: [...cfg.encuadre, 'ups', 'minisplit_1', 'minisplit_2', 'rejilla'],
    alGirar: (ahora) => { alGirarE && alGirarE(ahora); moverAire(ahora); },
    api: (ctx) => {
      ctxE = ctx; marcar = ctx.marcarSucio; vivasDe = ctx.vivas;
      apiE = cfg.api(ctx);
      if (ultimo) aplicar(ultimo);
      return {
        cuarto: (s) => aplicar(s),
        // para las pruebas: qué se ve y de qué color
        estadoCuarto: () => ({
          ups: ups.visible, senal: cables.senal_ups.grupo.visible, entradaA: cables.entrada_a.grupo.visible,
          minis: minis.map((m) => m.g.visible), soplan: soplan.length, puntos: puntos.count,
          bmc: '#' + mat.bmc_red.color.getHexString(), sensor: '#' + luzSensor.material.color.getHexString(),
          servidor: '#' + I.luzServidor.material.color.getHexString(), piezas: Object.keys(piezas).length,
        }),
      };
    },
  };
}

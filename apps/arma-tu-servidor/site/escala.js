// La escena 3D de «La escala» (simulador 12): el cuarto del despacho de «El cuarto» (cuarto.js sobre enchufalo.js y
// motor3d.js), con dos visitas a la misma escala:
//   - un servidor HGX de 8 B200 en el piso del cuarto, abierto por arriba: las 8 GPUs SXM sobre su placa, unidas por
//     los chips NVSwitch. Cada GPU se pinta del color de la copia a la que pertenece (réplicas o tensor parallel); la
//     que falla, roja, y las de su copia, grises;
//   - un rack NVL72 junto al cuarto, con sus bandejas de cómputo y de NVLink y las tuberías del líquido atrás.
// Las medidas del HGX y del rack son las del fabricante (su nota); dónde quedan en el cuarto es aproximado. No calcula
// nada: pinta lo que le pasa el panel (site/visita.js) con escena.escala().
import { crearEquipo3D } from './motor3d.js';
import { construir as construirCuarto } from './cuarto.js';

export function crear(contenedor, D, opciones) { return crearEquipo3D(contenedor, D, opciones, construir); }

// el color de cada copia (hasta 8), la que falló y las que se caen con ella
const COPIAS = [0x2f6fd6, 0x2fb36d, 0xe0a020, 0x8a4fd0, 0x47b8e0, 0xd8608a, 0x6b8e23, 0xc07a4a];
const ROJO = 0xd93a3a, GRIS = 0x5a5f69;

function construir(K) {
  const { THREE, V3, MT, std, raiz, M, caja, copias, pieza, piezas } = K;
  const cfg = construirCuarto(K);
  const E = M.escala;

  // ================================================================= el HGX: un chasis de 10U en el piso, abierto por arriba
  const HG = E.hgx;
  const hgx = pieza('hgx', { sale: [0, 0, 1], dist: 200 });
  const hx = HG.x, hz = HG.z, P = 2;
  // el chasis: piso, lados, frente y atrás (sin tapa, para ver las GPUs)
  caja(HG.ancho, P, HG.fondo, MT.chapa, hx, P / 2, hz, hgx);
  for (const s of [-1, 1]) caja(P, HG.alto, HG.fondo, MT.chapa, hx + s * (HG.ancho / 2 - P / 2), HG.alto / 2, hz, hgx);
  caja(HG.ancho, HG.alto, P * 2, MT.chapa, hx, HG.alto / 2, hz - HG.fondo / 2, hgx);
  caja(HG.ancho, HG.alto, P * 2, MT.filtro, hx, HG.alto / 2, hz + HG.fondo / 2, hgx);
  // la bandeja de las GPUs (la mitad de atrás, arriba) y la de los CPUs (adelante, abajo): aproximado
  const yG = HG.alto * 0.55, zG0 = hz - HG.fondo / 2 + 60, zG1 = hz + 40;
  caja(HG.ancho - 10, 4, zG1 - zG0, MT.pcb, hx, yG, (zG0 + zG1) / 2, hgx);
  // las 8 GPUs SXM: 2 filas de 4, con su disipador de aletas (cada una con su material, para pintarla)
  const gx = (k) => hx - HG.ancho / 2 + 50 + (k % 4) * ((HG.ancho - 100) / 3);
  const gz = (k) => (k < 4 ? zG0 + (zG1 - zG0) * 0.25 : zG0 + (zG1 - zG0) * 0.78);
  const gpus = Array.from({ length: 8 }, (_, k) => {
    const mat = std(COPIAS[0], 0.45, 0.4);
    const m = new THREE.Mesh(new THREE.BoxGeometry(80, HG.alto * 0.32, 130), mat);
    m.position.set(gx(k), yG + HG.alto * 0.16 + 2, gz(k)); m.userData.solo = true;
    hgx.add(m);
    return m;
  });
  // las aletas: líneas oscuras sobre cada disipador (una sola llamada: copias)
  copias(2.4, 8, 126, MT.aluOsc, Array.from({ length: 8 * 6 }, (_, i) => [gx(Math.floor(i / 6)) - 32 + (i % 6) * 12.8, yG + HG.alto * 0.32 + 4, gz(Math.floor(i / 6))]), hgx);
  // los NVSwitch: entre las dos filas
  copias(46, 10, 46, MT.chip, [0, 1].map((i) => [hx + (i ? 70 : -70), yG + 7, (zG0 + zG1) / 2]), hgx);
  // las fuentes atrás (una fila) y los ventiladores al frente
  copias(HG.ancho / 6 - 6, HG.alto * 0.12, 20, MT.plasticoGris, Array.from({ length: 6 }, (_, i) => [hx - HG.ancho / 2 + (i + 0.5) * (HG.ancho / 6), HG.alto * 0.08, hz - HG.fondo / 2 - 8]), hgx);
  copias(HG.ancho / 5 - 8, HG.alto * 0.18, 4, MT.rejillaNegra, Array.from({ length: 10 }, (_, i) => [hx - HG.ancho / 2 + ((i % 5) + 0.5) * (HG.ancho / 5), HG.alto * (i < 5 ? 0.3 : 0.7), hz + HG.fondo / 2 + 3]), hgx);

  // ================================================================= el rack NVL72, junto al cuarto
  const NV = E.nvl72;
  const rack = pieza('nvl72', { sale: [0, 0, 1], dist: 200 });
  const rx = NV.x, rz = NV.z;
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) caja(30, NV.alto, 30, MT.chapa, rx + sx * (NV.ancho / 2 - 15), NV.alto / 2, rz + sz * (NV.fondo / 2 - 15), rack);
  caja(NV.ancho, 30, NV.fondo, MT.chapa, rx, NV.alto - 15, rz, rack);
  caja(NV.ancho, 30, NV.fondo, MT.chapa, rx, 15, rz, rack);
  // las bandejas, de abajo arriba según el orden del JSON (cómputo, NVLink, fuentes): cada una de 1U
  const U = NV.u, matCompu = std(0x2b2f37, 0.5, 0.4), matSw = std(0x3d5a8a, 0.5, 0.3), matPw = std(0x6b6f78, 0.6, 0.2);
  let y = 60;
  const filas = [];
  for (const [tipo, n] of NV.bandejas) for (let i = 0; i < n; i++) { filas.push([tipo, y]); y += U; }
  const porTipo = (t) => filas.filter((f) => f[0] === t).map(([, yy]) => [rx, yy + U / 2, rz + 10]);
  copias(NV.ancho - 70, U - 4, NV.fondo - 80, matCompu, porTipo('computo'), rack);
  copias(NV.ancho - 70, U - 4, NV.fondo - 80, matSw, porTipo('nvlink'), rack);
  copias(NV.ancho - 70, U - 4, NV.fondo - 80, matPw, porTipo('fuentes'), rack);
  // el frente de cada bandeja, perforado: el aire entra por ahí aunque el calor grande se lo lleve el líquido
  copias(NV.ancho - 84, U - 8, 1, MT.rejillaNegra, filas.map(([, yy]) => [rx, yy + U / 2, rz + 10 + (NV.fondo - 80) / 2 + 0.6]), rack);
  // las tuberías del líquido atrás: la fría (azul) y la caliente (roja)
  const tubo = (color, dx) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(18, 18, NV.alto - 120, 12), std(color, 0.4, 0.2)); m.position.set(rx + dx, NV.alto / 2, rz - NV.fondo / 2 + 30); rack.add(m); };
  tubo(0x2f6fd6, -NV.ancho / 4); tubo(0xd8342c, NV.ancho / 4);

  // ================================================================= lo que pasa: lo manda el panel con escala()
  let marcar = null, vivasDe = null, ultimo = null, apiC = null;
  function aplicar(s) {
    ultimo = s;
    if (apiC && apiC.cuarto && s.cuarto) apiC.cuarto(s.cuarto);
    // el radio de la falla: cada GPU del color de su copia; la que falló, roja; las de su copia, grises
    const F = s.falla || { grupo: Array(8).fill(0), caida: null, arranca: true };
    gpus.forEach((m, i) => {
      const g = F.grupo[i];
      const color = !F.arranca ? GRIS : F.caida === i ? ROJO : F.caida != null && F.grupo[F.caida] === g ? GRIS : COPIAS[g % COPIAS.length];
      m.material.color.setHex(color);
    });
    const L = s.etiquetas || {};
    const lista = [];
    if (L.hgx) lista.push({ p: V3(hx, HG.alto + 80, hz), texto: L.hgx, clase: s.parada === 'hgx' ? 'is-rojo' : '' });
    if (L.caida && F.caida != null) lista.push({ p: V3(gx(F.caida), HG.alto + 20, gz(F.caida)), texto: L.caida, clase: 'is-rojo' });
    if (L.nvl72) lista.push({ p: V3(rx, NV.alto + 80, rz), texto: L.nvl72, clase: s.parada === 'rack' ? 'is-ambar' : '' });
    vivasDe && vivasDe(lista);
    marcar && marcar();
  }

  // ---------------------------------------------------------------- las vistas (en mm)
  const vistas = {
    cuarto: { caja: [V3(Math.min(cfg.vistas.cuarto.caja[0].x, rx - NV.ancho / 2 - 80), 0, Math.min(cfg.vistas.cuarto.caja[0].z, rz - NV.fondo / 2)), V3(cfg.vistas.cuarto.caja[1].x, Math.max(cfg.vistas.cuarto.caja[1].y, NV.alto + 120), Math.max(cfg.vistas.cuarto.caja[1].z, hz + HG.fondo / 2 + 60))], dir: V3(0.12, 0.38, 1) },
    hgx: { caja: [V3(hx - HG.ancho / 2 - 40, 0, hz - HG.fondo / 2 - 40), V3(hx + HG.ancho / 2 + 40, HG.alto + 60, hz + HG.fondo / 2 + 40)], dir: V3(0.15, 1.6, 0.6) },
    nvl72: { caja: [V3(rx - NV.ancho / 2 - 60, 0, rz - NV.fondo / 2 - 60), V3(rx + NV.ancho / 2 + 60, NV.alto + 120, rz + NV.fondo / 2 + 60)], dir: V3(0.55, 0.25, 1) },
    rack: cfg.vistas.rack,
  };
  return {
    ...cfg,
    vistas,
    vistaInicial: 'cuarto',
    armado: undefined,
    encuadre: [...cfg.encuadre, 'hgx', 'nvl72'],
    api: (ctx) => {
      marcar = ctx.marcarSucio;
      // las etiquetas: primero las del cuarto (que el cuarto pone), luego las nuestras encima
      vivasDe = ctx.vivas;
      apiC = cfg.api({ ...ctx, vivas: () => {} });
      if (ultimo) aplicar(ultimo);
      return {
        ...Object.fromEntries(Object.entries(apiC).filter(([k]) => k !== 'cuarto')),
        escala: (s) => aplicar(s),
        // para las pruebas: el color de cada GPU del HGX
        estadoEscala: () => ({ gpus: gpus.map((m) => '#' + m.material.color.getHexString()), hgx: hgx.visible, nvl72: rack.visible, piezas: Object.keys(piezas).length }),
      };
    },
  };
}

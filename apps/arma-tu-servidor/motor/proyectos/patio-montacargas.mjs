// «Cuatro cámaras, un patio en 3D»: la cámara pinhole, el piso, el error de cada vista, la suma de vistas, el reloj y el
// frenado. Puro, sin DOM: lo usan el build, la página y la escena. En metros y segundos; x: largo del patio, y: arriba,
// z: ancho. El montacargas avanza por z = 0 hacia +x; la persona cruza por x = CRUCE de z negativa a z = 0. Las mismas
// cuentas, en Python, están en kit/geometria.py.
const RAD = Math.PI / 180;
export const PATIO = { largo: 24, ancho: 16, cruce: 2.6, postes: [[-12.6, -8.6], [12.6, 8.6], [12.6, -8.6], [-12.6, 8.6]],
  // lo que tapa: dos contenedores apilados junto al cruce y uno suelto del otro lado
  tapan: [{ x0: -5.43, x1: 0.63, z0: -6.2, z1: -3.76, h: 5.18 }, { x0: 4.6, x1: 10.66, z0: 5.2, z1: 7.64, h: 2.59 }] };
const punto = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

// una cámara en la punta del poste i, a h metros: mira al centro, y el borde de arriba de la foto queda 6° por encima de la
// esquina más lejana, para que una persona parada ahí quepa completa
export function camara(i, h, { f, ancho, alto }) {
  const [x, z] = PATIO.postes[i], l = Math.hypot(x, z), dx = -x / l, dz = -z / l, medioV = Math.atan(alto / 2 / f);
  const t = Math.atan(h / Math.hypot(24.6, 16.6)) + medioV - 6 * RAD, c = Math.cos(t), s = Math.sin(t);
  return { i, p: [x, h, z], inclina: t, f, ancho, alto, frente: [dx * c, -s, dz * c], derecha: [-dz, 0, dx], abajo: [-dx * s, -c, -dz * s] };
}
export function pixel(c, P) {
  const d = [P[0] - c.p[0], P[1] - c.p[1], P[2] - c.p[2]], w = punto(d, c.frente);
  return w < 0.1 ? null : [c.ancho / 2 + (c.f * punto(d, c.derecha)) / w, c.alto / 2 + (c.f * punto(d, c.abajo)) / w];
}
// ¿el rayo de la cámara a ese punto choca antes con un contenedor?
function tapado(c, P) {
  return PATIO.tapan.some((b) => {
    let a = 0, e = 1;
    for (const [k, lo, hi] of [[0, b.x0, b.x1], [1, 0, b.h], [2, b.z0, b.z1]]) {
      const o = c.p[k], d = P[k] - o; if (Math.abs(d) < 1e-9) { if (o < lo || o > hi) return false; continue; }
      const u = (lo - o) / d, v = (hi - o) / d; a = Math.max(a, Math.min(u, v)); e = Math.min(e, Math.max(u, v)); if (a > e) return false;
    }
    return a < 0.9999;
  });
}
export const ve = (c, x, z) => { const q = pixel(c, [x, 0, z]); return !!q && q[0] > 0 && q[0] < c.ancho && q[1] > 0 && q[1] < c.alto && !tapado(c, [x, 0.05, z]); };
// cuánto se mueve el pixel si el pie se mueve un poquito en el piso: al revés, cuánto piso vale un pixel de error
function errorPiso(c, x, z, px, modelo) {
  const e = 0.01, a = pixel(c, [x, 0, z]), b = pixel(c, [x + e, 0, z]), d = pixel(c, [x, 0, z + e]);
  const ux = (b[0] - a[0]) / e, vx = (b[1] - a[1]) / e, uz = (d[0] - a[0]) / e, vz = (d[1] - a[1]) / e;
  const m = invierte([ux * ux + vx * vx, ux * uz + vx * vz, uz * uz + vz * vz]), k = px * px, r = modelo * modelo;
  return [m[0] * k + r, m[1] * k, m[2] * k + r];
}
const invierte = ([a, b, d]) => { const k = a * d - b * b; return [d / k, -b / k, a / k]; };   // [xx, xz, zz]
const elipse = ([a, b, d]) => { const m = (a + d) / 2, r = Math.hypot((a - d) / 2, b); return { a: Math.sqrt(m + r), b: Math.sqrt(Math.max(1e-9, m - r)), giro: 0.5 * Math.atan2(2 * b, a - d) }; };
const junta = (cov) => invierte(cov.map(invierte).reduce((s, m) => [s[0] + m[0], s[1] + m[1], s[2] + m[2]], [0, 0, 0]));
// Kalman de una dimensión ya asentado: qué tan bien se conocen la posición y la velocidad de lado
function asentado(r, q, dt) {
  let a = r, b = 0, c = 1;
  for (let i = 0; i < 300; i++) { const p = a + 2 * dt * b + dt * dt * c + (q * dt ** 3) / 3, s = b + dt * c + (q * dt * dt) / 2, v = c + q * dt, k = p / (p + r), l = s / (p + r); a = p * (1 - k); b = s * (1 - k); c = v - l * s; }
  return [a, b, c];
}

export function calcular(e, { N, T, f }) {
  const opt = { f: (N.f_lente * 1000) / N.pixel, ancho: N.ancho_px, alto: N.alto_px }, v = e.velocidad / 3.6, dt = 1 / N.cuadros, desfase = e.desfase / 1000;
  const cams = [0, 1, 2, 3].map((i) => camara(i, e.altura, opt)), on = cams.slice(0, e.camaras), xc = PATIO.cruce;
  // 1 · cuánto patio ven dos cámaras o más
  let n = 0, dos = 0;
  for (let x = -11.75; x < 12; x += 0.5) for (let z = -7.75; z < 8; z += 0.5) {
    if (PATIO.tapan.some((b) => x > b.x0 && x < b.x1 && z > b.z0 && z < b.z1)) continue;
    n++; if (on.filter((c) => ve(c, x, z)).length > 1) dos++;
  }
  const cobertura = (100 * dos) / n;
  // 2 · el peor error en las dos rutas, y desde dónde se sigue a cada quien sin perderlo hasta el cruce
  const vistas = (x, z) => on.filter((c) => ve(c, x, z)).map((c) => errorPiso(c, x, z, e.ruido, N.sigma_modelo));
  let peor = 0, ciego = 0, solo = 0; const seguido = { carril: 0, paso: 0 };
  const ruta = (donde, largo, paso) => { let sigue = true; for (let s = 0; s <= largo + 1e-9; s += paso) { const [x, z] = donde(s), k = vistas(x, z); if (!k.length) { ciego += paso; sigue = false; continue; } if (k.length < 2) solo += paso; if (sigue) seguido[donde.id] = s; peor = Math.max(peor, elipse(junta(k)).a); } };
  const carril = Object.assign((s) => [xc - s, 0], { id: 'carril' }), cruza = Object.assign((s) => [xc, -s], { id: 'paso' });
  ruta(carril, 14, 0.5); ruta(cruza, 7.5, 0.5);
  const enCruce = on.filter((c) => ve(c, xc, 0)), cov = enCruce.map((c) => errorPiso(c, xc, 0, e.ruido, N.sigma_modelo)), una = cov.length ? junta(cov) : null;
  const error = 2 * peor;
  // 3 · el reloj: lo que avanza el montacargas entre dos fotos que dicen ser del mismo instante, contra la compuerta
  // los relojes de las cámaras pares van atrasados y los de las impares adelantados: solo estorban donde se cruzan dos vistas
  const separa = e.camaras > 1 ? v * desfase : 0, cruzadas = [];
  for (let d = 0; d <= 14; d += 0.5) {
    const q = on.filter((c) => ve(c, xc - d, 0)); if (!q.some((c) => c.i % 2) || !q.some((c) => c.i % 2 === 0)) continue;
    const m = q.map((c) => errorPiso(c, xc - d, 0, e.ruido, N.sigma_modelo)); cruzadas.push(asentado(junta(m)[0], N.q_largo, dt)[0] + Math.min(...m.map((r) => r[0])));
  }
  const suma = cruzadas.length ? Math.min(...cruzadas) : 0, compuerta = Math.sqrt(N.chi2 * suma), nace = Math.sqrt(N.nace * suma), doble = cruzadas.length > 0 && separa > nace;
  // 4 · frenar: el conductor reacciona y luego el freno trabaja
  const frena = v * N.reaccion + (v * v) / (2 * N.desacelera);
  // 5 · qué sobra: los metros que hay cuando se prende el aviso, menos la cadena, el frenado y el error. El tiempo se cuenta
  // hasta que la punta de las horquillas llega al paso, y no puede ser más que lo que las cámaras llevan viendo a los dos
  const punta = N.largo_montacargas / 2 + N.medio_paso, confirma = (N.confirma - 1) * dt, tCarril = (seguido.carril - punta) / v - confirma, tPaso = seguido.paso / N.caminar - punta / v - confirma;
  const tAviso = una && seguido.carril > 0 && seguido.paso > 0 ? Math.max(0, Math.min(e.aviso, tCarril, tPaso)) : 0, dAviso = v * tAviso;
  const sobra = tAviso > 0 ? dAviso - v * N.latencia - frena - error - separa : -frena;
  // 6 · la burbuja: cuanto más lejos en el tiempo se predice, más ancho hay que avisar
  const Pz = una ? asentado(una[2], N.q_lado, dt) : [0.25, 0, 0.25], th = Math.min(e.aviso + punta / v, PATIO.largo / (v + N.caminar));
  const duda = Math.sqrt(2 * (Pz[0] + 2 * th * Pz[1] + th * th * Pz[2] + (N.q_lado * th ** 3) / 3)), burbuja = N.radio + 2 * duda, aire = N.pasillo - burbuja;

  // ¿lo que limita el aviso es lo que ven las cámaras, o lo que se pidió?
  const corto = tAviso < e.aviso - 0.05;

  const L = {
    cobertura: { v: `${f.num(cobertura)} %`, clase: cobertura >= 85 ? 'verde' : cobertura >= 60 ? 'ambar' : 'rojo' },
    error: ciego > 0 ? { v: T.ciego, clase: 'rojo', nota: T.nota_ciego.replace('{n}', f.num(ciego, 1)) } : { v: `${f.num(error * 100)} cm`, clase: error <= 0.4 ? 'verde' : error <= 0.6 ? 'ambar' : 'rojo' },
    reloj: { v: `${f.num(separa * 100)} cm`, clase: doble ? 'rojo' : suma && separa > compuerta ? 'ambar' : 'verde', nota: doble ? T.nota_doble : suma ? T.nota_compuerta.replace('{a}', f.num(compuerta * 100)).replace('{b}', f.num(nace * 100)) : T.nota_unreloj },
    frenado: { v: `${f.num(frena, 1)} m`, clase: '' },
    sobra: { v: tAviso > 0 ? `${f.num(sobra, 1)} m` : T.sin_aviso, clase: sobra >= 1 ? 'verde' : sobra >= 0 ? 'ambar' : 'rojo', nota: tAviso > 0 ? (corto ? T.nota_corto.replace('{a}', f.num(e.aviso, 1)) : T.nota_sobra).replace('{t}', f.num(tAviso, 1)).replace('{d}', f.num(dAviso, 1)) : T.nota_sinaviso },
    burbuja: !una ? { v: T.ciego, clase: 'rojo', nota: T.nota_sincruce } : { v: `${f.num(burbuja, 1)} m`, clase: aire >= duda ? 'verde' : aire >= duda / 2 ? 'ambar' : 'rojo', nota: (aire >= duda / 2 ? T.nota_aire : T.nota_falsas).replace('{n}', f.num(Math.max(0, aire), 1)) },
  };
  const frase = tAviso <= 0 ? T.f_ciego : doble ? T.f_doble : sobra < 0 ? (corto ? T.f_tarde : T.f_tarde_corto) : aire < duda / 2 ? T.f_falsas : error > 0.6 || ciego > 0 ? T.f_error : cobertura < 60 ? T.f_una.replace('{n}', f.num(solo, 1)) : sobra < 1 ? T.f_justo : T.f_bien;
  const r3 = (x) => Math.round(x * 1000) / 1000;
  return { lecturas: L, frase, escena: {
    camaras: e.camaras, altura: e.altura, inclina: r3(cams[0].inclina), v: r3(v), caminar: N.caminar, desfase, ruido: e.ruido, aviso: e.aviso,
    ven: cams.map((c, i) => i < e.camaras && ve(c, xc, 0)),
    fantasmas: cams.map((c, i) => ({ dx: i < e.camaras ? r3((i % 2 ? 0.5 : -0.5) * separa) : 0, ...(i < e.camaras && ve(c, xc, 0) ? Object.fromEntries(Object.entries(elipse(errorPiso(c, xc, 0, e.ruido, N.sigma_modelo))).map(([k, q]) => [k, r3(q)])) : { a: 0, b: 0, giro: 0 }) })),
    fusion: una ? Object.fromEntries(Object.entries(elipse(una)).map(([k, q]) => [k, r3(q)])) : null,
    error: r3(error), ciego, separa: r3(separa), compuerta: r3(compuerta), nace: r3(nace), doble, frena: r3(frena), tAviso: r3(tAviso), dAviso: r3(dAviso), sobra: r3(sobra), avisa: tAviso > 0, hay: !!una, burbuja: r3(burbuja), falsas: aire < duda / 2, cobertura: r3(cobertura), solo,
  } };
}

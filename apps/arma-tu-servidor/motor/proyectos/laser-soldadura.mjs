// Las cuentas de «El láser que mide soldaduras». Son las mismas de kit/geometria.py y kit/disparo.py. Puro, sin DOM.
// e: { angulo °, campo mm, exposicion µs, velocidad mm/s, paso mm, disparo 'encoder' | 'reloj' }
const rad = (g) => (g * Math.PI) / 180, pon = (t, o) => (t || '').replace(/\{([a-z0-9_]+)\}/g, (m, k) => (k in o ? o[k] : m));
export const PORO = { ancho: 1.2, hondo: 0.8 }, PIDE_RANGO = 10;      // mm: el poro más grande que el nivel C acepta, y la altura que hay que ver

export function calcular(e, { N, T, f }) {
  const a = rad(e.angulo), sen = Math.sin(a), px = e.campo / N.columnas;                    // mm de pieza por píxel
  const M = (N.columnas * N.pixel) / 1000 / e.campo, dist = N.focal * (1 + 1 / M);          // aumento y distancia de la lente a la línea
  const filaMm = px / sen, rango = filaMm * N.filas, cuna = (Math.atan(M / Math.tan(a)) * 180) / Math.PI;

  // la luz: qué parte del pozo llena el acero gris (refleja 0.3) y el brillante (0.8)
  const gris = (N.senal / 100) * (e.exposicion / N.exposicion), brillante = (gris * 0.8) / 0.3, barrido = (e.velocidad * e.exposicion) / 1e6;
  const senU = N.focal / N.numero_f / 2 / dist, moteado = N.onda / 1e6 / (2 * Math.PI * senU * sen);
  const sub = gris > 1 ? 0.3 : 0.1 * Math.max(1, 0.2 / gris), ruido = Math.hypot(moteado, sub * filaMm);

  // la sombra: a qué parte del fondo del poro no llega la vista de la cámara
  const sombra = Math.min(1, (PORO.hondo * Math.tan(a)) / PORO.ancho);

  // los perfiles: el encoder pide uno cada `paso`; el reloj, los que tocarían a la velocidad de diseño
  const max = 1e6 / Math.max(N.lee_fijo + N.lee_fila * N.filas, e.exposicion + 20), conReloj = e.disparo === 'reloj';
  const pide = (conReloj ? N.velocidad : e.velocidad) / e.paso, cada = Math.ceil(pide / max - 1e-9), hace = pide / cada;   // si no alcanza, contesta uno de cada `cada`
  const largo = (N.largo * hace * e.paso) / e.velocidad, estira = largo / N.largo, malLargo = Math.abs(largo - N.largo) > 2;

  // la línea láser también tiene un largo: hacia sus puntas pierde fuerza, y más allá no hay nada que ver
  const linea = e.campo > N.linea_l ? 'rojo' : e.campo > 0.8 * N.linea_l ? 'ambar' : 'verde', peor = (x, y) => (x === 'rojo' || y === 'rojo' ? 'rojo' : x === 'ambar' || y === 'ambar' ? 'ambar' : 'verde');

  const c = {
    ruido: ruido <= 0.05 ? 'verde' : ruido <= 0.1 ? 'ambar' : 'rojo',
    rango: rango >= 12 ? 'verde' : rango >= PIDE_RANGO ? 'ambar' : 'rojo',
    sombra: sombra <= 0.5 ? 'verde' : sombra <= 0.75 ? 'ambar' : 'rojo',
    perfiles: pide > max || e.paso > 0.4 ? 'rojo' : pide > 0.9 * max || e.paso > PORO.ancho / 5 + 1e-9 ? 'ambar' : 'verde',
    luz: peor(linea, gris > 0.8 || gris < 0.09 || barrido > e.paso ? 'rojo' : brillante > 1.2 || gris < 0.17 || barrido > e.paso / 2 ? 'ambar' : 'verde'),
    largo: malLargo ? 'rojo' : 'verde',
  };
  const um = (x, d = 0) => f.num(x * 1000, d), pct = (x) => f.num(x * 100);
  const lecturas = {
    ruido: { v: `±${um(ruido)} µm`, clase: c.ruido, nota: pon(T.n_ruido, { fila: um(filaMm), moteado: um(moteado) }) },
    rango: { v: `${f.num(rango, 1)} mm`, clase: c.rango, nota: pon(Math.abs(cuna - N.cuna) > 2 ? T.n_rango_cuna : T.n_rango, { cuna: f.num(cuna, 1), dist: f.num(dist) }) },
    sombra: { v: `${pct(sombra)} %`, clase: c.sombra, nota: T.n_sombra },
    perfiles: { v: `${f.num(pide)} / ${f.num(max)}`, clase: c.perfiles, nota: pon(pide > max ? T.n_perfiles_falta : T.n_perfiles, { hace: f.num(hace), n: f.num(Math.floor(PORO.ancho / e.paso + 1e-9)) }) },
    luz: { v: `${pct(gris)} %`, clase: c.luz, nota: pon(linea === 'verde' ? T.n_luz : T.n_luz_linea, { brillante: pct(brillante), barrido: um(barrido), linea: f.num(N.linea_l) }) },
    largo: { v: `${f.num(largo, 1)} mm`, clase: c.largo, nota: pon(malLargo ? T.n_largo_mal : T.n_largo, { real: f.num(N.largo) }) },
  };
  const orden = ['largo', 'luz', 'rango', 'sombra', 'ruido', 'perfiles'], mala = orden.find((k) => c[k] === 'rojo'), justa = orden.find((k) => c[k] === 'ambar');
  const clave = mala === 'largo' ? (conReloj && pide <= max ? 'largo_reloj' : 'largo_perdidos') : mala === 'perfiles' ? (pide > max ? 'perfiles_falta' : 'perfiles') : mala === 'luz' ? (linea === 'rojo' ? 'linea' : gris < 0.09 ? 'luz_poca' : gris > 0.8 ? 'luz_mucha' : 'luz_barrido') : mala;
  const frase = pon(mala ? T[`f_${clave}`] : justa ? T[`f_justo_${justa === 'luz' && linea === 'ambar' ? 'linea' : justa}`] : T.f_bien, { largo: f.num(largo), real: f.num(N.largo), rango: f.num(rango, 1), sombra: pct(sombra), ruido: um(ruido), hace: f.num(hace), max: f.num(max), linea: f.num(N.linea_l) });
  return { lecturas, frase, escena: {
    angulo: e.angulo, campo: e.campo, distancia: dist, cuna, rango, ruido, filaMm,                        // la geometría (° y mm)
    velocidad: e.velocidad, paso: e.paso, disparo: e.disparo, pide, max, hace, estira, largo,             // el ritmo
    exposicion: e.exposicion, gris, brillante, barrido, sombra, estado: mala ? 'rojo' : justa ? 'ambar' : 'verde', mala: mala || '', justa: mala ? '' : justa || '',
  } };
}

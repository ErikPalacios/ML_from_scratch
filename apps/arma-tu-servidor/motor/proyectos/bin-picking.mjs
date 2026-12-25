// «El robot que saca piezas del cajón»: las cuentas de «Juega con los números». Puro, sin DOM.
// Las dos tablas son lo que midió el simulador del kit (salida/barrido_holgura.txt y barrido_brillo.txt): cuántas
// piezas se pueden agarrar en una foto no sale de una fórmula. El error y el campo de visión sí son geometría.
const EN_CAJA = [5, 15, 30, 60, 90], POSES = [4.8, 13.9, 24.9, 33.5, 33.9], HOLGURA = [1, 3, 6, 9, 13];
// el renglón de 90 sale 3.3, 3.2, 3.4 con 1, 3 y 6 mm: es puro azar de la pila, así que aquí va parejo
const AGARRES = [[4.2, 4.1, 3.9, 3.8, 3.8], [9.6, 9.2, 8.2, 7.6, 7.1], [10.3, 9.4, 8.2, 6.9, 5.9], [6.1, 5.8, 5.2, 4.1, 3.3], [3.3, 3.3, 3.3, 3.1, 2.5]];
const BRILLO = [0, 20, 40, 60, 80, 100], POSES_B = [34.5, 33.5, 34, 32.2, 29.8, 21.5], LADO_B = [0.12, 0.19, 0.21, 0.21, 0.27, 0.7], BASE_B = 34;

const tope = (x, a, b) => Math.max(a, Math.min(b, x)), rad = Math.PI / 180;
function interp(xs, ys, x) {
  const v = tope(x, xs[0], xs[xs.length - 1]); let i = 1; while (i < xs.length - 1 && v > xs[i]) i++;
  return ys[i - 1] + ((ys[i] - ys[i - 1]) * (v - xs[i - 1])) / (xs[i] - xs[i - 1]);
}
const pon = (s, o) => s.replace(/\{(\w+)\}/g, (_, k) => o[k]);

export function calcular(e, { N, T, f }) {
  const { altura, cal_mm, cal_gr, brillo, piezas, holgura } = e;
  // ---------------- lo que ve la cámara: a la altura del lomo de la pila
  const lomo = 12 + piezas * 1.1, z = altura - lomo;                           // mm, del lente a las piezas de arriba
  const ancho = 2 * z * Math.tan((N.fov_h / 2) * rad), alto = 2 * z * Math.tan((N.fov_v / 2) * rad);
  const vista = Math.min(1, ancho / N.caja_largo) * Math.min(1, alto / N.caja_ancho), pixel = N.detalle * z;
  // ---------------- el codo del brazo pasa por debajo de la cámara
  const aire = N.caja_piso + altura - N.camara_medio - N.codo_alto, choca = aire < 40;
  // ---------------- el error de lado: la calibración se suma derecho (siempre jala para el mismo lado); lo demás baila
  const palanca = z * cal_gr * rad, baila = Math.hypot(interp(BRILLO, LADO_B, brillo) * (z / 1290) ** 2, N.repite), error = cal_mm + palanca + baila;
  // ---------------- cuántas piezas se dejan agarrar en esta foto
  const poses = interp(EN_CAJA, POSES, piezas) * (interp(BRILLO, POSES_B, brillo) / BASE_B) * vista;
  const fila = AGARRES.map((r) => interp(HOLGURA, r, holgura)), agarres = interp(EN_CAJA, fila, piezas) * (interp(BRILLO, POSES_B, brillo) / BASE_B) * vista * vista;
  // ---------------- y de cada diez intentos, cuántos salen
  // el error apunta a un lado fijo y la pieza está girada como sea: solo cuenta la parte que cae sobre el cierre
  const dedo = error < holgura ? 1 : (2 / Math.PI) * Math.asin(holgura / error);
  // la curva pasa cerca de salida/barrido_calibracion.txt: 67 % con 1 mm y 0.15°, 16 % con 1 mm y 0.3°
  const vecina = (1 / (1 + (Math.max(0, error - 1.8) / 3.2) ** 1.2)) ** tope(piezas / 45, 0.25, 1);
  const acierto = choca ? 0 : dedo * vecina;
  // ---------------- el reloj
  // si en promedio hay n agarres por foto, no hay ninguno en exp(−n) de las fotos; t_ciclo ya trae las del ejemplo (5.2)
  const revuelve = Math.max(0, Math.exp(-agarres) - Math.exp(-5.2)), avanza = acierto > 0.05;
  const ciclo = avanza ? (N.t_ciclo + revuelve * N.t_revolver) / acierto : 0, hora = avanza ? 3600 / ciclo : 0;

  const falla = choca ? 'codo' : dedo < 0.97 ? 'dedo' : vecina < 0.8 ? 'vecina' : agarres < 2.8 ? 'atorada' : brillo > 85 ? 'brillo' : error > 0.6 * holgura ? 'justo' : 'bien';
  const d = { error: f.num(error, 1), holgura: f.num(holgura, 0), palanca: f.num(palanca, 1), aire: f.num(Math.max(0, aire), 0), agarres: f.num(agarres, 0), acierto: f.num(100 * acierto, 0), hora: f.num(hora, 0), poses: f.num(poses, 0), abre: f.num(2 * (N.r_cuerpo + holgura), 0) };
  return {
    lecturas: {
      vista: { v: `${f.num(100 * vista, 0)} %`, clase: vista > 0.99 ? 'verde' : vista > 0.9 ? 'ambar' : 'rojo', nota: pon(T.n_vista, { px: f.num(pixel, 2) }) },
      codo: { v: choca ? T.choca : `${f.num(aire, 0)} mm`, clase: choca ? 'rojo' : aire < 150 ? 'ambar' : 'verde', nota: T.n_codo },
      error: { v: `${f.num(error, 1)} mm`, clase: error < 0.6 * holgura ? 'verde' : error < holgura ? 'ambar' : 'rojo', nota: pon(T.n_error, d) },
      agarres: { v: f.num(agarres, 0), clase: agarres >= 3.5 ? 'verde' : agarres >= 1.5 ? 'ambar' : 'rojo', nota: pon(T.n_agarres, d) },
      acierto: { v: `${f.num(100 * acierto, 0)} %`, clase: acierto > 0.95 ? 'verde' : acierto > 0.8 ? 'ambar' : 'rojo', nota: T.n_acierto },
      ciclo: { v: avanza ? `${f.num(ciclo, 1)} s` : T.parado, clase: !avanza || ciclo > 12 ? 'rojo' : ciclo > 8.5 ? 'ambar' : 'verde', nota: avanza ? pon(T.n_ciclo, d) : T.n_parado },
    },
    frase: pon(T[`f_${falla}`], d),
    escena: { altura, cal_mm, cal_gr, brillo: brillo / 100, piezas, holgura, apertura: 2 * (N.r_cuerpo + holgura), ancho, alto, vista, aire, choca, error, palanca, poses: Math.round(poses), agarres: Math.round(agarres), acierto, ciclo, hora, falla },
  };
}

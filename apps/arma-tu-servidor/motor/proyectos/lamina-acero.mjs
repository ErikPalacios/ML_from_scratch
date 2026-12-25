// «Lámina de acero, línea por línea»: las cuentas de «Juega con los números». Puro, sin DOM.
// e = { velocidad (m/min), ancho (mm), pixeles, luz ('claro' | 'oscuro' | 'ambas'), encoder (% de más), modelo ('compacto' | 'banco'), gpus }
// N = los números de hechos.json. Todo sale de aquí: la tarjeta, la tabla de casos y lo que hace la escena.
const tope = (x, a, b) => Math.max(a, Math.min(b, x));

// Cuántos electrones junta un píxel en una exposición (lux → vatios por m² → fotones → electrones).
export function electrones({ lux, q, exposicion_us, pixel_um, campo_mm }, N) {
  const m = N.sensor_ancho / campo_mm;                                        // el aumento: qué tan chica se ve la lámina en el sensor
  const luxSensor = (lux * q * N.lente_transmision) / (4 * N.lente_f ** 2 * (1 + m) ** 2);
  const vatios = (luxSensor / N.lumen_por_watt) * (pixel_um * 1e-6) ** 2, fotones = (vatios * exposicion_us * 1e-6) / N.energia_foton;
  return fotones * N.qe_media;
}

export function calcular(e, { N, T, f }) {
  const px = Number(e.pixeles), v = e.velocidad / 60, campo = e.ancho + N.margen_ancho, pixel = campo / px;       // m/s, mm, mm
  // ---- las líneas: una por cada paso de un píxel, y el doble si las dos luces se turnan
  const campos = e.luz === 'ambas' ? 2 : 1, estira = 1 + e.encoder / 100, pide = ((v * 1000) / pixel) * campos * estira;       // disparos por segundo
  const topeCam = Math.min(N.camara_lineas, (N.camara_lineas * N.pixeles) / px), topeLuz = campos === 2 ? Math.min(N.luz_destello * 2, 1e6 / (N.pulso_min + N.tiempo_muerto)) : Infinity, limite = Math.min(topeCam, topeLuz);
  const hace = Math.min(pide, limite), pierde = 1 - hace / pide;
  // ---- la luz: lo que cabe entre un disparo y el siguiente
  const exposicion = Math.max(1, 1e6 / hace - N.tiempo_muerto), um = (N.sensor_ancho * 1000) / px;
  const q = e.luz === 'claro' ? N.q_claro : N.q_oscuro;                                                           // manda el campo más débil
  const llega = electrones({ lux: N.lux, q, exposicion_us: exposicion, pixel_um: um, campo_mm: campo }, N) / N.pozo;
  const senal = Math.min(llega, N.senal_objetivo / 100), e_ = senal * N.pozo;                                    // si sobra, el control baja la corriente
  // un defecto tenue, por píxel: en campo claro cambia un poco un fondo lleno; en campo oscuro suma un poco sobre un fondo casi negro
  const tenue = N.tenue * e_, sr = tenue / Math.sqrt((e.luz === 'claro' ? e_ : tenue + N.fondo_oscuro * e_) + N.ruido ** 2);
  // ---- la forma: si el encoder da pulsos de más la imagen se estira; si se pierden líneas, se encoge
  const forma = estira * (1 - pierde), avance = 1 / forma, marca = N.rodillo_marca * Math.PI * forma, desvio = Math.abs(forma - 1) * 100;
  // ---- los datos y las GPU
  const bytes = hace * px, gbps = (bytes * 8) / 1e9, columnas = Math.ceil(e.ancho / (N.tile * pixel)), filas = (hace / campos) / N.tile, tiles = columnas * filas;
  const porGpu = e.modelo === 'banco' ? N.tiles_banco : N.tiles_compacto, carga = tiles / (e.gpus * porGpu), atraso = Math.max(0, 1 - 1 / carga) * 60;
  const defecto = N.defecto_min / pixel;
  const L = {
    pixel: { v: `${f.num(pixel, 3)} mm`, clase: defecto >= 2.995 ? 'verde' : defecto >= 2 ? 'ambar' : 'rojo', nota: T.n_pixel.replace('{n}', f.num(defecto, 1)) },
    lineas: { v: `${f.num(pide / 1000, 1)} kHz`, clase: pierde > 0.001 ? 'rojo' : pide > limite * 0.85 ? 'ambar' : 'verde', nota: pierde > 0.001 ? T.n_pierde.replace('{n}', f.num(pierde * 100, 0)).replace('{t}', f.num(limite / 1000, 0)) : T.n_lineas.replace('{t}', f.num(limite / 1000, 0)) },
    luz: { v: `${f.num(senal * 100, senal < 0.1 ? 1 : 0)} %`, clase: sr >= N.sr_bien ? 'verde' : sr >= N.sr_min ? 'ambar' : 'rojo', nota: T.n_luz.replace('{t}', f.num(exposicion, 1)).replace('{s}', f.num(sr, 1)).replace('{m}', f.num(N.sr_min, 0)) },
    forma: { v: `${f.num(forma, 3)} m`, clase: desvio <= 1.001 ? 'verde' : desvio <= 3.001 ? 'ambar' : 'rojo', nota: T.n_forma.replace('{p}', f.num(marca, 0)).replace('{r}', f.num(N.rodillo_marca * Math.PI, 0)) },
    datos: { v: `${f.num(gbps, 2)} Gb/s`, clase: gbps < N.enlace * 0.85 ? 'verde' : 'ambar', nota: T.n_datos.replace('{n}', f.num((bytes * 3600) / 1e12, 2)) },
    gpu: { v: `${f.num(carga * 100, 0)} %`, clase: carga <= 0.85 ? 'verde' : carga <= 1 ? 'ambar' : 'rojo', nota: carga > 1 ? T.n_atraso.replace('{n}', f.num(atraso, 0)).replace('{t}', f.num(tiles, 0)) : T.n_gpu.replace('{t}', f.num(tiles, 0)) },
  };
  const malo = (id) => L[id].clase === 'rojo';
  const frase = malo('lineas') ? T.f_lineas : malo('luz') ? T.f_luz : malo('forma') ? T.f_forma : malo('gpu') ? T.f_gpu : malo('pixel') ? T.f_pixel : e.luz === 'claro' ? T.f_claro : e.luz === 'oscuro' ? T.f_oscuro : T.f_bien;
  return { lecturas: L, frase, escena: {
    velocidad: v, ancho: e.ancho, campo, pixel, pixeles: px, luz: e.luz, khz: hace / 1000, exposicion, senal: tope(senal, 0, 1), clase_luz: L.luz.clase, pierde: tope(pierde, 0, 1),
    encoder: e.encoder, estira: forma, avance, marca, periodo_ok: desvio <= 1.001, gbps, tiles, gpus: e.gpus, modelo: e.modelo, carga, atraso, columnas,
  } };
}

// «Botellas a toda velocidad»: las cuentas de «Juega con los números». Puro, sin DOM. Todo en milímetros y milisegundos,
// así que la velocidad sale en mm/ms, que es lo mismo que m/s. Los datos (N) vienen de content/proyectos/botellas/hechos.json.
const pon = (s, d) => String(s ?? '').replace(/\{(\w+)\}/g, (m, k) => (k in d ? d[k] : m));
const clase = (malo, regular) => (malo ? 'rojo' : regular ? 'ambar' : 'verde');

export function calcular(e, { N, T, f }) {
  const v = (e.bph / 3.6e6) * N.paso;                        // la velocidad cuando se toma la foto
  const v2 = v * (1 + e.cambio / 100), periodo = N.paso / v2;  // la velocidad después: la banda cambia justo al salir de la foto

  // --- la foto: cuánta luz llega y cuánto se mueve la botella mientras llega
  const pulso = e.estrobo ? Math.min(N.pulso, e.expo) : e.expo;                      // µs de luz útil
  const luzPanel = e.estrobo ? N.irr_estrobo * pulso : N.irr_continua * e.expo;        // W/m² · µs
  const luzNave = N.irr_continua * (N.ambiente / 100) * e.expo;                       // la nave alumbra todo el obturador
  const brillo = (N.brillo_ref * (luzPanel + luzNave)) / (N.irr_estrobo * N.pulso);     // % de la escala del sensor
  const borron = (v * pulso) / 1000 / N.mm_px;                                        // px
  const fantasma = e.estrobo ? luzNave / (luzPanel + luzNave) : 0;                    // qué parte de la luz es una segunda foto, corrida
  const estela = (v * e.expo) / 1000 / N.mm_px;                                       // px que mide esa segunda foto
  // con estos límites medir.py deja de creerse la foto y rechaza la botella, esté buena o mala (linea.toml: fondo y borde_px)
  const luzMala = brillo > N.luz_max || brillo < N.luz_min, movida = borron > N.borron_max || fantasma > 0.1, fotoMala = luzMala || movida;

  // --- el tiempo: lo que tarda la botella en llegar contra lo que tarda la decisión
  const viaje = e.dist / v2, fijo = N.t_sensor + e.expo / 1000 + N.t_lectura + N.t_aviso + 2 * N.ciclo_plc + N.t_actua;
  const presupuesto = fijo + e.proceso, margen = viaje - presupuesto;
  const carga = (100 * e.proceso) / (N.trabajadores * periodo);                       // % de la compu
  const atraso = e.proceso / N.trabajadores - periodo;                                // ms que se suman por botella si no alcanza
  const cola = carga > 100, hasta = cola ? Math.max(1, Math.ceil(Math.max(0, margen) / Math.max(atraso, 0.01))) : 0;
  const tarde = margen < 0, sinDictamen = tarde || cola;

  // --- el tiro: dónde está de verdad la botella cuando el empujador la toca
  const porTiempo = e.seguimiento === 'tiempo';
  const corrida = porTiempo ? (e.dist * e.cambio) / 100 : 0;                          // con reloj fijo, el cambio de velocidad es error
  const fino = 2 * v2 * N.ciclo_plc + (porTiempo ? 0 : (N.err_rueda * e.dist) / 1000);  // dos ciclos del PLC y la rueda
  const errTiro = Math.abs(corrida) + fino;
  const alcance = (N.diam + N.placa) / 2;                                             // más lejos que esto, la placa ya no la toca
  const vecina = Math.round(corrida / N.paso) || 0, resto = corrida - vecina * N.paso;
  const tipo = Math.abs(resto) + fino <= N.tol_tiro ? 'limpio' : Math.abs(resto) <= alcance ? 'roza' : 'hueco';
  const escapa = vecina !== 0 || tipo === 'hueco';

  // --- el empujador: salir y volver antes de que la siguiente botella llegue a la placa
  const ventana = (N.paso - N.diam / 2 - N.placa / 2) / v2, choca = ventana < N.ciclo_empuje;

  const n = (x, d = 0) => f.num(x, d), males = [];
  if (brillo > 100) males.push(pon(T.f_quemada, { b: n(brillo) })); else if (brillo < 25) males.push(pon(T.f_oscura, { b: n(brillo) })); else if (luzMala) males.push(pon(T.f_luz, { b: n(brillo), min: n(N.luz_min), max: n(N.luz_max) }));
  if (borron > N.borron_max) males.push(pon(T.f_borron, { px: n(borron, 1) }));
  if (fantasma > 0.1) males.push(pon(T.f_fantasma, { p: n(100 * fantasma), px: n(estela) }));
  if (tarde) males.push(pon(T.f_tarde, { ms: n(-margen) })); else if (cola) males.push(pon(T.f_cola, { n: n(hasta) }));
  if (tipo === 'hueco') males.push(pon(T.f_hueco, { mm: n(Math.abs(corrida)) })); else if (vecina !== 0) males.push(pon(T.f_vecina, { mm: n(Math.abs(corrida)) })); else if (errTiro > 25) males.push(pon(T.f_roza, { mm: n(errTiro) }));
  if (choca) males.push(pon(T.f_choca, { ms: n(ventana, 1), ciclo: n(N.ciclo_empuje) }));

  const lecturas = {
    borron: { v: `${n(borron, 2)} px`, clase: clase(movida, borron > 1 || fantasma > 0.05), nota: fantasma > 0.05 ? pon(T.n_fantasma, { p: n(100 * fantasma), px: n(estela, 1) }) : pon(T.n_borron, { mm: n(borron * N.mm_px, 2) }) },
    brillo: { v: `${n(brillo)} %`, clase: clase(luzMala, brillo > N.luz_max - 3 || brillo < N.luz_min + 5), nota: brillo > 100 ? T.n_quemada : brillo < N.luz_min ? T.n_oscura : luzMala ? T.n_clara : undefined },
    margen: { v: `${n(margen)} ms`, clase: clase(tarde, margen < periodo), nota: pon(T.n_margen, { viaje: n(viaje), gasto: n(presupuesto) }) },
    carga: { v: `${n(carga)} %`, clase: clase(cola, carga > 70), nota: cola ? pon(T.n_cola, { n: n(hasta) }) : pon(T.n_carga, { ms: n(periodo) }) },
    tiro: { v: `${n(errTiro, 1)} mm`, clase: clase(errTiro > 25, errTiro > N.tol_tiro), nota: tipo === 'hueco' ? T.n_hueco : vecina !== 0 ? T.n_vecina : porTiempo ? T.n_tiempo : T.n_encoder },
    empuje: { v: `${n(ventana, 1)} ms`, clase: clase(choca, ventana < N.ciclo_empuje * 1.15), nota: pon(T.n_empuje, { ciclo: n(N.ciclo_empuje) }) },
  };
  const frase = males.length ? males.slice(0, 2).join(' ') : pon(T.f_bien, { n: n(3600 * 1000 / periodo), ms: n(margen) });
  return { lecturas, frase, escena: {
    bph: e.bph, v, v2, periodo, expo: e.expo, estrobo: !!e.estrobo, pulso, borron, borronMm: borron * N.mm_px, estela, fantasma, brillo: brillo / 100, fotoMala,
    dist: e.dist, viaje, presupuesto, margen, carga: carga / 100, cola, tarde, sinDictamen, proceso: e.proceso,
    seguimiento: e.seguimiento, cambio: e.cambio, corrida, errTiro, vecina, tipo, escapa, ventana, cicloEmpuje: N.ciclo_empuje, choca, fichas: Math.round(e.dist / N.paso),
  } };
}

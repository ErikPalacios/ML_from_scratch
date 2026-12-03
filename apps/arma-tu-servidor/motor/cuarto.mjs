// «El cuarto» (simulador 7): el fin de semana del cuarto de TI, de viernes a las 18:00 a lunes a las 9:00. Tres cosas
// con tiempo, las mismas en Node (tools/prueba.mjs) y en el navegador (site/finde.js):
//   - el calor: lo que entra al cuarto (el servidor y lo que ya estaba) contra lo que saca el aire que está prendido. La
//     temperatura es una BANDA, no un número: la orilla de arriba es la cota de la lección «El cuarto» (solo el aire del
//     cuarto absorbe el calor: lo más rápido que puede subir) y la de abajo supone paredes, piso y techo que nunca se
//     calientan y le quitan calor al aire según su resistencia superficial (ISO 6946): lo más lento. Lo real queda en
//     medio y, con las horas, se acerca a la de arriba (las paredes sí se calientan). Cuánto, «solo se sabe midiendo».
//   - el UPS: con la luz, nada; en un apagón alimenta al servidor según la tabla de autonomía del fabricante (minutos a
//     cada carga, interpolada en log-log) y, si tiene cable de señal, el programa apaga el servidor cuando al UPS le
//     quedan los minutos de MINUTES (apcupsd); sin señal, el servidor sigue hasta que la batería se acaba y se apaga de
//     golpe; sin UPS, se apaga de golpe al instante.
//   - la BMC: no tiene tiempo; escanear() dice qué ve alguien que busca BMCs en internet.
// Ningún número propio: todos llegan en D (tools/datos.mjs, datosCuarto) desde hechos con fuente.

// ---------------------------------------------------------------- la carga y el aire
export function wattsServidor(D, est) { return D.servidores[est.servidor][est.carga]; }

// lo que saca cada aparato de aire, en W de calor sensible: la capacidad nominal (toneladas × W por tonelada) × k
export function utilMinisplit(D, toneladas) { return toneladas * D.tonelada_w * D.k_confort; }

// los aparatos de aire de cada opción: qué hay, y cuánto saca cada uno
export function aparatos(D, est) {
  const A = D.aires[est.aire];
  return A.minisplits.map((t) => ({ toneladas: t, util: utilMinisplit(D, t) }));
}

// ¿está prendido el aire del edificio? Solo entre semana, en el horario de la oficina, y si hay luz
export function edificioPrendido(D, m) {
  const { dia, hora } = cuando(D, m.t);
  return m.luz && dia >= 1 && dia <= 5 && hora >= D.horario.abre && hora < D.horario.cierra;
}

// el día de la semana (0 = domingo … 5 = viernes) y la hora (decimal) a t segundos del arranque
export function cuando(D, t) {
  const h = D.inicio.hora + t / 3600;
  const dias = Math.floor(h / 24);
  return { dia: (D.inicio.dia + dias) % 7, hora: h - dias * 24 };
}

// el calor que entra y lo que el aire puede sacar ahora mismo
export function balance(D, est, m) {
  const entra = (m.servidor === 'prendido' ? wattsServidor(D, est) : 0) + (m.luz ? D.otros_w : 0);
  const edif = est.aire === 'edificio' && edificioPrendido(D, m);
  const lista = aparatos(D, est);
  const sopla = lista.map((a, i) => m.luz && m.encendido[i] && !m.roto[i]);
  const saca = edif ? Infinity : lista.reduce((s, a, i) => s + (sopla[i] ? a.util : 0), 0);
  return { entra, saca, edif, sopla };
}

// ---------------------------------------------------------------- el UPS: minutos a una carga (la tabla del fabricante)
export function autonomiaMin(D, w) {
  const T = D.ups.tabla;
  if (w <= 0) return Infinity;
  const ln = Math.log;
  let i = 0;
  while (i < T.length - 2 && w > T[i + 1][0]) i++;
  const [w0, m0] = T[i], [w1, m1] = T[i + 1];
  // en log-log, entre los dos puntos más cercanos (afuera de la tabla, la misma recta: se avisa en la página)
  return Math.exp(ln(m0) + ((ln(w) - ln(w0)) * (ln(m1) - ln(m0))) / (ln(w1) - ln(w0)));
}
// ¿la carga está dentro de la tabla?
export function enTabla(D, w) { const T = D.ups.tabla; return w >= T[0][0] && w <= T[T.length - 1][0]; }

// ---------------------------------------------------------------- el mundo
// est: { servidor, carga, aire, ups: 'no' | 'sin_senal' | 'senal', bmc, sensor, arranque }
export function nuevoCuarto(D, est) {
  const n = D.aires[est.aire].minisplits.length;
  return {
    t: 0, luz: true, servidor: 'prendido', bateria: 1,
    encendido: Array(n).fill(true), roto: Array(n).fill(false),
    temp: { hi: D.temp.inicio, lo: D.temp.inicio }, max: { hi: D.temp.inicio, lo: D.temp.inicio },
    cruces: {}, eventos: [], fin: false, alerta: false,
  };
}

// la capacidad térmica del aire del cuarto (J por °C) y lo que le quitan las superficies (W por °C)
export function sala(D) {
  const S = D.sala;
  const C = S.largo * S.ancho * S.alto * S.rho * S.cp;
  const paredes = 2 * (S.largo + S.ancho) * S.alto, techo = S.largo * S.ancho, piso = S.largo * S.ancho;
  const hA = paredes / S.rsi.pared + techo / S.rsi.techo + piso / S.rsi.piso;
  return { C, hA, paredes, techo, piso };
}

// los umbrales, en orden: lo recomendado de ASHRAE, A1, el chasis, la tarjeta
export function umbrales(D, est) { return { reco: D.temp.reco_max, a1: D.temp.a1_max, chasis: D.temp.chasis_max, tarjeta: D.temp.tarjeta_max[est.servidor] }; }

// el estado de la temperatura para pintar: bien, fuera de lo recomendado, peligro (más que el chasis)
export function estadoTemp(D, est, m) {
  const U = umbrales(D, est);
  return m.temp.hi > U.chasis ? 'peligro' : m.temp.hi > U.reco ? 'fuera' : 'bien';
}
// throttling: «posible» si la orilla de arriba ya pasó lo que promete el chasis; «seguro» si hasta la de abajo pasó lo
// que aguanta la tarjeta (el aire que le llega a la tarjeta, dentro del chasis, nunca es más frío que el del cuarto)
export function throttling(D, est, m) {
  if (m.servidor !== 'prendido') return null;
  const U = umbrales(D, est);
  return m.temp.lo >= U.tarjeta - 1e-9 ? 'seguro' : m.temp.hi > U.chasis ? 'posible' : null;
}

const PASO = 5;          // s: el paso interno (la escala del aire del cuarto es de ≈ un minuto)

export function paso(D, est, m, dt) {
  if (m.fin) return;
  const { C, hA } = sala(D);
  const fin = D.fin_s;
  let falta = Math.min(dt, fin - m.t);
  while (falta > 1e-9) {
    const h = Math.min(PASO, falta);
    falta -= h;
    // el aire del edificio se apaga (o se prende) a su hora: se anota
    const edifAntes = est.aire === 'edificio' && edificioPrendido(D, m);
    const b = balance(D, est, m), tope = umbrales(D, est).tarjeta;
    // el calor: cada orilla con su pérdida (arriba, ninguna; abajo, hacia superficies a la temperatura de inicio)
    for (const [k, L] of [['hi', 0], ['lo', hA]]) {
      let T = m.temp[k];
      const enFijo = T <= D.temp.inicio + 1e-9 && b.saca >= b.entra;
      if (enFijo) { m.temp[k] = D.temp.inicio; continue; }
      const neto = b.entra - (Number.isFinite(b.saca) ? b.saca : b.entra + 1e9);
      if (L > 0) { const Teq = D.temp.inicio + neto / L; T = Teq + (T - Teq) * Math.exp((-L * h) / C); }
      else T += (neto * h) / C;
      // el aire prendido no enfría por debajo de su temperatura fija
      if (b.saca > 0 && T < D.temp.inicio) T = D.temp.inicio;
      // arriba de lo que aguanta la tarjeta ya no se sigue: la página dice «más de» ese valor
      if (T > tope) T = tope;
      m.temp[k] = T;
      if (T > m.max[k]) m.max[k] = T;
    }
    // el UPS en un apagón
    if (!m.luz && m.servidor === 'prendido') {
      const w = wattsServidor(D, est);
      if (est.ups === 'no') apagar(m, 'golpe_sin_ups');
      else {
        m.bateria = Math.max(0, m.bateria - h / (60 * autonomiaMin(D, w)));
        const quedan = m.bateria * autonomiaMin(D, w);
        if (est.ups === 'senal' && quedan <= D.ups.apagar_min) apagar(m, 'bien');
        else if (m.bateria <= 0) apagar(m, 'golpe_bateria');
      }
    }
    m.t += h;
    const edifDespues = est.aire === 'edificio' && edificioPrendido(D, m);
    if (edifAntes !== edifDespues) m.eventos.push({ t: m.t, tipo: edifDespues ? 'edificio_prende' : 'edificio_apaga' });
    revisarCruces(D, est, m);
  }
  if (m.t >= fin - 1e-6 && !m.fin) { m.fin = true; m.eventos.push({ t: m.t, tipo: 'lunes' }); }
}

function apagar(m, como) {
  m.servidor = como === 'bien' ? 'apagado_bien' : 'golpe';
  m.eventos.push({ t: m.t, tipo: como === 'bien' ? 'apagado_bien' : como });
}

// cada umbral se anota la primera vez que lo cruza cada orilla (y de regreso, cuando baja)
function revisarCruces(D, est, m) {
  const U = umbrales(D, est);
  for (const [k, v] of Object.entries(U)) for (const o of ['hi', 'lo']) {
    const id = `${k}_${o}`, arriba = k === 'tarjeta' ? m.temp[o] >= v - 1e-9 : m.temp[o] > v;
    if (arriba && !m.cruces[id]) {
      m.cruces[id] = m.t;
      m.eventos.push({ t: m.t, tipo: 'cruza', umbral: k, orilla: o, valor: v });
      if (k === 'reco' && o === 'hi' && est.sensor && !m.alerta) { m.alerta = true; m.eventos.push({ t: m.t, tipo: 'alerta' }); }
    } else if (!arriba && m.cruces[id] && k === 'reco' && o === 'hi') {
      delete m.cruces[id];
      m.eventos.push({ t: m.t, tipo: 'regresa', umbral: k });
    }
  }
}

// ---------------------------------------------------------------- lo que se provoca
export function cortarLuz(D, est, m, sin = true) {
  if (sin === !m.luz) return;
  m.luz = !sin;
  if (sin) {
    // sin luz se apagan los minisplits (no van en el UPS) y lo que ya estaba
    m.encendido = m.encendido.map(() => false);
    m.eventos.push({ t: m.t, tipo: 'apagon', ups: est.ups });
    if (est.ups === 'no' && m.servidor === 'prendido') apagar(m, 'golpe_sin_ups');
  } else {
    // vuelve la luz: los minisplits arrancan solos solo si tienen arranque automático
    m.encendido = m.encendido.map(() => !!est.arranque);
    m.bateria = 1;
    m.eventos.push({ t: m.t, tipo: est.arranque || !m.encendido.length ? 'vuelve' : 'vuelve_sin_arranque' });
  }
}

export function romperMinisplit(D, est, m, i = 0, roto = true) {
  if (!m.roto.length || m.roto[i] === roto) return;
  m.roto[i] = roto;
  m.eventos.push({ t: m.t, tipo: roto ? 'roto' : 'arreglado', cual: i });
}

// alguien en internet busca BMCs: ¿llega al de este servidor?
export function escanear(D, est) {
  return est.bmc === 'internet' ? 'expuesta' : est.bmc === 'oficina' ? 'oficina' : 'cerrada';
}

// ---------------------------------------------------------------- las tablas de la página (sin tiempo)
// cuánto tarda cada orilla en pasar un umbral desde la temperatura fija, con un calor neto constante (s; Infinity: nunca)
export function tiempoA(D, neto, T) {
  const { C, hA } = sala(D), dT = T - D.temp.inicio;
  if (neto <= 0) return { hi: Infinity, lo: Infinity };
  const hi = (dT * C) / neto;
  const lo = neto / hA <= dT ? Infinity : (-C / hA) * Math.log(1 - (dT * hA) / neto);
  return { hi, lo };
}
// la temperatura a la que se queda la orilla de abajo (las paredes a la temperatura de inicio) con un calor neto
export function techoLento(D, neto) { const { hA } = sala(D); return D.temp.inicio + Math.max(0, neto) / hA; }

// Lo que llega de tu programa, y la banda que lo va contando. Aquí no se dibuja nada.
// Todo llega en orden por /eventos. Cada cosa trae en qué milímetro real de la pieza pasó; la banda avanza hasta ahí y
// en ese momento se muestra. Así la foto, el perfil, la nube y la pieza siempre van juntos.
export const COL = 240, CADA = 600, NACE = 152, EMPUJA = 450, PLAZO = 340, MARGEN = 150;   // mm: entre piezas, inicio, empujador, límite para contestar
const PRISA = 480, BANDA = 100, NADA = -32768;

const bytes = (b) => Uint8Array.from(atob(b), (c) => c.charCodeAt(0));
const enteros = (b, k) => { const e = new Int16Array(bytes(b).buffer), f = new Float32Array(e.length); for (let i = 0; i < e.length; i++) f[i] = e[i] === NADA ? NaN : e[i] * k; return f; };
const yz = (f) => ({ y: f.subarray(0, COL), z: f.subarray(COL, 2 * COL) });

export function crearFlujo({ alEmpezar = () => {}, alFila = () => {}, alToma = () => {}, alVeredicto = () => {}, alEstado = () => {} } = {}) {
  const M = { estado: 'esperando', programa: '', S: -NACE, v: 0, piezas: [], cola: [], avisos: [], n: -1, lotes: 0, bytes: 0 };
  let recibe = null;                                             // la pieza a la que pertenece lo que va llegando
  const pon = (estado) => { if (M.estado !== estado) { M.estado = estado; alEstado(M); } };

  function nueva(x) {
    const n = ++M.n, p = { n, nombre: x.nombre || `Pieza ${n + 1}`, paso: x.paso, largo: x.largo || null, manchas: x.manchas || [], real: x.real ? enteros(x.real, 0.001) : null, sFin: 0, sReal: x.real ? -2 : 0, meta: CADA * n - NACE, filas: 0, acabo: false, veredicto: null, destino: null, tEmpuje: 0, vista: false };
    recibe = p; M.cola.push({ S: p.meta, tipo: 'pieza', p, inicia: true });
  }
  // el milímetro real → cuánto ha corrido la banda. Sin mundo simulado no se sabe, y se usa el que lleva tu cuenta
  const lugar = (p, r, s) => { const m = r === null || r === undefined ? s : r; if (m !== null && m !== undefined) p.meta = Math.max(p.meta, CADA * p.n + m - MARGEN); return p.meta; };

  function llega(lote) {
    for (const x of lote) {
      if (x.k === 'programa') { M.programa = x.nombre; M.avisos = []; reinicia(); M.estado = 'corriendo'; alEstado(M); }
      else if (x.k === 'pieza') nueva(x);
      else if (x.k === 'aviso') { M.avisos.push(x.texto); alEstado(M); }
      else if (x.k === 'fin') M.cola.push({ S: -Infinity, tipo: 'estado', v: 'termino' });
      else if (x.k === 'se_corto') M.cola.push({ S: -Infinity, tipo: 'estado', v: 'se_corto' });
      else {
        if (!recibe) nueva({ nombre: '', paso: 0.1 });
        const p = recibe;
        if (x.k === 'filas') { const d = enteros(x.d, 0.002); x.s.forEach((s, i) => M.cola.push({ S: lugar(p, x.r[i], s), tipo: 'fila', p, s, r: x.r[i], ...yz(d.subarray(i * 2 * COL, (i + 1) * 2 * COL)) })); }
        else if (x.k === 'toma') M.cola.push({ S: lugar(p, x.r, x.s), tipo: 'toma', p, t: x.t, r: x.r, columnas: x.columnas, altas: x.filas, img: x.img ? bytes(x.img) : null, linea: x.linea ? enteros(x.linea, 0.01) : null, perfil: x.perfil ? yz(enteros(x.perfil, 0.002)) : null, lupa: x.lupa ? { ...x.lupa, img: bytes(x.lupa.img), linea: x.lupa.linea ? enteros(x.lupa.linea, 0.01) : null } : null });
        else if (x.k === 'veredicto') M.cola.push({ S: lugar(p, x.r, null), tipo: 'veredicto', p, resultado: x.resultado, causas: x.causas, medidas: x.medidas });
      }
    }
  }
  function reinicia() { M.piezas = []; M.cola = []; M.n = -1; M.S = -NACE - 40; M.v = 0; recibe = null; alEmpezar(null); }

  function aplica(x) {
    if (x.tipo === 'estado') { pon(x.v); if (M.piezas.length) M.piezas[M.piezas.length - 1].acabo = true; return; }
    const p = x.p;
    if (x.tipo === 'pieza') { const antes = M.piezas[M.piezas.length - 1]; if (antes) antes.acabo = true; M.piezas.push(p); if (M.piezas.length > 4) M.piezas.shift(); alEmpezar(p); return; }
    if (x.r !== null && x.r !== undefined) p.sReal = x.r;
    if (x.tipo === 'fila') { p.sFin = x.s + p.paso; p.filas++; alFila(p, x); }
    if (x.tipo === 'toma') alToma(p, x);
    if (x.tipo === 'veredicto') { p.acabo = true; p.tarde = p.destino !== null; if (!p.tarde) { p.veredicto = x; p.pasa = /^(OK|BUENA)$/.test(x.resultado); } alVeredicto(p, x); }
    if (p.largo && p.sReal >= p.largo) p.acabo = true;
  }

  // un paso del reloj: mueve la banda y muestra lo que ya le toca
  function avanza(dt, ahora) {
    const yaToca = () => { while (M.cola.length && M.cola[0].S <= M.S + 1e-3) aplica(M.cola.shift()); }; yaToca();
    const c = M.cola[0], ult = M.piezas[M.piezas.length - 1]; let quiere = 0, hasta = Infinity;
    if (c) {
      let meta = c.S; for (let i = M.cola.length - 1; i >= 0; i--) if (M.cola[i].p === c.p) { meta = Math.max(meta, M.cola[i].S); break; }
      hasta = meta; const falta = meta - M.S;
      quiere = c.inicia ? Math.min(PRISA, Math.max(60, falta * 9)) : Math.min(1200, falta / 0.05);
    } else if (ult && (ult.acabo || M.estado !== 'corriendo') && M.S < CADA * ult.n + 1000) { quiere = BANDA; }      // la banda de verdad: 100 mm/s
    M.v += (quiere - M.v) * Math.min(1, dt * (quiere > M.v ? 14 : 26)); if (quiere === 0 && M.v < 2) M.v = 0;
    M.S = Math.min(hasta, M.S + M.v * dt); if (hasta - M.S < 0.05) M.S = hasta;
    yaToca();
    // el PLC de la escena: decide con lo que haya contestado tu programa cuando la pieza llega a su límite
    for (const p of M.piezas) {
      const x = M.S - CADA * p.n;
      if (!p.destino && p.veredicto && x >= PLAZO) p.destino = p.pasa ? 'pasa' : 'aparta';
      if (!p.destino && !p.veredicto && x >= PLAZO) { p.destino = 'aparta'; p.muda = true; alVeredicto(p, null); }
      if (p.destino === 'aparta' && !p.tEmpuje && x >= EMPUJA) p.tEmpuje = ahora;
    }
  }

  function conecta() {
    const es = new EventSource('/eventos');
    es.onmessage = (e) => { M.lotes++; M.bytes += e.data.length; try { llega(JSON.parse(e.data)); } catch (err) { console.error(err); } };
    es.onerror = () => { if (M.estado === 'corriendo') pon('sin_servidor'); };
    es.onopen = () => { if (M.estado === 'sin_servidor') pon(M.piezas.length ? 'corriendo' : 'esperando'); };
    return es;
  }
  return Object.assign(M, { avanza, conecta, llega });
}

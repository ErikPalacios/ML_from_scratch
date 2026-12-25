// «La cámara que ve vibrar un motor»: del desbalance a las micras (una masa sobre un resorte), de las micras a los
// eventos y de los eventos al número que lee la planta. La cámara de eventos es un ajuste a 75 corridas del simulador
// del kit (900 a 2,700 rpm, umbral de 10 a 50 %): con el umbral en 25 % queda a ±12 % de lo que lee el kit, y lo peor
// fue 19 % (sana a 1,400 rpm). Si se tiran eventos o parpadea la luz, solo se parece: ahí el número no se usa.
const PI2 = 2 * Math.PI, ln = Math.log, hyp = Math.hypot, RAYA = 0.25;                 // 4 s de ventana: 0.25 Hz entre rayitas

export function calcular(e, { N, T, f }) {
  const fr = e.rpm / 60, w = PI2 * fr;
  // --- la máquina: un grado de libertad (los mismos supuestos que kit/maquina.py)
  const M = N.masa_modal, fn = N.natural, z = N.amortiguamiento, K = M * (PI2 * fn) ** 2;
  const resp = (q) => 1e6 / (K * hyp(1 - (q / fn) ** 2, (2 * z * q) / fn));            // µm por newton
  const giro = e.desbalance * 1e-3 * N.radio_cople * 1e-3 * w * w * resp(fr);         // F = m·r·ω²
  const des1 = e.desalineacion * N.empuje_1x * resp(fr), des2 = e.desalineacion * N.empuje_2x * resp(2 * fr);
  const c = [{ q: 'x1', f: fr, a: hyp(giro, des1) }, { q: 'x2', f: 2 * fr, a: des2 }];
  const bpfo = N.bpfo_x * fr, bpfi = N.bpfi_x * fr;
  if (e.balero === 'exterior') c.push({ q: 'ext', f: bpfo, a: 3 }, { q: 'ext', f: 2 * bpfo, a: 0.9 });
  if (e.balero === 'interior') c.push({ q: 'int', f: bpfi, a: 2 }, { q: 'int', f: bpfi - fr, a: 0.8 }, { q: 'int', f: bpfi + fr, a: 0.8 });
  const vel = (q, a) => (PI2 * q * a * 1e-3) / Math.SQRT2;                             // µm de pico → mm/s eficaces
  for (const x of c) x.v = vel(x.f, x.a);
  const raiz = (l) => Math.sqrt(l.reduce((s, x) => s + x.v * x.v, 0));
  const real = raiz(c), A = c.reduce((s, x) => s + x.a, 0);

  // --- la norma: apoyo rígido si su frecuencia natural le gana al giro por 25 %
  const flexible = fn < 1.25 * fr, lim = flexible ? [N.flex_ab, N.flex_bc, N.flex_cd] : [N.rig_ab, N.rig_bc, N.rig_cd];
  const zonaDe = (v) => lim.filter((l) => v > l).length, letra = (v) => 'ABCD'[zonaDe(v)], color = (v) => ['verde', 'verde', 'ambar', 'rojo'][zonaDe(v)];

  // --- lo que mide la cámara elegida: la misma lista de picos, ya deformada
  const L = ln(1 + e.umbral / 100), parpadea = e.luz === 'red', ev = e.camara === 'eventos', fps = ev ? 0 : Number(e.camara);
  let visto, medida, tasa = 0, tirados = 0;
  if (ev) {
    // lo que se pierde en cada cambio de sentido, y lo que devuelve la calibración (kit/salida/calibrar.txt)
    const ef = (A + 60) / (A + 60 + 60 * L), crudo = ef * Math.sqrt(c.reduce((s, x) => s + x.a * x.a, 0));
    const g = ef * 0.966 * (1 + 8.92 / (crudo + 16)), chico = Math.min(1, (A + 2.4) / (A + 2.4 + 56 * L) / ef);
    visto = c.map((x) => ({ ...x, v: x.v * g * (x.q === 'ext' || x.q === 'int' ? chico : 1) }));
    const pxs = (0.9 * hyp(raiz(visto), 0.6) * 1000) / N.um_px, viejo = (A + 3) / (A + 3 + 29 * L);                 // pixeles por segundo que barre un borde
    tasa = (9126 * pxs * (ln(N.contraste) / L) * viejo * Math.min(1, 0.223 / L) ** 0.35) / 1e6;
    let pasa = 1;
    if (parpadea) {                                                                    // todos los pixeles a la vez, en ráfagas
      const r = ln(1.2 / 0.8) / L; tasa += ((N.pixeles * 2 * N.luz_red) / 1e6) * Math.max(0, 1.07 * (r - 0.91));
      pasa = Math.min(1, (0.55 * r ** 0.6 * N.erc) / tasa);
    } else if (tasa > 0.3 * N.erc) {                                                   // el tope se cobra milisegundo a milisegundo, no en promedio
      const v = []; for (let k = 0; k < 400; k++) v.push(Math.abs(c.reduce((s, x) => s + x.v * Math.cos(PI2 * x.f * k * 0.00137 + x.f), 0)));
      const m = v.reduce((s, x) => s + x, 0) || 1; pasa = v.reduce((s, x) => s + Math.min(x, (1.08 * N.erc / tasa) * (m / 400)), 0) / m;
    }
    tirados = 1 - pasa;
    const k = parpadea ? pasa ** 0.36 : pasa * (1 - 0.13 * tirados); visto = visto.map((x) => ({ ...x, v: x.v * k }));
    medida = hyp(raiz(visto), parpadea ? 0.5 + 2 * pasa : 0);
  } else {
    const dobla = (q) => { const r = q % fps; return Math.min(r, fps - r); };          // el alias
    visto = c.map((x) => { const q = dobla(x.f); return { ...x, f: q, v: vel(q, x.a) }; });
    medida = raiz(visto); tasa = (N.pixeles * 8 * fps) / 1e9;                          // Gbps
  }

  // --- el diagnóstico: las mismas reglas que kit/diagnostico.py, sobre los picos vistos
  const busca = (l, q) => Math.sqrt(l.filter((x) => Math.abs(x.f - q) <= Math.max(0.01 * q, 3 * RAYA)).reduce((s, x) => s + x.v * x.v, 0));
  const nombra = (l, total) => {
    const lejos = l.filter((x) => Math.abs(x.f - Math.round(x.f / fr) * fr) >= 2 * RAYA), piso = Math.max(0.25, 0.1 * total), r = []; let bal = 0;
    const x1 = busca(l, fr), x2 = busca(l, 2 * fr), ext = busca(lejos, bpfo), int = busca(lejos, bpfi), eE = busca(lejos, 2 * bpfo), eI = hyp(busca(lejos, bpfi - fr), busca(lejos, bpfi + fr));
    if (ext > piso && eE > 0.15 * ext) { r.push('exterior'); bal = hyp(ext, eE); }
    if (int > piso && eI > 0.15 * int) { r.push('interior'); bal = hyp(bal, int, eI); }
    const resto = Math.sqrt(Math.max(0, total * total - bal * bal)), nat = (q) => Math.abs(q - fn) < 0.1 * fn;
    const g = resto <= lim[0] ? 'sano' : x2 > 0.5 * x1 ? (nat(2 * fr) ? 'resonancia' : 'desalineacion') : x1 > 0.6 * resto ? (nat(fr) ? 'resonancia' : 'desbalance') : 'sin_nombre';
    if (g !== 'sano' || !r.length) r.push(g); return r;
  };
  const verdad = nombra(c, real), dicho = nombra(visto, medida), ciega = ev && medida < 0.25 * N.base_sana, pierde = ev && tirados > 0.02, dudosa = pierde || ciega;
  const alto = c.reduce((m, x) => (x.v > m.v ? x : m)), pv = visto.reduce((m, x) => (x.v > m.v ? x : m)), nada = pv.v < 0.15;
  // a una rayita de la mitad de las fotos por segundo, lo que se mide depende de en qué punto de la vuelta cae cada foto
  const orilla = !ev && Math.abs(alto.f - fps / 2) < 1.01 * RAYA, techo = ev ? 2000 : fps / 2, mismo = !nada && !orilla && alto.f < techo && Math.abs(pv.f - alto.f) < Math.max(0.75, 0.01 * alto.f);
  const err = real > 0 ? medida / real - 1 : 0, bien = dicho.join() === verdad.join() && !dudosa && !orilla;
  const pon = (s, d) => s.replace(/\{(\w+)\}/g, (_, k) => d[k]), nombre = (l) => l.map((k) => T.causas[k]).join(' + ');
  const d = { real: f.num(real, 1), medida: f.num(medida, 1), zona: letra(real), zonam: letra(medida), causa: nombre(verdad), dicho: nombre(dicho), fr: f.num(fr, 1), pico: f.num(pv.f, 1), tirados: f.num(tirados * 100), fps: f.num(fps) };
  const solo = (k) => verdad.length === 1 && verdad[0] === k, soloBalero = verdad.every((k) => k === 'exterior' || k === 'interior');
  const frase = pon(real < 0.01 ? T.f_cero : pierde ? (parpadea ? T.f_parpadeo : T.f_satura) : orilla ? T.f_orilla
    : !ev && !(mismo && bien && Math.abs(err) < 0.2) ? (nada && !solo('sano') ? T.f_quieta : solo('sano') ? T.f_alias_sano : T.f_alias) : !ev && tasa > N.red ? T.f_red
    : verdad.includes('resonancia') && zonaDe(real) > 1 ? T.f_resonancia : Math.abs(err) > 0.1 && ev && e.umbral !== N.umbral ? T.f_umbral : !bien ? T.f_errada : verdad.length > 1 ? T.f_dos
    : soloBalero && zonaDe(real) < 2 ? T.f_balero : solo('sano') ? T.f_sano : T.f_falla, d);

  // --- barras del espectro para la escena: 100 barras de 3 Hz, de 0 a 300 Hz
  const barras = (l) => { const b = new Array(100).fill(0); for (const x of l) { const i = Math.floor(x.f / 3); if (i < 100) b[i] = hyp(b[i], x.v); } return b.map((v) => Math.round(v * 1000) / 1000); };
  return {
    lecturas: {
      real: { v: `${f.num(real, 2)} mm/s`, clase: color(real), nota: pon(flexible ? T.n_flexible : T.n_rigido, d) },
      medida: { v: `${f.num(medida, 2)} mm/s`, clase: dudosa || orilla ? 'rojo' : Math.abs(err) < 0.1 || Math.abs(medida - real) < 0.15 ? 'verde' : Math.abs(err) < 0.25 ? 'ambar' : 'rojo', nota: pierde ? T.n_dudosa : ciega ? T.n_ciega : orilla ? T.n_orilla : pon(T.n_medida, d) },
      pico: { v: nada ? '—' : `${f.num(pv.f, 1)} Hz`, clase: mismo ? 'verde' : 'rojo', nota: real > 0 ? pon(T.n_pico, { ...d, q: f.num(alto.f, 1) }) : T.n_nada },
      techo: { v: `${f.num(techo)} Hz`, clase: techo >= N.banda_alta ? 'verde' : techo >= bpfi ? 'ambar' : 'rojo', nota: ev ? T.n_techo_ev : pon(T.n_techo, d) },
      datos: { v: ev ? `${f.num(tasa, tasa < 100 ? 1 : 0)} Mev/s` : `${f.num(tasa, 2)} Gbps`, clase: ev ? (pierde ? 'rojo' : tasa > 0.5 * N.erc ? 'ambar' : 'verde') : tasa > N.red ? 'rojo' : tasa > 0.7 * N.red ? 'ambar' : 'verde', nota: ev ? (pierde ? pon(T.n_tira, d) : T.n_datos_ev) : T.n_datos },
      causa: { v: dudosa || orilla ? T.no_confiable : nombre(dicho), clase: bien ? 'verde' : 'rojo', nota: pon(bien ? (verdad.length > 1 ? T.n_dos : verdad.includes('resonancia') ? T.n_resonancia : T.n_acierta) : T.n_verdad, d) },
    },
    frase,
    escena: {
      rpm: e.rpm, fr, camara: ev ? 'eventos' : 'cuadros', fps, umbral: e.umbral, parpadeo: parpadea, balero: e.balero, desbalance: e.desbalance, desalineacion: e.desalineacion,
      movimiento: c.map((x) => ({ f: x.f, um: x.a, que: x.q })), um_pico: A, real, medida, zona: zonaDe(real), zonaMedida: zonaDe(medida), limites: lim,
      picoVisto: nada ? 0 : pv.f, barrasReal: barras(c), barrasMedida: barras(visto), tasa: ev ? tasa : 0, tirados: pierde ? tirados : 0, dudosa: dudosa || orilla, bien, causa: verdad.join('+'), dicho: dicho.join('+'),
    },
  };
}

// El plano eléctrico de un proyecto de visión: /proyectos/<id>/cableado/. Todo sale de content/proyectos/<id>/cableado.json
// (contrato en docs/guia-proyectos-vision.md, «El cableado»): los diagramas, la tabla de cables, las entradas y salidas del
// PLC, la cuenta de corriente y las pruebas. Los números, de hechos.json y de content/proyectos/cableado-comun.json.
// La construcción falla si un cable va a un equipo que no existe, si falta un cable de la escena, si una señal no está en
// el programa del PLC (o si el programa pide una que nadie cablea) y si la suma de consumos no cuadra.
import { readFileSync } from 'node:fs';

const CLASES = ['fuerza', 'mando', 'seguridad', 'senal', 'dato', 'tierra'];
const MANO = /(?<![\w{.-])\d[\d,.]*\s?(?:mm²|mm|cm|m|V|W|kW|A|mA|AWG|Ω|ohm|kHz|Hz|HP|s|ms|µs|%|MB|Gbps|Mbps|°C)(?![\w])/u;
const PALABRAS_ST = /^(AND|OR|NOT|XOR|MOD|TRUE|FALSE)$/;

// los nombres de VAR_INPUT, VAR_OUTPUT y VAR_IN_OUT de un programa en texto estructurado
export function variablesST(txt) {
  const limpio = txt.replace(/\(\*[\s\S]*?\*\)/g, ' ').replace(/\/\/[^\n]*/g, ' '), io = { E: [], S: [] };
  for (const m of limpio.matchAll(/\b(VAR_INPUT|VAR_OUTPUT|VAR_IN_OUT)\b(?:\s+RETAIN\b)?([\s\S]*?)\bEND_VAR\b/g))
    for (const d of m[2].split(';')) { const n = d.split(':')[0]; if (!d.includes(':')) continue; for (const v of n.replace(/\bAT\s+%\S+/g, '').split(',')) { const x = v.trim().replace(/^"|"$/g, ''); if (x) io[m[1] === 'VAR_OUTPUT' ? 'S' : 'E'].push(x); } }
  return { ...io, palabras: new Set(limpio.match(/[A-Za-z_]\w*/g) || []) };
}

// Revisa los datos una sola vez (no dependen del idioma). Devuelve los errores.
export function revisarCableado(P) {
  const C = P.cableado, mal = []; if (!C) return ['no tiene cableado.json'];
  const H = P.cabH, piezas = new Set(P.es.piezas.lista.map((x) => x.id)), eq = C.equipos;
  const num = (id, r) => { const h = H[id]; if (!h) { mal.push(`${r}: el hecho «${id}» no existe`); return NaN; } if (typeof h.n !== 'number') { mal.push(`${r}: el hecho «${id}» no trae su número (n)`); return NaN; } return h.n; };
  const equipo = (id, r) => { if (!eq[id]) mal.push(`${r}: el equipo «${id}» no existe`); return eq[id]; };
  // los pares [español, inglés]: los dos, con los mismos marcadores y sin números a mano
  (function pares(o, r) {
    if (Array.isArray(o) && o.length === 2 && o.every((x) => typeof x === 'string') && !/\.(cables|solo|por)$/.test(r)) {
      const m = o.map((s) => [...s.matchAll(/\{[a-z0-9_]+\}/g)].map(String).sort().join()); if (m[0] !== m[1]) mal.push(`${r}: los marcadores no son los mismos en los dos idiomas`); if (!o[0].trim() || !o[1].trim()) mal.push(`${r}: falta un idioma`);
    }
    if (typeof o === 'string') { const m = o.replace(/`[^`]*`/g, '').match(MANO); if (m) mal.push(`${r}: «${m[0]}» escrito a mano; ponlo en hechos.json`); return; }
    if (o && typeof o === 'object') for (const k in o) pares(o[k], `${r}.${k}`);
  })(C, 'cableado');
  for (const [id, e] of Object.entries(eq)) { if (e.pieza && !piezas.has(e.pieza)) mal.push(`equipo ${id}: la pieza «${e.pieza}» no está en la lista del proyecto`); if (!e.pieza && !e.aparte) mal.push(`equipo ${id}: di a qué pieza de la escena pertenece (pieza) o por qué no sale (aparte)`); for (const s of [].concat(e.c || e.n)) if (s.length > 34) mal.push(`equipo ${id}: «${s}» no cabe en el diagrama (34 letras); ponle un nombre corto en «c»`); }
  // cables
  const N = {}, enEscena = new Set(P.es.pasos.flatMap((p) => ((p.escena || {}).pon || []).filter((x) => /^[cm]_/.test(x)))), vistos = new Set();
  for (const c of C.cables) {
    const r = `cable ${c.n}`; if (N[c.n]) mal.push(`${r}: número repetido`); N[c.n] = c;
    if (!CLASES.includes(c.clase)) mal.push(`${r}: clase «${c.clase}»`); equipo(c.de.e, r); equipo(c.a.e, r);
    for (const x of [].concat(c.escena || [])) { if (!enEscena.has(x)) mal.push(`${r}: la escena no pone el cable «${x}»`); vistos.add(x); }
    if (!c.escena && !c.sin_escena) mal.push(`${r}: di qué cable de la escena es, o por qué no se dibuja (sin_escena)`);
    if (c.calibre) num(c.calibre, r); else if (!c.conector) mal.push(`${r}: falta el calibre (o «conector», si se compra armado)`);
    if (!(c.hilos || []).length && !c.conector) mal.push(`${r}: faltan los hilos`);
    for (const h of c.hilos || []) if (!P.cabColores[h.c]) mal.push(`${r}: color «${h.c}»`);
  }
  const omitidos = C.no_electricos || {}; for (const x of enEscena) if (!vistos.has(x) && !omitidos[x]) mal.push(`el cable «${x}» de la escena no está en la tabla`);
  // ramales y cuentas
  const F = {}, fuentes = Object.fromEntries(C.cuentas.map((k) => [k.fuente, k]));
  for (const k of C.ramales) {
    const r = `ramal ${k.id}`; if (F[k.id]) mal.push(`${r}: repetido`); if (k.de !== 'nave' && !fuentes[k.de]) mal.push(`${r}: sale de «${k.de}», que no es la nave ni una fuente con su cuenta`);
    const prot = num(k.prot, r); let s = 0;
    for (const g of k.cargas) { equipo(g.equipo, r); if (g.por) equipo(g.por, r); if (!N[g.cable]) mal.push(`${r}: el cable «${g.cable}» no existe`); else if (![N[g.cable].de.e, N[g.cable].a.e].includes(g.equipo)) mal.push(`${r}: ${g.cable} no toca a «${g.equipo}»`); else if (N[g.cable].calibre) { const awg = num(N[g.cable].calibre, r), t = H[`awg${awg}_max`]; if (!t) mal.push(`${r}: falta el hecho awg${awg}_max (lo más que protege a ese calibre)`); else if (prot > t.n && !g.aguanta) mal.push(`${r}: ${prot} A no protege a ${g.cable}, que es calibre ${awg} (hasta ${t.n} A)`); } s += num(g.i, r) * (g.por_n || 1); }
    F[k.id] = { ...k, suma: s, n: prot }; if (s > prot) mal.push(`${r}: carga ${s.toFixed(2)} A y su protección es de ${prot} A`);
  }
  for (const k of C.cuentas) {
    const s = C.ramales.filter((x) => x.de === k.fuente).reduce((a, x) => a + F[x.id].suma, 0), t = num(k.total, `cuenta ${k.fuente}`), cap = num(k.capacidad, `cuenta ${k.fuente}`), m = num(k.margen, `cuenta ${k.fuente}`);
    if (Math.abs(s - t) > 0.006) mal.push(`cuenta ${k.fuente}: los ramales suman ${s.toFixed(3)} A y el total dice ${t} A`);
    if (Math.abs(cap - t - m) > 0.006) mal.push(`cuenta ${k.fuente}: a ${cap} A le quitas ${t} y no quedan ${m} A`); if (t > cap) mal.push(`cuenta ${k.fuente}: pide ${t} A y da ${cap}`);
    if (!C.ramales.some((x) => x.de === 'nave' && x.cargas.some((g) => g.equipo === k.fuente))) mal.push(`cuenta ${k.fuente}: ningún ramal de la nave alimenta a esa fuente`);
  }
  // las señales contra el programa
  for (const k of C.controladores) {
    equipo(k.equipo, 'controlador'); const f = P.kit[k.archivo]; if (!f) { mal.push(`controlador ${k.equipo}: kit/${k.archivo} no existe`); continue; }
    const st = variablesST(readFileSync(f, 'utf8')), esST = /\.(st|scl)$/.test(k.archivo), pal = esST ? st.palabras : new Set(readFileSync(f, 'utf8').match(/[A-Za-z_]\w*/g)), dichas = new Set();
    const nombres = (v, r) => { for (const x of v.match(/[A-Za-z_]\w*/g) || []) { if (PALABRAS_ST.test(x)) continue; if (!pal.has(x)) mal.push(`${r}: «${x}» no está en kit/${k.archivo}`); dichas.add(x); } };
    for (const s of C.senales.filter((x) => (x.en || C.controladores[0].equipo) === k.equipo)) {
      const r = `señal ${s.var || s.borne}`, c = N[s.cable]; if (!s.var && !s.fuera) mal.push(`${r}: no dice su nombre en el código (var) ni por qué no está (fuera)`); if (s.var) nombres(s.var, r);
      if (!['E', 'S'].includes(s.dir)) mal.push(`${r}: dir`); equipo(s.equipo, r); if (!c) mal.push(`${r}: el cable «${s.cable}» no existe`); else if (![c.de.e, c.a.e].includes(k.equipo)) mal.push(`${r}: ${s.cable} no llega a «${k.equipo}»`);
      if (esST && s.var && /^\w+$/.test(s.var) && (st.E.includes(s.var) || st.S.includes(s.var)) && !(s.dir === 'E' ? st.E : st.S).includes(s.var)) mal.push(`${r}: en el programa va en el otro sentido`);
    }
    for (const s of C.registros.filter((x) => (x.en || C.controladores[0].equipo) === k.equipo)) nombres(s.var, `registro ${s.var}`);
    for (const v of Object.keys(k.otras || {})) nombres(v, 'otras'); if (esST) for (const v of [...st.E, ...st.S]) if (!dichas.has(v)) mal.push(`kit/${k.archivo} usa «${v}» y el cableado no dice de dónde sale`);
  }
  for (const p of C.pruebas) for (const n of p.cables || []) if (!N[n]) mal.push(`prueba «${p.t[0]}»: el cable «${n}» no existe`);
  const probados = new Set(C.pruebas.flatMap((p) => p.cables || [])); for (const n in N) if (!probados.has(n)) mal.push(`cable ${n}: ninguna prueba lo comprueba`);
  return mal;
}

// ================================================================ los diagramas
const W = 400;
function hacerSvg({ esc, L }) {
  const partir = (s, n) => { const o = ['']; for (const p of s.split(' ')) { if (o.at(-1) && (o.at(-1) + ' ' + p).length > n) o.push(p); else o[o.length - 1] = o.at(-1) ? `${o.at(-1)} ${p}` : p; } return o; };
  const tx = (x, y, s, cl = '', a = '') => `<text x="${x}" y="${y}"${cl ? ` class="${cl}"` : ''}${a ? ` text-anchor="${a}"` : ''}>${esc(s)}</text>`;
  const li = (d, cl) => `<path d="${d}" class="ln ln-${cl}"/>`;
  const caja = (x, y, w, h, cl = '') => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="6" class="cj ${cl}"/>`;
  // el número del cable, que lleva a su renglón de la tabla
  const num = (n, x, y, cl) => { const w = 10 + n.length * 6.8; return `<a href="#c-${n.toLowerCase()}" aria-label="${esc(L.cable)} ${n}"><rect x="${x - w / 2}" y="${y - 8.5}" width="${w}" height="17" rx="5" class="et et-${cl}"/><text x="${x}" y="${y + 3.9}" text-anchor="middle" class="et-t">${n}</text></a>`; };
  const fusible = (x, y, cl) => `<g class="sm"><path d="M${x} ${y}H${x + 28}" class="ln ln-${cl}"/><rect x="${x + 4}" y="${y - 5.5}" width="20" height="11" rx="1.5" class="sm-r"/><path d="M${x + 4} ${y}H${x + 24}" class="sm-l"/></g>`;
  const termico = (x, y, cl) => `<g class="sm"><path d="M${x} ${y}h5M${x + 23} ${y}h5" class="ln ln-${cl}"/><path d="M${x + 5} ${y}L${x + 21} ${y - 9}M${x + 20.5} ${y - 3}l5 6m0 -6l-5 6" class="sm-l"/></g>`;
  const contacto = (x, y, cl, nc) => `<g class="sm"><path d="M${x} ${y}h6M${x + 22} ${y}h6" class="ln ln-${cl}"/><path d="M${x + 6} ${y}${nc ? `L${x + 24} ${y - 5}M${x + 22} ${y}V${y - 9}` : `L${x + 21} ${y - 8}`}" class="sm-l"/><circle cx="${x + 6}" cy="${y}" r="1.9" class="sm-p"/><circle cx="${x + 22}" cy="${y}" r="1.9" class="sm-p"/></g>`;
  const svg = (h, titulo, cuerpo) => `<svg viewBox="0 0 ${W} ${Math.ceil(h)}" role="img" aria-label="${esc(titulo)}" class="plano">${cuerpo}</svg>`;
  return { partir, tx, li, caja, num, fusible, termico, contacto, svg };
}

function hojas(P, { esc, T, V, l }) {
  const C = P.cableado, S = T.proyectos.cableado, G = hacerSvg({ esc, L: S }), { partir, tx, li, caja, num, fusible, termico, contacto, svg } = G, eq = C.equipos, N = Object.fromEntries(C.cables.map((c) => [c.n, c]));
  const val = (s) => s.replace(/\{([a-z0-9_]+)\}/g, (_, k) => V[k] ?? _), plano = (s) => val(s).replace(/[*`]/g, '');
  const corto = (id) => plano(l(eq[id].c || eq[id].n)), etq = (id) => eq[id].tag || '';
  const out = [];
  // 1 · de la nave a cada equipo: una barra que baja y un renglón por carga
  { let y = 8, o = ''; const fuentes = Object.fromEntries(C.cuentas.map((k) => [k.fuente, k])), XB = 162;
    o += caja(8, y, W - 16, 38, 'cj-f') + tx(18, y + 16, corto('nave'), 't') + tx(18, y + 31, val(l(C.nave.que)), 'm'); y += 38;
    const gen = C.nave.general; o += li(`M22 ${y}v12M22 ${y + 34}v14`, 'fuerza') + `<path d="M22 ${y + 34}L12 ${y + 15}" class="sm-l"/><circle cx="22" cy="${y + 12}" r="2.2" class="sm-p"/><circle cx="22" cy="${y + 34}" r="2.2" class="sm-p"/>` + tx(38, y + 20, corto(gen), 't') + tx(38, y + 35, etq(gen), 'm') + num(C.nave.cable, 372, y + 23, 'fuerza'); y += 48;
    const pintar = (de, xb, y0, cl) => { let yb = y0, ultimo = y0, s = ''; const rs = C.ramales.filter((r) => r.de === de).sort((a, b) => Number(a.cargas.some((g) => fuentes[g.equipo])) - Number(b.cargas.some((g) => fuentes[g.equipo])));
      for (const r of rs) { yb += 24; const y1 = yb, xf = xb + 8, xs = 92;
        s += (r.tipo === 'fusible' ? fusible : termico)(xf, y1, cl) + li(`M${xb} ${y1}H${xf}`, cl) + `<circle cx="${xb}" cy="${y1}" r="2.6" class="pt pt-${cl}"/>` + tx(xb + 7, y1 - 11, `${r.id} ${V[r.prot].replace(/ (de|curva).*/, '')}`, 'f') + li(`M${xf + 28} ${y1}H${xs}`, cl); ultimo = y1; let ym = y1;
        r.cargas.forEach((g, i) => { const yy = yb, k = N[g.cable].clase === 'seguridad' ? 'seguridad' : cl; if (i) s += li(`M${xs} ${ym}V${yy}`, cl); ym = yy;
          s += g.por ? li(`M${xs} ${yy}H${xs + 4}`, cl) + contacto(xs + 4, yy, k, g.cerrado) + tx(xs + 18, yy + 15, etq(g.por), 'f', 'middle') + li(`M${xs + 32} ${yy}H${XB}`, k) : li(`M${xs} ${yy}H${XB}`, cl);
          s += num(g.cable, 143, yy, k) + caja(XB, yy - 17, W - 8 - XB, 34, fuentes[g.equipo] ? 'cj-f' : '') + tx(XB + 9, yy - 3, corto(g.equipo), 't') + tx(XB + 9, yy + 11.5, [etq(g.equipo), g.por_n > 1 ? `${g.por_n} × ${V[g.i]}` : V[g.i]].filter(Boolean).join(' · '), 'm'); yb += 42;
          if (fuentes[g.equipo]) { const x2 = 40, y2 = yy + 17; s += li(`M${XB + 14} ${y2}V${y2 + 13}H${x2}V${y2 + 36}`, 'mando') + tx(x2 + 7, y2 + 27, val(l(fuentes[g.equipo].barra)), 'f'); const [ss, yf] = pintar(g.equipo, x2, y2 + 35, 'mando'); s += ss; yb = yf + 6; }
        }); yb -= 18; }
      return [li(`M${xb} ${y0}V${ultimo}`, cl) + s, yb + 18]; };
    const [s, y2] = pintar('nave', 22, y, 'fuerza'); o += s; out.push({ id: 'corriente', svg: svg(y2, S.hojas.corriente.t, o) }); }
  // renglones: de un lado los equipos, del otro la regleta del PLC o del relé (barra), o equipo contra equipo
  const renglones = (id, filas, barra) => { if (!filas.length) return; let y = 8, o = '', ini = 8; const xi = [8, barra && barra.lado === 'izq' ? 168 : 150], xd = [barra && barra.lado === 'der' ? 232 : 250, W - 8];
    if (barra) y += 30; const cuerpo = filas.map((f) => { const iz = partir(f.izq, barra && barra.lado === 'izq' && !barra.parte ? 99 : 18), de = partir(f.der, barra && barra.lado === 'der' && !barra.parte ? 99 : 18), h = Math.max(30, 13 + 15 * Math.max(iz.length, de.length) + (f.izq2 || f.der2 ? 12 : 0)), ym = y + h / 2; let s = '';
      const lado = (x, ls, sub, esBarra) => { const n = ls.length + (sub ? 1 : 0), y0 = ym - (n * 14) / 2 + 10.5; return (esBarra ? '' : caja(x[0], y, x[1] - x[0], h)) + ls.map((t, i) => tx(x[0] + 9, y0 + i * 14, t, esBarra ? 'c' : 't')).join('') + (sub ? tx(x[0] + 9, y0 + ls.length * 14, sub, 'm') : ''); };
      s += lado(xi, iz, f.izq2, barra && barra.lado === 'izq') + lado(xd, de, f.der2, barra && barra.lado === 'der');
      const a = f.vuelta ? xd[0] : xi[1], b = f.vuelta ? xi[1] : xd[0], d = f.vuelta ? -1 : 1, off = f.doble ? 3 : 0;
      s += (f.doble ? li(`M${a} ${ym - 3}H${b}`, f.clase) + li(`M${a} ${ym + 3}H${b}`, f.clase) : li(`M${a} ${ym}H${b}`, f.clase)) + (f.dos === 'nada' ? '' : (f.dos ? `<path d="M${a} ${ym}l${8 * d} -4.5v9z" class="fl fl-${f.clase}"/>` : '') + `<path d="M${b} ${ym}l${-8 * d} ${-4.5 - off}v${9 + 2 * off}z" class="fl fl-${f.clase}"/>`) + num(f.n, (a + b) / 2 - 3 * d, ym, f.clase); y += h + 8; return s; }).join('');
    if (barra) o += caja(barra.lado === 'izq' ? xi[0] : xd[0], ini, barra.lado === 'izq' ? xi[1] - xi[0] : xd[1] - xd[0], y - ini, 'cj-p') + tx((barra.lado === 'izq' ? xi[0] : xd[0]) + 9, 28, barra.txt, 't');
    out.push({ id, svg: svg(y + 2, S.hojas[id].t, o + cuerpo) }); };
  // 2 · la seguridad: lo que entra al relé y lo que el relé corta
  const rele = C.seguridad && C.seguridad.rele;
  if (rele) { const cs = C.cables.filter((c) => c.clase === 'seguridad'), f = (c, ent) => ({ izq: ent ? corto(c.de.e) : plano(l(c.de.b)), der: ent ? plano(l(c.a.b)) : c.corta ? plano(l(c.corta)) : corto(c.a.e), izq2: '', der2: '', n: c.n, clase: 'seguridad', doble: c.canales === 2 });
    renglones('seguridad_e', cs.filter((c) => c.a.e === rele).map((c) => f(c, true)), { lado: 'der', txt: corto(rele), parte: true }); renglones('seguridad_s', cs.filter((c) => c.de.e === rele).map((c) => f(c, false)), { lado: 'izq', txt: corto(rele), parte: true }); }
  // 3 y 4 · las entradas y las salidas de cada controlador
  for (const [i, k] of C.controladores.entries()) for (const dir of ['E', 'S']) renglones(`${dir === 'E' ? 'entradas' : 'salidas'}${i ? '_b' : ''}`, C.senales.filter((s) => s.dir === dir && (s.en || C.controladores[0].equipo) === k.equipo).map((s) => ({ [dir === 'E' ? 'izq' : 'der']: plano(l(s.quien || eq[s.equipo].c || eq[s.equipo].n)), [dir === 'E' ? 'der' : 'izq']: s.var || S.sin_var, [dir === 'E' ? 'der2' : 'izq2']: plano(l(s.borne)), n: s.cable, clase: N[s.cable].clase === 'seguridad' ? 'seguridad' : 'senal' })), { lado: dir === 'E' ? 'der' : 'izq', txt: corto(k.equipo) });
  // 5 · lo que no pasa por el PLC: disparos, red y video
  const plcs = new Set(C.controladores.map((k) => k.equipo));
  renglones('directo', C.cables.filter((c) => c.clase === 'dato' || (c.clase === 'senal' && !plcs.has(c.de.e) && !plcs.has(c.a.e))).map((c) => ({ izq: corto(c.de.e), der: corto(c.a.e), izq2: '', der2: '', n: c.n, clase: c.clase, dos: c.clase === 'dato' && c.ida_y_vuelta })));
  // 6 · la tierra
  renglones('tierra', C.cables.filter((c) => c.clase === 'tierra').map((c) => ({ izq: corto(c.de.e), der: corto(c.a.e), n: c.n, clase: 'tierra', dos: 'nada' })));
  return out;
}

// ================================================================ la página
export function paginaCableado(P, c) {
  const { LANG, T, esc, crearTexto, globos, pie, pagina, errores } = c, t = P[LANG], C = P.cableado, S = T.proyectos.cableado, donde = `proyectos/${P.id}/cableado (${LANG})`; if (!t || !C) return '';
  const l = (x) => (Array.isArray(x) ? x[LANG === 'en' ? 1 : 0] : x), H = P.cabH, V = Object.fromEntries(Object.values(H).map((h) => [h.id, LANG === 'en' && h.valor_en !== undefined ? h.valor_en : h.valor]));
  const usados = new Set(), { inline } = crearTexto(V, usados, donde), x = (s) => inline(l(s)), eq = C.equipos, N = Object.fromEntries(C.cables.map((k) => [k.n, k]));
  const nombre = (id) => `${x(eq[id].n)}${eq[id].tag ? ` <code class="cab-tag">${esc(eq[id].tag)}</code>` : ''}`, ref = (n) => `<a class="cab-n cab-n--${N[n].clase}" href="#c-${n.toLowerCase()}">${n}</a>`;
  const color = (id) => { const k = P.cabColores[id]; return `<span class="cab-hilo"><i style="background:${k.css}" aria-hidden="true"></i>${esc(l(k.n))}</span>`; };
  const amp = (n) => `${n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 3 })} A`;
  const dibujos = hojas(P, { esc, T, V, l });
  const celda = (k, h) => `<td data-l="${esc(S.col[k])}">${h}</td>`;
  const renglon = (k) => `<tr id="c-${k.n.toLowerCase()}"><th scope="row"><span class="cab-n cab-n--${k.clase}">${k.n}</span></th>${celda('va', `<p><b>${nombre(k.de.e)}</b> <small>${x(k.de.b)}</small></p><p class="cab-a"><b>${nombre(k.a.e)}</b> <small>${x(k.a.b)}</small></p>`)}${celda('lleva', `<p>${x(k.lleva)}</p>${k.nota ? `<p class="cab-nota">${x(k.nota)}</p>` : ''}`)}${celda('cable', `<p>${x(k.cable)}</p>${k.calibre ? `<p><b>${esc(V[k.calibre])}</b></p>` : ''}${k.conector && k.hilos && k.hilos.length ? `<p>${x(k.conector)}</p>` : ''}${k.malla ? `<p><b>${esc(S.malla)}</b> ${x(k.malla)}</p>` : ''}${k.sin_escena ? `<p class="cab-nota">${x(k.sin_escena)}</p>` : ''}`)}${celda('hilos', k.hilos && k.hilos.length ? `<ul class="cab-hilos">${k.hilos.map((h) => `<li>${color(h.c)}<span><code>${esc(l(h.de))}</code> → <code>${esc(l(h.a))}</code></span><small>${x(h.lleva)}</small></li>`).join('')}</ul>` : `<p>${x(k.conector)}</p>`)}</tr>`;
  const tabla = CLASES.map((cl) => { const cs = C.cables.filter((k) => k.clase === cl); return cs.length ? `<tbody><tr class="cab-grupo"><th colspan="5" scope="rowgroup"><span class="cab-pt cab-pt--${cl}" aria-hidden="true"></span>${esc(S.clases[cl])}</th></tr>${cs.map(renglon).join('')}</tbody>` : ''; }).join('');
  const io = (k, i) => ['E', 'S'].map((d) => { const s = C.senales.filter((q) => q.dir === d && (q.en || C.controladores[0].equipo) === k.equipo); return s.length ? `<h3>${esc(S[d === 'E' ? 'entradas' : 'salidas'])}: ${x(eq[k.equipo].n)}</h3><div class="cab-tabla"><table class="cab-t"><thead><tr><th>${esc(S.io.nombre)}</th><th>${esc(S.io.borne)}</th><th>${esc(S.io.equipo)}</th><th>${esc(S.io.estado)}</th><th>${esc(S.col.n)}</th></tr></thead><tbody>${s.map((q) => `<tr><th scope="row">${q.var ? `<code>${esc(q.var)}</code>` : `<span class="cab-nota">${x(q.fuera)}</span>`}</th><td data-l="${esc(S.io.borne)}">${x(q.borne)}</td><td data-l="${esc(S.io.equipo)}">${q.quien ? x(q.quien) : nombre(q.equipo)}</td><td data-l="${esc(S.io.estado)}">${x(q.estado)}</td><td data-l="${esc(S.col.n)}">${ref(q.cable)}</td></tr>`).join('')}</tbody></table></div>` : ''; }).join('');
  const otras = C.controladores.flatMap((k) => Object.entries(k.otras || {}));
  const cuentas = C.cuentas.map((k) => { const rs = C.ramales.filter((r) => r.de === k.fuente), suma = (r) => r.cargas.reduce((a, g) => a + H[g.i].n * (g.por_n || 1), 0), tot = H[k.total].n, cap = H[k.capacidad].n;
    return `<h3>${nombre(k.fuente)}</h3><div class="cab-tabla"><table class="cab-t cab-t--suma"><thead><tr><th>${esc(S.cuenta.ramal)}</th><th>${esc(S.cuenta.prot)}</th><th>${esc(S.cuenta.cargas)}</th><th>${esc(S.cuenta.suma)}</th></tr></thead><tbody>${rs.map((r) => `<tr><th scope="row"><code>${esc(r.id)}</code></th><td data-l="${esc(S.cuenta.prot)}">${esc(V[r.prot])}</td><td data-l="${esc(S.cuenta.cargas)}"><ul>${r.cargas.map((g) => `<li>${x(eq[g.equipo].n)}: <b>${g.por_n > 1 ? `${g.por_n} × ` : ''}${esc(V[g.i])}</b>${H[g.i].supuesto ? ` <em class="cab-sup">${esc(S.supuesto)}</em>` : ''}</li>`).join('')}</ul></td><td data-l="${esc(S.cuenta.suma)}">${amp(suma(r))}</td></tr>`).join('')}</tbody><tfoot><tr><th colspan="3" scope="row">${esc(S.cuenta.total)}</th><td data-l="${esc(S.cuenta.total)}">${esc(V[k.total])}</td></tr></tfoot></table></div><div class="cab-barra" role="img" aria-label="${esc(S.cuenta.aria.replace('{t}', V[k.total]).replace('{c}', V[k.capacidad]))}">${rs.map((r) => `<i style="width:${((100 * suma(r)) / cap).toFixed(2)}%" title="${esc(r.id)}"></i>`).join('')}</div><p class="cab-barra__p"><span>${esc(S.cuenta.usa)} <b>${esc(V[k.total])}</b> (${Math.round((100 * tot) / cap)} %)</span><span>${esc(S.cuenta.da)} <b>${esc(V[k.capacidad])}</b></span><span>${esc(S.cuenta.queda)} <b>${esc(V[k.margen])}</b></span></p>${(k.nota ? [k.nota] : []).map((n) => `<p>${x(n)}</p>`).join('')}`; }).join('');
  const nave = C.ramales.filter((r) => r.de === 'nave');
  const prueba = (cuando) => { const ps = C.pruebas.filter((p) => p.cuando === cuando); return ps.length ? `<h3>${esc(S.pruebas[cuando])}</h3><ol class="cab-pruebas">${ps.map((p) => `<li><h4>${x(p.t)}</h4><p>${x(p.mide)}</p><p class="proy-ok"><b>${esc(T.proyectos.comprueba)}</b> ${x(p.debe)}</p>${(p.cables || []).length ? `<p class="cab-refs">${p.cables.map(ref).join(' ')}</p>` : ''}</li>`).join('')}</ol>` : ''; };
  // los números que usa esta página, con su respaldo
  const idsEn = new Set([...JSON.stringify([C, S]).matchAll(/\{([a-z0-9_]+)\}/g)].map((m) => m[1]).filter((k) => H[k])); for (const r of C.ramales) { idsEn.add(r.prot); r.cargas.forEach((g) => idsEn.add(g.i)); } for (const k of C.cuentas) [k.total, k.capacidad, k.margen].forEach((i) => idsEn.add(i)); for (const k of C.cables) if (k.calibre) { idsEn.add(k.calibre); const a = `awg${H[k.calibre].n}_max`; if (H[a]) idsEn.add(a); }
  const hs = [...idsEn].map((i) => H[i]), que = (h) => esc(LANG === 'en' ? h.que_en : h.que), fu = hs.filter((h) => h.url), cu = hs.filter((h) => h.calculo), su = hs.filter((h) => h.supuesto);
  const seccion = (id, ti, html, sub = '', antes = '') => `<section class="seccion cab-s" id="${id}"><h2>${esc(ti)}</h2>${sub ? `<p>${inline(sub)}</p>` : ''}${antes}${html}</section>`;
  const cg = C.ramales.flatMap((r) => r.cargas), leyenda = `<div class="cab-ley">${S.leyenda.filter((q) => ({ doble: C.seguridad, contacto: cg.some((g) => g.por), cerrado: cg.some((g) => g.cerrado) })[q.s] ?? !['doble', 'contacto', 'cerrado'].includes(q.s)).map((q) => `<div><svg viewBox="0 0 64 34" aria-hidden="true" class="plano">${{ fusible: '<path d="M4 17H60" class="ln ln-mando"/><rect x="18" y="10" width="28" height="14" rx="2" class="sm-r"/><path d="M18 17H46" class="sm-l"/>', termico: '<path d="M4 17H18M44 17H60" class="ln ln-fuerza"/><path d="M18 17L40 5M39 13l7 8m0-8l-7 8" class="sm-l"/>', contacto: '<path d="M4 20H20M44 20H60" class="ln ln-seguridad"/><path d="M20 20L42 8" class="sm-l"/><circle cx="20" cy="20" r="2.4" class="sm-p"/><circle cx="44" cy="20" r="2.4" class="sm-p"/>', cerrado: '<path d="M4 20H20M44 20H60" class="ln ln-seguridad"/><path d="M20 20L48 13M44 20V8" class="sm-l"/><circle cx="20" cy="20" r="2.4" class="sm-p"/><circle cx="44" cy="20" r="2.4" class="sm-p"/>', numero: '<path d="M2 17H62" class="ln ln-senal"/><rect x="14" y="7" width="36" height="20" rx="5" class="et et-senal"/><text x="32" y="21" text-anchor="middle" class="et-t">W12</text>', doble: '<path d="M4 13H60M4 21H60" class="ln ln-seguridad"/>', flecha: '<path d="M4 17H50" class="ln ln-senal"/><path d="M60 17l-12-6v12z" class="fl fl-senal"/>' }[q.s]}</svg><p><b>${esc(q.t)}.</b> ${inline(q.q)}</p></div>`).join('')}</div><ul class="cab-colores">${CLASES.filter((k) => C.cables.some((q) => q.clase === k)).map((k) => `<li><span class="cab-pt cab-pt--${k}" aria-hidden="true"></span>${esc(S.clases[k])}</li>`).join('')}</ul>`;
  const contenido = `<div class="cab" style="--proy:${esc(P.es.acento)}">
<section class="portada__cab"><div><p class="eyebrow"><a href="/proyectos/${P.id}/#plano">← ${inline(t.titulo)}</a></p><h1>${esc(S.titulo)}</h1><p class="bajada">${x(C.bajada)}</p></div></section>
<nav class="cab-nav" aria-label="${esc(S.partes_aria)}">${[['diagramas', S.diagramas], ['cables', S.cables], ['senales', S.senales], ['cuenta', S.cuenta.titulo], ['pruebas', S.pruebas.titulo], ['depende', S.depende]].map(([a, b]) => `<a href="#${a}">${esc(b)}</a>`).join('')}</nav>
<p class="proy-ojo"><b>${esc(T.proyectos.seguridad)}</b> ${inline(S.aviso)}</p>
${seccion('leer', S.leer, leyenda, S.leer_l)}
<section class="cab-s" id="diagramas"><h2>${esc(S.diagramas)}</h2><p>${inline(C.seguridad ? S.diagramas_l : S.diagramas_sin)}</p><div class="cab-hojas">${dibujos.map((d, i) => `<figure class="cab-hoja" id="hoja-${d.id.replace('_', '-')}"><figcaption><b>${i + 1}. ${esc(S.hojas[d.id].t)}</b><span>${inline(S.hojas[d.id].q)}</span></figcaption>${d.svg}</figure>`).join('')}</div></section>
${seccion('cables', S.cables, `<div class="cab-tabla"><table class="cab-t cab-t--cables"><thead><tr><th>${esc(S.col.n)}</th><th>${esc(S.col.va)}</th><th>${esc(S.col.lleva)}</th><th>${esc(S.col.cable)}</th><th>${esc(S.col.hilos)}</th></tr></thead>${tabla}</table></div>`, S.cables_l, `<details class="cab-reglas" open><summary>${esc(S.reglas)}</summary><ul class="proy-lista">${S.reglas_l.map((r) => `<li>${inline(r)}</li>`).join('')}</ul></details>`)}
${seccion('senales', S.senales, `${C.controladores.map(io).join('')}${C.registros.length ? `<h3>${esc(S.registros)}</h3><p>${inline(S.registros_l)}</p><div class="cab-tabla"><table class="cab-t"><thead><tr><th>${esc(S.io.nombre)}</th><th>${esc(S.io.escribe)}</th><th>${esc(S.io.lee)}</th><th>${esc(S.io.donde)}</th><th>${esc(S.io.que)}</th></tr></thead><tbody>${C.registros.map((r) => `<tr><th scope="row"><code>${esc(r.var)}</code></th><td data-l="${esc(S.io.escribe)}">${x(eq[r.de].n)}</td><td data-l="${esc(S.io.lee)}">${x(eq[r.a].n)}</td><td data-l="${esc(S.io.donde)}">${x(r.donde)}</td><td data-l="${esc(S.io.que)}">${x(r.que)}</td></tr>`).join('')}</tbody></table></div>` : ''}${otras.length ? `<h3>${esc(S.otras)}</h3><ul class="proy-lista">${otras.map(([k, v]) => `<li><code>${esc(k)}</code>: ${x(v)}</li>`).join('')}</ul>` : ''}`, S.senales_l)}
${seccion('cuenta', S.cuenta.titulo, `${cuentas}<h3>${esc(S.cuenta.nave)}</h3><div class="cab-tabla"><table class="cab-t"><thead><tr><th>${esc(S.cuenta.ramal)}</th><th>${esc(S.cuenta.prot)}</th><th>${esc(S.cuenta.cargas)}</th></tr></thead><tbody>${nave.map((r) => `<tr><th scope="row"><code>${esc(r.id)}</code></th><td data-l="${esc(S.cuenta.prot)}">${esc(V[r.prot])}</td><td data-l="${esc(S.cuenta.cargas)}">${r.cargas.map((g) => `${x(eq[g.equipo].n)}: <b>${esc(V[g.i])}</b>${H[g.i].supuesto ? ` <em class="cab-sup">${esc(S.supuesto)}</em>` : ''}`).join('<br>')}</td></tr>`).join('')}</tbody></table></div>${(C.notas_cuenta || []).map((n) => `<p>${x(n)}</p>`).join('')}<p>${inline(S.cuenta.corto)}</p>`, S.cuenta.l)}
${seccion('pruebas', S.pruebas.titulo, `${prueba('sin')}${prueba('con')}`, S.pruebas.l)}
${seccion('depende', S.depende, `<ul class="proy-lista">${C.depende.map((d) => `<li>${x(d)}</li>`).join('')}</ul>`, S.depende_l)}
<details class="seccion"><summary>${esc(T.proyectos.fuentes.replace('{n}', fu.length))}</summary><ul class="proy-fuentes">${fu.map((h) => `<li>${que(h)}: <b>${esc(V[h.id])}</b>. <a href="${esc(h.url)}" rel="noopener">${esc(h.fuente)}</a> <small>${esc(h.fecha)}</small></li>`).join('')}</ul>${cu.length ? `<h3>${esc(T.proyectos.cuentas)}</h3><ul class="proy-fuentes">${cu.map((h) => `<li>${que(h)}: <b>${esc(V[h.id])}</b>. ${esc(LANG === 'en' ? h.calculo_en || h.calculo : h.calculo)}</li>`).join('')}</ul>` : ''}</details>
${su.length ? seccion('supuestos', T.proyectos.supuestos, `<ul class="proy-fuentes">${su.map((h) => `<li>${que(h)}: <b>${esc(V[h.id])}</b></li>`).join('')}</ul>`) : ''}
<p><a class="btn btn--primario" href="/proyectos/${P.id}/#p-armado">${esc(S.volver)}</a></p>
${pie(inline)}${globos(usados)}</div>`;
  if (!dibujos.length) errores.push(`${donde}: sin diagramas`);
  return pagina({ path: `/proyectos/${P.id}/cableado/`, title: `${S.titulo}: ${t.titulo} · ${T.sitio.nombre}`, desc: l(C.desc), contenido });
}

// la tarjeta de la página del proyecto: tres números y el enlace al plano
export function resumenCableado(P, { LANG, T, esc, inline }) {
  const C = P.cableado, S = T.proyectos.cableado, l = (x) => (Array.isArray(x) ? x[LANG === 'en' ? 1 : 0] : x), V = (id) => { const h = P.cabH[id]; return LANG === 'en' && h.valor_en !== undefined ? h.valor_en : h.valor; };
  const k = C.cuentas[0], dato = (n, t) => `<div><dt>${esc(t)}</dt><dd>${esc(String(n).replace(/ (?=A\b)/g, '\u00a0'))}</dd></div>`;
  return `<p>${inline(l(C.resumen).replace(/\{([a-z0-9_]+)\}/g, (m, i) => (P.cabH[i] ? V(i) : m)))}</p><dl class="proy-datos">${dato(C.cables.length, S.res.cables)}${dato(C.senales.length, S.res.senales)}${dato(LANG === 'en' ? `${V(k.total)} of ${V(k.capacidad)}` : `${V(k.total)} de ${V(k.capacidad)}`, S.res.corriente)}</dl><p><a class="btn btn--primario cab-ir" href="/proyectos/${P.id}/cableado/">${esc(S.abrir)} →</a></p>`;
}

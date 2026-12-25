// Los tres paneles de la derecha: la foto, la lupa y el perfil. Dibujan lo que mandó tu programa, sin arreglarle nada.
const VERDE = '#4dffa6', REAL = 'rgba(207,224,255,.85)', MONO = 'ui-monospace, "SF Mono", Menlo, monospace';

function lienzo(c) {
  const x = c.getContext('2d'); let w = 0, h = 0;
  const medir = () => { const r = c.getBoundingClientRect(), d = Math.min(2, devicePixelRatio || 1); if (!r.width) return false; if (c.width !== Math.round(r.width * d) || c.height !== Math.round(r.height * d)) { c.width = Math.round(r.width * d); c.height = Math.round(r.height * d); } w = r.width; h = r.height; x.setTransform(d, 0, 0, d, 0, 0); return true; };
  return { x, listo: medir, get w() { return w; }, get h() { return h; } };
}
const letra = (x, s, a, b, t = 11, col = '#9fb0e6', al = 'left', peso = 600) => { x.font = `${peso} ${t}px ${MONO}`; x.fillStyle = col; x.textAlign = al; x.textBaseline = 'middle'; x.fillText(s, a, b); };
// el rojo de la imagen del sensor, aclarado para que se vea lo tenue; blanco = píxel lleno
const TONO = new Uint8ClampedArray(256 * 3); for (let v = 0; v < 256; v++) { const w = 255 * (v / 255) ** 0.42, lleno = v > 250; TONO.set([w * 1.06, w * (lleno ? 1 : 0.3), w * (lleno ? 1 : 0.24)], v * 3); }
function aImagen(px, w, h) { const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d'), d = x.createImageData(w, h); for (let i = 0; i < w * h; i++) { const v = px[i] * 3; d.data[i * 4] = TONO[v]; d.data[i * 4 + 1] = TONO[v + 1]; d.data[i * 4 + 2] = TONO[v + 2]; d.data[i * 4 + 3] = 255; } x.putImageData(d, 0, 0); return c; }

export function crearPaneles({ foto, lupa, perfil }) {
  const F = lienzo(foto), L = lienzo(lupa), P = lienzo(perfil); let centro = 80, y0 = -2.5, y1 = 3.5, ultima = null;

  function pintaFoto(t) {
    if (!t.img || !F.listo()) return; const { x, w, h } = F, W = t.columnas / 2, H = t.altas; x.imageSmoothingEnabled = true; x.drawImage(aImagen(t.img, W, H), 0, 0, w, h);
    if (t.linea) { x.fillStyle = VERDE; const salto = Math.round((W / w) * 11); for (let i = salto >> 1; i < t.linea.length; i += salto) { const f = t.linea[i]; if (!Number.isFinite(f)) continue; x.beginPath(); x.arc(((i + 0.25) / W) * w, ((f + 0.5) / H) * h, 1.9, 0, 7); x.fill(); } }      // con huecos entre punto y punto, para que se vea la luz de abajo
    if (t.lupa) { const a = (t.lupa.col / t.columnas) * w, b = (t.lupa.ancho / t.columnas) * w, m = ((centro + 0.5) / H) * h; x.strokeStyle = '#ffc24d'; x.lineWidth = 1.5; x.strokeRect(a, m - (10 / H) * h, b, (20 / H) * h); }
  }

  const ALTAS = 20;
  function pintaLupa(t) {
    if (!t.lupa || !L.listo()) return; const { x, w, h } = L, { ancho, img, linea } = t.lupa, H = t.altas, bien = linea ? [...linea].filter(Number.isFinite).sort((a, b) => a - b) : [];
    let m = bien.length > 8 ? bien[bien.length >> 1] : null; if (m === null) { let mejor = 0; for (let i = 0; i < img.length; i++) if (img[i] > mejor) { mejor = img[i]; m = Math.floor(i / ancho); } } if (m !== null) centro += (m - centro) * (Math.abs(m - centro) > 5 ? 1 : 0.25);
    const r0 = Math.round(centro) - ALTAS / 2, cw = w / ancho, ch = h / ALTAS; x.fillStyle = '#02040c'; x.fillRect(0, 0, w, h);
    for (let r = 0; r < ALTAS; r++) for (let i = 0; i < ancho; i++) { const q = r0 + r; if (q < 0 || q >= H) continue; const v = img[q * ancho + i] * 3; x.fillStyle = `rgb(${TONO[v]},${TONO[v + 1]},${TONO[v + 2]})`; x.fillRect(i * cw, r * ch, cw - 0.7, ch - 0.7); }
    if (!linea) return; const Y = (f) => (f - r0 + 0.5) * ch, X = (i) => (i + 0.5) * cw; x.lineWidth = 2; x.strokeStyle = VERDE; x.beginPath(); let abre = true; for (let i = 0; i < ancho; i++) { if (!Number.isFinite(linea[i])) { abre = true; continue; } abre ? x.moveTo(X(i), Y(linea[i])) : x.lineTo(X(i), Y(linea[i])); abre = false; } x.stroke();
    for (let i = 0; i < ancho; i++) if (Number.isFinite(linea[i])) { x.beginPath(); x.arc(X(i), Y(linea[i]), 2.6, 0, 7); x.fillStyle = VERDE; x.fill(); x.lineWidth = 1; x.strokeStyle = '#04130c'; x.stroke(); }
  }

  // regresa a cuántos mm de la pieza real queda el 95 % de tus puntos, o null
  function pintaPerfil(t, real) {
    if (!t.perfil || !P.listo()) return null; const { x, w, h } = P, { y, z } = t.perfil, zz = [...z].filter(Number.isFinite).sort((a, b) => a - b), lo = zz.length ? zz[Math.floor(zz.length * 0.02)] : 0, hi = zz.length ? zz[Math.floor(zz.length * 0.98)] : 0;
    const q0 = Math.min(-2.5, Math.floor(lo - 0.6)), q1 = Math.max(3.5, Math.ceil(hi + 0.6)); y0 += (q0 - y0) * 0.3; y1 += (q1 - y1) * 0.3;
    const X = (v) => w / 2 + (v / 34) * (w / 2), Y = (v) => h - 14 - ((v - y0) / (y1 - y0)) * (h - 20); x.fillStyle = '#04081a'; x.fillRect(0, 0, w, h);
    x.lineWidth = 1; for (let v = Math.ceil(y0); v <= y1; v++) { if ((y1 - y0) > 12 && v % 2) continue; x.strokeStyle = v === 0 ? 'rgba(130,160,255,.5)' : 'rgba(130,160,255,.14)'; x.beginPath(); x.moveTo(0, Y(v)); x.lineTo(w, Y(v)); x.stroke(); letra(x, `${v}`, 5, Y(v) - 6, 10); } for (let v = -30; v <= 30; v += 10) { x.strokeStyle = 'rgba(130,160,255,.14)'; x.beginPath(); x.moveTo(X(v), 0); x.lineTo(X(v), h - 13); x.stroke(); letra(x, `${v}`, X(v), h - 6, 10, '#9fb0e6', 'center'); }
    const traza = (f, col, g, raya) => { x.beginPath(); x.setLineDash(raya); let abre = true; for (const [a, b] of f) { if (!Number.isFinite(b) || !Number.isFinite(a)) { abre = true; continue; } abre ? x.moveTo(X(a), Y(b)) : x.lineTo(X(a), Y(b)); abre = false; } x.strokeStyle = col; x.lineWidth = g; x.lineJoin = 'round'; x.stroke(); x.setLineDash([]); };
    traza(Array.from(y, (a, i) => [a, z[i]]), VERDE, 2.2, []); let sep = null;
    if (real) { const f = []; for (let a = -33.5; a <= 33.5; a += 0.25) f.push([a, real(a)]); traza(f, REAL, 1.4, [5, 4]); const d = []; for (let i = 0; i < y.length; i++) if (Number.isFinite(z[i])) d.push(Math.abs(z[i] - real(y[i]))); d.sort((a, b) => a - b); if (d.length) sep = d[Math.floor(d.length * 0.95)]; }
    return sep;
  }
  return { pinta(t, real) { ultima = [t, real]; pintaLupa(t); pintaFoto(t); return pintaPerfil(t, real); }, otra() { if (ultima) this.pinta(...ultima); }, limpia() { ultima = null; for (const C of [F, L, P]) if (C.listo()) { C.x.fillStyle = '#04081a'; C.x.fillRect(0, 0, C.w, C.h); } } };
}

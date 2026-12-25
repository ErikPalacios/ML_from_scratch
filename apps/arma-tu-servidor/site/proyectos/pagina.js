// La página de un proyecto de visión: la escena se queda fija y cada tarjeta que lees le dice qué enseñar (data-escena).
// «Juega con los números» corre motor/proyectos/<id>.mjs y le pasa el resultado a la escena. Sin WebGL queda la imagen.
const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
const D = JSON.parse($('#proyecto-datos').textContent), caja = $('#escena');
const quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;
const [{ crearProyecto3D }, escenaMod, motor] = await Promise.all([import(new URL('./motor.js', import.meta.url)), import(new URL(`./${D.id}.js`, import.meta.url)), import(new URL(`../motor/proyectos/${D.id}.mjs`, import.meta.url))]).catch((e) => { console.error(e); return [{}, null, null]; });

let E3 = null;
try { if (escenaMod) { E3 = crearProyecto3D(caja, escenaMod, { nombres: D.nombres, quieto, alTocar: (id) => marcarPieza(id) }); caja.classList.add('is-viva'); } } catch (e) { console.warn('sin escena 3D:', e); caja.classList.add('is-sin3d'); }

// ---------------------------------------------------------------- la tarjeta que se lee manda en la escena
const tarjetas = $$('.proy-t[data-escena]'), leer = new Map(tarjetas.map((t) => { const e = JSON.parse(t.dataset.escena); if (e.puestas) e.puestas = new Set(e.puestas); return [t, e]; }));
let activa = null, despiece = false; const bDesp = $('[data-despiece]'), paso = $('[data-paso]');
function activar(t, animar = true) {
  if (!t || t === activa) return; if (activa) activa.classList.remove('is-activa'); activa = t; t.classList.add('is-activa');
  paso.textContent = `${tarjetas.indexOf(t) + 1} ${D.textos.de} ${tarjetas.length}`; ponDesp(false);
  if (E3) E3.mostrar(leer.get(t), animar);
  $$('.proy__nav a').forEach((a) => { const c = document.getElementById(a.hash.slice(1)); a.toggleAttribute('aria-current', !!c && !!(c.compareDocumentPosition(t) & 4) && !$$('.proy__nav a').some((b) => { const d = document.getElementById(b.hash.slice(1)); return d !== c && (c.compareDocumentPosition(d) & 4) && (d.compareDocumentPosition(t) & 4); })); });
  const nav = $('.proy__nav'), aqui = $('.proy__nav a[aria-current]'); nav.scrollLeft = aqui ? aqui.offsetLeft - (nav.clientWidth - aqui.offsetWidth) / 2 : 0;
}
function ponDesp(si) { despiece = si; bDesp.setAttribute('aria-pressed', String(si)); }
const angosta = () => matchMedia('(max-width: 899px)').matches;
function cual() { const alto = caja.getBoundingClientRect(), y = angosta() ? alto.bottom + (innerHeight - alto.bottom) * 0.35 : innerHeight * 0.42; let m = null; for (const t of tarjetas) { const r = t.getBoundingClientRect(); if (r.top <= y) m = t; else break; } activar(m || tarjetas[0]); }
let pend = 0; addEventListener('scroll', () => { if (!pend) pend = requestAnimationFrame(() => { pend = 0; cual(); }); }, { passive: true }); addEventListener('resize', cual); cual();
const ir = (d) => { const t = tarjetas[Math.max(0, Math.min(tarjetas.length - 1, tarjetas.indexOf(activa) + d))]; t.scrollIntoView({ behavior: quieto ? 'auto' : 'smooth', block: 'start' }); };
const boton = (s, f) => { const b = $(s); b.disabled = false; b.addEventListener('click', f); };
boton('[data-anterior]', () => ir(-1)); boton('[data-siguiente]', () => ir(1));
if (E3) { boton('[data-centrar]', () => E3.vista(leer.get(activa).vista || E3.vistas[0]));
  boton('[data-despiece]', () => { const si = !despiece; ponDesp(si); const e = leer.get(activa); E3.mostrar(si ? { ...e, modo: 'despiece', vista: (leer.get($('#piezas')) || {}).vista || e.vista } : e); }); }
function marcarPieza(id) { $$('[data-pieza]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.pieza === id))); }
$$('[data-pieza]').forEach((b) => { if (!E3 || !E3.piezas.includes(b.dataset.pieza)) return; b.disabled = false; b.addEventListener('click', () => { E3.elegir(b.dataset.pieza); marcarPieza(b.dataset.pieza); }); });

// ---------------------------------------------------------------- juega con los números
if (motor) {
  const J = D.juega, est = Object.fromEntries(J.controles.map((c) => [c.id, c.valor])), f = { num: (x, d = 0) => (Number.isFinite(x) ? x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }) : '∞'), lang: D.lang };
  const frase = $('[data-frase]'); let caso = null;
  const pintar = () => {
    const r = motor.calcular({ ...est }, { N: D.N, T: J.textos, f });
    for (const c of J.controles) { if (c.tipo === 'rango') { $(`input[data-c="${c.id}"]`).value = est[c.id]; $(`[data-o="${c.id}"]`).textContent = `${f.num(est[c.id], c.dec)} ${c.unidad}`; } else $$(`button[data-c="${c.id}"]`).forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.v === String(est[c.id])))); }
    for (const l of J.lecturas) { const el = $(`[data-l="${l.id}"]`), x = r.lecturas[l.id]; el.className = `lectura lectura--${x.clase || 'neutra'}`; $('[data-valor]', el).textContent = x.v; $('[data-nota]', el).textContent = x.nota || l.ayuda; }
    if (caso === null) frase.textContent = r.frase || ''; else frase.innerHTML = J.casos[caso].que_pasa;
    $$('[data-caso]').forEach((b, i) => b.setAttribute('aria-pressed', String(i === caso)));
    if (E3) E3.jugar(r.escena || {});
  };
  $$('input[data-c]').forEach((i) => { i.disabled = false; i.addEventListener('input', () => { est[i.dataset.c] = Number(i.value); caso = null; pintar(); }); });
  $$('button[data-c]').forEach((b) => { b.disabled = false; b.addEventListener('click', () => { const v = b.dataset.v; est[b.dataset.c] = v === 'true' ? true : v === 'false' ? false : v !== '' && !Number.isNaN(Number(v)) ? Number(v) : v; caso = null; pintar(); }); });
  $$('[data-caso]').forEach((b, i) => { b.disabled = false; b.addEventListener('click', () => { caso = i; for (const c of J.controles) est[c.id] = c.valor; Object.assign(est, J.casos[i].estado); pintar(); }); });
  pintar();
}
$$('[data-copiar]').forEach((b) => { b.hidden = false; const antes = b.textContent; b.addEventListener('click', async () => { try { await navigator.clipboard.writeText($('pre', b.closest('figure')).textContent); b.textContent = D.textos.copiado; setTimeout(() => { b.textContent = antes; }, 1600); } catch (e) { /* sin portapapeles */ } }); });
globalThis.__proyecto = { E3, tarjetas: tarjetas.map((t) => t.id), activar: (id, animar = false) => activar(document.getElementById(id), animar) };

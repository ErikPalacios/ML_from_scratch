// Un equipo en 3D a detalle («La torre de dos GPUs»): la página ya trae todo escrito (la lista de piezas, los cables
// con sus hilos, el presupuesto de energía y la ficha de cada cosa, con su fuente); esto prende la escena 3D
// (torre.js, con three.js empaquetado) si hay WebGL, y los controles: vistas, tapas, cables, despiece y elegir una
// pieza o un cable, desde las listas o tocándolo en la escena. Sin WebGL se queda la ilustración y las listas.
const D = JSON.parse(document.getElementById('datos-equipo').textContent);
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const quieto = (() => { try { return matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) { return false; } })();
const guardar = (k, v) => { try { localStorage.setItem(`arma-${D.id}-${k}`, JSON.stringify(v)); } catch (e) { /* sin almacenamiento: no pasa nada */ } };
const recordar = (k, d) => { try { const v = localStorage.getItem(`arma-${D.id}-${k}`); return v === null ? d : JSON.parse(v); } catch (e) { return d; } };

document.documentElement.classList.add('con-js');
const lienzo = $('[data-lienzo]'), simpant = $('[data-simpant]');
const ficha = $('[data-ficha]'), fichaInicio = ficha.innerHTML;
let torre = null, elegido = null;

// ------------------------------------------------------------ elegir una pieza o un cable: su ficha y la escena
function elegir(sel, { desdeEscena = false } = {}) {
  const clave = sel ? `${sel.tipo}:${sel.id}` : null;
  if (clave && elegido === clave && desdeEscena) return;
  elegido = clave;
  $$('[data-elegir]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.elegir === clave)));
  ficha.innerHTML = clave && D.fichas[clave] ? D.fichas[clave] : fichaInicio;
  ficha.classList.toggle('is-elegida', !!clave);
  if (torre) torre.elegir(sel, { enfocar: !desdeEscena });
  if (clave) { const b = $(`[data-elegir="${clave}"]`); if (b && !desdeEscena) b.scrollIntoView({ block: 'nearest', behavior: quieto ? 'auto' : 'smooth' }); }
}
$$('[data-elegir]').forEach((b) => b.addEventListener('click', () => {
  const [tipo, id] = b.dataset.elegir.split(':');
  elegir(elegido === b.dataset.elegir ? null : { tipo, id });
}));
ficha.addEventListener('click', (ev) => {
  const b = ev.target.closest('[data-ir]');
  if (b) { const [tipo, id] = b.dataset.ir.split(':'); elegir({ tipo, id }); }
  if (ev.target.closest('[data-soltar]')) elegir(null);
});

// ------------------------------------------------------------ los controles: tapas, cables y despiece
const ctl = { tapas: recordar('tapas', false), cables: true, despiece: 0 };
function aplicar() {
  $$('[data-tapas]').forEach((b) => b.setAttribute('aria-pressed', String((b.dataset.tapas === 'puestas') === ctl.tapas)));
  $$('[data-cables]').forEach((b) => b.setAttribute('aria-pressed', String((b.dataset.cables === 'si') === ctl.cables)));
  const r = $('[data-control="despiece"]'); if (r) r.value = String(ctl.despiece);
  if (!torre) return;
  torre.tapas(ctl.tapas); torre.cables(ctl.cables); torre.despiece(ctl.despiece);
}
$$('[data-tapas]').forEach((b) => b.addEventListener('click', () => { ctl.tapas = b.dataset.tapas === 'puestas'; guardar('tapas', ctl.tapas); aplicar(); }));
$$('[data-cables]').forEach((b) => b.addEventListener('click', () => { ctl.cables = b.dataset.cables === 'si'; aplicar(); }));
const rango = $('[data-control="despiece"]');
if (rango) rango.addEventListener('input', () => { ctl.despiece = Number(rango.value); aplicar(); });

// ------------------------------------------------------------ vistas y giro con botones (en el celular no hay órbita)
function marcarVista(v) { $$('[data-vista]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.vista === v))); }
$$('[data-vista]').forEach((b) => b.addEventListener('click', () => { if (!torre) return; torre.vista(b.dataset.vista); marcarVista(b.dataset.vista); }));
$$('[data-girar]').forEach((b) => b.addEventListener('click', () => {
  if (!torre) return;
  const k = b.dataset.girar;
  if (k === 'izq') torre.girar(-60, 0); else if (k === 'der') torre.girar(60, 0);
  else if (k === 'mas') torre.acercar(0.8); else if (k === 'menos') torre.acercar(1.25);
  marcarVista(null);
}));

// ------------------------------------------------------------ los paneles flotantes (en pantallas anchas)
const hud = (k) => $(`[data-hud="${k}"]`);
function medirMargenes() {
  if (!torre) return;
  const L = lienzo.getBoundingClientRect();
  const flota = getComputedStyle(hud('izq')).position === 'relative' && getComputedStyle(simpant).display === 'grid';
  if (!flota) { torre.margenes({}); return; }
  const izq = simpant.classList.contains('sin-izq') ? 0 : hud('izq').getBoundingClientRect().right - L.left + 10;
  const der = simpant.classList.contains('sin-der') ? 0 : L.right - hud('der').getBoundingClientRect().left + 10;
  torre.margenes({ izq, der, arr: 56, aba: L.bottom - hud('abajo').getBoundingClientRect().top + 10 });
}
$$('[data-plegar]').forEach((b) => {
  b.disabled = false;
  b.addEventListener('click', () => {
    const lado = b.dataset.plegar, cerrado = simpant.classList.toggle(`sin-${lado}`);
    b.setAttribute('aria-expanded', String(!cerrado));
    medirMargenes();
  });
});

// ------------------------------------------------------------ la escena 3D
function hayWebgl() { try { const c = document.createElement('canvas'); return !!(window.WebGLRenderingContext && (c.getContext('webgl2') || c.getContext('webgl'))); } catch (err) { return false; } }
async function iniciar3D() {
  const cargando = $('[data-cargando]');
  cargando.hidden = false;
  try {
    const { crearTorre } = await import('./torre.js');
    torre = crearTorre(lienzo, D, { alTocar: (sel) => elegir(sel, { desdeEscena: true }), quieto });
    lienzo.classList.add('con-3d');
    $$('[data-solo3d]').forEach((el) => { el.hidden = false; });
    if (matchMedia('(pointer: fine)').matches) { $('[data-toca-mouse]').hidden = false; $('[data-toca]').hidden = true; } else { $('[data-toca]').hidden = false; }
    window.__torre3d = torre;          // para tools/check.mjs
    aplicar();
    medirMargenes();
    new ResizeObserver(() => medirMargenes()).observe(lienzo);
  } catch (err) {
    console.warn('[arma] sin escena 3D, se queda la ilustración:', err && err.message);
    window.__torre3dError = String(err && (err.stack || err.message));
    lienzo.classList.remove('con-3d');
    torre = null;
  } finally {
    cargando.hidden = true;
  }
}
$$('[data-control], [data-tapas], [data-cables]').forEach((el) => { el.disabled = false; });
if (hayWebgl()) iniciar3D(); else window.__torre3dError = 'sin WebGL';

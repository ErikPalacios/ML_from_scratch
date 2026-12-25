// Una estación de «Visión industrial», paso por paso: el paso que lees mueve la escena 3D y lleva el código a la función que toca.
const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
const D = JSON.parse($('#datos').textContent), quieto = matchMedia('(prefers-reduced-motion: reduce)').matches, ancha = matchMedia('(min-width: 801px)');
const guarda = { lee: () => { try { return JSON.parse(localStorage.getItem(D.clave)) || {}; } catch { return {}; } }, pon: (x) => { try { localStorage.setItem(D.clave, JSON.stringify({ ...guarda.lee(), ...x })); } catch { /* sin guardar */ } } };

// ---------------------------------------------------------------- el código: el archivo entero, con la función que toca encendida
const est = $('.est'), tabs = $$('[data-arch]'); let arch = 0, modo = 'listo', luz = null;
const pre = () => $(`#arch-${arch} [data-version="${D.archivos[arch].tuyo ? modo : 'listo'}"]`);
function pintar(mover = false) {
  tabs.forEach((t, k) => { t.setAttribute('aria-selected', String(k === arch)); t.tabIndex = k === arch ? 0 : -1; $(`#arch-${k}`).hidden = k !== arch; });
  $$('[data-version]', $(`#arch-${arch}`)).forEach((p) => { p.hidden = p !== pre(); });
  $$('[data-modo]').forEach((b) => { b.setAttribute('aria-pressed', String(b.dataset.modo === modo)); b.disabled = !D.archivos[arch].tuyo; });
  const a = D.archivos[arch], f = luz && D.funciones[luz], r = f && f.a === a.n ? f[a.tuyo ? modo : 'listo'] : null;
  $('[data-n]').textContent = `${a.tuyo && modo === 'hueco' ? a.renglonesHueco : a.renglones} renglones`; $('[data-correr]').hidden = !D.medios[a.n];
  const p = pre(); $$('.r', p).forEach((el, i) => el.classList.toggle('on', !!r && i + 1 >= r[0] && i + 1 <= r[1]));
  if (mover) { const el = r ? $(`[data-r="${r[0]}"]`, p) : null; p.scrollTo({ top: el ? Math.max(0, el.offsetTop - 23) : 0, behavior: quieto ? 'auto' : 'smooth' }); }
}
const ponFuncion = (id) => { luz = id; arch = D.archivos.findIndex((a) => a.n === D.funciones[id].a); pintar(true); };
tabs.forEach((t, k) => { t.addEventListener('click', () => { arch = k; pintar(true); }); t.addEventListener('keydown', (e) => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; const se = tabs.filter((x) => x.offsetParent), i = se.indexOf(t); if (d) { arch = tabs.indexOf(se[(i + d + se.length) % se.length]); pintar(true); tabs[arch].focus(); } }); });
// los archivos que ya vienen, cuando son muchos, se piden
const mas = $('[data-mas]'), todos = (si) => { if (!mas) return; $('.codigo').classList.toggle('todos', si); mas.setAttribute('aria-expanded', String(si)); mas.textContent = si ? 'Ver solo los tuyos' : `Ver los ${mas.dataset.cuantos} que ya vienen`; };
mas?.addEventListener('click', () => { const si = mas.getAttribute('aria-expanded') !== 'true'; todos(si); if (!si && !D.archivos[arch].tuyo) { arch = 0; pintar(true); } });
$$('[data-modo]').forEach((b) => b.addEventListener('click', () => { modo = b.dataset.modo; pintar(true); }));
const copia = async (b, t) => { const antes = b.dataset.antes ||= b.textContent; try { await navigator.clipboard.writeText(t); b.textContent = 'Copiado'; } catch { b.textContent = 'No se pudo'; } setTimeout(() => { b.textContent = antes; }, 1500); };
$('[data-copiar-archivo]').addEventListener('click', (e) => copia(e.currentTarget, `${$$('.r', pre()).map((x) => x.textContent.replace(/^ $/, '')).join('\n')}\n`));
$$('[data-copia]').forEach((b) => { b.hidden = false; b.addEventListener('click', () => copia(b, b.dataset.copia)); });

// ---------------------------------------------------------------- escena, código o las dos; en el celular el código se abre encima
const ver = (q) => { est.dataset.vista = q; $$('[data-v]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.v === q))); if (q !== 'escena') pintar(true); };
$$('[data-v]').forEach((b) => b.addEventListener('click', () => { ver(b.dataset.v); if (document.activeElement !== b || !b.offsetParent) $$(`[data-v="${b.dataset.v}"]`).find((x) => x.offsetParent)?.focus(); }));
const acomodar = () => ver(ancha.matches ? 'dos' : 'escena'); ancha.addEventListener('change', acomodar);
$$('.fun [data-ver]').forEach((b) => { b.hidden = false; b.addEventListener('click', () => { if (!ancha.matches) ver('codigo'); else if (est.dataset.vista === 'escena') ver('dos'); ponFuncion(b.dataset.ver); if (!ancha.matches) $('.vista-cel [data-v="codigo"]').focus(); }); });

// ---------------------------------------------------------------- la escena
// las estaciones de «Desde cero» no tienen: ahí solo hay lectura y código
let E3 = null; const caja = $('#escena');
if (caja) (async () => {
  try {
    const [{ crearProyecto3D }, escena] = await Promise.all([import(new URL('../proy/motor.js', import.meta.url)), import(new URL(`../proy/${D.proyecto}.js`, import.meta.url))]);
    E3 = crearProyecto3D(caja, escena, { nombres: D.nombres, quieto }); caja.classList.add('is-viva'); E3.mostrar(JSON.parse(aqui.dataset.escena), false);
  } catch (e) { console.warn('sin escena 3D:', e); }
})();

// ---------------------------------------------------------------- un paso a la vez
const lector = $('.hojas'), hojas = $$('.hoja'), [atras, sigue] = $$('[data-mueve]'); let aqui = null;
function ir(id, foco = true) {
  const h = hojas.find((x) => x.id === id) || hojas[0]; if (h === aqui) return; aqui = h; const k = hojas.indexOf(h);
  hojas.forEach((x) => x.classList.toggle('aqui', x === h)); lector.scrollTop = 0; atras.disabled = k === 0; sigue.disabled = k === hojas.length - 1;
  $$('[data-ir]').forEach((li) => { const si = li.dataset.ir === h.id; li.classList.toggle('actual', si); if (si) $('a', li).setAttribute('aria-current', 'step'); else $('a', li).removeAttribute('aria-current'); });
  if (E3 && h.dataset.escena) E3.mostrar(JSON.parse(h.dataset.escena), true);
  if (h.dataset.version) { modo = h.dataset.version; luz = null; arch = 0; pintar(true); } else { modo = 'listo'; if (h.dataset.funcion) ponFuncion(h.dataset.funcion); else { luz = null; if (h.id === 'inicio') arch = 0; pintar(true); } }
  guarda.pon({ hoja: h.id }); if (foco) $('.titular [tabindex]', h).focus({ preventScroll: true });
}
const deHash = () => ir(location.hash.slice(1) || 'inicio'); addEventListener('hashchange', deHash);
[atras, sigue].forEach((b) => b.addEventListener('click', () => { const h = hojas[hojas.indexOf(aqui) + Number(b.dataset.mueve)]; if (h) location.hash = h.id; }));
// cuando un paso trae varias funciones, el código sigue a la que estás leyendo
let pend = 0; lector.addEventListener('scroll', () => { if (!pend) pend = requestAnimationFrame(() => { pend = 0; const c = lector.getBoundingClientRect(), f = $$('.fun', aqui).filter((x) => x.getBoundingClientRect().top <= c.top + c.height * 0.6).pop(); if (f && f.dataset.fun !== luz && modo === 'listo') ponFuncion(f.dataset.fun); }); }, { passive: true });

// ---------------------------------------------------------------- avance
const hechos = new Set(guarda.lee().hechos || []), av = $('[data-avance]');
const ponAvance = () => { av.hidden = false; av.innerHTML = `<b>${hechos.size}</b> de ${D.pasos} pasos`; hojas.forEach((h) => { const li = $(`[data-ir="${h.id}"]`), si = hechos.has(h.dataset.paso); if (!li || !h.dataset.paso) return; li.classList.toggle('hecho', si); const a = $('a', li), r = a.dataset.r ||= a.getAttribute('aria-label'); a.setAttribute('aria-label', si ? `${r}, hecho` : r); }); };
$$('[data-hecho]').forEach((c) => { c.disabled = false; c.checked = hechos.has(c.dataset.hecho); c.addEventListener('change', () => { hechos[c.checked ? 'add' : 'delete'](c.dataset.hecho); guarda.pon({ hechos: [...hechos] }); ponAvance(); }); });
acomodar(); ponAvance(); ir(location.hash.slice(1) || 'inicio', false);

// ---------------------------------------------------------------- «Míralo correr»
const dlg = $('.corre'), marco = $('[data-marco]');
marco.addEventListener('load', () => { try { marco.contentWindow.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !e.defaultPrevented && marco.contentDocument.querySelector('#pop')?.hidden !== false) dlg.close(); }, true); } catch { /* otro origen */ } });
$('[data-correr]').addEventListener('click', () => { const a = D.archivos[arch].n; $('[data-corre-t]').textContent = `Cómo corre ${a}`; if (marco.getAttribute('src') !== D.medios[a]) marco.src = D.medios[a]; dlg.showModal(); });
$('[data-cerrar]').addEventListener('click', () => dlg.close()); dlg.addEventListener('close', () => { try { marco.contentDocument.querySelectorAll('video').forEach((v) => v.pause()); } catch { /* nada que pausar */ } });
globalThis.__vision = { get E3() { return E3; }, ir, ponFuncion };

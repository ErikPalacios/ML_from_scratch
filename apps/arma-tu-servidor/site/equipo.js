// Un equipo en 3D a detalle («La torre de dos GPUs», «El servidor de rack»): la página ya trae todo escrito (la lista de piezas, los cables
// con sus hilos, el presupuesto de energía y la ficha de cada cosa, con su fuente); esto prende la escena 3D
// (torre.js o rack.js sobre motor3d.js, con three.js empaquetado) si hay WebGL, y los controles: vistas, tapas, cables, despiece y elegir una
// pieza o un cable, desde las listas o tocándolo en la escena. Sin WebGL se queda la ilustración y las listas.
import { nuevoArmado, pendiente, necesario, valoresDe, hacer, deshacer, arreglar, vistaDe, ENCENDER, avisoPaso } from './armado.js';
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
// el modo de la última visita (se lee antes de que «Córrele un modelo» guarde el suyo)
const modoGuardado = recordar('modo', null);

// ------------------------------------------------------------ elegir una pieza o un cable: su ficha y la escena
function elegir(sel, { desdeEscena = false } = {}) {
  const clave = sel ? `${sel.tipo}:${sel.id}` : null;
  if (clave && elegido === clave && desdeEscena) return;
  elegido = clave;
  $$('[data-elegir]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.elegir === clave)));
  ficha.innerHTML = clave && D.fichas[clave] ? D.fichas[clave] : fichaInicio;
  ficha.classList.toggle('is-elegida', !!clave);
  pintarReal(clave);
  if (torre) torre.elegir(sel, { enfocar: !desdeEscena });
  if (clave) { const b = $(`[data-elegir="${clave}"]`); if (b && !desdeEscena) b.scrollIntoView({ block: 'nearest', behavior: quieto ? 'auto' : 'smooth' }); }
}
// la ventanita de la pieza real: su nombre exacto y «Ver fotos», que busca imágenes en otra pestaña
const ventanita = $('[data-real]');
function pintarReal(clave) {
  if (!ventanita) return;
  const r = clave && D.real && D.real[clave];
  ventanita.hidden = !r || simpant.classList.contains('is-armando');
  if (!r) return;
  $('[data-real-t]', ventanita).textContent = r.t;
  $('[data-real-n]', ventanita).innerHTML = r.n;
  $('[data-real-a]', ventanita).href = `https://www.google.com/search?tbm=isch&q=${encodeURIComponent(r.q)}`;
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
const ctl = { tapas: recordar('tapas', false), cables: true, despiece: 0, rieles: false };
function aplicar() {
  $$('[data-tapas]').forEach((b) => b.setAttribute('aria-pressed', String((b.dataset.tapas === 'puestas') === ctl.tapas)));
  $$('[data-cables]').forEach((b) => b.setAttribute('aria-pressed', String((b.dataset.cables === 'si') === ctl.cables)));
  $$('[data-rieles]').forEach((b) => b.setAttribute('aria-pressed', String((b.dataset.rieles === 'fuera') === ctl.rieles)));
  const r = $('[data-control="despiece"]'); if (r) r.value = String(ctl.despiece);
  if (!torre) return;
  torre.tapas(ctl.tapas); torre.cables(ctl.cables); torre.despiece(ctl.despiece);
  if (torre.rieles && torre.fuera !== ctl.rieles) torre.rieles(ctl.rieles);
}
$$('[data-tapas]').forEach((b) => b.addEventListener('click', () => { ctl.tapas = b.dataset.tapas === 'puestas'; guardar('tapas', ctl.tapas); aplicar(); }));
$$('[data-cables]').forEach((b) => b.addEventListener('click', () => { ctl.cables = b.dataset.cables === 'si'; aplicar(); }));
// el rack: el servidor sale hacia el frente sobre sus rieles (los cables de afuera se sueltan)
$$('[data-rieles]').forEach((b) => b.addEventListener('click', () => { ctl.rieles = b.dataset.rieles === 'fuera'; aplicar(); }));
const rango = $('[data-control="despiece"]');
if (rango) rango.addEventListener('input', () => { ctl.despiece = Number(rango.value); aplicar(); });
if (rango) rango.addEventListener('change', () => { if (torre) torre.encuadrarDespiece(); });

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
  torre.margenes({ izq, der, arr: 56, aba: hud('abajo').classList.contains('is-vacio') ? 40 : L.bottom - hud('abajo').getBoundingClientRect().top + 10 });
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
    const { crear } = await import(`./${D.escena}.js`);
    torre = crear(lienzo, D, { alTocar: (sel) => { if (modo === 'armar') { if (sel && sel.tipo === 'armar') accion('hacer'); return; } if (modo === 'correr' && sel) ponerModo('recorrer'); elegir(sel, { desdeEscena: true }); }, quieto });
    lienzo.classList.add('con-3d');
    $$('[data-solo3d]').forEach((el) => { el.hidden = false; });
    if (matchMedia('(pointer: fine)').matches) { $('[data-toca-mouse]').hidden = false; $('[data-toca]').hidden = true; } else { $('[data-toca]').hidden = false; }
    window.__torre3d = torre;          // para tools/check.mjs
    if (CORRER && CORRER.conEscena) CORRER.conEscena(torre);
    aplicar();
    medirMargenes();
    if (AR && (location.hash === '#armar' || modoGuardado === 'armar')) ponerModo('armar', false);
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
$$('[data-control], [data-tapas], [data-cables], [data-rieles]').forEach((el) => { el.disabled = false; });
if (hayWebgl()) iniciar3D(); else window.__torre3dError = 'sin WebGL';

// ------------------------------------------------------------ «Ármala»: armarla paso a paso, con fallas, y encenderla
// El estado vive en armado.js (igual que en las pruebas); aquí solo se pinta: la tarjeta del paso en el panel de abajo,
// la lista de pasos a la derecha y la escena (torre.armado). Se recuerda en el navegador para seguir después.
const AR = D.armado;
// el motor que necesita el encendido de un equipo («Conéctalo»: motor/electrico.mjs, las cuentas del banco eléctrico)
const MOTOR = AR && AR.motor ? await import(`./motor/${AR.motor}.mjs`) : null;
// cuántos pasos hacen falta y en cuál vamos: un paso que depende de otro que aún no se decide cuenta como si ese otro
// quedara bien (en «Conéctalo», antes de escoger 220 V, los del electricista ya cuentan)
function supuesto(p) {
  if (!p.si) return true;
  const dep = AR.pasos.find((q) => q.id === p.si.paso);
  const v = est.hecho[p.si.paso] ?? (dep && dep.opciones ? dep.opciones[0] : 'ok');
  return [].concat(p.si.valor).includes(v) && (!dep || supuesto(dep));
}
const caja = $('[data-armar]'), listaPasos = $('[data-pasos]');
let modo = 'recorrer', est = nuevoArmado(), mensaje = null, resultado = null, timers = [];
if (AR) {
  const guardado = recordar('armado', null);
  if (guardado && guardado.hecho && typeof guardado.hecho === 'object') {
    for (const p of AR.pasos) { const v = guardado.hecho[p.id]; if (v === undefined) { if (necesario(est, p)) break; continue; } if (valoresDe(p).includes(v)) est.hecho[p.id] = v; else break; }
  }
}
const X = AR ? AR.tx : null;
const boton = (accion, html, { clase = '', extra = '' } = {}) => `<button type="button" class="btn ${clase}" data-armar-accion="${accion}"${extra}>${html}</button>`;
function pararTimers() { timers.forEach(clearTimeout); timers = []; }
// Tu compu: la tarjeta de video que se eligió en «Córrele un modelo» cambia la fuente, el cable de la tarjeta y sus textos
// (content/equipos/tu-compu.json, «armado.gpus»; sus textos en simuladores.tu-compu.armado.gpus)
const gpuDe = () => (AR && AR.num && AR.num.por_gpu ? (CORRER && CORRER.est && AR.num.por_gpu[CORRER.est.equipo] ? CORRER.est.equipo : AR.num.gpu_inicial) : null);
const variante = () => { const g = gpuDe(); return (g && X.gpus && X.gpus[g]) || {}; };
const textoPaso = (id) => ({ ...X.pasos[id], ...((variante().pasos || {})[id] || {}) });
const textoOpcion = (id, o) => ((variante().opciones || {})[id] || {})[o] || X.opciones[id][o];
const opcionesDe = (p) => { const g = gpuDe(), sin = (g && AR.gpus && AR.gpus[g] && AR.gpus[g].sin && AR.gpus[g].sin[p.id]) || []; return p.opciones.filter((o) => !sin.includes(o)); };
const fuentesDe = (id) => { const g = gpuDe(); return (g && X.fuentes_gpu && X.fuentes_gpu[g] && X.fuentes_gpu[g][id]) || X.fuentes[id] || ''; };
const numDe = () => { const g = gpuDe(); return g ? { ...AR.num, ...AR.num.por_gpu[g], gpu: g } : AR.num; };
function escena(enfocar = true) {
  if (!torre || modo !== 'armar') return;
  torre.armado({ ...vistaDe(est, AR.pasos), gpu: gpuDe() });
  if (enfocar) torre.enfocarArmado();
}
function pintarLista() {
  if (!listaPasos) return;
  const i = pendiente(est, AR.pasos);
  $$('[data-paso]', listaPasos).forEach((li, k) => {
    const p = AR.pasos[k], v = necesario(est, p) ? est.hecho[li.dataset.paso] : undefined;
    // (los pasos de otro camino, como los del electricista si se enchufa a la pared, ni se listan)
    li.hidden = !!(p.si && p.si.ocultar && !supuesto(p));
    li.className = v === undefined ? (k === i ? 'is-actual' : supuesto(p) ? '' : 'is-omitido') : (v === (p.opciones ? p.opciones[0] : 'ok') ? 'is-hecho' : 'is-falla');
    if (k === i) li.setAttribute('aria-current', 'step'); else li.removeAttribute('aria-current');
  });
}
function pintarArmado() {
  if (!AR) return;
  pintarLista();
  const i = pendiente(est, AR.pasos), cuentan = AR.pasos.filter(supuesto), total = cuentan.length, n = i === -1 ? total : cuentan.indexOf(AR.pasos[i]);
  const nav = `<p class="armar__nav">${boton('atras', X.botones.atras, { clase: 'btn--chico', extra: Object.keys(est.hecho).length ? '' : ' disabled' })}${i === -1 ? '' : boton('todo', X.botones.todo, { clase: 'btn--chico' })}${boton('reiniciar', X.botones.reiniciar, { clase: 'btn--chico' })}</p>`;
  if (resultado) { caja.innerHTML = htmlResultado() + nav; return; }
  if (i === -1) {
    caja.innerHTML = `<p class="armar__n">${X.paso_de.replace('%n', total).replace('%total', total)}</p><div class="armar__barra"><i style="width:100%"></i></div>${mensaje ? `<p class="armar__msg">${mensaje}</p>` : ''}<p>${X.falta_poco}</p><p class="armar__acciones">${boton('encender', X.botones.encender, { clase: 'btn--primario btn--encender' })}</p>${nav}`;
    return;
  }
  const p = AR.pasos[i], t = textoPaso(p.id);
  const acciones = p.opciones
    ? opcionesDe(p).map((o, k) => boton(`opcion:${o}`, textoOpcion(p.id, o), { clase: k ? '' : 'btn--primario' })).join('')
    : boton('hacer', p.cable ? X.botones.cable : X.botones.pieza, { clase: 'btn--primario' });
  const fallas = [...(p.intentos || []).map((it) => boton(`intento:${it}`, X.intentos[it].boton, { clase: 'btn--falla' })),
    ...(p.saltar ? [boton('saltar', X.saltar, { clase: 'btn--falla' })] : []), ...(p.medio ? [boton('medio', X.medio, { clase: 'btn--falla' })] : [])].join('');
  caja.innerHTML = `<p class="armar__n">${X.paso_de.replace('%n', n + 1).replace('%total', total)}</p><div class="armar__barra"><i style="width:${Math.round((100 * n) / total)}%"></i></div>
${mensaje ? `<p class="armar__msg">${mensaje}</p>` : ''}<p class="armar__t">${t.titulo}</p><p class="armar__que">${t.que}</p>${t.ojo ? `<p class="ficha__ojo armar__que">${t.ojo}</p>` : ''}${t.sim ? `<p class="armar__nota armar__que">${t.sim}</p>` : ''}${p.id === 'ram' && X.ram_letras ? `<p class="armar__nota armar__que">${X.ram_letras}</p>` : ''}${avisoPaso(p, X.aviso)}${n === 0 && X.aviso && X.aviso.antes ? `<p class="armar__nota"><a href="#antes-de-empezar">${X.aviso.antes}</a></p>` : ''}
<p class="armar__acciones">${acciones}${fallas}</p><p class="armar__toca">${X.toca_pieza}</p>${fuentesDe(p.id)}${nav}`;
}
// qué paso arregla cada falla (de content/equipos/<equipo>.json, «armado.fallas»)
const FALLA_DE = (AR && AR.fallas) || {};
// los porcentajes que dependen de cómo quedó armado (la carga de una fuente sola) se ponen al encender
// («Conéctalo» trae las suyas en r.cifras: los amperes de cada circuito en cada carga, cuándo se bota el breaker…)
const conCifras = (s, r) => {
  if (!s) return s;
  const C = { ...(r.carga ? { una: r.carga.una, cada: r.carga.cada, pide: r.carga.pide.toLocaleString('en-US') } : {}), ...(r.cifras || {}) };
  return s.replace(/%([a-z][a-z_0-9]*)/g, (m, k) => (k in C ? C[k] : m));
};
function htmlResultado() {
  const r = resultado.r, E = X.encendido, n = resultado.visto;
  const fases = r.fases.slice(0, n).map((f) => `<li>${conCifras(E.fases[f], r)}</li>`).join('');
  const fin = n >= r.fases.length && resultado.fin;
  let cuerpo = '';
  if (fin) {
    const tarjeta = (clave, tx) => `<div class="armar__aviso"><p class="armar__t">${tx.titulo}</p><p>${conCifras(tx.texto, r)}</p><p>${boton(`arreglar:${clave}`, X.botones.arreglar, { clase: 'btn--chico' })}</p></div>`;
    cuerpo += r.alto.map((a) => tarjeta(a, E.alto[a])).join('');
    if (r.alto.length) cuerpo += `<p class="armar__nota">${E.codigo_alto}</p>`;
    cuerpo += r.avisos.map((a) => tarjeta(a, E.avisos[a])).join('');
    if (r.arranca && !r.avisos.length && !r.alto.length) cuerpo += `<p class="armar__bien">${conCifras(E.todo_bien, r)}</p>`;
  }
  // la pantalla (o la página del BMC): lo que se detuvo, o que arrancó y lo que avisa
  const extra = fin ? r.avisos.map((a) => E.avisos[a].pantalla).filter(Boolean) : [];
  const pantalla = conCifras(!r.corriente ? '' : fin && r.alto.length ? [...r.alto.map((a) => E.alto[a].pantalla), ...(r.cifras ? extra : [])].join('\n\n') : fin && r.arranca ? [E.pantalla_ok, ...extra].join('\n') : '…', r);
  const pant = r.corriente ? `<div class="armar__pantalla"><span class="armar__pl">${E.pantalla}</span><pre>${pantalla}</pre></div>` : '';
  if (!fin) return `<p class="armar__t">${E.titulo}</p><ol class="armar__fases">${fases}</ol>${pant}`;
  // al terminar: primero lo que pasó, luego cómo arrancó (plegado)
  return `<p class="armar__t">${E.titulo}</p>${pant}${cuerpo}
<p class="armar__acciones armar__fin">${boton('encender', X.botones.otra_vez, { clase: 'btn--primario btn--encender' })}</p>
<details class="armar__como"><summary>${E.como}</summary><ol class="armar__fases">${fases}</ol></details>${X.fuentes_encendido}`;
}
function encenderla() {
  pararTimers();
  const r = ENCENDER[D.escena](est, AR.pasos, { num: numDe(), post: (AR.post || []).map((q) => q.id), motor: MOTOR });
  resultado = { r, visto: 0, fin: false };
  mensaje = null;
  torre && torre.encendida(null);
  const codigos = r.codigos.map((id) => AR.post.find((q) => q.id === id).codigo);
  const giranFin = r.giranFin || r.giran;
  const fallas = [...r.alto, ...r.avisos].flatMap((k) => FALLA_DE[k] || []);
  const paso = (quieto ? 0 : 750);
  let t = 0;
  r.fases.forEach((f, k) => {
    timers.push(setTimeout(() => {
      resultado.visto = k + 1;
      if ((f === 'pson' || f === 'luz') && torre) torre.encendida({ giran: r.giran });          // (la Jetson se prende sola: «luz»)
      if (f.startsWith('prueba_') && torre) torre.encendida({ giran: giranFin });
      else if (r.porFase && r.porFase[f] && torre) torre.encendida({ giran: r.porFase[f] });          // («Conéctalo»: los amperes de cada fase)
      if (f === 'post' && torre) codigos.forEach((c, j) => timers.push(setTimeout(() => torre.codigo(c), quieto ? 0 : j * 420)));
      if (k === r.fases.length - 1) {
        const tFin = quieto ? 0 : f === 'post' ? codigos.length * 420 + 200 : 400;
        timers.push(setTimeout(() => { resultado.fin = true; if (torre) { torre.encendida({ giran: giranFin, fallas, codigo: 'codigoFin' in r ? r.codigoFin : codigos[codigos.length - 1] || null }); } pintarArmado(); }, tFin));          // (codigoFin: Tu compu, las Q-LED se apagan al arrancar)
      }
      pintarArmado();
    }, t));
    t += f === 'post' ? (quieto ? 0 : codigos.length * 420) : paso;
  });
  if (!r.fases.length || !r.corriente) timers.push(setTimeout(() => { resultado.visto = r.fases.length; resultado.fin = true; pintarArmado(); }, paso));
  window.__armadoUltimo = r;          // para tools/check.mjs
}
function accion(a) {
  if (!AR) return;
  const [k, arg] = a.split(':');
  const i = pendiente(est, AR.pasos), p = i === -1 ? null : AR.pasos[i];
  mensaje = null;
  if (k !== 'intento' && torre) torre.intento(null);
  if (k === 'hacer' && p) hacer(est, AR.pasos, p.id);
  else if (k === 'opcion' && p) hacer(est, AR.pasos, p.id, arg);
  else if (k === 'saltar' && p) { hacer(est, AR.pasos, p.id, 'sin'); mensaje = X.hecho_sin; }
  else if (k === 'medio' && p) { hacer(est, AR.pasos, p.id, 'medio'); mensaje = X.hecho_medio; }
  else if (k === 'intento' && p) { mensaje = X.intentos[arg].resultado; if (torre) torre.intento(AR.intentos[arg]); pintarArmado(); return; }
  else if (k === 'atras') { pararTimers(); resultado = null; deshacer(est, AR.pasos); torre && torre.encendida(null); }
  else if (k === 'todo') { for (let j = pendiente(est, AR.pasos); j !== -1; j = pendiente(est, AR.pasos)) hacer(est, AR.pasos, AR.pasos[j].id); }
  else if (k === 'reiniciar') { pararTimers(); resultado = null; est = nuevoArmado(); torre && torre.encendida(null); }
  else if (k === 'encender') { escena(false); if (torre && torre.vistaEncender) { torre.vista(torre.vistaEncender); marcarVista(null); } encenderla(); pintarArmado(); medirMargenes(); return; }
  else if (k === 'arreglar') { pararTimers(); for (const id of FALLA_DE[arg] || []) arreglar(est, AR.pasos, id); resultado = null; torre && torre.encendida(null); }
  guardar('armado', est);
  pintarArmado();
  medirMargenes();
  escena(k !== 'arreglar');
}
if (caja) caja.addEventListener('click', (ev) => { const b = ev.target.closest('[data-armar-accion]'); if (b && !b.disabled) accion(b.dataset.armarAccion); });
// en pantallas anchas la tarjeta del paso va en el panel izquierdo (que casi no se usa al armar); en el celular, abajo
const ancho = matchMedia('(min-width: 1000px)');
function colocarCaja() {
  if (!caja) return;
  const destino = ancho.matches ? $('.hud__cuerpo', hud('izq')) : hud('abajo');
  if (caja.parentElement !== destino) destino.prepend(caja);
  hud('abajo').classList.toggle('is-vacio', modo === 'armar' && ancho.matches);
}
ancho.addEventListener('change', () => { colocarCaja(); medirMargenes(); });
function ponerModo(m, animar = true) {
  // armar necesita la escena 3D; correr (la Jetson) y recorrer funcionan también sin ella
  if (m === 'armar' && !(AR && torre)) return;
  if (!CORRER && !(AR && torre)) return;
  const antes = modo;
  modo = m;
  guardar('modo', m);
  $$('[data-modo]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.modo === m)));
  // la Jetson: «Córrele un modelo»
  if (CORRER) { simpant.classList.toggle('is-corriendo', m === 'correr'); CORRER.activar(m === 'correr'); }
  if (AR) {
    simpant.classList.toggle('is-armando', m === 'armar');
    caja.hidden = m !== 'armar'; ficha.hidden = m === 'armar';
    if (ventanita) ventanita.hidden = true;
    if (listaPasos) listaPasos.hidden = m !== 'armar';
    $('[data-lista]').hidden = m === 'armar';
    pararTimers(); resultado = null; mensaje = null;
    colocarCaja();
  }
  if (m === 'correr') elegir(null);
  if (m === 'armar') { elegir(null); pintarArmado(); medirMargenes(); escena(true); return; }
  medirMargenes();
  if (!torre) return;
  // al salir de armar, todo vuelve a su lugar y se mira desde la vista de siempre
  if (antes === 'armar' || !CORRER) { torre.encendida(null); torre.intento(null); torre.armado(null); aplicar(); torre.vista(torre.vistaInicial, animar); marcarVista(torre.vistaInicial); }
  else if (m === 'recorrer') aplicar();
}
$$('[data-modo]').forEach((b) => b.addEventListener('click', () => ponerModo(b.dataset.modo)));
// «Córrele un modelo» (la Jetson): su propio módulo, con el motor de motor/jetson.mjs
let CORRER = null;
if (D.correr) {
  // (la Jetson: correr.js; «Enchúfalo»: enchufar.js, el banco eléctrico)
  const { crearCorrer } = await import(`./${D.correr.modulo || 'correr'}.js`);
  CORRER = crearCorrer(D.correr, { quieto, guardar, recordar });
  if (torre && CORRER.conEscena) CORRER.conEscena(torre);
  // «Ármala» espera a la escena 3D (que la pone al cargar); mientras, «Córrele un modelo»
  ponerModo(modoGuardado === 'recorrer' ? 'recorrer' : modoGuardado === 'armar' && torre ? 'armar' : 'correr', false);
}
window.__armado = { accion, ponerModo, get est() { return est; }, get resultado() { return resultado; } };

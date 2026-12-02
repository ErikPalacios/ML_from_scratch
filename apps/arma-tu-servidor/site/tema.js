/* El tema (Sistema, Claro, Oscuro), guardado solo en este navegador, y el service worker para abrir sin conexión. */
(function () {
  'use strict';
  var K = 'arma-tema', raiz = document.documentElement;
  function leer() { try { return localStorage.getItem(K) || 'auto'; } catch (e) { return 'auto'; } }
  function poner(t) {
    if (t === 'light' || t === 'dark') raiz.setAttribute('data-theme', t); else raiz.removeAttribute('data-theme');
    try { if (t === 'auto') localStorage.removeItem(K); else localStorage.setItem(K, t); } catch (e) { /* sin almacenamiento */ }
    var bs = document.querySelectorAll('[data-tema]');
    for (var i = 0; i < bs.length; i++) bs[i].setAttribute('aria-pressed', String(bs[i].getAttribute('data-tema') === t));
  }
  poner(leer());
  document.addEventListener('click', function (ev) { var b = ev.target.closest && ev.target.closest('[data-tema]'); if (b) poner(b.getAttribute('data-tema')); });
  if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1')) {
    window.addEventListener('load', function () { navigator.serviceWorker.register('/sw.js').catch(function () {}); });
  }
})();

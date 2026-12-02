// Un DOM mínimo para correr vendor/ronda/diagram.js en Node y guardar su SVG en la página: el estado inicial del flujo
// se ve sin JavaScript (y sin WebGL, y como imagen para compartir), dibujado por el mismo motor que lo anima en el
// navegador. Solo implementa lo que diagram.js usa al dibujar; lo demás (eventos, ResizeObserver) no hace nada.
// Sin canvas, diagram.js mide el texto con su estimación por caracteres: los saltos de línea pueden variar un poco
// contra el navegador, que mide con la fuente real.
const VACIOS = new Set(['br', 'img', 'input', 'meta', 'link', 'hr']);
const escT = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const escA = (s) => escT(s).replace(/"/g, '&quot;');

class Nodo {
  constructor(tag, ns) { this.tagName = tag; this.ns = ns; this.attrs = new Map(); this.childNodes = []; this.parentNode = null; this._estilo = new Map(); this.listeners = 0; }
  get children() { return this.childNodes.filter((c) => c instanceof Nodo); }
  get firstChild() { return this.childNodes[0] || null; }
  setAttribute(k, v) { this.attrs.set(k, String(v)); }
  getAttribute(k) { return this.attrs.has(k) ? this.attrs.get(k) : null; }
  removeAttribute(k) { this.attrs.delete(k); }
  hasAttribute(k) { return this.attrs.has(k); }
  get className() { return this.getAttribute('class') || ''; }
  set className(v) { this.setAttribute('class', v); }
  get classList() {
    const yo = this, lista = () => yo.className.split(/\s+/).filter(Boolean);
    return {
      add: (...c) => { yo.className = [...new Set([...lista(), ...c])].join(' '); },
      remove: (...c) => { yo.className = lista().filter((x) => !c.includes(x)).join(' '); },
      toggle: (c, f) => { const tiene = lista().includes(c); const poner = f === undefined ? !tiene : f; if (poner && !tiene) yo.classList.add(c); if (!poner && tiene) yo.classList.remove(c); return poner; },
      contains: (c) => lista().includes(c),
    };
  }
  get style() {
    const yo = this;
    return { setProperty: (k, v) => yo._estilo.set(k, v), removeProperty: (k) => yo._estilo.delete(k), getPropertyValue: (k) => yo._estilo.get(k) || '' };
  }
  appendChild(c) { if (c.parentNode) c.parentNode.removeChild(c); c.parentNode = this; this.childNodes.push(c); return c; }
  insertBefore(c, ref) { if (!ref) return this.appendChild(c); if (c.parentNode) c.parentNode.removeChild(c); c.parentNode = this; this.childNodes.splice(this.childNodes.indexOf(ref), 0, c); return c; }
  removeChild(c) { const i = this.childNodes.indexOf(c); if (i >= 0) this.childNodes.splice(i, 1); c.parentNode = null; return c; }
  replaceChildren(...cs) { this.childNodes = []; cs.forEach((c) => this.appendChild(typeof c === 'string' ? new Texto(c) : c)); }
  remove() { if (this.parentNode) this.parentNode.removeChild(this); }
  set textContent(v) { this.childNodes = []; if (v !== '' && v != null) this.appendChild(new Texto(String(v))); }
  get textContent() { return this.childNodes.map((c) => c.textContent).join(''); }
  set innerHTML(v) { this.childNodes = []; if (v) this.appendChild(new Crudo(String(v))); }
  addEventListener() { this.listeners++; }
  removeEventListener() {}
  querySelector() { return null; }
  querySelectorAll() { return []; }
  closest() { return null; }
  focus() {}
  getBoundingClientRect() { return { x: 0, y: 0, width: 0, height: 0, top: 0, left: 0, right: 0, bottom: 0 }; }
  get outerHTML() {
    const est = this._estilo.size ? [...this._estilo].map(([k, v]) => `${k}:${v}`).join(';') : null;
    const at = [...this.attrs].map(([k, v]) => ` ${k}="${escA(v)}"`).join('') + (est ? ` style="${escA(est)}"` : '');
    if (VACIOS.has(this.tagName) && !this.ns) return `<${this.tagName}${at}>`;
    return `<${this.tagName}${at}>${this.childNodes.map((c) => c.outerHTML).join('')}</${this.tagName}>`;
  }
}
class Texto { constructor(t) { this.t = t; this.parentNode = null; } get textContent() { return this.t; } get outerHTML() { return escT(this.t); } }
class Crudo { constructor(h) { this.h = h; this.parentNode = null; } get textContent() { return this.h.replace(/<[^>]*>/g, ''); } get outerHTML() { return this.h; } }

export function instalarDom() {
  const document = {
    createElement: (t) => new Nodo(t.toLowerCase(), null),
    createElementNS: (ns, t) => new Nodo(t, ns),
    createTextNode: (t) => new Texto(t),
    documentElement: new Nodo('html', null),
    activeElement: null,
    fonts: null,
  };
  const ventana = {
    document,
    addEventListener() {},
    removeEventListener() {},
    matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
    getComputedStyle: () => ({ getPropertyValue: () => '' }),
    console,
  };
  globalThis.window = ventana;
  globalThis.document = document;
  globalThis.getComputedStyle = ventana.getComputedStyle;
  return ventana;
}

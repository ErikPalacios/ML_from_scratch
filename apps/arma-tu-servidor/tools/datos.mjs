// Lee del disco lo que el motor necesita (las calculadoras de IA Privada, gpus.json, la ficha del despacho, los textos
// y los simuladores). Lo usan el build y las pruebas; el navegador recibe lo mismo ya empaquetado en la página.
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
export const leer = (...p) => readFileSync(join(ROOT, ...p), 'utf8');
export const json = (...p) => JSON.parse(leer(...p));

export function cargar() {
  const datos = {
    calculadoras: { sizing: json('content', 'datos', 'calculadoras', 'sizing.json'), velocidad: json('content', 'datos', 'calculadoras', 'velocidad.json') },
    gpus: json('content', 'datos', 'gpus.json'),
  };
  const despacho = Object.fromEntries(json('content', 'datos', 'despacho.json').hechos.map((h) => [h.id, h]));
  const simuladores = readdirSync(join(ROOT, 'content', 'simuladores')).filter((f) => f.endsWith('.json')).map((f) => json('content', 'simuladores', f)).sort((a, b) => a.num - b.num);
  // los equipos en 3D a detalle (la torre…): piezas, medidas, conexiones y la fuente de cada cifra
  const equipos = Object.fromEntries(readdirSync(join(ROOT, 'content', 'equipos')).filter((f) => f.endsWith('.json')).map((f) => [f.replace(/\.json$/, ''), json('content', 'equipos', f)]));
  return { datos, despacho, simuladores, equipos, galeria: json('content', 'galeria.json'), textos: { es: json('content', 'textos', 'es.json') }, glosario: json('content', 'datos', 'glosario.json').terminos, esperados: json('content', 'banco', 'esperados.json') };
}

// El primer número de un hecho de la ficha («≈ 6,000» → 6000, «≤ 2» → 2, «3 réplicas…» → 3).
export function numeroDe(hecho) {
  const m = String(hecho.valor).replace(/(\d),(\d{3})/g, '$1$2').match(/-?\d+(?:\.\d+)?/);
  if (!m) throw new Error(`el hecho «${hecho.id}» no tiene número: «${hecho.valor}»`);
  return Number(m[0]);
}

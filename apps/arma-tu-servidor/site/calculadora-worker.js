// «¿Qué servidor necesito?»: el motor en un Web Worker. La tanda del p95 (muchas llegadas al azar por cada
// configuración) tarda entre una décima y unos segundos según la carga: aquí no congela la página.
// Recibe { id, r } (las respuestas) y contesta { id, x } (lo que devuelve dimensionar) o { id, error }.
import { dimensionar } from './motor/dimensionar.mjs';

const tablas = fetch(new URL('./calculadora/tablas.json', import.meta.url)).then((res) => { if (!res.ok) throw new Error(`tablas.json: ${res.status}`); return res.json(); });

self.onmessage = async (e) => {
  const { id, r } = e.data;
  try {
    const T = await tablas;
    self.postMessage({ id, x: dimensionar(T, r) });
  } catch (err) {
    self.postMessage({ id, error: String((err && err.message) || err) });
  }
};

// «Córrele un modelo» (simulador 1, la Jetson): cuánta memoria ocupa un modelo, si cabe, cuánto tarda en cargar desde
// el disco y a cuántos tokens por segundo escribe. Sin DOM: lo usan el build, la página (site/correr.js) y
// tools/prueba.mjs. No trae ninguna cifra propia: todo sale de los hechos con fuente de content/equipos/jetson.json, que
// el build ya convirtió en números (D = payload.correr). Las cuentas son las de las calculadoras de IA Privada:
//   pesos       W = P × b ÷ 8                         (P parámetros, b bits por peso del formato)
//   KV cache    m_token = 2 × L × g × d × b_kv        (L bloques, g juegos de K y V, d números por cabeza, b_kv bytes)
//   techo       tokens/s ≤ ancho de banda ÷ lo que se lee en cada paso: los pesos (sin la tabla de entrada, de la que
//               solo se lee una fila por token, si el modelo no la comparte con la de salida) más el KV de la conversación
// La velocidad que se muestra sigue la regla de los números (medido > herramienta > simulación):
//   - «medido»   si NVIDIA midió esa Jetson con ese modelo y ese formato (con una conversación corta: el contexto más
//                chico; con más contexto se lee más KV en cada paso y la medición se escala con el techo: «ajustado»);
//   - «estimado» si no: el techo por la eficiencia que NVIDIA midió en esa misma Jetson (el promedio de sus mediciones);
//   - «estimado_otras» si esa Jetson no tiene mediciones: el techo por la eficiencia promedio de las que sí tienen.
// GB = 10⁹ bytes, como las hojas de datos.

export const GB = 1e9;

// los bytes de los pesos de un modelo en un formato
export const pesosGB = (modelo, formato) => (modelo.params * 1e9 * formato.bits) / 8 / GB;
// lo que se lee de los pesos en cada paso: sin la tabla de entrada (si no es la misma que la de salida)
export const leidosGB = (modelo, formato) => ((modelo.params - modelo.tabla) * 1e9 * formato.bits) / 8 / GB;
// los bytes del KV cache de una conversación de «contexto» tokens (KV en 16 bits salvo que el formato diga otra cosa)
export const kvGB = (modelo, contexto, bkv = 2) => (2 * modelo.capas * modelo.kv * modelo.cabeza * bkv * contexto) / GB;

// la memoria de una Jetson con un modelo cargado: lo que usa el sistema, el escritorio, los pesos y el KV
export function memoria(D, { jetson, modelo, formato, escritorio, contexto }) {
  const j = D.jetsons[jetson], m = D.modelos[modelo], f = D.formatos[formato];
  const sistema = j.sistema_gb, esc = escritorio ? j.escritorio_gb : 0;
  const pesos = pesosGB(m, f), kv = kvGB(m, contexto);
  const usado = sistema + esc + pesos + kv;
  return { total: j.memoria_gb, sistema, escritorio: esc, pesos, kv, usado, libre: j.memoria_gb - usado, cabe: usado <= j.memoria_gb };
}

// cuánto tarda en pasar los pesos del disco a la memoria, al ritmo del disco (el techo de su bus)
export function carga(D, { modelo, formato, almacen }) {
  const s = D.almacenes[almacen];
  return { segundos: (pesosGB(D.modelos[modelo], D.formatos[formato]) * GB) / (s.mbs * 1e6), mbs: s.mbs };
}

// la medición de NVIDIA para esa Jetson, ese modelo y ese formato (si existe)
export const medicion = (D, jetson, modelo, formato) => D.medidas.find((x) => x.jetson === jetson && x.modelo === modelo && x.formato === formato) || null;

// el techo: en cada paso se leen todos los pesos y el KV de la conversación (una sola conversación a la vez)
export function techo(D, { jetson, modelo, formato, contexto }) {
  const j = D.jetsons[jetson], m = D.modelos[modelo], f = D.formatos[formato];
  return j.bw_gbs / (leidosGB(m, f) + kvGB(m, contexto));
}
const ctxMin = (D) => Math.min(...D.contextos);

// la eficiencia que NVIDIA midió en una Jetson: medido ÷ techo, promediada sobre sus mediciones
export function eficiencia(D, jetson) {
  const ms = D.medidas.filter((x) => !jetson || x.jetson === jetson);
  if (!ms.length) return null;
  const e = ms.map((x) => x.tok_s / techo(D, { jetson: x.jetson, modelo: x.modelo, formato: x.formato, contexto: ctxMin(D) }));
  return { promedio: e.reduce((a, b) => a + b, 0) / e.length, min: Math.min(...e), max: Math.max(...e), n: e.length };
}

// la velocidad que se muestra (y a la que escribe la pantalla), con su fuente
export function velocidad(D, estado) {
  const t = techo(D, estado);
  const med = medicion(D, estado.jetson, estado.modelo, estado.formato);
  if (med) {
    const t0 = techo(D, { ...estado, contexto: ctxMin(D) });
    return { tok_s: med.tok_s * (t / t0), fuente: estado.contexto === ctxMin(D) ? 'medido' : 'ajustado', techo: t, eficiencia: med.tok_s / t0, medicion: med };
  }
  const propia = eficiencia(D, estado.jetson);
  const ef = propia || eficiencia(D, null);
  return { tok_s: t * ef.promedio, fuente: propia ? 'estimado' : 'estimado_otras', techo: t, eficiencia: ef.promedio, ef };
}

// todo junto: lo que la página pinta
export function correr(D, estado) {
  const mem = memoria(D, estado);
  return { memoria: mem, carga: carga(D, estado), velocidad: mem.cabe ? velocidad(D, estado) : null };
}

// ---------------------------------------------------------------- «¿y si apilo varias?»
// n Jetsons iguales unidas por su red, con el modelo partido por capas (pipeline: llama.cpp RPC, exo). La memoria se
// suma (cada una guarda sus capas y su sistema), pero un token pasa por todas en fila: cada una lee solo sus pesos, así
// que el techo es el de una sola Jetson con toda esa memoria (pesos ÷ ancho de banda), no n veces más. Encima, en cada
// salto el token espera la red. Lo que pasa por el cable en cada token es poco; lo que no cabe en el cable es repartir
// cada capa entre varias (tensor parallel): ahí cada paso tiene que cruzar el cable, y el cable es mucho más lento que la
// memoria de adentro (la proporción red ÷ memoria lo dice).
export function apilar(D, { jetson, n, modelo, formato, contexto }) {
  const j = D.jetsons[jetson], m = D.modelos[modelo], f = D.formatos[formato];
  const pesos = pesosGB(m, f), kv = kvGB(m, contexto);
  const memoriaTotal = n * j.memoria_gb, sistemas = n * j.sistema_gb, libre = memoriaTotal - sistemas;
  const cabe = pesos + kv <= libre;
  // cada una lee solo sus capas, pero el token pasa por todas en fila: el techo es el de una sola con toda la memoria
  const techoUna = j.bw_gbs / (leidosGB(m, f) + kv);
  return { n, memoriaTotal, sistemas, libre, pesos, kv, cabe, techo: techoUna, red_gbs: j.red_gbs, bw_gbs: j.bw_gbs, veces: j.bw_gbs / j.red_gbs };
}

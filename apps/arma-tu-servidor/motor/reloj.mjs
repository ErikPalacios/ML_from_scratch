// El reloj del simulador: pausa, cámara lenta de ×0.02 a ×0.5 (×0.1: un segundo simulado en diez reales), ×1, ×10 y ×600 (una hora en
// seis segundos). Convierte el tiempo real entre dos cuadros
// en tiempo simulado. Un salto real grande (la pestaña estuvo oculta) se recorta, para que la simulación no brinque.
export const VELOCIDADES = [0, 0.02, 0.05, 0.1, 0.25, 0.5, 1, 10, 600];
export const SALTO_MAX_S = 0.25;

export function crearReloj(velocidad = 1) {
  if (!VELOCIDADES.includes(velocidad)) throw new Error(`velocidad ×${velocidad}`);
  return {
    velocidad,
    poner(v) { if (!VELOCIDADES.includes(v)) throw new Error(`velocidad ×${v}`); this.velocidad = v; },
    avanzar(dtReal) { return Math.max(0, Math.min(dtReal, SALTO_MAX_S)) * this.velocidad; },
  };
}

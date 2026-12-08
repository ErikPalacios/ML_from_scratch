// «¿Qué servidor necesito?», preguntarle a una imagen o a un PDF escaneado (docs/plan-calculadora-servidor.md, fase 5).
// Sin DOM y sin node:fs. Los tokens de una imagen salen del preprocessor_config de cada familia (T.vlm, de
// content/calculadora/vlm-audio-afinar.json, cada número con su hecho):
//
//   - Qwen (Qwen3.5 y Qwen3.8): smart_resize de transformers. Cada lado se redondea al múltiplo de patch × merge (32)
//     más cercano; si el área pasa de max_pixels se reduce, si queda bajo min_pixels se agranda. Tokens = (h ÷ 32) ×
//     (w ÷ 32): crecen con los píxeles, así que un escaneo a 300 dpi pesa 4 veces uno a 150.
//   - Gemma 4: un presupuesto fijo (280 tokens). La imagen se reescala a lo más grande que quepa en 280 × 3² parches
//     de 16 px, con lados múltiplos de 48: la resolución del escaneo no cambia los tokens.
//
// El encoder de visión (un ViT) corre antes del prefill, una vez por imagen, con atención completa dentro de cada
// imagen: F = 2 × P_bloque × capas × n_p + 4 × capas × n_p² × h  (n_p: parches de la imagen, h: su ancho).

// Qwen: smart_resize (transformers, image_processing_qwen2_vl.py)
export function tokensQwen(h, w, { patch, merge, min_px, max_px }) {
  const f = patch * merge;
  let hb = Math.round(h / f) * f, wb = Math.round(w / f) * f;
  if (hb * wb > max_px) {
    const beta = Math.sqrt((h * w) / max_px);
    hb = Math.max(f, Math.floor(h / beta / f) * f); wb = Math.max(f, Math.floor(w / beta / f) * f);
  } else if (hb * wb < min_px) {
    const beta = Math.sqrt(min_px / (h * w));
    hb = Math.ceil((h * beta) / f) * f; wb = Math.ceil((w * beta) / f) * f;
  }
  const tokens = (hb / f) * (wb / f);
  return { h: hb, w: wb, lado: f, tokens, parches: tokens * merge * merge };
}

// Gemma 4: get_aspect_ratio_preserving_size (transformers, image_processing_gemma4.py)
export function tokensGemma(h, w, { tokens: max, patch, pool }) {
  const maxParches = max * pool * pool, lado = pool * patch;
  const factor = Math.sqrt((maxParches * patch * patch) / (h * w));
  let hb = Math.floor((factor * h) / lado) * lado, wb = Math.floor((factor * w) / lado) * lado;
  if (!hb) hb = lado;
  if (!wb) wb = lado;
  const tokens = (hb / lado) * (wb / lado);
  return { h: hb, w: wb, lado, tokens, parches: tokens * pool * pool };
}

// los píxeles de una imagen: una página carta a «dpi», o una foto de ancho × alto
export function pixeles(R, hoja) {
  if (R.imagen === 'foto') return { w: R.foto_ancho, h: R.foto_alto };
  return { w: Math.round(hoja[0] * R.dpi), h: Math.round(hoja[1] * R.dpi) };
}

export function tokensImagen(M, R, hoja) {
  const { w, h } = pixeles(R, hoja);
  const t = M.familia === 'gemma' ? tokensGemma(h, w, M.pre) : tokensQwen(h, w, { ...M.pre, max_px: R.max_pixels || M.pre.max_px });
  return { ...t, w0: w, h0: h };
}

// las operaciones del encoder de visión para una imagen de n_p parches (FLOP)
export function vitFlops(V, np) {
  const bloque = 4 * V.h * V.h + 2 * V.h * V.i;
  return { bloque, lineal: 2 * bloque * V.capas * np, atencion: 4 * V.capas * np * np * V.h, total: 2 * bloque * V.capas * np + 4 * V.capas * np * np * V.h };
}

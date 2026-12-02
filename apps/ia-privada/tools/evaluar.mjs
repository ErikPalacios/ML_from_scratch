// La parte pura de las calculadoras: compilar y evaluar las fórmulas de una spec de content/calculadoras/. Sin nada de
// Node ni del navegador, para que la use tanto el build (calculadora.mjs la reexporta) como el motor de «Arma tu servidor»,
// que recibe una copia por apps/trueml/sync.mjs: si una fórmula cambia aquí, cambia en el simulador.
export const MATH = ['exp', 'log', 'log2', 'log10', 'sqrt', 'pow', 'min', 'max', 'abs', 'round', 'floor', 'ceil', 'sin', 'cos', 'PI', 'E'];

export function compilar(formula, nombres) {
  // eslint-disable-next-line no-new-func
  return new Function(...nombres, `const {${MATH.join(',')}} = Math; return (${formula});`);
}

// Evalúa calculos y salidas con unos valores de entrada; devuelve { valores, salidas: [número] }.
export function evaluar(c, valores) {
  const v = { ...valores };
  for (const k of c.calculos || []) v[k.id] = compilar(k.formula, Object.keys(v))(...Object.values(v));
  const salidas = c.salidas.map((s) => compilar(s.formula, Object.keys(v))(...Object.values(v)));
  return { valores: v, salidas };
}

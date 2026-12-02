// El azar del motor: el Mersenne Twister (MT19937) de Python, portado para que una semilla dé en JavaScript la misma
// secuencia que random.Random(semilla) en Python. Así la tanda del p95 reproduce la simulación de la lección
// «De requisitos a hardware» (Python, random.Random(7)) número por número, sin tolerancia que esconder.
//
//   const rng = azar(7);  rng.random() · rng.expovariate(lam) · rng.randrange(n) · rng.uniform(a, b)
//
// Copia de lo que hace CPython (Modules/_randommodule.c y Lib/random.py, 3.12–3.14):
//   - random.seed(n) con un entero ≥ 0: init_by_array con los trozos de 32 bits de n (para 7, la llave es [7]);
//   - random(): 53 bits, (a >> 5, b >> 6) → (a × 67,108,864 + b) ÷ 9,007,199,254,740,992;
//   - expovariate(λ) = −ln(1 − random()) ÷ λ;
//   - randrange(n) = _randbelow: k = bits de n; r = getrandbits(k) hasta que r < n; getrandbits(k ≤ 32) = uint32 >> (32 − k).
const N = 624, M = 397, MATRIX_A = 0x9908b0df, UPPER = 0x80000000, LOWER = 0x7fffffff;

export function azar(semilla = 0) {
  const mt = new Uint32Array(N);
  let mti = N + 1;
  const init = (s) => {
    mt[0] = s >>> 0;
    for (mti = 1; mti < N; mti++) {
      const p = mt[mti - 1] ^ (mt[mti - 1] >>> 30);
      mt[mti] = (Math.imul(1812433253, p) + mti) >>> 0;
    }
  };
  const initByArray = (key) => {
    init(19650218);
    let i = 1, j = 0;
    for (let k = Math.max(N, key.length); k; k--) {
      const p = mt[i - 1] ^ (mt[i - 1] >>> 30);
      mt[i] = ((mt[i] ^ Math.imul(p, 1664525)) + key[j] + j) >>> 0;
      i++; j++;
      if (i >= N) { mt[0] = mt[N - 1]; i = 1; }
      if (j >= key.length) j = 0;
    }
    for (let k = N - 1; k; k--) {
      const p = mt[i - 1] ^ (mt[i - 1] >>> 30);
      mt[i] = ((mt[i] ^ Math.imul(p, 1566083941)) - i) >>> 0;
      i++;
      if (i >= N) { mt[0] = mt[N - 1]; i = 1; }
    }
    mt[0] = 0x80000000;
  };
  const uint32 = () => {
    let y;
    if (mti >= N) {
      let kk = 0;
      for (; kk < N - M; kk++) { y = (mt[kk] & UPPER) | (mt[kk + 1] & LOWER); mt[kk] = mt[kk + M] ^ (y >>> 1) ^ (y & 1 ? MATRIX_A : 0); }
      for (; kk < N - 1; kk++) { y = (mt[kk] & UPPER) | (mt[kk + 1] & LOWER); mt[kk] = mt[kk + (M - N)] ^ (y >>> 1) ^ (y & 1 ? MATRIX_A : 0); }
      y = (mt[N - 1] & UPPER) | (mt[0] & LOWER);
      mt[N - 1] = mt[M - 1] ^ (y >>> 1) ^ (y & 1 ? MATRIX_A : 0);
      mti = 0;
    }
    y = mt[mti++];
    y ^= y >>> 11;
    y ^= (y << 7) & 0x9d2c5680;
    y ^= (y << 15) & 0xefc60000;
    y ^= y >>> 18;
    return y >>> 0;
  };
  // la llave: los trozos de 32 bits del entero, el menos significativo primero (como CPython); 0 da [0]
  const llave = [];
  let n = Math.abs(Math.floor(semilla));
  do { llave.push(n % 0x100000000); n = Math.floor(n / 0x100000000); } while (n > 0);
  initByArray(llave);

  const random = () => { const a = uint32() >>> 5, b = uint32() >>> 6; return (a * 67108864 + b) / 9007199254740992; };
  const getrandbits = (k) => uint32() >>> (32 - k);
  return {
    random,
    uint32,
    expovariate: (lam) => -Math.log(1 - random()) / lam,
    randrange: (n) => { const k = Math.floor(Math.log2(n)) + 1; let r = getrandbits(k); while (r >= n) r = getrandbits(k); return r; },
    uniform: (a, b) => a + (b - a) * random(),
  };
}

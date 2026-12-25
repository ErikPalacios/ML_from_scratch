// La caja de disparo: lee el encoder (A y B), y por cada pulso manda UN disparo a la cámara y enciende UNA de las dos luces.
// Va en un microcontrolador, en interrupciones; aquí la lógica se prueba en la compu:  c++ -std=c++17 disparo.cpp -o /tmp/disparo && /tmp/disparo
#include <cstdint>
#include <cstdio>

// region logica
struct Disparo {
  int64_t posicion = 0;      // dónde va la lámina, en pulsos; baja si retrocede. Con 32 bits se desborda en 19 horas de marcha
  int64_t lejos = 0;         // lo más lejos que ha llegado
  uint64_t lineas = 0;       // disparos mandados
  bool claro = false, oscuro = false, camara = false;

  // Se llama en CADA cambio del canal A, de subida y de bajada. Solo cuentan los que pasan con B abajo: ahí la subida es
  // avanzar y la bajada es retroceder. Si la lámina vibra sobre un mismo filo, suma uno, resta uno, y queda en cero.
  void cambiaA(bool a, bool b) {
    camara = claro = oscuro = false;
    if (b) return;
    posicion += a ? 1 : -1;
    if (posicion <= lejos) return;           // retrocedió o está recorriendo lo que ya se vio: no se repite ni una línea
    lejos = posicion;
    dispara();
  }

  // Con la línea parada y bloqueada, un reloj llama a esto para ajustar la óptica y tomar la placa blanca. No mueve el metro.
  void dispara() {
    const bool par = (lineas % 2) == 0;      // pares: campo claro; nones: campo oscuro. Nunca las dos juntas
    claro = par; oscuro = !par; camara = true;
    lineas++;
  }
};
// endregion

// region prueba
struct Banco {                               // genera A y B como los da el encoder: cuatro cambios por pulso
  Disparo d;
  int64_t cuarto = 0;
  uint64_t claros = 0, oscuros = 0, juntas = 0, seguidas = 0;
  bool a = false, antes = false;
  void mueve(int paso) {                     // un cuarto de pulso, hacia adelante (+1) o hacia atrás (−1)
    cuarto += paso;
    const int f = int(((cuarto % 4) + 4) % 4);
    const bool a2 = f == 1 || f == 2, b = f == 2 || f == 3;
    if (a2 == a) return;                     // cambió B: la caja ni se entera
    a = a2; d.cambiaA(a, b);
    if (!d.camara) return;
    claros += d.claro; oscuros += d.oscuro; juntas += d.claro && d.oscuro; seguidas += d.claro == antes; antes = d.claro;
  }
  void pulsos(int n) { for (int i = 0; i < 4 * (n < 0 ? -n : n); i++) mueve(n < 0 ? -1 : 1); }
};

int main() {
  Banco p;
  auto vibra = [&] { for (int f = 0; f < 4; f++) { for (int i = 0; i < 1000; i++) { p.mueve(1); p.mueve(-1); } p.mueve(1); } };   // y avanza un pulso
  p.pulsos(12500);                                                    // un metro hacia adelante
  vibra();                                                            // la línea para, y la lámina tiembla en su lugar
  p.pulsos(-300);                                                     // se regresa 24 mm
  vibra();
  p.pulsos(12798);                                                    // arranca otra vez, hasta completar dos metros
  const auto n = [](uint64_t x) { return (unsigned long long)x; };
  printf("disparos: %llu (campo claro %llu, campo oscuro %llu)\n", n(p.d.lineas), n(p.claros), n(p.oscuros));
  printf("las dos luces juntas: %llu veces; dos disparos seguidos con la misma luz: %llu veces\n", n(p.juntas), n(p.seguidas));
  Banco viejo; viejo.d.posicion = viejo.d.lejos = INT32_MAX - 10; viejo.pulsos(1000);
  printf("después de 172 km sin reiniciar, 1,000 pulsos dan %llu disparos\n", n(viejo.d.lineas));
  const bool bien = p.d.lineas == 25000 && p.claros == p.oscuros && !p.juntas && !p.seguidas && viejo.d.lineas == 1000;
  printf("%s\n", bien ? "BIEN: 2 m son 25,000 disparos, aunque la lámina se regrese y vibre 8,000 veces en su lugar" : "MAL");
  return bien ? 0 : 1;
}
// endregion

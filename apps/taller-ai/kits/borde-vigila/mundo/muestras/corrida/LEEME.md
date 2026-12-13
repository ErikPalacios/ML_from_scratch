# La corrida de MUESTRA (estación 8, «Vigilar lo que no ves»)

**MUESTRA**: la forma exacta de lo que guarda el receptor de tu Mac (la tabla `metricas`, registros `metricas v1`, y los
eventos de la estación 6), con números **inventados** por `hacer_muestras.py` (semilla fija). Nada de esto se midió en una
Jetson. Sirve para escribir y probar tu `pipeline/` antes de tener datos de verdad; con los tuyos:
`DOJO_RECIBIDO=~/dojo-b6/recibido/recibido.db python3 pipeline/…`.

- `metricas.jsonl`: una línea por registro, `{"recibido": <hora de tu Mac al llegar>, "registro": {…}}`, en orden de llegada.
- `eventos.csv`: un renglón por producto (solo las columnas que usa la vigilancia; `arranque` con sus primeros 8 caracteres),
  en orden de llegada.

Lo que pasa (hora de tu Mac, −06:00, 2026-12-15): 08:00–10:00 normal (la referencia de campo) · 10:00–10:20 sin red (llega
todo junto a las 10:20) · 10:30–11:00 baja la luz · 11:05–11:15 la banda parada · 11:20–11:26 corte de luz (otro `boot_id`;
el reloj de la Jetson vuelve 7 min atrás, sin pila ni internet) · 11:35–11:39 se reinicia el contenedor · 11:40–12:00 el
modelo duda más con las imágenes iguales.

De dónde salen los números que no son inventados: 18.8 FPS y el modo 5 W (estación 4), 1.5 s por producto (estación 3), 7 %
de dudosos (la vigilancia de MUESTRA de la estación 7 confirmó 7.4 %), los topes de 5 W (640 MHz de GPU, 2 núcleos a
918 MHz: guía de L4T 32.7.1), PMIC-Die fija en 100 °C (NVIDIA). Inventados: temperaturas, memoria, brillo (≈ 128) y nitidez
(≈ 2.3) de la cámara de la banda, los tiempos de llegada.

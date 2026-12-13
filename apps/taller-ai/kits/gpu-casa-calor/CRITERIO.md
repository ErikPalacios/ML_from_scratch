# El criterio, escrito antes de medir

Se escribió el 2026-12-12, antes de que ninguna corrida larga se hiciera en la laptop. Sus números viven en `caso.env` (`RETENCION_MIN_PCT`, `TEMP_MAX_C`, `ERRORES_MAX`, `EMPATE_PCT`) y `mundo/sostenida.py` guarda su huella (sha256) en cada `carga.json`. Si alguien los cambia después de medir, `pipeline/estable.py` lo nota y esa corrida no cuenta: hay que volver a medir.

**Por qué antes.** Con el calor es todavía más tentador mover la raya: después de 20 minutos viendo bajar la curva, «85 % es mucho, 80 % está bien» suena razonable. Si la raya se escoge viendo la curva, la configuración «estable» es la que ya querías. Escrita antes, la medición decide.

## Qué es «estable»

Una configuración es **estable** si, en su corrida de 20 minutos (`DURACION_MIN`) con la carga del aula sin pausa:

1. **En el último minuto escribe al menos el 85 % de lo que escribía en el primero** (`RETENCION_MIN_PCT=85`). Son los tokens por segundo de todo el motor (lo que escribe la GPU para todos juntos), contados con el contador del motor en `/metrics`, en el minuto 1 y en el minuto 20. Es la cifra del caso: «que a los 20 min la laptop escriba al menos el 85 % de lo que escribía en el primer minuto». Un minuto entero y no 10 segundos: el contador de llama.cpp sube a saltos y 10 segundos pueden caer entre dos saltos.
2. **El p95 de la temperatura de la GPU en los últimos 5 minutos es ≤ 85 °C** (`TEMP_MAX_C=85`). p95 y no el máximo: una lectura suelta no tumba la corrida; 15 de los últimos 300 segundos sí. **[supuesto]**: NVIDIA no publica a qué temperatura frena esta tarjeta de laptop (cada fabricante la ajusta); 85 °C es la misma raya de «ojo» de la estación 2.
3. **Ninguna pregunta falla** (`ERRORES_MAX=0`). Una laptop que se calienta tanto que el motor se cae no es estable aunque su curva se vea bien.

## Cuál configuración se queda

1. Fuera las corridas que no pasan, las que duraron menos de 20 minutos y las que se midieron con otro criterio (otra huella).
2. Gana la que **escribe más tokens por segundo en los últimos 5 minutos**: lo sostenido, no el arranque.
3. Si dos quedan a menos del 5 % una de otra (`EMPATE_PCT`), gana la **más fría** (p95 de la temperatura de los últimos 5 minutos): dura más y hace menos ruido en el salón.
4. Si ninguna pasa, no hay configuración estable: el informe lo dice, dice cuál se acercó más y qué palanca sigue (menos personas a la vez, el modo de energía, una base con ventilador). No se baja la raya.

## Lo que el criterio no mide (y se dice en el informe)

- **Lo que vive cada persona** (TTFT, TPOT): eso lo midió la estación 6 con su escalera. Aquí la pregunta es si la laptop *sostiene* lo que la estación 6 midió en frío. Si la configuración estable atiende a menos personas que la de la estación 6, la estación 8 pone a las demás en la fila del gateway.
- **Horas**: 20 minutos dicen si llega a un equilibrio; una clase de 1.5 h puede ser distinta si el cuarto se calienta. Por eso la gráfica se mira entera, no solo los dos minutos del criterio.
- **El cuarto**: la temperatura ambiente cambia todo. El informe pide anotarla en cada corrida (el segundo argumento de `mac/calor.sh`: `bash mac/calor.sh base "en la mesa, 26 °C"`).

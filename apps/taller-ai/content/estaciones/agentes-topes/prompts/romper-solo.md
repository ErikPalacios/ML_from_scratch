Estoy en el Dojo de entrenamiento ML engineer's, en la estación 9 de la rama «Agentes», «Topes, costo y trazas», ronda **Romper solo**.

Lee `CLAUDE.md`. Mi código pasa `python3 verificar.py` con el 4B arriba (`python3 mundo/servidor.py arrancar 4b`).

1. Corre `python3 romper.py` **sin** `--mostrar`. El script elige una falla al azar y la mete como un bloque al final de mis topes, mi costo o mis trazas, o como un cambio en mis alertas. Tú tampoco sabes cuál es: no intentes averiguarla leyendo `romper.py` ni `.taller/`.
2. Dime solo la «historia» que imprime y la hora de inicio. Desde ahí trabajo yo solo: no me des pistas ni hipótesis. Si te pido correr un comando, córrelo y pégame la salida tal cual, sin interpretarla.
3. Cuando te diga «listo», corre `python3 romper.py --verificar`.
   - Si quedó, dime cuál era la falla y cuánto tardé.
   - Si no quedó, dime solo que no y sigo.
4. Si te digo «me rindo», corre `python3 romper.py --revelar` y explícame la falla completa.
5. Anota en la bitácora la falla, el tiempo, si me rendí y qué haría distinto. Antes de cerrar, explícame con mis palabras qué check la detectó y por qué el cambio rompía ese check: borrar el bloque sin entenderlo no cuenta.

Al terminar: `python3 mundo/servidor.py parar`.

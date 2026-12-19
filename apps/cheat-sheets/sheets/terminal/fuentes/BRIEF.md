# Brief: «La terminal para ML», hoja rápida (web + PDF A3)

## Qué es
La hoja rápida de la semana 0 del Entreno (`apps/taller-ai/kits/entreno/ejercicios/00-arranque/`). Tiene la forma de
la hoja de pandas que el dueño usa como modelo:
- un solo `generar.py`;
- las tarjetas son datos;
- cada salida es real;
- pestañas en una fila;
- rejilla de tarjetas numeradas;
- al final, «Trampas que no truenan»;
- PDF A3 horizontal.

## Reglas que no se rompen
1. **Ninguna solución de los ejercicios.** Las tarjetas enseñan la herramienta con ejemplos de Alba, nunca la respuesta
   de un ejercicio. Antes de agregar una tarjeta, compárala con cada ENUNCIADO y con las preguntas de Predice y de
   Inspecciona. Si se puede copiar como respuesta (mismo archivo, filtro, campo, umbral o comando), cámbiala.
2. **Mundo Alba**, el marketplace ficticio de Sensei, en miniatura: un CSV de 6 publicaciones, 2 días de log JSONL de
   6 líneas cada uno, 3 subidas con `meta.json`, videos de 2 a 3 s y fotos hechas con ffmpeg, un `.DS_Store`, un
   `etiquetas.json` y un proyecto de uv con su lock. Nada de fábricas, máquinas, paros, turnos, cámaras fijas ni NVR,
   y nunca el nombre del dueño.
3. **Salidas reales.** `generar.py` corre cada código y pega lo que salió, errores y código de salida incluidos. Nada
   se escribe a mano. Un «Ojo» no repite números que cambian por máquina, como los bytes de los videos.
4. **Mac y WSL2 por igual.** Cada código corre en la Mac (zsh limpio, BSD) y en Ubuntu 24.04 (bash, GNU, en Docker).
   - Si las salidas son iguales, la tarjeta muestra una.
   - Si cambian, muestra las dos.
   - La tarjeta de `uv run` corre solo en la Mac (necesita red y Python) y lo dice.
5. **Contenido:** unas 50 tarjetas (el formato pide 35 a 45; el dueño pidió sumar -A/-B y las opciones que faltaban), solo lo que se teclea en un trabajo de ML/AI. Cada tarjeta enseña una cosa y
   los nombres dicen qué son. Español, con los comandos y las opciones en su idioma. Entre 6 y 8 trampas.

## Forma de una tarjeta (en `SECCIONES`)
- **Sección:** `id` (sin guion: el hash `#id-3` lleva a la tarjeta 3), `titulo`, `corto` (la pestaña), `que`, `color` y `tarjetas`.
- **Tarjeta:**
  - `titulo`;
  - `fn`: lo que enseña; va en el chip y resaltado en el código;
  - `cmd` (comando de shell, una línea por renglón) o `py` (Python, con `Path` ya importado; se muestra el valor de la última expresión);
  - opcionales: `params` (`[(pieza, qué hace)]`), `ojo` (una línea), `solo_mac`;
  - en Trampas: `cmd` es «✖ así» y `bien` es «✔ así sí».

## Regenerar
```bash
docker build -t hoja-terminal-gnu -f Dockerfile.gnu .
```
```bash
uv run generar.py --mostrar
```
`--mostrar` imprime cada código con su salida, para revisarlas todas antes de publicar. El script avisa si una salida
trae una ruta temporal o sale vacía. Después corre `node tools/build.mjs` y vuelve a imprimir el PDF desde `dist/`
servido, como dice el README.

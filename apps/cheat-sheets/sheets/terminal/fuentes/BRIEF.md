# Brief: «La terminal para ML», hoja rápida (web + PDF A3)

## Qué es
La hoja rápida de las semanas 0 y 1 del Entreno, Terminal I y Terminal II
(`apps/taller-ai/kits/entreno/ejercicios/00-terminal-1/` y `01-terminal-2/`). Es la hoja 1 de la serie del Entreno: una
hoja por tema, en el orden en que se aprende (terminal, bash, ffmpeg, Python, numpy, pandas, SQL, OpenCV, pytest; el
plan está en `docs/plan-entreno.md`). Las pestañas van en ese mismo orden: «Moverte» y «Mirar» primero, tuberías y
`jq` después. Tiene la forma de la hoja de pandas que el dueño usa como modelo:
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
   6 líneas cada uno, 3 subidas con `meta.json`, videos de 2 a 4 s y fotos hechas con ffmpeg, un `.DS_Store` y un
   `etiquetas.json`. Cada archivo lleva una fecha fija (la de su día en Alba) para que `ls -l` y `ls -t` den lo mismo
   en cada regeneración. Nada de fábricas, máquinas, paros, turnos, cámaras fijas ni NVR, y nunca el nombre del dueño:
   por eso el detalle de `ls` va con `-n` (dueño en número) y ninguna tarjeta imprime `~` ni la carpeta personal.
3. **Salidas reales.** `generar.py` corre cada código y pega lo que salió, errores y código de salida incluidos. Nada
   se escribe a mano. Un «Ojo» no repite números que cambian por máquina, como los bytes de los videos.
4. **Mac y WSL2 por igual.** Cada código corre en la Mac (zsh limpio, BSD) y en Ubuntu 24.04 (bash, GNU, en Docker).
   - Si las salidas son iguales, la tarjeta muestra una.
   - Si cambian, muestra las dos.
   - `solo_mac` sigue disponible para una tarjeta que no pueda correr en Docker; hoy ninguna lo usa.
   - Las dos corren con `TZ=UTC`, para que las horas de `ls -l` coincidan.
5. **Contenido:** unas 60 tarjetas (el formato pide 35 a 45; el dueño pidió sumar -A/-B y las opciones que faltaban, y
   la semana 0 sumó «Moverte»), solo lo que se teclea en un trabajo de ML/AI. Cada tarjeta enseña una cosa y los nombres
   dicen qué son. Español, con los comandos y las opciones en su idioma. Entre 6 y 9 trampas.
6. **Un tema por hoja.** Aquí no va nada de Python (`uv` y `pathlib` son el principio de la hoja `python`) ni de scripts,
   variables, procesos o ssh (hoja `bash`). Si una tarjeta nueva no es de las semanas 0 o 1, va en otra hoja.
7. **Los números de las tarjetas no se mueven.** Cada ENUNCIADO del Entreno enlaza a su tarjeta exacta
   (`https://hojas.trueml.app/terminal/#find-5`): una tarjeta nueva va al final de su pestaña. Si hay que quitar o
   reordenar, hay que corregir los enlaces en `apps/taller-ai/kits/entreno/ejercicios/`.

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

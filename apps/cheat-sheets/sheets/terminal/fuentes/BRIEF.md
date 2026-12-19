# Brief: «La terminal: find, grep, pipes, jq y xargs» (hoja web + PDF)

## Para quién y para qué
- **Persona:** practica la semana 0 del Entreno (`apps/taller-ai/kits/entreno/ejercicios/00-arranque/`, 11 ejercicios). Usa una Mac (zsh, herramientas BSD) y Windows con WSL2 Ubuntu (bash, herramientas GNU); las dos cuentan igual.
- **Meta:** lo que pide un trabajo de ML/AI en una empresa de producto: moverse por carpetas de datos y logs sin miedo, con `find`, `grep`, tuberías, `jq` y `xargs`, más lo poquito de `uv` y `pathlib` que pide la semana 0.
- **Idioma:** español neutro, tuteo, términos técnicos en inglés. Lenguaje simple: cada concepto se define antes de usarse, con analogías correctas y números fáciles de recordar.

## Reglas que no se rompen
1. **Ninguna solución de los ejercicios.** Las tarjetas enseñan la herramienta con otros ejemplos de Alba, nunca la respuesta de un ejercicio. Antes de agregar un ejemplo, compáralo con lo que pide cada ENUNCIADO: si se puede copiar y pegar como respuesta (misma carpeta, mismo filtro, mismo campo y mismo umbral), cámbialo.
2. **Mundo Alba** (el marketplace ficticio de `apps/sensei/content/empresa.json`): publicaciones, vendedores, subidas de fotos y videos, logs del clasificador. Nada de fábricas, máquinas, paros, turnos, cámaras fijas ni NVR, y nunca el nombre del dueño.
3. **Salidas reales.** Cada ejemplo corre de verdad sobre el `mundo/` del kit y la página muestra lo que imprimió. No se escribe una salida a mano.
4. **Mac y WSL2 por igual.** Si la salida cambia, la página muestra las dos (pestañas Mac / WSL2); si no, «igual en Mac y WSL2».
5. Cada flag y cada dato se revisa contra la documentación (`man` de la Mac, manuales de GNU, manual de jq 1.7, docs de uv y de `pathlib`).

## Archivos
- `autor.py`: la fuente del contenido (strings de Python). `python3 autor.py` escribe `content.json`.
- `content.json`: `{titulo, pestanas, semana0, secciones}`.
  - `pestanas`: `[[id, etiqueta], …]` (terminal, jq, macwsl, python, trampas).
  - `semana0`: `[[ejercicio, título, [ids de tarjeta]], …]`, el mapa «qué tarjetas sirven para cada ejercicio». Solo apunta a tarjetas; nunca dice cómo se resuelve.
  - `secciones[]`: `{id, num, pestana, titulo, pregunta, intro}` más una de estas:
    - `tarjetas[]`: `{id, titulo, que, sintaxis, piezas: [[pieza, qué hace]], ejemplos[], memo, ojo?}`;
    - `bolsillo[]` (sección 0);
    - `trampas[]`: `{id, titulo, mal: ejemplo, bien: ejemplo, porque}`.
  - Un **ejemplo** es `{id, cmd, nota, donde?, solo?, zsh_interactivo?}`.
    - `donde: "kit"` corre en la carpeta del kit, de solo lectura (para `uv`). Si no se da, corre en una copia nueva de `mundo/`.
    - `solo: "mac"` no corre en Ubuntu.
    - `zsh_interactivo` corre en un zsh interactivo de verdad (para el `#` al teclear).
  - Texto: `**negrita**`, `*cursiva*`, `` `código` `` y `{variable}` en la sintaxis.
- `capturar.mjs --kit <kit con mundo/ generado> [--solo id1,id2]`: corre cada ejemplo y escribe `salidas.json`.
  - En la Mac usa zsh limpio (`env -i`, `/bin/zsh -f`) con las herramientas del sistema; los ejemplos con `python` usan el `.venv` del kit.
  - En GNU usa Docker con la imagen `hoja-terminal-gnu` (`Dockerfile.gnu`: Ubuntu 24.04 + jq + python3).
  - Guarda las versiones de cada herramienta. Avisa si una salida trae rutas temporales o sale vacía.
- `gen-terminal.mjs build|pdf`: arma `../terminal.html` (y con `pdf`, `../terminal.pdf` desde `file://`). Falla si a un ejemplo le falta su salida o si el comando cambió desde la captura.

## Regenerar
```bash
docker build -t hoja-terminal-gnu -f Dockerfile.gnu .
```
```bash
python3 autor.py
```
```bash
node capturar.mjs --kit <copia del kit con mundo/ y .venv>
```
```bash
node gen-terminal.mjs build
```
Para la copia del kit, usa una copia temporal de `apps/taller-ai/kits/entreno` y genera ahí el mundo con `uv run python -c "from entreno.acciones import generar_mundo; generar_mundo()"` (lo mismo que hace `entreno hoy` la primera vez, sin tocar el progreso); la semilla es fija, así que el mundo sale igual (solo cambian los tamaños de los videos de ffmpeg entre máquinas). El PDF final se imprime desde `dist/` servido, como dice el README.

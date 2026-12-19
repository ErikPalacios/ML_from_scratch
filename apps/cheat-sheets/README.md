# Cheat sheets ML

Hojas de estudio para el trabajo de ML engineering, con versión web y PDF para imprimir. Las hojas salen del curso [Ronda de Diseño ML](../ml-system-design) y usan sus ejemplos (C01).

- **Sitio:** portada con una tarjeta por hoja; cada hoja en `/<id>/` con su PDF al lado. Las hojas del Entreno llevan `"entreno": N` en `sheets.json` (su número en el orden en que se aprenden) y salen en su propia sección de la portada, «Entreno: una hoja por tema, en orden».
- **Tema:** claro, oscuro o como el sistema. Se elige en la barra de arriba (portada y cada hoja), vale para todo el sitio y se recuerda en el navegador; imprimir siempre sale en claro.
- **Sin conexión:** después de la primera visita, la portada y las hojas abren sin internet (service worker). Un PDF queda guardado cuando lo abres. Las fuentes son las del sistema: no se pide nada a Google Fonts.
- **Diseño TrueML:** el de la Ronda y el Dojo (fondo cuadriculado, tarjetas redondeadas, código sobre azul marino, botones amarillos en relieve, la franja de 6 colores y la T de vidrio). Las hojas no lo traen: lo pega el build (ver «Diseño» abajo), así que se siguen generando igual.
- **Hojas actuales:**
  - `estimaciones`: formulario de las estimaciones del C01;
  - `docker`: cheat sheet de Docker, con el laboratorio Iris completo (gateway y model server, paso a paso), generador de Dockerfile, diagnosticador, revisor de Dockerfile y quiz de errores;
  - `kubernetes`: cheat sheet de Kubernetes, con diagnosticador de pods, revisor de YAML (sus reglas, en el navegador) y quiz de errores;
  - `recorrido`: «Del dato a producción», el C01 de punta a punta como un mapa de metro, con fichas de herramientas, patrones, casos y un quiz de síntomas;
  - `git`: cheat sheet de Git y GitHub Actions, con grafos de commits antes y después, diagnosticador, revisor de workflows (sus reglas, en el navegador) y quiz de errores;
  - `triton`: «De PyTorch a Triton», del checkpoint a un servicio medido (ONNX, paridad, TensorRT, model repository, batching, clientes y perf_analyzer), con figuras a escala, diagnosticador, revisor de config.pbtxt (su parser de protobuf en texto y sus reglas, en el navegador) y quiz de errores;
  - `gateway`: «El gateway: FastAPI en producción», la API entre los clientes y Triton (async contra hilos, contrato, timeouts y reintentos, admisión, degradación, salud y apagado, observabilidad, tests y rendimiento), con figuras de cada proceso, diagnosticador, revisor de código del gateway (su escáner de Python y sus reglas, en el navegador) y quiz de errores;
  - `prometheus`: «Prometheus y Grafana», de un contador en el código al aviso en el teléfono (tipos de métrica, scrape, PromQL, histogramas, reglas, Alertmanager, Grafana, SLOs con burn rate y Kubernetes), con figuras a escala de cada proceso, diagnosticador (comandos que se copian y pantallas que se abren), revisor de reglas de alerta (lee el YAML con js-yaml de cdnjs; sus reglas, en el navegador) y quiz de errores;
  - `vllm`: «Serving de LLMs con vLLM», de los tokens al gateway de LLMs del C10 (prefill y decode, KV cache y VRAM, vllm serve y sus flags, la API compatible con OpenAI con streaming, continuous batching, TTFT y TPOT, paralelismo, cuantización y optimizaciones), con figuras a escala, diagnosticador, calculadora de VRAM y KV cache (un port de vram_calc.py del C10, sin librerías) y quiz de errores;
  - `terminal`: «La terminal para ML», la hoja 1 del Entreno (semanas 0 y 1, Terminal I y II): 63 tarjetas en 10 pestañas (moverte, mirar, shell, find, grep, tuberías, salida, xargs, jq y «Trampas que no truenan»), cada una con la salida real de su comando en la Mac (zsh y BSD) y en WSL2 (Ubuntu, GNU) sobre un mundo chico de Alba, sin las respuestas de los ejercicios.

## Estructura

```
sheets.json              una entrada por hoja: id, título, tema, etapas de la T y tono, resumen, línea de muestra, datos, archivos, fecha
sheets/<id>/             la página de la hoja (HTML con las fórmulas ya en MathML) y su PDF
sheets/<id>/fuentes/     lo que genera esa página: contenido y generador
site/                    portada (hub.html), trueml-hojas.css (el diseño TrueML de las hojas), service worker, manifest e íconos
vendor/trueml/           copia del sistema de diseño TrueML (la fuente es apps/trueml; se actualiza con su sync.mjs)
tools/build.mjs          arma dist/: portada + una carpeta por hoja + sw.js con el hash del build
tools/check.mjs          revisa dist/ en Chrome: ancho en celular, tablet y oscuro; páginas sin conexión
```

## Diseño

El build viste cada hoja con TrueML sin tocar su archivo:

- pega en su `<style>` `vendor/trueml/tokens.css` y `site/trueml-hojas.css`. Esta capa pasa los nombres de color de las hojas (`--accent`, `--hi`, `--cpu`, `--kv`, `--ln-semanas`…) a los colores de TrueML con el mismo significado («azul = CPU», «ámbar = espera»…), en claro y en oscuro, y les da la forma del Dojo. Imprimir sale siempre en claro, con el código sobre blanco;
- agrega la franja de 6 colores, la barra (la T de vidrio, TrueML, volver a todas las hojas, el tema y el PDF) y, junto al kicker del hero, la T chica con las etapas de la hoja;
- quita los enlaces a Google Fonts y pone `data-hoja="<id>"` en `<html>` para los ajustes de una sola hoja (las gráficas de estimaciones en el celular, el mapa del recorrido sobre azul marino).

En `sheets.json`, cada hoja dice sus `etapas` de la T (ids de `vendor/trueml/etapas.json` o `"todas"`) y su `tono`: la etapa cuyo color lleva el número de cada sección (`datos`, `modelo`, `api`, `contenedor`, `orquestacion`, `monitoreo`, o `tinta` para una hoja que cruza varias). La portada enciende en la T las etapas de la hoja por la que pasa el cursor (`vendor/trueml/cliente.js`).

Los PDF se imprimen desde `dist/` servido, para que salgan con el diseño TrueML (impresos así el 2026-11-04):

```bash
npm run build && (cd dist && python3 -m http.server 4399) &
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --no-pdf-header-footer --virtual-time-budget=10000 --print-to-pdf=sheets/<id>/<pdf> --user-data-dir=$(mktemp -d) http://localhost:4399/<id>/
npm run build   # otra vez: el tamaño del PDF nuevo va en la barra y en la portada
```

Al imprimir mandan las medidas de cada hoja: el build vuelve a poner sus bloques `@media print` después de la capa TrueML (que en pantalla agranda rellenos y letras) y detrás los de la capa, para que los colores sigan siendo los de TrueML. Sin eso, las tarjetas se salían a páginas casi vacías.

## Comandos

```bash
npm run build      # arma dist/
npm run check      # arma dist/ y lo revisa (usa tools/browser-check.mjs de ml-system-design)
npx vercel --prod --yes   # desde esta carpeta: sube a Vercel (proyecto cheat-sheets-ml)
```

Vercel corre `node tools/build.mjs` (sin dependencias) y publica `dist/`. `.vercelignore` deja fuera las fuentes.

Con el repositorio conectado a Vercel, un push a `main` publica solo si **el último commit del push** toca esta carpeta: si
los cambios de las hojas van en un commit anterior del mismo push, Vercel cancela el build («Ignored Build Step») y el
sitio se queda como estaba. Deja al final el commit que toca `apps/cheat-sheets/` (visto el 2026-12-19).

## Agregar una hoja

1. Genera la página con el mismo diseño. Toma como base `sheets/docker/fuentes/`: un JSON de contenido y un generador que pasa el TeX a MathML con Chrome.
2. Crea `sheets/<id>/` con dos archivos:
   - la página completa (con `<!doctype html>`, `<title>`, `<style>` y `<div class="wrap">`);
   - su PDF, impreso de esa misma página con Chrome:
     ```bash
     "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --no-pdf-header-footer --virtual-time-budget=10000 --print-to-pdf=<id>.pdf --user-data-dir=$(mktemp -d) file://$PWD/<pagina>.html
     ```
3. Agrega su entrada a `sheets.json`.
4. Corre `npm run check` y después súbelo a Vercel.

## Regenerar las hojas actuales

- **Docker:** `node sheets/docker/fuentes/gen-docker.mjs build` escribe dos archivos:
  - `sheets/docker/cheatsheet-docker.html`;
  - `fuentes/out/artifact.html`, la versión para el Artifact de claude.ai.

  El contenido está en `content-w1/2/3.json` y se revisó contra la documentación de Docker 29.x. El contrato del contenido está en `BRIEF.md`.

  El laboratorio Iris (la sección después de los errores) sale de `fuentes/content-lab-iris.json` y de una copia de los archivos del lab en `fuentes/lab-iris/`, con las rutas de iris-lab (repo Caso1). `lab-iris/manifest.json` dice de dónde salió cada archivo (el repo en un commit, el repo sin commit, o un bloque de `CHEATSHEET_PROMPT.md`, probado o borrador), con su sha256 y la fecha. El build no lee el otro repo para armar la página; si la carpeta de iris-lab existe en esta máquina, avisa cuando un archivo copiado ya no es igual a su fuente. También avisa si un comando, un fragmento o una salida de la sección no está tal cual en el prompt, o si el texto y los `requirements.txt` copiados no cuentan los mismos paquetes. Desde `fuentes/`:
  - `node lab-iris.mjs check`: las mismas revisiones, sin armar la página;
  - `node lab-iris.mjs snapshot`: vuelve a copiar desde iris-lab y actualiza el manifest (después, revisa el texto de la sección).

  El generador de Dockerfile (solo en la web) vive en `fuentes/generador.mjs`: una función pura de las respuestas al Dockerfile, el `.dockerignore` y los comandos de build y run, con la tabla de versiones y tags (y los textos que llegan al archivo) al inicio, para revisarlas en un solo lugar. `gen-docker.mjs` la importa y pega en la página la misma fuente. Sus tests: `node --test generador.test.mjs` desde `fuentes/` (recorren todas las combinaciones recomendadas con las 16 reglas del revisor, sin contar las que no aplican a un worker o a un entrenamiento, como HEALTHCHECK y EXPOSE; ≈ 2–3 min). El build corre los presets y una muestra de combinaciones en node y otra vez en Chrome, y falla si no dan lo mismo o si hay hallazgos. Descargas: en el sitio, cada archivo (Blob) y un `.zip` con Dockerfile, `.dockerignore` y `build-and-run.md`; en el visor de Artifacts de claude.ai, solo el `.zip`, con `window.claude.use('downloads')` (el Artifact se publica con `capabilities: {downloads: true}`; mientras el visor no contesta, no hay botón de descarga).
- **Kubernetes:** `node sheets/kubernetes/fuentes/gen-k8s.mjs build` escribe `sheets/kubernetes/cheatsheet-kubernetes.html` y `fuentes/out/artifact.html` con el mismo paso de MathML que Docker; el contenido está en `content-w1/2/3.json`, revisado contra Kubernetes 1.37, con el contrato en `BRIEF.md`, y el revisor de YAML lee los manifests con js-yaml de cdnjs (el service worker lo guarda para usarlo sin conexión).
- **Git y GitHub Actions:** `node sheets/git/fuentes/gen-git.mjs build` escribe `sheets/git/cheatsheet-git.html` y `fuentes/out/artifact.html` con el mismo paso de MathML (con `pdf` en vez de `build` también imprime `cheatsheet-git.pdf`); el contenido está en `content-w1/2/3.json`, con el contrato en `BRIEF.md`, y el revisor de workflows lee el YAML con el mismo js-yaml de cdnjs que el de Kubernetes.
- **De PyTorch a Triton:** `node sheets/triton/fuentes/gen-triton.mjs build` escribe `sheets/triton/cheatsheet-triton.html` y `fuentes/out/artifact.html` con el mismo paso de MathML (con `pdf` en vez de `build` también imprime `cheatsheet-triton.pdf`); el contenido está en `content-w1/2/3.json`, con el contrato en `BRIEF.md`, y el revisor de config.pbtxt lee el archivo con un parser de protobuf en texto propio (sin librerías: funciona sin conexión).
- **El gateway (FastAPI en producción):** `node sheets/gateway/fuentes/gen-gateway.mjs build` escribe `sheets/gateway/cheatsheet-gateway.html` y `fuentes/out/artifact.html` con el mismo paso de MathML (con `pdf` en vez de `build` también imprime `cheatsheet-gateway.pdf`); el contenido está en `content-w1/2/3.json`, con el contrato en `BRIEF.md`, y el revisor de código lee el Python con un escáner por líneas propio, el de las reglas de `content-w1.json` (sin librerías: funciona sin conexión).
- **Prometheus y Grafana:** `node sheets/prometheus/fuentes/gen-prom.mjs build` escribe `sheets/prometheus/cheatsheet-prometheus.html` y `fuentes/out/artifact.html` con el mismo paso de MathML (con `pdf` en vez de `build` también imprime `cheatsheet-prometheus.pdf`); el contenido está en `content-w1/2/3.json`, con el contrato en `BRIEF.md`, y el revisor de reglas lee el YAML con el mismo js-yaml de cdnjs que los de Kubernetes y Git. El build también corre el revisor en Chrome: el `alerts.yml` del C01 tiene que dar 0 hallazgos.
- **Serving de LLMs con vLLM:** `node sheets/vllm/fuentes/gen-vllm.mjs build` escribe `sheets/vllm/cheatsheet-vllm.html` y `fuentes/out/artifact.html` con el mismo paso de MathML (con `pdf` en vez de `build` también imprime `cheatsheet-vllm.pdf`); el contenido está en `content-w1/2/3.json`, con el contrato en `BRIEF.md`. La calculadora compila en el build las fórmulas de `content-w1.json` (solo expresiones) a funciones normales: los checks de los tests del C10 corren en node y otra vez en Chrome, y la página no usa eval ni librerías (funciona sin conexión).
- **La terminal (Entreno, semanas 0 y 1):** `uv run sheets/terminal/fuentes/generar.py` (un solo archivo, sin dependencias, con la forma de la hoja de pandas) crea el mundo de Alba en una carpeta temporal (con ffmpeg, y con fechas fijas en cada archivo), corre cada tarjeta en zsh limpio de la Mac y en Ubuntu con Docker (imagen `hoja-terminal-gnu`: `docker build -t hoja-terminal-gnu -f Dockerfile.gnu .` desde `fuentes/`) y escribe `sheets/terminal/terminal.html`; con `--mostrar` imprime todas las salidas para revisarlas. Las salidas no se escriben a mano y ninguna tarjeta trae la solución de un ejercicio: el contrato está en `BRIEF.md`. El PDF es A3 horizontal.
- **Estimaciones:** `node sheets/estimaciones/fuentes/gen.mjs <dir>` escribe `head.html`, `body.html` y `src.html` (con KaTeX). El paso que pasa el TeX a MathML es el mismo que el modo `build` de `gen-docker.mjs`.
- **Recorrido (Del dato a producción):** `node sheets/recorrido/fuentes/gen-recorrido.mjs` escribe `sheets/recorrido/recorrido.html` y `fuentes/out/artifact.html`; con `pdf` también imprime `recorrido.pdf` con Chrome (el mapa va en una página apaisada). No necesita KaTeX: escribe el HTML directo.
  - El contenido está en `content-w1..w4.json`, con el contrato en `BRIEF.md`. El generador no lo cambia: al final lista los avisos del contenido y las figuras donde un texto no cabe.

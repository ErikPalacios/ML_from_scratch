# Cheat sheets ML

Hojas rápidas para el trabajo de ML engineering, con versión web y PDF para imprimir.

- **Sitio:** portada con una tarjeta por hoja; cada hoja en `/<id>/` con su PDF al lado. Las hojas del Entreno llevan `"entreno": N` en `sheets.json` (su número en el orden en que se aprenden) y salen en su propia sección de la portada, «Entreno: una hoja por tema, en orden».
- **Tema:** claro, oscuro o como el sistema. Se elige en la barra de arriba (portada y cada hoja), vale para todo el sitio y se recuerda en el navegador; imprimir siempre sale en claro.
- **Sin conexión:** después de la primera visita, la portada y las hojas abren sin internet (service worker). Un PDF queda guardado cuando lo abres. Las fuentes son las del sistema: no se pide nada a Google Fonts.
- **Diseño TrueML:** el de la Ronda y el Dojo (fondo cuadriculado, tarjetas redondeadas, código sobre azul marino, botones amarillos en relieve, la franja de 6 colores y la T de vidrio). Las hojas no lo traen: lo pega el build (ver «Diseño» abajo), así que se siguen generando igual.
- **Hojas:** todas son hojas rápidas, con el formato de «La terminal para ML»: pestañas en una fila, tarjetas numeradas, la salida real de cada comando y, al final, «Trampas que no truenan». Son `terminal` (la hoja 1 del Entreno), `docker`, `kubernetes`, `git`, `gateway`, `triton`, `vllm`, `prometheus`, `estimaciones` y `recorrido` («Del dato a producción»). Las reglas del formato están en [`sheets/GUIA.md`](sheets/GUIA.md).
- **Archivo:** las nueve hojas largas de antes (con figuras, laboratorios, diagnosticadores, revisores y calculadoras) se archivaron el 2026-12-31. Siguen en `/archivo/<id>/`, con su índice en `/archivo/`; la portada solo enlaza al índice. No se actualizan, no salen en el sitemap y se guardan para abrir sin conexión cuando las visitas. Un enlace viejo con ancla (`/docker/#capas-cache`, `/recorrido/#est-datos`) que la hoja rápida no tiene lleva a la archivada, en esa sección. Qué trae cada una y cómo se regenera: [`archivo/README.md`](archivo/README.md).

## Estructura

```
sheets.json              una entrada por hoja: id, título, tema, etapas de la T y tono, resumen, línea de muestra, datos, archivos, fecha
sheets/<id>/             la página de la hoja rápida y su PDF
sheets/<id>/fuentes/     lo que genera esa página: generar.py y las salidas guardadas
sheets/GUIA.md           las reglas y la forma de una hoja rápida
archivo/                 las hojas largas de antes: sheets.json, una carpeta por hoja y su README
site/                    portada (hub.html), trueml-hojas.css (el diseño TrueML de las hojas), service worker, manifest e íconos
vendor/trueml/           copia del sistema de diseño TrueML (la fuente es apps/trueml; se actualiza con su sync.mjs)
tools/hoja_rapida.py     el motor de las hojas rápidas (con plantilla-hoja-rapida.html)
tools/pdf.mjs            imprime los PDF desde dist/
tools/build.mjs          arma dist/: portada + una carpeta por hoja + sw.js con el hash del build
tools/check.mjs          revisa dist/ en Chrome: ancho en celular, tablet y oscuro; páginas sin conexión
```

## Diseño

El build viste cada hoja con TrueML sin tocar su archivo:

- pega en su `<style>` `vendor/trueml/tokens.css` y `site/trueml-hojas.css`. Esta capa pasa los nombres de color de las hojas (`--accent`, `--hi`, `--cpu`, `--kv`, `--ln-semanas`…) a los colores de TrueML con el mismo significado («azul = CPU», «ámbar = espera»…), en claro y en oscuro, y les da la forma del Dojo. Imprimir sale siempre en claro, con el código sobre blanco;
- agrega la franja de 6 colores, la barra (la T de vidrio, TrueML, volver a todas las hojas, el tema y el PDF) y, junto al kicker del hero, la T chica con las etapas de la hoja;
- quita los enlaces a Google Fonts y pone `data-hoja="<id>"` en `<html>` para los ajustes de una sola hoja (las gráficas de estimaciones en el celular, el mapa del recorrido sobre azul marino).

En `sheets.json`, cada hoja dice sus `etapas` de la T (ids de `vendor/trueml/etapas.json` o `"todas"`) y su `tono`: la etapa cuyo color lleva el número de cada sección (`datos`, `modelo`, `api`, `contenedor`, `orquestacion`, `monitoreo`, o `tinta` para una hoja que cruza varias). La portada enciende en la T las etapas de la hoja por la que pasa el cursor (`vendor/trueml/cliente.js`).

Los PDF se imprimen desde `dist/` servido, para que salgan con el diseño TrueML: `node tools/pdf.mjs [ids]`.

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

1. Lee [`sheets/GUIA.md`](sheets/GUIA.md) y toma como base el `generar.py` de otra hoja. El motor es `tools/hoja_rapida.py`: corre cada tarjeta en una copia nueva de su mundo, guarda las salidas en `fuentes/salidas.json` y escribe la página con `tools/plantilla-hoja-rapida.html`.
   ```bash
   uv run sheets/<id>/fuentes/generar.py --mostrar
   ```
2. Agrega su entrada a `sheets.json` (el `title` es igual al `<title>` de la página).
3. Imprime el PDF (A3 horizontal) desde el sitio armado, para que salga con el diseño TrueML. Sin ids, imprime todas:
   ```bash
   node tools/pdf.mjs <id>
   ```
4. Corre `npm run check` y publica con un push a `main`.

## Regenerar las hojas

`uv run sheets/<id>/fuentes/generar.py` corre solo las tarjetas nuevas o cambiadas (`--todo`, todas; `--render`, ninguna). Lo que necesita cada hoja (Docker, kind, promtool, Python con sus versiones) está en la cabecera de su `generar.py`.

- **La terminal (Entreno, semanas 0 y 1):** tiene su propio generador, porque corre cada tarjeta dos veces, en la Mac y en Ubuntu; comparte la plantilla con las demás. `uv run sheets/terminal/fuentes/generar.py` (un solo archivo, sin dependencias, con la forma de la hoja de pandas) crea el mundo de Alba en una carpeta temporal (con ffmpeg, y con fechas fijas en cada archivo), corre cada tarjeta en zsh limpio de la Mac y en Ubuntu con Docker (imagen `hoja-terminal-gnu`: `docker build -t hoja-terminal-gnu -f Dockerfile.gnu .` desde `fuentes/`) y escribe `sheets/terminal/terminal.html`; con `--mostrar` imprime todas las salidas para revisarlas. Las salidas no se escriben a mano y ninguna tarjeta trae la solución de un ejercicio: el contrato está en `BRIEF.md`. El PDF es A3 horizontal.

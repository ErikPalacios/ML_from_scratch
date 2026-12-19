---
titulo: La entrega que nadie revisó
tipo: reto
area: Terminal
tema: "Toda la semana junta: recorrer, contar, medir y limpiar"
semana: 0
minutos: 45
archivos: [informe.sh, limpiar.sh]
---

# Reto del sábado · La entrega que nadie revisó

**Tipo:** Reto · **≈ 45 min** · tus archivos: `solucion/informe.sh` y `solucion/limpiar.sh`

El equipo de la app móvil te pasa una carpeta `entrega/` con las subidas de unos días y los logs del clasificador.
«Está todo», dicen. Nadie la ha abierto. Antes de usarla para nada haces lo que haría cualquier ingeniera de ML con
datos que no conoce: **la recorres, la cuentas, la mides y la dejas limpia**. Todo con comandos de esta semana.

Lo que vas a encontrar (y que pasa en la vida real):

- videos que terminan en `.MP4` y otros con espacio en el nombre;
- **basura de macOS**: cuando alguien copia una carpeta desde una Mac a una USB o a un zip, quedan archivos
  `.DS_Store` (los ajustes de cómo se ve la carpeta en Finder) y archivos `._algo` (una sombra de cada archivo, con
  sus metadatos). No son datos: estorban y un programa descuidado los cuenta como videos;
- subidas **a medias**: carpetas de publicación vacías, y alguna que solo trae basura.

Dos piezas nuevas de `find`, que salen de las que ya usaste:

- **`!`** antes de una condición la niega: `find entrega -type f ! -name '*.jpg'` son los archivos que **no** terminan
  en `.jpg`. Va separado por espacios.
- **`-empty`** se cumple con lo que está vacío, y **`-delete`** borra cada cosa que `find` encontró. `-delete` va
  **al final**: `find` lee las condiciones de izquierda a derecha, y puesto al principio borraría todo. Antes de
  borrar, corre el mismo `find` sin `-delete` y mira la lista.

## Pieza 1 · `informe.sh`

Corre parado en la carpeta de datos (que tiene `entrega/` adentro) y **no cambia nada**. Imprime **siete líneas, cada
una con un número**, en este orden:

1. cuántas carpetas de día hay en `entrega/subidas/`;
2. cuántas publicaciones hay (las carpetas que están dentro de los días);
3. cuántos videos hay, terminen en `.mp4` o en `.MP4`, **sin contar** los `._algo` de macOS;
4. cuántos de esos videos pesan más de 500 KB;
5. cuántos archivos ocultos hay en toda la entrega (su nombre empieza con punto);
6. cuántas carpetas vacías hay;
7. cuántos KB ocupa `entrega/` completa (si después del número sale la ruta, también vale).

Un comando por línea del archivo. Casi todos terminan en `| wc -l`.

## Pieza 2 · `limpiar.sh`

Corre parado en la carpeta de datos y deja esto:

- `entrega-original/`: una copia completa de `entrega/` como llegó, hecha **antes** de borrar nada;
- en `entrega/` ya no hay ningún `.DS_Store` ni ningún `._algo`, a ninguna profundidad;
- en `entrega/` no queda ninguna carpeta vacía. Ojo con el orden: una carpeta que solo tenía basura se queda vacía
  después de limpiarla;
- todo lo demás sigue en su lugar: videos, `meta.json`, miniaturas, logs y el `LEEME.txt`.

## Cómo pruebas

- `uv run entreno inspeccionar entrega` primero: 2 preguntas.
- `uv run entreno datos entrega` te dice dónde quedaron los datos. Arma cada línea ahí, mirando lo que sale.
- `limpiar.sh` borra de verdad: para dejar los datos como nuevos, `uv run entreno datos entrega --rehacer`.
- `uv run entreno revisar entrega` corre las dos piezas con 3 semillas; `limpiar.sh`, sobre una copia nueva cada vez.

## En la hoja

Pestaña «find»: [`-maxdepth`](https://hojas.trueml.app/terminal/#find-3),
[`-size`](https://hojas.trueml.app/terminal/#find-5), [`-iname`](https://hojas.trueml.app/terminal/#find-6),
[negar con `!`](https://hojas.trueml.app/terminal/#find-7) y
[`-empty` y `-delete`](https://hojas.trueml.app/terminal/#find-8). Copiar una carpeta:
[`cp -R`](https://hojas.trueml.app/terminal/#moverte-8). Medirla: [`du`](https://hojas.trueml.app/terminal/#mirar-6).

## Para leer después

«La terminal y la shell», de principio a fin, ya con la semana en las manos: https://sensei.trueml.app/terminal/

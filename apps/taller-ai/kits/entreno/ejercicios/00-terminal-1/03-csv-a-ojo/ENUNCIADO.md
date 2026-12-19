---
titulo: Un CSV visto a ojo
tipo: inspecciona
area: Terminal
tema: "Mirar un archivo sin abrirlo (head, tail, wc, less)"
semana: 0
minutos: 12
---

# 03 · Un CSV visto a ojo

**Tipo:** Inspecciona · **≈ 12 min** · se pasa con `uv run entreno inspeccionar 03`

Te pasan una exportación de publicaciones de Alba. Antes de cargarla en ningún programa, la miras desde la terminal:
qué columnas trae, cuántas líneas tiene, cómo termina y cuánto pesa. **Ver los datos va primero**: casi todos los
bugs de datos se notan en los primeros 30 segundos de mirarlos. Este archivo trae uno, y lo vas a encontrar.

Términos nuevos:

- **CSV** (*comma-separated values*): una tabla guardada como texto. Una fila por línea, las columnas separadas por
  comas, y la primera línea es el **encabezado** (*header*) con los nombres de las columnas. Si un valor trae una coma
  o un salto de línea, va entre comillas.
- **`head`** / **`tail`**: imprimen las primeras / las últimas líneas de un archivo. Son 10 si no dices cuántas;
  `-n 3` pide 3.
- **`wc`** (*word count*): cuenta. `wc -l` cuenta líneas (en realidad, saltos de línea) y `wc -c` cuenta bytes.
- **Byte**: la unidad de tamaño de un archivo. Una letra sin acento ocupa 1 byte; una con acento o una `ñ`, 2.
- **`less`**: abre un archivo para leerlo sin cargarlo entero, así que sirve igual con uno de 10 GB. Adentro: las
  flechas o la barra espaciadora avanzan, `/texto` y Enter busca ese texto, `n` salta a la siguiente aparición, `G`
  va al final, `g` al principio y `q` sale.
- **Tubería** (*pipe*), la barra `|`: pasa lo que imprime un comando como entrada del siguiente. Esta semana la usas
  solo para contar o recortar: `ls | wc -l` cuenta lo que listó `ls`. La semana que viene es entera de tuberías.

## Qué haces

1. `uv run entreno inspeccionar 03` te da la carpeta (los datos cambian con cada semilla).
2. En otra terminal, entra ahí y mira `publicaciones.csv` con `head`, `tail`, `wc` y `ls -l`.
3. Para la pregunta de los títulos partidos, abre el archivo con `less publicaciones.csv` y busca `/gratis`: algunas
   personas pegaron su título en dos renglones, y el segundo dice «envío gratis». Cuenta cuántas veces aparece con `n`.
4. Contesta las 6 preguntas. Después, `uv run entreno predecir 03` (son 2).

## En la hoja

Pestaña «Mirar»: [`head`](https://hojas.trueml.app/terminal/#mirar-1),
[`tail`](https://hojas.trueml.app/terminal/#mirar-2), [`wc`](https://hojas.trueml.app/terminal/#mirar-3) y
[`less`](https://hojas.trueml.app/terminal/#mirar-7). La barra `|`:
[«Tuberías», tarjeta 3](https://hojas.trueml.app/terminal/#tuberias-3).

## Para leer después

- «La terminal y la shell», sección «Tuberías: comandos chicos que se encadenan»: https://sensei.trueml.app/terminal/
- «Archivos y formatos», sección «CSV y JSON Lines: tablas y registros en texto», explica por qué un salto de línea
  adentro complica un CSV: https://sensei.trueml.app/formatos/

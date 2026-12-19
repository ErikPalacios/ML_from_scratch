---
titulo: Los videos pesados
tipo: escribe
area: Terminal
tema: "Buscar archivos por nombre y tamaño (find)"
semana: 0
minutos: 15
archivos: [comando.sh]
---

# 06 · Los videos pesados

**Tipo:** Escribe (terminal) · **≈ 15 min** · tu archivo: `solucion/comando.sh`

Alba saca de cada video una vista previa de 15 s y una miniatura. Los videos más pesados se procesan aparte, en una
cola más lenta, y te piden la lista. La sacas con un solo comando.

Términos nuevos:

- **`find`**: recorre una carpeta **y todas sus subcarpetas**, sin importar qué tan hondo, e imprime las rutas que
  cumplen lo que le pidas. Un comodín de la shell mira un nivel; `find` baja hasta el fondo. Se escribe
  `find DÓNDE CONDICIONES`:
  - `-name '*.mp4'`: por nombre, con un comodín;
  - `-type f` solo archivos (*files*), `-type d` solo carpetas (*directories*);
  - `-size +500k`: por tamaño; `+` es «más de», `-` es «menos de», y la `k` son KB.

  Si pones varias condiciones, se tienen que cumplir todas.
- **KB**: aquí, 1 KB = 1024 bytes, que es como cuentan `find` y `du`.
- **Las comillas de `-name`**: el patrón va entre comillas para que le llegue a `find` tal cual. Sin comillas, la
  shell lo expande primero, con los archivos de la carpeta donde estás parado (lo vas a ver romperse en el ejercicio
  07).

## Qué tiene que hacer

`solucion/comando.sh` es un archivo de texto con tu comando (puede ser una sola línea). Las pruebas lo corren con
`bash`, parado en la carpeta de datos, que tiene `subidas/` adentro. Tiene que imprimir:

- la ruta de cada archivo `.mp4` dentro de `subidas/` (a cualquier profundidad) que pese **más de 500 KB**,
- una por línea, empezando con `subidas/` (como las imprime `find subidas …`),
- y nada más. El orden no importa.

Los `.mp4` son de relleno: tienen el tamaño de un video, no su contenido.

## Cómo pruebas

- `uv run entreno inspeccionar 06` primero: 3 preguntas sobre lo que hay.
- `uv run entreno datos 06` te dice dónde quedaron los datos. Entra ahí y prueba tu comando a mano.
- `uv run entreno revisar 06` lo corre con 3 semillas. Al final, `uv run entreno predecir 06` (son 2).

`-size +500k` da lo mismo en la Mac y en Linux. Con tamaños muy chicos no: `-size -1k` redondea distinto en cada
una, así que para archivos de menos de 1 KB se piden los bytes exactos (`-size -1024c`).

## En la hoja

Pestaña «find»: [`-name`](https://hojas.trueml.app/terminal/#find-1),
[`-type`](https://hojas.trueml.app/terminal/#find-2) y [`-size`](https://hojas.trueml.app/terminal/#find-5).
Para la pregunta del día más pesado: [`du`, en «Mirar»](https://hojas.trueml.app/terminal/#mirar-6).

## Para leer después

«La terminal y la shell»: «Cómo lee la shell una línea» (comillas y comodines). https://sensei.trueml.app/terminal/

---
titulo: Los videos número 2
tipo: escribe
area: Terminal
tema: "Comodines y comillas (*, ?, [ ])"
semana: 0
minutos: 12
archivos: [comando.sh]
---

# 05 · Los videos número 2

**Tipo:** Escribe (terminal) · **≈ 12 min** · tu archivo: `solucion/comando.sh`

Alba le pone nombre a los videos que sube quien vende: `video_1.mp4`, `video_2.mp4`, `video_3.mp4`. Pero algunas
personas los renombran en su teléfono antes de subirlos, y llegan como `video 2.mp4`, con un espacio. Un compañero
quiere revisar **el segundo video de cada publicación** y te pide la lista. No vas a entrar carpeta por carpeta: se
la pides a la shell con un patrón.

Términos nuevos:

- **Comodín** (*glob* o *wildcard*): un símbolo que la shell cambia por nombres de archivos que sí existen, **antes**
  de correr el comando. Es como pedir en una ferretería «todos los tornillos de media pulgada»: no los nombras uno por
  uno, das el patrón.
  - `*` es «cualquier cosa, del largo que sea»: `*.mp4` son todos los que terminan en `.mp4`.
  - `?` es «exactamente un carácter, el que sea».
  - `[13]` es «un carácter de esta lista»: `video_[13].mp4` es el 1 o el 3.
  - Un `*` no cruza una `/`: para bajar dos carpetas se pone un comodín por nivel, `subidas/*/*/meta.json`.
- **Comillas**: la shell separa lo que escribes en los espacios. `ls video 2.mp4` le pide a `ls` dos cosas: `video` y
  `2.mp4`. Con comillas, `ls "video 2.mp4"`, es un solo nombre. Y al revés: un comodín entre comillas ya no se
  expande; `"*.mp4"` es el texto `*.mp4` tal cual.

## Qué tiene que hacer

`solucion/comando.sh` corre con `bash`, parado en la carpeta de datos, que tiene
`subidas/<día>/<publicación>/` adentro. Tiene que imprimir:

- la ruta de **todos los videos número 2**, se llamen `video_2.mp4` o `video 2.mp4`,
- una por línea, empezando con `subidas/`,
- y nada más. El orden no importa.

Se puede con un solo `ls` y un patrón.

## Cómo pruebas

- `uv run entreno inspeccionar 05` primero: 2 preguntas sobre lo que hay.
- `uv run entreno datos 05` te dice dónde quedaron los datos; prueba tu patrón ahí. Un truco para ver en qué convierte
  la shell un patrón sin correr nada: ponle `echo` adelante (`echo subidas/*`).
- `uv run entreno revisar 05` lo corre con 3 semillas. Al final, `uv run entreno predecir 05` (son 4).

En la Mac, tu terminal es `zsh` y las pruebas corren con `bash`. Para esto se portan igual, salvo cuando un patrón no
encuentra nada: `bash` lo deja tal cual y `zsh` da un error (`no matches found`).

## En la hoja

Pestaña «Shell»: [comillas](https://hojas.trueml.app/terminal/#shell-1),
[`*` y `?`](https://hojas.trueml.app/terminal/#shell-2),
[un comodín que no encuentra nada](https://hojas.trueml.app/terminal/#shell-3) y
[un conjunto con `[ ]`](https://hojas.trueml.app/terminal/#shell-5).

## Para leer después

«La terminal y la shell», sección «Cómo lee la shell una línea» (comillas y comodines): https://sensei.trueml.app/terminal/

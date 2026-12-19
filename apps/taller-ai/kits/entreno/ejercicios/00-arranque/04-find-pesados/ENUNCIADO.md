---
titulo: Los videos pesados
tipo: escribe
area: Terminal
tema: "Buscar archivos por tamaño (find, du)"
semana: 0
minutos: 15
archivos: [comando.sh]
---

# 04 · Los videos pesados

**Tipo:** Escribe (terminal) · **≈ 15 min** · tu archivo: `solucion/comando.sh`

Alba saca de cada video una vista previa de 15 s y una miniatura. Los videos más pesados se procesan aparte, en una
cola más lenta, y te piden la lista. La sacas con un solo comando.

Términos nuevos:

- **`find`**: recorre una carpeta y todas sus subcarpetas, e imprime las rutas que cumplen lo que le pidas: por nombre
  (`-name '*.mp4'`), por tipo (`-type f` = archivo, `-type d` = carpeta) o por tamaño (`-size`).
- **`du`** (*disk usage*): cuánto ocupa en disco una carpeta o un archivo. `-s` da un solo total por carpeta y `-h` lo
  escribe legible (`1.2M`).
- **KB**: aquí, 1 KB = 1024 bytes, que es como cuentan `find` y `du`.
- **Comodín** (*glob*): el `*` de `'*.mp4'` quiere decir «cualquier cosa». Va entre comillas para que lo lea `find` y
  no la shell.

## Qué tiene que hacer

`solucion/comando.sh` es un archivo de texto con tu comando (puede ser una sola línea). Las pruebas lo corren con
`bash`, parado en la carpeta de datos, que tiene `subidas/` adentro. Tiene que imprimir:

- la ruta de cada archivo `.mp4` dentro de `subidas/` (a cualquier profundidad) que pese **más de 500 KB**,
- una por línea, empezando con `subidas/` (como las imprime `find subidas …`),
- y nada más. El orden no importa.

Los `.mp4` son de relleno: tienen el tamaño de un video, no su contenido.

## Cómo pruebas

- `uv run entreno datos 04` te dice dónde quedaron los datos. Entra ahí y prueba tu comando a mano:
  `bash RUTA/DEL/KIT/ejercicios/00-arranque/04-find-pesados/solucion/comando.sh` (o pega la línea directo).
- `uv run entreno revisar 04` lo corre con 3 semillas.

## Para leer después

«La terminal y la shell»: «Cómo lee la shell una línea» (comillas y comodines) y «Tuberías». https://sensei.trueml.app/terminal/

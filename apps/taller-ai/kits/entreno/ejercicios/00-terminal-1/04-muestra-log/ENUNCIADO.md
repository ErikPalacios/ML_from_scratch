---
titulo: Una muestra del log
tipo: escribe
area: Terminal
tema: "El principio, el final y el tamaño de un archivo (head, tail, wc)"
semana: 0
minutos: 12
archivos: [comando.sh]
---

# 04 · Una muestra del log

**Tipo:** Escribe (terminal) · **≈ 12 min** · tu archivo: `solucion/comando.sh`

El servicio de Alba que sugiere la categoría de cada foto guarda un **log** (una bitácora que escribe el programa: una
línea por cada cosa que hizo), en un archivo por día. Alguien del equipo te pregunta por chat «¿qué trae el log del
lunes?». No le mandas el archivo entero: le mandas **una muestra**: cómo empieza, cómo termina y de qué tamaño es.

Términos nuevos:

- **JSON Lines** (`.jsonl`): un archivo de texto donde cada línea es un dato completo escrito en JSON, entre llaves:
  `{"ts": "2026-11-02T14:03:11.402Z", "status": 200, …}`. Como es una línea por dato, `head`, `tail` y `wc -l`
  funcionan de maravilla con él.
- **`comando.sh`**: un archivo de texto con comandos, uno por línea. `bash comando.sh` los corre en orden, de arriba
  abajo, como si los teclearas uno tras otro.

## Qué tiene que hacer

`solucion/comando.sh` corre con `bash`, parado en la carpeta de datos, que tiene `logs/` adentro. Para el log del
lunes, `logs/predicciones-2026-11-02.jsonl`, tiene que imprimir **cuatro líneas, en este orden**:

1. su primera línea,
2. y 3. sus dos últimas líneas,
4. cuántas líneas tiene (el número; si después del número sale el nombre del archivo, también vale).

Y nada más. Son tres comandos, uno por línea del archivo.

## Cómo pruebas

- `uv run entreno inspeccionar 04` primero: 3 preguntas para que mires `logs/` antes de escribir.
- `uv run entreno datos 04` te dice dónde quedaron los datos. Entra ahí y prueba cada comando a mano; cuando salga lo
  que quieres, cópialo a `solucion/comando.sh`.
- `uv run entreno revisar 04` lo corre con 3 semillas.

## En la hoja

Pestaña «Mirar»: [`head`](https://hojas.trueml.app/terminal/#mirar-1),
[`tail`](https://hojas.trueml.app/terminal/#mirar-2) y [`wc`](https://hojas.trueml.app/terminal/#mirar-3).

## Para leer después

«Archivos y formatos», sección «CSV y JSON Lines: tablas y registros en texto»: https://sensei.trueml.app/formatos/

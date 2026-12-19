---
titulo: Los 504 de cada día
tipo: escribe
area: Terminal
tema: "Buscar texto en logs (grep)"
semana: 1
minutos: 15
archivos: [comando.sh]
---

# 02 · Los 504 de cada día

**Tipo:** Escribe (terminal) · **≈ 15 min** · tu archivo: `solucion/comando.sh`

El servicio que sugiere la categoría de cada foto en Alba guarda un log por día. Esta semana hubo quejas: «a veces no
me sugiere nada». Te piden cuántas requests terminaron en **504** cada día, para ver si empeoró.

Términos nuevos:

- **Log**: un archivo donde un programa anota lo que va pasando, una línea por evento.
- **JSON lines** (`.jsonl`): un log donde cada línea es un objeto JSON completo, como
  `{"ts": "2026-11-02T14:03:11.402Z", "status": 200, …}`.
- **Estado HTTP** (*status code*): el número con que un servidor dice cómo le fue a una request. 200 = bien;
  **504** (*gateway timeout*) = el que recibió la foto se cansó de esperar al modelo; 429 = demasiadas requests.
- **`grep`**: imprime las líneas que contienen un texto. `-c` cuenta en vez de imprimir.
- **Tubería** (*pipe*, `|`): pasa lo que imprime un comando como entrada del siguiente.

## Qué tiene que hacer

`solucion/comando.sh` corre con `bash` parado en la carpeta de datos, que tiene `logs/` con un archivo por día
(`logs/predicciones-2026-11-02.jsonl`, …). Tiene que imprimir, para cada log y en orden de fecha:

```
logs/predicciones-2026-11-02.jsonl:17
logs/predicciones-2026-11-03.jsonl:9
logs/predicciones-2026-11-04.jsonl:21
```

El número es cuántas líneas de ese archivo tienen **estado** 504. Ojo: el texto `504` aparece también en otros
campos. Mira una línea entera antes de escribir el comando.

## Cómo pruebas

`uv run entreno datos 02-grep-504` para probar a mano; `uv run entreno revisar 02-grep-504` con 3 semillas.

## En la hoja

Pestaña «grep»: [las líneas que traen un texto](https://hojas.trueml.app/terminal/#grep-1) y [contar en vez de imprimir](https://hojas.trueml.app/terminal/#grep-2). En «Trampas»:
[«grep -c cuenta líneas, no apariciones»](https://hojas.trueml.app/terminal/#trampas-4).

## Para leer después

«La terminal y la shell», sección «Tuberías», trae justo este ejemplo con los códigos de estado de Alba:
https://sensei.trueml.app/terminal/

---
titulo: Faltan videos en el conteo
tipo: bug
area: Terminal
tema: "El patrón de find sin comillas, y las mayúsculas"
semana: 0
minutos: 15
archivos: [comando.sh]
---

# 07 · Faltan videos en el conteo

**Tipo:** Encuentra el bug · **≈ 15 min** · tu archivo: `solucion/comando.sh`

Para saber cuántas vistas previas hay que generar, alguien cuenta los videos de `subidas/` con esta línea (está en
`con_bug.sh`):

```bash
find subidas -type f -name *.mp4 | wc -l
```

En su laptop daba bien. Aquí da un número ridículamente chico, **sin ningún error**. Es el peor tipo de bug: el que
no truena. Cópiala a `solucion/comando.sh` y arréglala ahí. Tiene **dos** problemas; el segundo aparece cuando
arreglas el primero.

Términos nuevos:

- **Expansión** (*expansion*): antes de correr un comando, la shell cambia cada comodín sin comillas por los nombres
  que coinciden **en la carpeta donde estás parado**. El comando nunca ve el `*`: ve los nombres. Si no coincide
  ninguno, `bash` deja el patrón tal cual, y por eso a veces «funciona» por suerte.
- **`-iname`**: como `-name`, pero sin distinguir mayúsculas de minúsculas (la `i` es de *insensitive*). Los teléfonos
  y las cámaras guardan a veces `.MP4`.

## Qué tiene que hacer

Correr con `bash` parado en la carpeta de datos e imprimir **cuántos videos hay dentro de `subidas/`**, a cualquier
profundidad, terminen en `.mp4` o en `.MP4`. Las pruebas toman el primer número de la última línea.

## Cómo pruebas

- `uv run entreno inspeccionar 07` primero: 2 preguntas que te ponen frente al bug.
- `uv run entreno datos 07`, entra ahí y corre la línea original. Luego ponle `echo` adelante a todo el `find` (sin
  el `| wc -l`) para ver qué comando le llegó de verdad.
- `uv run entreno revisar 07` con 3 semillas.

## En la hoja

[`find -name`](https://hojas.trueml.app/terminal/#find-1),
[`-iname`](https://hojas.trueml.app/terminal/#find-6) y, en «Trampas»,
[«find -name sin comillas»](https://hojas.trueml.app/terminal/#trampas-3).

## Para leer después

«La terminal y la shell», sección «Cómo lee la shell una línea»: https://sensei.trueml.app/terminal/

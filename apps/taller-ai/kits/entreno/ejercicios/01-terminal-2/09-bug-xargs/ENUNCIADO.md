---
titulo: El espacio que rompe la cuenta
tipo: bug
area: Terminal
tema: "Nombres con espacios (find -print0, xargs)"
semana: 1
minutos: 15
archivos: [comando.sh]
---

# 09 · El espacio que rompe la cuenta

**Tipo:** Encuentra el bug · **≈ 15 min** · tu archivo: `solucion/comando.sh`

Para estimar cuánto almacenamiento van a pedir los videos de producto, alguien suma los bytes de todos los `.mp4`
subidos con esta línea (está en `con_bug.sh`):

```bash
find subidas -name '*.mp4' | xargs wc -c | tail -n 1
```

Da un número, pero **más chico** que el real, y a veces escupe errores de «No such file or directory». Cópiala a
`solucion/comando.sh` y arréglala ahí.

Términos nuevos:

- **`xargs`**: toma lo que le llega por la tubería y lo pasa como argumentos a otro comando. `find … | xargs wc -c`
  corre `wc -c ruta1 ruta2 …`.
- **Argumento** (*argument*): cada palabra que recibe un comando. La shell y `xargs` separan argumentos en los
  espacios.
- **`-print0`** / **`-0`**: `find -print0` separa las rutas con el byte cero en vez de saltos de línea, y
  `xargs -0` las lee así. El byte cero no puede ir en el nombre de un archivo; el espacio sí.

## Qué tiene que hacer

Correr con `bash` parado en la carpeta de datos (con `subidas/` adentro) e imprimir el total de bytes de todos los
`.mp4` de `subidas/`. Las pruebas toman el **primer número de la última línea**, así que la salida de `wc -c`
(`  1234567 total`) sirve tal cual.

## En la hoja

Pestaña «xargs»: [de una lista de archivos a un comando](https://hojas.trueml.app/terminal/#xargs-1) y
[nombres con espacio, sin romperse](https://hojas.trueml.app/terminal/#xargs-3). En «Trampas»: [«xargs parte el nombre con espacio»](https://hojas.trueml.app/terminal/#trampas-7).

## Para leer después

«La terminal y la shell», secciones «Las comillas: un espacio es un separador» y «Tuberías»:
https://sensei.trueml.app/terminal/

---
titulo: El script que truena
tipo: repara
area: Terminal
tema: "Crear, copiar, mover y borrar (mkdir, cp, mv, rm)"
semana: 0
minutos: 15
archivos: [ordenar.sh]
---

# 09 · El script que truena

**Tipo:** Repara · **≈ 15 min** · tu archivo: `solucion/ordenar.sh`

A soporte le llegaron por correo los archivos de una publicación que no se pudo subir desde la app, y los dejó tal
cual en una carpeta `recibido/`. Alguien escribió `roto.sh` para acomodarlos como los espera Alba, pero **truena**:
al correrlo salen varios errores y la carpeta queda a medias. A diferencia de un bug callado, aquí la terminal te
dice qué pasó. Tu trabajo es leer cada error y arreglar su línea.

Términos nuevos:

- **`mkdir`** (*make directory*): crea una carpeta. `mkdir -p a/b/c` crea también las de en medio que falten, y no se
  queja si ya existen.
- **`cp`** (*copy*): copia. `cp origen destino` para un archivo; **`cp -R`** (*recursive*) para una carpeta con todo
  lo que tiene adentro.
- **`mv`** (*move*): mueve o renombra, que para la terminal es lo mismo. Si el destino es una carpeta que ya existe,
  mete el archivo ahí adentro.
- **`rm`** (*remove*): borra. **No hay papelera**: lo que borra `rm` no regresa. `rm -r` borra una carpeta con todo
  su contenido. **`rmdir`** borra una carpeta solo si está vacía: es la forma segura de comprobar que no dejaste nada.
- **Script**: un archivo con comandos, uno por línea. `bash roto.sh` los corre de arriba abajo, y si uno falla
  **sigue con el siguiente**. Por eso un error de arriba provoca otros más abajo: arregla siempre el primero y vuelve
  a correr.

## Qué tiene que hacer

`solucion/ordenar.sh` (copia `roto.sh` ahí y arréglalo) corre con `bash`, parado en la carpeta de datos, que tiene
`recibido/` adentro. Al terminar tiene que haber dejado:

- `respaldo/`: una copia completa de `recibido/` como estaba antes de tocar nada, con sus subcarpetas y sus archivos
  ocultos;
- `publicacion/videos/` con todos los `.mp4` que estaban sueltos en `recibido/`;
- `publicacion/fotos/` con `foto portada.jpg` y `miniatura.jpg`;
- `publicacion/meta.json`;
- y `recibido/` ya no existe (los borradores y el `.DS_Store` se borran; no van a ningún lado).

Sin imprimir ningún error. Son cuatro arreglos, todos de una opción o de unas comillas.

## Cómo pruebas

- `uv run entreno datos 09`, entra ahí y corre `bash RUTA/DEL/KIT/ejercicios/00-terminal-1/09-repara-ordenar/roto.sh`
  para ver los errores. Lee el **primero**.
- El script mueve y borra, así que después de cada prueba los datos quedan revueltos. Para dejarlos como nuevos:
  `uv run entreno datos 09 --rehacer`.
- `uv run entreno revisar 09` corre tu script con 3 semillas, cada vez sobre una copia nueva de los datos.
- Al final, `uv run entreno predecir 09` (son 3).

Los mensajes de error cambian de palabras entre la Mac y Linux, pero dicen lo mismo. Por ejemplo, copiar una carpeta
sin `-R`: en la Mac, `cp: recibido is a directory (not copied).`; en Linux, `cp: -r not specified; omitting directory
'recibido'`.

## En la hoja

Pestaña «Moverte»: [`mkdir -p`](https://hojas.trueml.app/terminal/#moverte-7),
[`cp -R`](https://hojas.trueml.app/terminal/#moverte-8), [`mv`](https://hojas.trueml.app/terminal/#moverte-9) y
[`rm -r`](https://hojas.trueml.app/terminal/#moverte-10). Las comillas:
[«Shell», tarjeta 1](https://hojas.trueml.app/terminal/#shell-1).

## Para leer después

«La terminal y la shell», sección «Cómo lee la shell una línea»: https://sensei.trueml.app/terminal/

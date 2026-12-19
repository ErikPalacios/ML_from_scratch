---
titulo: Cuánto ocupa cada día
tipo: escribe
area: Terminal
tema: "Cuánto ocupa una carpeta y cuánto queda en el disco (du, df)"
semana: 0
minutos: 12
archivos: [comando.sh]
---

# 08 · Cuánto ocupa cada día

**Tipo:** Escribe (terminal) · **≈ 12 min** · tu archivo: `solucion/comando.sh`

El disco donde llegan los videos de producto se está llenando. Antes de pedir uno más grande, te preguntan cuánto
ocupan las subidas de cada día. En un servidor de entrenamiento es la pregunta de todas las semanas: «¿quién se
acabó el disco?».

Términos nuevos:

- **`du`** (*disk usage*): cuánto espacio **ocupa en el disco** una carpeta, con todo lo que tiene adentro.
  - `-s` (*summary*): un solo total por cada carpeta que le pases, en vez de una línea por subcarpeta;
  - `-k`: en KB (1 KB = 1024 bytes); `-h` (*human*): legible para personas (`1.2M`, `3.4G`).
- **`df`** (*disk free*): cuánto espacio le **queda al disco entero**. `df -h .` es el disco donde está la carpeta
  en la que estás parado; la columna `Avail` es lo libre y la última, `Mounted on`, es el **punto de montaje**: la
  carpeta a partir de la cual empieza ese disco.
- **Ocupar no es pesar**: el disco reparte el espacio en **bloques** (casi siempre de 4 KB), como un estacionamiento
  con cajones: un archivo de 1 byte ocupa un cajón entero. Por eso `du` (cajones) y `ls -l` o `wc -c` (bytes) dan
  números distintos.

`du` responde «¿qué carpeta está gorda?» y `df` responde «¿cuánto me queda?».

## Qué tiene que hacer

`solucion/comando.sh` corre con `bash`, parado en la carpeta de datos, que tiene `subidas/` adentro. Tiene que
imprimir **una línea por cada carpeta de día**, con cuántos KB ocupa y su ruta, como las da `du`:

```
1532    subidas/2026-11-02
2288    subidas/2026-11-03
```

y nada más: ni el total de `subidas/` ni las carpetas de cada publicación. Los números tienen que ir en KB enteros,
no en formato legible.

## Cómo pruebas

- `uv run entreno inspeccionar 08` primero: 2 preguntas, una con `du` y otra con `df`.
- `uv run entreno datos 08`, entra ahí y prueba.
- `uv run entreno revisar 08` con 3 semillas. Al final, `uv run entreno predecir 08` (es 1).

En la Mac y en WSL2 los KB de `du` pueden salir distintos para los mismos archivos: cada disco reparte sus bloques a
su manera. Las pruebas comparan contra el `du` de tu propia máquina.

## En la hoja

[`du`](https://hojas.trueml.app/terminal/#mirar-6) y [`df`](https://hojas.trueml.app/terminal/#mirar-8), en «Mirar».
En «Trampas»: [«du no es el tamaño del archivo»](https://hojas.trueml.app/terminal/#trampas-8).

## Para leer después

«El sistema operativo: Linux, archivos y permisos», sección «Montar: discos, volúmenes y solo lectura»:
https://sensei.trueml.app/sistema-operativo/

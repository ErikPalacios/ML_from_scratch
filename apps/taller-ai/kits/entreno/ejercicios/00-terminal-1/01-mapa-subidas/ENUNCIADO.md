---
titulo: El mapa de las subidas
tipo: inspecciona
area: Terminal
tema: "Moverte entre carpetas y listar (pwd, cd, ls)"
semana: 0
minutos: 10
---

# 01 · El mapa de las subidas

**Tipo:** Inspecciona · **≈ 10 min** · se pasa con `uv run entreno inspeccionar 01`

En Alba, quien vende puede subir videos cortos de su producto. Llegan a una carpeta `subidas/`, con una carpeta por
día y, dentro de cada día, una carpeta por publicación. Hoy no escribes nada: **caminas** por esas carpetas y
contestas qué hay. Todo lo demás de la terminal se apoya en esto: saber dónde estás parado y qué tienes enfrente.

Términos nuevos:

- **Terminal** y **shell**: la terminal es la ventana donde escribes; la shell (`zsh` en la Mac, `bash` en
  Ubuntu/WSL2) es el programa que lee cada línea y corre lo que pides.
- **Carpeta de trabajo** (*working directory*): la carpeta donde estás parado. Es como estar dentro de un cuarto: lo
  que pidas se busca primero ahí. **`pwd`** (*print working directory*) te dice cuál es.
- **Ruta** (*path*): la dirección de un archivo o carpeta, con `/` entre cada nivel: `subidas/2026-11-02/P-104233`.
- **`cd`** (*change directory*): te mueve a otra carpeta. `cd subidas` entra; `cd ..` sube un nivel (`..` es «la
  carpeta de arriba»); `cd` solo te lleva a tu carpeta personal.
- **`ls`** (*list*): lista lo que hay en una carpeta. Solo, da los nombres. Con opciones (letras después de un guion)
  da más:
  - `ls -l`: una línea por archivo, con sus permisos, su dueño, **su tamaño en bytes (la quinta columna)** y la fecha
    en que se modificó;
  - `ls -a`: también los **archivos ocultos** (*hidden files*), que son los que su nombre empieza con punto;
  - `ls -lS`: ordenados por tamaño, el más pesado arriba (la `S` es mayúscula);
  - `ls -lt`: ordenados por fecha de modificación, el más reciente arriba.

  Las letras se pueden juntar: `ls -la` es `ls -l -a`.

## Qué haces

1. `uv run entreno inspeccionar 01` te da la carpeta de los datos (cambian con cada semilla) y te hace 6 preguntas.
2. En **otra** terminal, entra a esa carpeta con el `cd` que te muestra y camina: `pwd`, `ls`, `cd subidas`, `ls`,
   `cd` a un día, `ls -l`… Si te pierdes, `pwd` te dice dónde estás y `cd ..` te regresa un nivel.
3. Contesta. Tienes dos intentos por pregunta.

En la Mac y en WSL2 estos comandos dan lo mismo; solo cambia cómo se ve la fecha en `ls -l`.

## En la hoja

Pestaña «Moverte»: [`pwd`](https://hojas.trueml.app/terminal/#moverte-1),
[`cd`](https://hojas.trueml.app/terminal/#moverte-2), [`ls -l`](https://hojas.trueml.app/terminal/#moverte-4),
[`ls -a`](https://hojas.trueml.app/terminal/#moverte-5) y [`ls -lt`](https://hojas.trueml.app/terminal/#moverte-6).
El más pesado arriba: [«Mirar», tarjeta 5](https://hojas.trueml.app/terminal/#mirar-5).

## Para leer después

La lección «La terminal y la shell» de Sensei: su primera sección (qué es cada cosa) y, en «Lo que hereda cada
proceso: carpeta, variables y PATH», la parte de la carpeta de trabajo. https://sensei.trueml.app/terminal/

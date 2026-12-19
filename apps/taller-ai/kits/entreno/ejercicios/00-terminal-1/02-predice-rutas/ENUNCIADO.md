---
titulo: ¿Dónde quedas parado?
tipo: predice
area: Terminal
tema: "Rutas absolutas y relativas (cd, .., .)"
semana: 0
minutos: 10
---

# 02 · ¿Dónde quedas parado?

**Tipo:** Predice · **≈ 10 min** · se pasa con `uv run entreno predecir 02`

Ocho comandos cortos que se mueven por carpetas. Para cada uno, la CLI te enseña el comando, **tapa la salida** y la
destapa cuando escribes la tuya. Acertar no es requisito para pasar: lo que entrena es recorrer el camino en la cabeza
antes de verlo. Lo que falles, anótalo en la bitácora.

Todos corren parados en una carpeta que tiene adentro esto:

```
alba/
  LEEME.txt
  logs/
    predicciones-2026-11-02.jsonl
  subidas/
    2026-11-02/
      P-1001/   meta.json  video_1.mp4
      P-1002/   meta.json  video_1.mp4  video_2.mp4
    2026-11-03/
      P-1003/   .nomedia  meta.json  video_1.mp4
  vacia/
```

Términos nuevos:

- **Ruta absoluta** (*absolute path*): empieza con `/`, que es la **raíz** (*root*), la carpeta que contiene todas las
  demás. Lleva al mismo lugar estés donde estés: `/usr/bin`. Es como una dirección completa, con ciudad y calle.
- **Ruta relativa** (*relative path*): no empieza con `/`; se cuenta desde donde estás parado: `alba/subidas`. Es como
  decir «dos puertas a la derecha»: depende de dónde estés.
- **`.`** es «aquí mismo» y **`..`** es «la carpeta de arriba». Se pueden meter a media ruta: `subidas/../logs` entra
  a `subidas`, sube y entra a `logs`.
- **`&&`**: encadena dos comandos en una línea; el segundo corre solo si el primero salió bien.
  `cd alba && ls` es «entra a alba y, si pudiste, lista».
- `ls` le puedes dar una ruta: `ls alba/logs` lista esa carpeta sin moverte.

Si una salida tiene varias líneas, la CLI te dice cuántas y las escribes una por una. `ls` las da en orden alfabético,
y aquí las mayúsculas van antes que las minúsculas.

## En la hoja

Pestaña «Moverte»: [`cd` y `..`](https://hojas.trueml.app/terminal/#moverte-2),
[rutas absolutas y relativas](https://hojas.trueml.app/terminal/#moverte-3) y
[`ls -a`](https://hojas.trueml.app/terminal/#moverte-5).

## Para leer después

«El sistema operativo: Linux, archivos y permisos», sección «El sistema de archivos: un árbol desde /»:
https://sensei.trueml.app/sistema-operativo/

---
titulo: Seis comandos de memoria
tipo: memoria
area: Terminal
tema: "Repaso de la semana, sin hoja"
semana: 0
minutos: 10
archivos: [comandos.sh]
---

# 10 · Seis comandos de memoria

**Tipo:** De memoria · **≈ 10 min** · tu archivo: `solucion/comandos.sh`

Lo que ya hiciste una vez con la hoja abierta, hoy lo haces **sin ella**. Así es en una entrevista y así es con un
servidor caído a media noche: lo que cuenta es lo que te sale solo. Las reglas:

1. Cierra la hoja de terminal y los ejercicios anteriores. Tampoco buscador ni Claude.
2. Sí puedes probar en la terminal y leer la ayuda del propio comando.
3. Si una no te sale en dos minutos, escribe `echo pendiente` en su lugar y sigue. Al terminar, búscala en la hoja y
   anótala en la bitácora: es justo la que te toca repasar.

## Qué tiene que hacer

`solucion/comandos.sh` tiene **exactamente seis líneas con comandos**, una por consigna y en este orden (las líneas
vacías y las que empiezan con `#` no cuentan). Las pruebas corren cada línea por separado, con `bash`, parada en la
carpeta de datos, que tiene `publicaciones.csv`, `logs/` y `subidas/`.

1. Las **3 primeras líneas** de `publicaciones.csv`.
2. **Cuántas líneas** tiene `logs/predicciones-2026-11-02.jsonl`.
3. La ruta de **todos los `meta.json`** que hay dentro de `subidas/`, a cualquier profundidad.
4. **Las carpetas de día**: las que están directamente dentro de `subidas/`, una por línea. Solo ellas: ni `subidas`
   misma ni lo que tienen adentro.
5. **Cuántos KB ocupa** `subidas/` completa (un solo número; si después sale la ruta, también vale).
6. La ruta de los **`.mp4` de más de 500 KB** dentro de `subidas/`.

## Cómo pruebas

- `uv run entreno datos 10`, entra ahí y prueba cada línea.
- `uv run entreno revisar 10` con 3 semillas. Te dice cuál consigna falló primero.

## En la hoja

Hoy no. Cuando termines: https://hojas.trueml.app/terminal/

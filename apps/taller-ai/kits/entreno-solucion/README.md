# Entreno · la referencia (no es para el alumno)

La solución de referencia de cada ejercicio de `kits/entreno/` y de `ver`, con la misma estructura de carpetas. Sirve
para armar y verificar las pruebas: el `CLAUDE.md` del kit prohíbe abrirla salvo que la persona lo pida.

Desde `apps/taller-ai`, la prueba completa (≈ 3 min: copia limpia, vacía falla, `con_bug` y `roto` fallan, la
referencia pasa con 3 semillas):

```bash
python3 kits/entreno-solucion/probar.py
```

Con una sola semilla (≈ 1.5 min):

```bash
python3 kits/entreno-solucion/probar.py --rapido
```

`probar.py` prueba la semana abierta tal como la ve la persona (`inspeccionar` con las respuestas exactas por stdin,
`predecir`, la página local por HTTP) y, con `ENTRENO_SEMANA_ABIERTA=99`, lo que ya está escrito de las semanas que
siguen (`01-terminal-2/`, `05-python/`), la migración del historial (`MOVIDOS`) y que el README del kit no traiga
comandos con comentario al final. Sirve igual en la Mac y en Ubuntu: para correrla con las herramientas de GNU sin
salir de la Mac, monta `kits/` en un contenedor `ubuntu:24.04` con ffmpeg, jq y uv.

Una semana nueva suma su carpeta aquí (`ejercicios/<nn>-<tema>/<ejercicio>/solucion/`) y su sección en `probar.py`.

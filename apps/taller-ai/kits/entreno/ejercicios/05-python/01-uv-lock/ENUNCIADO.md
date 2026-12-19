---
titulo: Lo que pides y lo que instalas
tipo: inspecciona
area: Python
tema: "Dependencias con uv: qué pides y qué se instala"
semana: 5
minutos: 10
---

# 01 · Lo que pides y lo que instalas

**Tipo:** Inspecciona · **≈ 10 min** · se pasa con `uv run entreno inspeccionar 01-uv-lock`

Un compañero de Alba te pasa un proyecto chico que resume los videos que suben quienes venden. Antes de correr nada,
quieres saber qué va a instalar. Tienes dos archivos:

- **`pyproject.toml`**: lo que el proyecto *pide*. Dice qué paquetes necesita y qué versiones acepta (un rango, como
  `pandas>=2.2`).
- **`uv.lock`**: lo que de verdad se *instala*. **Lock file** (archivo de candado): la lista de cada paquete con su
  versión exacta, incluidos los que nadie pidió pero que llegan porque otro paquete los necesita.

Términos nuevos:

- **`uv`**: el programa que instala paquetes de Python, crea el entorno virtual y escribe el lock, todo en uno. Es el
  que usa este kit (`uv run entreno …`).
- **Dependencia directa** (*direct dependency*): la que escribiste tú en `dependencies = [...]`.
- **Dependencia transitiva** (*transitive dependency*): la que llega porque una directa la necesita.
- **Entorno virtual** (*virtual environment*, `.venv/`): una carpeta con su propio Python y sus propios paquetes, para
  que cada proyecto tenga los suyos.

## Qué haces

1. `uv run entreno inspeccionar 01-uv-lock` te da una carpeta con los dos archivos (cambian con cada semilla).
2. En otra terminal, entra a esa carpeta y míralos: `cat`, `head`, `grep`. No hace falta instalar nada.
   **Ojo:** el kit (`~/entreno`) también tiene su propio `pyproject.toml` y su `uv.lock`, los de la herramienta
   `entreno`. Las preguntas son sobre los de la carpeta de datos, no sobre esos. Si dudas dónde estás, `pwd`.
3. Contesta las 5 preguntas. Tienes dos intentos en cada una; si fallas las dos, te dice la respuesta y otro día te
   toca otra semilla.

Al final, `uv run entreno predecir 01-uv-lock` te enseña 3 comandos y tú adivinas su salida antes de verla.

## Para leer después

La teoría completa está en Sensei, en la lección «Python, paquetes y entornos»: las secciones «Lo que pides y lo que
instalas: pyproject.toml y el lock file» y «uv y conda». https://sensei.trueml.app/python-ecosistema/

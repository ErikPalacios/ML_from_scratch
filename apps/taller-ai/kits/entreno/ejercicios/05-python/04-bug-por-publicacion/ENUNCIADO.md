---
titulo: Funcionaba en mi laptop
tipo: bug
area: Python
tema: "Rutas relativas y absolutas con pathlib"
semana: 5
minutos: 15
archivos: [por_publicacion.py]
---

# 04 · Funcionaba en mi laptop

**Tipo:** Encuentra el bug · **≈ 15 min** · tu archivo: `solucion/por_publicacion.py`

Alba limita a 3 los videos por publicación, y alguien escribió una función que cuenta cuántos tiene cada una para
revisar que nadie se pase. En su laptop, llamándola con `Path("subidas")` y sus videos de prueba, «funcionaba». En el servidor la llaman con
la ruta completa (`/srv/alba/subidas`) y regresa un diccionario vacío o con llaves raras.

Está en `con_bug.py`, en esta carpeta. **Tiene 3 bugs.** Cópiala a `solucion/por_publicacion.py` y arréglala ahí
(no edites `con_bug.py`).

Términos nuevos:

- **`glob`**: busca rutas con comodines. `carpeta.glob("*/*/*.mp4")` busca exactamente dos carpetas abajo;
  `carpeta.rglob("*")` busca en todas las subcarpetas (la *r* es de *recursive*). Los comodines distinguen mayúsculas:
  `*.mp4` no encuentra `video_1.MP4`.
- **`.parent`** / **`.name`**: la carpeta que contiene a una ruta, y el último pedazo de la ruta.

## Qué tiene que hacer

`videos_por_publicacion(carpeta)` recibe la carpeta `subidas/` (relativa o absoluta) y devuelve un diccionario
`{publicacion_id: cuántos videos}`, por ejemplo `{"P-104233": 2, "P-551920": 1}`. Un video es un archivo `.mp4` o `.MP4`;
los archivos ocultos (`._video_1.mp4`) no son videos.

Las pruebas te enseñan un problema a la vez. Antes de cambiar nada, corre la función con los datos de
`uv run entreno datos 04-bug-por-publicacion` y mira qué regresa.

## Para leer después

«Python, paquetes y entornos»: https://sensei.trueml.app/python-ecosistema/ · «La terminal y la shell», sección «La
carpeta donde estás» (rutas relativas y absolutas): https://sensei.trueml.app/terminal/

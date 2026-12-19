---
titulo: El resumen de las subidas
tipo: escribe
area: Python
tema: "JSON y diccionarios"
semana: 5
minutos: 20
archivos: [resumen.py]
---

# 06 · El resumen de las subidas

**Tipo:** Escribe · **≈ 20 min** · tu archivo: `solucion/resumen.py`

Cada publicación de `subidas/` trae un `meta.json` con lo que dijo el teléfono de cada video:

```json
{
  "publicacion_id": "P-104233",
  "vendedor_id": "V-20311",
  "subida_utc": "2026-11-03T18:25:02Z",
  "telefono": "Galaxy A54",
  "videos": [
    {"archivo": "video_1.mp4", "segundos": 12.4, "creado": "2026-11-03T18:22:10Z", "rotacion": -90, "audio": true},
    {"archivo": "video_2.mp4", "segundos": 31.0, "creado": null, "rotacion": 0, "audio": false}
  ]
}
```

Antes de procesar los videos, el equipo quiere un resumen rápido de qué llegó.

Términos nuevos:

- **JSON**: texto con objetos `{"llave": valor}` y listas `[…]`. En Python, `json.loads(texto)` lo vuelve
  diccionarios y listas; `null` se vuelve `None`, y `true`/`false`, `True`/`False`.
- **Hora de grabación** (`creado`): la que guarda el teléfono en el video. A veces no viene (`null`): algunos
  teléfonos o apps de edición la borran.
- **Rotación** (`rotacion`): los grados que el reproductor debe girar el video para verlo derecho. El teléfono graba
  de lado y lo anota aquí en vez de girar los pixeles. 0 = no hay que girar.

## Qué tiene que hacer

En `solucion/resumen.py`, la función `resumir(carpeta)`: recibe `subidas/` (como `Path` o como texto), lee **todos**
los `meta.json` que haya adentro y devuelve:

```python
{
    "publicaciones": 12,   # cuántos meta.json
    "videos": 21,          # cuántos videos en total
    "sin_audio": 4,        # videos con "audio": false
    "sin_hora": 3,         # videos con "creado": null
    "rotados": 13,         # videos con rotación distinta de 0
    "segundos": 402.7,     # la suma de "segundos" de todos los videos, redondeada a 1 decimal (float)
}
```

## Cómo pruebas

`uv run entreno datos 06-resumen-subidas`; abre un `meta.json` con `cat` o `jq .` antes de escribir. `uv run entreno revisar 06-resumen-subidas`.

## Para leer después

«Archivos y formatos», sobre JSON: https://sensei.trueml.app/formatos/

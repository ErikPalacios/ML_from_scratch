# Dojo de entrenamiento ML engineer's · IA Privada · Estación 8: Entrega sin internet

Este es un mini-proyecto de práctica. El despacho de abogados ya decidió: su IA corre en un servidor propio que **no tiene salida a internet**. Tu trabajo como integrador es entregarle la pila completa (el motor con el modelo, el gateway LiteLLM con su base, el RAG de la estación 5, y Prometheus con Alertmanager de la estación 7) en un **paquete** que se lleva en un USB: las imágenes de contenedor por digest, los pesos con su sha256, la configuración, un manifiesto firmado con OpenSSL y un instalador que revisa todo antes de arrancar, actualiza y regresa a la versión anterior sin internet. La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Qué es de verdad y qué no.** Todo corre de verdad: skopeo 1.25.1 baja imágenes reales, OpenSSL firma con Ed25519, el servidor es un Docker 29 real (Docker dentro de Docker, `docker:29-dind`) en una red interna de Docker **sin salida**, y adentro corren llama.cpp (Qwen3 0.6B en CPU), LiteLLM 1.111.0, Postgres 17, tu RAG, Prometheus 3.16.0 y Alertmanager 0.35.1. Lo que cambia respecto al despacho: el despacho es linux/amd64 con GPU NVIDIA y vLLM 0.34.0 con Qwen3 32B AWQ; el dojo es linux/arm64 (tu Mac) con llama.cpp y Qwen3 0.6B. El paso 6 arma la variante para una GPU NVIDIA; empacarla e instalarla en una GPU es la parte que pide la tarjeta. Siempre que muestres un número, di de dónde salió.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | El mundo: `servidor.py` (el servidor sin internet y su puente), `llaves.py` (la llave de firma; `confiar` y `rotar`), `usb.py` (lleva un paquete al servidor), `pila.py` (secretos, la clave del RAG, esperar y logs), `red.py` + `red/` (la zona: correr algo sin salida), `novedades.py` (lo que trae la v2 y la v3 rota), `modelos.py`, `gpu.py`, catálogos, muestras de nvidia-smi y el esqueleto. | **No.** |
| `rag/` | Tu RAG de la estación 5 con su `Dockerfile`. | No (salvo lo que haga `mundo/novedades.py`). |
| `pila/imagenes.yaml`, `pila/gateway.yaml`, `pila/prometheus.yml`, `pila/reglas.yml`, `pila/alertmanager.yml` | Qué imágenes lleva la pila y la configuración de cada pieza. Dados. | No. |
| `pila/compose.yaml` | La pila del despacho. | **Sí** (paso 1). |
| `pipeline/empacar.py` | La fábrica: bajar, construir, enlazar pesos, manifiesto y firma. | **Sí** (paso 2). |
| `pipeline/instalar.py` | El instalador: revisar, cargar, arrancar, probar, regresar. | **Sí** (pasos 3 y 5). |
| `pipeline/sin_salida.py` | La prueba de que nada sale. | **Sí** (paso 4). |
| `pipeline/simulacro.py` | Subir, regresar y una versión rota que regresa sola. | **Sí** (paso 5). |
| `pipeline/variante_gpu.py`, `pipeline/elegir.py` | La pila para una GPU NVIDIA (elegir.py viene dado, de la estación 7). | **Sí** variante_gpu (paso 6). |
| `fabrica/` | La fábrica: `llaves/` (la privada **nunca** sale de aquí), `cache/` (cada imagen por su digest), `paquetes/`. | La escribe tu código. |
| `servidor/` | El disco del servidor: `confianza/` (las públicas que acepta), `usb/`, `versiones/`, `secretos/`, `estado.json`. | La escribe tu instalador. **No** leas ni pegues `secretos/` en el chat. |
| `verificar.py` | Los 9 checks de «listo». | No. |
| `romper.py` | Mete fallas en el USB, las llaves, la pila o el servidor. Nunca en `pipeline/`. | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (Construir con ayuda) y solo los objetivos (Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía.
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto del despacho, dilo en una línea: el servidor es Docker dentro de Docker en una red interna (en el despacho, una máquina en una VLAN sin puerta de enlace); el USB son enlaces duros (en el despacho, otro disco); arm64 y llama.cpp en CPU (en el despacho, amd64 y vLLM en GPU).
- Nunca inventes salidas: si no corriste algo, di que no lo corriste.
- Usa el Python del entorno (`source .venv/bin/activate`). El instalador, el simulacro y lo que corre «en el servidor» van **dentro de la zona**: `python mundo/red.py correr -- python pipeline/instalar.py …`. Docker: los scripts usan su propio `DOCKER_CONFIG` (`.docker/`); para hablarle a mano al servidor: `export DOCKER_CONFIG=$PWD/.docker DOCKER_HOST=tcp://127.0.0.1:23750`.
- Los enlaces duros: los pesos y los tar se comparten entre `modelo/`, `fabrica/`, `servidor/usb/` y `servidor/versiones/`. Nunca escribas dentro de uno de esos archivos: cambiarías todas sus copias. Para cambiar uno, se escribe uno nuevo.
- Antes de correr algo que cambia el estado (`mundo/servidor.py arrancar|parar|borrar`, `mundo/llaves.py crear|confiar|rotar`, `mundo/usb.py copiar`, `mundo/novedades.py`, `pipeline/empacar.py`, `pipeline/instalar.py instalar|regresar|limpiar`, `pipeline/simulacro.py`, `python mundo/reiniciar.py`, `python romper.py`), dilo. Lo que solo lee (`verificar.py`, `instalar.py revisar|estado`, `mundo/servidor.py estado|probar`, `mundo/pila.py estado|log`, `mundo/llaves.py ver`, `pipeline/sin_salida.py`, `pipeline/variante_gpu.py --muestra`) se puede correr directo.
- **Nunca** desactives una revisión del instalador para que algo «pase», ni copies una llave pública dentro de un paquete, ni pongas una llave privada en `pila/`. Si el instalador rechaza algo, el rechazo es la noticia.
- Los tiempos: el primer `empacar.py` ≈ 6 min (baja ≈ 1.3 GB de imágenes); después, segundos. `instalar.py instalar` ≈ 3–4 min la primera vez (carga ≈ 1.4 GB al servidor y LiteLLM crea su base), ≈ 2 min después. `verificar.py` ≈ 3 min. El simulacro ≈ 10 min. Disco: el servidor ocupa ≈ 7 GB dentro de Docker (LiteLLM, 3.1 GB).
- **La GPU cuesta dinero o es de la persona.** Nunca abras cuentas, nunca escribas datos de pago ni llaves, nunca lances un pod ni bajes los 10 GB de vLLM sin que la persona lo pida.
- Al terminar la sesión: `python mundo/servidor.py parar`. Para liberar el disco: `python mundo/servidor.py borrar`.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-01 10:42 · Construir con ayuda · paso 3 (el instalador)
- **Hice:** …
- **Medí:** … (números reales que salieron)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "ia-privada-entrega",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-01T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-01T10:42:30-06:00", "ronda": "guiado", "paso": "instalar", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-01T10:41:02-06:00", "pasan": ["mundo", "pila"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python -m json.tool taller/progreso.json > /dev/null`.

# Dojo de entrenamiento ML engineer's · Agentes · Estación 3: Contexto y memoria

Este es un mini-proyecto de práctica. Reproduce en pequeño, en una Mac sin rentar GPU (el modelo corre en tu Mac), sin Docker y sin nube, la tercera estación de la rama «Agentes»: **el agente de soporte del marketplace** en conversaciones largas, servido con Qwen3 4B en llama-server con una ventana de 8,192 tokens. El bucle y las 8 tools vienen hechos (estaciones 1 y 2); aquí se escribe lo que mantiene el contexto en orden: contar tokens como el servidor, un presupuesto antes de llamar, el recorte de resultados viejos, los hechos guardados por código y la compactación, un principio del prompt que no cambia (para el caché), un registro de pasos en SQLite que reanuda sin repetir efectos y una memoria entre conversaciones sin texto del cliente. Al final se mide con tres modos. La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | El marketplace ficticio (`datos/`) y su sistema interno (`tienda.py`: fallas inyectables, entre ellas `caida_despues`, que aplica el efecto y «tira» el proceso; `consultar(llave)` dice si una operación ya se aplicó; `auditoria` cuenta cada efecto); `apoyo.py` (la `Sesion` y el validador); el modelo de guion (`guion.py`, `guiones/`), que cuenta los tokens con llama-server y contesta su mismo 400; las 4 conversaciones largas (`tareas/largas.json`); `oraculo.py` (¿se resolvió?, ¿inventó un id?, ¿pagó dos veces?); `modelos.json` y `modelos.py`; `servidor.py` (arranca, para y revisa llama-server, con su log en `.taller/servidor.log`); `referencia/` (la medición en la Mac del dojo); `reiniciar.py` y el esqueleto. | **No.** |
| `modelo/` | El GGUF del 4B, bajado (o enlazado) por `mundo/modelos.py`. | No. |
| `servidor.env`, `servir.sh`, `agente.env` | Cómo se sirve el modelo (`CONTEXTO=8192`: la ventana) y cómo se porta el agente (`MODO=nada\|recorte\|completo`). | No: vienen dados. |
| `pipeline/contexto.py` | De la persona: `contar`, `cabe`, `k_max`, `llamar_con_presupuesto`, `recortar` (y su `talon`), `hechos_vacios`, `anotar`, `texto_hechos`, `compactar` y `mensajes_iniciales`. El contrato va arriba del archivo. El esqueleto trae `recortar`, `hechos_vacios`, `anotar`, `compactar` y `mensajes_iniciales` en versión PROVISIONAL (marcada así), para que el bucle corra desde el paso 0. | **Sí** (pasos 1 a 5). |
| `pipeline/registro.py` | De la persona: `Registro` (SQLite en WAL con `synchronous=FULL`), `ejecutar_registrado` y `reanudar`. | **Sí** (paso 6). |
| `pipeline/memoria.py` | De la persona: `nota_de`, `revisar`, `recordar`, `leer` y `como_texto`. | **Sí** (paso 7). |
| `pipeline/bucle.py`, `pipeline/tools.py` | El bucle (llama a `contexto.py` en cada paso según el modo) y las 8 tools de la estación 2. | No: vienen dados. |
| `pipeline/conversar.py` | Corre una conversación entera desde la terminal: `--tarea irene\|ana\|jorge\|karla`, `--guion` (y con él `--despues "…"`: un turno más con el 4B de verdad sobre el escritorio que dejó el guion), `--modo`, `--registro`, `--memoria`, `--falla`. Muestra cada llamada con sus tokens (y cuántos salieron del caché), cada recorte y compactación, y el veredicto. | No: viene dado. |
| `medir.py` | `escalera`, `largas`, `cache`, `resumen`, `bloque`, `reanudar` y `--tabla`. | No. |
| `verificar.py` | Los 11 checks. Casi todos usan el modelo de guion (que cuenta con el servidor de verdad: el 4B tiene que estar arriba); `real` usa el 4B; `medicion` revisa `resultados/`. | No. |
| `romper.py` | Agrega al final de `contexto.py`, `registro.py` o `memoria.py` un bloque de «ajustes» de un compañero (con respaldo de los tres en `.taller/respaldo/`). | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (ronda Construir con ayuda) y solo los objetivos (ronda Construir solo). | No. |
| `estado/` | `registro.sqlite` y `memoria/<cliente>.json`: lo que el agente guarda entre corridas. `mundo/reiniciar.py` lo borra. | Lo escribe el código de la persona. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |
| `taller/registro.py` | Lo usan `verificar.py` y `romper.py` para anotar sus corridas y las fallas cerradas. | No. |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. La primera vez que aparezca un término técnico, dilo en inglés con su explicación y una analogía. La de esta estación: **el escritorio del pasante**. El modelo sigue siendo el pasante de la estación 1 (y tu código la archivista que revisa sus papeletas; las tools, los formularios de la estación 2). En su escritorio solo caben tantas hojas (la ventana de contexto). Lo que ya no cabe se va al archivero, pero con una ficha que dice dónde quedó (el talón del recorte); lo que no se puede perder va en una hoja aparte que escribe la archivista, no el pasante (los hechos). Y el registro de pasos es la bitácora de la archivista: si se va la luz, sabe qué cheque ya firmó.
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto del caso, dilo en una línea. Por ejemplo: Qwen3 4B con 8,192 tokens de ventana en vez del modelo grande del caso; textos pegados para que la conversación crezca rápido; una tienda en memoria; SQLite en un archivo en vez de una base de datos de producción.
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. Lo que cambia entre corridas (la temperatura 0.7 de la medición) se reporta como rango o con su intervalo.
- No hace falta entorno virtual: todo el kit usa solo la biblioteca estándar de Python 3 (`python3`, con `sqlite3`).
- Las tools llevan su nombre en inglés (es como las ve el modelo y como las nombra el caso); sus descripciones, sus errores y sus mensajes van en español.
- Antes de correr algo que cambia el estado, dilo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/modelos.py`, `python3 mundo/reiniciar.py`, `python3 romper.py`, `python3 medir.py`, y `pipeline/conversar.py` con `--registro` o `--memoria` (escriben en `estado/`). Puedes correr directo lo que solo lee: `python3 verificar.py`, `python3 mundo/servidor.py estado|log`, `python3 mundo/modelos.py --listar`, `curl http://127.0.0.1:9941/…`, `python3 pipeline/conversar.py` sin esas dos opciones, `python3 medir.py --tabla`.
- Las mediciones tardan (las conversaciones largas, ≈ 50 min): córrelas en segundo plano y no corras nada más contra el servidor mientras tanto, porque atiende una petición a la vez y las llamadas se forman.
- El servidor corre en segundo plano y comparte el puerto 9941 con los otros kits de la rama: un tamaño a la vez. Al terminar la sesión, `python3 mundo/servidor.py parar`.
- La clave de `servidor.env` es de práctica: no la pegues en ningún otro lado. Los teléfonos, correos y tarjetas de `mundo/datos/` son inventados.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-18 10:42 · Construir con ayuda · paso 4 (hechos y compactación)
- **Hice:** …
- **Medí:** … (números reales que salieron)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "agentes-contexto",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-18T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-18T10:42:30-06:00", "ronda": "guiado", "paso": "compactacion", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-18T10:41:02-06:00", "pasan": ["mundo", "tokens"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python3 -m json.tool taller/progreso.json > /dev/null`.

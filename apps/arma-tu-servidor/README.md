# Arma tu servidor

Un simulador de TrueML para montar servidores de IA propios: ves llegar las preguntas, la fila de cada GPU y la respuesta escribiéndose a la velocidad simulada. El plan completo (escalera de retos, cobro, 3D) está en [docs/plan-simulador-servidores.md](../../docs/plan-simulador-servidores.md). La fase 1 trae el motor y el primer reto gratis, «Hazle una pregunta», en 2D; está en vivo en https://armaservidor.trueml.app.

JS sin framework y sin dependencias. La página se ve completa sin JavaScript (texto, SVG del estado inicial, cuentas y tabla del p95) y abre sin conexión después de la primera visita.

```bash
node ../trueml/sync.mjs     # copia el diseño, las calculadoras de IA Privada, gpus.json, equipos.json y la ficha del despacho
node tools/build.mjs        # arma dist/
node tools/prueba.mjs       # el motor contra content/banco/esperados.json (33 pruebas)
node tools/check.mjs        # en Chrome: anchos 375/768/1024 en claro y oscuro, tema, globo, el reto en vivo, sin JS y sin conexión
```

## El motor (`motor/`)

Dos capas, las mismas en Node y en el navegador:

| Archivo | Qué hace |
|---|---|
| `estatico.mjs` | **La capa estática.** `estatico(estado, datos)` evalúa las specs de las calculadoras de IA Privada (`sizing` y `velocidad`) con su propio `evaluar()` (`vendor/ia-privada/evaluar.mjs`). No escribe fórmulas: solo un adaptador de nombres (`NOMBRES`: `prompt` → `Np`, `gpu` → los campos de `gpus.json`…). Si una fórmula cambia en IA Privada, cambia aquí al correr el sync. |
| `servidor.mjs` | **La capa con tiempo.** `paso(e, dt, rng)` avanza un servidor de varias réplicas detrás de un balanceador. Cada réplica es el paso de `vllm_dojo.py` del Dojo (batching continuo con chunked prefill de 2,048 tokens, `--max-num-seqs 8`), con los FLOPs de la atención como la herramienta de sizing para que un prompt solo tarde exactamente su TTFT. Determinista: todo el azar sale del `rng`. Las diferencias con `vllm_dojo.py` están en la cabecera del archivo. `crearMedidor`/`medir` cuentan las preguntas en fila y las respuestas lentas para las metas. |
| `tanda.mjs` | **El p95**, siempre de una tanda aparte de 200,000 llegadas, nunca de la animación: la simulación de la lección «De requisitos a hardware», portada línea por línea. |
| `azar.mjs` | El Mersenne Twister de Python (`random.Random(semilla)`), portado: misma semilla, misma secuencia. Por eso la tanda reproduce la tabla de la lección a 6 decimales y no hace falta tolerancia. |
| `reloj.mjs` | Pausa, ×1, ×10 y ×600; recorta los saltos grandes (pestaña oculta). |
| `vista.mjs` | La capa que se dibuja debajo de cada réplica (fila, prompt que lee, conversaciones que escriben), en SVG de texto: la usan el build (estado inicial) y el navegador. |

## El contenido (`content/`)

| Archivo | Qué hay |
|---|---|
| `retos/<id>.json` | La estructura de un reto: estado (con qué hechos de la ficha del despacho tiene que coincidir), controles, apuesta, metas, tanda y enlaces. Sin textos. |
| `textos/es.json` | **Todos los textos**, por llave. El inglés llega en la fase 8 como `en.json`. Ningún número escrito a mano: cada cifra es un `{marcador}` que el build llena con el motor y dice su fuente (medido, herramienta o simulación). `[[id\|texto]]` abre el globo de un término del glosario de IA Privada. |
| `flujos/<id>.json` | El diagrama del flujo para `vendor/ronda/diagram.js` (el motor de diagramas de la Ronda). El build lo dibuja en Node con un DOM mínimo (`tools/dom-min.mjs`) para el SVG inicial; el navegador lo vuelve a dibujar y le suma las fichas que viajan por las aristas. |
| `banco/esperados.json` | Los valores que el motor tiene que dar, con tolerancia y fuente: 19.32 GB, 2.38 s, 1.724 s, la tabla del p95 de la lección… |
| `datos/` | **Generado** por `apps/trueml/sync.mjs`: las calculadoras de IA Privada, `gpus.json` y `equipos.json` de Sensei, `despacho.json` y `glosario.json` (los términos de IA Privada ya resueltos, con la definición de Sensei cuando la toman de ahí). No se edita a mano. |

`site/` trae `app.js` (el reto en el navegador), `tema.js`, `arma.css` (diseño Dojo con los `--tm-*`), `sw.js` y el manifest.

## Despliegue

Vive en **https://armaservidor.trueml.app** (el host `arma-tu-servidor.vercel.app` redirige ahí con una redirección permanente de `vercel.json`, que Vercel sirve como 308, igual que `ia-privada`). Proyecto de Vercel `arma-tu-servidor` (equipo erikpalacios-projects) conectado a GitHub `ErikPalacios/ML_from_scratch`, Root Directory `apps/arma-tu-servidor`, rama de producción `main`, y «saltar el deploy si la carpeta no cambió» (`enableAffectedProjectsDeployments`) como `ia-privada`: se publica con merge a `main` + push, y el último commit tiene que tocar esta carpeta. Para verificar, el BUILD de `/sw.js` en producción tiene que ser el de `dist/sw.js`. Publicada el 2026-12-02 (fase 1, BUILD `38a1b0e6e84a` verificado en vivo).

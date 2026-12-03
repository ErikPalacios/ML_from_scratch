# Arma tu servidor

Simuladores de TrueML para montar servidores de IA propios: ves llegar las preguntas, la fila de cada GPU y la respuesta escribiéndose a la velocidad simulada. El plan completo (la escalera de simuladores, el cobro, el 3D) está en [docs/plan-simulador-servidores.md](../../docs/plan-simulador-servidores.md). Hoy hay tres simuladores gratis: «Hazle una pregunta» (el 2 de la galería), en una escena 3D (el despacho con sus escritorios, el cable, el balanceador y el servidor 4U con sus GPUs), y «La torre de dos GPUs» (el 3): una workstation de IA real en 3D, pieza por pieza y cable por cable, hilo por hilo, que se recorre o **se arma** («Ármala»: 25 pasos en el orden real, fallas que se pueden provocar y el encendido con PS_ON, PWR_OK y los códigos Q del manual de ASUS). Y «El servidor de rack» (el 4): las mismas piezas de la torre acostadas en un chasis Supermicro de 4U sobre sus rieles, en un rack de 19 pulgadas con dos PDU, con bahías y ventiladores hot-swap, dos fuentes redundantes con su PDB y cada cable hasta las PDU; el servidor sale sobre sus rieles, y la página dice lo que no cuadra con estas piezas (a 127 V no hay redundancia; a la PDB le faltan conectores). Cada simulador trae sus **retos** (apuesta, metas, pregunta para otro caso) opcionales y plegados. En vivo en https://armaservidor.trueml.app.

JS sin framework; la única dependencia es three.js, empaquetado y fijado en `vendor/three/` (ver su `LEEME.md`). La página se ve completa sin JavaScript (texto, SVG del estado inicial, cuentas y tabla del p95) y abre sin conexión después de la primera visita. Sin WebGL o con movimiento reducido, el escenario se queda en 2D (el SVG de `diagram.js` con fichas que viajan).

```bash
node ../trueml/sync.mjs     # copia el diseño, las calculadoras de IA Privada, gpus.json, equipos.json y la ficha del despacho
node tools/build.mjs        # arma dist/
node tools/prueba.mjs       # el motor contra content/banco/esperados.json y «Ármala» (46 pruebas)
node tools/check.mjs        # en Chrome: anchos 375/768/1024 en claro y oscuro, tema, globo, el simulador en 2D y en 3D, la torre (recorrerla y armarla), el rack, sin JS y sin conexión
node tools/check.mjs --solo torre   # solo una parte: torre, rack o base (lo demás)
node tools/ilustraciones.mjs  # vuelve a dibujar las ilustraciones isométricas de la portada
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
| `vista.mjs` | La capa que se dibuja debajo de cada réplica (fila, prompt que lee, conversaciones que escriben), en SVG de texto: la usan el build (estado inicial) y el escenario 2D. |

## El contenido (`content/`)

| Archivo | Qué hay |
|---|---|
| `simuladores/<id>.json` | La estructura de un simulador: estado (con qué hechos de la ficha del despacho tiene que coincidir), controles, retos (apuesta y metas), tanda y enlaces. Sin textos. |
| `equipos/<id>.json` | **Un equipo en 3D a detalle** (hoy, `torre.json` y `rack.json`): `hechos` con su fuente (cada cifra que dice la página es un `{marcador}` de aquí), `piezas`, `cables` (de qué pieza a cuál, calibre y `pines`: la función de cada hilo en el orden del conector), `energia` (la suma de watts contra la fuente), `armado` (los pasos en orden, con sus `intentos` equivocados, los que se pueden `saltar`, dejar a `medio` entrar u `opciones`; `encendido` y `post`, los códigos Q) y `medidas` en milímetros para la escena. Las posiciones de los conectores en la tarjeta madre son aproximadas, sobre la foto de ASUS, y lo dice su nota. El build falla si un cable va a una pieza que no existe, si falta un texto o si un hilo no tiene nombre. |
| `galeria.json` | El orden de la portada (la Jetson primero) y cuáles ya están hechos; los demás salen como «próximamente». |
| `ilustraciones/<id>.svg` | **Generado** por `tools/ilustraciones.mjs`: la ilustración isométrica de cada tarjeta, con clases que `arma.css` pinta con los tokens del tema. |
| `textos/es.json` | **Todos los textos**, por llave. El inglés llega en la fase 8 como `en.json`. Ningún número escrito a mano: cada cifra es un `{marcador}` que el build llena con el motor y dice su fuente (medido, herramienta o simulación). `[[id\|texto]]` abre el globo de un término del glosario de IA Privada. |
| `flujos/<id>.json` | El diagrama del flujo para `vendor/ronda/diagram.js` (el motor de diagramas de la Ronda). El build lo dibuja en Node con un DOM mínimo (`tools/dom-min.mjs`) para el SVG inicial; el navegador lo vuelve a dibujar y le suma las fichas que viajan por las aristas. |
| `banco/esperados.json` | Los valores que el motor tiene que dar, con tolerancia y fuente: 19.32 GB, 2.38 s, 1.724 s, la tabla del p95 de la lección… |
| `datos/` | **Generado** por `apps/trueml/sync.mjs`: las calculadoras de IA Privada, `gpus.json` y `equipos.json` de Sensei, `despacho.json` y `glosario.json` (los términos de IA Privada ya resueltos, con la definición de Sensei cuando la toman de ahí). No se edita a mano. |

`site/` trae `equipo.js`, `armado.js`, `motor3d.js`, `wrx90.js`, `torre.js` y `rack.js` (la página de los equipos en 3D; `motor3d.js` es el motor común: luz, materiales, `juntar()`, los cables hilo por hilo con `haz()` y `cordon()`, despiece, elegir, vistas, mouse y los marcos de «Ármala»; `wrx90.js` es la tarjeta ASUS con su CPU, RAM, disco, conectores y las dos GPUs, que usan la torre y el rack; `torre.js` y `rack.js` solo construyen su gabinete y sus cables y devuelven sus vistas; la página carga `site/<equipo>.js`; `armado.js` es el estado de «Ármala» y lo que pasa al encenderla, sin DOM, el mismo en el navegador y en `tools/prueba.mjs`; `torre.js` arma con three.js el gabinete, la tarjeta madre, el CPU con su disipador, la RAM, las GPUs, la fuente y cada cable hilo por hilo desde `content/equipos/torre.json`; los hilos siguen la rejilla de su conector con transporte paralelo para no torcerse, y al elegir un cable toman el color de su función; vistas, tapas, despiece, elegir tocando y mouse para girar), `app.js` (el simulador en el navegador: motor, controles, lecturas, retos y el escenario 2D de respaldo), `escena.js` (la escena 3D: solo **lee** el estado del motor; dibuja solo cuando algo cambia y nunca fuera de pantalla; tres vistas, Todo / Oficina / Servidor; con el mouse se gira, se acerca con la rueda y se vuelve con doble clic; en el celular no hay órbita, para no robar el scroll), `tema.js`, `arma.css` (diseño Dojo con los `--tm-*`), `sw.js` (three.js va en su propia caché, con la versión como llave) y el manifest.

Las rutas viejas `/retos/…` redirigen a `/simuladores/…` (`vercel.json`, permanente).

## Despliegue

Vive en **https://armaservidor.trueml.app** (el host `arma-tu-servidor.vercel.app` redirige ahí con una redirección permanente de `vercel.json`, que Vercel sirve como 308, igual que `ia-privada`). Proyecto de Vercel `arma-tu-servidor` (equipo erikpalacios-projects) conectado a GitHub `ErikPalacios/ML_from_scratch`, Root Directory `apps/arma-tu-servidor`, rama de producción `main`, y «saltar el deploy si la carpeta no cambió» (`enableAffectedProjectsDeployments`) como `ia-privada`: se publica con merge a `main` + push, y el último commit tiene que tocar esta carpeta. Para verificar, el BUILD de `/sw.js` en producción tiene que ser el de `dist/sw.js`. Publicada el 2026-12-02 (fase 1, BUILD `38a1b0e6e84a` verificado en vivo).

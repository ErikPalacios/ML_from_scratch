# Plan: «¿Qué servidor necesito?», la calculadora de Arma tu servidor

Versión 2, del 2026-12-08. Reescrita con la revisión independiente del mismo día (la v1 prometía un configurador con guía de armado y no tenía ni la regla que elige el escalón ni datos medidos de visión). Vive dentro de `apps/arma-tu-servidor` (armaservidor.trueml.app), en `/calculadora/`, en español y en inglés («What Server Do I Need?»).

## 1. Qué es

No es «compra esto». Es: **«tu carga se parece al caso Y; el escalón que conviene probar es X; esto es lo que tienes que medir en un piloto antes de comprar»**. Así deciden los 6 casos de la app, y así la calculadora enseña el método en vez de dar un veredicto.

Cuatro pasos:

1. **¿Los datos pueden salir del edificio?** Es la primera pregunta, porque cambia todo: si pueden, lo honesto casi siempre es una API o rentar GPUs (la lección de TCO: el servidor propio se justifica por privacidad, no por precio). Luego eliges **la tarea principal** y, si hay, **las tareas que la acompañan**.
2. **Contestas las preguntas** de esa tarea. Cada una trae un valor típico, y cada valor típico tiene su fuente o la etiqueta **supuesto**.
3. **Ves las cuentas paso a paso**: la ecuación, los números sustituidos y de dónde sale cada dato (**medido > herramienta > simulación**). Se imprimen o se guardan como PDF: la **memoria de cálculo**.
4. **El resultado**: el escalón probable (o «API / renta»), el caso más parecido, el porqué («por qué no el de abajo, por qué no el de arriba»), **qué medir en el piloto**, el simulador que toca y la **guía**: un índice de lo que la app ya tiene verificado, más las pruebas de aceptación con tus números.

## 2. Por qué esto no es el configurador que se descartó

El plan del simulador descartó un modo libre (`docs/plan-simulador-servidores.md`, sección 3): reglas de compatibilidad sin fondo y veredictos tomados como consejo de compra. Esta calculadora lo evita así:

- **Ocho salidas cerradas** (sección 5), cada una con un equipo de referencia que ya existe con fuente y fecha. Nunca arma combinaciones.
- **Una regla de selección escrita** (sección 4) y probada en los ocho escalones, no solo en el del 4U.
- **Bandas, no números**, con la suposición que mueve la banda escrita al lado.
- **El resultado es un piloto, no una compra.** La memoria de cálculo termina con lo que hay que medir (TTFT p95 contra la meta, tok/s con N a la vez, el examen de calidad) y cuántas horas de GPU rentada cuesta medirlo.
- **Lo que no tiene fórmula se dice.** La calidad del modelo es una entrada («mídelo con tu examen»), no una salida. Las velocidades de un MoE salen optimistas y la memoria lo avisa.

## 3. Tareas y preguntas

### Preguntas comunes (todas las tareas)

- ¿Los datos pueden salir del edificio? (sí / solo a una nube en México o con contrato / no)
- ¿Se puede caer? (sí / necesita N+1)
- El lugar: ¿oficina con contactos de 127 V, hay 220 V, hay un cuarto con aire?
- Presupuesto aproximado (opcional, solo para decir «no alcanza» con honestidad)

### Las tareas

| Tarea | Preguntas propias | Lo que se calcula |
|---|---|---|
| **Asistente o chat interno** | Personas, preguntas por persona al día, horas con tráfico, factor de pico, largo de la pregunta y de la respuesta (con ejemplos: «un correo», «un contrato de 50 páginas»), modelo (8B / 32B / 70B / MoE), **¿razona (thinking)?**, meta de TTFT y de tok/s | Pesos + KV, prefill (cómputo), decode (ancho de banda), ley de Little, p95 con `tanda.mjs`, réplicas o tensor parallel |
| **Resumir o extraer de documentos largos** | Documentos al día, páginas por documento, de día o en lote nocturno (ventana) | Lo de arriba con prompts largos; la ventana del lote como en la financiera |
| **Agentes** | Tareas al día, llamadas por tarea, cuánto crece el contexto por llamada | El prefill acumulado; con y sin **prefix caching** (sin él, el cálculo sobredimensiona: se dice) |
| **Código** | Desarrolladores, uso por hora, contexto típico | Como el chat, con contexto largo |
| **RAG** | Documentos y páginas, cuántos son escaneados, cuántos entran al día, preguntas al día | **Parseo de documentos** (Docling o un VLM-OCR: suele ser el cuello, como los ≈ 79 h de la fábrica contra ≈ 0.73 h de embeddings), embeddings, índice (chunks × dimensión × bytes + el overhead de HNSW), reranker (candidatos × tokens por consulta), y lo del chat con prompts largos |
| **Visión en cámaras** | Cámaras, resolución y **códec** de la cámara (H.264, H.265, MJPEG), **a cuántos FPS se analiza** (suele ser 5 aunque la cámara mande 30), tarea (clasificar, detectar, segmentar, seguir), objetos por cuadro y si el tracker usa re-ID, objetos chicos (tiling), latencia máxima, **¿se graba y cuántos días?**, la red de la planta | Ver la sección 3.1 |
| **Preguntarle a una imagen o a un PDF escaneado (VLM)** | Imágenes o páginas al día, resolución, modelo | Tokens por imagen **calculados** con el `preprocessor_config` de cada familia (Qwen-VL, Gemma), el cómputo del encoder de visión, y lo del chat (un PDF de 50 páginas escaneado son decenas de miles de tokens: contexto y KV) |
| **Transcribir audio por lote** | Horas de audio al día, ventana, **¿hay que saber quién habla?** | RTFx medido como **banda** (85–232× en la L40S, ficha de la financiera); la diarización (pyannote) puede pesar más que transcribir (≈ 6.9 h de H100 al día en la financiera); un volumen chico cabe en CPU con faster-whisper |
| **Afinar (LoRA / QLoRA)**, al final y chica | Tamaño del modelo, tokens del dataset, épocas, largo de secuencia | Memoria: pesos (≈ 0.5–0.55 B/parámetro en QLoRA), 16 B/parámetro solo de los entrenables, **activaciones** (con y sin gradient checkpointing). Tiempo ≈ ⅔ de 6·N·D con un MFU que se dice supuesto. Casi siempre sale «renta unas horas» |

**Fuera de alcance, dicho en la página:** voz en tiempo real (es otro régimen: VAD, chunks, ASR + LLM + TTS; Whisper no es streaming) y entrenar desde cero.

### 3.1 Visión: dónde es fácil enseñar algo falso

- **La resolución de la cámara no es la entrada del modelo.** Una cámara 4K se reescala a 640: pesa en el decodificador, en la red y en el preprocesado, no en la inferencia. Lo que sí multiplica la inferencia es el **tiling** para objetos chicos (SAHI).
- **Los FPS de Ultralytics son a batch 1**: miden latencia. Usarlos como throughput sobredimensiona el servidor.
- **MLPerf no mide YOLO** (usa RetinaNet y ResNet): sirve de cruce, no de fuente.
- **El límite de sesiones de las GeForce es de NVENC** (codificar), no de NVDEC. No se dice que una GeForce «solo decodifica N flujos».
- **La fuente principal: las tablas de rendimiento de DeepStream** (flujos 1080p30 por equipo con un modelo de referencia), cruzadas con las tablas de NVDEC del Video Codec SDK y los FPS de cada modelo. Solo los equipos con mediciones publicadas (Jetson, L4, T4, L40S…); los demás salen «sin medición».
- **La latencia por cuadro** = decodificar + esperar a que se llene el lote (hasta un intervalo de cuadro) + inferencia del lote + tracker. Sin la espera del lote sale optimista.
- **La grabación**: almacenamiento = bitrate × cámaras × días. Muchas veces cuesta más que la GPU, y se muestra.
- **Afinar un detector con tus fotos** es lo que de verdad necesita quien hace visión. Una línea honesta: cabe en una GPU de juego o se renta por horas, y no dimensiona el servidor.

### 3.2 Varias tareas a la vez

Una **tarea principal** más **extras residentes** (embeddings, reranker, Whisper, un detector). La memoria se suma por GPU, como el «cruce inicial» de ≈ 45.8 GB del gobierno. El tiempo se combina con un **perfil por hora**: la ingesta y el lote van de noche, el chat de día; si chocan, se dice. Nada de reparto libre entre GPUs. Para ver el choque en vivo, la calculadora enlaza a los casos que ya lo simulan: **SaaS** (el vecino ruidoso, 5,000 documentos de golpe) y **la financiera** (el lote de la noche).

## 4. La regla de selección

Se aplica en este orden. Cada paso queda escrito en la memoria de cálculo.

1. **¿Los datos pueden salir?** Si sí, la salida principal es **«API / renta»**, con su costo al mes, y el escalón propio sale como alternativa («si aun así lo quieres tener»), con el costo de las dos lado a lado.
2. **Para cada escalón, de chico a grande, con el equipo de referencia más grande de ese escalón**, se evalúa con **su propio motor** (nunca con la eficiencia fija de 0.7 donde hay mediciones):
   - Jetson → `motor/jetson.mjs`; tu compu y memoria unificada → `motor/caja.mjs` (las η medidas de llama-bench); workstation → `motor/workstation.mjs` y `motor/paralelo.mjs`; el 4U → `motor/servidor.mjs` con la tanda del p95 de `motor/tanda.mjs`; la escala y los racks → `motor/escala.mjs` y `motor/fila.mjs` (el dominio de falla del pod).
3. **Filtros duros** (si falla uno, el escalón se descarta y se dice por qué):
   - **Memoria**: pesos + la KV de las conversaciones a la vez (de la ley de Little) con su contexto, más los extras residentes, caben.
   - **Metas**: TTFT p95 ≤ la meta, tok/s ≥ la meta con c conversaciones, la ventana del lote se cumple, los FPS analizados con la latencia pedida.
   - **N+1**: si se pidió, el escalón debe aguantar la caída de una réplica cumpliendo las metas (descarta una caja sola).
   - **El lugar**: sin 220 V ni cuarto, el escalón debe caber en un circuito de 15 A a 127 V con la regla del 80 %. Si no cabe, se descarta para «oficina» y sale con el requisito **«necesitas el cuarto»** (enlace a «El cuarto» y «Enchúfalo»).
4. **Se elige el escalón más chico que pasa.** Dentro de él, el equipo de referencia más chico que pasa.
5. **Empate entre la memoria unificada y la workstation** (los dos caben): si la entrada ÷ la salida pasa de ≈ 5 o la meta de TTFT es apretada, gana la workstation (el prefill es cómputo); si el modelo no cabe en la VRAM de la workstation, gana la memoria unificada. El otro sale como «también cabe, con esta diferencia».
6. **Margen**: si el escalón elegido pasa con menos de ≈ 20 % de margen en la métrica más apretada, se dice, y se muestra el de arriba como «si creces».
7. **Siempre**: «piloto primero». Qué medir, con qué herramienta del Dojo, y cuántas horas de GPU rentada cuesta.

**El caso más parecido** (de los 6) sale con una distancia simple sobre personas, tokens de entrada, meta de TTFT y tarea: audio por lote → financiera, documentos largos → clínica, sin internet → gobierno, RAG → despacho, fábrica o SaaS.

## 5. Las salidas

| Salida | Simulador al que lleva |
|---|---|
| **API / renta** | La lección de TCO y los costos de renta de `casos.json` |
| Una Jetson (borde) | «Tu primera IA en una Jetson» (LLM); para visión, «Visión en tiempo real» cuando exista |
| Tu compu | «Tu compu» |
| Memoria unificada (Mac Studio, DGX Spark) | «La memoria unificada» |
| La workstation (1–2 GPUs) | «La workstation» / «La torre» |
| El servidor 4U (2–4 GPUs), con «necesitas el cuarto» si aplica | «El servidor del despacho» + el caso más parecido; «El cuarto» y «Enchúfalo» |
| La escala (HGX / DGX) | «La escala» / «El DGX por dentro» |
| Varios racks | «La fila de racks»; la respuesta honesta es «esto se renta o se contrata» |

**Visión**, mientras no exista su simulador, sale **sin botón de simulador**: la Jetson y el despacho corren LLMs, y mandarla ahí enseñaría otra cosa.

**Llevar tus números al simulador (precarga):** los textos de cada simulador se llenan en el build con el escenario fijo («533 contra 750 preguntas/h»); con otros números, el texto se contradiría. Por eso la precarga va **solo** a los cuatro simuladores con motor continuo: «Sírvelo» del despacho, el taller de la workstation, `caja` (tu compu y la Mac) y `correr` de la Jetson. Se redondea a la opción más cercana y se dice («vienes de la calculadora: 137 personas se redondearon a 150»). Los demás reciben un enlace a lo más parecido.

## 6. La memoria de cálculo y la guía

### La memoria de cálculo (página imprimible)

- Botón **«Imprimir o guardar como PDF»** («descargar» prometería algo que no hace). Arma no tiene renderizador de ecuaciones: son texto Unicode, y una librería de PDF necesitaría fuentes incrustadas para ×, ÷, ≈ y los subíndices, y pesaría cientos de KB.
- `@media print`: tema claro forzado, `break-inside: avoid` en cada cuenta, `document.title` como nombre del archivo.
- Lleva: tus respuestas, cada cuenta con su ecuación, las fuentes con fecha, los pasos de la regla de selección, el escalón y el porqué, las suposiciones que más mueven el resultado, qué medir en el piloto, **la fecha de los datos, el BUILD y un enlace permanente con tus respuestas en la URL** para regenerarla cuando cambien los precios.

### La guía (índice + pruebas de aceptación)

Unas instrucciones de BIOS, drivers y vLLM sin ejecutarlas en el hardware se pudren cada mes y alguien las seguiría. La guía es:

- **La lista de partes de referencia** del escalón (de las fichas y de `equipos.json`), con la fecha del precio.
- **Un índice de lo verificado**: el armado físico de la app («Ármala» de la Jetson, la torre, el rack, el DGX, «Conéctalo») y las estaciones del Dojo con el software probado (vLLM, gateway, evals, observabilidad). Los comandos se enlazan a la documentación del fabricante con «vigente al <fecha>».
- **Las pruebas de aceptación con tus números**, lo único nuevo: TTFT p95 contra la meta, tok/s con N a la vez, tumbar una réplica, tumbar el circuito A, el apagado del UPS, los FPS sin perder cuadros. Salen de `pruebas-carga-*` y del `criterio_velocidad` del despacho.

Se imprime igual que la memoria.

## 7. Técnica

- **El motor corre en el navegador.** Los `datosX()` viven en `tools/datos.mjs`, que importa `node:fs`. El build **hornea** una tabla por equipo (coeficientes, η medidas, VRAM, ancho de banda, watts) en un JSON que la calculadora carga.
- **La tanda del p95** (200,000 llegadas) va en un **Web Worker**, con debounce.
- **Los datos nuevos** (DeepStream, NVDEC, FPS de visión, RTFx, tokens por imagen) van en un archivo propio de Arma con `hechos` (fuente y fecha), porque `gpus.json` y `equipos.json` son de Sensei y no se editan aquí.
- **El inglés va en cada fase**: `tools/idiomas.mjs` hace fallar el build si `en.json` no tiene las mismas llaves, y cada fase se publica.

## 8. Fases

Cada fase cabe en una ventana de 5 horas, va en su propia sesión, una tras otra, lleva su inglés y se publica (merge a main + push, verificado en vivo).

| Fase | Qué | Termina cuando |
|---|---|---|
| 1 | **Esquema de preguntas + regla de selección + `motor/dimensionar.mjs` para LLM y RAG**, con los motores de cada escalón y las tablas horneadas | Pruebas: en los 6 casos, la banda contiene las opciones de la ficha, las tablas (TTFT p95, la ventana de la noche) cuadran con tolerancia y sale el 4U; **más 7 casos sintéticos**, uno por cada otro escalón, con valores de `esperados.json` y de los simuladores (el 8B en la RTX 2060, el 32B en la M5 Ultra con ≈ 6 s de prefill, el 405B que pide la escala, una carga que se va a «API / renta») |
| 2 | **La página `/calculadora/` (LLM y RAG)** + la memoria imprimible + el enlace permanente + el caso más parecido + «API / renta» y «piloto primero» | **Se publica: aquí ya es útil.** Se usa completa en el teléfono, sin conexión |
| 3 | **Datos y motor de visión** (revisión de hechos en la web: DeepStream, NVDEC, Ultralytics) | Cada número con fuente y fecha; los equipos sin medición dicen «sin medición» |
| 4 | **Simulador «Visión en tiempo real», parte A**, y la ruta de visión en la página | Metas (no perder cuadros con N cámaras, latencia por cuadro) y fallas (el decodificador se satura antes que la GPU, el lote grande sube la latencia, la cámara 4K que nadie pidió, la red de la planta, el disco de la grabación). Si sale grande como el DGX, una parte B |
| 5 | **VLM + audio por lote + LoRA** (la calculadora chica) | El audio cuadra con las fichas de la financiera y la clínica; los tokens por imagen, con el `preprocessor_config` citado |
| 6 | **Precarga** en los 4 simuladores con motor continuo | Cada uno abre con los números redondeados y lo dice |
| 7 | **La guía**: índice de lo verificado + pruebas de aceptación por escalón | Cada enlace vivo, cada prueba con tus números |
| 8 | **Revisión final de hechos y de textos** (es y en) | Como la fase 8A del simulador |

Si se corta después de la fase 2, queda una calculadora honesta de LLM y RAG, que es lo que compran los 6 casos.

## 9. Decisiones

Tomadas al aceptar la revisión (2026-12-08):

1. **Todo gratis**: la calculadora, la memoria y la guía. Una guía de pago serían instrucciones vendidas sin ejecutar, y si es un índice de contenido gratis no hay qué cobrar. Lo que se cobra son los simuladores, como dice el plan del simulador.
2. **Afinar (LoRA) entra**, como calculadora chica en la fase 5.
3. **No hay simulador «Un servidor, varias cargas»**: lo cubren los casos SaaS y financiera.
4. **El PDF es la impresión del navegador.**
5. **Fuera de alcance**: voz en tiempo real y entrenar desde cero.

## Fase 1: lo que quedó

Hecho el 2026-12-08, sin página (eso es la fase 2) y sin publicar.

**Qué hay**

- **`content/calculadora/calculadora.json`** tiene las preguntas comunes y las de cada tarea: chat, RAG, documentos (en vivo o de noche), agentes y código.
  - Cada valor típico trae su fuente (una ficha y su hecho, una calculadora de IA Privada, una opción de la herramienta de sizing) o dice «supuesto» con su porqué.
  - El archivo también trae los modelos (cada uno con su preset de sizing, su Jetson, su llama.cpp y su precio de API), el 4U, la workstation, el margen, el piloto y los 6 casos con lo que dice su ficha.
  - Lleva sus propios `hechos`: el margen del 20 %, los 2.42 GB residentes del RAG y 4 precios de DeepInfra.
- **`datosCalculadora()`** en `tools/datos.mjs` toma ese archivo y lo resuelve contra las fichas, las calculadoras y los simuladores. El build lo hornea en **`dist/calculadora/tablas.json`** (≈ 96 KB) y lo incluye en el BUILD.
- **`motor/dimensionar.mjs`** no usa `node:`.
  - Recibe las tablas y las respuestas y devuelve la regla completa en 7 pasos: los escalones, el elegido, la banda, el margen, «si creces», los costos de API, renta y propio, el piloto, el caso más parecido y los avisos.
  - Cada cuenta va con su ecuación y los números puestos (`cuentas[].sustituida`).
- **`tools/prueba.mjs`** tiene 32 pruebas nuevas:
  - los 6 casos sacan el 4U y su banda trae lo de la ficha;
  - el TTFT p95 del despacho y de la clínica, y la noche de la financiera, cuadran con la ficha;
  - hay 7 sintéticos, uno por salida: Jetson, la RTX 2060, la M5 Ultra con ≈ 6 s de prefill, la workstation, el 405B en la escala, varios racks y la API.

**Decisiones**

1. **Cada escalón usa su motor.**
   - **Jetson:** `jetson.mjs`.
   - **Tu compu y la memoria unificada:** `caja.mjs` (llama.cpp, una persona a la vez).
   - **Workstation:** la herramienta de sizing con los números de la tarjeta, más el calor y la luz de `workstation.mjs`.
   - **4U, escala y racks:** la herramienta de sizing con la GPU de cada uno. La escala también usa el HGX de `escala.mjs`, y los racks, la fila (2 servidores por gabinete).

   El tensor parallel sale de la `n` de la herramienta de sizing, no de `paralelo.mjs`.
2. **Con N+1, la caja sola se descarta.** Jetson, tu compu, la Mac y la workstation tienen una sola fuente y una sola tarjeta madre: si se cae, no queda nada. Por eso los 6 casos (todos piden N+1) caen al 4U. Sin N+1, la caída se acepta.
3. **N+1 es un filtro de capacidad.**
   - Con una copia caída, los lugares que quedan deben alcanzar la carga del pico. En el lote, las copias que quedan deben terminar una noche normal.
   - El TTFT con una caída solo avisa (`ttft_con_una_caida`): la ficha del despacho lo acepta así.
4. **Restricciones de escalón:**
   - La **Jetson** solo entra si el lugar es «borde». Su prefill no tiene medición, así que va al piloto.
   - **Tu compu** solo entra si dijiste cuál tienes.
5. **La banda** son las configuraciones del escalón elegido que pasan, más las que fallan solo una meta de TTFT, velocidad, lugares o ventana, por menos del margen (20 %).
6. **Así se calcula el TTFT p95:**

   > espera p95 de la tanda (con el prefill típico) + (prefill del prompt p95 − prefill típico) + red y búsqueda (RAG) + los tokens de razonamiento ÷ la velocidad

   Usar el prefill p95 para todas las llegadas daba 5.5 s contra los 3.7 s de la clínica: demasiado pesimista.
7. **Los 2.42 GB residentes del RAG** (embeddings y reranker) se restan de la memoria de cada GPU, también en los casos sin RAG. Es lo conservador; en la fase 2 conviene restarlos solo con RAG.
8. **Empate Mac contra workstation:** gana la workstation si la entrada es más de 5 veces la salida o si el TTFT de la Mac queda a menos del margen.
9. **Orden dentro del escalón:**
   - el 4U va por precio (tarjetas + chasis de la ficha SaaS);
   - la workstation, por número de tarjetas y luego precio;
   - Jetson y Mac, por memoria y luego ancho de banda.

   La recomendación es lo más barato que pasa.
10. **Precio de renta:** el de la ficha del caso (`renta_*_min`). Si la ficha no lo da, se usa el más barato de `gpus.json`. El piloto cuesta las 40 h de GPU rentada que dice la fábrica.

**Desviaciones contra las fichas**

- **Despacho:**
  - Elige 2 Server Edition, como la ficha, con un margen de 2.9 %. Por eso «si creces» propone la escala: 3 y 4 SE tampoco llegan al 20 %.
  - El respaldo de la ficha (3 o 4 L40S) no pasa el TTFT de 2 s.
  - El p95 viendo la fila es 2.38 s y 1.77 s, idéntico a la ficha. Al azar sale 4.24 s y 3.13 s, contra 4.2 y 3.1.
- **Clínica:**
  - Con 2 SE, el TTFT es 3.69 s, contra 3.7 s de la ficha.
  - Con una caída da 4.96 s contra 4.3 s. Es del lado seguro: la ficha simula tamaños al azar y aquí el p95 del prompt suma aparte. La prueba acepta hasta el margen.
- **Financiera:**
  - Lo más barato que pasa es 2 SE (3.15 h por noche, 6.30 h el día pico). La ficha eligió 4 L40S, que está en la banda.
  - Las horas quedan a menos de 5 % de la ficha: con 1 y 2 SE salen 4.7 % arriba, porque el RTFx del audio viene de la banda de la ficha.
  - El audio solo existe aquí, con la banda de RTFx de la financiera. La fase 5 lo abre.
- **Fábrica:** el modelo es una respuesta, así que el 27B y el 9B se prueban por separado. Cada uno trae a la banda lo de la ficha: 2 L40S y 2 L4.
- **Agentes:** usan la calculadora `agentes-costo` (llamadas, contexto inicial y lo que devuelve cada herramienta). Sin prefix caching, avisa que sobredimensiona. Falta un caso que lo pruebe contra una ficha.

**Para la fase 2**

- No hay textos visibles nuevos (ni es ni en): los ids de pasos, fallas y avisos (`caja_sola`, `solo_borde`, `ttft_con_una_caida`, `moe_optimista`…) necesitan sus etiquetas en `es.json` y `en.json`.
- El BUILD cambia (motor nuevo y `tablas.json`), así que el merge a main queda para la fase 2, junto con la página.
- La tanda corre en el hilo principal, entre 0.1 y 3 s por consulta según el caso; la fase 2 la pasa a un Web Worker.

## Fase 2: lo que quedó

Hecho el 2026-12-08: la página `/calculadora/` (y `/en/calculadora/`, «What Server Do I Need?»), con la memoria imprimible. Publicada el mismo día (main 7f58b1c, BUILD `d6fa7c5e4b8f` verificado en vivo en `/sw.js`, `/calculadora/` y `/en/calculadora/`, con el Worker calculando).

**Qué hay**

- **La página** (`paginaCalculadora()` en `tools/build.mjs`):
  - Tres pasos: «¿Tus datos pueden salir?», la tarea (visión, VLM y audio salen como «próximamente») y las preguntas. Cada pregunta trae su ayuda en lenguaje llano, con enlaces al glosario, y la línea «Típico: valor · fuente» (o el chip «supuesto» con su porqué).
  - El resultado: el escalón o «API / renta», la configuración, el requisito, las lecturas (TTFT p95, tokens por segundo, lugares y margen), el precio, «si creces», los avisos y los botones al simulador que toca.
  - Después vienen la banda, la escalera con el porqué de cada escalón, los costos lado a lado, «piloto primero» (qué medir, con su estación del Dojo, y cuánto cuesta) con el caso más parecido, y las cuentas paso a paso, agrupadas en carga, equipo, RAG y costo.
  - Al final, la memoria: tus respuestas con su fuente, la fecha de los datos, el BUILD, el día y el enlace permanente.
- **La vista** (`site/calculadora-vista.js`) es una sola: el build la usa para el resultado de los típicos (sin JS ya se ve el chat del despacho) y el navegador, para cada cambio.
- **En el navegador** (`site/calculadora.js`):
  - El motor corre en un Worker de módulo (`site/calculadora-worker.js`) con debounce de 350 ms. Si el Worker falla, corre en la página.
  - Mientras calcula, el estado dice «Calculando…». Tarda ≈ 1 a 2 s.
- **El enlace permanente** lleva solo lo que se aparta del típico (`?tarea=rag&personas=150`) y lo restaura al abrir.
- **Imprimir:** «Imprimir o guardar como PDF» pone `document.title` = «Memoria de cálculo · escalón · fecha», el nombre del PDF. `@media print` fuerza el tema claro, esconde el formulario y los botones, y pone `break-inside: avoid` en cada cuenta.
- **La portada** tiene una tarjeta antes de la galería. La ilustración nueva es `calculadora.svg`: la escalera de la Jetson al rack, con la hoja de la memoria.
- **Pruebas:**
  - `prueba.mjs` tiene 8 pruebas nuevas: las cuentas del despacho, de la Jetson, de tu compu y del lote; las 201 fórmulas solo con símbolos; el aviso del prompt solo en código; los típicos de documentos; y la vista en es y en con 16 escenarios, sin `undefined`, `NaN` ni marcadores.
  - `check.mjs --solo calc` revisa:
    - los anchos a 375, 768 y 1024;
    - en vivo, a 375 y 1440 oscuro: recalcula, la URL, documentos, «restaurar» e imprimir;
    - que el enlace restaura;
    - el inglés;
    - sin JS;
    - la tarjeta de la portada;
    - que el service worker guarda la página, el Worker, la vista, el motor y `tablas.json`.
  - **`npm run check` completo** (2026-12-08, con la máquina a carga ≈ 20 por otras sesiones): 342 bien y 3 mal, todas escenas 3D a 1440 de páginas que esta fase no toca (la torre, «Ármalo» del rack y del DGX). Corridas solas después (`--solo torre`, `rack`, `dgx`, `calc`), pasaron todas; la torre falló una vez más en otra vista (375) y pasó a la siguiente. Son de carga, no de la fase.

**Decisiones**

1. **Las fórmulas van solo en símbolos** (`t_pre = max(F_pre ÷ (F × η_c), t_mem)`, `S = min(b_mem, b_lat) × k`), con una línea que dice qué es cada letra en cada idioma. Así la misma cuenta sirve en las dos páginas, y la prueba de restos de español del inglés no las marca.
2. **Una sola vista para el build y el navegador.** El resultado sin JS es exactamente el que pinta el navegador con los típicos.
3. **Típicos que cambian con la tarea** (`sobre` en `calculadora.json`): resumir documentos toma el modelo (Qwen3.8 27B) y la meta de TTFT (8 s) de la ficha de la clínica («un resumen no es una conversación»), no los 2 s del chat del despacho.
   - Con los del despacho, ningún escalón pasaba, porque el prompt p95 de 30,000 tokens no se lee en 2 s.
   - Ahora sale una workstation con 1 Max-Q, y el caso de la clínica sigue en su 4U.
   - Al cambiar de tarea, una común que seguía en su típico pasa al nuevo; si la cambiaste, se queda.
4. **El aviso «un prompt pasa la meta»** sale cuando ni el 4U más rápido lee un solo prompt dentro de la meta. Dice cuánto tarda y qué probar: bajar la meta, acortar el prompt o partirlo entre dos GPUs.
5. **Los avisos del equipo elegido** se suman a los de la carga: «si se cae una copia, el TTFT pasa de tu meta» y «el calor frena el prefill».
6. **Los nombres de los casos** llevan artículo («el despacho»). «ficha de el despacho» se contrae a «ficha del despacho» al pintar la fuente. A media frase, el escalón va con minúscula («el siguiente es un servidor de ocho GPUs»).
7. **Los residentes del RAG** (nota 7 de la fase 1) ya se restaban solo con RAG en el código (`k.residentes_gb` solo se pone en la tarea `rag`). No hubo que cambiarlo.

**Revisado a mano**

- **El despacho (típicos):** sale el 4U con 2 SE, margen 11 %, TTFT p95 1.77 s y requisito «el cuarto». «Si creces» propone la escala.
- **«API / renta»** (`?salir=si`): sale la API, US$41 al mes contra US$3,628 de renta y US$3,046 del propio, con «si aun así lo quieres tener: un servidor 4U».
- **La Jetson** (`?lugar=borde&modelo=llama8&personas=3&entrada=800&salida=200`): sale la Orin NX 16GB. La Nano queda al límite. La espera p95 es 0, con el prefill al piloto.
- **La RTX 2060** (`?tu_compu=rtx-2060&modelo=llama8&personas=6`): el 8B no cabe con el programa en 6 GB, así que sale una workstation con 1 RTX 5090. La Mac empata y la desempata el prompt largo.
- **La vista de impresión:** se imprimió a PDF con Chrome headless en modo oscuro, y salió en claro con la memoria completa (7 páginas). También se revisó con las reglas de `@media print` aplicadas en pantalla, a 816 px y a 375 px.

**Lo que no se hizo (para fases siguientes)**

- **El tensor parallel dentro del 4U.** El sizing del 4U prueba réplicas, no TP. Por eso código con sus típicos (prompt de 8,000 tokens, meta 2 s) salta a la escala, con el aviso. Probar n = 2 dentro del 4U lo resolvería; queda para una fase de motor.
- **Visión, VLM y audio**: «próximamente» (fases 3 a 5).
- **Sin cuentas de los escalones que no se eligieron.** Solo se ve su porqué en la escalera; la memoria trae las cuentas del elegido.
- **Antes encontrado:** a 375 px el nombre del sitio en el encabezado («Arma tu servidor») se corta en todas las páginas, no solo en esta. No se tocó.

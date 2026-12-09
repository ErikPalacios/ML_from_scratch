# Plan: «¿Qué servidor necesito?», la calculadora de Arma tu servidor

Versión 2, del 2026-12-08. **Completo: las fases 1 a 8 (y la 7B) están publicadas** (la última, la revisión final, el mismo 2026-12-08). Reescrita con la revisión independiente del mismo día (la v1 prometía un configurador con guía de armado y no tenía ni la regla que elige el escalón ni datos medidos de visión). Vive dentro de `apps/arma-tu-servidor` (armaservidor.trueml.app), en `/calculadora/`, en español y en inglés («What Server Do I Need?»).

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
| 8 | **Revisión final de hechos y de textos** (es y en) | Como la fase 8A del simulador. **Hecha y publicada el 2026-12-08** (ver «Fase 8: lo que quedó»): **el plan está completo** |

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

## Fase 3: lo que quedó

Hecho el 2026-12-08: el tensor parallel dentro del 4U y la tarea de **visión en cámaras**, con su motor, sus datos revisados en la web y su ruta en la página (sin botón de simulador: el de visión es la fase 4). Publicada el mismo día (main a52bde1, BUILD `2caf91ddd1fe` verificado en vivo en `/sw.js`, `/calculadora/` y `/en/calculadora/`). En el navegador, el Worker calcula `?tarea=vision&lugar=borde&camaras=8` (la Orin Nano Super) y `?tarea=vision&camaras=40` (1 × T4), sin botones de simulador.

**Qué hay**

- **Tensor parallel en el 4U** (commit f73a14e):
  - `escCuatroU` ya no prueba solo réplicas. Con `cuatro_u.tp = [2, 4]`, prueba también una copia partida en 2 o 4 tarjetas, con la etiqueta «4×l40s TP2».
  - Los all-reduce por PCIe salen de la calculadora «Lo que se pasan las GPUs en tensor parallel» (`varias-gpus-comunicacion`, la misma de `motor/paralelo.mjs` y de la torre). El enlace se lee de `interconexion` en `gpus.json` («Gen4 x16» → 31.5 GB/s). El α de 10 µs es supuesto.
  - El prefill queda en `t_pre ÷ n + t_com`. La velocidad paga los all-reduce de cada token, y `b_lat` se recalcula con el paso más largo.
  - El ancho y las capas de cada modelo son hechos nuevos `tp_*`, con su config.json.
  - **Código con sus típicos** ya no salta a la escala: sale «4×l40s TP2». El prefill es 1.97 s = 3.27 ÷ 2 + 0.334 s de all-reduce, con un TTFT p95 de 1.97 s contra 2 s. El margen es chico, así que sale «si creces».
  - Un prompt de 40,000 tokens sigue sacando el aviso «un prompt pasa la meta», ahora con «ni partido en {n} × {gpu}».
- **Los datos de visión** (`content/calculadora/vision.json`, 56 hechos con fuente, fecha de consulta y nota):
  - **NVDEC:** los cuadros 1080p por segundo de un motor, por arquitectura (Turing, Ada, Blackwell, Thor), de la nota de aplicación del Video Codec SDK 13.1, más los motores de cada GPU. El límite de sesiones de las GeForce es de NVENC (12), no de NVDEC. Queda como hecho y se dice en la cuenta.
  - **DeepStream 7.1:** YOLOv8s INT8 en la L4 (1,123 cuadros/s sin tracker, 984 con NvDCF), y los flujos 1080p30 de cada equipo. DeepStream 8 ya no publica la tabla de flujos.
  - **Ultralytics YOLO26:** los ms con TensorRT en la T4 (n a x) y en cuatro Jetson (Orin Nano Super, Orin NX 16 GB, AGX Orin 64 GB y AGX Thor). `benchmarks.py` corre `val(batch=1)`, así que es batch 1.
  - **Bitrate:** H.264 1080p de la guía de FortiRecorder (a 10, 15 y 30 cuadros/s). Ningún fabricante publica H.265 ni 4K con sus cuadros por segundo, así que salen como proporciones:
    - la peor escena de Axis da H.265 ÷ H.264 = 0.817;
    - Meraki a 8 cuadros/s da 4K ÷ 1080p = 4.88.
  - **SAHI:** las teselas de 640 con traslape de 0.2, más el cuadro completo.
  - **MLPerf** (RetinaNet en la L4 y la AGX Orin) queda solo como cruce.
- **El motor de visión** (`motor/vision.mjs`, que llama `motor/dimensionar.mjs`):
  - **La carga:**
    - se reescala a 640 (la cámara no llega al modelo);
    - se decodifican **todos** los cuadros de la cámara, en cuadros 1080p (uno 4K pesa 4);
    - las inferencias son cámaras × cuadros analizados × teselas;
    - la red es cámaras × bitrate;
    - el disco es red × 86,400 × días ÷ 8 ÷ 10⁶.
  - **El equipo:** NVDEC = n × motores × lo de un motor. La inferencia sale de DeepStream donde NVIDIA dice el modelo (la L4, escalada a tu tamaño con los ms de la T4); si no, del **piso** de batch 1 (1000 ÷ ms). El tracker es la proporción de las dos columnas de DeepStream.
  - **La latencia:** decodificar + esperar el lote (un intervalo de cuadro) + inferir el lote.
  - **La escalera:**
    - la Jetson solo entra en el borde (de la más barata a la más cara);
    - el 4U lleva de 1 a 4 T4 o L4, con N+1 por capacidad;
    - la L40S y la RTX PRO salen «sin medición» (no hay YOLO publicado en ellas);
    - tu compu, la Mac y la workstation salen «sin medición de visión»;
    - la escala y los racks se descartan: en visión se reparte en varios 4U.
  - **La regla de selección es la misma:** decodificar, inferir y la latencia son metas de tiempo («al límite» a menos del margen), y abajo del 20 % de margen sale «si creces».
- **Las preguntas de visión** (`calculadora.json`), todas «supuesto» con su porqué: cámaras 16, 1080p, H.264, 30 cuadros de la cámara, 5 analizados, detectar, YOLO26s, 10 objetos, sin re-ID ni teselas, 500 ms, grabar 30 días, 1,000 Mbps de red. Las comunes del LLM (modelo, TTFT, velocidad…) llevan `no_en: ["vision"]` y la página las esconde.
- **La página:**
  - La tarea visión ya no es «próximamente» (quedan VLM y audio).
  - En vez de botones de simulador, una línea dice por qué no hay botón, y el aviso dice que afinar el detector cabe en una GPU de juego o se renta por horas.
  - Las cuentas de visión van en tres grupos: carga, equipo y «la red y la grabación».
  - Los costos son solo renta y propio (visión no se paga por token).
  - El piloto mide los cuadros sin perder, la latencia por cuadro y el mAP con tus fotos.
  - Si nada cabe, la página dice que se reparte en varios servidores.
- **El inglés:** todo en `en.json`, con las etiquetas de los 56 hechos.
- **Pruebas:**
  - `prueba.mjs` pasó de 361 a 373 bien. Las nuevas fijan:
    - las tablas contra lo publicado;
    - la Jetson más barata en el borde, con capacidad = 1000 ÷ ms;
    - la T4 y la L4 en el servidor;
    - la L40S y la RTX PRO «sin medición»;
    - la latencia, la red y el disco;
    - YOLO26m con tracker en la L4 (1,123 × 2.5 ÷ 4.7 × 984 ÷ 1,123);
    - las teselas (9 en 1080p, 33 en 4K);
    - 4K en H.265 con «los datos pueden salir»;
    - el caso que no cabe;
    - la vista en es y en (22 escenarios), sin botón de simulador.
  - `check.mjs --solo calc`, en vivo: elegir visión esconde las comunes del LLM, trae sus cuentas, va a la URL y no pinta botones de simulador. El service worker guarda `motor/vision.mjs`.
  - **`npm run check` completo** (2026-12-08): build limpio, 373 bien en `prueba.mjs`. En `check.mjs` falló 1, «Ármala» de la Jetson a 375 («sin escena», una escena 3D que esta fase no toca). Corrida sola (`--solo jetson`), pasó, y `--solo calc` también. Es de carga, como en la fase 2.
  - El build también pidió la fuente de `tp_qwen9` y `tp_qwen27`: se agregó su config.json en Hugging Face, revisado el 2026-12-08 (4,096 / 32 y 5,120 / 64). Además se quitaron los «16 GB» escritos a mano en las etiquetas, y los enlaces de glosario `re-id` y `sahi` (no están en el glosario de IA Privada).

**Decisiones**

1. **La capacidad de inferencia sale de DeepStream solo donde NVIDIA dice el modelo** (la L4: YOLOv8s INT8). En las Jetson, DeepStream dice «YOLOv8» sin tamaño: sirve de cruce, y decide el piso de batch 1 de Ultralytics. Es del lado seguro, porque con lotes rinde más.
2. **La T4 no está en la tabla de DeepStream 7.1:** usa el piso. La página de Ultralytics no dice el batch de la tabla de la T4; se toma como latencia de una imagen.
3. **Escalar YOLOv8s a otro tamaño de YOLO26** usa la proporción de sus ms en la T4. Es una estimación, y la cuenta lo dice («tu modelo» va al piloto).
4. **NVDEC a reloj máximo** es optimista: la cuenta lo dice. Thor contaba uno (un piso) hasta el 2026-12-09; desde entonces cuenta los 2 que la matriz de soporte da al módulo T5000, el del kit. Las Jetson sin H.264 publicado toman los flujos de DeepStream × 30 (otro piso).
5. **Segmentar usa las cuentas de detección** y lo avisa («sale optimista»). Clasificar y 720p se quitaron: no había medición.
6. **Visión no sigue «¿los datos pueden salir?»** hacia una API: no hay precio por token que comparar. Sale el aviso de la subida que pide mandar las cámaras a la nube.
7. **El servidor de visión usa el chasis del 4U** con sus precios. Uno 1U/2U con dos T4 sería más barato, pero no tiene ficha en la app.

**Revisado a mano**

- **8 cámaras en el borde** (`?lugar=borde&camaras=8`): sale la Jetson Orin Nano Super (US$399).
  - Decodifica justo 240 de 240 cuadros (los flujos de DeepStream, un piso), con margen 0 %, así que «si creces» propone la Orin NX.
  - Infiere 139/s a batch 1 contra 40.
  - La latencia es 262 ms contra 500 (4 de decodificar, 200 de esperar el lote y 57 de inferir).
  - La red pide 32 Mbps, y la grabación 10.4 TB en 30 días.
- **40 cámaras en un servidor** (`?camaras=40`): sale el 4U con 1 T4.
  - Decodifica 1,542 contra 1,200 e infiere 400/s (piso) contra 200, con margen 22 %.
  - La latencia es 301 ms.
  - La red pide 160 Mbps, y la grabación 51.8 TB.
  - La banda trae la L4, que con DeepStream infiere 1,123/s.
  - La renta es US$1,256 al mes contra US$2,214 del propio, y el piloto cuesta US$14.

**Lo que no se hizo**

- **La medición de la L40S y la RTX PRO en YOLO:** nadie la publica con método. Si NVIDIA o Ultralytics la sacan, entra como hecho y deja de decir «sin medición».
- **El re-ID:** no tiene medición. Va al piloto con un aviso.
- **Varios servidores de visión** (más de 4 GPUs): la página dice que se reparte, pero no cuenta cuántos 4U.
- **VLM y audio** siguen «próximamente».

## Fase 4: lo que quedó

Hecho el 2026-12-08: el simulador 15, **«Visión en tiempo real»** (`/simuladores/vision/`, «Real-Time Vision» en `/en/`), parte A, y su botón en la ruta de visión de `/calculadora/`. Publicada el mismo día (main 4a874f2, BUILD `e74ae99ee838` verificado en vivo en `/sw.js`). En vivo:

- `/calculadora/?tarea=vision&camaras=40` lleva el botón a `/simuladores/vision/?camaras=40&fps=5&…&equipo=t4`, que abre con 301 ms por cuadro, lo mismo que la calculadora, y sin errores en la consola.
- `/en/simuladores/vision/?camaras=12.4&fps=4` dice «12.4 cameras were rounded to 12, 4 frames per second were rounded to 5».

`npm run check` completo: build limpio y 382 bien en `prueba.mjs`. En `check.mjs` hubo 6 fallas, todas de esta fase y corregidas:

- un renglón de botones que se salía 29 px a 375 con todo abierto (ahora se parte en dos);
- la prueba de la fase 3 que pedía «sin botón de simulador» en visión (ahora pide el botón con los números).

Después pasaron `--solo vision`, `--solo calc`, `--solo base` y `--solo ingles`.

**Qué hay**

- **La escena** (`site/vision.js`, datos en `content/equipos/vision.json`):
  - la planta con una banda y sus cajas, la viga con hasta 16 cámaras y sus cables PoE;
  - el gabinete de pared con el switch PoE y la Orin Nano;
  - la subida por la charola hasta el cuarto de servidores, con el rack y el 4U abierto (de 1 a 4 tarjetas T4 o L4 y 8 discos).
  - En «Hazla trabajar», los cuadros corren:
    - de cada cámara al switch y del switch al equipo;
    - se apilan en la fila frente al equipo;
    - los que se pierden caen en rojo (junto al switch si es la red, junto al equipo si es decodificar o inferir).
  - Se encienden en verde, ámbar o rojo la subida (o el cable a la Jetson), el equipo y los discos.
  - Vistas: la planta, las cámaras, el borde, el cuarto y el servidor.
- **El motor** (`motor/camaras.mjs`) usa las mismas cuentas de `motor/vision.mjs` y los mismos 56 hechos de `content/calculadora/vision.json`. Agrega:
  - el **lote** como vueltas de cámaras (1, 2 o 4): la espera es vueltas × el intervalo de cuadro;
  - el tracker NvDCF (la proporción de DeepStream);
  - lo que se pierde en cada etapa;
  - los días que caben en el disco;
  - `caben()`: cuántas cámaras caben sin perder cuadros y con la latencia bajo la meta.
  - Las pruebas fijan que da lo mismo que la calculadora: 8 cámaras en la Orin Nano y 40 en una T4.
- **El panel** (`site/camaras.js`):
  - 7 escenarios (el inicial y las 6 fallas);
  - el equipo y sus tarjetas, las cámaras, los cuadros analizados, la resolución y el lote;
  - plegados: el códec, los cuadros de la cámara, el modelo y el tracker, y aparte la red, los días y el disco.
  - Las lecturas: decodificar, inferir, la latencia y los días de grabación.
  - Una barra que parte la latencia en decodificar, esperar el lote, inferir y el tracker, con la meta marcada.
  - Las 5 etapas, de la red al disco.
  - La consola, con lo que se analiza y lo que se pierde cada segundo, y las notas de dónde sale cada número (DeepStream o el piso de batch 1, el decodificador a reloj máximo o el piso de las Jetson).
  - 7 metas opcionales y la apuesta (la 4K multiplica el decodificador, la red y el disco, no la inferencia).
- **Las fallas:**

  | Falla | Equipo y cámaras | Qué pasa |
  |---|---|---|
  | El decodificador | Orin Nano, 16 cámaras | Pide 480 cuadros/s y da 240; la GPU trabaja al 29 % con lo que le llega |
  | El lote grande | L4, 16 cámaras, 4 vueltas | Espera 800 ms y da 858 ms por cuadro, contra 500 |
  | La cámara 4K | T4, 16 cámaras | Decodificar 1,920 contra 1,542; la inferencia sigue en 80/s; 313 Mbps; un mes son 101 TB |
  | La red de la planta | T4, 32 cámaras | 128 Mbps por una subida de 100 Mbps |
  | El disco se llena | T4, 16 cámaras, 16 TB | 20.7 TB al mes: caben 23 días |
  | 30 cuadros por segundo | T4, 40 cámaras | Inferir 1,200 contra 400/s |

- **Caben**, con 1080p30 en H.264 a 5 cuadros/s: Orin Nano 8, NX 13, AGX Orin 15, Thor 47, T4 51 y L4 120.
- **La precarga** desde la calculadora: `?camaras&fps`, más la resolución, el códec, los cuadros de la cámara, el modelo, la red, los días, el tracker y el equipo (con sus tarjetas, si es T4 o L4).
  - Lo continuo se redondea a las opciones del simulador, y el panel lo dice: «12.4 cámaras se redondearon a 12, 4 cuadros por segundo se redondearon a 5».
  - En la calculadora, la ruta de visión ya no dice «sin simulador»: lleva un botón a este simulador con tus números (`urlVision` en `site/calculadora-vista.js`).
- **Hechos nuevos** (14, revisados en la web el 2026-12-08):
  - PoE 802.3af y 802.3at;
  - Fast Ethernet, Gigabit Ethernet y 10 GbE;
  - `nvstreammux` de DeepStream: el lote es el número de fuentes, y el timeout está en µs (empuja el lote incompleto; la guía recomienda 1 ÷ los cuadros por segundo);
  - DeepStream 7.1 en H.264: T4 31 flujos con la GPU al 61 %; L4 68 con la GPU al 76 %;
  - la T4 (70 W) y la L4 (72 W): de bajo perfil y una ranura.
- **El inglés** está completo: `simuladores.vision`, los hechos con palabras y el término `batch` del glosario en `en-datos.json`.
- **La tarjeta de la galería**, con su ilustración: la banda, la viga con cuatro cámaras y el gabinete.

**Decisiones**

1. **El lote son vueltas de cámaras.** DeepStream junta un cuadro de cada cámara: el lote mínimo son las cámaras que le tocan a cada GPU. Las vueltas (1, 2 o 4) solo suben la espera. No cambian la capacidad, que sigue siendo la de la calculadora (DeepStream o el piso de batch 1). Así, «el lote grande sube la latencia» sale sin inventar una curva de throughput contra el tamaño del lote.
2. **La GPU «al x %» es lo que hace con lo que le llega.** Si el decodificador tira cuadros, a la GPU le llegan menos. Por eso, en la falla del decodificador, la GPU dice 29 % y no 58 %.
3. **Sin espera de fila cerca del tope.** La latencia no suma la cola que se forma cuando una etapa va casi llena. Pasado el tope, los cuadros se pierden. Va en «Lo que es aproximado».
4. **El NVDEC va a reloj máximo**, como en la calculadora. Los 31 flujos de la T4 en DeepStream 7.1, con la GPU al 61 %, quedan como cruce en el texto.
5. **La tabla de energía** cuenta solo el PoE de las cámaras y la Jetson. El servidor ya está en «El servidor de rack».
6. **El disco del escenario de falla es de 16 TB**, para que la meta «un mes de video sin agregar discos» se pueda cumplir. Con H.265 o a 15 cuadros por segundo en la cámara, el mes cabe.
7. **El simulador se llama `vision`** (num 15) y va al final de la galería, que se ordena por número.

**Revisado a mano**

- Las capturas a 375 px, a 1440 en oscuro y sin WebGL.
- La precarga a 375.
- `check.mjs --solo vision`:
  - los 7 escenarios, en las lecturas y en la escena;
  - las 7 metas;
  - al recorrer, los cuadros se apagan;
  - menos de 250 llamadas de dibujo (56 en escritorio);
  - sin JS: la tabla de los 7 escenarios, las etapas, lo explicado desde cero y los retos.
- `prueba.mjs` pasó de 373 a 382 bien.

**Lo que queda para la parte B**

- **«Ármala»:** montar las cámaras, el switch y la Jetson o las tarjetas paso a paso, como en los otros simuladores (hoy `sin_armado`).
- **Las teselas (SAHI) y el re-ID** en el simulador. La calculadora ya cuenta las teselas; el re-ID no tiene medición.
- **La fila cerca del tope** (una cola M/D/1 o medida con el piloto).
- **El presupuesto PoE del switch**: cuántos watts da en total contra las cámaras.
- **Un NVR aparte** para la grabación, y más de 16 cámaras visibles en la escena (hoy se dibujan hasta 16 y las demás se cuentan).
- **Varios 4U** cuando no caben en 4 tarjetas.

## Fase 5: lo que quedó

Hecho el 2026-12-08: las tres tareas que decían «próximamente» ya calculan en `/calculadora/` y en `/en/calculadora/`. Son **preguntarle a una imagen o a un PDF escaneado** (VLM), **transcribir audio por lote** y **afinar un modelo (LoRA o QLoRA)**. Además, cualquier tarea puede llevar **extras residentes** (embeddings y reranker, Whisper, un detector). Ninguna tarea queda como «próximamente».

**Qué hay**

- **Los datos** (`content/calculadora/vlm-audio-afinar.json`): 27 hechos nuevos, cada uno con fuente y fecha (revisados en la web el 2026-12-08), más los de las fichas de la financiera y la clínica, que se leen de ahí y no se copian.
  - VLM: el `preprocessor_config` de Qwen3.5 9B y Qwen3.8 27B (parche 16, fusión 2, `shortest_edge` 65,536 y `longest_edge` 16,777,216 píxeles), el `smart_resize` de transformers, el encoder de visión de cada uno (27 capas, ancho 1,152, MLP 4,304, atención completa) y su contexto (262,144). De Gemma 4 31B: el `processor_config` (tope de 280 tokens, parche 16, pooling 3, lados múltiplos de 48), sus parámetros (31,273,088,876), las 10 capas de atención completa y las 50 de ventana deslizante (1,024 tokens). También el tamaño carta.
  - Audio: faster-whisper small en int8 en CPU (780 s de audio en 102 s, 51 s con lotes de 8). De las fichas salen los 200× de large-v3-turbo en una A100, la diarización (31 s por hora en una H100), los ≈ 6 GB de Whisper y US$0.006 por minuto.
  - Afinar: NF4 + doble cuantización (4.127 bits por peso, el artículo de QLoRA), la capa de salida en 16 bits (bitsandbytes), los 16 bytes por parámetro de Adam (ZeRO), las activaciones de Korthikanti et al. (34 · s · b · h por capa), las matrices de LoRA y la forma (config.json) de los 5 modelos densos.
- **Los motores**:
  - `motor/vlm.mjs`: los tokens de una imagen con las dos familias, y los FLOPs del ViT.
  - `motor/audio.mjs`: la banda de RTFx, la noche, N+1 y la salida en CPU.
  - `motor/afinar.mjs`: memoria, horas y la escalera.
  - `motor/dimensionar.mjs` los llama y aplica la misma regla de selección.
- **Las preguntas** (`calculadora.json`), cada una con su típico y su fuente o «supuesto». Las de VLM toman el modelo y la meta de 8 s de la clínica. Las de audio toman 800 h, la ventana de 6.8 h, el pico × 2 y la grabación de la financiera.
- **La página**:
  - lecturas nuevas: las horas de la corrida, la memoria por GPU y los tokens por imagen;
  - la cabecera «Renta unas horas» (`principal: 'renta'`);
  - la tabla de costos de afinar (una corrida rentada contra comprar);
  - la de audio (la API por minuto, la renta solo de noche y el propio);
  - el piloto de cada tarea, sin enlaces al Dojo donde no hay estación;
  - la financiera como caso y como primer botón en audio, y la clínica como caso en VLM;
  - 3 párrafos nuevos en «Lo que necesitas saber»;
  - «Lo que todavía no calcula» ahora dice por qué quedan fuera la voz en tiempo real y entrenar desde cero.
- **Inglés** completo, con 4 términos nuevos en el glosario en inglés: LoRA, embeddings, reranker y VLM.

**Revisado a mano** (la página en es y en, renglón por renglón):

- **Un PDF escaneado de 50 hojas** (Qwen3.8 27B, 150 dpi, 200 preguntas al día):
  - una hoja son (1,664 ÷ 32) × (1,280 ÷ 32) = 2,080 tokens, y el prompt de 104,300;
  - el encoder pide 773 TFLOP por pregunta.
  - Con la meta de 8 s de la clínica solo pasa 8 × B200, y lo avisa: con 2 RTX PRO 6000 Server en TP2 la primera palabra tarda ≈ 12 s.
  - Con 60 s de meta basta una RTX PRO 6000 Max-Q (TTFT p95 44 s, ρ = 0.30, b_lat = 2).
  - Con Gemma 4 son 266 tokens por hoja (tope de 280), 13,600 de prompt y 2.7 s en la Max-Q.
- **La noche de la financiera** (800 h, pico × 2, ventana de 6.8 h, N+1, cuarto):
  - 3 × L40S: 6.29 h el día pico y 4.72 h con una GPU caída;
  - RTFx de 84.7 a 232× (la ficha dice 85–232×; la RTX PRO 6000 Server da 157–321×);
  - en la banda: 2 × RTX PRO, 4 × L40S y más;
  - API US$8,640 al mes, rentar solo de noche US$1,224 y el propio US$2,869.
- **Una QLoRA de Llama 3.1 8B** (5 M tokens × 3 épocas, r = 16, seq 2,048, checkpointing):
  - 41,943,040 parámetros entrenables;
  - 5.70 GB de pesos + 0.67 de Adam + 1.87 de activaciones + 2 del programa = 10.2 GB;
  - 0.72 × 10¹⁸ FLOP: 3.2 h en una RTX 5090 con MFU de 0.3;
  - rentada, una L40S por 1.85 h: US$1.46.
  - Con los datos que no salen, sale la workstation y el aviso «si pudieran salir, la corrida costaría poco». Una LoRA de 70B en 16 bits pide 4 GPUs rentadas: «Renta unas horas».

**Decisiones** (tomadas sin preguntar)

- **El RTFx es una banda**: la A100 se escala por ancho de banda (lo bajo) y por FP16 (lo alto), como la ficha de la financiera. Se dimensiona con lo bajo. La diarización se escala igual, desde la H100.
- **Audio en tu compu = el CPU** con faster-whisper small (la salida honesta para un volumen chico). La Jetson y la Mac quedan «sin medición publicada de Whisper». La escala y los racks: «varios servidores chicos antes que un HGX».
- **Con diarización, 800 h no caben** ni en 4 RTX PRO 6000 Server (9.3 h contra 6.8). La página lo dice y propone repartir el lote o diarizar solo lo que hace falta. La financiera no diariza: graba en estéreo.
- **VLM: el prefill de las imágenes se cobra con las llegadas de verdad** (ρ = λ × t_pre ÷ k), no repartido entre los tokens de salida. Con prompts de 100,000 tokens y pocas preguntas, el reparto dejaba en cero una tarjeta ocupada al 30 %. La cuenta `vlm_blat` lo muestra; el chat de texto sigue igual.
- **La ventana deslizante de Gemma 4** se mete en la herramienta de sizing como bytes por valor equivalentes (`bkvVentana`): las capas de ventana guardan a lo más 1,024 tokens.
- **Afinar**:
  - 4 (+2 con checkpointing) × A × D FLOP: Kaplan sin los gradientes de los pesos congelados;
  - la MFU (0.3) es un supuesto que el piloto mide;
  - el piloto es la corrida misma, rentada;
  - la «API» no aplica;
  - los modelos sin forma publicada aquí (el MoE y el 405B) dicen «sin datos»;
  - la fila de racks queda «entrenar desde cero».
  - Qwen3.5 y Qwen3.8 tienen capas lineales; la cuenta de LoRA las trata como de atención y lo avisa.
- **Los extras** se suman siempre a la memoria residente. Si corren a otra hora que la tarea principal, el aviso dice cuánto se recupera al descargarlos. El detector (1 GB) es un supuesto.
- **Los números en los textos** van en las cuentas, no escritos a mano (la regla del build). Por eso el saber de RTFx dice «menos de un minuto» y no «36 s».

**Lo que queda para después**

- La velocidad de un VLM medida (no hay una medición publicada de Qwen3.8 27B con imágenes en estas GPUs): hoy sale del sizing más el encoder.
- Whisper en la Jetson y en la Mac (hay mediciones sueltas, ninguna comparable).
- Afinar en la Mac (MLX) y en la Jetson.
- Una cola para el lote de audio cuando la noche no alcanza (partir entre servidores).

## Fase 6: lo que quedó

Publicada el 2026-12-08 (main `c2b2890`, BUILD `f791155e45c4` verificado en vivo: el despacho en español y la workstation en inglés, desde la URL de la calculadora). **La precarga de tus números** en los cuatro simuladores con motor continuo, en español y en inglés. En `/calculadora/` (y `/en/calculadora/`), el botón al simulador del escalón que salió lleva tus números en la URL; el simulador abre con ellos, redondea a su opción más cercana lo que no tiene y lo dice en una caja «Vienes de la calculadora», con un botón «Volver a la calculadora con tus respuestas» (tu enlace permanente, en `calc=`).

**Qué hay**

- **Confirmado en el código** qué toma cada simulador:
  - **«Córrele un modelo» de la Jetson** (`site/correr.js`, `motor/jetson.mjs`): la Jetson, el modelo, el formato, el escritorio y el contexto (con botones: 1,024 a 32,768).
  - **«Tu compu» y «La memoria unificada»** (`site/caja.js`, `motor/caja.mjs`): el equipo, el modelo, el formato, Linux o Windows, el contexto y el prompt (con botones: 512 o 6,000). Las capas van todas a la GPU y la fuente es la que pide la tarjeta, como hace la calculadora.
  - **El taller de «La workstation»** (`site/taller.js`, `motor/workstation.mjs`): la tarjeta, cuántas, réplicas o tensor parallel, el modelo (solo Qwen3 32B y Llama 3.3 70B), las conversaciones a la vez (1 u 8) y el circuito. El prompt es un número sin botones (`D.prompt`) y el motor lo toma tal cual.
  - **«Sírvelo» del despacho** (`site/servir.js`, `motor/servidor.mjs`): las 5 opciones de la ficha (1, 3 o 4 L40S; 1 o 2 RTX PRO 6000 Server, en réplicas). La llegada (λ) es continua en el motor; el p95 sale de la tanda (`motor/tanda.mjs`), que el build corría solo con la llegada del despacho.
- **`motor/precarga.mjs`** (sin DOM): `precargaJetson`, `precargaCaja`, `precargaTaller` y `precargaServir` devuelven `{ est, dx, items }`:
  - `est`, lo que cambia del estado, como si se eligiera con los botones (se guarda, igual que una elección);
  - `dx`, los números fijos sin botón: el prompt del taller, la hora pico y las metas del despacho, el umbral de TTFT de la caja. Valen solo en esa visita;
  - `items`, lo que la caja dice. Los que terminan en `_r` se redondearon: «de → a».
  - Más `cercano` (en empate, la opción más grande), `cabeEn` (el contexto más chico donde cabe la conversación), `opcionServir` y `p95Servir`. `p95Servir` es la misma tanda y la misma semilla del build, con la llegada que haya.
- **`site/precarga.js`**: la caja. Toma el nombre de cada opción del botón del panel, escapa todo lo que llega en la URL y arma la vuelta (solo la consulta de `calc`, sobre `/calculadora/` del idioma de la página). El build deja el lugar (`[data-precarga]`) arriba de cada panel y pone los textos (`sitio.precarga`) y la página de la calculadora en `D.precarga`, solo en estos simuladores y en «Visión en tiempo real», que ahora usa la misma caja y también lleva la vuelta.
- **En la calculadora** (`urlPrecarga` en `site/calculadora-vista.js`):
  - Solo las tareas de texto (chat, RAG, documentos, agentes y código). VLM, audio y LoRA corren otra cosa.
  - Solo va al simulador del escalón que salió. «La torre», el caso más parecido, «El cuarto» y «Enchúfalo» reciben el enlace de siempre.
  - Lleva los nombres de opción de cada simulador:
    - el modelo de la Jetson y de la caja sale de `T.modelos[…].jetson` y `.caja`;
    - en el taller, el modelo más cercano por parámetros (`sizing.P`), con `de_modelo` si el tuyo era otro;
    - en el despacho, la GPU, cuántas, el tensor parallel (`n`) y su nombre (`de`), la hora pico (`demanda`, de `mejor.lam`), las personas y las metas.
- **Los textos fijos del simulador**, caso por caso:
  - **«Sírvelo»:** la tabla del p95 se **recalcula** en el navegador con tu hora pico. Se llena una celda a la vez, ≈ 25 ms cada una, para no trabar la página, con la nota «ya está calculada con tu hora pico».
    - La tabla de la memoria colorea la capacidad de cada opción contra tu demanda.
    - Las lecturas, la frase y la bitácora ya leían `D.lam`, `D.demanda_h`, `D.ttft_meta` y `D.vel_meta` en vivo.
    - Lo demás que está escrito (las 750 preguntas por hora, «533 contra 750») queda **marcado** como «el escenario del despacho, con su propia hora pico (750 preguntas por hora)».
    - El modelo y el largo de la pregunta no cambian: el motor corre Qwen3 32B con 6,000 + 500. Si los tuyos son otros, la caja lo dice.
  - **La Jetson, la caja y el taller:** sus lecturas ya salían del motor en vivo. Los textos de abajo (las tablas «qué corre en cada…», los ejemplos con el prompt de 6,000) quedan **marcados** con una línea en la caja: «lo que está escrito más abajo cuenta el escenario de siempre de este simulador».
- **El inglés**: `sitio.precarga` en `es.json` y `en.json`, con las mismas llaves y los mismos marcadores.
- **Pruebas**:
  - `prueba.mjs` pasó de 391 a 403 bien (12 nuevas). Revisan:
    - el redondeo;
    - que sin parámetros no cambia nada;
    - el viaje completo calculadora → URL → simulador en los cinco (con la Mac aparte): el mismo equipo, el contexto de la calculadora y lo redondeado dicho;
    - los casos raros del despacho: 2 L40S → A, en empate la más grande; 4 L40S en TP2 → B en réplicas, dicho; una L4 → la L40S; 513.75 → 514 preguntas por hora;
    - que `p95Servir` da exactamente la tabla del build con la llegada del despacho y, con la de la calculadora, 1.77 s viendo la fila en 2 SE, lo mismo que la calculadora;
    - que LoRA, audio y los simuladores que no son del escalón no reciben precarga.
  - `npm run check` completo pasa (la Jetson también, en la corrida completa). La única falla fue la del despacho sin JS: su regla no esperaba el `data-p95` nuevo en las celdas. Se ajustó y ahora cuenta las 15 celdas con su marca.
  - `check.mjs --solo precarga`, en vivo:
    - los cinco a 375 en español y a 1440 oscuro en inglés: el estado, lo que dice la caja, la vuelta exacta, que nada de la URL se vuelve HTML, sin salirse de ancho y, en el despacho, que la tabla se llena y la hora pico es la tuya;
    - sin parámetros, la caja no sale en ninguno.

**Decisiones** (tomadas sin preguntar)

1. **Redondear solo donde hay botones.** El contexto, el prompt de la caja, las conversaciones del taller y la opción del despacho van a la opción más cercana. Lo que el simulador no tiene como opción es un número que el motor toma tal cual, sin redondeo: el prompt del taller y la hora pico y las metas del despacho. La «137 personas → 150» del plan no aplica: el despacho no tiene botones de personas, y tu hora pico entra exacta (redondeada a preguntas enteras).
2. **El contexto va al más chico donde cabe tu conversación** (prompt + respuesta), no al más cercano: uno más chico rechazaría el prompt. Es la misma regla de la calculadora, así que el simulador abre con el contexto que ella usó.
3. **Lo continuo de la URL no se guarda**; lo que tiene botón, sí (como al elegirlo). Al volver sin parámetros, el despacho vuelve a sus 750 preguntas por hora.
4. **El despacho no cambia de modelo ni de largo de pregunta.** Sus 5 opciones, su memoria y sus lugares rápidos salen del sizing de Qwen3 32B con 6,000 + 500 tokens. Recalcularlos en el navegador pediría la herramienta de sizing completa. La hora pico sí entra, porque la tanda y el motor la toman tal cual. Lo distinto se dice en la caja.
5. **El tensor parallel de la calculadora va en réplicas** en el despacho (sus opciones son réplicas). La workstation sí lo toma: tiene TP.
6. **El modelo del taller**, si el tuyo no está: el más cercano por parámetros (8B, 9B, 27B y el MoE → Qwen3 32B; 405B → Llama 3.3 70B). Lo elige la calculadora, que tiene los parámetros, y el simulador lo dice con tu nombre.
7. **Sin escritorio en la Jetson y Linux en tu compu**, como las cuentas de la calculadora. La caja lo dice.

**Revisado a mano** (en el navegador del panel, servido desde `dist/`, en español y en inglés, a 375 y en escritorio)

- **La Jetson** (`?lugar=borde&modelo=llama8&personas=3&entrada=800&salida=200`): sale la Orin NX. El simulador abre con la NX, Llama 3.1 8B en INT4 y sin escritorio. Dice «tu conversación de 1,000 tokens va en el contexto de 1,024» y escribe a 23 tokens/s (la calculadora: 22.8).
- **Tu compu** (`?tu_compu=rtx-4090&modelo=llama8&personas=2&entrada=1000`): la RTX 4090 con Linux escribe a 131 tokens/s (la calculadora: 130.6). Dice «1,500 tokens van en el contexto de 4,096» y «tu prompt de 1,000 tokens se redondeó a 512».
- **La memoria unificada** (`?modelo=qwen32&personas=2&entrada=1000`): la M5 Ultra a 31 tokens/s (la calculadora: 30.9), en el contexto de 8,192.
- **La workstation** (`?personas=137`): 2 Max-Q en réplicas con Qwen3 32B a 60 tokens/s (la calculadora: 59.8). Dice «3.8 conversaciones a la vez se redondearon a 1». En inglés (`?personas=300&modelo=llama8`): «your model, Llama 3.1 8B, is not in this simulator: it runs Qwen3 32B, the closest one».
- **El despacho** (`?personas=300`): la calculadora saca 4 L40S en TP2. El simulador abre en B (4 L40S en réplicas, dicho) con 1,125 preguntas por hora: p95 4.37 s al azar, aguanta 1,067 por hora contra 1,125, y la tabla del p95 queda recalculada. Con texto malicioso en `de`, `de_modelo` y `calc`, la caja lo muestra como texto y la vuelta queda codificada.

**Lo que queda**

- **El prefill de la workstation no cuadra con la calculadora**: 1.78 s en el taller contra 1.95 s en la calculadora (2 Max-Q, 6,000 tokens). El taller usa `paralelo.mjs` con la F estimada de la Max-Q (442 TFLOPS); la calculadora, la herramienta de sizing. La velocidad sí cuadra. Es de la fase 8 (revisión de hechos).
- **El despacho con tu modelo y tu largo de pregunta**: pediría hornear el sizing de cada modelo por opción o correr la herramienta en el navegador.
- **La caja de la precarga es larga a 375 px** en el despacho (seis renglones). Se lee bien, pero empuja el panel hacia abajo.


## Fase 7: lo que quedó

Publicada el 2026-12-08 (main `9b02f25`: la fase en `ae13029` más un arreglo; BUILD `6d8f3a57f746` verificado en vivo, `/calculadora/guia/?personas=300` en español y en inglés). **La guía**: una página `/calculadora/guia/` (y `/en/calculadora/guia/`) que lee la misma consulta que el enlace permanente de la calculadora y trae, para el escalón que salió, tres cosas: **las partes de referencia** con su precio y su fecha, **un índice de lo verificado** (las páginas de armado de la app, las estaciones del Dojo y la documentación del fabricante «vigente al» su fecha) y **las pruebas de aceptación con tus números**, cada una con su umbral, cómo medirla, lo que espera la calculadora y un renglón para anotar lo medido. No es un manual de BIOS, drivers ni vLLM: una sección plegada dice por qué.

**Qué hay**

- **`content/calculadora/guia.json`**: lo que es solo de la guía.
  - `armado` por escalón: `{ id, sim, ancla }`, con anclas `#ar-t` («Ármala» sin JavaScript) o `#lista-completa`.
  - `dojo`: 11 estaciones (`dojo.trueml.app/ia-privada/…`, `/rag/golden/`, `/c01/…`) y `dojo_por` (cuáles van con cada tarea; el audio no tiene estación).
  - `docs`: 20 documentos del fabricante, cada uno con `consultado: 2026-12-08`.
  - `integradores`: los 4 servidores armados de `equipos.json` que se muestran como alternativa, y de cuál sale el chasis.
  - `prueba`: el plan de la prueba de carga **sacado de la ficha del despacho** (`plan_prueba_carga`, vía `tras`): 1,000 peticiones, 3 repeticiones, 20 de calentamiento, ± 30 % en el prompt. Más los supuestos marcados: el percentil 95, 60 min de cámaras, 1 h de audio, 7 días de API y la jornada de 8 h.
- **`datosGuia()` en `tools/datos.mjs`** hornea `T.guia` en `tablas.json`:
  - los precios de la Jetson (sus hechos), los integradores (de `equipos.json`, sin editarlo);
  - los circuitos A/B (220 V, 20 A, la fuente de 1,980 W, la regla del 80 %, de `DE.instalaciones`);
  - el UPS de «El cuarto» (su tabla y el apagado a los 3 min) y las 6 fuentes del DGX (de la fila de racks);
  - y la calculadora `pruebas-carga-p95` de IA Privada (`T.calc.p95`).
- **`motor/guia.mjs`** (puro, corre en el navegador):
  - `deConsulta(T, search)` lee la URL con el tipo de cada pregunta (número, sí/no u opción que existe) y dice cuáles cambiaste;
  - `guia(T, x)` → `{ partes, indice, pruebas, revisado }`.
  - **Las partes** por escalón: la Jetson; tu compu (ya la tienes); la caja; la tarjeta + el resto de la torre; las tarjetas + el chasis 4U + el servidor del integrador como alternativa; las GPUs y el nodo de la escala; los nodos y el resto de la fila. En visión, más las cámaras y el disco (sin precio). El total no suma la alternativa.
  - **Las pruebas** (29 posibles, cada escalón y tarea toma las suyas):
    - texto: el TTFT p95 a tu hora pico (con cuántas peticiones y cuánto dura, de `pruebas-carga-p95`: con 1,000, el p95 a ± 1.35 puntos), o en una jornada si la tasa es baja, o cuántas jornadas juntar si ni así llegan las 72 que pide el percentil; los tokens por segundo con N a la vez (TPOT p95 del `criterio_velocidad`); tumbar una copia (con N+1, sus números; sin N+1, solo que siga contestando); la ventana de la noche en lote; el prefill en la Jetson; los tokens por imagen en VLM; el examen de calidad;
    - visión: todas las cámaras sin perder cuadros (decodificar e inferir, contra lo que da el equipo), la latencia por cuadro, la red y el disco;
    - audio: el RTFx con tus grabaciones, la noche del día pico, con una GPU caída y el WER (con diarización, el DER);
    - LoRA: la memoria, las horas y, rentada, la corrida;
    - «API / renta»: el TTFT contra el endpoint, el examen con su modelo y la factura de una semana contra la cuenta;
    - la luz: el circuito A y el UPS en el 4U, la torre en su contacto (pared o circuito dedicado, 3 h de carga continua) y el circuito A del DGX (la tabla de NVIDIA).
- **`site/guia-vista.js`** (sin DOM, la usan el build y el navegador) y **`site/guia.js`** (lee la URL, corre el motor en el Worker de la calculadora o en la página y pinta). Cada umbral lleva la fuente de su respuesta («tuyo», «supuesto», «ficha»), cada «espera» la de su cuenta, y cada «Con:» el documento «vigente al» o la estación del Dojo.
- **En la calculadora**, una sección «La guía de este resultado» con el botón a la guía con la misma consulta.
- **Se imprime** como la memoria: el mismo botón y `@media print` (sin la barra, la vuelta ni el botón de la calculadora; cada prueba entera, `break-inside: avoid`), `document.title` = «Guía de armado y pruebas · <escalón> · <fecha>», y el pie con la fecha de los datos, la fecha de la guía, el BUILD y el enlace permanente.
- **A 375 px** la tabla de partes se apila: cada pieza es un bloque con «Cuántas · Precio · Total».
- **Sin conexión**: el service worker guarda `/calculadora/guia/` (y en inglés), `guia.js`, `guia-vista.js` y `motor/guia.mjs`; abre con cualquier consulta (`ignoreSearch`).
- **El inglés**: `calculadora.guia` y `calculadora.r.guia_*` en `es.json` y `en.json`, con las mismas llaves y marcadores.
- **El build revisa los enlaces internos**: cada `{ sim, ancla }` del índice existe en su página (`id="ar-t"` o `id="lista-completa"`), en los dos idiomas; cada prueba, documento, estación y página tiene su texto.
- **Pruebas**:
  - `prueba.mjs` pasó de 403 a 419 bien (16 nuevas): la consulta (tipos, lo que se ignora); el plan de la prueba de carga sale de la ficha; las partes del 4U (el total sin la alternativa, cada precio con enlace y fecha); el TTFT p95 (± 1.35 puntos, 72 como mínimo, lo que espera la calculadora); el circuito A y el UPS con `autonomiaMin`; el índice; 300 personas (4 L40S: 1,994 W no caben en una fuente de 1,980 W, la prueba dice que no pasa); visión con las métricas del motor; la Jetson; la memoria unificada a 2 personas (60 peticiones en una jornada → 2 jornadas); la API; audio, LoRA, VLM y el lote; la escala; y la vista en es y en con 17 escenarios, sin `undefined`, `NaN` ni marcadores, cada prueba con su umbral y su cómo.
  - `check.mjs --solo guia`: con `?personas=300` a 375 (el circuito A dice que no pasa), visión a 1440 oscuro, audio y API en inglés: las pruebas que tocan, la vuelta exacta a la calculadora, sin marcadores, el pie con BUILD, el título de la impresión y sin salirse de ancho. Sin JS, la guía de los típicos completa y **cada enlace interno lleva a un archivo de `dist/` con su ancla**; la calculadora enlaza la guía. Y la guía entra en `PAGES`, así que también pasa por el ancho en 375/768/1024 en claro y oscuro, el service worker y el inglés.
  - `npm run check` completo: todo pasa menos «Ármala» de la Jetson a 1440 oscuro («sin escena», la escena 3D no llega a tiempo). **No es de esta fase**: el mismo check falla igual (y también a 375) en el commit de la fase 6, ya publicado, corrido en un worktree aparte. La máquina tenía carga ≈ 20 por otras sesiones; el DGX, que también falló una vez, pasó completo al repetirlo.
- **Los enlaces de afuera, con curl** (2026-12-08): los 39 (20 documentos, 11 estaciones del Dojo y 8 páginas de precio) contestan 200.

**Decisiones** (tomadas sin preguntar)

1. **Una página aparte con la misma consulta**, no otra sección de la calculadora: la calculadora ya es larga, y la guía se imprime sola (es lo que se lleva al proveedor o al piloto). La calculadora la enlaza con su resultado.
2. **Las partes son las piezas con precio, no la lista completa**: la lista de cada simulador (piezas, cables, fuentes) se enlaza en `#lista-completa`. Repetirla aquí la dejaría vieja en dos lugares.
3. **El servidor del integrador va como alternativa**, en gris y fuera del total: es «o esto armado», no «y esto».
4. **La Max-Q se cotiza con el precio de la versión de mayor potencia** de la misma tarjeta, marcado como supuesto (no hay precio propio con fuente).
5. **Las cámaras y el disco de visión van sin precio**: la app no tiene uno con fuente, y la fila lo dice.
6. **A tasas bajas, la prueba de carga dura una jornada** (8 h, supuesto). Si ni así se juntan las 72 peticiones que pide un p95 estable, la guía dice cuántas jornadas juntar, en vez de inventar una prueba de 3 días seguidos.
7. **El circuito A del 4U se revisa contra una sola fuente a 220 V** (1,980 W) y contra el 80 % del breaker de 20 A, con los datos de «Enchúfalo». Con 4 L40S a fondo (1,994 W) **no pasa**, y la guía lo dice con lo que se puede hacer (`nvidia-smi -pl`, fuentes más grandes). No se maquilla.
8. **El UPS es el de «El cuarto»** (su tabla de autonomía), y el apagado ordenado a los 3 min con NUT. Si la carga no cabe en el UPS, el umbral cambia a «hace falta un UPS más grande».
9. **El circuito A del DGX sigue la tabla de NVIDIA** (800 W por GPU con 2 o 3 cables fuera, se apaga con 4): no se calcula, se prueba.
10. **«Tumbar una copia» sale también sin N+1**, como prueba informativa (que siga contestando, más lento), porque es lo que pasará.
11. **El Dojo está en español**: el texto en inglés lo dice. El audio no tiene estación del Dojo.
12. **«Vigente al» es la fecha del curl**, no la versión: cada documento enlaza a «latest» o al manual vigente, y la guía pide revisar la versión si se abre mucho después.

**El service worker de antes** (lo encontré en vivo): quien ya había visitado la app trae en caché la `calculadora-vista.js` de la fase 6, y el service worker sirve los JS de la caché antes que de la red. `guia.js` es nuevo (sale de la red) pero importaba `prefijo()`, que la vieja no tiene: el módulo no cargaba hasta recargar (se veía la guía de los típicos, sin tus números). El arreglo (`9b02f25`): `guia-vista.js` importa la calculadora como espacio de nombres y llama `prefijo()` solo si existe. Es un riesgo de todo módulo nuevo que use una exportación nueva de un archivo viejo: vale para la fase 8.

**Revisado a mano** (capturas de `check.mjs --shot`, a 375 en claro y a 1440 en oscuro)

- **`?personas=300`**: 4 L40S. La tabla de partes apilada a 375, el chasis y el Exxact 4×L40S como alternativa (US$76,101). Las pruebas: el TTFT p95 a 1,125 preguntas por hora (1,000 peticiones, ≈ 53 min, 3 veces, espera 1.79 s), los tokens por segundo con 9 a la vez, tumbar una copia, el examen, el circuito A (1,994 W de 1,980 W: no pasa, con qué hacer) y el UPS (≈ 13.3 min).
- **`?tarea=vision&camaras=40`**: la T4 en el 4U; las cámaras sin perder cuadros (decodificar 1,200 de 1,542 por segundo, inferir 200 de 400), la latencia (301 ms ≤ 500), la red (160 Mbps de 1,000), el disco (51.8 TB para 30 días), el circuito A (664 W) y el UPS (≈ 46 min).
- **En inglés**, audio (RTFx ≥ 134, la noche del día pico en ≤ 6.80 h, la torre a 13.8 A de 16 en su circuito dedicado) y API (el TTFT contra el endpoint y la factura de una semana, ≈ US$13).

**Lo que queda**

- **Para una fase 7B (si se hace)**:
  - **Los resultados medidos de verdad**: la guía dice qué medir, pero ninguna prueba se ha corrido en hardware. Las de la RTX 2060 del usuario (la Jetson y tu compu) serían las primeras; con ellas, «la calculadora espera» se podría poner junto a «lo que se midió».
  - **Una revisión periódica de los enlaces**: hoy es un curl a mano (39 de 39 vivos). Un `tools/enlaces.mjs` que lea `guia.json` y avise antes de que un «vigente al» se pudra.
  - **Las partes completas de la torre y del 4U** con precio pieza por pieza (hoy son la tarjeta + «el resto»), si la app llega a tener esos precios con fuente.
  - **Cámaras y disco con precio**, si se agregan a los datos de visión.
- **Para la fase 8** (revisión final):
  - Releer los textos de las 29 pruebas en los dos idiomas (sobre todo los «cómo medirlo») contra la documentación enlazada.
  - El chasis 4U sale del configurador de Exxact del 4U con 2 RTX PRO 6000 Server, y se usa también para el 4U con 4 L40S: el total con piezas (US$76,481) y el del integrador (US$76,101) no cuadran exacto. Es honesto (son dos cotizaciones), pero vale una línea.
  - **El riesgo del service worker** (arriba): revisar los imports entre módulos de `site/` cuando una fase agrega exportaciones, o versionar los JS con el BUILD.
  - **«Ármala» de la Jetson en `check.mjs`** falla «sin escena» a 1440 oscuro con la máquina cargada (también en la fase 6): darle más espera o correrlo aparte.
  - La fecha de «hoy» en el título de la impresión sale en UTC (`toISOString`), igual que en la memoria: de noche en México dice el día siguiente.

## Fase 7B: lo que quedó

Publicada el 2026-12-08 (main `61e6d84`; BUILD `05be40dc4e20` verificado en vivo, `/simuladores/vision/` en español y en inglés). **La parte B de «Visión en tiempo real»** (simulador 15): «Ármala» (el borde montado paso a paso), el presupuesto PoE del switch, el NVR, más de 16 cámaras en la escena (hasta 128), las teselas (SAHI), el re-ID sin medición, la fila cerca del tope (un modelo M/D/1, aparte) y más de un servidor 4U.

**Qué hay**

- **`motor/camaras.mjs`** (las cuentas de la parte A siguen iguales: los seis escenarios de antes dan lo mismo):
  - `poe(P, sw, c)`: un switch de 16 puertos por cada 16 cámaras; cada uno **aparta por clase** (`clase_w` = 15.4 W de la clase 3), aunque la cámara pida a lo más 7 W. Las cámaras que no alcanzan presupuesto no prenden y **no se analizan** (falla `poe`, la primera, y cuenta como perder cuadros).
  - `teselas`: la misma `teselas()` de `motor/vision.mjs` que usa la calculadora; multiplica las inferencias y el lote (9 por cuadro 1080p con el cuadro completo).
  - `reid`: se marca en `sin_medicion` y no cambia ningún número.
  - `graba: 'nvr'`: un NVR de 16 canales por cada 16 cámaras; su entrada (192 Mbps) es la falla `nvr`; su disco topa en bahías × disco (40 TB), y si pides más, `recorta`.
  - `md1(λ, μ)` y la fila: `t_fila` por motor NVDEC y por GPU, **solo donde el tope es una medición** (el NVDEC de las GPUs con `dec_piso` falso, y la L4 con DeepStream). `lat` (la de la calculadora, sin fila) sigue decidiendo la meta; `lat_fila` va aparte.
  - `equipoDe` da `servidores = ⌈gpus ÷ 4⌉`; el simulador llega a 8 tarjetas (`max_gpus`).
- **`content/equipos/vision.json`**: 14 hechos nuevos con fuente y fecha (2026-12-08), revisados en la web:
  - PoE: `poe_bt3` (60 W / 51 W), `poe_bt4` (90 W / 71.3 W), `poe_clase3` (15.4 W; el equipo pide de 6.49 a 12.95 W), de la tabla de Wikipedia;
  - cómo reparte el switch: `poe_reserva_clase` (Extreme Networks: reserva por la clase) y `poe_lldp` (HPE/Juniper: con LLDP se renegocia);
  - los switches: `sw_grande` (TP-Link TL-SG1218MPE, 16 PoE+, 250 W) y `sw_chico` (TL-SG2218P, 16 PoE+, 150 W);
  - la cámara: `cam_poe` (Hikvision DS-2CD2043G2-I: 802.3af, clase 3, máx. 7 W) y `cam_max_ir` (Axis: el máximo es con el IR al 100 %);
  - los NVR: `nvr_16` (Hikvision DS-7616NXI-I2/VPro: 16 canales, 192 Mbps, 2 × 20 TB) y `nvr_32` (DS-7732NXI-K4/VPro: 32, 256 Mbps, 4 × 16 TB);
  - `rtsp_multicast` (Axis: RTP sobre RTSP es unicast), `eth_100m` (100 m por tramo) y `md1_wq` (la fórmula de Wikipedia).
  - La pieza `nvr` y el cable `nvr_red`; la escena dibuja hasta 128 cámaras en 4 vigas (`medidas.camara`).
  - **`armado`** (11 pasos, en el orden de instalación): las cámaras, el switch (grande o chico), sus cables, el NVR (se puede saltar), su cable, la Jetson (se puede saltar), su cable, el servidor (se puede saltar), la T4 (a medias), los discos (se pueden saltar) y la subida. Seis fallas: `poe_presupuesto`, `sin_nvr`, `sin_grabar`, `jetson_no_alcanza`, `sin_equipo`, `gpu_medio`.
- **`content/simuladores/vision.json`**: sin `sin_armado`; `max_gpus: 8`, `por_4u: 4`, `poe` y `nvr` (de los hechos, vía `datosVisionSim`); cuatro escenarios nuevos (`poe`, `nvr`, `teselas`, `fila`) y tres metas (`presupuesto`, `nvr_graba`, `dos_servidores`): **10 metas**.
- **`site/armado.js`**: `encenderVision` (el switch reparte, prenden las que alcanzan, el NVR graba, `nvidia-smi` y el análisis en la T4, o la Jetson, y dónde se graba), con los números que pone el build en `armado.num` (16 cámaras con cada switch, analizadas en una T4 o en la Orin Nano).
- **`site/vision.js`**: hasta 128 cámaras (instanciadas, con un aro de luz verde o rojo según el PoE), los cables PoE en una sola malla, hasta 8 switches, el NVR de 2U, un segundo 4U cuando hay más de 4 tarjetas; la configuración de «Ármala». Al salir de «Ármala», la escena vuelve a lo que pide el panel.
- **`site/camaras.js`**: los controles nuevos (teselas, re-ID, switch, dónde se graba, tarjetas hasta 8), la lectura «Cámaras con corriente», la etapa del PoE y la del NVR, la fila rayada en la barra de la latencia, las notas (teselas, re-ID, fila modelo o piso, NVR, servidores), las metas nuevas y la precarga de `teselas` y `reid`. La consola cuenta **cuadros**, no inferencias, con teselas.
- **La calculadora**: `urlVision` manda `teselas=si` y `reid=si` si los pediste; la guía enlaza «Ármala» de visión (`#ar-t`).
- **El inglés**: las mismas llaves en `en.json`, los hechos nuevos en `en-datos.json`.
- **Pruebas**:
  - `prueba.mjs` pasó de 419 a 430 bien: las diez fallas, las 10 metas, el PoE por clase (9 de 16 con el chico; con 17, dos switches), el NVR (313 de 192 Mbps en 4K; 64 en 1080p; tope de 40 TB; 40 cámaras = 3 NVR), las teselas iguales a las de la calculadora (9, 1,800 inferencias/s), el re-ID sin número, la fórmula M/D/1 (2.3 ms al 78 %, 83 ms al 99 % en una T4; nada en la Orin Nano), 128 cámaras con teselas = 6 L4 en 2 servidores, los caminos de `encenderVision` y la URL de la calculadora.
  - `check.mjs --solo vision` (375, 1440 oscuro, sin WebGL): los cuatro escenarios nuevos en lecturas y escena (7 cámaras con luz roja), las 10 metas, 128 cámaras en 4 vigas, 8 switches y 6 tarjetas en 2 servidores con **menos de 250 llamadas de dibujo** (≈ 111), «Ármala» con el switch chico y «Arréglalo», y la escena que vuelve al panel. Sin JS: la tabla de 11 escenarios y los pasos de «Ármala».
  - `npm run check` completo: `prueba.mjs` 430 bien, 0 mal; `check.mjs`, 398 bien y un solo MAL: «Ármala» de la Jetson a 375 («sin escena»). Corrido solo (`--solo jetson`), falla también a 1440 oscuro. Es el mismo problema que la fase 7 anotó en el commit de la fase 6: **no es de esta fase**.

**Decisiones** (tomadas sin preguntar)

1. **El PoE se aparta por clase**, no por lo que la cámara pide: es lo documentado (Extreme, HPE/Juniper). No encontré un fabricante que reparta por el consumo medido; con LLDP se puede renegociar, y el texto lo dice. Es el lado seguro.
2. **El switch grande es el TP-Link de 250 W**, no uno de 192 W: la premisa del encargo no cuadró con la ficha (el TL-SG1218MPE da 250 W). El chico (150 W) deja 9 de 16 cámaras.
3. **El límite de «20 clientes» de Axis no se usa**: no lo pude confirmar.
4. **El NVR va en el gabinete, junto al switch**, para que la grabación no cruce la subida ni dependa del servidor. Uno por cada 16 cámaras. Con NVR, el disco topa en el del NVR (no hay falla de disco del NVR aparte: se recorta y la nota lo dice).
5. **La fila es un modelo M/D/1, solo donde el tope es una medición**: en un piso (la Orin Nano en H.264, la T4 con el piso de Ultralytics) no se sabe dónde está el tope, y la fórmula daba infinito. Va aparte y rayada; **la meta se decide sin ella**, como en la calculadora. Se confirma en el piloto.
6. **El re-ID se marca «sin medición»** y no mueve ningún número.
7. **La calculadora no cambia para varios 4U**: `cuatro_u.max` sigue en 4. Solo el simulador llega a 8 tarjetas (2 servidores). La calculadora ya manda a la escala o a «API / renta» cuando no cabe.
8. **«Ármala» usa 16 cámaras y una T4** (el borde de un switch), con la Orin Nano como alternativa que no alcanza. El número sale de las mismas cuentas del motor.
9. **La columna PoE de la tabla** es la del switch más lleno contra su presupuesto (× los switches).

**El service worker de antes**: no hay archivos JS nuevos, pero sí exportaciones nuevas (`encenderVision` en `armado.js`, `teselas`, `reid`, `switch` y `graba` en `OPCIONES`). Quien tenga en caché el `armado.js` o el `camaras.mjs` de antes ve la página nueva con el JS viejo hasta que `tema.js` recarga en el `controllerchange`: en ese rato «Ármala» de visión no enciende y los botones nuevos quedan apagados. Se arregla solo con la recarga. **Pasó en vivo**: en un navegador que ya había visitado el sitio, la primera carga en inglés mostró «8 / 8» y no aceptó el switch chico; tras recargar, todo bien (9 de 16, 7 luces rojas). Para la fase 8 vale versionar los JS con el BUILD, o recargar en cuanto el service worker nuevo tome control.

**Lo que queda**

- **Para la fase 8** (revisión final):
  - Releer los textos nuevos de visión en los dos idiomas (sobre todo «Ármala» y lo explicado desde cero) contra las fichas enlazadas.
  - Volver a abrir las fichas de los switches, la cámara y los NVR (los PDF de Hikvision cambian de URL con la fecha).
  - Lo del service worker (arriba).
  - «Ármala» de la Jetson en `check.mjs` sigue fallando «sin escena» (a 375 y a 1440 oscuro): darle más espera o correrlo aparte.
- **Fuera de esta fase**:
  - La fila medida de verdad (el piloto) para cambiar el modelo por números.
  - Un re-ID con medición, si alguien publica uno en estos equipos.
  - Precio de cámaras, switches y NVR, si la app llega a tenerlo con fuente.

## Fase 8: lo que quedó

Hecha el 2026-12-08 y publicada pasada la medianoche, el 2026-12-09: la revisión final de hechos y de textos (es y en) de todo lo que agregó la calculadora, más los pendientes que dejaron las fases 2 a 7B. Publicada (main `e6fe522`: la fase en `13ecdbc` más un arreglo; BUILD `a1f5859f73d2` verificado en vivo en `/sw.js`).

En vivo cargan bien `/calculadora/`, `/calculadora/guia/` y `/simuladores/vision/`, en español y en inglés:

- `/calculadora/?personas=300`: «Un servidor 4U», sin marcadores, con el pie «generada el 2026-12-09».
- `/en/calculadora/guia/?personas=300`: las dos cotizaciones y 6 pruebas.
- `/simuladores/vision/?camaras=40…`: la caja en un renglón.

Los scripts vienen de `/v/a1f5859f73d2/`. El navegador ya tenía el service worker anterior: la primera carga recargó una vez cuando tomó el control el nuevo (`tema.js`) y después todo corrió con lo nuevo. **Con esta fase el plan está completo.**

Se hizo como la fase 8A del simulador: cinco revisores en paralelo (tres de hechos con la web y dos de textos, cada uno con sus archivos), y los arreglos de código en la sesión principal. Cada hecho corregido lleva `"revisado": "2026-12-08"` y una frase «Revisión final (2026-12-08): …» en su nota.

**Hechos (con la web, 2026-12-08)**

- **`content/calculadora/vision.json`** (56 hechos): todos los números siguen iguales a su fuente (NVDEC 13.1, DeepStream 7.1, YOLO26 en la T4 y las Jetson, Meraki, MLPerf v3.1, SAHI 0.14.2). Se corrigieron 8 notas que decían algo que la fuente no dice:
  - las 4 de Axis: el «hasta 20 % de incertidumbre» es de dos cámaras filmando lado a lado, el método que Axis descarta, no de sus pruebas;
  - las 3 de FortiRecorder: «se determinaron en laboratorio» es de la tabla del total por FortiRecorder, no de las cifras por cámara;
  - `yolo26_t4_tensorrt_ms`: el ejemplo «1.5 ± 0.0» no está en la tabla (era 1.7 ± 0.0 en YOLO26n).
- **`content/equipos/vision.json`** (28 hechos): ningún número cambió. Cinco URLs redirigían (301) y se actualizaron: `mux_lote`, `mux_timeout`, `mux_timeout_fps` (la documentación de DeepStream pasó a `docs.nvidia.com/deepstream/text/…`), `poe_lldp` y la nota de `poe_reserva_clase` (HPE). Los PDF de los NVR de Hikvision (20260211 y 20260205) siguen siendo los más nuevos en su servidor. `t4_w` («sin conector de corriente extra») no lo dice NVIDIA: ahora la nota dice que es una cuenta (70 W caben en los 75 W de la ranura, el hecho `ranura_w` de la torre).
- **`content/calculadora/vlm-audio-afinar.json`** (27 hechos): todos cuadran (los `preprocessor_config` y `processor_config`, `smart_resize`, faster-whisper, QLoRA, ZeRO, Korthikanti, LoRA, Kaplan y las formas de los modelos).
- **`content/calculadora/calculadora.json`**: los 4 precios de DeepInfra cuadran hoy; las 6 formas de `config.json` también. `residentes_rag` decía «lo que el gobierno midió»: los 1.21 GB son lo que pesan los archivos de cada modelo en Hugging Face, no una medición en la GPU. La nota y el texto de la página ya dicen que es un supuesto (el valor no cambia).
- **`content/calculadora/guia.json`**: 6 documentos redirigían y se actualizaron (`driver` a `/latest/`, los tres de vLLM sin `.html`, DeepStream a su ruta nueva, Ultralytics sin la diagonal final); los 20 documentos y las 11 estaciones del Dojo contestan 200. El supuesto de `vision_min` citaba «el contador acumulado de cuadros perdidos de DeepStream», que su documentación no tiene: ahora dice que se leen los cuadros por segundo de cada cámara (`enable-perf-measurement`).
- **Precios de las Jetson**: sin cambio (US$399, 999, 3,499 y 5,499).

**Textos (es y en)**

- **La calculadora** (`calculadora`, menos la guía; 34 llaves en cada idioma). Lo falso o viejo que se corrigió:
  - H.265 «ocupa la mitad» de red y disco: el motor usa la proporción de Axis (≈ 0.82);
  - la 4K «cuesta 4 veces» en todo: así es en el decodificador, pero la red y el disco usan la de Meraki (≈ 4.9);
  - el checkpointing «cuesta un tercio más»: con LoRA va de 4 a 6, la mitad más;
  - el rango 16 «del artículo de LoRA»: el artículo no lo usa;
  - «una o dos páginas» contra 2,048 tokens a 500 por página;
  - la diarización «unos segundos» por hora (son ≈ 31 s);
  - el RTFx bajo «siempre por ancho de banda» (el motor toma el mínimo de los dos);
  - el resumen de la página decía «para un LLM o un RAG» (son nueve tareas);
  - las etiquetas de fuente de las cuentas;
  - dos números escritos a mano;
  - «supuesto del plan».

  Además, definiciones antes de usar los términos: escalón, YOLO26, re-ID, SAHI, mAP y HNSW.
- **La guía** (`calculadora.guia`): los «cómo medirlo» contra la documentación enlazada:
  - **vLLM**: `vllm bench serve` con `--request-rate`, `--num-prompts`, `--num-warmups`, y `--percentile-metrics ttft,tpot --metric-percentiles 95`, porque sin eso el reporte no da el p95. La prueba cerrada usa `--max-concurrency` sin `--request-rate`, y la de la API usa `--base-url`.
  - **llama-bench**: `pp N` es un renglón de la columna `test`, no una columna.
  - **DeepStream**: no hay «contador de cuadros perdidos»; el umbral es que ninguna cámara baje de sus cuadros por segundo (`enable-perf-measurement=1`).
  - **La latencia por cuadro** decía «desde que la cámara toma el cuadro»; el motor cuenta desde que llega a la máquina. Ahora dice eso, y nombra `NVDS_ENABLE_LATENCY_MEASUREMENT=1`.
  - **NUT**: upsmon no tiene un ajuste de minutos; apaga con la bandera de batería baja (LOWBATT) que pone el driver. El texto dice cómo fijar `battery.runtime.low` o usar `upssched`.
  - **La memoria de LoRA** se lee en `nvidia-smi` (`max_memory_allocated` se queda corto).
- **«Visión en tiempo real»**:
  - sin la etiqueta «parte B» visible;
  - la T4 «sin conector de corriente extra» salía dos veces;
  - un «cuatro» escrito a mano ahora es un marcador;
  - las «dos copias» del video al NVR y al servidor (una a cada uno);
  - se definen RTSP, NvDCF e IR, y que Turing y Ada son generaciones de GPU.
- **La caja de la precarga**: textos más cortos.

**Los pendientes de las fases anteriores**

1. **El prefill de la workstation (1.78 s en el taller contra 1.95 s en la calculadora).**
   - **Causa:** las dos usan la misma F (442 TFLOPS, la Max-Q estimada por TOPS) y la misma η_c de 0.5. La calculadora suma la atención, `2 × L × q × d × T²` (37.7 TFLOP con 6,000 tokens: 430.9 contra 393.1). El taller usa la cuenta de la lección de IA Privada (`varias-gpus-comunicacion`), que solo cuenta `2 × P × T`.
   - **Decisión:** no se cambió la fórmula del taller. Es de IA Privada (vendor) y la usan también «La escala» y sus textos. En su lugar, la caja «Vienes de la calculadora» del taller lo explica (`sitio.precarga.escenario_taller`): aquí solo cuentan las multiplicaciones por los pesos, y la calculadora también suma la atención, que crece con el cuadrado del prompt.
2. **Los totales del 4U** (partes US$76,481 contra el integrador US$76,101): la guía dice, debajo de la tabla, que son dos cotizaciones distintas, cada una con su fecha, con la diferencia (`calculadora.guia.dos_cotizaciones`, `data-dos-cotizaciones`). Sale solo en el 4U (la fila del chasis), no en la escala.
3. **El nombre del sitio cortado a 375 px**: abajo de 420 px el nombre se parte en dos renglones («Arma tu / servidor», «Build Your / Server») en vez de cortarse. `check.mjs` ahora marca como falla, en todas las páginas y anchos, un `.marca__n` más ancho que su caja o encimado con el idioma y el tema.
4. **La caja de la precarga, larga a 375 px**: la vuelta a la calculadora ya no es un botón en su propio renglón: va como enlace al final del segundo párrafo (también en visión), con letra de 12.5 px abajo de 560 px. En el despacho con `?personas=300`, la caja pasó de 253 px de alto a 187 (el texto de la opción redondeada también se acortó).
5. **El service worker y los JS viejos**: cada página carga su CSS y sus scripts desde `/v/<BUILD>/…`.
   - `vercel.json` lo reescribe a la raíz (`/v/:build/:path*` → `/:path*`), igual que el servidor de `check.mjs`.
   - Los módulos piden lo suyo con rutas relativas (`new URL('./calculadora/tablas.json', import.meta.url)`, el Worker igual), así que heredan el prefijo.
   - Un service worker de un deploy anterior no tiene esas rutas en su caché y las pide a la red: **una página nueva nunca recibe JS viejo**, ni siquiera del service worker de hoy en vivo, que no sabe nada del prefijo.
   - El service worker nuevo sirve de su caché solo lo de su propio BUILD (le quita el prefijo) y manda a la red lo de otro.
   - `tema.js` ahora recarga cuando cambia el service worker a lo más una vez por minuto, en vez de una vez por sesión. Antes, la segunda vez que cambiaba en la misma pestaña ya no recargaba.
6. **La fecha del título de impresión en UTC**: `hoyLocal()` en `site/calculadora-vista.js` (año, mes y día del reloj de quien imprime), en la memoria y en la guía.
7. **«Ármala» de la Jetson en `check.mjs` («sin escena»)**:
   - **No era la carga.** La prueba dejaba de esperar en cuanto existía la escena 3D, pero `window.__armado` se pone al final del módulo, después de cargar el panel «Córrele un modelo». Si la escena ganaba la carrera, faltaba `__armado` y salía «sin escena». Por eso fallaba también con la máquina sin carga, y solo a veces.
   - **Arreglo:** las cuatro pruebas de «Ármala» que piden los dos (Jetson, torre, rack y DGX) ahora esperan a los dos, hasta 20 s.

**Un error encontrado en la revisión**: el aviso dentro de una cuenta (`cuenta__aviso`, en audio con diarización) se pintaba sin llenar sus marcadores, y salía «{financiera}» literal. Ahora usa `varsAviso`, como los avisos de arriba.

**Pruebas**

- `prueba.mjs` pasó de 430 a 439 bien. Las nuevas fijan:
  - la fecha local (a las 23:30 del 8 sigue siendo el 8);
  - que ningún script de `site/` use una ruta absoluta;
  - que cada página de `dist/` cargue todo desde `/v/<BUILD de sw.js>/`;
  - la regla del service worker y el rewrite de `vercel.json`;
  - el aviso de la diarización sin marcadores, en es y en;
  - la línea de las dos cotizaciones en el 4U, y que no salga en visión;
  - la explicación del prefill en el taller.
- `check.mjs`: la del nombre del sitio en la barra (en todas las páginas de `PAGES` y en los casos, a 375/768/1024 en claro y oscuro) y la espera de «Ármala».
- `npm run check` completo (2026-12-09, BUILD local `a1f5859f73d2`): build limpio, `prueba.mjs` 439 bien y 0 mal, y `check.mjs` 399 bien y 0 mal («✓ todo bien»). Incluye «Ármala» de la Jetson a 375 y a 1440 en oscuro.
  - La primera corrida completa marcó 2 MAL: la guía sin JS buscaba en `dist/` el `/v/<BUILD>/arma.css` de su `<link>` tal cual. La revisión de enlaces internos ya le quita el prefijo, como el rewrite.

**Revisado a mano** (servido desde `dist/` con el mismo rewrite, en el navegador del panel):
- El encabezado a 375 en `/calculadora/` y `/en/simuladores/vision/`: el nombre en dos renglones, sin encimarse con el idioma y el tema, y sin salirse de ancho.
- La caja de la precarga del despacho (`?personas=300`) a 375.
- `/en/calculadora/guia/?personas=300` a 1440 en oscuro: la línea de las dos cotizaciones (US$76,481 contra US$76,101, una diferencia de US$380), y los tres scripts desde `/v/<BUILD>/`.
- `/calculadora/?tarea=audio&diarizar=1&audio_dia=100` a 375: el aviso de la cuenta con «la financiera» enlazada y sin marcadores sueltos. (Con 800 h y diarización no cabe nada, así que no hay cuentas de equipo; por eso la prueba usa 100 h.)
- `/en/simuladores/vision/?camaras=40&fps=5&equipo=t4` a 375: la caja en una línea con la vuelta, sin «part B» y sin marcadores.

**Decisiones** (tomadas sin preguntar)

1. **La fórmula del taller no se tocó**: es la de la lección de IA Privada, y cambiarla movería «La escala» y sus textos. La diferencia se explica donde se ven los dos números, en la caja de la precarga del taller.
2. **Los JS se versionan con la ruta, no con `?v=`**: el service worker de hoy en vivo busca en su caché con `ignoreSearch`, así que una consulta no lo esquivaba. Una ruta nueva sí.
3. **El modelo de la espera del lote se queda** (hasta un intervalo de los cuadros *analizados*). Un revisor notó que, si el muxer de DeepStream corre a los cuadros de la cámara y `nvinfer` se salta cuadros, la espera es más bien de un intervalo de la cámara. Lo de hoy es el lado seguro (más latencia) y es lo que dice el plan (sección 3.1). El piloto lo mide.
4. **Thor sigue con un NVDEC (el piso)**: la matriz de soporte lista el módulo T5000 con 2 motores, pero el kit de la app es la AGX Thor y el dato no está como hecho revisado. Subirlo cambiaría su capacidad de decodificar y sus pruebas; queda anotado abajo.
5. **Los precios de `gpus.json` y `equipos.json` no se editan aquí** (son de Sensei). Abajo, lo que se movió.

**Lo que queda fuera del plan**

- **Precios que se movieron** (`gpus.json`, con las páginas abiertas el 2026-12-08). **Hecho el 2026-12-09** en Sensei, con las páginas revisadas otra vez ese día: L40S 9,212, L4 3,567 (noviembre completo), RTX 5090 7,100, PRO 6000 Workstation 17,499.99, la 4090 sigue en 3,400 con la nueva más barata a 4,890; los textos con los precios viejos de Sensei e IA Privada se rehicieron:
  - **L40S:** US$9,212.40 en IT Creations (decía 9,005.40). El servidor de Exxact no cambia.
  - **L4:** promedio de noviembre US$3,567 en GPU Poet (decía 3,624); en diciembre, US$3,462.
  - **RTX 4090 nueva:** la más barata, US$4,890 en gpuprix (decía 4,400).
  - **RTX 5090:** US$7,100 (decía 7,350).
  - **RTX PRO 6000 Workstation:** la oferta de US$16,399 de Newegg ya no está; la más baja con existencia es US$17,499.99. Con ella se cotiza la Max-Q.
- **Thor con 2 NVDEC** (T5000, matriz de soporte del Video Codec SDK): **hecho el 2026-12-09** (`nvdec_motores_jetson_t5000` en `content/calculadora/vision.json`); su decodificación ya no es un piso.
- **Números a mano en textos que el build no llena** (la ayuda de las preguntas, `saber`, `cuentas.d`): «150 dpi … 2,000 … 100,000», «5 por segundo» y «los 30», «≈ 0.13 bits», «8 hilos», «640». Hoy son correctos, pero no siguen a los datos si cambian. Llevarlos a marcadores pide que el build llene esos textos.
- **El glosario en inglés** no tiene `indice-hnsw`, `parche`, `moe` ni `wer`.
- **`cam_poe`** (la cámara de Hikvision) no se pudo abrir: la página pide una prueba contra bots. Un fragmento de búsqueda de esa misma página y un PDF en francés de Hikvision dicen lo mismo (802.3af, clase 3, máx. 7 W). Queda como estaba.
- Lo que ya dejaron las fases 5 a 7B:
  - las mediciones reales (VLM, Whisper en la Jetson y la Mac, la fila, el re-ID);
  - el despacho con tu modelo;
  - las partes pieza por pieza;
  - los precios de cámaras, switches y NVR;
  - un `tools/enlaces.mjs` que revise los «vigente al».

# Plan: dos ramas nuevas del Dojo con hardware propio · «Tu GPU en casa» y «IA en el borde»

Versión 1, del 2026-12-12. **Borrador: pendiente de revisión** (una sesión con Fable lo revisa antes de la fase 0). Vive en `apps/taller-ai` (dojo.trueml.app), como dos ramas más en `content/ramas.json`, igual que RAG e IA Privada.

Lo pidió el usuario el 2026-12-12: dos proyectos nuevos en el Dojo para usar dos equipos que tiene parados:

- **Una laptop HP con una GPU NVIDIA de la serie 20 o 16** (el dueño cree que es una RTX 2060, pero no lo recuerda; tampoco sabe cuánta VRAM tiene). Corre Windows.
- **Una Jetson Nano de 4 GB** (la original, con GPU Maxwell; no una Orin Nano).

Marcas en este documento: **[código]** visto en el repo el 2026-12-12 · **[por verificar]** hay que confirmarlo con su fuente (o midiéndolo) en la fase que lo usa; no se escribe en la página sin ella · **[supuesto]** decisión de diseño que la revisión puede cambiar.

## 1. Qué hay hoy

- El Dojo tiene el tronco C01 (12 estaciones, clasificación de imágenes del catálogo de un marketplace) y dos ramas: **RAG** (12 estaciones, todas en la Mac) e **IA Privada** (8 estaciones) **[código]**.
- Cada rama se declara en `content/ramas.json` con su caso, sus cifras, `compara`, `tramos` y sus estaciones (`num`, `id`, `titulo`, `sale`, `etapa`, `donde`). Una estación «existe» cuando hay `content/estaciones/<rama>-<id>.json` con `"rama"`; su kit vive en `kits/<rama>-<id>/` y su solución en `kits/<rama>-<id>-solucion/` **[código]**.
- `donde` admite hoy `mac`, `gpu` (GPU NVIDIA rentada por horas) y `mac-gpu` **[código]**. Ninguna de las dos ramas nuevas cabe ahí: hace falta un valor nuevo (decisión 3.2).
- **Pendientes que estas ramas pueden cerrar** (de la memoria del proyecto y de los planes):
  - IA Privada, estaciones 3 (`vllm`), 7 (`observabilidad`) y 8 (`entrega`): sus salidas con GPU real nunca se corrieron. La 3 usa un simulador de vLLM y dice que sus números son «simulados» **[código]**.
  - Arma tu servidor: `docs/plan-afiliados.md` menciona sesiones con GPU pendientes «de la RTX 2060» **[código]**, y el simulador 01 («Tu primera IA en una Jetson») usa una **Jetson Orin Nano 8GB** (`content/equipos/jetson.json`) **[código]**: la Nano original de 4 GB es otra máquina y sirve de contraste, no de reemplazo.

## 2. La meta

Dos ramas nuevas del Dojo, cada una un proyecto completo con su caso de referencia, sus 8 estaciones y sus kits, con la estructura de página de siempre (hero → arranque → rondas → guiado → solo → romper → repaso → contexto opcional) y el diseño Dojo (`--tm-*`).

Las dos ramas **se conectan**: la laptop entrena el modelo y la Jetson lo recibe y lo corre en el borde. Juntas cuentan una historia que no tiene ninguna otra parte de TrueML: **qué pasa cuando el hardware es tuyo, chico y viejo**.

Y no dependen del equipo exacto del dueño: la estación 1 de cada rama es **identificar el equipo y calcular qué cabe**, y todo lo que sigue sale de esa ficha. Así sirven a cualquiera que tenga una laptop gamer de hace unos años o una Jetson guardada en un cajón.

## 3. Decisiones

1. **Dos ramas, no una.** Comparten un hilo (el modelo viaja de una a otra), pero son públicos distintos: mucha gente tiene una laptop con NVIDIA; poca tiene una Jetson. Cada una se puede hacer sola. **[supuesto]**
2. **Un valor nuevo de `donde`: `propia`** = «tu GPU NVIDIA (laptop o escritorio)» y **`jetson`** = «una Jetson». La portada y la página dicen qué hacer sin ese equipo (decisión 3.6). El campo `nota` de `ramas.json` se actualiza. **[supuesto]**
3. **La Mac es el puesto de control.** El usuario trabaja desde la Mac y entra por SSH a la laptop (WSL2) y a la Jetson; Claude Code corre en la Mac. La estación 1 de cada rama deja lista esa conexión. Alternativa: correr Claude Code dentro de WSL2 en la laptop. **[supuesto; ver sección 9]**
4. **Sin precios de renta ni de compra.** El punto es usar lo que ya está en casa. Las comparaciones contra una GPU rentada se dicen en tiempo y en tokens/s, y enlazan a IA Privada y a Arma tu servidor para el costo.
5. **Cada cifra se mide o se marca.** Cada estación tiene dos escalas, como las demás ramas: «En el caso» (las cifras del caso de referencia) y «En tu equipo» (lo que mediste). Las cifras del dueño entran a la página como **«medido en una RTX 2060 Mobile de 6 GB, el 2026-12-…»** (o lo que resulte); nunca como cifra universal.
6. **Sin el equipo, la estación se lee y se practica a medias.** Cada estación trae «Sin este equipo»: qué partes corren en la Mac (por ejemplo, exportar a ONNX, escribir el pipeline, correr el `verificar.py` con datos grabados) y cuáles solo se leen, con las salidas reales del dueño. No se construye un simulador completo de la Jetson ni de la GPU. **[supuesto]**
7. **Las fases necesitan al dueño presente.** Cada estación tiene una parte que corre en el equipo real y solo el dueño puede prenderlo. Por eso esta cadena **no** se lanza sin supervisión, a diferencia de Arma: cada fase arranca cuando el dueño dice «Fase N» y tiene el equipo prendido.
8. **Lo de explicar desde cero aplica completo**: cada concepto (VRAM, throttling, TensorRT, memoria unificada…) se define antes de usarse, con una analogía y el término en inglés junto al español.

## 4. Rama A · «Tu GPU en casa»

**id:** `gpu-casa` · **entrenamiento:** «Tu GPU en casa» · **patrón:** mixto (visión + LLM) · **donde:** `propia` · **teoría:** IA Privada y Sensei (lecciones de VRAM, cuantización, serving).

**Resumen para la portada:** convertir una laptop gamer de hace unos años en el servidor de entrenamiento e inferencia de tu casa: saber qué le cabe, entrenar con ella, servir un LLM cuantizado, medirla de verdad (calor incluido) y usarla desde otra computadora.

**Caso de referencia [supuesto]:** *El laboratorio de la universidad.* Un profesor tiene una laptop gamer de 2020 y 30 estudiantes que necesitan practicar con un LLM y entrenar modelos chicos durante el semestre, sin pagar una API y sin rentar GPU. Cifras a fijar en la fase 0 (ejemplos: 30 estudiantes, 2 sesiones de 1.5 h por semana, ≤ 3 s al primer token, ≤ 15 % de throttling sostenido). Encaja con el curso que el dueño da en la universidad, pero el caso no lo nombra.

### El equipo y por qué importa el modelo exacto

Lo que el dueño puede tener, todo de arquitectura Turing (compute capability 7.5) **[por verificar cada fila en la fase 1]**:

| GPU de laptop | VRAM | Tensor Cores | Lo que cambia |
|---|---|---|---|
| RTX 2060 Mobile / Max-Q | 6 GB | sí | el caso base del plan |
| RTX 2070 Mobile / Max-Q | 8 GB | sí | cabe un modelo un poco más grande |
| GTX 1660 Ti Mobile | 6 GB | no | FP16 gana mucho menos al entrenar |
| GTX 1650 Mobile | 4 GB | no | solo modelos de ≤ ~2 B cuantizados |

Lo que cambia por ser **laptop** y no escritorio **[por verificar]**:
- El fabricante de la laptop fija cuánta potencia puede usar la GPU (el mismo chip va de ~65 W a ~90 W según el modelo), y eso mueve el rendimiento.
- Una laptop baja la velocidad cuando se calienta (*thermal throttling*) mucho antes que una PC de escritorio: lo que rinde a los 10 s no es lo que rinde a los 10 min.
- En laptops casi nunca se puede cambiar el límite de potencia con `nvidia-smi -pl`.
- Puede tener gráficos híbridos (*Optimus*: la Intel integrada + la NVIDIA). WSL2 y Docker usan la NVIDIA sin problema [por verificar con el driver actual].

Lo que **no tiene** Turing y se vuelve lección: **BF16 nativo** (se entrena en FP16 mixto con *loss scaling*) y **FlashAttention 2** (pide Ampere o más nueva; vLLM usa otro backend de atención en Turing) **[por verificar con la versión de vLLM de la fase 6]**.

### Estaciones

| # | id | Título | Sale | Etapa de la T |
|---|---|---|---|---|
| 1 | `identifica` | ¿Qué GPU tengo y cuánto me cabe? | La ficha de tu equipo (`equipo.json`: modelo, VRAM, potencia, driver, CUDA) y la conexión Mac → laptop por SSH | Infra |
| 2 | `entorno` | WSL2, Docker y la GPU dentro del contenedor | `nvidia-smi` respondiendo dentro de un contenedor y un `verificar.py` que lo prueba | Contenedor |
| 3 | `vram` | El presupuesto de VRAM | Tu predicción de memoria (pesos + activaciones + KV cache) contra lo medido, y un OOM provocado a propósito y explicado | Modelo |
| 4 | `entrenar` | Entrenar en tu GPU | El clasificador del C01 entrenado en FP16 mixto: batch máximo, *gradient checkpointing* y la comparación Mac contra laptop | Entrenamiento |
| 5 | `cuantizar` | El mismo LLM en tres formatos | Tokens/s, VRAM y calidad de un LLM en FP16, AWQ y GGUF Q4, con la tabla de qué conviene en tu tarjeta | Modelo |
| 6 | `servir` | Servirlo con vLLM bajo carga | vLLM ajustado (`gpu_memory_utilization`, `max_model_len`, concurrencia) y una prueba de carga con su p95 | API |
| 7 | `calor` | Calor y throttling | La curva de tokens/s contra minutos y temperatura, y la configuración que la mantiene estable | Monitoreo |
| 8 | `red` | Tu GPU para toda la casa | La GPU servida por la red local detrás de un gateway, con métricas en Prometheus, usada desde la Mac | Orquestación |

Qué cierra de otras partes:
- **La 6 corre de verdad la estación 3 de IA Privada** (misma API, mismos nombres de métricas). Con 6 GB el modelo es otro (uno de ~1.5–4 B cuantizado en vez del del despacho) **[por verificar qué modelo cabe]**: las salidas pendientes de IA Privada se llenan con estos números marcados como «medido en una GPU de laptop de 6 GB, no en una L40S».
- **La 8 corre de verdad las salidas opcionales de las estaciones 7 y 8 de IA Privada** («GPU propia o rentada, opcional»).
- **La 4 deja el modelo** (ONNX y pesos) que la rama B lleva a la Jetson.
- **La 1, la 3 y la 5 dan la medición** que Arma tu servidor tiene pendiente para la RTX 2060 (simulador 02 «Tu compu», que ya ofrece la RTX 2060 como tarjeta). Se agregan allá en una fase propia (sección 5, fase B9), no en esta rama.

## 5. Rama B · «IA en el borde»

**id:** `borde` · **entrenamiento:** «IA en el borde» · **patrón:** visión · **donde:** `jetson` · **teoría:** Sensei (edge, TensorRT) y Arma tu servidor (simulador 01 y 15).

**Resumen para la portada:** llevar un modelo de visión a una computadora del tamaño de una mano, sin internet: hacerlo caber en 4 GB que comparten CPU y GPU, convertirlo a TensorRT, leer una cámara en tiempo real, aguantar el calor, mandar solo eventos y actualizar el modelo en campo sin romper nada.

**Caso de referencia [supuesto]:** *La banda de empaque.* El marketplace del C01 abre una bodega: una cámara sobre la banda de empaque revisa que cada producto sea de la categoría de la orden antes de cerrar la caja. Sin internet confiable en la bodega, con una Jetson por banda. Reutiliza el clasificador del C01 (el que la rama A entrenó en la laptop). Cifras a fijar en la fase 0 (ejemplos: 1 producto cada ~1.5 s, ≥ 15 FPS de la cámara, ≤ 100 ms de la foto al veredicto, un día de eventos guardado si se cae la red).

### El equipo: Jetson Nano 4 GB

**[por verificar todo en la fase B1, contra la documentación de NVIDIA]**

- GPU Maxwell de 128 núcleos CUDA (compute capability 5.3), CPU de 4 núcleos ARM A57, **4 GB LPDDR4 compartidos** entre CPU y GPU (memoria unificada).
- **El software se quedó en JetPack 4.6.x** (L4T R32.7.x): Ubuntu 18.04, CUDA 10.2, cuDNN 8.2, TensorRT 8.2 y Python 3.6. El PyTorch moderno no se instala directo: se trabaja con los contenedores de NVIDIA para Jetson (`l4t-*`). Esto es una lección del borde: los dispositivos se quedan años con la misma versión.
- **Sin INT8 rápido**: Maxwell no acelera INT8 (TensorRT lo reporta como no disponible en la plataforma). La ganancia está en FP32 → FP16.
- Dos modos de energía: 10 W (MAXN) y 5 W. A 10 W pide la fuente de barril de 5 V 4 A (con su jumper) y un ventilador.
- La Mac (si es Apple Silicon) también es ARM64: los contenedores para la Jetson se construyen en la Mac sin emulación **[por verificar el chip de la Mac del dueño]**.

Un LLM en 4 GB casi no cabe y corre lento: la estación 1 lo dice con su cuenta y la rama sigue con visión. Si la cuenta da para un modelo de ~0.5–1 B en GGUF Q4, se agrega como demostración opcional en el repaso, no como estación.

### Estaciones

| # | id | Título | Sale | Etapa de la T |
|---|---|---|---|---|
| 1 | `conoce` | Conoce la caja | La ficha de la Jetson (JetPack, memoria, modo de energía, `tegrastats`) y la conexión Mac → Jetson por SSH | Infra |
| 2 | `tensorrt` | Del modelo al borde | El clasificador del C01 en ONNX y luego en TensorRT FP32 y FP16, con la tabla de exactitud contra latencia (y por qué INT8 no) | Modelo |
| 3 | `camara` | La cámara en tiempo real | Una pipeline con GStreamer (captura → preprocesado → inferencia → veredicto) con FPS de punta a punta; con video grabado si no hay cámara | API |
| 4 | `memoria` | 4 GB para todo | El presupuesto de memoria unificada (sistema + pipeline + modelo), el swap, y el modo 5 W contra 10 W con su throttling | Infra |
| 5 | `contenedor` | Un contenedor ARM64 | La imagen construida en la Mac con `buildx` sobre una base L4T, corriendo en la Jetson con la GPU | Contenedor |
| 6 | `offline` | Sin internet | Eventos (no video) a la Mac con un buffer local que aguanta un corte de red y no pierde nada | Orquestación |
| 7 | `ota` | Actualizar en campo | El modelo nuevo (de la rama A) en ranuras A/B, con *shadow mode*, *rollback* automático y el criterio para promoverlo | Rollout |
| 8 | `vigila` | Vigilar lo que no ves | Métricas del dispositivo (temperatura, memoria, FPS) y el drift de las imágenes, visibles desde la Mac | Monitoreo |

Qué cierra de otras partes:
- **La 7 cierra el lazo** con la rama A: un modelo reentrenado en la laptop llega a la Jetson y se promueve o se regresa.
- **La 2 y la 3 dan cifras reales** para contrastar con el simulador 15 «Visión en tiempo real» de Arma tu servidor (que usa equipos más grandes); se enlazan, no se mezclan.

## 6. Fases

Una estación por fase, como el resto del Dojo. Cada fase: kit + solución + `content/estaciones/<rama>-<id>.json` + la corrida real con el dueño + revisión de hechos + merge a `main` y push (Vercel conectado a Git) + verificar en vivo + «## Fase N: lo que quedó» en este documento. Las fases necesitan al dueño con el equipo prendido (decisión 3.7).

| Fase | Qué | Equipo prendido |
|---|---|---|
| **0** | Declarar las dos ramas en `ramas.json` (todas las estaciones «próximamente»), el valor nuevo de `donde`, los casos con sus cifras, la portada y el tablero. Correr el comando de identificación en la laptop y en la Jetson y anotar aquí qué son. | Ambos, 10 min |
| A1 | Estación `identifica` | Laptop |
| A2 | Estación `entorno` | Laptop |
| A3 | Estación `vram` | Laptop |
| A4 | Estación `entrenar` | Laptop |
| A5 | Estación `cuantizar` | Laptop |
| A6 | Estación `servir` + llenar las salidas reales de IA Privada 3 | Laptop |
| A7 | Estación `calor` | Laptop |
| A8 | Estación `red` + llenar las salidas opcionales de IA Privada 7 y 8; revisión final de la rama A | Laptop |
| B1 | Estación `conoce` | Jetson |
| B2 | Estación `tensorrt` (usa el modelo de A4) | Jetson |
| B3 | Estación `camara` | Jetson (+ cámara si hay) |
| B4 | Estación `memoria` | Jetson |
| B5 | Estación `contenedor` | Jetson |
| B6 | Estación `offline` | Jetson |
| B7 | Estación `ota` (usa un modelo reentrenado en la laptop) | Ambos |
| B8 | Estación `vigila`; revisión final de la rama B | Jetson |
| B9 | Llevar las cifras medidas a Arma tu servidor (simulador 02 con la RTX 2060; nota de contraste en el 01) y a IA Privada | No |

Orden: 0 → A1…A8 → B1…B8 → B9. La rama B puede empezar después de A4 (necesita el modelo), si el dueño prefiere alternar.

Tamaño: cada fase debe caber en una ventana de 5 horas (como las estaciones de IA Privada). Si una estación es pesada (la 6 de A, la 7 de B), se parte en «A» (construir) y «B» (correr y revisar).

## 7. Pruebas

- `verificar.py` en cada kit, con sus modos de siempre (`mundo`, el de la estación y `solucion`), probado contra la solución.
- La parte que corre en la Mac (decisión 3.6) se prueba sin el equipo.
- La parte real se corre con el dueño; sus salidas se guardan en el kit (`salidas-reales/`, con fecha y la ficha del equipo) y la página las muestra como medidas.
- Revisión de hechos por estación contra documentación oficial (NVIDIA, vLLM, Docker, Microsoft para WSL2), con la versión de cada herramienta escrita.

## 8. Riesgos

1. **La GPU no es una 2060 o tiene menos VRAM.** Mitigado por diseño: la estación 1 manda. Si es una GTX 1650 de 4 GB, la estación 6 (vLLM) puede no tener un modelo útil que quepa: se cambia a `llama.cpp` server y se dice por qué. **[por decidir en la fase 0]**
2. **vLLM puede haber dejado Turing o Windows/WSL2 atrás.** Revisar en la fase A6 qué versión soporta compute capability 7.5; si no, fijar la última que sí y decirlo.
3. **La Jetson Nano está fuera de soporte** (JetPack 4.6 es lo último). Imágenes y paquetes pueden desaparecer de sus registros: el kit fija versiones y dice de dónde salió cada imagen.
4. **El calor de la laptop** puede volver lentas o inestables las corridas largas; la estación 7 lo convierte en tema, pero las fases anteriores deben dejar el equipo ventilado y con corridas cortas.
5. **Pocos usuarios tienen una Jetson Nano.** La rama B debe leerse bien sin el equipo (decisión 3.6) y señalar qué cambia en una Orin Nano.
6. **Seguridad en la red de casa.** La estación A8 y la B6 abren puertos: solo en la red local, con token, y la página dice que no se expone a internet.

## 9. Preguntas para el dueño

1. ¿Dos ramas separadas (recomendado) o una sola rama de 16 estaciones?
2. ¿Puesto de control en la Mac por SSH (recomendado) o Claude Code dentro de WSL2 en la laptop?
3. ¿Los casos de referencia (el laboratorio de la universidad y la banda de empaque) te sirven, o prefieres otros?
4. ¿Tienes cámara para la Jetson (CSI tipo Raspberry Pi o USB)? Si no, la estación B3 usa video grabado.
5. ¿Empezamos por la rama A completa o alternamos A y B después de A4?

## 10. Lo que queda fuera

- Comprar o rentar equipo, y precios.
- Entrenar LLMs (ni LoRA): en 4–8 GB de laptop no da para algo útil del caso; se puede proponer como rama futura con una GPU más grande.
- Jetson Orin: se menciona como «lo que cambia» en cada estación de la rama B, sin estaciones propias.
- Un simulador completo de la GPU o de la Jetson para quien no tenga el equipo.

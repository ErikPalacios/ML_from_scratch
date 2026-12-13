# Plan: dos ramas nuevas del Dojo con hardware propio · «Tu GPU en casa» y «IA en el borde»

Versión 2, del 2026-12-12: la versión 1 más su revisión de hechos y de diseño (al final, «Revisión (2026-12-12)»). **Aprobado el 2026-12-12**: el dueño contestó la sección 9 (ver «Lo que contestó el dueño») y pidió arrancar las fases. Vive en `apps/taller-ai` (dojo.trueml.app), como dos ramas más en `content/ramas.json`, igual que RAG e IA Privada.

Lo pidió el usuario el 2026-12-12: dos proyectos nuevos en el Dojo para usar dos equipos que tiene parados:

- **Una laptop HP con una GPU NVIDIA de la serie 20 o 16** (el dueño cree que es una RTX 2060, pero no lo recuerda; tampoco sabe cuánta VRAM tiene). Corre Windows.
- **Una Jetson Nano de 4 GB** (la original, con GPU Maxwell; no una Orin Nano).

Marcas en este documento: **[código]** visto en el repo el 2026-12-12 · **[por verificar]**, **[por medir]** o **[por probar]** hay que confirmarlo con su fuente (o en el equipo) en la fase que lo usa; no se escribe en la página sin eso · **[supuesto]** decisión de diseño que el dueño puede cambiar · un enlace junto a un dato es la fuente con la que se comprobó el 2026-12-12.

## 1. Qué hay hoy

- El Dojo tiene el tronco C01 (12 estaciones, clasificación de imágenes del catálogo de un marketplace) y dos ramas: **RAG** (12 estaciones, todas en la Mac) e **IA Privada** (8 estaciones) **[código]**.
- Cada rama se declara en `content/ramas.json` con su caso, sus cifras, `compara`, `tramos` y sus estaciones (`num`, `id`, `titulo`, `sale`, `etapa`, `donde`). Una estación «existe» cuando hay `content/estaciones/<rama>-<id>.json` con `"rama"`; su kit vive en `kits/<rama>-<id>/` y su solución en `kits/<rama>-<id>-solucion/` **[código]**.
- `donde` admite hoy `mac`, `gpu` (GPU NVIDIA rentada por horas) y `mac-gpu` **[código]**. Ninguna de las dos ramas nuevas cabe ahí: hace falta un valor nuevo (decisión 3.2). Ese campo vive en **dos niveles** **[código]**: el de la estación en `ramas.json` (la tabla `DONDE` está repetida en `tools/dojo.mjs` y en `tools/lineas.mjs`, y su color en `site/dojo.css`, clases `.d-donde-*`) y el de cada comando dentro de una estación (`tools/schema.mjs`: `mac`, `contenedor`, `navegador`, `gpu`; un comando `gpu` puede llevar `salida: null`, que la página muestra como pendiente). Los valores nuevos se agregan en los dos niveles.
- **La etapa de la T de una estación de rama solo puede ser una de seis**: `datos`, `modelo`, `api`, `contenedor`, `orquestacion`, `monitoreo` (`vendor/trueml/etapas.json`; `tools/lineas.mjs` rechaza cualquier otra) **[código]**. Y el `patron` de una estación solo puede ser `sincrono`, `batch`, `llm`, `streaming`, `edge`, `asincrono` o `hibrido` (`tools/schema.mjs`) **[código]**.
- **El clasificador del C01 que existe en el Dojo es de juguete a propósito**: una MiniResNet de **44,230 parámetros**, con imágenes de 32 × 32 de Fashion-MNIST y 10 categorías, que se entrena en ≈ 25 segundos en la CPU de la Mac y se exporta a ONNX con opset 17 (`content/estaciones/c01-entrenamiento.json` y `c01-export.json`). El del caso de referencia es una ResNet-50 (≈ 25.6 M de parámetros, 500 categorías) **[código]**. Esto pesa en el diseño de las dos ramas (decisión 3.9).
- **Pendientes que estas ramas pueden cerrar** (de la memoria del proyecto y de los planes):
  - IA Privada, estaciones 3 (`vllm`), 7 (`observabilidad`) y 8 (`entrega`): sus salidas con GPU real nunca se corrieron. La 3 usa un simulador de vLLM y dice que sus números son «simulados» **[código]**. Pero las tres no están en la misma situación **[código]**:
    - **La 7 y la 8 ya traen escrita la ruta «tu propia GPU en Windows con WSL2», pensada para una RTX 2060 de 6 GB**: `Qwen/Qwen3-4B-AWQ` con `--dtype half`, 10,318 tokens de KV cache (2 conversaciones de 4,096), vLLM 0.34.0, WSL2 con `networkingMode=mirrored`, `sshd` de WSL en el puerto 2222 y un túnel de SSH a la Mac; la 7 instala vLLM con `pip` en un venv y la 8 usa Docker Engine dentro de WSL con el NVIDIA Container Toolkit (el paquete pesa ≈ 13.7 GB; la imagen de vLLM, ≈ 10 GB, trae CUDA 13.0.3 y pide un driver de la rama 580 o más nueva). Sus comandos están con `salida: null`. **La laptop del dueño las puede cerrar tal como están escritas.**
    - **La 3 no**: sus pasos pendientes son los de una L40S rentada en RunPod con `Qwen/Qwen3-32B-AWQ` (19.3 GB) y la ficha del despacho (8 conversaciones de ≈ 6,000 tokens a la vez). En 6 GB no cabe ni el modelo ni esa carga, así que llenar esas salidas con números de la laptop dejaría la página contradiciéndose (decisión 3.10).
  - Arma tu servidor: `docs/plan-afiliados.md` menciona sesiones con GPU pendientes «de la RTX 2060» **[código]**, y el simulador 01 («Tu primera IA en una Jetson») usa una **Jetson Orin Nano Super de 8 GB** (`content/equipos/jetson.json`) **[código]**: la Nano original de 4 GB es otra máquina y sirve de contraste, no de reemplazo. El simulador 02 («Tu compu») usa la **RTX 2060 de escritorio**; como no hay medición publicada de esa tarjeta, toma la velocidad de una RTX 2060 SUPER (`llama-bench` con Llama 2 7B Q4_0: 60.04 tokens/s) y ya trae un dato de la versión de laptop (`rtx2060_laptop`) **[código]**.

## 2. La meta

Dos ramas nuevas del Dojo, cada una un proyecto completo con su caso de referencia, sus 8 estaciones y sus kits, con la estructura de página de siempre (hero → arranque → rondas → guiado → solo → romper → repaso → contexto opcional) y el diseño Dojo (`--tm-*`).

Las dos ramas **se conectan**: la laptop entrena el modelo y la Jetson lo recibe y lo corre en el borde. Juntas cuentan una historia que no tiene ninguna otra parte de TrueML: **qué pasa cuando el hardware es tuyo, chico y viejo**.

Y no dependen del equipo exacto del dueño: la estación 1 de cada rama es **identificar el equipo y calcular qué cabe**, y todo lo que sigue sale de esa ficha. Así sirven a cualquiera que tenga una laptop gamer de hace unos años o una Jetson guardada en un cajón.

## 3. Decisiones

1. **Dos ramas, no una.** Comparten un hilo (el modelo viaja de una a otra), pero son públicos distintos: mucha gente tiene una laptop con NVIDIA; poca tiene una Jetson. Cada una se puede hacer sola. **[supuesto]**
2. **Un valor nuevo de `donde`: `propia`** = «tu GPU NVIDIA (laptop o escritorio)» y **`jetson`** = «una Jetson». Van en los dos niveles (la estación en `ramas.json` y cada comando; sección 1), con `salida: null` permitido en los comandos de esos dos valores mientras no se corran. La portada y la página dicen qué hacer sin ese equipo (decisión 3.6). El campo `nota` de `ramas.json` se actualiza. **[supuesto]**
3. **La Mac es el puesto de control.** El usuario trabaja desde la Mac y entra por SSH a la laptop (WSL2) y a la Jetson; Claude Code corre en la Mac. La conexión queda lista en la estación 2 de la rama A (el `sshd` vive en WSL, que se instala ahí) y en la 1 de la rama B. Alternativa: correr Claude Code dentro de WSL2 en la laptop. **[supuesto; ver sección 9]** Lo que la revisión comprobó en la documentación de Microsoft y esa estación 2 tiene que resolver:
   - **La red de WSL2 es NAT por omisión**: un `sshd` o un vLLM dentro de WSL **no se ve** desde la Mac sin un paso más. Hay dos caminos oficiales: el modo `networkingMode=mirrored` (solo **Windows 11 22H2 o más nuevo**, con su regla del firewall de Hyper-V) o un reenvío con `netsh interface portproxy` (el único en Windows 10). El plan usa el mismo arreglo que ya escribió IA Privada 7: `mirrored`, `sshd` de WSL en el puerto 2222 y túnel de SSH. Si la laptop tiene Windows 10, se usa el reenvío (o el servidor OpenSSH de Windows y de ahí `wsl`), y la página lo dice (<https://learn.microsoft.com/en-us/windows/wsl/networking>).
   - **WSL se apaga solo**: la máquina virtual se detiene cuando queda ociosa (`vmIdleTimeout`, 60 s por omisión), los servicios de systemd no la mantienen viva y Microsoft avisa que puede apagarse al cerrar la sesión de SSH (<https://learn.microsoft.com/en-us/windows/wsl/wsl-config>, <https://learn.microsoft.com/en-us/windows/wsl/systemd>, <https://learn.microsoft.com/en-us/windows/wsl/faq>). La estación 2 deja la manera de mantenerla prendida, y la 8 la de que arranque sola.
   - **La laptop se duerme** (tapa cerrada, plan de energía): es configuración de Windows; no se encontró una guía oficial para esto, así que se prueba en la estación 2 y se escribe lo que funcionó.
4. **Sin precios de renta ni de compra.** El punto es usar lo que ya está en casa. Las comparaciones contra una GPU rentada se dicen en tiempo y en tokens/s, y enlazan a IA Privada y a Arma tu servidor para el costo.
5. **Cada cifra se mide o se marca.** Cada estación tiene dos escalas, como las demás ramas: «En el caso» (las cifras del caso de referencia) y «En tu equipo» (lo que mediste). Las cifras del dueño entran a la página como **«medido en una RTX 2060 Mobile de 6 GB, el 2026-12-…»** (o lo que resulte); nunca como cifra universal.
6. **Sin el equipo, la estación se lee y se practica a medias.** Cada estación trae «Sin este equipo»: qué partes corren en la Mac (por ejemplo, exportar a ONNX, escribir el pipeline, correr el `verificar.py` con datos grabados) y cuáles solo se leen, con las salidas reales del dueño. No se construye un simulador completo de la Jetson ni de la GPU. **[supuesto]**
7. **Cada estación se hace en dos sesiones: construir y correr.** Construir (kit, solución, página, con las salidas del equipo en `salida: null`) no necesita el equipo y se puede lanzar sin supervisión, como las fases de Arma. Correr es una sesión corta y nueva, con el dueño y el equipo prendido: se corre el kit de verdad, se arregla lo que no funcionó, se guardan las salidas y se publica. La razón es el límite de uso: construir una estación de IA Privada ya llenó una ventana de 5 horas sin tocar hardware, y una sesión con mucho contexto gasta en cada turno de espera (sección 6). Las estaciones 1 y 2 de cada rama son la excepción: dependen tanto del equipo real que se construyen con el dueño presente. **[supuesto; cambia la versión 1, donde cada fase era una sola sesión con el dueño]**
8. **Lo de explicar desde cero aplica completo**: cada concepto (VRAM, throttling, TensorRT, memoria unificada…) se define antes de usarse, con una analogía y el término en inglés junto al español.
9. **El modelo que viaja de la laptop a la Jetson es de tamaño real, no la MiniResNet del Dojo.** Con 44,230 parámetros y fotos de 32 × 32 (sección 1), en la laptop no hay nada que medir (ni VRAM, ni batch máximo, ni FP16: se entrena en segundos) y en la Jetson tampoco (es tan chica que FP32 contra FP16 no deja diferencia que medir). Las dos ramas usan **el modelo del caso de referencia del C01: una ResNet-50 con fotos de 224 × 224**, ajustada (*fine-tuning*) desde pesos preentrenados, que es justo el modelo para el que NVIDIA publica una cifra en la Jetson Nano (sección 5). Hace falta un dataset de fotos reales, chico y con licencia clara, que se elige en la fase 0 (sección 9, pregunta 6). El contrato de entrada y salida (nombres de los tensores, `labels.json`, la paridad del preprocesado) es el de la estación `c01-export`; la versión de opset no (sección 5). **[supuesto]**
10. **Qué cierra de IA Privada, sin forzarlo.** Las estaciones 7 y 8 se cierran corriendo **sus propios kits** en la laptop, en una fase aparte (sección 6): ya están escritas para esa tarjeta. La estación 3 **no** se llena con números de la laptop: se le agrega un recuadro de contraste («lo mismo, medido en una GPU de laptop de 6 GB») y sus salidas de la L40S siguen pendientes hasta que el dueño decida rentarla (sección 9, pregunta 7). Para no enseñar dos instalaciones distintas, las estaciones A1 y A2 dejan el equipo **exactamente** como lo piden IA Privada 7 y 8: WSL2 con Ubuntu 24.04, `mirrored` si se puede, `sshd` en el 2222, y Docker Engine dentro de WSL con el NVIDIA Container Toolkit (Docker Desktop queda como alternativa mencionada). Los dos caminos de Docker están documentados por Microsoft (<https://learn.microsoft.com/en-us/windows/wsl/tutorials/gpu-compute>); el driver de NVIDIA va solo en Windows, «Do not install any Linux display driver in WSL», y pide Windows 11 o Windows 10 21H2 en adelante (<https://docs.nvidia.com/cuda/wsl-user-guide/index.html>). **[supuesto]**

## 4. Rama A · «Tu GPU en casa»

**id:** `gpu-casa` · **entrenamiento:** «Tu GPU en casa» · **patrón:** `hibrido` (visión + LLM; «mixto» no existe en el esquema, sección 1) · **donde:** `propia` · **teoría:** IA Privada y Sensei (lecciones de VRAM, cuantización, serving).

**Resumen para la portada:** convertir una laptop gamer de hace unos años en el servidor de entrenamiento e inferencia de tu casa: saber qué le cabe, entrenar con ella, servir un LLM cuantizado, medirla de verdad (calor incluido) y usarla desde otra computadora.

**Caso de referencia [supuesto]:** *El laboratorio de la universidad.* Un profesor tiene una laptop gamer de 2020 y 30 estudiantes que necesitan practicar con un LLM y entrenar modelos chicos durante el semestre, sin pagar una API y sin rentar GPU. La pregunta del caso no es «cómo atiendo a 30» sino **«¿a cuántos atiende a la vez esta laptop, y qué hago con los demás?»**: con 6 GB, la cuenta que ya hizo IA Privada 7 da 2 conversaciones de 4,096 tokens a la vez **[código]**, así que la respuesta honesta puede ser una fila, turnos o un modelo más chico. Cifras a fijar en la fase 0, ya con la ficha del equipo (ejemplos: 30 estudiantes, 2 sesiones de 1.5 h por semana, ≤ 3 s al primer token para quien ya tiene turno, y que a los 20 min la laptop escriba al menos el 85 % de lo que escribía en el primer minuto). Servir y entrenar no van a la vez: comparten los mismos 6 GB (el LLM en clase, el entrenamiento de noche). Encaja con el curso que el dueño da en la universidad, pero el caso no lo nombra.

### El equipo y por qué importa el modelo exacto

Lo que el dueño puede tener. Revisado en la web el 2026-12-12; las fuentes van debajo de la tabla. La fase 0 dice cuál es.

| GPU de laptop | VRAM | Tensor Cores | Potencia (TGP) | Lo que cambia |
|---|---|---|---|---|
| RTX 2060 / 2060 Max-Q | 6 GB | sí | 80–90 W (la de abril de 2020, 115 W); Max-Q, 65 W | el caso base del plan |
| RTX 2070 / 2070 Max-Q, RTX 2080 / 2080 Max-Q | 8 GB | sí | 2070: 115 W (Max-Q, 80 W); 2080: 150 W o más (Max-Q, 80 W) | cabe un modelo un poco más grande |
| GTX 1660 Ti / 1660 Ti Max-Q | 6 GB | no | 80 W; Max-Q, 60 W | FP16 ahorra memoria pero no usa Tensor Cores; hay reportes de NaN en FP16 (abajo) |
| GTX 1650 / 1650 Ti (y sus Max-Q) | 4 GB | no | 50 W / 55 W; Max-Q, 30–35 W | solo modelos de ≤ ~2 B cuantizados; vLLM con el 4B casi seguro no cabe |
| **RTX 2050** | 4 GB | sí | 30–45 W | **no es Turing**: por dentro es un chip Ampere (GA107, el de la RTX 3050). Con ella, lo de BF16 y FlashAttention de abajo no aplica |

Fuentes y lo que no se pudo confirmar:
- VRAM de las RTX 2060, 2070 y 2080 de laptop: NVIDIA, <https://www.nvidia.com/en-gb/geforce/news/geforce-rtx-20-series-laptops/> («GeForce RTX 2060 GPUs, which feature 6GB of GDDR6 memory»). Tensor Cores, chip y TGP de cada una: Wikipedia (<https://en.wikipedia.org/wiki/GeForce_20_series>, <https://en.wikipedia.org/wiki/GeForce_16_series>), porque NVIDIA ya retiró las páginas de esas laptops. La serie 16 se describe ahí como la que omite «the Tensor (AI) and RT (ray tracing) cores exclusive to the 20 series». Las 2070 SUPER y 2080 SUPER de laptop (8 GB) **no se confirmaron** con una fuente.
- **Compute capability 7.5**: la tabla de NVIDIA (<https://developer.nvidia.com/cuda-gpus>) pone en 7.5 a las RTX 2060–2080 Ti y a la GTX 1650 Ti; las versiones de laptop, la GTX 1660 Ti y la GTX 1650 no aparecen. Para ellas, 7.5 se deduce de que el chip es Turing (TU106, TU116, TU117); lo confirma `nvidia-smi --query-gpu=compute_cap` en la fase 0.
- RTX 2050: GA107, 4 GB, según Wikipedia y lo que NVIDIA le dijo a AnandTech (<https://www.anandtech.com/show/17124>). Su compute capability (8.6) es deducida del chip, no publicada.
- Qué laptops HP las traían: OMEN 15 (GTX 1660 Ti 6 GB, RTX 2060 6 GB, RTX 2070 y 2080 Max-Q), Pavilion Gaming 15 (GTX 1650 4 GB, GTX 1660 Ti Max-Q 6 GB), Victus 16 (GTX 1650 4 GB) y Victus 15 (RTX 2050), de las fichas de HP (por ejemplo <https://support.hp.com/lv-en/document/c06362577>). Con «serie 20 o 16» en una HP, las opciones reales son 4 o 6 GB salvo una OMEN con 2070 u 2080 Max-Q.

Lo que cambia por ser **laptop** y no escritorio:
- **La potencia de la GPU depende del modelo de laptop, no solo del chip**: una RTX 2060 va de 65 W (Max-Q) a 115 W (la de 2020), y eso mueve el rendimiento (Wikipedia; la v1 decía «~65 a ~90 W»). NVIDIA no dice con esas palabras que la fije el fabricante; lo más cercano es «Performance will vary by laptop model; check with the manufacturer» y que el límite total lo reporta el firmware de la laptop (<https://download.nvidia.com/XFree86/Linux-x86_64/620.73.04/README/dynamicboost.html>). La potencia real de la laptop del dueño se lee o se mide en la estación 1.
- Una laptop baja la velocidad cuando se calienta (*thermal throttling*) mucho antes que una PC de escritorio: lo que rinde a los 10 s no es lo que rinde a los 10 min. **[por medir en la estación 7]**
- **`nvidia-smi -pl` (el límite de potencia) casi nunca se deja cambiar en una laptop**: no hay un documento de NVIDIA que lo diga; la documentación solo dice «Only on supported devices from Kepler family» (<https://docs.nvidia.com/deploy/nvidia-smi/index.html>), y en el foro de NVIDIA hay hilos de laptops con el error «Changing power management limit is not supported for GPU». Además, dentro de WSL2 NVIDIA no soporta cambiar estados (<https://docs.nvidia.com/cuda/wsl-user-guide/index.html>). La estación 7 lo intenta y escribe lo que pasó. **[evidencia de foros; por probar]**
- **Lo que `nvidia-smi` ve dentro de WSL2 es menos que en Linux**: la guía de NVIDIA dice «GPU utilization, active compute process are some queries that are not yet supported». No dice nada de temperatura ni de potencia, y en laptops la potencia a veces sale «N/A». La estación 7 necesita un plan B: leer desde Windows (`nvidia-smi.exe`) lo que WSL no dé. **[por probar en la estación 2]**
- Gráficos híbridos (*Optimus*: la Intel integrada + la NVIDIA): ni NVIDIA ni Microsoft dicen nada de laptops híbridas en sus guías de CUDA en WSL2. Lo esperado es que CUDA use la NVIDIA sin problema y que, como la pantalla la maneja la Intel, Windows ocupe poca VRAM de la NVIDIA. **[sin fuente; se mide en la estación 3]**

Lo que **no tiene** Turing y se vuelve lección (comprobado en el código de PyTorch y de vLLM 0.35.0):
- **BF16 nativo.** Trampa: `torch.cuda.is_bf16_supported()` responde `True` en Turing, porque por omisión cuenta la emulación; solo con `including_emulation=False` dice `False` (<https://github.com/pytorch/pytorch/blob/main/torch/cuda/__init__.py>). Se entrena en FP16 mixto con *loss scaling* (`GradScaler`). vLLM, con `--dtype auto`, baja solo un modelo BF16 a FP16 con un aviso, y si se le pide BF16 a mano se detiene con «Bfloat16 is only supported on GPUs with compute capability of at least 8.0» (`vllm/platforms/cuda.py`).
- **FlashAttention.** En vLLM 0.35.0 pide compute capability 8.0. **xFormers, el respaldo que usaba Turing, ya no existe en vLLM** (se quitó en noviembre de 2025), y FlashInfer está desactivado en Turing por un error («currently broken on SM75»). Lo que queda es el backend `TRITON_ATTN`, que no usa los Tensor Cores en Turing: un reporte abierto mide la lectura del prompt (*prefill*) en una T4 hasta 15 veces más lenta (<https://github.com/vllm-project/vllm/issues/60821>; el arreglo, <https://github.com/vllm-project/vllm/pull/55380>, sigue abierto). **vLLM corre en Turing, pero por su camino lento.** `llama.cpp`, en cambio, sí usa los Tensor Cores de Turing en su flash attention (`ggml-cuda/fattn.cu`). Esto cambia la estación 6 (abajo).
- En las GTX 16 (sin Tensor Cores), FP16 puede dar NaN: reporte de PyTorch con las GTX 1660 y 1660 Ti (<https://github.com/pytorch/pytorch/issues/58123>), atribuido a cuDNN y con reportes posteriores de que volvió. Si la tarjeta es una GTX 16, la estación 4 revisa los NaN y, si salen, se queda en FP32.

Lo que **sí** sigue funcionando hoy en Turing:
- **PyTorch**: la 2.15 (octubre de 2026) publica sus ruedas con CUDA 13.x, que cubren «Turing (7.5) through Blackwell»; las que perdieron soporte son Maxwell, Pascal y Volta (<https://dev-discuss.pytorch.org/t/notice-cuda-12-6-wheels-will-no-longer-be-published-from-pytorch-2-15-drops-maxwell-pascal-volta/3432>).
- **vLLM**: pide «compute capability 7.5 or higher (e.g., T4, RTX20xx…)» en su documentación de la versión 0.35.0, y su imagen de Docker se compila para 7.5. La última versión es la **0.35.0 (2026-12-08)**; IA Privada fija la 0.34.0 (2026-11-16), que también existe en Docker Hub. Solo Linux: en Windows, por WSL (<https://github.com/vllm-project/vllm/blob/v0.35.0/docs/getting_started/installation/gpu.md>). Sus imágenes traen CUDA 13 y piden un **driver de la rama 580 o más nueva**.
- **Drivers**: NVIDIA pasó Maxwell, Pascal y Volta a solo parches de seguridad en octubre de 2025; Turing sigue en la lista de tarjetas soportadas del driver actual (<https://download.nvidia.com/XFree86/Linux-x86_64/620.73.04/README/supportedchips.html>, que es la de Linux; la de Windows no se pudo abrir).
- **AWQ en vLLM**: sigue soportado y corre en Turing, aunque la biblioteca AutoAWQ está archivada desde 2025 (vLLM lo dice en su documentación y manda a `llm-compressor`). **GGUF en vLLM** es «highly experimental and under-optimized» y desde este ciclo vive en un plugin aparte (`vllm-gguf-plugin`): para GGUF se usa `llama.cpp`, no vLLM.

### Qué LLM cabe en 6 GB (cifras publicadas)

Tamaños de los pesos, de Hugging Face (2026-12-12):

| Modelo | Pesos | ¿Cabe en 6 GB? |
|---|---|---|
| `Qwen/Qwen3-4B` (BF16, que en Turing se carga como FP16) | 8.05 GB | **no** |
| `Qwen/Qwen3-4B-AWQ` (4 bits) | 2.67 GB | sí: es el que eligió IA Privada 7 (2.48 GiB de pesos + 1.42 GiB de KV cache con `--gpu-memory-utilization 0.9`) **[código]** |
| `Qwen/Qwen3-4B-GGUF`, Q4_K_M | 2.50 GB | sí, en `llama.cpp` |
| `Qwen/Qwen3-1.7B` (FP16) | 4.06 GB | justo; con contexto corto **[por medir]** |
| `Qwen/Qwen3-0.6B` (FP16) | 1.50 GB | sí, sobrado |

- No hay un `Qwen3-1.7B-AWQ` oficial (sí uno de la comunidad) ni un Q4_K_M oficial del 1.7B (el repositorio oficial solo trae Q8_0).
- **La escalera si el 4B en AWQ no cabe o deja poco KV cache**: 1.7B en FP16 → 0.6B en FP16, o el 4B en GGUF con `llama.cpp`.
- **El margen en WSL2 es angosto**: `--gpu-memory-utilization` es la fracción de **toda** la memoria de la GPU para esa instancia, y en vLLM 0.35.0 vale **1.0 por omisión** con la KV cache extensible y 0.92 sin ella (código de la v0.35.0, revisado en la fase A5; el «desde la 0.34» de la versión 2 no tenía fuente y se quitó en la revisión de A), así que en una laptop donde Windows ya ocupa algo hay que escribirlo siempre. No hay reportes publicados de vLLM en una RTX 2060 ni en una GTX 1660 Ti; en otras tarjetas de 6 GB con WSL2, uno necesitó 0.83 para arrancar y otro sugiere 0.7 con un contexto corto porque «the Windows desktop compositor reserves a portion of GPU memory» (propuestas sin fusionar en el repositorio de vLLM). **[por medir en la estación 6]**
- **Velocidad en `llama.cpp`** (tabla pública de `llama-bench` con Llama 2 7B Q4_0, <https://github.com/ggml-org/llama.cpp/discussions/15013>): no hay fila de la RTX 2060 de 6 GB. Las vecinas: RTX 2060 SUPER, 60 tokens/s al escribir y ≈ 1,420 al leer; GTX 1660 Ti de laptop, 46 y ≈ 520; GTX 1660, 41 y ≈ 149. Una RTX 2060 de laptop debería caer cerca de esas, y la del dueño sería la primera medición de esa tarjeta.

### Estaciones

| # | id | Título | Sale | Etapa de la T |
|---|---|---|---|---|
| 1 | `identifica` | ¿Qué GPU tengo y cuánto me cabe? | La ficha de tu equipo (`equipo.json`: modelo, VRAM, compute capability, driver, RAM, disco, versión de Windows), leída desde Windows sin instalar nada, y tu predicción de qué cabe | `orquestacion` |
| 2 | `entorno` | WSL2, Docker y la GPU dentro del contenedor | `nvidia-smi` respondiendo dentro de un contenedor, la conexión Mac → laptop por SSH, y 5 minutos de carga con la temperatura anotada | `contenedor` |
| 3 | `vram` | El presupuesto de VRAM | Tu predicción contra lo medido con la ResNet-50: lo que ya ocupa Windows, el contexto de CUDA, pesos, inferencia contra entrenamiento, y un OOM provocado a propósito y explicado | `modelo` |
| 4 | `entrenar` | Entrenar en tu GPU | La ResNet-50 ajustada en FP32 y en FP16 mixto: batch máximo, fotos por segundo, acumulación de gradientes, la comparación Mac contra laptop, y el modelo exportado a ONNX con su paridad | `modelo` |
| 5 | `cuantizar` | El LLM que sí cabe | El 4B que no cabe en FP16 y sí en 4 bits: AWQ en vLLM contra GGUF en `llama.cpp`, y el 1.7B en FP16; tokens/s, VRAM y calidad de cada uno, con una persona | `modelo` |
| 6 | `servir` | Servirlo bajo carga | vLLM ajustado (`--gpu-memory-utilization`, `--max-model-len`, `--max-num-seqs`) contra `llama.cpp` con varias personas a la vez: p95, cuántos atiende, y cuál de los dos se queda | `api` |
| 7 | `calor` | Calor y throttling | La curva de tokens/s contra minutos y temperatura, y la configuración que la mantiene estable | `monitoreo` |
| 8 | `red` | Tu GPU para toda la casa | La GPU servida por la red local detrás de un gateway, con métricas en Prometheus, usada desde la Mac, y que arranca sola | `orquestacion` |

Lo que cambió contra la versión 1, y por qué:
- **Etapas**: «Infra», «Entrenamiento» y «Rollout» no existen en la T; quedaron las seis válidas. La T no tiene una etapa de infraestructura: `identifica` va en `orquestacion` (dónde corre). **[supuesto]**
- **1 y 2**: la conexión por SSH pasó a la 2, porque el `sshd` vive en WSL y WSL se instala ahí. La 1 se hace desde PowerShell con `nvidia-smi` (viene con el driver), así que sirve a cualquiera sin instalar nada. La 2 suma una lectura corta de calor para no llegar a ciegas a la estación 4, que es la primera carga larga.
- **3**: se quedó con la memoria de visión (lo que se entrena en la 4). El KV cache pasó a la 6, donde vLLM lo reserva y donde ya existe la cuenta de `elegir.py`.
- **4**: «el clasificador del C01» es la ResNet-50 del caso de referencia, no la MiniResNet (decisión 3.9). *Gradient checkpointing* se cambió por acumulación de gradientes, que es lo que se usa cuando el batch no cabe en una red convolucional; el checkpointing queda como concepto. La exportación va con **opset 13 o menor**, porque es lo que entiende la Jetson (sección 5). **[por verificar en la fase: que el PyTorch de ese día todavía exporte a opset 13]**
- **5**: «el mismo LLM en tres formatos» no se puede en 6 GB: el 4B en FP16 pesa 8.05 GB. Ahora la estación compara dos cosas distintas y lo dice: el formato (FP16 contra 4 bits) y el motor (vLLM contra `llama.cpp`). La calidad se mide con el examen de IA Privada 2, sin rehacerlo. Incluye **una corrida de `llama-bench` con Llama 2 7B Q4_0**, igual a la de la tabla pública, para que la cifra sirva en Arma tu servidor.
- **6**: ya no da por hecho que vLLM gana. En Turing vLLM va por su camino lento (arriba), así que la estación mide los dos motores con la misma carga y **decide cuál usa la estación 8**. Si la tarjeta es de 4 GB, se va directo a `llama.cpp`.
- **8**: no reconstruye lo que ya existe. Reusa el gateway de IA Privada 4 (LiteLLM) y el Prometheus de IA Privada 7; lo nuevo es pasar del túnel de SSH a la red local (el modo `mirrored` o el reenvío de puerto, el firewall, el token), que WSL y el motor arranquen solos, y la carga del caso.

Qué cierra de otras partes (decisión 3.10):
- **IA Privada 7 y 8**: se corren sus propios kits en la laptop, en dos sesiones aparte después de la estación 6 (sección 6). No son parte de la estación 8 de esta rama.
- **IA Privada 3**: no se cierra. Recibe un recuadro con lo medido en la estación 6 («lo mismo en una GPU de laptop de 6 GB»), y una comparación útil: el simulador de esa estación (`vllm_dojo.py`) hace la cuenta de servilleta de una L40S; con la ficha de la laptop se puede ver qué tan cerca queda esa cuenta de una medición real. Sus salidas de la L40S siguen pendientes (sección 9, pregunta 7).
- **La 4 deja el modelo** (ONNX con opset ≤ 13, pesos, `labels.json` y la paridad del preprocesado) que la rama B lleva a la Jetson.
- **Arma tu servidor, simulador 02**: lo medido aquí es de una **RTX 2060 de laptop**, no de la de escritorio que usa el simulador (otra potencia y, en la Max-Q, otro ancho de banda de memoria). Entra como un dato más, con su etiqueta, junto al de la 2060 SUPER; no lo reemplaza. Se agrega allá en una fase propia (sección 6), con su texto en inglés (`en.json`).

## 5. Rama B · «IA en el borde»

**id:** `borde` · **entrenamiento:** «IA en el borde» · **patrón:** `edge` · **donde:** `jetson` · **teoría:** Sensei (edge, TensorRT) y Arma tu servidor (simulador 01 y 15).

**Resumen para la portada:** llevar un modelo de visión a una computadora del tamaño de una mano, sin internet: hacerlo caber en 4 GB que comparten CPU y GPU, convertirlo a TensorRT, leer una cámara en tiempo real, aguantar el calor, mandar solo eventos y actualizar el modelo en campo sin romper nada.

**Caso de referencia [supuesto]:** *La banda de empaque.* El marketplace del C01 abre una bodega: una cámara sobre la banda de empaque revisa que cada producto sea de la categoría de la orden antes de cerrar la caja. Sin internet confiable en la bodega, con una Jetson por banda. Usa el clasificador del caso C01 (la ResNet-50 que la rama A ajustó en la laptop; decisión 3.9). Cifras a fijar en la fase 0 (ejemplos: 1 producto cada ~1.5 s, ≥ 15 FPS de la cámara, ≤ 100 ms de la foto al veredicto, un día de eventos guardado si se cae la red). Son alcanzables en el papel: NVIDIA publicó 36 FPS para una ResNet-50 en esta Jetson (abajo), ≈ 28 ms por foto solo de inferencia; lo que falta medir es la captura y el preprocesado, que corren en la CPU.

### El equipo: Jetson Nano 4 GB

Revisado en la web el 2026-12-12. Lo que quedó sin fuente va marcado.

- **Hardware**: GPU Maxwell de 128 núcleos, CPU de 4 núcleos ARM Cortex-A57 a 1.43 GHz, 4 GB LPDDR4 de 64 bits a 25.6 GB/s, 5–10 W (<https://www.nvidia.com/en-us/autonomous-machines/embedded-systems/jetson-nano/product-development/>). Compute capability **5.3** (<https://developer.nvidia.com/cuda-legacy-gpus>; ya no aparece en la tabla actual). La memoria es una sola para CPU y GPU (memoria unificada): `tegrastats` reporta un solo total, ≈ 3,955 MB, y un swap comprimido en RAM (zram) de ≈ 2 GB por omisión.
- **Se quedó en JetPack 4.6.x y ya no recibe nada**: JetPack 5 y 6 no la soportan. La última versión es la **4.6.6 (L4T 32.7.6, noviembre de 2024)**, y NVIDIA la anunció como el final de la serie: «JetPack 4.6.6 marks the final release for JetPack 4 series», sin más parches ni críticos (<https://forums.developer.nvidia.com/t/announcing-end-of-life-for-nvidia-jetpack-4-with-the-release-of-jetpack-4-6-6/314301>). El módulo se sigue vendiendo hasta enero de 2027 (<https://developer.nvidia.com/embedded/lifecycle>). Esto es una lección del borde: los dispositivos se quedan años con la misma versión.
- **Versiones** (<https://developer.nvidia.com/embedded/jetpack-sdk-461>): Ubuntu 18.04, kernel 4.9, CUDA 10.2, cuDNN 8.2.1, **TensorRT 8.2.1**, OpenCV 4.1.1, DeepStream 6.0.1 como máximo. Ojo: el JetPack 4.6 a secas (L4T 32.6.1) trae TensorRT 8.0.1; el 8.2.1 llega con el 4.6.1. Python 3.6 por omisión **[sin fuente oficial; coincide con que las ruedas de NVIDIA son solo `cp36`]**.
- **PyTorch**: la última rueda de NVIDIA es la 1.10.0 («the final PyTorch release supporting Python 3.6», <https://forums.developer.nvidia.com/t/pytorch-for-jetson/72048>). Ultralytics mantiene una imagen para JetPack 4 con Python 3.8 y un PyTorch 1.11 propio (`ultralytics/ultralytics:latest-jetson-jetpack4`, <https://docs.ultralytics.com/guides/nvidia-jetson/>), pero **no publica FPS de esta Jetson**: sus cifras son de las Orin y la Thor. **El plan no instala PyTorch en la Jetson**: el modelo llega en ONNX y allá solo corre TensorRT (decisión de diseño que evita el problema).
- **ONNX: opset 13 como máximo.** «TensorRT 8.2 supports operators up to Opset 13» (<https://github.com/onnx/onnx-tensorrt/blob/8.2-GA/docs/operators.md>). La estación `c01-export` del Dojo usa opset 17 **[código]**: con ese archivo, el parser de la Jetson puede fallar. El ONNX que sale de la rama A va con opset ≤ 13.
- **El engine se construye en la Jetson, no en la Mac ni en la laptop**: «TensorRT engines are compatible only with the version of TensorRT used to build them» y «only compatible with the type of device where they were built» (<https://docs.nvidia.com/deeplearning/tensorrt/latest/inference-library/engine-compatibility.html>). Lo que viaja es el ONNX; el engine se compila allá (con `trtexec`, que en los hilos de NVIDIA aparece en `/usr/src/tensorrt/bin/`), y tarda minutos.
- **Sin INT8 por hardware**: lo dice personal de NVIDIA en su foro, «integrated Maxwell GPU, which doesn't support INT8 inference in hardware» (<https://forums.developer.nvidia.com/t/why-jetson-nano-not-support-int8/84060>). FP16 sí. La ganancia está en FP32 → FP16. No se encontró una fuente de qué imprime exactamente TensorRT ni de si un engine INT8 se puede construir de todos modos: la estación 2 lo prueba y lo escribe. **[por probar]**
- **Energía** (<https://docs.nvidia.com/jetson/archives/l4t-archived/l4t-3275/Tegra%20Linux%20Driver%20Package%20Development%20Guide/power_management_nano.html>): dos modos de `nvpmodel`. El 0, MAXN, es el de omisión: 10 W, 4 núcleos. El 1: 5 W, 2 núcleos y la GPU a 640 MHz en vez de 921. El sistema empieza a frenar a los 97 °C y se apaga a los 102 °C.
- **La fuente importa**: por micro-USB (5 V, 2 A) la tarjeta se puede quedar corta bajo carga y frenarse por bajo voltaje; con el conector de barril (5 V, 4 A) hay que poner el jumper J48 (<https://forums.developer.nvidia.com/t/power-supply-considerations-for-jetson-nano-developer-kit/71637>). Que el kit venga sin ventilador **no se pudo confirmar** en un documento de NVIDIA.
- **Cámaras**: la Raspberry Pi Camera v2 (IMX219) funciona de fábrica; la HQ (IMX477) se activa con `jetson-io` y NVIDIA avisa que en la Nano de 4 GB pide una modificación de hardware; la v1 (OV5647) y la Camera Module 3 (IMX708) no están soportadas por NVIDIA. Una cámara USB entra por `v4l2src`; las CSI, por `nvarguscamerasrc`; un video grabado se decodifica por hardware con `nvv4l2decoder` (<https://docs.nvidia.com/jetson/archives/l4t-archived/l4t-3275/Tegra%20Linux%20Driver%20Package%20Development%20Guide/accelerated_gstreamer.html>).
- **Contenedores**: en JetPack 4, CUDA, cuDNN y TensorRT **no vienen dentro de la imagen**: el runtime de NVIDIA los monta desde la Jetson al arrancar el contenedor (<https://nvidia.github.io/container-wiki/toolkit/jetson.html>: «mount, at runtime, these libraries from your host filesystem into your container»). Dos consecuencias: al construir la imagen en la Mac no se puede correr nada que toque la GPU, y el engine no puede ir dentro de la imagen (se construye en el primer arranque). Imágenes que hoy se bajan sin cuenta (comprobado el 2026-12-12; tamaños comprimidos): `nvcr.io/nvidia/l4t-base:r32.7.1` (≈ 246 MB), `l4t-pytorch:r32.7.1-pth1.10-py3` (≈ 795 MB), `l4t-ml:r32.7.1-py3` (≈ 1.83 GB) y `dustynv/jetson-inference:r32.7.1` (≈ 1.22 GB). La versión de Docker que trae JetPack 4.6 no se confirmó.
- **Construir en la Mac**: la Jetson es ARM64, como una Mac con Apple Silicon, así que `docker buildx build --platform linux/arm64` construye sin emulación. La documentación de Docker solo dice el caso contrario (lo que no es nativo va «under emulation» con QEMU y «can be much slower», <https://docs.docker.com/build/building/multi-platform/>); que lo nativo va directo se deduce. La Mac del dueño es Apple Silicon (un M4: lo dice `uname -m` en la Mac donde se hizo esta revisión), así que esto ya no queda por verificar. La imagen viaja con `docker save --platform linux/arm64 | gzip | ssh … docker load` (<https://docs.docker.com/reference/cli/docker/image/save/>). **[por probar en la estación 5: que el Docker viejo de la Jetson cargue una imagen hecha con el de hoy]**
- **`tegrastats`** da memoria, swap, uso de CPU, uso de GPU (`GR3D_FREQ`), temperaturas y potencia (el riel se llama `POM_5V_IN` o `VDD_IN` según la versión). `jtop` (jetson-stats) dice soportar todos los JetPack.

Cifras publicadas de esta Jetson (para saber qué esperar; la rama mide las suyas):

| Modelo | Entrada | FPS | Fuente |
|---|---|---|---|
| ResNet-50 | 224 × 224 | 36 | NVIDIA |
| MobileNet-v2 | 300 × 300 | 64 | NVIDIA |
| SSD MobileNet-V2 (detección) | 300 × 300 | 39 | NVIDIA |
| Tiny YOLO V3 | 416 × 416 | 25 | NVIDIA |
| Inception V4 | 299 × 299 | 11 | NVIDIA |
| YOLOv8n / YOLOv8s | no dice | 19 / 9 | comunidad (Qengineering) |

Las de NVIDIA: batch 1, FP16, TensorRT, con JetPack 4.2 (<https://developer.nvidia.com/blog/jetson-nano-ai-computing/>; la página de benchmarks que citaba la v1 ya solo muestra las Orin y la Thor). Son solo la inferencia, sin cámara ni preprocesado. Las de la comunidad: <https://github.com/Qengineering/YoloV8-TensorRT-Jetson_Nano>, en FP16.

**Un LLM no entra en esta rama, ni como demostración.** Lo único publicado es de la comunidad: compilar `llama.cpp` con CUDA 10.2 pide construir gcc 8.5 y una versión vieja o parchada, y con TinyLlama 1.1B en Q4 la GPU escribió ≈ 3.6 tokens/s contra ≈ 5 de la CPU sola (<https://gist.github.com/FlorSanders/2cf043f7161f52aa4b18fb3a1ab6022f>). La estación 1 lo cuenta en un párrafo, con esa fuente, y la rama sigue con visión.

### Estaciones

| # | id | Título | Sale | Etapa de la T |
|---|---|---|---|---|
| 1 | `conoce` | Conoce la caja | La Jetson arrancando sin escritorio, su ficha (JetPack, memoria libre, modo de energía, fuente, `tegrastats`) y la conexión Mac → Jetson por SSH | `orquestacion` |
| 2 | `tensorrt` | Del modelo al borde | La ResNet-50 en ONNX (opset ≤ 13) y su engine de TensorRT en FP32 y FP16 construido en la Jetson, con la tabla de exactitud contra latencia (y por qué INT8 no) | `modelo` |
| 3 | `camara` | La cámara en tiempo real | Una pipeline con GStreamer (captura → preprocesado → inferencia → veredicto) con FPS de punta a punta y cuánto se lleva cada parte; con video grabado si no hay cámara | `api` |
| 4 | `memoria` | 4 GB para todo | El presupuesto de memoria unificada (sistema + pipeline + modelo), el swap, y el modo de 5 W contra el de 10 W con su throttling | `monitoreo` |
| 5 | `contenedor` | Un contenedor ARM64 | La imagen construida en la Mac con `buildx` sobre `l4t-base`, que en la Jetson recibe la GPU del host y construye su engine al primer arranque | `contenedor` |
| 6 | `offline` | Sin internet | Eventos (no video) a la Mac, con una muestra chica de las fotos dudosas, un buffer local que aguanta un corte de red sin perder nada, y el arranque solo después de un corte de luz | `orquestacion` |
| 7 | `ota` | Actualizar en campo | El modelo nuevo (de la rama A) en dos ranuras, con *shadow mode*, *rollback* automático y el criterio para promoverlo | `orquestacion` |
| 8 | `vigila` | Vigilar lo que no ves | Métricas del dispositivo (temperatura, memoria, FPS) y el drift de las imágenes, visibles desde la Mac aunque la red se corte | `monitoreo` |

Lo que cambió contra la versión 1, y por qué:
- **1**: suma dejar la Jetson sin escritorio (`sudo systemctl set-default multi-user.target`), porque el escritorio compite por los mismos 4 GB con el engine que se construye en la 2. La primera configuración sin monitor se hace por el puerto micro-USB (consola serie) y por eso pide la fuente de barril (<https://developer.nvidia.com/embedded/learn/get-started-jetson-nano-devkit>). **[por verificar en la fase: qué imagen de microSD ofrece hoy NVIDIA, y que el kit no trae Wi-Fi, así que va por cable de red]**
- **2**: el engine se construye en la Jetson; el modelo es la ResNet-50 (decisión 3.9); el opset baja a 13. Los scripts que corren en la Jetson son para Python 3.6 y casi sin dependencias; `verificar.py` corre en la Mac y revisa lo que trae por SSH (sección 7).
- **4**: va después de la cámara a propósito: ya hay una pipeline completa que presupuestar. Etapa `monitoreo` (es medir el equipo) porque la T no tiene una de infraestructura. **[supuesto]**
- **5**: la versión 1 no decía que CUDA y TensorRT se montan desde el host ni que el engine no puede ir en la imagen. Eso es la lección de la estación.
- **6**: suma dos cosas que un dispositivo de campo necesita y que la versión 1 no tenía: volver solo después de un corte de luz, y mandar una muestra de fotos dudosas. Sin esa muestra, la estación 7 no tiene con qué reentrenar y la 8 no tiene con qué medir drift.
- **7**: las ranuras son del **modelo**, no del sistema. Lo que llega es el ONNX; la Jetson construye el engine nuevo **antes** de cambiar de ranura, y tener dos engines cargados para el *shadow mode* cuesta el doble de memoria: ahí se usa el presupuesto de la estación 4. Reusa las ideas de `c01-rollout` (sombra, criterio, vuelta atrás) sin Kubernetes.
- **8**: en un dispositivo que se queda sin red, Prometheus no puede ir a preguntarle (*pull*): las métricas viajan por el mismo buffer de la estación 6 (*push*) y la Mac las guarda.

Qué cierra de otras partes:
- **La 7 cierra el lazo** con la rama A: las fotos dudosas de la 6 vuelven a la laptop, se reentrena con el kit de la estación 4 de la rama A, y el modelo nuevo llega a la Jetson y se promueve o se regresa.
- **La 2 y la 3 dan cifras reales** para contrastar con el simulador 15 «Visión en tiempo real» de Arma tu servidor (que usa equipos más grandes) y con los 36 FPS que publica NVIDIA; se enlazan, no se mezclan. En el simulador 01 va una nota de contraste: la Nano original no es la Orin Nano Super de ese simulador.
- **La rama B puede empezar antes de que exista el modelo de la rama A**: para convertir a TensorRT y medir FPS sirve una ResNet-50 con los pesos públicos de ImageNet; el modelo ajustado solo hace falta para la tabla de exactitud. Sirve si el dueño quiere alternar ramas.

## 6. Fases

Cada estación se hace en **dos sesiones** (decisión 3.7):

- **Construir** (sin el equipo; se puede lanzar sin supervisión): kit + solución + `content/estaciones/<rama>-<id>.json`, con los comandos del equipo en `salida: null`, lo que corre en la Mac probado, revisión de hechos, merge a `main` y push (Vercel conectado a Git), verificar en vivo y «## Fase N: lo que quedó» en este documento. La página sale con sus salidas del equipo marcadas como pendientes, igual que hoy IA Privada 3, 7 y 8.
- **Correr** (con el dueño y el equipo prendido; sesión nueva y corta): correr el kit de verdad, arreglar lo que no funcionó, guardar las salidas en `salidas-reales/`, llenar la página, publicar y anotar lo que quedó.

Por qué dos: construir una estación de IA Privada ya llenó una ventana de 5 horas sin tocar hardware (estaciones 7 y 8, `docs/plan-ia-privada.md`, sección 7) **[código]**, y en una sesión con mucho contexto cada turno de espera cuesta. Así la parte cara no espera a nadie y la parte que espera es barata. Las estaciones 1 y 2 de cada rama se hacen en una sola sesión con el dueño, porque casi todo su contenido depende del equipo real.

| Fase | Qué | Con el dueño |
|---|---|---|
| **0** | Declarar las dos ramas en `ramas.json` (todas las estaciones «próximamente»), los valores nuevos de `donde` en sus dos niveles, los casos con sus cifras, la portada y el tablero. **Identificar los equipos** (abajo) y anotar aquí qué son. Elegir el dataset (pregunta 6). | Sí, al inicio: la laptop prendida; la Jetson solo si ya arranca |
| A1 | Estación `identifica` | Sí |
| A2 | Estación `entorno` (incluye actualizar el driver y reiniciar) | Sí |
| A3 – A6 | Estaciones `vram`, `entrenar`, `cuantizar`, `servir`: construir y luego correr, cada una | Solo al correr |
| Cierre de IA Privada 7 | Correr en la laptop la ruta «tu propia GPU» de la estación 7 de IA Privada, tal como está escrita, y llenar sus salidas | Sí |
| Cierre de IA Privada 8 | Lo mismo con la estación 8: empacar la variante de GPU en la Mac (≈ 13.7 GB), llevarla en un disco e instalarla en la laptop | Sí |
| A7, A8 | Estaciones `calor` y `red`: construir y luego correr, cada una | Solo al correr |
| Revisión final de la rama A | Hechos, claridad y enlaces de las 8 estaciones; el recuadro de contraste en IA Privada 3 | No |
| B1 | Estación `conoce` (incluye grabar la microSD si hace falta) | Sí |
| B2 | Estación `tensorrt` (usa el modelo de A4, o una ResNet-50 de ImageNet si A4 no está) | Sí |
| B3 – B8 | Estaciones `camara`, `memoria`, `contenedor`, `offline`, `ota`, `vigila`: construir y luego correr, cada una. La `ota` pide los dos equipos al correr | Solo al correr |
| Revisión final de la rama B | Hechos, claridad y enlaces de las 8 estaciones | No |
| Cifras a Arma tu servidor | El dato de la RTX 2060 de laptop en el simulador 02 y la nota de contraste en el 01, en español y en inglés (`en.json`) | No |

Son **≈ 34 sesiones** en vez de las 18 de la versión 1: 15 construyen o revisan sin el dueño, 12 son corridas cortas con él, y 7 son sesiones completas con él (la fase 0, A1, A2, B1, B2 y los dos cierres de IA Privada).

Orden: 0 → A1 … A6 → los dos cierres de IA Privada → A7, A8 → revisión de A → B1 … B8 → revisión de B → cifras a Arma. Los cierres van después de la estación 6 porque para entonces ya se sabe cómo se porta vLLM en esa tarjeta. La rama B puede empezar antes (sección 5), si el dueño prefiere alternar. Construir la estación N + 1 no espera a correr la N, salvo cuando su contenido depende de lo medido (la 6 de la rama A decide el motor de la 8).

**La identificación de la fase 0** no es de 10 minutos si la Jetson lleva tiempo guardada (hay que bajar su imagen y grabar la microSD: eso es de la estación B1). En la fase 0 basta con:
- Laptop, en PowerShell, sin instalar nada: `nvidia-smi --query-gpu=name,memory.total,compute_cap,driver_version --format=csv`, la versión de Windows (`winver`), la RAM y el disco libre. Con eso se sabe la fila de la tabla de la sección 4, si hay modo `mirrored` (Windows 11 22H2 o más nuevo), si hay que actualizar el driver (rama 580 o más nueva) y si cabe lo que se va a bajar (≈ 25–30 GB entre la imagen de vLLM, los modelos y el paquete de IA Privada 8).
- Jetson: leer la etiqueta de la tarjeta, contar los conectores de cámara (uno o dos) y decir qué fuente, qué microSD y qué cámara hay. Si arranca: `cat /etc/nv_tegra_release`.

Tamaño: cada sesión debe caber en una ventana de 5 horas. Las más pesadas, aun partidas: `cuantizar` y `servir` de la rama A (dos motores, descargas de varios GB), el cierre de IA Privada 8 (un paquete de ≈ 13.7 GB que se construye con emulación y viaja en disco) y `ota` de la rama B (los dos equipos). Si al construir una de esas se pasa del 60 % de la ventana, se corta ahí y se anota en «lo que quedó».

## 7. Pruebas

- `verificar.py` en cada kit, con sus modos de siempre (`mundo`, el de la estación y `solucion`), probado contra la solución.
- La parte que corre en la Mac (decisión 3.6) se prueba sin el equipo. Para eso cada kit trae **muestras con la forma de la salida real** (como `mundo/nvidia/*.csv` en IA Privada 7): líneas de `nvidia-smi` de varias tarjetas, y registros de `tegrastats` y de `trtexec` para la Jetson. Se marcan como muestras hasta que la corrida real las reemplace.
- **`verificar.py` corre en la Mac**, también en las estaciones de la Jetson: se conecta por SSH, trae los archivos y los revisa. En la Jetson solo corren scripts para **Python 3.6** y casi sin dependencias (nada de `dataclasses`, ni de sintaxis de 3.8 en adelante); se revisan en la Mac con un Python 3.6 en Docker antes de ir al equipo.
- La parte real se corre con el dueño; sus salidas se guardan en el kit (`salidas-reales/`, con fecha y la ficha del equipo) y la página las muestra como medidas.
- Revisión de hechos por estación contra documentación oficial (NVIDIA, vLLM, Docker, Microsoft para WSL2), con la versión de cada herramienta escrita. Las cifras de esta revisión (sección 4 y 5) tienen fecha del 2026-12-12: vLLM saca versión cada pocas semanas, así que lo de Turing se vuelve a mirar al construir la estación 6.

## 8. Riesgos

1. **La GPU no es una 2060 o tiene menos VRAM.** Mitigado por diseño: la estación 1 manda, y la tabla de la sección 4 dice qué cambia. Los dos casos que más mueven el plan: una de **4 GB** (GTX 1650 o RTX 2050), donde vLLM con el 4B casi seguro no cabe y la estación 6 se hace con `llama.cpp` y un modelo más chico; y una **RTX 2050**, que es Ampere y deja sin efecto las lecciones de BF16 y FlashAttention. **[se sabe en la fase 0]**
2. **vLLM en Turing va por su camino lento.** Sigue soportado (7.5 es el mínimo en la 0.35.0), pero sin xFormers ni FlashInfer queda un backend que no usa los Tensor Cores, con reportes abiertos de lectura del prompt muy lenta y de fallas en Turing. Puede que en esta tarjeta gane `llama.cpp`. Mitigado: la estación 6 compara los dos y decide; el plan no depende de que gane vLLM. Si un arreglo llega en una versión nueva, se mide con esa y se dice cuál.
3. **La memoria no alcanza en vLLM con WSL2.** Los reportes de 6 GB muestran un margen angosto. Mitigado: la escalera de modelos de la sección 4 y `--gpu-memory-utilization` siempre escrito.
4. **La laptop tiene poca RAM o poco disco.** WSL2 toma por omisión la mitad de la RAM de Windows (<https://learn.microsoft.com/en-us/windows/wsl/wsl-config>): con 8 GB quedan 4 para Docker y vLLM, y la imagen de vLLM pesa ≈ 10 GB. La fase 0 lo mide; si no alcanza, se sube el límite en `.wslconfig` o se usa `pip` en vez de la imagen.
5. **La laptop tiene Windows 10.** Sin modo `mirrored` (queda el reenvío de puerto), con partes de la configuración de WSL que Microsoft marca como solo de Windows 11, y fuera de soporte desde el 2025-10-14. WSL2 sí corre en las ediciones Home. **[se sabe en la fase 0; pregunta 8]**
6. **La Jetson Nano está fuera de soporte**: JetPack 4 terminó en noviembre de 2024. Sus imágenes todavía se bajan sin cuenta (comprobado el 2026-12-12), pero pueden desaparecer: el kit fija cada imagen por su digest, dice de dónde salió, y el dueño guarda una copia (`docker save`).
7. **El mundo de 2019 dentro de la Jetson**: Python 3.6, opset 13, sin PyTorch moderno. Mitigado: allá solo corre TensorRT, el ONNX se hace fuera, y los scripts se prueban contra Python 3.6 antes (sección 7). Queda un riesgo: que el PyTorch de hoy ya no exporte a opset 13; si pasa, se convierte el archivo hacia abajo o se exporta con una versión anterior fijada en el kit.
8. **Fuente y microSD de la Jetson.** Con la fuente de micro-USB la tarjeta se puede frenar bajo carga, y una microSD se puede dañar con cortes de luz. La estación 1 revisa la fuente; la 6 trata el corte de luz.
9. **El calor de la laptop** puede volver lentas o inestables las corridas largas. La estación 2 deja una primera lectura y la 7 lo convierte en tema; entre tanto, equipo ventilado, conectado a la corriente y corridas cortas.
10. **FP16 con NaN si la tarjeta es una GTX 16.** La estación 4 lo revisa y se queda en FP32 si aparece.
11. **Pocos usuarios tienen una Jetson Nano.** La rama B debe leerse bien sin el equipo (decisión 3.6) y señalar qué cambia en una Orin Nano.
12. **Seguridad en la red de casa.** La estación 8 de la rama A y la 6 de la rama B abren puertos: solo en la red local, con token, y la página dice que no se expone a internet. La Jetson, sin la contraseña de fábrica y con llave de SSH.
13. **Son muchas sesiones** (≈ 34) y más de la mitad piden al dueño con el equipo prendido. Si se alarga, cada rama sirve sola y la rama A deja valor desde su estación 6 (los cierres de IA Privada).

## 9. Preguntas para el dueño

1. ¿Dos ramas separadas (recomendado) o una sola rama de 16 estaciones?
2. ¿Puesto de control en la Mac por SSH (recomendado) o Claude Code dentro de WSL2 en la laptop?
3. ¿Los casos de referencia (el laboratorio de la universidad y la banda de empaque) te sirven, o prefieres otros?
4. ¿Tienes cámara para la Jetson (CSI tipo Raspberry Pi o USB)? Si no, la estación B3 usa video grabado. Si es de Raspberry Pi, ¿cuál? La v2 funciona de fábrica; la v1 y la Camera Module 3 no.
5. ¿Empezamos por la rama A completa o alternamos A y B después de A4?

Agregadas por la revisión del 2026-12-12:

6. **¿Con qué fotos se entrena el modelo que viaja a la Jetson?** El del Dojo (Fashion-MNIST, 32 × 32) no sirve aquí (decisión 3.9). Opciones: (a) un dataset público chico de fotos reales con licencia clara, que se elige en la fase 0; (b) fotos tuyas de 5 a 10 objetos de casa, tomadas con la cámara de la Jetson, que hacen que la cámara en vivo y el reentrenamiento tengan sentido pero piden tomarlas; (c) las dos: (a) para entrenar en la laptop y (b) para la cámara y el lazo de reentrenamiento.
7. **IA Privada 3**: sus salidas pendientes son de una L40S rentada y la laptop no las puede llenar. ¿La dejamos con un recuadro de contraste medido en la laptop, o quieres además rentar la L40S una vez (el kit estima ≈ 36 min) para cerrarla?
8. **Si la laptop tiene Windows 10**: ¿la actualizas a Windows 11 o seguimos en Windows 10 con el reenvío de puerto?
9. **¿La laptop es de uso diario?** Las fases le instalan WSL2 y Docker, le actualizan el driver de NVIDIA, le bajan ≈ 25–30 GB y la dejan prendida y conectada por ratos largos (en la estación de calor, a propósito hasta que se caliente).
10. **De la Jetson, ¿qué tienes a la mano?** Fuente de barril de 5 V y 4 A con su jumper (o solo la de micro-USB), ventilador, microSD (de cuántos GB), cable de red o adaptador de Wi-Fi, y si la tarjeta tiene uno o dos conectores de cámara.
11. **¿Te sirve partir cada estación en construir (sin ti) y correr (contigo)?** Son ≈ 34 sesiones en vez de 18, pero solo 19 te piden presente y 12 de esas son cortas. La alternativa es una sesión larga contigo por estación, con el riesgo de no caber en una ventana de 5 horas.

Lo que contestó el dueño (2026-12-12):

- **Pregunta 6, el dataset: uno público** (opción a). Se elige en la fase 0: fotos reales, chico, con licencia clara.
- **Pregunta 9, la laptop: no se usa a diario**, lleva mucho tiempo guardada. Se puede instalar y calentar lo que haga falta. Por llevar tanto tiempo apagada, la fase 0 revisa antes que nada las actualizaciones de Windows, la batería y el cargador.
- **Pregunta 10, la Jetson: tiene todo, y de hecho es un JetBot** (un robot armado sobre la Jetson Nano: chasis, motores, batería y cámara CSI). La fase 0 anota qué kit de JetBot es, qué cámara trae y cómo se alimenta (batería o fuente de barril). La rama B no se vuelve de robótica: la cámara del JetBot es la de la estación B3. **[por verificar el kit en la fase 0]**
- **Pregunta 7, IA Privada 3: se deja como está por ahora**: recuadro de contraste medido en la laptop, sin rentar la L40S.
- **Las preguntas 1, 2, 3, 5, 8 y 11 no se contestaron**: con «arráncate con las fases» se toma la recomendación del plan. Dos ramas separadas; puesto de control en la Mac por SSH; los casos tal como están; la rama A completa primero; Windows 10 u 11 se ve en la fase 0; cada estación en construir y correr. La pregunta 4 la contesta el JetBot (trae cámara CSI).

## 10. Lo que queda fuera

- Comprar o rentar equipo, y precios.
- Entrenar LLMs, LoRA incluido: es una decisión de alcance. **[supuesto: la versión 1 decía que en 4–8 GB «no da para algo útil»; no se comprobó, y con modelos de 2 B o menos probablemente sí cabe. Se puede proponer como rama futura.]**
- Un LLM en la Jetson Nano (sección 5).
- Jetson Orin: se menciona como «lo que cambia» en cada estación de la rama B, sin estaciones propias.
- Un simulador completo de la GPU o de la Jetson para quien no tenga el equipo.
- Cerrar las salidas de la L40S de IA Privada 3 (pregunta 7).

## Revisión (2026-12-12)

Revisión de la versión 1 (commit 5f46da2) contra el código del repo y contra la web, antes de la fase 0. Cuatro búsquedas con fuentes abiertas ese día (GPUs Turing de laptop y PyTorch; vLLM 0.35.0 leído en su código; WSL2, Docker y buildx; Jetson Nano). Cada fuente quedó junto a su dato, en las secciones 1, 4 y 5. No se contestó ninguna pregunta de la sección 9; se agregaron seis.

### Lo que cambió, de mayor a menor gravedad

1. **El modelo que viajaba entre las ramas no servía para ninguna de las dos** (decisión 3.9). «El clasificador del C01» en el Dojo es una MiniResNet de 44,230 parámetros con fotos de 32 × 32, que se entrena en ≈ 25 s en la CPU de la Mac. Con ella no hay VRAM, batch ni FP16 que medir en la laptop, ni FPS que medir en la Jetson. Ahora es la ResNet-50 del caso de referencia, con fotos de 224 × 224, que además es el modelo con cifra publicada en la Jetson Nano (36 FPS). Abre una pregunta al dueño: con qué fotos.
2. **Lo que se cierra de IA Privada estaba mal repartido** (decisión 3.10; secciones 1, 4 y 6). La estación 3 no se puede llenar con la laptop: sus salidas pendientes son de una L40S con un modelo de 19.3 GB. La 7 y la 8, en cambio, ya traen escrita la ruta para una RTX 2060 de 6 GB y se cierran corriendo sus propios kits, en dos sesiones aparte, no dentro de las estaciones 6 y 8 de la rama nueva. Las estaciones 1 y 2 de la rama A dejan la laptop como esas dos la piden.
3. **La estación 5 de la rama A era imposible como estaba**: «el mismo LLM en FP16, AWQ y GGUF» no cabe, porque un 4B en FP16 pesa 8.05 GB. Rediseñada: el 4B en 4 bits con dos motores, y FP16 solo con el 1.7B.
4. **vLLM en Turing: sigue soportado, pero cambió por dentro** (sección 4, riesgo 2). El mínimo es compute capability 7.5 y la 0.35.0 lo cumple. Pero xFormers, el respaldo que la versión 1 daba por hecho, se quitó; FlashInfer está desactivado en Turing por un error; queda un backend que no usa los Tensor Cores, con reportes abiertos de lentitud y de fallas. La estación 6 ya no da por hecho que vLLM gana: lo compara con `llama.cpp` y decide. Además, `--gpu-memory-utilization` vale 1.0 por omisión en la 0.35.0 con la KV cache extensible (0.92 sin ella; corregido en la revisión de A), y GGUF salió de vLLM a un plugin.
5. **Las etapas y el patrón de las tablas no existían en el esquema** (secciones 1, 4 y 5): «Infra», «Entrenamiento», «Rollout» y el patrón «mixto» habrían hecho fallar la validación de `ramas.json`. Quedaron las seis etapas válidas y los patrones `hibrido` y `edge`. También faltaba decir que `donde` vive en dos niveles del código.
6. **Tres cosas de la Jetson que rompían estaciones** (sección 5): TensorRT 8.2 entiende hasta el opset 13 y el Dojo exporta con el 17; el engine solo sirve en el equipo y la versión donde se construyó, así que se construye en la Jetson; y en JetPack 4 los contenedores reciben CUDA y TensorRT del host, así que ni se puede usar la GPU al construir la imagen en la Mac ni meter el engine en ella.
7. **Las fases** (decisión 3.7, sección 6): cada estación se parte en construir (sin el dueño) y correr (con él), porque construir una estación ya llena una ventana de 5 horas. Los cierres de IA Privada, las dos revisiones finales y las cifras para Arma son sesiones propias. La identificación de la fase 0 dejó de ser «10 minutos con los dos equipos». Son ≈ 34 sesiones en vez de 18.
8. **El puesto de control por SSH tenía tres huecos** (decisión 3.3): la red de WSL2 es NAT y no se ve desde la Mac sin el modo `mirrored` (solo Windows 11 22H2 o más nuevo) o un reenvío; WSL se apaga solo cuando queda ocioso; y el `sshd` vive en WSL, así que la conexión pasó de la estación 1 a la 2.
9. **Datos corregidos**:
   - La potencia de una RTX 2060 de laptop va de 65 a 115 W, no de ~65 a ~90.
   - La RTX 2050 de laptop no es Turing sino Ampere: se agregó a la tabla como la excepción.
   - `torch.cuda.is_bf16_supported()` responde `True` en Turing (cuenta la emulación): la lección sigue, pero la trampa se dice.
   - El JetPack 4.6 a secas trae TensorRT 8.0.1; el 8.2.1 llega con el 4.6.1. La última es la 4.6.6 y es el final de la serie.
   - La página de benchmarks de NVIDIA para la Nano ya no tiene sus cifras; están en el blog de lanzamiento.
   - De INT8 solo se sostiene «sin soporte por hardware»; lo de «TensorRT lo reporta como no disponible» no tiene fuente.
   - «A 10 W pide un ventilador» no tiene fuente: lo documentado es que frena a los 97 °C y que la fuente de micro-USB se queda corta.
   - Un LLM en la Jetson Nano pasó de «demostración opcional» a fuera: lo publicado dice que con la GPU va más lento que con la CPU.
   - El simulador 01 de Arma usa una Orin Nano Super, y el 02 la RTX 2060 de escritorio con la velocidad de una 2060 SUPER: lo que mida la laptop entra como un dato aparte.
10. **Agregados de diseño menores**: una lectura de calor en la estación 2 de la rama A; una corrida de `llama-bench` comparable con la tabla pública; en la rama B, la Jetson sin escritorio desde la estación 1, la muestra de fotos dudosas y el arranque solo en la 6, el engine que se construye antes de cambiar de ranura en la 7, y las métricas por *push* en la 8; `verificar.py` en la Mac y scripts para Python 3.6 en la Jetson; el texto en inglés al llevar cifras a Arma; el caso de la rama A pregunta a cuántos atiende la laptop en vez de prometer 30.

### Lo que se sostuvo

VRAM y Tensor Cores de la tabla; compute capability 7.5 (publicada para las de escritorio); BF16 y FlashAttention como límites de Turing; PyTorch 2.15 y los drivers actuales siguen con Turing; vLLM solo en Linux y por WSL en Windows; el driver solo en Windows y ninguno dentro de WSL; Docker con GPU en WSL2 por sus dos caminos; las versiones de JetPack 4.6.1 en adelante; los dos modos de energía; la Mac del dueño es Apple Silicon (M4), así que construye ARM64 sin emulación.

### Lo que no se pudo verificar

- **Qué GPU, cuánta VRAM, qué Windows, cuánta RAM y disco tiene la laptop**, y qué accesorios tiene la Jetson: es de la fase 0.
- VRAM de las RTX 2070 SUPER y 2080 SUPER de laptop, y la compute capability de las versiones de laptop y de la RTX 2050: deducidas del chip, no publicadas por NVIDIA.
- Tensor Cores y potencias de las GPUs de laptop: solo en Wikipedia, porque NVIDIA retiró esas páginas. Que la potencia la fije el fabricante de la laptop: sin una frase de NVIDIA que lo diga.
- `nvidia-smi -pl` en laptops: solo hilos del foro, sin respuesta de NVIDIA. Si `nvidia-smi` da temperatura y potencia dentro de WSL2: la guía no lo dice.
- Gráficos híbridos (Optimus) con CUDA en WSL2, y cuánta VRAM ocupa Windows: sin fuente oficial.
- Que FP16 «gana mucho menos» sin Tensor Cores: razonable, sin fuente. Sí hay reporte de NaN.
- Cuánto ocupa vLLM además de los pesos y el KV cache: no está documentado; se mide.
- Ningún reporte publicado de vLLM en una RTX 2060 o una GTX 1660 Ti, ni fila de la RTX 2060 de 6 GB en la tabla de `llama.cpp`.
- La lista de tarjetas soportadas del driver de Windows (se leyó la de Linux).
- De la Jetson: Python 3.6.9 por omisión, la versión de Docker de JetPack 4.6, si el kit trae ventilador o Wi-Fi, cuánta memoria queda libre sin escritorio, qué imprime TensorRT sobre INT8 y si un engine INT8 se puede construir, cómo distinguir las dos versiones de la tarjeta en un documento de NVIDIA (solo foro: dos conectores de cámara es la B01), y qué imagen de microSD ofrece hoy NVIDIA.
- Que Docker construya ARM64 «sin emulación» en Apple Silicon: la documentación solo describe el caso emulado.
- Que el PyTorch actual exporte todavía a opset 13, y que el Docker de la Jetson cargue una imagen hecha con el Docker de hoy: se prueban en su fase.
- Mantener la laptop despierta con la tapa cerrada: nada oficial de Microsoft.
- Cifras de entrenamiento de una ResNet-50 en una RTX 2060 (fotos por segundo, batch máximo): no se encontró una publicada; sale de la estación 4.

## Fase 0: lo que quedó (2026-12-12)

**Los equipos no se identificaron.** El dueño no tuvo tiempo de prender la laptop, y el JetBot tampoco se revisó. La identificación pasa al inicio de **A1** (la laptop: los comandos de la sección 6 más `power.limit,power.max_limit`, que dan la potencia; las actualizaciones de Windows y los watts del cargador) y de **B1** (el JetBot: qué kit es, la cámara, cómo se alimenta, la microSD, uno o dos conectores de cámara y `cat /etc/nv_tegra_release`). La fila de la tabla de la sección 4, si hay modo `mirrored`, el driver y el espacio en disco se deciden ahí.

**Dato nuevo: la laptop no tiene batería.** El dueño se la quitó y solo funciona conectada. Lo de revisar la batería ya no aplica. Dos consecuencias para el plan:
- Un corte de luz la apaga sin aviso. La estación A8 (que WSL y el motor arranquen solos) se vuelve necesaria, no opcional, y el riesgo 9 suma «corridas largas que se pierden con un corte».
- Algunas laptops bajan la potencia de la GPU o de la CPU cuando no tienen batería. No se buscó si las HP lo hacen. **[por medir en A1, con `power.limit`, y en A7]**

**El caso de la rama A ya trae su propio equipo.** La laptop del laboratorio es una RTX 2060 de 6 GB, y de ahí salen las cifras del caso (2 conversaciones de 4,096 tokens, la cuenta de IA Privada 7). Lo que mida el dueño va en la segunda escala, «En tu equipo» (`escala_dojo`). Si su tarjeta resulta de 4 GB u otra, el caso no cambia: cambia esa escala, y la tabla de la sección 4 dice qué más cambia.

**El dataset (pregunta 6, opción a): el Grocery Store Dataset** (M. Klasson, C. Zhang y H. Kjellström, «A Hierarchical Grocery Store Image Dataset with Visual and Semantic Labels», WACV 2019; <https://github.com/marcusklasson/GroceryStoreDataset>).
- **Licencia: MIT**, «Copyright (c) 2019 Marcus Klasson». Se leyó en el `LICENSE` del repositorio original el 2026-12-12. Permite el uso comercial. Si una página muestra fotos, va el aviso de copyright con un enlace al `LICENSE`.
- **Son fotos reales tomadas por los autores**: «All natural images was taken with a smartphone camera in different grocery stores» (el `README`). **Se excluye la carpeta de *iconic images***, porque esas las bajaron los autores de terceros («we have downloaded an iconic image»).
- **Tamaño**: 5,421 fotos de 81 clases finas y 42 gruesas. Se cuentan desde el árbol del repositorio: 2,640 de entrenamiento, 296 de validación y 2,485 de prueba. Las fotos miden 348 × 348 según la revisión. **[por confirmar en A4]** El zip de GitHub pesa ≈ 124 MB y se baja sin cuenta.
- **Las clases que se usan: 13 gruesas, todas con 108 fotos o más (3,486 en total).**
  - Empaques: Juice 495, Yoghurt 373, Milk 372, Soy-Milk 118, Soyghurt 108.
  - Fruta: Apple 576, Melon 327, Pear 229, Satsumas 143, Orange 118.
  - Verdura: Pepper 237, Tomato 235, Potato 155.
- **Por qué este**: son fotos de producto a mano y con fondos variados, que se parecen más a una cámara sobre una banda que las fotos de catálogo con fondo blanco. Trae pares que se confunden (leche contra leche de soya, naranja contra mandarina), que es justo la pregunta de la banda.
- **Los que se descartaron**:
  - Freiburg Groceries y Products-10K: solo investigación o uso no comercial.
  - Imagenette: hereda los términos de ImageNet.
  - Caltech-101 y Caltech-256: fotos de Google Images de terceros, y su lado corto es menor a 224.
  - Fashion Product Images: fotos sacadas de una tienda, y solo se baja con cuenta de Kaggle.
  - Fruits-360: fotos de 100 × 100 sobre fondo blanco.
  - Amazon Berkeley Objects queda como plan B: tiene licencia CC BY 4.0 y Amazon es dueña de las fotos, pero llegan a 256 px como máximo y hay que elegir los tipos de producto en sus metadatos.
- **Por eso cambió el caso de la rama B**: la bodega es de **un súper en línea**, no del marketplace de segunda mano del C01, porque ahí no se venden leche ni manzanas. El modelo sigue siendo una ResNet-50 a 224 × 224, la arquitectura del caso de clasificación.

**Lo declarado en el Dojo** (`apps/taller-ai`):
- `content/ramas.json`: las ramas `gpu-casa` y `borde`. Cada una trae sus 8 estaciones «próximamente» con las etapas de las secciones 4 y 5 (todas válidas), los patrones `hibrido` y `edge`, su caso con cifras, `construyes`, `cambia`, `compara`, `teoria` y dos campos nuevos: `escala_dojo` («En tu equipo») y `sin_equipo` (qué hacer sin ese equipo: `texto` en la página de la rama y `corto` en la tarjeta de la portada).
- **Los valores nuevos de `donde` (`propia`, `jetson`), en sus dos niveles**:
  - El nivel de la estación: `DONDE` vive ahora solo en `tools/lineas.mjs` y `tools/dojo.mjs` lo importa, así que ya no está repetido. Sus colores son las clases `.d-donde-propia` y `.d-donde-jetson` de `site/dojo.css`.
  - El nivel del comando: `tools/schema.mjs`. En `dojo.mjs`, un comando `propia` sale rotulado «en tu GPU» y uno `jetson`, «en la Jetson», y los dos muestran «Salida pendiente» mientras su `salida` sea `null`.
- **`escalaDojo` en cada línea** (`tools/lineas.mjs`): las cuentas de servilleta de una estación de estas ramas dicen «En tu equipo» en vez de «En el dojo», en la página y en el guion (`tools/build.mjs`).
- **Una rama con `compara` entra a la portada como entrenamiento** (su puerta y su columna en «¿Cuál elijo?») **cuando ya tiene al menos una estación lista** (`esEntrenamiento` en `dojo.mjs`). Mientras tanto va en «Lo que viene», con lo que pide de equipo («8 corren en tu GPU NVIDIA», «8 corren en una Jetson») y su «Sin el equipo». RAG no cambia. De «Los otros patrones» salieron «edge» e «híbrido», porque ya tienen rama.
- **Sin `tramos`**: el mapa en anillo solo existe para 12 estaciones (`revisarRamas` rechaza los tramos con otro número), igual que en IA Privada. Si se quiere un mapa para 8, es trabajo aparte.

**Pendiente para A1** (la primera estación lista sube «Tu GPU en casa» a la portada como entrenamiento 03):
- Varios textos fijos de `cuerpoPortada` dicen «los dos» o «Ninguno de los dos entrenamientos necesita rentar GPU»; `cuerpoTronco` dice «El otro entrenamiento». Hay que hacerlos para *n* entrenamientos, o que digan que esta rama corre en tu GPU.
- El párrafo «¿No sabes por cuál empezar?» tiene que contar en qué casos conviene la rama.

**Publicado**: el commit 2a9b8d9 está en `main` (BUILD 9bfb2dbb53b5), con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-12:
- La portada muestra las dos ramas en «Lo que viene».
- <https://dojo.trueml.app/gpu-casa/> y <https://dojo.trueml.app/borde/> muestran su temario, «Sin este equipo» y la escala «En tu equipo».
- El tablero tiene sus dos grupos.

Antes del push se revisó que ninguna de las 199 ramas del repositorio tuviera commits de `apps/taller-ai` sin merge.

## Encargo sin el dueño (2026-12-12): supuestos de equipo y cómo trabaja cada sesión

El dueño se fue el 2026-12-12 y dejó dicho: «avanza con supuestos; cuando lo empiece a hacer te voy pasando los datos reales; dale hasta que termines; todo súper detallado: códigos, paths y comandos». Así que **las 16 estaciones se construyen ahora, sin el equipo**, una sesión por fase y en cadena: A1 → A8 → revisión A → B1 → B8 → revisión B. Las corridas reales (sección 6, «correr») y los cierres de IA Privada 7 y 8 esperan a que el dueño traiga los equipos. Las cifras a Arma tu servidor esperan también, porque necesitan mediciones.

### Supuestos de equipo (hasta que el dueño pase los datos reales)

Cada uno es **[supuesto]** y se cambia en la sesión de correr de la estación que lo use.

- **Laptop HP**: RTX 2060 Mobile de **6 GB** (TU106, compute capability 7.5, con Tensor Cores; no la Max-Q). **Windows 11 23H2 o más nuevo** (hay modo `mirrored`). **16 GB de RAM** (WSL2 toma 8 por omisión). **≥ 100 GB libres**. **El driver es viejo** y se actualiza a la rama 580 o más nueva en la estación 2 (lo pide la imagen de vLLM de IA Privada 8). **Sin batería**: solo funciona conectada (fase 0).
- **JetBot**: un kit compatible con el diseño de referencia de NVIDIA (por ejemplo, el JetBot AI Kit de Waveshare) sobre una **Jetson Nano 4 GB, revisión B01** (dos conectores CSI), con una **cámara CSI IMX219 de 160°**, alimentado por la batería del kit, y con una **fuente de barril de 5 V 4 A** a la mano para las corridas largas. **microSD de 64 GB**. La imagen del JetBot puede traer un JetPack más viejo que el 4.6: **la estación B1 graba JetPack 4.6.x (L4T R32.7.x)** y dice cómo saberlo (`cat /etc/nv_tegra_release`).
- **La Mac**: cada sesión lo comprueba con `uname -m` (si es `arm64`, `buildx` construye para la Jetson sin emulación).

### Reglas de cada sesión de construir

1. **Espera su turno.** Antes de tocar nada corre en segundo plano un ciclo que hace `git fetch` cada 5 minutos hasta que `origin/main` tenga en este archivo el encabezado `## Fase <anterior>: lo que quedó`. Después: `git checkout -B <su rama> origin/main`.
2. **Cuida el límite de uso.** Al empezar y entre pasos grandes revisa `get_usage`. Si la ventana de 5 horas pasa de 85 % o la semanal de 92 %: commit de lo que lleve (WIP, en su rama, sin push a main), espera con un `sleep` en segundo plano hasta la hora de reinicio y sigue. Nunca deja una fase a medias en main.
3. **Construye la estación completa, con el detalle de las que ya existen** (`kits/ia-privada-observabilidad/`, `kits/ia-privada-vllm/` y su `content/estaciones/*.json` son el molde): kit (`kits/<rama>-<id>/` con `README.md`, `CLAUDE.md`, `BITACORA.md`, `verificar.py`, `romper.py`, `mundo/` y el código), solución (`kits/<rama>-<id>-solucion/`), y `content/estaciones/<rama>-<id>.json` con el orden de página de siempre (hero → arranque → rondas → guiado → solo → romper → repaso → contexto opcional) y el diseño Dojo. **Todo con código completo, paths exactos y comandos listos para copiar**, cada concepto explicado desde cero con su término en inglés.
4. **Nada medido se inventa.** Cada comando que corre en la laptop o en la Jetson va con `donde: "propia"` o `"jetson"` y `salida: null` (la página dice «Salida pendiente»). Lo que se espera ver se dice como «lo que deberías ver», con su fuente. Los archivos de ejemplo en `mundo/` (líneas de `nvidia-smi`, `tegrastats`, `trtexec`…) se marcan como **muestras** y tienen la forma exacta de la salida real.
5. **Lo que corre en la Mac se prueba en la Mac** (`verificar.py` en sus modos, contra la solución). Los scripts para la Jetson se prueban con Python 3.6 en Docker.
6. **Revisión de hechos** de la estación contra la documentación oficial, con la versión de cada herramienta escrita.
7. **Publica**: `check.mjs` en «todo bien» y las pruebas del tablero en verde; antes del push, revisa que ninguna otra rama tenga commits de `apps/taller-ai` sin merge; merge a `main` y push (Vercel está conectado a Git); verifica en vivo en dojo.trueml.app con el BUILD.
8. **Deja la hoja de corrida.** En `## Fase <N>: lo que quedó` (en este archivo, con push a main **solo después** de verificar en vivo, porque ese encabezado arranca la fase siguiente) va, además de lo hecho: **la lista exacta de comandos que el dueño corre con el equipo**, en orden, con en qué máquina (PowerShell, WSL, Mac o Jetson), qué tarda y qué salida pegar; y los supuestos que la corrida real tiene que confirmar.
9. **Sin el dueño, decide con la recomendación del plan** y lo anota en «lo que quedó». No construye estaciones que no son suyas.

## Fase A1: lo que quedó (2026-12-12)

**Publicado**: los commits c6f2d00 y su arreglo (el destino de `Expand-Archive`) están en `main`; el BUILD que se verificó primero fue 90996be9fe9e, con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-12: el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js`; <https://dojo.trueml.app/gpu-casa/identifica/> carga con sus 8 pasos y 9 cajas de «Salida pendiente»; el zip <https://dojo.trueml.app/kits/gpu-casa-identifica.zip> baja (79 KB) y, recién descomprimido, pasa `verificar.py mundo entrada`; la portada muestra «Tu GPU en casa» como entrenamiento 03. Antes del push se revisó que ninguna de las 219 ramas tuviera commits de `apps/taller-ai` sin merge.

**Lo que se construyó** (`apps/taller-ai`):
- **Kit** `kits/gpu-casa-identifica/`: `windows/leer-equipo.ps1` (solo lee: nvidia-smi, CIM/WMI, el registro y Windows Update; en ASCII para PowerShell 5.1; escribe `equipo-crudo.txt` en UTF-8 sin BOM con .NET; parámetros `-Voltios`, `-Amperes`, `-SinActualizaciones`, `-Salida`; si el driver no conoce `compute_cap`, repite la consulta sin él), `mundo/catalogo.json` (la tabla de la rama con 6 tarjetas de laptop, los 6 modelos de la escalera con sus bytes de la API de Hugging Face, el CUDA de cada driver de Windows, los builds de Windows y las descargas de las estaciones 2 a 6; cada dato con su fuente), 7 **muestras** en `mundo/muestras/` (marcadas como muestras en la cabecera, en `LEEME.md` y en la ficha con `"muestra": true`), `caso.env`, `verificar.py` (8 checks: mundo, entrada, esquema, ficha, fila, escalera, avisos, prediccion) y `romper.py` (6 fallas: `utf16`, `ficha-vieja`, `util-uno`, `contexto-del-modelo`, `windows-22h2`, `esquema-flojo`).
- **Solución** `kits/gpu-casa-identifica-solucion/`: `equipo.schema.json` (Draft 2020-12), `pipeline/ficha.py`, `pipeline/predecir.py`, `hacer_muestras.py`, `hacer_esqueleto.py`, `probar.sh` y `probar-fallas.sh` (corren el Guiado y las 6 fallas en una carpeta limpia, ≈ 1 min cada uno) y `contenido.py`, que arma `content/estaciones/gpu-casa-identifica.json` con las salidas reales de esos logs. Lo que corre en la laptop sale de `corridas/laptop.log` si existe; si no, queda con `salida: null`.
- **Página**: 9 precálculos, 16 conceptos, 8 pasos (0 el kit · 1 qué dice cada fuente · 2 el script · 3 el esquema · 4 `ficha.py` · 5 la fila y los avisos · 6 la escalera · 7 tu laptop), 8 objetivos del Solo, 6 fallas y 4 prompts.
- **Portada y `/c01/`** (`tools/dojo.mjs`, `site/dojo.css`): los textos de «los dos» valen para *n* entrenamientos («Los tres…», «8 o 12 estaciones», «Ningún entrenamiento necesita rentar GPU: Tu GPU en casa usa la tuya»); «¿No sabes por cuál empezar?» dice cuándo conviene esta rama (tienes una laptop o PC con GPU NVIDIA y quieres usarla en vez de rentar; mejor con Docker visto; sin el equipo, su «Sin el equipo»); el RAG se busca por id y ya no es «el último»; la tabla «¿Cuál elijo?» toma una columna por entrenamiento (`--n`).

**Probado en la Mac** (arm64, Python 3.14.3, jsonschema 4.26.0): `verificar.py` 8/8 con la solución; con el esqueleto, 2/8 y cada check dice su paso; las 6 fallas rompen el check que deben, se arreglan como dice su explicación y `--restaurar` / `--revelar` dejan 8/8; la sintaxis de todos los `.py` pasa también con Python 3.9 (sin f-strings que solo acepta 3.12). **No se corrió `leer-equipo.ps1` en ningún Windows**: Docker no estaba abierto para probarlo con `pwsh`, y PowerShell 7 no es el 5.1 de la laptop. Es lo primero que confirma la corrida del dueño.

**Revisión de hechos** (2026-12-12): los seis campos de `nvidia-smi --query-gpu` y `[N/A]`/`[Not Supported]` (docs.nvidia.com/deploy/nvidia-smi; desde el driver 595 la tabla dice «CUDA UMD Version» y `ficha.py` acepta las dos); `compute_cap` no existe en el 470.182.03; el driver mínimo de Windows para cada CUDA (CUDA Toolkit Release Notes); los builds de Windows 10/11 y mirrored desde Windows 11 22H2 (Microsoft Learn); WSL2 toma la mitad de la RAM; ProductName dice «Windows 10» en Windows 11; AdapterRAM es uint32; `>` de PowerShell 5.1 escribe UTF-16LE y un .ps1 sin BOM se lee como ANSI; si todas las políticas son Undefined vale Restricted en Windows de escritorio, y `-ExecutionPolicy` vale solo para ese proceso (Group Policy sí manda); `Invoke-WebRequest -UseBasicParsing` y `Expand-Archive -Path -DestinationPath` en PowerShell 5.1 (Microsoft Learn; desde el 2025-12-09, sin `-UseBasicParsing` aparece una confirmación); HP OMEN 15 con RTX 2060 = cargador de 200 W (HP); i7-9750H = 45 W (Intel); Qwen3 4B, 4B-AWQ, 4B-GGUF Q4_K_M, 1.7B, 0.6B y 8B-AWQ: bytes, capas, cabezas KV y `head_dim` (API de Hugging Face, revisiones en el catálogo). Sin fuente oficial y dicho así en la página: la regla de los últimos 5 dígitos del driver de Windows, y los 19.5 V × 10.3 A del cargador (guía de servicio copiada por terceros).

**Decisiones sin el dueño** (regla 9):
- La estación no instala nada en la laptop, ni el driver: si no hay nvidia-smi, la ficha se detiene y la estación 2 lo instala.
- El kit llega a la laptop por `Invoke-WebRequest` del mismo zip; la captura vuelve a la Mac por USB o correo (SSH es de la estación 2).
- `RAM_WSL_MIN_GB=6`, no 8: una laptop de «16 GB» reporta ≈ 15.9 GiB y su mitad no llega a 8.
- Los textos que piden la laptop real (el mapa, los precálculos «En el laboratorio», el repaso) usan los supuestos del encargo y lo dicen; los de «En tu equipo» dicen «con la muestra» y «lo tuyo: pendiente (paso 7)».
- Se quitó una afirmación sin fuente (que vLLM 0.34 cambió `--gpu-memory-utilization` a 1.0); la razón de `UTIL=0.90` es el escritorio de Windows en la misma GPU, y la estación 3 la mide.

### Hoja de corrida para el dueño (estación 1, ≈ 20 min con la laptop)

Todo en la **laptop**, en **Windows PowerShell** (Inicio → escribe «PowerShell» → Enter; **sin** «Ejecutar como administrador»). Nada se instala ni se cambia. Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`) y mándalo junto con `equipo-crudo.txt`.

1. **`### w7 descarga`** (≈ 1 min): baja y descomprime el kit.
   ```powershell
   cd $HOME\Downloads
   Invoke-WebRequest https://dojo.trueml.app/kits/gpu-casa-identifica.zip -OutFile gpu-casa-identifica.zip -UseBasicParsing
   Expand-Archive gpu-casa-identifica.zip -DestinationPath .
   cd gpu-casa-identifica\windows
   ```
   (El zip trae su carpeta `gpu-casa-identifica` adentro: por eso se descomprime en `.`.) Pega lo que imprima (normalmente nada) y la salida de `pwd`.
2. **`### w1 consulta`** (segundos):
   ```powershell
   nvidia-smi --query-gpu=name,memory.total,compute_cap,driver_version,power.limit,power.max_limit --format=csv
   ```
   Si dice `Field "compute_cap" is not a valid field to query.`, pega eso y también la misma línea sin `compute_cap,`.
3. **`### w1 nvidia-smi`** (segundos): `nvidia-smi`
4. **`### w1 windows`** (segundos):
   ```powershell
   Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, OSArchitecture
   Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' | Select-Object ProductName, DisplayVersion, CurrentBuild, UBR
   ```
5. **`### w1 equipo`** (segundos):
   ```powershell
   Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer, Model, TotalPhysicalMemory, HypervisorPresent
   Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores, NumberOfLogicalProcessors, VirtualizationFirmwareEnabled
   ```
6. **`### w1 disco video bateria`** (segundos):
   ```powershell
   Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'" | Select-Object Size, FreeSpace
   Get-CimInstance Win32_VideoController | Select-Object Name, AdapterRAM, DriverVersion
   Get-CimInstance Win32_Battery
   ```
7. **`### w2 politica`** (segundos): `Get-ExecutionPolicy -List`
8. **La etiqueta del cargador**: la línea OUTPUT (por ejemplo «19.5V ⎓ 10.3A»). Una foto sirve.
9. **`### w7 script`** (1 a 5 min; casi todo es la búsqueda de actualizaciones):
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\leer-equipo.ps1 -Voltios 19.5 -Amperes 10.3
   ```
   Con los números de **tu** etiqueta. Si en 10 min no termina, Ctrl+C y repite con `-SinActualizaciones` al final (y dilo). Pega toda la salida.
10. **`### w7 cabecera`** (segundos): `Get-Content .\equipo-crudo.txt -TotalCount 12`
11. **Manda a la sesión** `laptop.log` y `equipo-crudo.txt` (está en la carpeta `windows`), por USB o correo.

Lo que hace la sesión de correr con eso (en la Mac, ≈ 30 min): guarda los dos archivos en `kits/gpu-casa-identifica-solucion/corridas/`; copia la captura al `entrada/` de una carpeta de `probar.sh` y corre `python verificar.py entrada` (**`### m7 entrada`**) y `python pipeline/ficha.py && python pipeline/predecir.py && python verificar.py` (**`### m7 ficha`**) en la Mac, y los agrega a `laptop.log`; corre `python3 contenido.py <carpeta>`; si un supuesto no se cumplió, ajusta los textos (abajo); `check.mjs`, merge y push.

**Supuestos que la corrida confirma o cambia** (y dónde se toca si cambian):
- La tarjeta: «RTX 2060» de 6,144 MiB, no Max-Q, compute capability 7.5 → si es otra de la tabla, cambian el mapa, el precálculo de presupuesto y el repaso de la página (y las estaciones 3 a 6 de esta rama usan otra fila); si no está en la tabla, se agrega una fila a `catalogo.json` (y se actualiza `CATALOGO_SHA` en `verificar.py`).
- El driver es viejo (< 580) → si ya está al día, la estación 2 se salta su actualización.
- Windows 11 con build ≥ 22621 (mirrored) → si es Windows 10, la estación 2 usa el reenvío de puerto.
- 16 GB de RAM y ≥ 40 GB libres en C: → si no, la estación 2 libera disco o ajusta `.wslconfig`.
- Sin batería y un cargador de ≈ 200 W → la estación 7 compara con lo que pide bajo carga.
- La virtualización prendida en el firmware (o `HypervisorPresent` True) → si no, se prende en el BIOS antes de la estación 2.
- `leer-equipo.ps1` corre en Windows PowerShell 5.1 sin errores y su captura pasa `verificar.py entrada` sin tocarla → si truena, se arregla el script (y el zip) antes que nada: es lo único de esta estación que nunca corrió en Windows.

## Fase A2: lo que quedó (2026-12-12)

**Publicado**: el commit a0512a9 está en `main` (BUILD 71328e966d23), con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-12:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js`;
- <https://dojo.trueml.app/gpu-casa/entorno/> carga con sus 10 pasos y 12 cajas de «Salida pendiente»;
- el zip <https://dojo.trueml.app/kits/gpu-casa-entorno.zip> baja (123 KB) y, recién descomprimido, pasa `verificar.py mundo scripts entrada`; con la solución copiada, 8/8.

Antes del push se revisó que ninguna otra rama tuviera commits de `apps/taller-ai` sin merge (solo esta; `main` traía el arreglo 1af3945 de A1, que se mezcló y se siguió: el zip se descomprime en `.`).

**Lo que se construyó** (`apps/taller-ai`):
- **Kit** `kits/gpu-casa-entorno/`:
  - Windows, en ASCII para PowerShell 5.1, como administrador:
    - `windows/preparar-windows.ps1`: revisa que el driver sea de la rama ≥ 580; escribe el `.wslconfig` en UTF-8 sin BOM con .NET, con respaldo `.wslconfig.antes-dojo`; agrega la regla `New-NetFirewallHyperVRule` WSL-SSH (mirrored) o `New-NetFirewallRule` WSL-SSH-reenvio (NAT); y ajusta `powercfg` (standby, hibernate y la tapa en AC a 0). Parámetros: `-Red mirrored|nat`, `-Puerto`, `-InactivoMs`, `-MemoriaGB`, `-SoloMostrar`.
    - `windows/reenvio.ps1`: `netsh interface portproxy` a la IP de hoy de WSL.
  - Ubuntu, con LF:
    - `wsl/sshd.sh` + `wsl/sshd-dojo.conf`: puerto 2222, solo llave, sin root, `sshd -t`, `daemon-reload` y `ssh.socket`.
    - `wsl/instalar.sh`: Docker Engine `5:29.10.2-1~ubuntu.24.04~noble` y Toolkit `1.20.2-1`, fijos, siguiendo las guías oficiales. Se detiene si no es 24.04, si hay Docker Desktop o si hay `nvidia-driver-*`.
    - `wsl/revisar-entorno.sh`: solo lee; 21 secciones.
    - `wsl/carga.sh`: nbody en `nvcr.io/nvidia/k8s/cuda-sample:nbody` y `nvidia-smi` de Windows y de WSL cada 5 s, con fases reposo/carga/enfriar.
  - Mac: `mac/probar-ssh.sh` (SSH, la GPU en un contenedor, túnel 8300→8000 y 2 min sin sesiones).
  - 19 **muestras** en `mundo/muestras/`, marcadas como muestras en su cabecera: 6 fichas, 7 capturas del entorno, 3 de la Mac y 3 de calor.
  - `caso.env`, cada número con su fuente; `CAIDA_MAX_PCT=10` y `TEMP_OJO=85` son `[supuesto]`.
  - `verificar.py`: 8 checks (mundo, scripts, entrada, wslconfig, receta, revisar, calor, listo).
  - `romper.py`: 6 fallas (`crlf`, `puerto-22`, `contrasena`, `idle`, `entorno-viejo`, `fuente-wsl`).
  - El esqueleto: 16 funciones por escribir en `receta.py`, `revisar.py` y `calor.py`.
  - Sin paquetes de Python: `mundo.python` es `python3`.
- **Solución** `kits/gpu-casa-entorno-solucion/`:
  - `pipeline/receta.py`: la ficha → `receta/RECETA.md`, `receta/wslconfig` y `receta/receta.json`, de 11 a 13 pasos según driver y red.
  - `pipeline/revisar.py`: 19 criterios → `entorno.json` y `entorno.md`, con las huellas de las dos capturas y de la receta.
  - `pipeline/calor.py` → `calor.json` y `calor.md`.
  - `hacer_muestras.py`, que construye las fichas con el `ficha.py` de A1.
  - `hacer_esqueleto.py`.
  - `probar.sh` (≈ 2 s) y `probar-fallas.sh` (≈ 5 s).
  - `contenido.py`. Lo que corre en la laptop sale de `corridas/laptop.log`; si no está, queda con `salida: null`.
- **Página**: 6 precálculos, 17 conceptos, 10 pasos, 8 objetivos del Solo, 6 fallas y 4 prompts. Los 10 pasos son:
  - 0: el kit;
  - 1: los scripts;
  - 2: red y `.wslconfig`;
  - 3: la receta;
  - 4: driver, WSL, Windows y SSH, en la laptop;
  - 5: Docker y el Toolkit, en la laptop;
  - 6: `revisar.py`;
  - 7: desde la Mac;
  - 8: carga y `calor.py`;
  - 9: listo.

**Probado en la Mac** (arm64, Python 3.14.3):
- `verificar.py` da 8/8 con la solución. Con el esqueleto da 3/8, y cada check dice su paso.
- Las 6 fallas rompen el check que deben, se arreglan como dice su explicación, y `--restaurar` deja 8/8.
- `shellcheck` pasa en los 5 `.sh`, y `bash -n` también. Los 2 `.ps1` tienen 0 bytes fuera de ASCII.
- `mac/probar-ssh.sh` se corrió contra un host que no existe. Deja el archivo bien formado, y `revisar.py` marca ssh-mac, túnel y sigue-prendida en falta.
- **No se probó**:
  - el camino feliz de `probar-ssh.sh`, porque la Mac no tiene un sshd al que entrar;
  - los `.ps1`, porque no hay `pwsh`, y Docker Desktop se quedó esperando la contraseña de administrador de macOS;
  - los scripts de Ubuntu, porque no había un contenedor `ubuntu:24.04` sin Docker.

  Lo primero que confirma la corrida del dueño es que esos scripts corran sin errores.

**Revisión de hechos** (2026-12-12, solo fuentes oficiales):

- **Microsoft Learn**:
  - `.wslconfig`: `[general] instanceIdleTimeout`, «-1 para desactivar» y 15000 de omisión. `vmIdleTimeout` (60000, solo Windows 11) no se documenta como desactivable, así que no se usa.
  - `networkingMode=mirrored`, desde Windows 11 22H2.
  - La regla `New-NetFirewallHyperVRule` con el VMCreatorId de WSL `{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}`.
  - La IP de NAT cambia en cada reinicio.
  - systemd viene por omisión con `wsl --install`.
  - Después de `wsl --shutdown`, la regla de los 8 s.
  - La FAQ dice que los servicios de systemd no mantienen viva la distro.
  - `powercfg /change standby-timeout-ac`, `hibernate-timeout-ac` y `SUB_BUTTONS LIDACTION`.
  - La GPU en WSL pide Windows 11 o Windows 10 21H2 (19044).
- **NVIDIA**:
  - CUDA on WSL: el driver va solo en Windows («Do not install any Linux display driver in WSL»), `/usr/lib/wsl/lib`, sin utilización de GPU dentro de WSL y solo `--gpus all`.
  - Container Toolkit 1.20.2: el repositorio, `nvidia-ctk runtime configure --runtime=docker` y la prueba `docker run --rm --runtime=nvidia --gpus all ubuntu nvidia-smi`.
  - nvidia-smi: `clocks_event_reasons.*` (antes `clocks_throttle_reasons`); `carga.sh` revisa `--help-query-gpu` y usa el nombre que exista.
  - nbody de cuda-samples: `-benchmark -numbodies -i` y «20 flops per interaction».
  - Driver Game Ready 621.47 WHQL (2026-12-01) para RTX 2060 de laptop.
- **Docker**:
  - Docker Engine en Ubuntu 24.04, 29.10.2: llave en `/etc/apt/keyrings/docker.asc`, fuente DEB822 `docker.sources` y `usermod -aG docker`.
  - Docker Desktop para WSL pide desinstalar Docker Engine de la distro («Running both can cause conflicts»).
- **Ubuntu**:
  - Desde 22.10, openssh usa activación por socket.
  - LP #2069041: tras cambiar `Port`, hay que hacer `daemon-reload` y reiniciar `ssh.socket`.
- **Sin fuente oficial, y dicho así**:
  - que `powercfg … 0` signifique «nunca» (es la práctica común; se confirma en la corrida);
  - ≈ 30 s por corrida de nbody y ≈ 2,400 GFLOP/s en una RTX 2060 (por medir);
  - los umbrales de calor.

**Decisiones sin el dueño** (regla 9):
- **Apagado de WSL**: se usa `instanceIdleTimeout=-1`, que es lo documentado. No se usa `vmIdleTimeout=-1` ni un «mantener vivo» con `sleep infinity`, porque no tienen fuente oficial. Si la corrida muestra que igual se apaga, la estación 7 o IA Privada 7 lo resuelven con una tarea programada.
- **Versiones fijas**: Docker 29.10.2 y Toolkit 1.20.2, para que la laptop del laboratorio y la del dueño sean iguales. Se cambian arriba de `instalar.sh`.
- **Motor de contenedores**: Docker Engine dentro de WSL. Docker Desktop queda como alternativa: `instalar.sh` se detiene si lo ve, y la auditoría lo marca «ojo».
- **El calor**:
  - Se lee de la tabla de Windows (`FUENTE_CALOR=windows`), porque dentro de WSL `nvidia-smi` no da la utilización.
  - La carga es nbody (imagen pública, ≈ 122 MB, CUDA 11.7.1, la corre cualquier driver ≥ 580).
  - «Frena» si cae > 10 % o hay freno térmico.
- **Archivos de la laptop**: la `.pub` llega a la laptop por USB o correo, y los scripts de WSL por `scp` desde la Mac, una vez que el SSH funciona.
- **Si la laptop se reinicia**, WSL no arranca sola: alguien inicia sesión y corre `wsl -d Ubuntu-24.04 --exec true`. Está en el README, en CLAUDE.md y en el paso 9. Arrancarla sola al encender (tarea programada, inicio de sesión automático) queda para la estación 7.
- **Puerto**: el sshd va en el 2222, el mismo de IA Privada 7, y no en el 22.

### Hoja de corrida para el dueño (estación 2, ≈ 1 h 30 min con la laptop, casi todo esperando descargas)

Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`). Al final, manda ese archivo y las tres capturas. Cada paso dice **dónde** va:

- **PowerShell** = Windows PowerShell normal.
- **PowerShell admin** = clic derecho → «Ejecutar como administrador».
- **Ubuntu** = la terminal de «Ubuntu 24.04» en la laptop.
- **Mac** = Terminal de tu Mac, en una carpeta con el kit descomprimido (`unzip gpu-casa-entorno.zip && cd gpu-casa-entorno`).

Antes de empezar, en la **Mac**: copia el `equipo.json` de la estación 1 a `entrada/equipo.json` y corre `python3 pipeline/receta.py` con la solución, o pide a la sesión la `RECETA.md` de tu laptop. Los parámetros de abajo son los del laboratorio (red mirrored, sin `memory`); si tu Windows es 10, la receta dice `-Red nat` y agrega el paso 6.

1. **`### w4 driver`** · **PowerShell** · ≈ 15 a 20 min.
   - Baja el driver: <https://www.nvidia.com/en-us/drivers/> → GeForce → RTX 20 Series (Notebooks) → RTX 2060 → Windows 11 → Game Ready (el 621.47 o más nuevo).
   - Instálalo: «Personalizada» → «Realizar una instalación limpia». Reinicia.
   - Después corre esto y pega la salida:
     ```powershell
     nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
     ```
   - Si el driver ya era ≥ 580, sáltate la instalación y pega solo esa línea.
2. **`### w4 wsl`** · **PowerShell admin** · ≈ 10 a 20 min, más un reinicio.
   ```powershell
   wsl --install -d Ubuntu-24.04
   ```
   - Si pide reiniciar, reinicia. Abre «Ubuntu 24.04» desde Inicio y crea tu usuario y contraseña de Linux. Anótalos: el usuario va en `~/.ssh/config`.
   - Luego, en PowerShell admin:
     ```powershell
     wsl --update
     wsl --version
     wsl -l -v
     cd $HOME\Downloads
     Invoke-WebRequest https://dojo.trueml.app/kits/gpu-casa-entorno.zip -OutFile gpu-casa-entorno.zip -UseBasicParsing
     Expand-Archive gpu-casa-entorno.zip -DestinationPath .
     ```
   - Pega la salida de `wsl --version` y de `wsl -l -v`.
3. **La llave** · **Mac** · segundos.
   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/laptop-dojo -C "mac a laptop-dojo"
   ```
   - Pasa `~/.ssh/laptop-dojo.pub` (solo la `.pub`) a la carpeta Descargas de la laptop, por USB o correo.
   - No se pega nada en `laptop.log`.
4. **`### w4 preparar`** · **PowerShell admin** · ≈ 1 min.
   ```powershell
   cd $HOME\Downloads\gpu-casa-entorno\windows
   powershell -ExecutionPolicy Bypass -File .\preparar-windows.ps1 -Red mirrored -Puerto 2222 -InactivoMs -1 -MemoriaGB 0 -SoloMostrar
   powershell -ExecutionPolicy Bypass -File .\preparar-windows.ps1 -Red mirrored -Puerto 2222 -InactivoMs -1 -MemoriaGB 0
   wsl --shutdown
   Start-Sleep 8; wsl --list --running
   Get-Content $HOME\.wslconfig
   powercfg /q SCHEME_CURRENT SUB_SLEEP STANDBYIDLE
   ```
   - Pega todo.
   - Primero corre con `-SoloMostrar`, que enseña lo que haría sin cambiar nada; después, sin él.
   - La última línea confirma que «0» quedó en AC: es el supuesto de que 0 = nunca.
5. **`### u4 sshd`** · **Ubuntu** · ≈ 1 a 2 min. Pide tu contraseña de Linux.
   ```bash
   bash /mnt/c/Users/<tu-usuario-de-Windows>/Downloads/gpu-casa-entorno/wsl/sshd.sh /mnt/c/Users/<tu-usuario-de-Windows>/Downloads/laptop-dojo.pub
   wslinfo --networking-mode
   ```
   - Pega todo, incluida la IP.
   - Para saber tu usuario de Windows: `ls /mnt/c/Users`.
6. **`### w4 reenvio`** · **PowerShell admin** · solo con red NAT (Windows 10).
   ```powershell
   cd $HOME\Downloads\gpu-casa-entorno\windows
   powershell -ExecutionPolicy Bypass -File .\reenvio.ps1 -Puerto 2222
   ```
7. **`### m4 ssh`** · **Mac** · segundos.
   - Agrega a `~/.ssh/config` el bloque `Host laptop-dojo` de la receta (paso «ssh-config»), con la IP del paso 5 y tu usuario de Linux. Luego:
     ```bash
     ssh laptop-dojo 'uname -r && grep PRETTY /etc/os-release'
     ```
   - La primera vez pregunta por la huella: «yes».
   - Pega la salida. Si falla, pega también `ssh -v laptop-dojo true 2>&1 | tail -20`.
8. **`### m5 copiar`** · **Mac** · segundos.
   ```bash
   ssh laptop-dojo 'mkdir -p ~/dojo'
   scp -r wsl laptop-dojo:~/dojo/
   ```
9. **`### m5 instalar`** · **Mac** · ≈ 3 a 8 min. Pide tu contraseña de Linux.
   ```bash
   ssh -t laptop-dojo 'bash ~/dojo/wsl/instalar.sh'
   ```
   - Pega todo, sobre todo el final: la tabla de `nvidia-smi` desde el contenedor.
10. **`### m5 gpu`** · **Mac** · ≈ 30 s.
    ```bash
    ssh laptop-dojo 'docker run --rm --gpus all ubuntu:24.04 nvidia-smi --query-gpu=name,memory.total,compute_cap,driver_version --format=csv,noheader'
    ```
11. **`### m6 revisar`** · **Mac** · ≈ 30 s.
    ```bash
    mkdir -p entrada/anteriores && mv entrada/entorno-crudo.txt entrada/mac-ssh.txt entrada/calor-crudo.txt entrada/anteriores/
    ssh -t laptop-dojo 'bash ~/dojo/wsl/revisar-entorno.sh'
    scp laptop-dojo:~/dojo/entorno-crudo.txt entrada/
    ```
12. **`### m7 probar-ssh`** · **Mac** · ≈ 3 min.
    ```bash
    bash mac/probar-ssh.sh laptop-dojo
    ```
    - No abras ninguna terminal de Ubuntu durante los 2 minutos de espera.
13. **`### m8 carga`** · **Mac** · ≈ 7 min, más la primera descarga de la imagen (≈ 122 MB).
    ```bash
    ssh laptop-dojo 'bash ~/dojo/wsl/carga.sh 5 5'
    scp laptop-dojo:~/dojo/calor-crudo.txt entrada/
    ```
    - Pon la laptop conectada, sobre una mesa dura y con las rejillas libres. Anota la temperatura del cuarto.
14. **Manda a la sesión**: `laptop.log`, `entrada/equipo.json`, `entrada/entorno-crudo.txt`, `entrada/mac-ssh.txt` y `entrada/calor-crudo.txt`.

**Lo que hace la sesión de correr con eso** (en la Mac, ≈ 30 min):
1. Guarda todo en `kits/gpu-casa-entorno-solucion/corridas/`.
2. Copia las capturas al `entrada/` de una carpeta de `probar.sh`.
3. Corre `python3 pipeline/receta.py && python3 pipeline/revisar.py && python3 pipeline/calor.py && python3 verificar.py` y lo agrega como **`### m9 verificar`**.
4. Corre `python3 contenido.py <carpeta>`.
5. Ajusta los textos con supuestos: el mapa, los precálculos «carga» y «caida», los tiempos de `CLAUDE.md` y el repaso.
6. `check.mjs`, merge y push.

**Supuestos que la corrida confirma o cambia** (y dónde se toca si cambian):
- `preparar-windows.ps1`, `reenvio.ps1`, `sshd.sh`, `instalar.sh`, `revisar-entorno.sh` y `carga.sh` corren sin errores en una laptop real. Nunca corrieron fuera de la Mac. Si truenan, se arregla el script y el zip antes que nada.
- `powercfg … 0` deja «nunca» en AC, y las líneas «Current AC Power Setting Index» que lee `c_energia` salen como en las muestras (en español, sin acentos) → si no, se ajusta `c_energia` y las muestras.
- La regla de Hyper-V deja entrar al 2222 con mirrored → si no, se prueba `Set-NetFirewallHyperVVMSetting -DefaultInboundAction Allow` o NAT.
- `instanceIdleTimeout=-1` mantiene viva la distro (la sección «despues» de `mac-ssh.txt` con el uptime ≈ +120 s) → si no, se revisa `wsl --version`, porque `[general]` pide un WSL reciente, y se decide entre una tarea programada y otra cosa.
- El campo `clocks_event_reasons.*` existe en el nvidia-smi del driver 621 y en el de WSL, y la tabla de WSL dice `[N/A]` en `utilization.gpu` → si cambia, se ajustan `carga.sh` y `calor.py`.
- nbody tarda ≈ 30 s por corrida y da ≈ 2,400 GFLOP/s en la RTX 2060 → si no, cambian el precálculo «carga» y quizá `CUERPOS`.
- El driver se instala con el instalador de NVIDIA («Instalación limpia»): si el sitio ahora manda a la NVIDIA App, se actualiza el texto del paso «driver» de la receta.
- La ruta de Windows 10 (NAT y `reenvio.ps1`) queda sin probar si la laptop es Windows 11.

## Fase A3: lo que quedó (2026-12-12)

**Publicado**: el commit e862067 está en `main` (BUILD ce8db5d01d42), con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-12:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js`;
- <https://dojo.trueml.app/gpu-casa/vram/> es idéntica a `dist/gpu-casa/vram/index.html`: 8 pasos, 3 cajas de «Salida pendiente» (los 3 comandos de la laptop) y 3 comandos de la Mac sin salida hasta que haya una captura real (comparar, oom y verificar, como el `m9 verificar` de A2); la portada de la rama la enlaza;
- el zip <https://dojo.trueml.app/kits/gpu-casa-vram.zip> baja (77,714 bytes, igual al de `dist`) y, recién descomprimido, pasa `verificar.py mundo scripts entrada` con un venv de PyTorch 2.15.0.

Antes del push se revisó que ninguna otra rama tuviera commits de `apps/taller-ai` sin merge (ninguna; `main` no había cambiado desde ad71339).

**Lo que se construyó** (`apps/taller-ai`):
- **Kit** `kits/gpu-casa-vram/`:
  - `laptop/medir.sh` (Ubuntu en WSL, lanzado desde la Mac por SSH; LF, shellcheck limpio): anota `nvidia-smi.exe` de Windows y `nvidia-smi` de WSL (`name,memory.total,memory.used,driver_version`), baja la imagen `pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime` si falta, corre `medir.py` con `--gpus all` y el kit montado en `/kit` (solo lectura), anota Windows otra vez y cierra con `### fin`. Deja `~/dojo/vram/medicion-cruda.txt`.
  - `laptop/medir.py` (dentro del contenedor): secciones `versiones`, `etapas` (contexto y modelo), `inferencia` (batches 1, 8, 32, 64 y 128 dentro de `torch.inference_mode()`), `entrenamiento` (AdamW, 2 pasos por batch, se anota el segundo; 1, 8, 16, 24, 32, 40, 48, 56, 64, 96 y 128, hasta el primer `torch.OutOfMemoryError`) y `oom` (el batch, el mensaje completo y la memoria después de limpiar). Columnas: `allocated`, `max_allocated`, `reserved`, `max_reserved` y lo usado según NVML (`torch.cuda.mem_get_info`), en MiB. `--ensayo` recorre lo mismo en la CPU de la Mac con un OOM fingido en el 24.
  - `caso.env`: resnet50, 224, 13 clases, 4 bytes, adamw; `WINDOWS_MIB=300`, `CONTEXTO_MIB=400`, `MARGEN_PCT=15`, `LIBRE_MIN_MIB=512` y `TOLERANCIA_PCT=20` son `[supuesto]`.
  - 10 **muestras** en `mundo/muestras/`, marcadas en su cabecera («MUESTRA del kit»): 3 fichas (copiadas de A2), 3 mediciones (el laboratorio; el laboratorio con un video abierto, Windows en 1,186 MiB; una RTX 2050 de 4 GB) y 4 mensajes de OOM (no cabe, fragmentado, con la línea de NVML y un error de CUDA que no es OOM). `entrada/` trae la ficha y la medición del laboratorio.
  - `requirements.txt`: `torch==2.15.0` y `torchvision==0.29.2` (el venv queda en ≈ 820 MB). `mundo.python` es `python`, con el venv activo.
  - `verificar.py`: 9 checks (mundo, scripts, entrada, estaticos, contar, prediccion, comparar, oom, listo).
  - `romper.py`: 6 fallas (`contexto-cero`, `sgd`, `sin-inference-mode`, `cortada`, `ficha-4gb`, `medicion-vieja`).
  - El esqueleto: 16 funciones por escribir en `presupuesto.py` (4), `contar.py` (5), `comparar.py` (4) y `oom.py` (3).
- **Solución** `kits/gpu-casa-vram-solucion/`: los 4 archivos de `pipeline/`, `hacer_muestras.py`, `hacer_esqueleto.py`, `probar.sh` (≈ 15 s, con `VENV=`), `probar-fallas.sh` (≈ 30 s) y `contenido.py`. Lo que corre en la laptop sale de `corridas/laptop.log` (`corridas/LEEME.md` dice qué secciones); si no está, `salida: null`.
- **Página** `/gpu-casa/vram/`: 6 precálculos (pesos, activaciones, batch, inferencia, contexto, oom), 16 conceptos, 8 pasos (0 el kit · 1 los estáticos · 2 contar · 3 la predicción · 4 medir en la laptop · 5 comparar · 6 el OOM · 7 listo), 9 objetivos del Solo, 6 fallas y 4 prompts. El KV cache no está: es de la A6.

**Probado en la Mac** (arm64, Python 3.14.3, torch 2.15.0 y torchvision 0.29.2 para CPU):
- La cuenta real de `contar.py`: 23,534,669 parámetros; buffers 212,904 bytes; 81.9 MiB guardados por foto para el backward (BatchNorm 52 %, ReLU 45 %); pico de inferencia 9.2 MiB por foto, en `layer1.1.bn3`. Entrenar con AdamW: 359.3 MiB antes de la primera foto; inferir: 90.0 MiB.
- La predicción con los supuestos: en 6,144 MiB, entrenar hasta batch 53 e inferir hasta 505; en 4,096 MiB, 31 y 311.
- `verificar.py` da 9/9 con la solución; con el esqueleto, 3/9, y cada check dice su paso.
- Las 6 fallas rompen el check que deben, se arreglan como dice su explicación, y al final 9/9.
- `medir.py --ensayo` corre en la CPU (≈ 7 s) y deja una captura con la forma real, que `comparar.py` rechaza por ser ensayo.
- `bash -n` y `shellcheck` pasan en `medir.sh`.
- **No se probó**: nada con GPU. `medir.sh` y `medir.py` en la laptop no han corrido nunca, ni la imagen de PyTorch con CUDA 13.2. Las mediciones de muestra salen de la cuenta más gastos inventados para practicar (contexto 286 MiB, lo de fuera de PyTorch 404 MiB, el pico ≈ 7 % arriba de la cuenta); no son de ninguna laptop.

**Revisión de hechos** (2026-12-12, solo fuentes oficiales):
- **PyPI**: torch 2.15.0 (2026-10-28, ruedas macOS arm64 de cp311 a cp315) y torchvision 0.29.2 (pide torch ≥ 2.14).
- **Docker Hub**: `pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime` (2026-10-28, 3.29 GB comprimida); el Dockerfile de v2.15.0 instala torch y torchvision.
- **PyTorch 2.15.0**, código y documentación:
  - el mensaje del OOM sale de `c10/cuda/CUDACachingAllocator.cpp`: «Tried to allocate … GPU N has a total capacity of … of which … is free. [línea de NVML] Of the allocated memory … is allocated by PyTorch, and … is reserved by PyTorch but unallocated. If reserved but unallocated memory is large try setting PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True…». La sugerencia de `expandable_segments` sale siempre. La línea «this process has … memory in use» viene de NVML y queda vacía si NVML no responde.
  - las notas de CUDA: el caching allocator guarda la memoria libre para reusarla, nvidia-smi la ve como usada; `memory_allocated`/`max_memory_allocated` para tensores, `memory_reserved`/`max_memory_reserved` para lo que maneja el allocator.
  - `torch.OutOfMemoryError` es el mismo que `torch.cuda.OutOfMemoryError`.
- **Comprobado en el venv**: la ResNet-50 de torchvision tiene 25,557,032 parámetros con 1000 clases; sus ReLU son `inplace=True`; AdamW guarda `exp_avg` y `exp_avg_sq` (y un `step`) por parámetro; SGD con momentum, `momentum_buffer`; con `model.eval()` y sin `inference_mode`, la salida sigue con `requires_grad=True` y autograd guarda 214 MiB con una foto.
- **Sin fuente oficial, y dicho así**: lo que usa Windows (300 MiB), el tamaño del contexto de CUDA (400 MiB), el margen (15 %), los 512 MiB libres al recomendar, la tolerancia (20 %), y que la imagen con CUDA 13.2 corra con el driver 621 en una Turing (cc 7.5).

**Decisiones sin el dueño** (regla 9):
- **FP32 y AdamW**, sin precisión mixta ni acumular gradientes: son de la estación 4; aquí se mide el caso más simple, y la cuenta se lee directo.
- **Contar en la CPU**: lo que autograd guarda depende de la red, no del aparato; la cuenta en la Mac sirve para la GPU. Lo que no se ve en CPU (contexto, temporales de cuDNN) queda en el supuesto y el margen, y lo dice la medición.
- **Pesos sin preentrenar**: ocupan lo mismo y no se baja nada.
- **El OOM es parte del script**: la escalera de entrenamiento sube hasta el primer OOM y se detiene. Con 6 GB, la cuenta lo espera cerca de 53.
- **Batch recomendado**: el medido más grande que deja ≥ 512 MiB libres en su pico, porque lo que usa Windows cambia (la muestra con video baja de 48 a 40).
- **La medición de la etapa «contexto»** es justo después de crear el contexto (sin cuBLAS ni cuDNN cargados). Por eso el batch «recalculado» con lo medido puede quedar optimista (54 contra 48 en la muestra), y la página lo explica.

### Hoja de corrida para el dueño (estación 3, ≈ 15 min con la laptop, más la descarga de la imagen)

Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`). Al final, manda ese archivo y la captura. Todo va en la **Mac**, en la carpeta del kit, con el venv activo (la laptop recibe los comandos por SSH). Pide la estación 2 hecha: `ssh laptop-dojo` entra y `docker run --gpus all` ve la GPU.

0. **Preparar** · **Mac** · ≈ 3 min. No se pega nada.
   ```bash
   curl -LO https://dojo.trueml.app/kits/gpu-casa-vram.zip && unzip gpu-casa-vram.zip && cd gpu-casa-vram
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   cp /ruta/a/gpu-casa-identifica/equipo.json entrada/equipo.json   # la ficha real de la estación 1
   ```
   - En Windows, cierra lo que use la GPU: juegos, videos o pestañas con video en el navegador. Deja la laptop conectada.
1. **`### m4 copiar`** · **Mac** · segundos.
   ```bash
   ssh laptop-dojo 'mkdir -p ~/dojo/vram'
   scp -r laptop caso.env laptop-dojo:~/dojo/vram/
   ```
2. **`### m4 medir`** · **Mac** · la primera vez baja ≈ 3.3 GB (de 5 a 30 min); después ≈ 2 min.
   ```bash
   caffeinate -i ssh laptop-dojo 'bash ~/dojo/vram/laptop/medir.sh'
   ```
   - Pega todo lo que imprime (la captura completa, de `# medicion-cruda` a `### fin`).
   - Si truena antes de medir, pega también `ssh laptop-dojo 'docker run --rm --gpus all pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_capability())"'`.
3. **`### m4 traer`** · **Mac** · segundos.
   ```bash
   mkdir -p entrada/anteriores && mv entrada/medicion-cruda.txt entrada/anteriores/medicion-cruda-muestra.txt
   scp laptop-dojo:~/dojo/vram/medicion-cruda.txt entrada/
   grep -n "^### " entrada/medicion-cruda.txt
   ```
4. **Manda a la sesión**: `laptop.log`, `entrada/equipo.json` y `entrada/medicion-cruda.txt`.

**Lo que hace la sesión de correr con eso** (en la Mac, ≈ 30 min):
1. Guarda todo en `kits/gpu-casa-vram-solucion/corridas/`.
2. Corre `VENV=… bash probar.sh <carpeta>`, copia la ficha y la captura a `<carpeta>/entrada/` y corre ahí `python pipeline/presupuesto.py && python pipeline/comparar.py` (**`### m5 comparar`**), `python pipeline/oom.py` (**`### m6 oom`**) y `python verificar.py` (**`### m7 verificar`**), y los agrega a `laptop.log`.
3. `python3 contenido.py <carpeta>`.
4. Ajusta los textos con supuestos (ver `corridas/LEEME.md`): la nota de «m4 medir», el precálculo «contexto», el «ojo» del paso 5, los tiempos de `CLAUDE.md` y el repaso.
5. `check.mjs`, merge y push.

**Supuestos que la corrida confirma o cambia** (y dónde se toca si cambian):
- La imagen `pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime` corre con el driver de Windows de la estación 2 (rama ≥ 580) en una RTX 2060 (Turing, cc 7.5): `versiones` dice `cuda=13.2` y `cc=7.5` → si PyTorch dice que la GPU no está soportada o el driver es viejo, se cambia `IMAGEN` en `medir.sh` (otra variante de CUDA) y la prueba de `scripts`.
- `nvidia-smi.exe` responde desde WSL (`### windows` con una línea de la GPU) → si no, se ajusta `SMI_WIN` en `medir.sh`.
- Lo que usa Windows (supuesto 300 MiB) y el contexto de CUDA (400 MiB) → no se cambian en `caso.env`: salen en `comparacion.md`. Si el contexto pasa de ≈ 600 MiB, se revisa el texto del precálculo «contexto».
- La cuenta cae dentro de 20 % del pico medido en todas las filas → si no, se busca el bloque que falta (por ejemplo, el espacio de trabajo de cuDNN) antes de tocar el margen.
- El OOM llega en la escalera, cerca de 53 → si llega mucho antes (40 o menos), lo de fuera de PyTorch es más grande de lo supuesto: se mira `fuera de PyTorch` en `comparacion.md`.
- El mensaje del OOM en WSL trae o no la línea de NVML («this process has … in use») → `oom.py` funciona sin ella; si viene, se dice en el paso 6.
- La medición de «usado» con `torch.cuda.mem_get_info` coincide con `nvidia-smi` de WSL → si no, se anota y se explica en el paso 5.
- `medir.sh` tarda ≈ 2 min → si no, se cambian los tiempos de `CLAUDE.md`, el README y la nota del paso 4.

## Fase A4: lo que quedó (2026-12-12)

**Publicado**: el commit ee5ddcf está en `main` (BUILD 97ebe2073bbd), con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-12:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js` (97ebe2073bbd);
- <https://dojo.trueml.app/gpu-casa/entrenar/> es idéntica a `dist/gpu-casa/entrenar/index.html`: 11 pasos y 7 cajas de «Salida pendiente» (los 6 comandos de la laptop del paso 9 y `m10 traer`), y los 3 comandos de la Mac del paso 10 sin salida hasta que haya capturas reales; la portada de la rama la enlaza;
- el zip <https://dojo.trueml.app/kits/gpu-casa-entrenar.zip> baja (143,436 bytes) y, recién descomprimido, trae las 9 muestras y la `entrada/` del laboratorio, y pasa `verificar.py mundo scripts entrada` con el venv de `requirements.txt`.

Antes del push se revisó que ninguna otra rama tuviera commits de `apps/taller-ai` sin merge (ninguna; `main` no había cambiado desde c0dddac).

**Lo que se construyó** (`apps/taller-ai`):
- **Kit** `kits/gpu-casa-entrenar/`:
  - `datos/bajar.sh` (Mac y Ubuntu, bash 3.2, shellcheck limpio): baja el Grocery Store Dataset del commit `fc80ba90f803d79d0383df52c5a4ac5de99ff6fc` (123,934,653 bytes), revisa su sha256 (`f2434611…70b0`), lo descomprime con Python (sin `unzip`) en `datos/GroceryStoreDataset-<commit>/` y borra la carpeta `iconic-images-and-descriptions/`. Deja la marca `.bajado-sha256`.
  - `laptop/entrenar.sh` (Ubuntu en WSL, lanzado desde la Mac por SSH; LF, shellcheck limpio), modos `escalera`, `fp32`, `fp16` y `acum`: anota `nvidia-smi.exe` de Windows, corre `pipeline/datos.py` y `pipeline/entrenar.py` **de la persona** en `pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime` con `--gpus all --ipc=host --user $(id -u):$(id -g)`, `HOME` y `TORCH_HOME` en `/kit/cache` (los pesos de ImageNet se bajan una vez), y deja `~/dojo/entrenar/escalera-cruda.txt`, `entrenamiento-<modo>.txt` y `corridas/laptop-<modo>/` (`pesos.pt`, `metricas.json`, `captura.txt`, `salida.log`, `errores.log`). Si la corrida truena, la captura dice «se detuvo» con su sección `error`.
  - `caso.env`: las 13 clases en su orden (Juice … Potato: el label es la posición), `resnet50` + `IMAGENET1K_V2`, 224 (lado corto a 256), AdamW 3e-4, 5 épocas, 4 workers, semilla 0, `DTYPE_MIXTO=float16`, `BATCH_FP32=48`, `BATCH_FP16=96`, `BATCH_ACUM=16` × `ACUMULAR=4`, la escalera (16 … 192; en la Mac 8, 16, 32), el ensayo de la Mac (16 fotos por clase, 2 épocas), `OPSET=13` con `EXPORTADOR=clasico`, la paridad (32 fotos, ≤ 0.001) y `LIBRE_MIN_MIB=512`. **[supuesto]**: los dos batches (salen de la cuenta de A3 y de las muestras), 5 épocas y la tasa.
  - `mundo/`: `comun.py`, `preprocess.py` (EXIF → RGB → 256 → recorte central 224 → media y desviación de ImageNet, y la aumentación; solo numpy y Pillow, compatible con Python 3.6 para la Jetson), `grocery/` (los índices, `classes.csv` y la `LICENSE` MIT del commit fijado), `reiniciar.py` y el esqueleto.
  - 9 **muestras** marcadas «MUESTRA del kit»: 3 fichas (copiadas de A3), 3 escaleras (el laboratorio RTX 2060: FP32 hasta 48 y FP16 hasta 96; una GTX 1660 Ti con NaN en FP16; una RTX 2050 de 4 GB) y 3 corridas del laboratorio (FP32, FP16, acumulando). Las escribió `hacer_muestras.py` con la cuenta de A3; no son de ninguna laptop. `entrada/` trae la ficha, la escalera y las 3 corridas del laboratorio.
  - `requirements.txt`: torch 2.15.0, torchvision 0.29.2, onnx 1.23.2, onnxruntime 1.32.0, onnxscript 0.7.2.
  - `verificar.py`: 11 checks (mundo, scripts, entrada, datos, paso, epoca, escalera, mac, comparar, exportar, listo), ≈ 3 s en una Mac con M4.
  - `romper.py`: 6 fallas (`dynamo`, `bf16`, `iconicas`, `etiquetas`, `sin-ipc`, `escalera-otra`).
  - El esqueleto: 22 funciones por escribir en `datos.py` (5), `entrenar.py` (6), `comparar.py` (6) y `exportar.py` (5).
- **Solución** `kits/gpu-casa-entrenar-solucion/`: los 4 archivos de `pipeline/`, `hacer_muestras.py`, `hacer_esqueleto.py`, `probar.sh` (unos minutos, con la descarga del dataset; `VENV=`, `GSD=` opcional), `probar-fallas.sh` (≈ 2 min) y `contenido.py`. Lo de la laptop sale de `corridas/laptop.log` (`corridas/LEEME.md` dice qué secciones); si no está, `salida: null`.
- **Página** `/gpu-casa/entrenar/`: 5 precálculos (clases, fp16, batch, pasos, tiempo), 18 conceptos, 11 pasos (0 el kit · 1 elegir · 2 datos · 3 el paso · 4 la época · 5 la escalera · 6 la Mac · 7 comparar · 8 exportar · 9 la laptop · 10 listo), 11 objetivos del Solo, 6 fallas y 4 prompts.

**Probado en la Mac** (M4, macOS 26, Python 3.14.3, el venv de `requirements.txt`):
- El dataset real: 3,486 fotos de las 13 clases (train 1,710, val 175, test 1,601; Soy-Milk sin val), todas de 348 px o más (3,224 de 348×348, 240 de 348×464, 22 de 464×348); `classes.csv` tiene 43 clases gruesas (ids 0–42), aunque el README del dataset diga 42.
- La escalera en MPS: FP32 38.9, 43.2 y 44.8 fotos/s con batch 8, 16 y 32; FP16 34.9 a 41.5 (en la Mac, FP16 no acelera). Tarda ≈ 11 s.
- El ensayo (16 fotos por clase, 2 épocas, FP32 batch 16, MPS): exactitud de prueba 0.8702 en 208 fotos; 15 de 16 Satsumas salieron Orange. Tarda ≈ 78 s; los pesos pesan 94.4 MB.
- Una época con **todas** las fotos en MPS (FP32 batch 16, a mano): 37.6 fotos/s, 45 s; val 0.8971 y prueba 0.9382 después de 1 época.
- `exportar.py` (≈ 5 s): opset 13 escrito, 122 nodos, 94.1 MB; paridad 32/32 con batch 1 (9.54e-06) y batch 32 (7.63e-06). Con `dynamo=True` y `opset_version=13`, PyTorch 2.15 escribe opset 18 (lo avisa en un warning) y un `.onnx` de 0.2 MB más un `.onnx.data` de 94 MB.
- `verificar.py` da 11/11 con la solución; con el esqueleto, 3/11 y cada check dice su paso. Las 6 fallas rompen su check y se arreglan; al final 11/11.
- `entrenar.sh` con un `docker` de mentira que corre el contenedor como proceso local en MPS: los modos `escalera` y `fp32` (1 época) dejan su captura y su carpeta como en la laptop.
- El zip de `dist/` (143 KB), recién descomprimido, pasa `verificar.py mundo scripts entrada`.
- **No se probó**: nada con CUDA. `entrenar.sh` no ha corrido en la laptop, ni la imagen con CUDA 13.2 en Turing, ni FP16 con tensor cores, ni el OOM real, ni `--ipc=host` con 4 workers. Las cifras de la laptop en la página son de las MUESTRAS.

**Revisión de hechos** (2026-12-12, fuentes oficiales; notas en la carpeta de la sesión, `a4-revision-hechos.md`):
- **PyTorch 2.15**: la receta de AMP y la de acumular (`loss / iters_to_accumulate`, step/update/zero_grad cada N; `update` solo donde hubo `step`) de `notes/amp_examples`; `GradScaler`: `init_scale=2**16`, `backoff_factor=0.5`, `growth_interval=2000`, y `step` se salta si hay inf/NaN (`torch/amp/grad_scaler.py`); el device de `GradScaler` documentado es `cuda` o `cpu`, y el de `autocast` no lista `mps` (en el código existen y corrieron en la Mac; la página lo dice así).
- **ONNX**: `dynamo=True` es el de omisión desde 2.9 (`onnx_export`); el exportador TorchScript avisa que está deprecado, sin versión de retiro; «TensorRT 8.2 supports operators up to Opset 13» (`onnx-tensorrt`, rama 8.2-GA, `docs/operators.md`).
- **torchvision**: `ResNet50_Weights.IMAGENET1K_V2`, acc@1 80.858, 97.8 MB.
- **NVIDIA**: tensor cores de FP16 desde Volta y Turing (guía de mixed precision); BF16 en tensor cores con Ampere (guía de Ampere); `torch.cuda.is_bf16_supported(including_emulation=True)` por omisión (código de 2.15).
- **README de PyTorch** (v2.15.0): `--ipc=host` o `--shm-size` para la memoria compartida de los workers.
- **Grocery Store Dataset** (README del commit fijado): fotos tomadas por los autores con un celular; las iconic images «we have downloaded» (por eso se excluyen); 42 clases gruesas en el README contra 43 en `classes.csv`.
- **Docker Hub**: `pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime` existe (2026-10-28, ≈ 3.3 GB comprimida); que traiga torchvision se deduce de su Dockerfile: lo confirma el paso `m9 imagen` de la hoja.
- **Sin fuente oficial, y dicho así**: los batches 48 y 96 (cuenta de A3 + supuestos), la aceleración de FP16 en la RTX 2060 (la muestra dice × 1.79), los tiempos de la laptop y que 5 épocas basten.

**Decisiones sin el dueño** (regla 9):
- **13 clases gruesas** (jugos, yogures, leches, Soy-Milk, Soyghurt, 4 frutas, 2 cítricos, pimiento, jitomate, papa): las del plan; el orden de `CLASES_GRUESAS` es el contrato de labels que viaja a la Jetson.
- **Toda la red entrenable**, AdamW 3e-4, 5 épocas, aumentación suave (recorte 35–100 % y espejo): con 1,710 fotos y pesos de ImageNet basta; la Mac llegó a 0.94 de prueba con 1 época.
- **FP16 con GradScaler**, no BF16: Turing no tiene BF16 en hardware (la falla `bf16` lo enseña).
- **Exportador clásico con opset 13**: el único de PyTorch 2.15 que escribe un opset que TensorRT 8.2 lee; `exportar.py` revisa el opset escrito en el archivo, no el pedido.
- **El modelo que se lleva la Jetson sale de la corrida FP16 de la laptop** (si `comparar.py` recomienda FP16; si no, de la FP32). Mientras no exista, `modelo/` sale del ensayo de la Mac y lo dice («NO es el modelo del caso»).
- **La laptop corre el `entrenar.py` de la persona**, no uno del kit: es lo que se aprende. Para la hoja del dueño, se usa el de la solución.
- **Batch recomendado**: el más grande de la escalera que deja ≥ 512 MiB libres (igual que A3).

**Para la rama «IA en el borde»** (lo que se lleva la Jetson):
- En la Mac del dueño, después de la hoja: `~/dojo-a4/modelo/` con `model.onnx` (≈ 94 MB, opset 13, entrada `input` [batch, 3, 224, 224] float32 normalizada, salida `logits` [batch, 13]), `labels.json` (las 13 clases en orden), `preprocesado.json` (los pasos y las medias/desviaciones), `paridad.json` (las 32 fotos de test, sus rutas relativas y los logits de PyTorch, para comparar el engine de TensorRT) y `export.json` (de qué pesos salió, sus huellas y la paridad). El preprocesado que debe correr la Jetson es `mundo/preprocess.py` del kit (Python 3.6, numpy y Pillow).
- Los pesos de origen: `~/dojo-a4/corridas/laptop-fp16/pesos.pt` (≈ 94 MB, con `meta`: clases, precisión, batch, versiones). Ni los pesos ni el ONNX van a git.
- Si la rama B llega antes que la corrida del dueño, puede ensayar con el `modelo/` del ensayo de la Mac (`python pipeline/exportar.py` con `corridas/mac/pesos.pt`): misma forma y mismo contrato, exactitud de juguete. `export.json` lo dice en `entrenado.subconjunto`.

### Hoja de corrida para el dueño (estación 4, ≈ 35 min con la laptop, más las descargas)

Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`). Todo va en la **Mac**; la laptop recibe los comandos por SSH. Pide la estación 2 hecha (`ssh laptop-dojo` entra y `docker run --gpus all` ve la GPU) y, si se puede, la 3 (la imagen de PyTorch ya bajada). Se usa el pipeline de la **solución**: el del kit es el esqueleto.

0. **Preparar** · **Mac** · ≈ 3 min (más ≈ 124 MB de fotos). No se pega nada.
   ```bash
   cd ~/Documents/ML_from_scratch && git pull
   cp -R apps/taller-ai/kits/gpu-casa-entrenar ~/dojo-a4
   cp -R apps/taller-ai/kits/gpu-casa-entrenar-solucion/pipeline ~/dojo-a4/pipeline
   cd ~/dojo-a4
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   cp /ruta/a/gpu-casa-identifica/equipo.json entrada/equipo.json   # la ficha real de la estación 1
   bash datos/bajar.sh
   python pipeline/datos.py
   python pipeline/entrenar.py escalera --dispositivo mps --batches 8,16,32 --salida corridas/mac/escalera.txt
   python pipeline/entrenar.py entrenar --dispositivo mps --precision fp32 --batch 16 --subconjunto 16 --epocas 2 --salida corridas/mac
   python verificar.py mundo scripts datos mac
   ```
   - Lo que deberías ver al final: 4/4 en verde. Si `entrada` falla después, es que tu ficha es de otra tarjeta que las muestras: es lo esperado hasta traer tus capturas (paso 9).
   - En Windows, cierra lo que use la GPU (juegos, videos, pestañas con video). Deja la laptop conectada: no tiene batería.
1. **`### m9 imagen`** · **Mac** · segundos (o la descarga de ≈ 3.3 GB si no hiciste la estación 3).
   ```bash
   ssh laptop-dojo 'docker run --rm --gpus all pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime python -c "import torch, torchvision, PIL; print(torch.__version__, torchvision.__version__, PIL.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0), torch.cuda.get_device_capability(0), torch.cuda.is_bf16_supported(), torch.cuda.is_bf16_supported(including_emulation=False))"'
   ```
   - Lo que deberías ver (no medido): `2.15.0 0.29.2 … True NVIDIA GeForce RTX 2060 (7, 5) True False`. Si no hay torchvision, para aquí y manda esto: `entrenar.sh` lo necesita.
2. **`### m9 copiar`** · **Mac** · segundos.
   ```bash
   ssh laptop-dojo 'mkdir -p ~/dojo/entrenar'
   tar -czf - caso.env mundo pipeline laptop datos/bajar.sh | ssh laptop-dojo 'tar -xzf - -C ~/dojo/entrenar'
   ssh laptop-dojo 'ls ~/dojo/entrenar ~/dojo/entrenar/pipeline'
   ```
3. **`### m9 bajar`** · **Mac** · ≈ 1 min (≈ 124 MB en la laptop). Pide `curl` y `python3` en Ubuntu (vienen en la imagen de WSL).
   ```bash
   ssh laptop-dojo 'bash ~/dojo/entrenar/datos/bajar.sh'
   ```
4. **`### m9 escalera`** · **Mac** · ≈ 3 min.
   ```bash
   caffeinate -i ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh escalera'
   ```
   - Pega todo (la captura completa, de `# escalera` a `### fin`).
   - Lo que deberías ver (la cuenta de A3, no medido): FP32 hasta ≈ 48–53 y FP16 hasta ≈ 96–103, cada una con su `-oom`. **Si FP32 no llega a 48 o FP16 a 96**: cambia `BATCH_FP32`, `BATCH_FP16` (y si hace falta `BATCH_ACUM`) en `~/dojo-a4/caso.env` al último batch de su sección que dejó ≥ 512 MiB libres, y vuelve a copiar con `scp caso.env laptop-dojo:~/dojo/entrenar/`. Anótalo en `laptop.log`.
5. **`### m9 fp32`** · **Mac** · ≈ 5 min (la primera corrida baja 97.8 MB de pesos de ImageNet a `~/dojo/entrenar/cache/`).
   ```bash
   caffeinate -i ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh fp32'
   ```
6. **`### m9 fp16`** · **Mac** · ≈ 4 min.
   ```bash
   caffeinate -i ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh fp16'
   ```
   - Lo que deberías ver: en la época 1, algunos pasos `saltados` y la `escala` bajando desde 65,536. Muchos saltados en todas las épocas, o `no_finitas` > 0, es un problema: pégalo igual.
7. **`### m9 acum`** · **Mac** · ≈ 6 min.
   ```bash
   caffeinate -i ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh acum'
   ```
   - Si alguna de las 4 truena con «bus error» o habla de shared memory, pega también `ssh laptop-dojo 'cat ~/dojo/entrenar/corridas/laptop-fp16/errores.log | tail -30'` (con el modo que tronó).
8. **`### m10 traer`** · **Mac** · ≈ 1 min.
   ```bash
   mkdir -p entrada/anteriores && mv entrada/escalera-cruda.txt entrada/entrenamiento-*.txt entrada/anteriores/
   scp 'laptop-dojo:~/dojo/entrenar/*.txt' entrada/
   mkdir -p corridas && scp -r laptop-dojo:~/dojo/entrenar/corridas/laptop-fp16 laptop-dojo:~/dojo/entrenar/corridas/laptop-fp32 corridas/
   grep -c "^### fin" entrada/*.txt
   ```
9. **`### m10 comparar`**, **`### m10 exportar`** y **`### m10 verificar`** · **Mac** · ≈ 15 s.
   ```bash
   python pipeline/comparar.py
   python pipeline/exportar.py          # si comparacion.md recomienda FP32: --pesos corridas/laptop-fp32/pesos.pt
   python verificar.py
   ```
   - Lo que deberías ver: 11/11, y `listo` diciendo «tu laptop» y que `modelo/` salió de la corrida de la laptop.
10. **Manda a la sesión**: `laptop.log`, `entrada/equipo.json`, las 4 capturas de `entrada/`, `comparacion.md` y `modelo/export.json`. Los pesos y `modelo/model.onnx` se quedan en `~/dojo-a4/` (son para la Jetson; no van a git).

**Después de la corrida** (la sesión que la reciba): pegar `laptop.log` en `kits/gpu-casa-entrenar-solucion/corridas/`, seguir `corridas/LEEME.md` (rehacer la página con `contenido.py`), y revisar que sigan siendo ciertos los supuestos de arriba: los batches, la aceleración de FP16, los pasos saltados, la exactitud, los tiempos de la laptop en `CLAUDE.md`, el README y la página, y que la imagen trae torchvision.

## Fase A5: lo que quedó (2026-12-12)

**Publicado**: el commit 75e16d8 está en `main` (BUILD 05f8d00f9d92), con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-12:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js` (05f8d00f9d92);
- <https://dojo.trueml.app/gpu-casa/cuantizar/> es idéntica a `dist/gpu-casa/cuantizar/index.html`: 8 pasos, y 8 cajas de «Salida pendiente» (los 7 comandos de la laptop del paso 6 y `m7 traer`), más los 2 comandos de la Mac del paso 7 que esperan las capturas reales; la portada de la rama la enlaza;
- el zip <https://dojo.trueml.app/kits/gpu-casa-cuantizar.zip> baja (127,929 bytes) y, recién descomprimido, pasa `python3 verificar.py mundo scripts entrada` (3/3, sin venv).

Antes del push se revisó que ninguna otra rama tuviera commits de `apps/taller-ai` sin merge (ninguna; `main` no había cambiado desde 61c5100).

**Lo que se construyó** (`apps/taller-ai`):
- **Kit** `kits/gpu-casa-cuantizar/` (solo la biblioteca estándar de Python en la Mac; sin venv):
  - `laptop/motor.sh` (Ubuntu en WSL, lanzado desde la Mac por SSH; LF, shellcheck limpio): `arrancar <config>`, `parar`, `estado`. Un contenedor `dojo-motor` a la vez, publicado **solo** en `127.0.0.1:8000`. vLLM: `vllm/vllm-openai:v0.35.0` con `--dtype half --max-model-len <ctx> --max-num-seqs 1 --no-enable-prefix-caching --gpu-memory-utilization 0.90`, razonamiento apagado (`enable_thinking` false), `VLLM_LOGGING_LEVEL=DEBUG` (el backend de atención y el kernel de AWQ solo salen en DEBUG), cache de Hugging Face en `cache/hf`. llama.cpp: `ghcr.io/ggml-org/llama.cpp:server-cuda12-v1.1.1` con `-ngl 99 -c 4096 -np 1 --reasoning off -lv 4`, el PTX de Turing compilado una vez en `cache/nv`. Deja `~/dojo/cuantizar/capturas/<config>.txt`: `windows-antes` y `windows-arriba` (`nvidia-smi.exe`), el comando, los segundos hasta contestar, las líneas del log que dicen memoria y backend (las primeras 120) y, si no arrancó, `error`.
  - `laptop/bench.sh`: `llama-bench -m llama-2-7b.Q4_0.gguf -ngl 99 -fa 0,1` en `ghcr.io/ggml-org/llama.cpp:full-cuda12-v1.1.1` → `capturas/bench.txt` (dispositivo, tabla, duración).
  - `laptop/bajar.sh` (Mac y Ubuntu): `q4` (Qwen3-4B-Q4_K_M.gguf del repo oficial `Qwen/Qwen3-4B-GGUF` en un commit fijo, 2,497,280,256 bytes) o `llama2` (TheBloke, 3,825,807,040 bytes), con reanudación, tamaño y sha256.
  - `mac/correr.sh <config>`: arranca el motor por SSH, abre el túnel 8500 → 8000, corre `pipeline/cliente.py todo`, para el motor y trae la captura a `entrada/<config>/` (lo viejo, a `entrada/anteriores/`). `mac/ensayo.sh`: el mismo GGUF con `llama-server` de Homebrew en 127.0.0.1:8501 → `corridas/mac-q4/`; `ensayo.sh bench` → `corridas/mac-bench.txt`.
  - `caso.env`: imágenes, modelos y commits (`REV_4B_AWQ`, `REV_17B`, `REV_4B`), `VLLM_DTYPE=half`, `UTIL=0.90`, `CONTEXTO=4096`, `CONTEXTO_17B=1024`, `PROGRAMA_GIB=1.5`, `PROGRAMA_LLAMA_GIB=0.5`, `WINDOWS_MIB=300`, `ESPERA_S=1500`, medir (128 tokens, 1 de calentamiento, 3 repeticiones, temperatura 0, semilla 7) y el examen (40 tokens, 2 vueltas), como en IA Privada 2. **[supuesto]**: `UTIL`, `WINDOWS_MIB`, `PROGRAMA_GIB`, `PROGRAMA_LLAMA_GIB`, `CONTEXTO_17B`.
  - `mundo/`: `comun.py`, `catalogo.json` (4 modelos con bytes, capas y cabezas de KV; 5 configuraciones; la RTX 2060 a 336 GB/s; la tabla pública de llama-bench), `ia-privada-2/` (examen y prompts copiados con su sha256), `reiniciar.py` y el esqueleto.
  - 15 **muestras** marcadas «MUESTRA del kit»: 3 fichas, 6 capturas (las 4 configuraciones del laboratorio RTX 2060, una RTX 2050 de 4 GB y un bench) y 6 resultados. Las escribió `hacer_muestras.py`: las memorias, con la cuenta de `cabe.py` e IA Privada 7; las velocidades, inventadas a propósito entre la RTX 2060 SUPER y la GTX 1660 Ti Mobile de la tabla pública. No son de ninguna laptop.
  - `verificar.py`: 10 checks (mundo, scripts, entrada, cabe, cliente, examen, captura, mac, tabla, listo), ≈ 3 s; `cliente` y `examen` levantan un motor de mentiras que habla como vLLM y como llama-server. `entrada` lee la tarjeta de cada captura con el código del kit, así pasa desde el paso 0.
  - `romper.py`: 6 fallas (`bf16`, `util-uno`, `max-len-17b`, `con-thinking`, `captura-otra`, `puerto-abierto`).
  - El esqueleto: 19 funciones por escribir en `cabe.py` (4), `cliente.py` (6), `captura.py` (6) y `tabla.py` (3).
- **Solución** `kits/gpu-casa-cuantizar-solucion/`: los 4 archivos de `pipeline/`, `hacer_muestras.py`, `hacer_esqueleto.py`, `probar.sh` (≈ 5 min con el ensayo y el bench de la Mac; `GGUF_DIR=` con los dos GGUF ya bajados), `probar-fallas.sh` (≈ 1 min) y `contenido.py`. Lo de la laptop sale de `corridas/laptop.log` (`corridas/LEEME.md` dice qué secciones); si no está, `salida: null`. `corridas/mac-q4/` y `mac-bench.txt`: el ensayo real de la Mac.
- **Página** `/gpu-casa/cuantizar/`: 5 precálculos (pesos, kv, presupuesto, tope, tiempos), 14 conceptos, 8 pasos (0 el kit · 1 los modelos · 2 qué cabe · 3 el cliente · 4 examen y ensayo · 5 las capturas · 6 la laptop · 7 la tabla), 10 objetivos del Solo, 6 fallas y 4 prompts.

**Probado en la Mac** (M4, macOS 26, Python 3.14.3, llama.cpp 1.1.0 de Homebrew, build 12774):
- `cabe.py` con la ficha de MUESTRA (RTX 2060, 6,144 MiB): AWQ 10,318 tokens de KV (lo mismo que reportó vLLM en IA Privada 7), GGUF 20,980, el 1.7B en FP16 1,081 (por eso su contexto va en 1,024), el 4B en FP16 no cabe; con `--vram 4096`, solo el GGUF (6,416 tokens). Topes de escritura: 126, 134, 83 y 42 tokens/s.
- El ensayo con el GGUF de verdad en Metal (`mac/ensayo.sh`, ≈ 1.5 min): corto, TTFT ≈ 305 ms y 36 tokens/s al escribir; largo (2,930 tokens), ≈ 279 tokens/s al leer, TTFT ≈ 10.5 s y ≈ 31 al escribir; examen 12/12 en las 2 vueltas, sin `<think>`. El log de `llama-server`: 2,375.91 MiB de pesos en la GPU, 304.28 en la CPU (el embedding), **KV 576.00 MiB** para 4,096 tokens (la cuenta, exacta), 37/37 capas, flash attention prendido.
- `llama-bench` (Llama 2 7B Q4_0, Metal, 4 hilos, ≈ 90 s): tg128 24–25 tokens/s y pp512 141–184 según la corrida.
- `verificar.py`: 10/10 con la solución; con el esqueleto, 3/10 (`mundo`, `scripts`, `entrada`) y cada check dice su paso. Las 6 fallas rompen su check y se arreglan; al final 10/10.
- El zip de `dist/` (≈ 125 KB), recién descomprimido, pasa `verificar.py mundo scripts entrada`.
- **No se probó**: nada con CUDA. `motor.sh`, `bench.sh` y `correr.sh` no han corrido contra la laptop; las cifras de la laptop en la página son de las MUESTRAS.

**Revisión de hechos** (2026-12-12, fuentes oficiales; notas en la carpeta de la sesión, `a5-revision-hechos.md`):
- **vLLM v0.35.0** (2026-12-08): imagen ≈ 10 GB con CUDA 13.2 y la arquitectura 7.5 compilada; en Turing elige `TRITON_ATTN` (FlashAttention pide 8.0) y AWQ va por Marlin (`AutoAWQMarlinLinearMethod`), las dos cosas en DEBUG. `--gpu-memory-utilization` vale 1.0 de omisión con la KV cache extensible y 0.92 sin ella. Los mensajes de BF16 («…compute capability of at least 8.0…»), de KV corto («…estimated maximum model length is N») y de contexto («maximum context length is N tokens») se copiaron del código.
- **llama.cpp v1.1.1** (2026-12-04): `server-cuda12` y `full-cuda12` traen CUDA 12.8.1 (driver de Windows ≥ 572.61; el 621.47 de la estación 2 alcanza); `cuda13` pide R620. Turing va como PTX y se compila la primera vez.
- **Qwen3-4B**: 36 capas, 8 cabezas de KV, 128 por cabeza (144 KiB por token); **Qwen3-1.7B**: 28 capas (112 KiB). Bytes de Hugging Face en commits fijos.
- **Tabla pública**: la discusión 15013 de ggml-org/llama.cpp (Llama 2 7B Q4_0, `-ngl 99 -fa 0,1`): RTX 2060 SUPER 60.04 tokens/s en tg128, Tesla T4 46.38, GTX 1660 41.35, RTX 2070 SUPER 88.06, GTX 1660 Ti Mobile 46.46.
- **RTX 2060 de laptop**: 336 GB/s (la Max-Q, 264).
- **Sin fuente oficial, y dicho así**: `UTIL=0.90` y los 300 MiB de Windows (de IA Privada 7 y de A3), el programa de vLLM ≈ 1.5 GiB y el de llama.cpp ≈ 0.5, los tiempos de la laptop y las velocidades de las muestras.

**Decisiones sin el dueño** (regla 9):
- **Imagen `cuda12` de llama.cpp**, no `cuda13`: corre con cualquier driver ≥ 572.61; la `cuda13` pide R620 y no se sabe si el 621.47 de la estación 2 basta para su compilación JIT.
- **Q4_K_M del repo oficial de Qwen**: la receta 4 bits que Qwen publica; Llama 2 7B Q4_0 solo para el bench, igual que la tabla pública.
- **El 4B en FP16 con `--load-format dummy`**: ocupa lo mismo y no se bajan 8 GB solo para ver el OOM.
- **`UTIL=0.90`**: lo que IA Privada 7 usó en esta misma tarjeta; deja ≈ 300 MiB a Windows.
- **`CONTEXTO_17B=1024`**: el 1.7B en FP16 deja ≈ 1,081 tokens de KV; con 4,096 vLLM no arranca (la falla `max-len-17b` lo enseña). Su prompt largo queda rechazado (HTTP 400), y la tabla lo dice.
- **La regla de decisión**: de IA Privada 2 (`TOPE_FALLAS=1`): entre las que arrancan, no fallan más de una pregunta en ninguna vuelta y no «piensan», gana el modelo más grande; con el mismo modelo, el motor que escribe más rápido para una persona, **provisional** hasta la estación 6 (carga). Con las muestras gana `q4-llama`.
- **El motor solo en 127.0.0.1** y la Mac por túnel de SSH: ni vLLM ni llama-server traen llave por omisión (la falla `puerto-abierto`).

**Para la estación 6** (servir bajo carga): las dos configuraciones del 4B (`awq-vllm` y `q4-llama`) con sus capturas reales en `~/dojo-a5/entrada/`, la regla de decisión de `tabla.py` y los tokens de KV que reportó cada motor (cuántas personas caben con 4,096 tokens: `KV ÷ 4,096`). El motor que gane con carga reemplaza la decisión provisional.

### Hoja de corrida para el dueño (estación 5, ≈ 1 h con la laptop la primera vez, casi todo descargas)

Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`). Todo va en la **Mac**; la laptop recibe los comandos por SSH. Pide la estación 2 hecha (`ssh laptop-dojo` entra y `docker run --gpus all` ve la GPU) y ≈ 30 GB libres en WSL. Se usa el pipeline de la **solución**: el del kit es el esqueleto.

0. **Preparar** · **Mac** · ≈ 5 min (más ≈ 2.5 GB del GGUF). No se pega nada.
   ```bash
   cd ~/Documents/ML_from_scratch && git pull
   cp -R apps/taller-ai/kits/gpu-casa-cuantizar ~/dojo-a5
   cp -R apps/taller-ai/kits/gpu-casa-cuantizar-solucion/pipeline ~/dojo-a5/pipeline
   cd ~/dojo-a5
   brew install llama.cpp
   cp /ruta/a/gpu-casa-identifica/equipo.json entrada/equipo.json   # la ficha real de la estación 1
   bash laptop/bajar.sh q4
   python3 pipeline/cabe.py
   bash mac/ensayo.sh
   python3 verificar.py mundo scripts cabe cliente examen mac
   ```
   - Lo que deberías ver al final: 6/6 en verde. `entrada` falla con tu ficha real («es de otra laptop»): es lo esperado, las capturas de `entrada/` son MUESTRAS de otra tarjeta hasta el paso 3.
   - En Windows, cierra lo que use la GPU (juegos, videos, pestañas con video). Deja la laptop conectada: no tiene batería.
1. **`### m6 copiar`** · **Mac** · segundos.
   ```bash
   ssh laptop-dojo 'mkdir -p ~/dojo/cuantizar'
   tar -czf - caso.env laptop | ssh laptop-dojo 'tar -xzf - -C ~/dojo/cuantizar'
   ssh laptop-dojo 'ls ~/dojo/cuantizar ~/dojo/cuantizar/laptop'
   ```
2. **`### m6 bajar`** · **Mac** · ≈ 3 min (≈ 2.5 GB en la laptop). Pide `curl` y `python3` en Ubuntu.
   ```bash
   ssh laptop-dojo 'bash ~/dojo/cuantizar/laptop/bajar.sh q4'
   ```
3. **`### m6 awq-vllm`** · **Mac** · ≈ 25 min la primera vez (la imagen de vLLM, ≈ 10 GB, y el modelo, 2.7 GB); ≈ 6 después.
   ```bash
   caffeinate -i bash mac/correr.sh awq-vllm
   ```
   - Pega todo lo que imprime (incluye la captura del motor y las líneas del cliente).
   - Lo que deberías ver (la cuenta, no medido): `estado=listo`; «Available KV cache memory» ≈ 1.4 GiB y «GPU KV cache size» ≈ 10,318 tokens; `TRITON_ATTN` y `Marlin`. **Si no arranca**, pega también `cat entrada/awq-vllm/captura.txt` y `python3 pipeline/captura.py`, y sigue con los demás.
4. **`### m6 q4-llama`** · **Mac** · ≈ 8 min la primera vez (la imagen, ≈ 2.5 GB, y la compilación del PTX); ≈ 3 después.
   ```bash
   caffeinate -i bash mac/correr.sh q4-llama
   ```
   - Lo que deberías ver: «CUDA0 model buffer size» ≈ 2,376 MiB, «KV buffer size = 576.00 MiB», `offloaded 37/37 layers`, `flash_attn = enabled`.
5. **`### m6 fp16-17b-vllm`** · **Mac** · ≈ 8 min (el modelo, 4.1 GB).
   ```bash
   caffeinate -i bash mac/correr.sh fp16-17b-vllm
   ```
   - Lo que deberías ver: «GPU KV cache size» ≈ 1,081 tokens y, en la velocidad, el prompt largo rechazado con «maximum context length is 1024 tokens». Si no arranca por KV, pega la captura: el contexto que sí cabe sale en el error.
6. **`### m6 fp16-4b-vllm`** · **Mac** · ≈ 3 min. No baja los 8 GB del modelo (pesos al azar).
   ```bash
   caffeinate -i bash mac/correr.sh fp16-4b-vllm
   ```
   - Lo que deberías ver: `estado=no-arranco` y un «CUDA out of memory» en la sección `error`. **Si en lugar de eso arranca** (WSL a veces presta memoria del sistema a la GPU), pégalo igual: es un hallazgo.
7. **`### m6 bench`** · **Mac** · ≈ 10 min la primera vez (3.8 GB de Llama 2 y la imagen «full», ≈ 3.5 GB); el bench, ≈ 5 min.
   ```bash
   ssh laptop-dojo 'bash ~/dojo/cuantizar/laptop/bajar.sh llama2 && bash ~/dojo/cuantizar/laptop/bench.sh'
   ```
   - Lo que deberías ver: `Device 0: NVIDIA GeForce RTX 2060, compute capability 7.5` y 4 filas. Si la cuenta del ancho de banda manda, tg128 entre la GTX 1660 Ti Mobile (46.5) y la RTX 2060 SUPER (60.0).
8. **`### m7 traer`** · **Mac** · segundos.
   ```bash
   mkdir -p entrada/anteriores && mv entrada/bench.txt entrada/anteriores/bench-muestra.txt
   scp laptop-dojo:~/dojo/cuantizar/capturas/bench.txt entrada/bench.txt
   python3 pipeline/captura.py | tail -5
   ```
9. **`### m7 tabla`** y **`### m7 verificar`** · **Mac** · ≈ 5 s.
   ```bash
   python3 pipeline/cabe.py && python3 pipeline/tabla.py
   python3 verificar.py
   ```
   - Lo que deberías ver: 10/10, y `listo` diciendo «tu laptop» con la configuración que se queda.
10. **Manda a la sesión**: `laptop.log`, `entrada/equipo.json`, las 4 carpetas de `entrada/` (`captura.txt`, `velocidad.json`, `examen.json`), `entrada/bench.txt`, `prediccion.md` y `tabla.md`. Los modelos se quedan en la laptop y en `~/dojo-a5/modelos/`.

**Supuestos que confirma la corrida**:
- vLLM 0.35 en WSL2 arranca con la KV cache extensible (memoria virtual de CUDA); si no, con `UTIL=0.90` puede no alcanzar la memoria libre (el error «Free memory on device…»).
- La memoria usada de `nvidia-smi.exe` incluye lo de los contenedores de WSL (así se calcula lo que tomó cada motor).
- `--load-format dummy` no baja los pesos (solo `config.json`), y el 4B en FP16 da OOM en vez de caer a la memoria del sistema.
- El driver 621.47 compila el PTX de Turing de llama.cpp (la primera vez tarda unos minutos).
- Las líneas `TRITON_ATTN` y `MarlinLinearKernel` aparecen con `VLLM_LOGGING_LEVEL=DEBUG`.
- Los tiempos de la laptop de `CLAUDE.md`, el README y la página, y los 10,318 / 1,081 tokens de KV.

**Después de la corrida** (la sesión que la reciba): pegar `laptop.log` en `kits/gpu-casa-cuantizar-solucion/corridas/`, copiar las capturas reales a `corridas/` como referencia, seguir `corridas/LEEME.md` (rehacer la página con `contenido.py`) y revisar los supuestos de arriba y los de `caso.env`.

## Fase A6: lo que quedó (2026-12-12)

**Publicado**: el commit 137f665 está en `main` (BUILD cdff720f3310), con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-12:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js` (cdff720f3310);
- <https://dojo.trueml.app/gpu-casa/servir/> es idéntica a `dist/gpu-casa/servir/index.html`: 7 pasos, y 8 cajas de «Salida pendiente» (los 6 comandos de la laptop del paso 5 y los 2 de la Mac del paso 6 que esperan las cargas reales); la portada de la rama la enlaza;
- <https://dojo.trueml.app/ia-privada/vllm/> trae, en el paso 6, el recuadro «Lo mismo en una GPU de laptop de 6 GB» con 4 cifras de la laptop pendientes; las salidas de la L40S no se tocaron;
- el zip <https://dojo.trueml.app/kits/gpu-casa-servir.zip> baja (129,537 bytes) y, recién descomprimido, pasa `python3 verificar.py mundo scripts entrada` (3/3, sin venv).

Antes del push se revisó que ninguna otra rama tuviera commits de `apps/taller-ai` sin merge (ninguna; `main` no había cambiado desde a0602a7).

**Lo que se construyó** (`apps/taller-ai`):
- **Kit** `kits/gpu-casa-servir/` (solo la biblioteca estándar de Python en la Mac; sin venv):
  - `laptop/motor.sh` v2 (Ubuntu en WSL, lanzado desde la Mac por SSH; LF, shellcheck limpio): `arrancar <vllm-omision|vllm-2|vllm-8|llama-2|llama-8>`, `parar`, `estado`. Un contenedor `dojo-motor` a la vez, publicado **solo** en `127.0.0.1:8000`, kit en `~/dojo/servir`. vLLM 0.35.0 (AWQ, `--dtype half`, sin razonamiento, cache de prefijos prendida): `vllm-omision` sin ajuste (pide 40,960 de contexto y no arranca, a propósito), `vllm-2` y `vllm-8` con `AJUSTE=(--max-model-len 4096 --gpu-memory-utilization 0.90)` y `--max-num-seqs` 2 u 8. llama.cpp v1.1.1 (`server-cuda12`): `-ngl 99 -fa on --reasoning off --metrics -lv 4`, `llama-2` con `-np 2 -c 8192` y `llama-8` con `-np 8 -c 16384`. La captura (cabecera `motor.sh v2`) agrega `a_la_vez`, `contexto`, y las líneas de `n_ctx`, `n_slots`, `kv_unified` y `max_num_seqs`.
  - `laptop/bajar.sh`: el GGUF Q4_K_M (o se copia de `~/dojo/cuantizar/modelos`).
  - `mac/carga.sh <config>`: arranca el motor por SSH, abre el túnel 8500 → 8000, corre `pipeline/carga.py`, para el motor y trae la captura a `entrada/<config>/` (lo viejo, a `entrada/anteriores/`). `mac/ensayo.sh`: el GGUF con `llama-server` de Homebrew en 127.0.0.1:8601, `-np 4 -c 8192`, escalera 1, 2, 4 → `corridas/mac-llama-4/` (anota la carga de la Mac en `### mac-ocupada`).
  - `CRITERIO.md` (escrito el 2026-12-12, antes de medir) y `caso.env`: el ajuste (`CONTEXTO=4096`, `UTIL=0.90`, `SEQS_SEGURO=2`, `SEQS_APUESTA=8`, `CTX_SLOT_SEGURO=4096`, `CTX_SLOT_APUESTA=2048`), la escalera (`PERSONAS=1,2,4,8`, `POR_PERSONA=3`, `MAX_TOKENS=256`, temperatura 0, semilla 11) y el criterio (`TTFT_P95_MS=3000`, `TPOT_P95_MS=150`, `ERRORES_MAX=0`, `DESEMPATE_MS=100`). Cada `carga.json` guarda el sha256 del criterio. **[supuesto]**: `UTIL`, `WINDOWS_MIB`, `PROGRAMA_GIB`, `PROGRAMA_LLAMA_GIB`, `TPOT_P95_MS`.
  - `mundo/`: `comun.py`, `catalogo.json` (el 4B en AWQ y GGUF, `contexto_max` 40,960, las 6 configuraciones), `preguntas.json` (48 preguntas del aula con su prompt de sistema, sha256 fijo), `ia-privada/` (`elegir.py` y `catalogo_gpu.json` de `kits/ia-privada-entrega/`, tal cual y con su sha256), `captura.py` (el lector de la estación 5, dado hecho), `reiniciar.py` y el esqueleto.
  - 12 **muestras** marcadas «MUESTRA del kit»: 3 fichas, 5 capturas y 4 cargas. Las escribió `hacer_muestras.py`: las memorias, con la cuenta de `cupo.py`; las velocidades, una fila simulada con semilla (vLLM ≈ 42 tokens/s, llama.cpp ≈ 52, inventadas). No son de ninguna laptop. Con ellas: vllm-2 y llama-2 atienden a 2, vllm-8 y llama-8 a 8, y gana `llama-8` (TTFT p95 200 contra 438 ms con 8).
  - `verificar.py`: 9 checks (mundo, scripts, entrada, cupo, carga, informe, criterio, mac, listo), ≈ 3 s; `carga` levanta un motor de mentiras con 2 slots, una fila y `/metrics` de los dos motores, y revisa que 4 personas estén en vuelo a la vez de verdad.
  - `romper.py`: 6 fallas (`sin-max-len`, `seqs-de-mas`, `llama-ctx-total`, `criterio-despues`, `carga-mezclada`, `puerto-abierto`).
  - El esqueleto: 15 funciones por escribir en `cupo.py` (5), `carga.py` (5) e `informe.py` (5).
- **Solución** `kits/gpu-casa-servir-solucion/`: los 3 archivos de `pipeline/`, `hacer_muestras.py`, `hacer_esqueleto.py`, `mezclar.py` (el archivo a medio Guiado, para `probar.sh`), `probar.sh` (≈ 3 min con el ensayo real; `GGUF_DIR=`), `probar-fallas.sh` (≈ 1 min) y `contenido.py`. Lo de la laptop sale de `corridas/laptop.log` (`corridas/LEEME.md`); si no está, `salida: null`. `corridas/mac-llama-4/`: un ensayo real de la Mac.
- **Página** `/gpu-casa/servir/`: 5 precálculos (kv, cupo, apuesta, cola, p95), 16 conceptos, 7 pasos (0 el kit · 1 el criterio · 2 el cupo · 3 la carga · 4 la escalera y el ensayo · 5 la laptop · 6 el informe), 9 objetivos del Solo, 6 fallas y 4 prompts.
- **IA Privada 3** (`content/estaciones/ia-privada-vllm.json`, paso `gpu`): el recuadro «Lo mismo en una GPU de laptop de 6 GB» (llave nueva `contraste` en `tools/schema.mjs`, dibujada por `tools/dojo.mjs`, estilos `.d-contraste` y `.d-pend` en `site/dojo.css`): modelo, contexto, la cuenta del KV y `--max-num-seqs` de los dos lados; el KV que reporta vLLM, a cuántas atiende, su TTFT p95 y el motor que se queda, **pendientes** (`null`) del lado de la laptop. Las salidas de la L40S no se tocaron.

**Probado en la Mac** (M4, macOS 26, Python 3.14.3, llama.cpp 1.1.0 de Homebrew, build 12774):
- `cupo.py` con la ficha de MUESTRA (RTX 2060, 6,144 MiB): 144 KiB por token; vLLM 10,318 tokens de KV → 2 conversaciones de 4,096 (lo mismo que `elegir.py`: 10,318 y `--max-num-seqs 2`); vllm-omision con 14,687 tokens para 40,960 pedidos → no arranca; llama.cpp 20,980 (llama-2 pide 8,192, llama-8 16,384). Con `--vram 4096`: ningún vLLM arranca; llama.cpp tendría 6,417 tokens.
- El ensayo real (`mac/ensayo.sh`, ≈ 2 min; la Mac estaba ocupada, carga del sistema ≈ 40): con 1, 2 y 4 personas, cero errores; TTFT p95 338, 405 y 801 ms; TPOT p95 49, 80 y 86 ms. Entre corridas del mismo día, el TTFT p95 con 4 osciló entre 801 y 1,245 ms. El log: `n_slots = 4, n_ctx_slot = 2048, kv_unified = 'false'` y **KV 1,152.00 MiB** para 8,192 tokens (la cuenta, exacta). Las preguntas miden ≈ 90 tokens con el prompt de sistema.
- `verificar.py`: 9/9 con la solución; con el esqueleto, 4/9 (`mundo`, `scripts`, `entrada`, `criterio`) y cada check dice su paso. Las 6 fallas rompen su check y se arreglan; al final 9/9.
- El zip de `dist/` (≈ 130 KB), recién descomprimido, pasa `verificar.py mundo scripts entrada`.
- **No se probó**: nada con CUDA. `motor.sh` y `carga.sh` no han corrido contra la laptop; las cifras de la laptop en la página son de las MUESTRAS.

**Revisión de hechos** (2026-12-12, código y documentación oficiales en los tags fijados; notas en la carpeta de la sesión, `a6-revision-hechos.md`):
- **vLLM v0.35.0**: `--max-num-seqs` vale 256 en GPUs de menos de 70 GiB con `vllm serve`; `--max-num-batched-tokens` 2048 y chunked prefill prendido. El tamaño del KV y la concurrencia salen en **una** línea: «GPU KV cache size: N tokens, Maximum concurrency for 4,096 tokens per request: X x». Métricas: `vllm:num_requests_running`, `vllm:num_requests_waiting`, `vllm:kv_cache_usage_perc` (0 a 1), `vllm:num_preemptions_total` (`gpu_cache_usage_perc` ya no existe). Las que pasan de `max-num-seqs` esperan en una fila sin tope; si se llena el KV, preemption por recálculo (FCFS: sale la última que entró). `--gpu-memory-utilization` es fracción de toda la VRAM.
- **llama.cpp v1.1.1**: `-np` vale -1 (auto: 4 slots con `kv_unified`); con `-np N` explícito, `kv_unified` apagado y cada slot recibe `n_ctx ÷ N` (múltiplo de 256). `--cont-batching` prendido; las que sobran se difieren (`llamacpp:requests_deferred`). `--metrics` apagado de omisión; **no** existe `llamacpp:kv_cache_usage_ratio`. `cache_prompt` vale true. Confirmado en la Mac con `-c 8192 -np 4`: `n_ctx_seq = 2048`, `kv_unified = 'false'`, «KV buffer size = 1152.00 MiB».
- **Qwen3-4B**: 36 capas, 8 cabezas de KV, 128 por cabeza (144 KiB por token), contexto de 40,960.
- **Sin fuente oficial, y dicho así**: `UTIL=0.90`, los 300 MiB de Windows, el programa de vLLM ≈ 1.5 GiB y el de llama.cpp ≈ 0.5, el `TPOT_P95_MS=150`, los tiempos de la laptop y las velocidades de las muestras.

**Decisiones sin el dueño** (regla 9):
- **El criterio** (antes de medir): atiende a N si con N a la vez hay cero errores, TTFT p95 ≤ 3,000 ms (el «≤ 3 s al primer token» del caso) y TPOT p95 ≤ 150 ms (supuesto: ≈ 6.7 tokens/s, más rápido que leer); «atiende» = el nivel más alto que pasa con todos los de abajo. Gana el que atiende a más; empate → menor TTFT p95; diferencia < 100 ms → llama.cpp (imagen ≈ 2.5 GB contra ≈ 10, una pieza menos). Con 4 GB, llama.cpp directo.
- **La escalera**: carga cerrada de 1, 2, 4 y 8 personas, 3 preguntas cada una, hasta 256 tokens, del mismo banco y semilla para los dos motores. 8 es el tope (el informe lo dice: puede que aguante más).
- **Segura contra apuesta**: `vllm-2` (lo que cabe lleno, la cuenta de `elegir.py`) y `vllm-8` (8, apostando a preguntas cortas: piden ≈ 27 % del KV). En llama.cpp, slots de 4,096 con 2 y de 2,048 con 8, para que los dos quepan en los 20,980 tokens.
- **Cache de prefijos prendida** en los dos motores: así se usarían (las preguntas comparten el prompt de sistema). La estación 5 la apagó para medir a una persona en limpio.
- **El motor solo en 127.0.0.1** y la Mac por túnel de SSH (la falla `puerto-abierto`).
- **Las cifras de IA Privada 3 en el recuadro**: solo cuentas (no medidas) de los dos lados; las medidas de la laptop, `null` hasta la corrida.

**Para la estación 8** (la red de la casa): el motor que diga `informe.md` con las cargas reales (con las muestras, `llama-8`: `-np 8 -c 16384`), a cuántas personas atiende con el criterio, y su TTFT p95 en ese nivel. Si la laptop atiende a menos de lo que pide el aula, la estación 8 pone la fila delante (el gateway).

### Hoja de corrida para el dueño (estación 6, ≈ 45 min con la laptop si la estación 5 ya dejó las imágenes y los modelos)

Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`). Todo va en la **Mac**; la laptop recibe los comandos por SSH. Pide la estación 2 hecha (`ssh laptop-dojo` entra y `docker run --gpus all` ve la GPU) y, de preferencia, la 5: su imagen de vLLM (≈ 10 GB) y su GGUF se reusan. El modelo AWQ sí se vuelve a bajar (≈ 2.7 GB), porque cada estación tiene su propia cache de Hugging Face (`~/dojo/servir/cache/hf`). Se usa el pipeline de la **solución**: el del kit es el esqueleto.

0. **Preparar** · **Mac** · ≈ 5 min. No se pega nada.
   ```bash
   cd ~/Documents/ML_from_scratch && git pull
   cp -R apps/taller-ai/kits/gpu-casa-servir ~/dojo-a6
   cp -R apps/taller-ai/kits/gpu-casa-servir-solucion/pipeline ~/dojo-a6/pipeline
   cd ~/dojo-a6
   cp /ruta/a/gpu-casa-identifica/equipo.json entrada/equipo.json   # la ficha real de la estación 1
   mkdir -p modelos && cp ~/dojo-a5/modelos/Qwen3-4B-Q4_K_M.gguf modelos/ 2>/dev/null || bash laptop/bajar.sh q4
   python3 pipeline/cupo.py
   bash mac/ensayo.sh
   python3 verificar.py mundo scripts cupo carga informe criterio mac
   ```
   - Lo que deberías ver al final: 7/7 en verde. Si `entrada` falla con tu ficha real es lo esperado: las capturas de `entrada/` son MUESTRAS hasta el paso 6.
   - Antes del paso 1: en Windows, cierra lo que use la GPU (juegos, videos, pestañas con video). Deja la laptop conectada: no tiene batería.
1. **`### m5 copiar`** · **Mac** · segundos (o ≈ 3 min si tiene que bajar el GGUF en la laptop).
   ```bash
   ssh laptop-dojo 'mkdir -p ~/dojo/servir/modelos'
   tar -czf - caso.env laptop | ssh laptop-dojo 'tar -xzf - -C ~/dojo/servir'
   ssh laptop-dojo 'cp ~/dojo/cuantizar/modelos/Qwen3-4B-Q4_K_M.gguf ~/dojo/servir/modelos/ 2>/dev/null || bash ~/dojo/servir/laptop/bajar.sh q4'
   ssh laptop-dojo 'ls ~/dojo/servir ~/dojo/servir/laptop ~/dojo/servir/modelos'
   ```
2. **`### m5 vllm-omision`** · **Mac** · ≈ 3 min (más ≈ 3 min de bajar el AWQ la primera vez).
   ```bash
   caffeinate -i bash mac/carga.sh vllm-omision
   ```
   - Lo que deberías ver (la cuenta de `cupo.py`, no medido): `estado=no-arranco` y, en `error`, «To serve at least one request with the model's max seq len (40960), (5.62 GiB KV cache is needed, which is larger than the available KV cache memory (≈ 2 GiB) … the estimated maximum model length is ≈ 14,687». Pega todo lo que imprime.
3. **`### m5 vllm-2`** · **Mac** · ≈ 8 min.
   ```bash
   caffeinate -i bash mac/carga.sh vllm-2
   ```
   - Lo que deberías ver: «GPU KV cache size: ≈ 10,318 tokens, Maximum concurrency for 4,096 tokens per request: ≈ 2.52x» y las 4 líneas de la escalera (1, 2, 4, 8 a la vez) sin errores; con 4 y 8, TTFT de varios segundos (la fila). **Si no arranca**, pega también `cat entrada/vllm-2/captura.txt` y `python3 mundo/captura.py`, y sigue con los demás.
4. **`### m5 vllm-8`** · **Mac** · ≈ 6 min.
   ```bash
   caffeinate -i bash mac/carga.sh vllm-8
   ```
   - Lo que deberías ver: el mismo KV que vllm-2 y la escalera sin errores. Después, `python3 -c "import json; [print(n['personas'], n['metricas']) for n in json.load(open('entrada/vllm-8/carga.json'))['niveles']]"`: `preemptions` debería quedar en 0 (la cuenta: 8 preguntas piden ≈ 27 % del KV). Pégalo debajo.
5. **`### m5 llama-2`** · **Mac** · ≈ 6 min.
   ```bash
   caffeinate -i bash mac/carga.sh llama-2
   ```
   - Lo que deberías ver: «n_slots = 2, n_ctx_slot = 4096, kv_unified = 'false'», «KV buffer size = 1152.00 MiB», `offloaded 37/37 layers` y la escalera sin errores.
6. **`### m5 llama-8`** · **Mac** · ≈ 6 min.
   ```bash
   caffeinate -i bash mac/carga.sh llama-8
   ```
   - Lo que deberías ver: «n_slots = 8, n_ctx_slot = 2048», «KV buffer size = 2304.00 MiB» y la escalera sin errores ni fila hasta 8.
7. **`### m6 informe`** y **`### m6 verificar`** · **Mac** · ≈ 5 s.
   ```bash
   python3 pipeline/cupo.py && python3 pipeline/informe.py
   python3 verificar.py
   ```
   - Lo que deberías ver: 9/9, `informe.md` sin «MUESTRA» en la primera línea, y `listo` diciendo «tu laptop» con el motor de la estación 8. **El criterio no se mueve** al ver los números.
8. **Manda a la sesión**: `laptop.log`, `entrada/equipo.json`, las 5 carpetas de `entrada/` (`captura.txt` y `carga.json`), `cupo.md` e `informe.md`. Los modelos se quedan en la laptop.

**Supuestos que confirma la corrida**:
- vLLM reporta ≈ 10,318 tokens de KV con `UTIL=0.90` en la laptop (la cuenta, con 1.5 GiB de programa y 300 MiB de Windows), y vllm-omision no arranca por KV.
- llama.cpp v1.1.1 en CUDA reserva lo mismo que en Metal (1,152 y 2,304 MiB de KV) y cabe con 8 slots.
- vllm-8 no tiene preemptions con estas preguntas.
- vllm-2 y llama-2 no pasan el criterio con 4 (la fila); vllm-8 y llama-8 sí con 8. Quién gana y por cuánto (las muestras dicen llama-8).
- Si `TPOT_P95_MS=150` (el supuesto) resulta ser lo que tumba algún nivel, el informe lo dice (`cumple()` da la razón) y el dueño decide si el supuesto se queda, **antes** de volver a medir.
- Los tiempos de la laptop de `CLAUDE.md`, el README y la página.

**Después de la corrida** (la sesión que la reciba): pegar `laptop.log` en `kits/gpu-casa-servir-solucion/corridas/`, copiar las capturas y cargas reales a `corridas/` como referencia, seguir `corridas/LEEME.md` (rehacer la página con `contenido.py`, llenar las 4 cifras pendientes del recuadro de IA Privada 3) y revisar los supuestos de arriba y los de `caso.env`.

## Fase A7: lo que quedó (2026-12-12)

**Publicado**: los commits afc3933 (la estación), 5b5bad3 (vacío) y c43c976 están en `main`. El BUILD es 7d998c1aadca, con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-12:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js` (7d998c1aadca);
- <https://dojo.trueml.app/gpu-casa/calor/> es idéntica a `dist/gpu-casa/calor/index.html`, con 8 cajas de «Salida pendiente» (m7 copiar, w7 pl, m7 pl, m7 base, m7 ventilada, m7 ajustada, m7 estable y m7 verificar), y la portada de la rama la enlaza;
- el zip <https://dojo.trueml.app/kits/gpu-casa-calor.zip> baja (393,892 bytes), es idéntico al de `dist/` y, recién descomprimido, pasa `python3 verificar.py mundo scripts entrada` (3/3, sin venv). Pesa más que el de A6 porque trae 3 registros de MUESTRA de 20 min, uno por segundo.

**Un tropiezo con el deploy, para las fases siguientes**: el push de afc3933 no llegó a Vercel. Ningún proyecto registró deploy de ese commit. El commit vacío 5b5bad3 sí llegó, pero Vercel lo canceló: el proyecto `taller-ai-engineer` tiene un paso que omite el build cuando el commit no toca `apps/taller-ai`. Por esa misma regla salen «Canceled» los commits de solo `docs/`, como el de «lo que quedó» de A6, y no pasa nada. Lo que sí desplegó fue c43c976, que agrega una línea a `kits/gpu-casa-calor-solucion/corridas/LEEME.md`: toca la app, pero no entra a `dist`. **Si el BUILD en vivo no cambia en ≈ 5 min, revisa con `vercel ls taller-ai-engineer`** y empuja un cambio real dentro de `apps/taller-ai`, no un commit vacío.

Antes del push se revisó que ninguna otra rama tuviera commits de `apps/taller-ai` sin merge: ninguna, y `main` no había cambiado desde 6175c3c.

**Lo que se construyó** (`apps/taller-ai`):
- **Kit** `kits/gpu-casa-calor/`. En la Mac usa solo la biblioteca estándar de Python, sin venv.
  - `laptop/registrador.sh`: corre en Ubuntu de WSL, con saltos de línea LF y shellcheck limpio. Cada segundo escribe una línea, con el reloj de WSL: `t,tokens,pasos,<gpu>`.
    - `tokens` es `llamacpp:tokens_predicted_total` o `vllm:generation_tokens_total`, leído de `/metrics`.
    - `pasos` es `llamacpp:n_decode_total`.
    - `<gpu>` son 10 campos de `nvidia-smi.exe` de Windows, porque dentro de WSL faltan: `timestamp,temperature.gpu,clocks.sm,clocks.max.sm,power.draw,power.limit,utilization.gpu,pstate,fan.speed,clocks_event_reasons.active`.
    - Si el driver no conoce `clocks_event_reasons`, pregunta con `--help-query-gpu` y usa `clocks_throttle_reasons`.
    - Subcomandos: `marcar <fase>`, para que las fases las marque la laptop con el mismo reloj; `parar`; y un modo sin sensores para la Mac.
  - `laptop/motor.sh` v3: `arrancar <llama|vllm>-<lugares>`, publicado solo en `127.0.0.1:8000`, con `--metrics`. El kit va en `~/dojo/calor`.
  - `laptop/bajar.sh`: baja el GGUF.
  - `windows/pl.ps1`: en ASCII, para PowerShell 5.1 como administrador.
    - Guarda `-q -d POWER` y `-q -d TEMPERATURE` (las temperaturas de freno de la tarjeta).
    - Intenta `nvidia-smi -pl` con **5 W menos** que el límite actual, desde Windows y desde WSL, y vuelve a leer `power.limit`.
    - Si el límite cambió, lo regresa (`### restaurar`).
    - Lo deja en `C:\dojo-calor\pl.txt`.
  - `mac/calor.sh <corrida> "<nota>"`: ≈ 27 min por corrida.
    - Secuencia: 30 s de reposo, el motor arrancando, 20 min de carga cerrada por el túnel 8700 → 8000, y 5 min de enfriar.
    - Trae `registro.txt`, `captura.txt` y `carga.json` a `entrada/<corrida>/`.
  - `mac/ensayo.sh`: `llama-server` de Homebrew con `-np 4`, 90 s, y el registrador sin sensores.
  - `CRITERIO.md`, escrito antes de medir, y `caso.env`.
  - `mundo/`: las 48 preguntas de A6 (con su sha256), `informe-a6.json` de MUESTRA (`llama-8`, atiende a 8) y 10 **muestras** marcadas «MUESTRA del kit». Las muestras salen de un modelo térmico con semilla: 3 corridas de laptop, el intento de `-pl` y los rotos.
  - `verificar.py`: 9 checks (mundo, scripts, entrada, curva, grafica, estable, criterio, mac, listo).
  - `romper.py`: 6 fallas (`fuente-wsl`, `pl-silencioso`, `corrida-corta`, `criterio-despues`, `registro-mezclado`, `reloj-mac`).
  - El esqueleto: funciones por escribir en `curva.py`, `grafica.py` y `estable.py`.
- **Solución** `kits/gpu-casa-calor-solucion/`:
  - `pipeline/curva.py`: filas, frenos decodificados de la máscara, la tasa de un contador que se reinicia, ventanas de 30 s, y los puntos a los 10 s y en los minutos 1, 10 y 20. Escribe `curva.json` y `curva.md`.
  - `pipeline/grafica.py`: `curva.svg` hecho solo con la biblioteca estándar. Dibuja tokens/s y temperatura contra minutos, y tokens/s contra temperatura.
  - `pipeline/estable.py`: lee `pl.txt`, aplica el criterio y escribe `estable.json` y `estable.md`.
  - `hacer_muestras.py`, `hacer_esqueleto.py`, `mezclar.py`, `probar.sh`, `probar-fallas.sh` y `contenido.py`.
  - `corridas/LEEME.md`: cómo meter la corrida del dueño.
  - `corridas/mac-ensayo/`: el ensayo real de la Mac.
- **Página** `/gpu-casa/calor/`: 4 precálculos (raya, frenos, saltos, escala), 17 conceptos, 8 pasos, 9 objetivos del Solo, 6 fallas y 4 prompts.

**Probado en la Mac** (M4, Python 3.14.3, llama.cpp 1.1.0 de Homebrew, build 12774):
- `verificar.py`: 9/9 con la solución; con el esqueleto, 4/9 (mundo, scripts, entrada, criterio), y cada check que falla dice en qué paso se escribe. Las 6 fallas rompen su check y, al arreglarlas, vuelve a 9/9.
- **El ensayo real** (4 lugares, 90 s): 27 de 27 preguntas bien y 4,593 tokens en 99 s. A los 10 s da 38.3 tokens/s (pasos × 4) y en el minuto 1, 39.1 (el contador).
  - **Lo que descubrió**: `llamacpp:tokens_predicted_total` se queda quieto y salta cuando *termina* cada respuesta. En ventanas de 10 s brinca entre 0 y 70 tokens/s.
  - `llamacpp:n_decode_total` sube en cada paso. Por eso el registrador anota los dos: el punto de 10 s usa pasos × lugares, los minutos usan el contador, y la curva va en ventanas de 30 s.
  - Sobre toda la carga, los dos coinciden: 46.2 contra 48.3 tokens/s.
- **Con las MUESTRAS** (no son de ninguna laptop), la configuración estable es «ventilada»:

  | Corrida | Retiene del minuto 1 | Temperatura (últimos 5 min) | Tokens/s sostenidos | Resultado |
  |---|---|---|---|---|
  | base | 82.6 % (186.4 → 173.4 → 119.4 → 143.3) | 87 °C | — | no pasa |
  | ventilada | 91.7 % | 83 °C | 166.9 | **gana** |
  | ajustada | 97.1 % | 75 °C | 132.6 | pasa |

- **No se probó**: nada con CUDA. `registrador.sh`, `motor.sh`, `calor.sh` y `pl.ps1` no han corrido contra la laptop.

**Revisión de hechos** (2026-12-12; notas en la carpeta de la sesión, `a7-revision-hechos.md`):
- **`nvidia-smi`** (<https://docs.nvidia.com/deploy/nvidia-smi/index.html>):
  - El renombre a «clocks event reasons» llegó con el driver 530, y `clocks_throttle_reasons.*` volvió como alias en el 535.
  - `-l 1` equivale a `-lms 1000`.
  - En Turing, `power.draw` es instantáneo; `power.draw.average` sale N/A.
  - `clocks.sm` es alias de `clocks.current.sm`.
  - `fan.speed` solo existe en productos «with dedicated fans»: en una laptop sale N/A.
  - Los sufijos de `clocks_event_reasons.*` con el prefijo nuevo no tienen una lista oficial publicada. Por eso el registrador solo pide `.active`, y la corrida revisa los demás con `--help-query-gpu`.
- **Los bits de NVML**: GpuIdle 0x1, ApplicationsClocksSetting 0x2, SwPowerCap 0x4, HwSlowdown 0x8, SyncBoost 0x10, SwThermalSlowdown 0x20, HwThermalSlowdown 0x40, HwPowerBrakeSlowdown 0x80 y DisplayClockSetting 0x100.
  - El driver 615 agrega «Board Limit» y «Reliability Violation» sin un valor hex oficial: el kit los muestra como «otro 0x…».
  - Si salen 0x8 u 0x80 con la GPU fría, el sospechoso es la alimentación (la laptop no tiene batería), no el calor.
- **`-pl`**: pide root y aplica «on supported devices from Kepler family».
  - El error en laptops («Changing power management limit is not supported for GPU: … Treating as warning and moving on. All done.») sale **del foro de NVIDIA**, y así se cita.
  - `-lgc`: «Supported on Volta+. Requires root».
  - Dynamic Boost pide Ampere en la página de Linux, así que en la 2060 el límite lo pone el firmware del fabricante.
  - Desde WSL, NVIDIA no soporta cambiar estados de la GPU.
- **Windows**: según Microsoft, el modo de energía toca la CPU; la GPU y las temperaturas quedan en manos del fabricante. No hay comando documentado para leer o cambiar ese modo (el *overlay*): el registro guarda `powercfg /getactivescheme` y el dueño anota el modo en la nota.
- **Métricas**: `llamacpp:tokens_predicted_total` es un Counter y `llamacpp:predicted_tokens_seconds` un Gauge promedio, que no se usa. El `max_tokens` de la petición gana sobre `-n`, así que se fija en cada petición. En vLLM, `vllm:generation_tokens_total`.
- **Sin fuente oficial, y dicho así**:
  - las temperaturas de freno de la RTX 2060 Mobile: el dueño las lee con `-q -d TEMPERATURE`;
  - que una HP baje la potencia sin batería;
  - el umbral de 85 °C;
  - el formato exacto de `timestamp`: lo cita una página de Dell, no NVIDIA.

**Decisiones sin el dueño** (regla 9):
- **El criterio** (antes de medir, `CRITERIO.md`) — estable si cumple las tres:
  - en el minuto 20 escribe ≥ 85 % de lo del minuto 1 (la cifra del caso; el contador, en minutos enteros);
  - el p95 de la temperatura de los últimos 5 min es ≤ 85 °C **[supuesto]**;
  - 0 errores.

  Gana la que sostiene más tokens/s en los últimos 5 min. Si la diferencia es menor de 5 %, gana la más fría. Si ninguna pasa, se dice y la raya no se baja.
- **Las corridas**:
  - `base`: como la dejó A6, en la mesa;
  - `ventilada`: levantada 2 o 3 cm, o en una base con ventilador;
  - `ajustada`: ventilada y con `AJUSTADA_A_LA_VEZ=4` (llama-8 pasa a llama-4, y el cliente manda 4 a la vez).

  El modo de energía de Windows no se toca en estas corridas: se anota.
- **`pl.ps1` pide 5 W menos**, no el mismo límite, que no probaría nada. Se juzga por el `power.limit` que se vuelve a leer, no por el mensaje (la falla `pl-silencioso`).
- **Un solo reloj**: las fases las marca la laptop (la falla `reloj-mac`), y `curva.json` anota cuánto se separan el reloj de Windows y el de WSL (`deriva_s`).
- **El túnel 8700** (A6 usa el 8500). No se tocó `ramas.json`: la estación aparece porque existe `content/estaciones/gpu-casa-calor.json`.

**Para la estación 8** (la red de la casa): la configuración que diga `estable.md` con las corridas reales (con las muestras, `ventilada`: `llama-8`, 8 a la vez, la laptop levantada). Si la estable es `ajustada`, el gateway de la 8 limita a 4 a la vez y forma a los demás. Un corte de luz apaga la laptop, porque no tiene batería: que WSL y el motor arranquen solos sigue siendo de la 8.

### Hoja de corrida para el dueño (estación 7, ≈ 1 h 45 min con la laptop: 3 corridas de ≈ 27 min más preparar y enfriar)

Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`). Casi todo va en la **Mac**; la laptop recibe los comandos por SSH. Un solo paso va en **Windows** (PowerShell como administrador). Pide la estación 2 hecha (`ssh laptop-dojo` entra y `docker run --gpus all` ve la GPU) y la 6 (su `informe.json`, la imagen del motor que eligió y el GGUF). Se usa el pipeline de la **solución**: el del kit es el esqueleto.

0. **Preparar** · **Mac** · ≈ 5 min. No se pega nada.
   ```bash
   cd ~/Documents/ML_from_scratch && git pull
   cp -R apps/taller-ai/kits/gpu-casa-calor ~/dojo-a7
   cp -R apps/taller-ai/kits/gpu-casa-calor-solucion/pipeline ~/dojo-a7/pipeline
   cd ~/dojo-a7
   cp ~/dojo-a6/informe.json entrada/informe-a6.json     # la decisión real de la estación 6
   mkdir -p modelos && cp ~/dojo-a6/modelos/Qwen3-4B-Q4_K_M.gguf modelos/ 2>/dev/null || bash laptop/bajar.sh q4
   bash mac/ensayo.sh
   python3 verificar.py mundo scripts curva grafica estable criterio mac
   ```
   - Lo que deberías ver al final: 7/7 en verde. `entrada` puede fallar con tu `informe-a6.json` real si la estación 6 eligió otro motor que `llama-8`: los registros de `entrada/` son MUESTRAS hasta el paso 4.
   - Antes del paso 1: en Windows, cierra lo que use la GPU (juegos, videos, pestañas con video). Deja la laptop **conectada** (no tiene batería) y **en la mesa**, como la usas siempre. Anota la temperatura del cuarto si tienes un termómetro (si no, «sin termómetro»). Anota también el modo de energía de Windows (Configuración → Sistema → Energía): no lo cambies en estas corridas.
1. **`### m7 copiar`** · **Mac** · segundos (o ≈ 3 min si tiene que bajar el GGUF en la laptop).
   ```bash
   ssh laptop-dojo 'mkdir -p ~/dojo/calor/modelos'
   tar -czf - caso.env laptop windows | ssh laptop-dojo 'tar -xzf - -C ~/dojo/calor'
   ssh laptop-dojo 'cp ~/dojo/servir/modelos/Qwen3-4B-Q4_K_M.gguf ~/dojo/calor/modelos/ 2>/dev/null || bash ~/dojo/calor/laptop/bajar.sh q4'
   ssh laptop-dojo 'ls ~/dojo/calor ~/dojo/calor/laptop ~/dojo/calor/modelos'
   ```
   - Lo que deberías ver: `caso.env`, `laptop` (`bajar.sh`, `motor.sh`, `registrador.sh`), `windows` y `modelos/Qwen3-4B-Q4_K_M.gguf`.
2. **`### w7 pl`** · **Windows de la laptop, PowerShell como administrador** (clic derecho → Ejecutar como administrador) · segundos.
   ```powershell
   powershell -ExecutionPolicy Bypass -File \\wsl.localhost\Ubuntu-24.04\home\<tu-usuario>\dojo\calor\windows\pl.ps1
   ```
   - Cambia `<tu-usuario>` por tu usuario de Ubuntu (`ssh laptop-dojo whoami`). Lo que deberías ver: «Listo: C:\dojo-calor\pl.txt (N lineas). Admin: True». Si dice `Admin: False`, ciérralo y ábrelo como administrador.
3. **`### m7 pl`** · **Mac** · segundos.
   ```bash
   scp laptop-dojo:/mnt/c/dojo-calor/pl.txt entrada/pl.txt
   awk '/^### /{s=($2 ~ /^(quien|pl-pedido|pl-windows|pl-wsl|limites-despues|temperatura)$/)} s' entrada/pl.txt
   ```
   - Lo que deberías ver (reportado en el foro de NVIDIA para laptops, no documentado por NVIDIA): en `pl-windows`, «Changing power management limit is not supported for GPU: …», «Treating as warning and moving on.», «All done.»; en `pl-wsl`, un error (inferencia de la guía de CUDA en WSL: los estados modificables no se soportan); en `limites-despues`, el **mismo** `power.limit` que en `pl-pedido` (`antes=`). Si `power.limit` SÍ cambió, debe aparecer `### restaurar` (el script lo regresó): avísalo. Y tus temperaturas: GPU Shutdown / Slowdown / Max Operating Temp.
4. **`### m7 base`** · **Mac** · ≈ 27 min (30 s de reposo, el motor arrancando, 20 min de carga, 5 de enfriar).
   ```bash
   caffeinate -i bash mac/calor.sh base "en la mesa, <temperatura del cuarto> °C, modo <el que tengas>"
   ```
   - Lo que deberías ver (lo imprime el script): `== 1)` a `== 7)`, una línea por minuto con «0 con error», «→ …/carga.json: N/N bien …» y «✓ entrada/base/: captura.txt carga.json registro.txt». La temperatura y el reloj son lo que se mide: no hay cifra esperada.
   - Si se va la luz: al volver, `ssh laptop-dojo 'bash ~/dojo/calor/laptop/registrador.sh parar'`, pega lo que diga en `### m7 base` y repite la corrida.
5. **`### m7 ventilada`** · **Mac** · ≈ 27 min. Antes: levanta la parte de atrás de la laptop 2 a 3 cm (dos libros) o ponla en una base con ventilador, y espera a que la GPU baje a la temperatura con la que empezó base (≈ 5 a 10 min; `ssh laptop-dojo 'cd /mnt/c && nvidia-smi.exe --query-gpu=temperature.gpu --format=csv,noheader'`).
   ```bash
   caffeinate -i bash mac/calor.sh ventilada "levantada 3 cm, <temperatura del cuarto> °C, modo <el mismo>"
   ```
6. **`### m7 ajustada`** · **Mac** · ≈ 27 min. Igual de levantada; espera a que se enfríe otra vez.
   ```bash
   caffeinate -i bash mac/calor.sh ajustada "levantada, 4 a la vez, <temperatura del cuarto> °C, modo <el mismo>"
   ```
   - Lo que deberías ver: «== 1) el motor en la laptop: llama-4 (4 a la vez)» (si la estación 6 eligió llama-8) y «✓ entrada/ajustada/…».
7. **`### m7 estable`** y **`### m7 verificar`** · **Mac** · ≈ 5 s.
   ```bash
   python3 pipeline/curva.py && python3 pipeline/grafica.py && python3 pipeline/estable.py
   python3 verificar.py
   ```
   - Lo que deberías ver: 9/9, `curva.md` y `estable.md` sin «MUESTRA» en la primera línea, y `listo` diciendo «tu laptop» con la configuración estable (o «NINGUNA», si ninguna pasa: también es un resultado). **El criterio no se mueve** al ver la curva.
8. **Manda a la sesión**: `laptop.log`, `entrada/pl.txt`, las 3 carpetas de `entrada/` (`registro.txt`, `captura.txt`, `carga.json`), `curva.md`, `curva.svg` y `estable.md`.

**Supuestos que confirma la corrida**:
- `nvidia-smi.exe` (Windows, driver ≥ 580) acepta los 10 campos del registrador con `clocks_event_reasons.active`; `fan.speed` sale `[N/A]`; `utilization.gpu` y `power.draw` salen con número.
- `nvidia-smi -pl` en la laptop: «not supported» (o «Insufficient Permissions» si no fue admin) y `power.limit` igual, desde Windows y desde WSL.
- Las temperaturas de freno de la tarjeta (Slowdown, Max Operating) y si `TEMP_MAX_C=85` (el supuesto) queda abajo de la Max Operating Temp.
- En CUDA (imagen `server-cuda12-v1.1.1`), `llamacpp:tokens_predicted_total` también salta al terminar cada respuesta y `llamacpp:n_decode_total` existe y sube en cada paso.
- Si la laptop se frena y por qué: solo `sw_power_cap` (0x4), también `sw_thermal_slowdown` (0x20), o un freno de hardware (0x8/0x80) con la GPU fría (sospecha de la alimentación sin batería). Un bit «otro 0x…» se investiga antes de nombrarlo.
- Que levantar la laptop baja la temperatura y sube la retención; y cuál queda estable (las muestras dicen `ventilada`).
- El desfase entre el reloj de Windows y el de WSL en 25 min (`deriva_s` en `curva.json`).
- Los tiempos (≈ 27 min por corrida) de `CLAUDE.md`, el README y la página.

**Después de la corrida** (la sesión que la reciba): pegar `laptop.log` en `kits/gpu-casa-calor-solucion/corridas/`, copiar `pl.txt` y las 3 carpetas de `entrada/` a `corridas/` como referencia, seguir `corridas/LEEME.md` (rehacer la página con `contenido.py`: las 8 cajas pendientes y las cifras de la curva) y revisar los supuestos de arriba y los de `caso.env` (`TEMP_MAX_C`, `AJUSTADA_A_LA_VEZ`, `MINUTOS`).

## Fase A8: lo que quedó (2026-12-12)

**Publicado**: el commit 26bd93e (la estación) está en `main`. El BUILD es 34467b7c92de, con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-12:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js` (llegó ≈ 2 min después del push);
- <https://dojo.trueml.app/gpu-casa/red/> es idéntica a `dist/gpu-casa/red/index.html`, con 14 cajas de «Salida pendiente» (las `m8 …` y `w8 …` de la hoja), y la portada de la rama la enlaza;
- el zip <https://dojo.trueml.app/kits/gpu-casa-red.zip> baja (175,540 bytes), es idéntico al de `dist/` y, recién descomprimido, pasa `python3 verificar.py mundo scripts entrada` (3/3, sin venv). No trae `secretos/`, `modelos/` ni `corridas/`.

Antes del push se revisó que ninguna otra rama tuviera commits de `apps/taller-ai` sin merge: ninguna, y `main` no había cambiado desde af4dbe8.

**Un tropiezo para las fases siguientes**: `tools/build.mjs` no excluye `modelos/` ni `secretos/` al armar el zip, porque recorre el disco y no git. En Vercel no pasa nada: arma desde git, y esas carpetas están en el `.gitignore` del kit. Pero en local, con el GGUF de 2.5 GB en `kits/gpu-casa-red/modelos/`, `npm run check` se cayó con `ERR_FS_FILE_TOO_LARGE`. Hay que sacar `modelos/` del kit antes de armar. No se cambió `build.mjs` (no es de esta fase): conviene agregar `modelos|secretos` a su lista de exclusiones en la revisión de A.

**Lo que se construyó** (`apps/taller-ai`). Esta estación no reconstruye lo que ya existe:
- el gateway es el LiteLLM de IA Privada 4 (`ghcr.io/berriai/litellm:v1.111.0`, la imagen única, que corre sin root);
- la vigilancia es el Prometheus de IA Privada 7 (`prom/prometheus:v3.16.0`);
- el motor y su imagen son los de las estaciones 6 y 7.

- **Kit** `kits/gpu-casa-red/`. En la Mac usa solo la biblioteca estándar de Python, sin venv.
  - **`casa/compose.yaml`**: el proyecto `dojo-casa`, con todos los servicios en `restart: unless-stopped` y cada puerto publicado con `${*_PUBLICA}` de `casa/casa.env`:
    - `motor-llama` o `motor-vllm` (perfiles; alias de red `motor`; vLLM sirve dos nombres, `--served-model-name <config> motor`);
    - `gateway`;
    - `postgres` (sin `ports:`: guarda las llaves);
    - `metricas`.
  - **`casa/gateway.yaml`**: un modelo, `aula` → `openai/motor`; la maestra y la base con `os.environ/`; `/metrics` pide llave; no guarda las preguntas.
  - **`laptop/`**:
    - `casa.sh secretos|subir|llaves|estado|bajar`: los secretos van en `~/dojo/casa/secretos/`, con permisos 600;
    - `llaves.py`: crea `aula` (`rpm_limit=AULA_RPM`, solo el modelo `aula`), `profe` y `prometheus` (`proxy_admin_viewer`, sin modelos);
    - `metricas.py`: el exportador en el 9400, con token (`hmac.compare_digest`), que salta los `[N/A]`;
    - `al-arrancar.sh`: anota cada pieza del arranque en `arranques/` y termina en `exec sleep infinity`.
  - **`windows/`**, en ASCII para PowerShell 5.1:
    - `red.ps1 -Accion leer|abrir|cerrar`:
      - en mirrored crea `New-NetFirewallHyperVRule` con el VMCreatorId de WSL, `-Profiles Private` y `-RemoteAddresses <subred>`;
      - en NAT, `portproxy` y `New-NetFirewallRule -Profile Private -RemoteAddress LocalSubnet`;
      - se niega a abrir si la red está en Pública;
      - deja `C:\dojo-casa\red.txt`.
    - `arranque.ps1 -Accion leer|instalar|quitar`:
      - la tarea `Dojo-Casa-Arranque` va `-AtLogOn`, con `RunLevel Highest` y sin límite de tiempo;
      - el `.wslconfig` lleva `instanceIdleTimeout=-1` y, en Windows 11, `vmIdleTimeout=-1`;
      - `leer` muestra AutoAdminLogon, las horas activas y la energía.
    - `al-iniciar.ps1`:
      - corre `C:\Program Files\WSL\wsl.exe`;
      - en NAT rehace el reenvío de 2222, 4000 y 9400;
      - bloquea la pantalla con `LockWorkStation` por P/Invoke.
  - **`mac/`**:
    - `traer.sh kit|red|estado|llaves|sonda|vigilar`: `llaves` copia solo `aula.llave`, `prometheus.llave` y `metricas.token`;
    - `carga.sh`: calentar y directo por el túnel 8800, calentar y red por el gateway, y la fila con el doble de personas;
    - `apagon.sh`: el simulacro, con el desfase de relojes;
    - `prometheus/`: en `127.0.0.1:9980`, con cuatro alertas;
    - `ensayo.sh`: la casa entera en Docker Desktop, con llama-server de Homebrew detrás de `puente.py`.
  - **`CRITERIO.md`**, escrito antes de medir, y `caso.env`.
  - **`mundo/`**:
    - `aula.py`, `sonda.py` y `simulacro.py`;
    - las 48 preguntas de A6 (con su sha256);
    - 13 **muestras** «MUESTRA del kit» de las que 4 salen mal a propósito (`mundo/muestras/rotos/`);
    - `reiniciar.py` y el esqueleto.
  - **`verificar.py`**: 10 checks (mundo, scripts, entrada, plan, puertas, informe, arranque, criterio, mac, listo).
  - **`romper.py`**: 6 fallas (`motor-en-la-red`, `regla-cualquier-red`, `tarea-al-arrancar`, `maestra-viaja`, `raya-despues`, `arranque-de-otro-dia`).
- **Solución** `kits/gpu-casa-red-solucion/`:
  - `pipeline/plan.py`: el motor, con las estaciones 6 y 7 en cuatro casos; `publicar`, que pasa `PUERTAS` a direcciones; y `casa/casa.env`.
  - `pipeline/puertas.py`: lee `ss -ltnH` y las reglas en CSV, saca el alcance de cada puerto (mirrored, NAT, red Pública, Hyper-V que deja todo) y lo audita contra la sonda de la Mac.
  - `pipeline/informe.py`: los percentiles, el sobrecosto (con los 429) y el veredicto de tres partes.
  - `pipeline/arranque.py`: los eventos con zona, la línea de tiempo con dos relojes, el nivel (sola, con-boton o a-mano) y el criterio.
  - `hacer_muestras.py`, `hacer_esqueleto.py`, `mezclar.py`, `probar.sh`, `probar-fallas.sh` y `contenido.py`.
  - `corridas/LEEME.md` y `corridas/mac-ensayo/` (el ensayo real, sin secretos).
- **Página** `/gpu-casa/red/`: 5 precálculos (rpm, publicar, subred, sobrecosto, relojes), 18 conceptos, 8 pasos, 10 objetivos del Solo, 6 fallas y 4 prompts. No se tocó `ramas.json`: ya declaraba la estación 8.

**Probado en la Mac** (M4, Python 3.14.3, Docker 29.2.0, Compose 5.0.2, llama.cpp 1.1.0 de Homebrew, build 12774):
- `verificar.py` da 10/10 con la solución. Con el esqueleto da 4/10 (mundo, scripts, entrada, criterio), y cada check que falla dice en qué paso se escribe. Cada una de las 6 fallas rompe su check (`motor-en-la-red` → mundo; las tres de los scripts → scripts; `raya-despues` → criterio; `arranque-de-otro-dia` → entrada), y al arreglarla vuelve a 10/10.
- **El ensayo real** (la casa entera en Docker Desktop):
  - el gateway con su Postgres, listo en 19 s con las imágenes ya bajadas;
  - las tres llaves creadas con la maestra;
  - la sonda por la IP de la Mac: 4000 y 9400 abiertos; 8000 y 5432 cerrados; 9/9 pruebas con y sin llave como se esperaba. La llave del aula no administra; la de Prometheus lee `/metrics` pero no pregunta.
  - la carga: 12/12, 12/12 y 24/24 bien;
  - Prometheus viendo la caída del gateway (4 lecturas en 0);
  - llama-server contesta aunque el gateway le pida otro nombre de modelo.
- **Lo que descubrió**:
  - Sin calentar, la primera tanda salió más lenta que la segunda: el motor estaba en frío. Por eso `carga.sh` calienta los dos caminos.
  - Aun calentando, la **primera ola** (todas las personas llegan juntas) cambia de una tanda a otra. Con 12 preguntas, el p95 es esa ola.

    | Corrida | Primera ola por el túnel | Primera ola por el gateway | El sobrecosto |
    |---|---|---|---|
    | 1 | ≈ 110 ms | ≈ 375 ms | sale positivo |
    | 2 | ≈ 320 ms | ≈ 125 ms | sale negativo (−137 ms) |

    La página lo dice así, y la hoja pide repetir `carga.sh` si lo que suma la red sale chico o negativo. El criterio (≤ 300 ms) no se tocó.
- **Con las MUESTRAS** (no son de ninguna laptop), la casa está LISTA:
  - `llama-8` para 8 a la vez;
  - la red suma 42.0 ms (directo 192.1, red 234.1; la fila, 10,635 ms de p95 sin errores);
  - de vuelta en 141 s «con-boton»;
  - un aviso: la regla `WSL-SSH` de la estación 2 en Any.
- **No se probó**: nada en la laptop ni en Windows. `red.ps1`, `arranque.ps1`, `al-iniciar.ps1`, `al-arrancar.sh`, `metricas.py` con `nvidia-smi` y la cadena del corte de luz no han corrido.

**Revisión de hechos** (2026-12-12; notas en la carpeta de la sesión, `a8-revision-hechos.md`):
- **`New-NetFirewallHyperVRule`**:
  - los parámetros son plurales: `-Profiles` y `-RemoteAddresses`;
  - `-RemoteAddresses` acepta IP, subred o rango, pero **no** la palabra `LocalSubnet`, que sí acepta `New-NetFirewallRule`;
  - en mirrored el firewall de Hyper-V bloquea lo que entra por omisión (`DefaultInboundAction` = Block);
  - sus perfiles siguen la categoría de la red de Windows;
  - el VMCreatorId de WSL es `{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}`.
- **Mirrored** promete «conectar a WSL desde tu LAN». Que lo que **Docker** publica en WSL se alcance desde la LAN no tiene fuente de Microsoft: hay un reporte en GitHub de que sí, y el arreglo de Moby 27.3.0 para mirrored. La corrida lo confirma.
- **WSL desde la sesión 0**: no funciona según las notas de la versión de la Store. El arreglo de 2023 pide `C:\Program Files\WSL\wsl.exe`, y aun así hay reportes mixtos. Por eso: Autologon y una tarea al iniciar sesión.
  - `instanceIdleTimeout=-1` sí está documentado. `vmIdleTimeout=-1` lo confirma un mantenedor en GitHub, no la documentación.
  - Según la documentación de systemd en WSL, un servicio de systemd no mantiene viva a WSL.
- **Autologon** (Sysinternals, página del 2026-12-09) guarda la contraseña como secreto LSA, que un administrador puede leer, y no verifica las credenciales.
- **`LockWorkStation`** solo funciona en el escritorio interactivo con sesión iniciada.
- **El BIOS de HP**:
  - la guía comercial (919946-011, julio 2026) trae «After Power Loss» solo en escritorios;
  - en laptops trae «Wake when AC is Detected», que despierta de la suspensión, no de apagada;
  - de las OMEN no hay documento oficial: en el foro de HP dicen que no la traen.
  - Wake-on-LAN desde S5 no lo soporta Windows: no sirve de plan B.
- **Windows Update**: las horas activas van hasta 18 h. `NoAutoRebootWithLoggedOnUsers` no aplica a Windows 11, así que se cuenta con que reinicie: un reinicio es un corte más.
- **LiteLLM 1.111.0**:
  - es una sola imagen, `ghcr.io/berriai/litellm:v1.111.0`, que corre sin root;
  - las llaves virtuales piden base;
  - al pasarse de `rpm_limit` contesta **429 al momento**, con `retry-after`: no hace fila;
  - sin Redis, cada worker cuenta solo.
- **llama-server**:
  - `/health` es público y `/metrics` pide la llave si hay `--api-key`;
  - lo que no cabe en los lugares se **difiere** (`llamacpp:requests_deferred`): no se rechaza.
- **Prometheus**: `authorization.credentials_file` dentro de la configuración de lectura (`scrape_config`); `up` = 0 si la lectura falla, también con un 401.
- **Docker**: `unless-stopped` vuelve cuando arranca dockerd, si estaba corriendo antes del corte.
- **CUDA en WSL**: `nvidia-smi` no soporta todas las consultas, así que el exportador tolera `[N/A]`.

**Decisiones sin el dueño** (regla 9):
- **El criterio** (antes de medir, `CRITERIO.md`). La casa está lista si cumple las tres:
  - **puertas**: `PUERTAS=2222:red,4000:red,9400:red,8000:laptop,5432:cerrado`, visto igual desde la laptop y desde la Mac; 9/9 pruebas con llave; la maestra no está en la Mac;
  - **carga**: cero errores, TTFT p95 ≤ 3000 ms por la red y ≤ 300 ms más que directo el mismo día; con el doble de personas, cero errores;
  - **arranque**: ≤ 5 min desde que prende hasta la primera respuesta, al menos «con-boton» **[supuesto: las OMEN no traen la opción del BIOS]**, y Prometheus vio la caída.
- **`AULA_RPM=120`**: holgado contra ≈ 48 preguntas por minuto. Es contra el script que se cicla, no para repartir la GPU.
- **Los puertos**: el túnel de la carga va en el **8800** (A6 usa el 8500 y A7 el 8700), y el Prometheus de la Mac en el **9980**, para no chocar con el de IA Privada 7.
- **Mirrored primero**, NAT como respaldo. `red.ps1` sigue el `.wslconfig` que dejó la estación 2 y no lo cambia.
- **El SSH de la estación 2** (2222) se queda abierto en la red. `puertas.py` avisa si su regla está en Any y da el comando para dejarla en Private.

**Para la revisión de A**:
- la lista de exclusiones de `build.mjs` (el tropiezo de arriba);
- que A6, A7 y A8 usen la misma laptop y el mismo motor (`estable.json` → `plan.py`).

### Hoja de corrida para el dueño (estación 8, ≈ 1 h 15 min con la laptop: subir la casa, la red, la carga y un corte de luz)

Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`). La mayor parte va en la **Mac**, que le manda los comandos a la laptop por SSH. Tres pasos van en **Windows**, en PowerShell como administrador (clic derecho → Ejecutar como administrador). Dos van **a mano**: Autologon y el BIOS. Esta estación pide:
- la estación 2 hecha: `ssh laptop-dojo` entra, y su `preparar-windows.ps1` dejó el `.wslconfig` en mirrored o NAT;
- la 6 y la 7, con su `informe.json` y su `estable.json` (si no están, quedan las MUESTRAS y `plan.py` lo dice).

Se usa el pipeline de la **solución**: el del kit es el esqueleto. Nada de esto abre la laptop a internet. El router no se toca: solo se mira.

0. **Preparar** · **Mac** · ≈ 10 min. No se pega nada.
   ```bash
   cd ~/Documents/ML_from_scratch && git pull
   cp -R apps/taller-ai/kits/gpu-casa-red ~/dojo-a8
   cp -R apps/taller-ai/kits/gpu-casa-red-solucion/pipeline ~/dojo-a8/pipeline
   cd ~/dojo-a8
   cp ~/dojo-a6/informe.json entrada/informe-a6.json     # la decisión real de la estación 6
   cp ~/dojo-a7/estable.json entrada/estable-a7.json     # y la de la 7
   mkdir -p modelos && cp ~/dojo-a7/modelos/Qwen3-4B-Q4_K_M.gguf modelos/ 2>/dev/null || bash laptop/bajar.sh q4
   open -a Docker
   bash mac/ensayo.sh
   python3 verificar.py mundo scripts plan criterio mac
   ```
   - Lo que deberías ver al final: 5/5 en verde.
   - El ensayo de tu Mac tarda ≈ 6 min. La primera vez baja LiteLLM, Postgres y Prometheus (≈ 1.5 GB) y tarda más.
   - Si el 4000 o el 9980 están ocupados (¿el gateway de IA Privada 4 o el Prometheus de IA Privada 7?), bájalos con `docker ps` y `docker stop <nombre>`.
1. **`### m8 kit`** · **Mac** · segundos.
   ```bash
   python3 pipeline/plan.py
   bash mac/traer.sh kit
   ```
   - Lo que deberías ver: «✓ llama-8 (8 a la vez) · gateway 0.0.0.0:4000 · métricas 0.0.0.0:9400 · motor 127.0.0.1:8000 · postgres sin publicar». Con tus decisiones, el motor que eligieron la 6 y la 7.
   - Y también: «✓ el kit en la laptop: ~/dojo/casa (casa.env de tu plan) y los .ps1 en C:\dojo-casa».
2. **`### m8 subir`** · **Mac → laptop** · ≈ 3 min la primera vez. Baja LiteLLM y Postgres, y el gateway corre sus migraciones.
   ```bash
   ssh laptop-dojo 'bash ~/dojo/casa/laptop/casa.sh secretos && bash ~/dojo/casa/laptop/casa.sh subir && bash ~/dojo/casa/laptop/casa.sh llaves && bash ~/dojo/casa/laptop/casa.sh estado'
   ```
   - Lo que deberías ver:
     - «✓ secretos/: maestra, gateway.env, postgres.env, metricas.token (permisos 600…)»;
     - el motor, el gateway y las métricas listos (con sus segundos);
     - las tres llaves `aula`, `profe` y `prometheus`, sin el secreto;
     - «→ ~/dojo/casa/estado/red-wsl.txt».
   - Si el gateway no contesta en 180 s: `ssh laptop-dojo 'cd ~/dojo/casa && docker compose -p dojo-casa --env-file casa/casa.env -f casa/compose.yaml logs --tail 40 gateway'` y pega eso también.
3. **`### w8 leer`** · **Windows, PowerShell como administrador** · segundos.
   ```powershell
   powershell -ExecutionPolicy Bypass -File C:\dojo-casa\red.ps1 -Accion leer
   ```
   - Lo que deberías ver: «ok C:\dojo-casa\red.txt» y una línea con la red, su perfil, el modo (mirrored o nat), la IP de Windows y la subred.
   - **Si el perfil dice Public** y es la red de tu casa: corre el `Set-NetConnectionProfile …` que imprime el script, y repite. Nunca abras la regla a Any.
4. **`### w8 abrir`** · **Windows, como administrador** · segundos.
   ```powershell
   powershell -ExecutionPolicy Bypass -File C:\dojo-casa\red.ps1 -Accion abrir
   ```
   - Lo que deberías ver, en mirrored: «ok regla de Hyper-V Dojo-Casa : entrada TCP 4000,9400 hacia WSL, solo perfil Private, solo desde 192.168.x.0/24».
   - En NAT: «ok reenvio 0.0.0.0:4000,9400 -> 172.x… y regla Dojo-Casa…».
   - **Si sale un error de `New-NetFirewallHyperVRule`** (un parámetro que no existe en tu versión de Windows), pégalo completo: es el supuesto más flojo de la estación.
5. **`### m8 red`** · **Mac** · segundos.
   ```bash
   bash mac/traer.sh red && bash mac/traer.sh estado && bash mac/traer.sh llaves
   ls secretos/
   ```
   - Lo que deberías ver: la primera línea de `red-windows.txt`, lo que escucha en Ubuntu, y en `secretos/` **solo** `aula.llave`, `metricas.token` y `prometheus.llave`. La maestra no aparece.
6. **`### m8 sonda`** · **Mac** · segundos.
   ```bash
   bash mac/traer.sh sonda
   python3 pipeline/puertas.py
   cat puertas.md
   ```
   - Lo que deberías ver: 2222, 4000 y 9400 abiertos; 8000 y 5432 cerrados; «9/9 pruebas con llave bien»; las cinco filas con ✓.
   - Si sale el aviso de la regla `WSL-SSH` en Any, corre el arreglo que trae `puertas.md` (como administrador) y repite este paso.
   - **Si una fila sale ✗**, ese es el hallazgo: pega `puertas.md` completo.
7. **`### m8 internet`** · **a mano** · ≈ 5 min. Se pega en tus palabras.
   - En la página de tu router (la dirección viene en su etiqueta, casi siempre `http://192.168.1.1` o `192.168.0.1`):
     - el reenvío de puertos (port forwarding / virtual server), ¿está vacío?;
     - UPnP, ¿está apagado o sin reglas?;
     - la IP pública de tu casa (WAN).
   - En el celular, con el Wi-Fi **apagado** (datos móviles), abre `http://<la IP pública>:4000/health/liveliness`. Lo esperado: no carga.
   - Pega qué viste. No pegues la IP pública.
8. **`### m8 carga`** · **Mac** · ≈ 6 min.
   - Antes, en Windows, cierra lo que use la GPU. La laptop va conectada y ventilada, como la dejó la estación 7.
   ```bash
   caffeinate -i bash mac/carga.sh
   python3 pipeline/informe.py
   ```
   - Lo que deberías ver:
     - dos «calentamiento (no se anota)»;
     - las tres tandas con «N/N bien (status [200])»;
     - en `informe.py`, la tabla y si cumple.
   - Los TTFT son lo que se mide: no hay cifra esperada.
   - **Si la fila trae 429**, pégalo: el tope por minuto está mal puesto para tu laptop.
   - **Si lo que suma la red sale chico o negativo** (o muy grande), corre `carga.sh` e `informe.py` otra vez y pega las dos corridas, la segunda como `### m8 carga-2`. En el ensayo de la Mac, la primera ola (todos llegan juntos) cambió de una tanda a otra: ≈ 110 y ≈ 320 ms por el túnel, ≈ 375 y ≈ 125 por el gateway.
9. **`### w8 arranque`** · **Windows, como administrador** · segundos.
   ```powershell
   powershell -ExecutionPolicy Bypass -File C:\dojo-casa\arranque.ps1 -Accion instalar
   powershell -ExecutionPolicy Bypass -File C:\dojo-casa\arranque.ps1 -Accion leer
   ```
   - Lo que deberías ver:
     - «ok tarea Dojo-Casa-Arranque : al iniciar sesion …»;
     - el `.wslconfig` con `instanceIdleTimeout=-1` (y `vmIdleTimeout=-1` en Windows 11);
     - en `leer`: el estado de la tarea, `AutoAdminLogon`, las horas activas y la nota del BIOS.
10. **`### w8 a-mano`** · **a mano, en la laptop** · ≈ 10 min. Se pega en tus palabras.
    - **Autologon**: bájalo de <https://learn.microsoft.com/sysinternals/downloads/autologon>, ábrelo, escribe tu usuario, tu dominio (el nombre de la laptop) y tu contraseña, y dale Enable. **La contraseña la escribes tú ahí; no la pegues en ningún lado.**
    - **Horas activas**: Configuración → Windows Update → Opciones avanzadas → Horas activas. Pon el horario de clase (hasta 18 h).
    - **El BIOS**: reinicia y aprieta F10 al prender (HP). Busca «After Power Loss», «AC Power Recovery», «Power On after AC loss» o parecido.
      - Si existe, ponlo en «Power On» (u «On») y anota el nombre exacto.
      - Si no existe, anota «no está». El nivel será `con-boton`, que es lo que pide el criterio.
      - No cambies nada más.
    - Al volver a Windows: `wsl --shutdown` en PowerShell. Después cierra sesión y vuelve a entrar.
    - Pega: qué dijo Autologon, tus horas activas, lo que viste en el BIOS, y si la pantalla se bloqueó sola al entrar.
11. **`### m8 vigilar`** · **Mac** · ≈ 1 min.
    ```bash
    bash mac/traer.sh vigilar
    sleep 30
    curl -s http://127.0.0.1:9980/api/v1/targets | python3 -c "import json,sys; [print(t['labels']['job'], t['health'], t.get('lastError','')) for t in json.load(sys.stdin)['data']['activeTargets']]"
    ```
    - Lo que deberías ver: `gateway up`, `laptop up` y `prometheus up`. Si `laptop` sale `down`, pega el `lastError`.
12. **`### m8 apagon`** · **Mac, con la laptop a la vista** · ≈ 10 a 20 min. **Es un corte de verdad**: el cable fuera (la laptop no tiene batería: se apaga en seco). Guarda lo que tengas abierto en Windows.
    ```bash
    caffeinate -i bash mac/apagon.sh
    ```
    - El script te va diciendo: desconecta, espera, conecta. Te pregunta si prendió sola o con el botón, y si alguien tocó la laptop. **No inicies sesión ni abras Ubuntu: que vuelva sola.**
    - Lo que deberías ver: «cae», «vuelve-luz», «prende», «ssh-abierto», «gateway-abierto» y «primera-respuesta», con sus horas, y si Prometheus vio la caída.
13. **`### m8 apagon-traer`** · **Mac** · segundos.
    ```bash
    bash mac/apagon.sh traer
    python3 pipeline/arranque.py
    cat arranque.md
    ```
    - Si `apagon.sh` ya lo trajo al final del paso 12, igual pégalo: es el mismo archivo.
    - Lo que deberías ver: la línea de tiempo, de windows-arranco a primera-respuesta, con los segundos de cada tramo. El tramo más largo dice qué se come el tiempo.
14. **`### m8 verificar`** · **Mac** · segundos.
    ```bash
    python3 pipeline/informe.py && python3 verificar.py
    ```
    - Lo que deberías ver: 10/10, con `listo` diciendo «tu laptop», el motor, cuánto suma la red y cómo vuelve después de un corte.

Al terminar, guarda en el repositorio, sin `secretos/` (`kits/gpu-casa-red-solucion/corridas/LEEME.md` dice cómo):
- `laptop.log`;
- de `entrada/`: `red-windows.txt` (cámbiale el nombre de la red Wi-Fi si no quieres que se vea), `red-wsl.txt`, `sonda.json`, `carga.json` y `apagon/{mac,laptop}.txt`;
- `puertas.md`, `informe.md` y `arranque.md`.

Después: `python3 contenido.py <carpeta de probar.sh>` y revisar los supuestos de abajo.

**Lo que la corrida tiene que confirmar** (supuestos, ninguno medido en la laptop):
1. **El firewall de Hyper-V.**
   - Que `New-NetFirewallHyperVRule` acepte `-Profiles Private` y `-RemoteAddresses <subred>` como dice su página.
   - Que `Get-NetFirewallHyperVRule` devuelva las propiedades `Profiles`, `Protocol`, `LocalPorts` y `RemoteAddresses` con esos nombres (`reglas()` en `pipeline/puertas.py` lee esas columnas).
   - Si salen otros nombres, se ajustan `red.ps1`, `reglas()` y la muestra.
2. **Mirrored con Docker.** Que lo que Docker publica en `0.0.0.0` dentro de WSL se alcance desde la red por la IP de Windows. Las notas de mirrored lo prometen para lo que escucha en WSL; con docker-proxy no está probado.
3. **El nombre del modelo en vLLM.** Si la 6 o la 7 eligieron vLLM: que `--served-model-name <config> motor` sirva los dos nombres (en llama-server el nombre no importa; eso sí se probó en la Mac).
4. **`nvidia-smi` en las métricas.** Que los campos de `dojo_gpu_*` salgan con números. Un `[N/A]` se salta (en laptop, `fan.speed` suele salir así).
5. **La cadena de arranque.**
   - Autologon, la tarea al iniciar sesión y `C:\Program Files\WSL\wsl.exe`.
   - `LockWorkStation` (por P/Invoke a user32) que bloquea la pantalla.
   - El evento 6008 («apagado inesperado») que `al-arrancar.sh` lee con `Get-WinEvent` desde `powershell.exe`.
   - Cuánto tarda cada tramo. Los 141 s de la muestra son inventados.
6. **El BIOS.** Si la HP trae la opción de prender al volver la corriente: la muestra supone que no (`con-boton`).
7. **Que nada se vea desde internet**, por el router y el celular (el paso 7).

## Fase revisión A: lo que quedó (2026-12-12)

**Publicado**: el commit 9de2225 está en `main` (BUILD b6ec8b667a38), con `check.mjs` en «todo bien», 20 de 20 pruebas del tablero dentro del check y 22 de 22 con `npm test` en `apps/tablero-ml`. Se verificó en vivo el 2026-12-12:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js` (llegó ≈ 2 min después del push);
- las 8 páginas de `/gpu-casa/` son idénticas a `dist/`, cada una con su tarjeta «La teoría, en …», y con sus cajas de «Salida pendiente» intactas (9, 12, 3, 7, 8, 8, 8 y 14);
- el zip de `gpu-casa-red` es idéntico al de `dist/` y, recién descomprimido, pasa `verificar.py mundo scripts entrada` (3/3).

Antes del push se revisó que ninguna otra rama tuviera commits de `apps/taller-ai` sin merge (ninguna; `main` no había cambiado desde 9ee1790).

**La hoja de corridas del dueño**: [`docs/corridas-gpu-casa.md`](corridas-gpu-casa.md). Junta, en orden, la identificación que quedó de la fase 0, las 8 hojas de A1 a A8 y los cierres de IA Privada 7 y 8 tal como están escritos. Arriba trae los supuestos que esas corridas confirman o cambian. Cada estación dice en qué línea de su `contenido.py` termina cada sección de `laptop.log`. **Manda sobre las hojas de este documento**, que se quedan como registro: en ellas las rutas de la Mac no eran iguales entre estaciones. Se arma con un script que toma las hojas de aquí y las notas de IA Privada 7 y 8 de la carpeta de la sesión (`revision-a-ip78-corrida.md`).

**Lo que se revisó** (una revisión por pareja de estaciones, más un barrido de consistencia entre las 8 y la extracción de IA Privada 7 y 8):
- **Hechos**, contra la documentación oficial y la web de hoy: Docker 29.10.2, Toolkit 1.20.2, el driver 621.47 (el paquete de laptop existe, ≈ 1 GB), las llaves de `.wslconfig`, `New-NetFirewallHyperVRule`, los builds de Windows 11 (se agregaron 26H1 = 28000 y 26H2 = 26300 al catálogo de A1), torch 2.15.0 con sus ruedas cu132 compiladas para cc 7.5 (ya no es «sin fuente»), la imagen de PyTorch, el texto del OOM, el exportador de ONNX, vLLM v0.35.0 (imagen, `TRITON_ATTN`, AWQ por Marlin, las líneas del log), las imágenes de llama.cpp v1.1.1, los commits de Qwen, la discusión 15013 de llama.cpp, los bits de NVML, `-pl`, LiteLLM 1.111.0 y Prometheus 3.16.0.
- **Datos corregidos**:
  - En las muestras de A5 y A6, el formato del log de vLLM 0.35.0: KV y concurrencia van en una sola línea, con las rutas reales del código y la línea de versión nueva. Además, `captura.py` lee la versión de las dos formas.
  - A3: a dos mensajes de OOM de muestra les faltaba la sugerencia de `expandable_segments`.
  - A2: el driver pesa ≈ 1 GB y Windows se queda con ≈ 3.9 GiB.
  - A8: NAT es el modo de omisión (no «solo Windows 10»), y `red.ps1` pide el build 22621 para mirrored.
  - La fila de la GTX 1660 Ti Mobile es de un llama.cpp modificado, y así se dice.
  - Del plan se quitó «desde vLLM 0.34 vale 1.0» (sección 4 y la revisión).
- **Claridad**: conceptos que se usaban antes de definirse: forward, backward, autograd, learning rate, logits, top-1, tensor cores, p95, TTFT, TPOT, `kv_unified`, LSA, VMCreatorId, UPnP, 401 y «22H2». Además:
  - la página de A4 decía que el batch se cambia con `--batch`, pero `entrenar.sh` no lo acepta: ahora dice `caso.env`;
  - los comandos de A2 ya coinciden con la hoja.
- **Consistencia**:
  - **A6 → A7 → A8**: si la estación 6 elige `llama-2`, A7 y A8 ya le dan 4,096 tokens por lugar (antes, 2,048 fijos). Lo calcula `ctx_slot()` de `mundo/comun.py` en A8 y los `caso.env` de las dos.
  - **El driver del laboratorio** es el 621.47 en todas las estaciones. Solo la muestra de la RTX 2050 y las fichas de A1 conservan 581.57: son otra laptop o «antes de A2».
  - **El disco**: A1 pide 60 GB (`DISCO_GB=60`, supuesto), con la cuenta de las estaciones 2 a 8.
  - **Coinciden en las 8**: puertos, `Ubuntu-24.04`, `laptop-dojo`, imágenes, `REV_*`, el GGUF y los supuestos compartidos (`UTIL`, `WINDOWS_MIB`, `PROGRAMA_GIB`, 3,000 ms, 85 %, 85 °C).
- **Ningún número sin medir se presenta como medido**: cada estación conserva todos sus comandos `propia` con `salida: null`. Las cifras de la laptop dicen muestra, supuesto o cuenta. El recuadro de IA Privada 3 sigue con sus valores de la laptop en `null`.
- **Enlaces con Sensei e IA Privada**: ninguna de las 8 páginas los tenía, aunque `ramas.json` lo prometía. Ahora, `content/teoria-ramas.json` (escrito a mano) dice qué lección va con cada estación, y `apps/trueml/sync.mjs` revisa que exista y la vuelca en `content/sensei.json`:
  - A1: IA Privada «De requisitos a hardware»;
  - A2: Sensei «Empaquetado con Docker»;
  - A3: Sensei «Memoria, caché y disco»;
  - A4: Sensei «Entrenamiento y experimentos»;
  - A5: IA Privada «Formatos de cuantización»;
  - A6: IA Privada «Concurrencia»;
  - A7: IA Privada «El cuarto»;
  - A8: IA Privada «Gateway».

  Cada una lleva además sus «también» y sus requisitos de Sensei. La rama B agrega ahí su bloque `borde`.
- **`tools/build.mjs`**: excluye `modelos/` y `secretos/` de la raíz del kit (el tropiezo de A8). `mundo/modelos/` sigue viajando, porque `c01-rollout` lo usa.
- **`verificar.py` contra la solución**:

  | Estación | Checks | Fallas |
  |---|---|---|
  | A1 | 8/8 | 6/6 |
  | A2 | 8/8 | 6/6 |
  | A3 | 9/9 | 6/6 |
  | A4 | 11/11 | 6/6 |
  | A5 | 10/10 | 6/6 |
  | A6 | 9/9 | 6/6 |
  | A7 | 9/9 | 6/6 |
  | A8 | 10/10 | 6/6 |

  En las fallas, cada una rompe su check y vuelve a verde. A5 y A6 se probaron con el GGUF real. A7 y A8 no corrieron su ensayo en la Mac: no había GGUF en este worktree.

**Decisiones sin el dueño** (regla 9):
- Las rutas de la Mac: `~/dojo-aN/` para todas, con el kit más el `pipeline/` de la solución, y la ficha en `~/dojo-a1/equipo.json`. Las hojas de A1 a A3 usaban otras, y las de A3 a A6 copiaban de un `/ruta/a/…` que la estación 1 nunca dejaba (el `cp` fallaba en silencio y la corrida seguía con la muestra). Las páginas siguen diciendo `/ruta/a/…` para la persona que no es el dueño.
- En la laptop, A2 se queda en `~/dojo/wsl/`. No se movió a `~/dojo/entorno/`, para no tocar scripts que nunca han corrido.
- En la hoja, los cierres de IA Privada van al final, como pide este encargo. Hacerlos antes de A7 ahorra bajar la casa de A8: la hoja lo dice.
- Al correr `sync.mjs` también cambiaron `apps/portada/data/dojo.json`, `apps/sensei/content/dojo.json` y `apps/ia-privada/content/datos/glosario-sensei.json`, que traían cambios pendientes de otras fases. **No se publicaron**: son de otras apps y no de esta fase. Queda para una sesión aparte correr `node apps/trueml/sync.mjs` y publicar esas tres apps.

**Encontrado y no arreglado**:
- El `$id` de `equipo.schema.json` (<https://dojo.trueml.app/gpu-casa/equipo.schema.json>) da 404. Es solo un identificador.
- En la muestra «base» de A7, `sw_power_cap` está prendido el 99 % del tiempo a 56.5 de 80 W. Es una muestra; la corrida real dirá.
- Las notas de A7 en este plan (27 preguntas, 4,593 tokens) no coinciden con su página (30, 5,133). Son dos ensayos reales distintos de la Mac.
- En las muestras, `torchvision=0.29.2` probablemente lleva `+cu132` en la imagen real. Cambiarlo mueve huellas: lo corrige la corrida.
- En A2, el `m9` de la página no corre `receta.py` antes de `revisar.py`, y la hoja sí.
- IA Privada 7 y 8, tal como están escritas, tienen riesgos que la corrida confirma o tumba (el detalle está en la hoja):
  - `python3.12-venv`;
  - `/media` contra `/mnt/<letra>` en WSL;
  - los `._*` de macOS en el disco exFAT;
  - los 300 s de `pila.esperar`;
  - que con `max-num-seqs 2` no haya *preemptions*;
  - la alerta `MemoriaDelMotor`, que filtra `job="vllm-chat"`;
  - choques con la regla `WSL-SSH` y el `ssh.socket` de A2.

**Para la rama B**: el modelo que viaja sale de A4 en la Mac del dueño, `~/dojo-a4/modelo/` (`model.onnx` con opset 13, `labels.json`, `preprocesado.json`, `paridad.json`, `export.json`). Mientras no exista, B2 ensaya con el del ensayo de la Mac (fase A4, «Para la rama IA en el borde»). La teoría de B se agrega en `content/teoria-ramas.json`, con una llave `borde`.

## Fase B1: lo que quedó (2026-12-12)

**Publicado**: el commit 87f33ad (la estación) está en `main`. El BUILD es cdeb65339d04, con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-12:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js` (cdeb65339d04; el deploy de Vercel tardó unos minutos);
- <https://dojo.trueml.app/borde/conoce/> es idéntica a `dist/borde/conoce/index.html`, con 17 cajas de «Salida pendiente»;
- la portada muestra «IA en el borde» como entrenamiento, con «1 de 8 listas» y «Empezar por la 1», y la frase nueva de «¿No sabes por cuál empezar?» («Si tienes una Jetson Nano…»);
- el zip <https://dojo.trueml.app/kits/borde-conoce.zip> baja (139,711 bytes), es idéntico al de `dist/` y, recién descomprimido, pasa `python3 verificar.py mundo scripts entrada` (3/3, sin venv).

Antes del push se revisó que ninguna otra rama tuviera commits de `apps/taller-ai` sin merge: ninguna, y `main` no había cambiado desde 6163408.

**Lo que se construyó** (`apps/taller-ai`):
- **Kit** `kits/borde-conoce/`. En la Mac, solo la biblioteca estándar de Python (sin venv); Docker solo para probar los scripts de la Jetson con Python 3.6.
  - **`jetson/`** (Python 3.6, sin paquetes, con `sudo`):
    - `leer-jetson.py`: solo lee y deja `~/dojo/jetson-crudo.txt` (o `--salida`), con 17 secciones `### …`: `nv_tegra_release`, paquetes `nvidia-l4t-*`/TensorRT, `/proc/meminfo`, swap (zram), disco, `nvpmodel -q`, arranque (`systemctl get-default`), usuarios (sin hashes: solo si la contraseña es la de fábrica), sshd (`include`, `dojo-conf arriba|en-conf-d|no`, `version`, `sshd -T`), el INA3221 por `rail_name_N`, cámaras, red y avisos del kernel. Sin INA3221 o sin `nv_tegra_release` no truena: lo dice.
    - `carga.py N`: 30 s de reposo, N min con los 4 núcleos al 100 % y 60 s de enfriar; `tegrastats --interval 1000` y el voltaje de entrada cada segundo; al final, los «soctherm: OC ALARM» del kernel.
    - `usuario.sh <usuario> <llave.pub>` + `sshd-dojo.conf`: crea el usuario (con los grupos del que corre `sudo`), pone la llave, **espera** a que confirmes que entra, y pone el bloque `# >>> dojo … # <<< dojo` **hasta arriba** de `/etc/ssh/sshd_config` (respaldo `sshd_config.antes-dojo`; si `sshd -t` falla, restaura y sale). Bloquea con `passwd -l` a `jetbot` y `nvidia` si existen.
  - **`mac/`**: `grabar-sd.sh <zip> [diskN]` (CRC con `unzip -t`, tamaño contra `BYTES_IMAGEN`, sha256 contra `SHA256_IMAGEN` si se llena; nunca `disk0` ni el de arranque; externo o removible ≤ 128 GB; escribir el disco otra vez; `unzip -p | sudo dd of=/dev/rdiskN bs=1m`), `consola-serie.sh` (`sudo screen /dev/cu.usbmodem… 115200`) y `probar-ssh.sh <host>` (tu llave entra; sin llave, «Permission denied (publickey)»; root no entra → `entrada/mac-ssh.txt`).
  - `caso.env` (cada número con su fuente o `[supuesto]`), `mundo/catalogo.json` (10 versiones de L4T R32 → JetPack, TensorRT y CUDA, con fuentes), 16 muestras (7 capturas de la Jetson, 3 de carga, 3 de la Mac, 3 a mano), `verificar.py` (8 checks: mundo, scripts, entrada, identifica, ficha, tegra, revisar, listo), `romper.py` (6 fallas: capture-output, contrasena, jetpack-viejo, riel-orin, fabrica, sin-guarda), `mundo/reiniciar.py`, README, CLAUDE.md y BITACORA.md.
- **Solución** `kits/borde-conoce-solucion/`: `pipeline/{ficha,tegra,revisar}.py`, `hacer_muestras.py`, `probar.sh` (54 secciones, verificar final 8/8), `probar-fallas.sh` (las 6 fallas con síntoma, confirmación y arreglo; «despues» 8/8), `contenido.py` y `corridas/LEEME.md` (las secciones de `corridas/jetson.log` que lee `contenido.py`).
- **Página** `/borde/conoce/` (`content/estaciones/borde-conoce.json` + 4 prompts): 5 precálculos (jetpack, sd, memoria, fuente, carga), 17 conceptos, Guiado 0–9, 8 objetivos, 6 fallas. 17 cajas de «Salida pendiente»: las secciones `j…`, `m…` y `s…` de la hoja de abajo.
- **Herramientas** (sirven a B2–B8):
  - nuevo `donde: "mac-jetson"` en `tools/schema.mjs` y `tools/dojo.mjs` («en tu Mac, con la Jetson»): comandos de la Mac que necesitan la Jetson o su microSD;
  - `content/ramas.json` → `sin_equipo.para {si, porque}` por rama: la frase de «¿No sabes por cuál empezar?» ya no le pone a «IA en el borde» el texto de la GPU; `tools/lineas.mjs` lo exige;
  - `content/teoria-ramas.json` → `borde.conoce`: Sensei «El sistema operativo» (más «Memoria» y «Cifrado»; requisitos CPU y GPU, terminal, red). `sync.mjs` también reescribió archivos de portada, Sensei e IA Privada por cambios de otras ramas: se revirtieron y solo quedó `taller-ai/content/sensei.json`.

**Revisión de hechos** (2026-12-12, contra NVIDIA, Ubuntu y OpenSSH):
- La imagen: <https://developer.nvidia.com/jetson-nano-sd-card-image> redirige a `https://developer.download.nvidia.com/embedded/L4T/r32_Release_v7.1/JP_4.6.1_b110_SD_Card/Jeston_Nano/jetson-nano-jp461-sd-card-image.zip` («Jeston» es de NVIDIA), 6,561,246,401 bytes. NVIDIA no publica sha256 ni md5. Es la última imagen de microSD de la Nano; 4.6.2 a 4.6.6 llegan por apt (`repo.download.nvidia.com/jetson/{common,t210} r32.7`).
- L4T ↔ JetPack ↔ TensorRT: 32.7.1 = 4.6.1 = TensorRT 8.2.1 (GCID 29818004); 32.6.1 = 4.6 = 8.0.1; 32.5.x = 4.5.x = 7.1.3; 32.7.6 = 4.6.6. El TensorRT de 4.6.2–4.6.6 no lo listan sus páginas («lo demás no cambia»): se infiere 8.2.1. El de 4.5.1 queda `null`.
- OpenSSH 7.6p1 (Ubuntu 18.04): `Include` en `sshd_config` llegó en la 8.2, así que `sshd_config.d/` se ignora; gana el primer valor; el modo con teclado se apaga con `ChallengeResponseAuthentication` (`KbdInteractiveAuthentication` es de la 8.7).
- Sin monitor: barril J25 (5 V ⎓ 4 A, 2.1 × 5.5 mm, positivo al centro) con el jumper J48, y la consola por el micro-USB a 115200. A02 = 945-13450-0000-000 (J13), B01 = -100 (J13 y J49).
- `nvpmodel`: 0 = MAXN (10 W, 4 núcleos), 1 = 5W (2 núcleos); se queda al reiniciar. Línea de `tegrastats` de la Nano (de NVIDIA): `POM_5V_IN`, `POM_5V_GPU`, `POM_5V_CPU`; la guía L4T llama `VDD_IN` al canal 0. Sobrecorriente: `soctherm: OC ALARM`. Térmica: 97 °C máximo de operación, apagado a 102.5 °C.
- El escritorio cuesta ≈ 800 MB (dusty-nv); zram ≈ 1,978 MB en 4 dispositivos.
- La imagen del JetBot `jetbot-043_nano-4gb-jp45.zip`: JetPack 4.5 (L4T 32.5), `jetbot/jetbot`, escritorio apagado.
- Versiones: Python 3.6.9 en la Jetson; `python:3.6-slim` = 3.6.15 aarch64 en la Mac (Docker); Python 3.14.3 en la Mac; OpenSSH `1:7.6p1-4ubuntu0.7`.

**Decisiones sin el dueño** (con la recomendación del plan):
- Se graba la imagen de NVIDIA de JetPack 4.6.1, no se queda la del JetBot (4.5 trae TensorRT 7.1; la estación 2 necesita 8.2). El software del robot se instala aparte, si hace falta, en otra estación.
- El bloque del SSH va hasta arriba de `sshd_config` (OpenSSH 7.6), no en `sshd_config.d/`.
- El usuario propio se crea en la configuración inicial (sugerido: `dojo`); los de fábrica se bloquean, no se borran.
- Nuevo `donde: mac-jetson`, para no mezclar «en tu Mac» (ya probado) con lo que necesita el equipo.
- No se bajó la imagen de 6.5 GB en la sesión (bajar archivos pide permiso explícito): el CRC, el tamaño descomprimido y el sha256 los da la primera corrida real.

### Hoja de corrida para el dueño (estación 1, ≈ 1 h 15 min con la Jetson, más bajar 6.56 GB)

Todo desde la carpeta del kit (`kits/borde-conoce/` o el zip descomprimido). Cada salida se pega, tal cual, en `kits/borde-conoce-solucion/corridas/jetson.log`, bajo un encabezado `### <sección>` (los nombres de abajo). Las capturas (`a-mano.json`, `antes-crudo.txt`, `jetson-crudo.txt`, `carga-crudo.txt`, `mac-ssh.txt`) se copian a `corridas/` también. Donde dice `192.168.1.60` va la IP de tu Jetson, y donde dice `dojo`, tu usuario.

**0. Antes (Mac, 5 min).** Mira el JetBot y llena `entrada/a-mano.json` (CLAUDE.md, «La identificación»): la etiqueta de la tarjeta de abajo (945-13450-0000-**100** o **-000**), la cámara, la fuente, el J48 y la microSD. Quita `"muestra": true` y la `nota`. Si la microSD trae algo que quieras (cuadernos del JetBot, fotos), respáldalo ahora: grabar la borra.

**1. Qué trae hoy (Mac → Jetson, 2 min; solo si arranca con la imagen del JetBot).** La IP sale en la pantallita del robot.
```bash
ssh jetbot@<la-ip-del-oled> 'head -1 /etc/nv_tegra_release; cat /proc/device-tree/model; echo'
```
→ `### j2 release`. Si dice `REVISION: 7.x`, sáltate el paso 2.

**2. Grabar la microSD (Mac, 20–40 min, casi todo descarga).**
```bash
curl -L --fail -o ~/Downloads/jetson-nano-jp461-sd-card-image.zip \
  https://developer.download.nvidia.com/embedded/L4T/r32_Release_v7.1/JP_4.6.1_b110_SD_Card/Jeston_Nano/jetson-nano-jp461-sd-card-image.zip
ls -l ~/Downloads/jetson-nano-jp461-sd-card-image.zip
unzip -l ~/Downloads/jetson-nano-jp461-sd-card-image.zip
```
→ `### m3 descarga` (debe decir 6561246401 bytes; `unzip -l` da el tamaño descomprimido). Con la microSD en el lector:
```bash
bash mac/grabar-sd.sh ~/Downloads/jetson-nano-jp461-sd-card-image.zip
```
→ `### m3 revisar` (1–3 min: CRC, tamaño, sha256 y la lista de discos). Busca el `diskN` de tu microSD por su tamaño y:
```bash
bash mac/grabar-sd.sh ~/Downloads/jetson-nano-jp461-sd-card-image.zip disk4   # TU diskN
```
→ `### m3 grabar` (5–15 min; pide escribir el disco otra vez y la contraseña de la Mac; Ctrl+T muestra el avance). Anota el sha256 que imprimió en `caso.env` → `SHA256_IMAGEN=`.

**3. La primera vez, por la consola serie (Mac + Jetson, 10–15 min).** microSD en la Jetson, jumper J48 puesto, cable de red al router, micro-USB **de datos** a la Mac, y el barril (prende sola).
```bash
ls /dev/cu.usbmodem*
```
→ `### m4 puertos` (≈ 1 min después de prender).
```bash
bash mac/consola-serie.sh
```
Licencia, idioma, teclado, zona (America/Mexico_City), nombre de la Jetson `jetson-dojo`, **tu usuario `dojo`** y tu contraseña, red `eth0`, partición al máximo, modo MAXN. Si la pantalla sale vacía: barra espaciadora. Copia lo que se vio → `### s4 primera`. Ya con tu usuario, en la consola:
```bash
ip -4 -o addr show eth0
head -1 /etc/nv_tegra_release
```
→ `### s4 ip`. Salir de screen: Ctrl+A, K, y. Aparta la IP en tu router para la Jetson.

**4. Tu llave y el SSH (Mac + Jetson, 10 min).** En la Mac (si ya tienes la llave, sáltate `ssh-keygen`):
```bash
ssh-keygen -t ed25519 -f ~/.ssh/jetson-dojo -C "mac a jetson-dojo"
cat >> ~/.ssh/config <<'CONF'

Host jetson-dojo
  HostName 192.168.1.60
  User dojo
  IdentityFile ~/.ssh/jetson-dojo
  IdentitiesOnly yes
CONF
ssh dojo@192.168.1.60 'mkdir -p ~/dojo'
scp -r jetson ~/.ssh/jetson-dojo.pub dojo@192.168.1.60:~/dojo/
```
→ `### m5 copiar`.
```bash
ssh -t dojo@192.168.1.60 'sudo bash ~/dojo/jetson/usuario.sh dojo ~/dojo/jetson-dojo.pub'
```
Cuando pregunte, **en otra terminal** de la Mac: `ssh -i ~/.ssh/jetson-dojo -o IdentitiesOnly=yes dojo@192.168.1.60 'id -un; hostname'`; si entró sin contraseña, escribe «si». → `### j5 usuario` (≈ 2 min).
```bash
bash mac/probar-ssh.sh jetson-dojo
cat entrada/mac-ssh.txt
```
→ `### m5 probar` (≈ 10 s; la muestra vieja se mueve sola a `entrada/anteriores/`).

**5. Sin escritorio y la ficha (Jetson, 5 min).**
```bash
ssh jetson-dojo 'sudo python3 ~/dojo/jetson/leer-jetson.py --salida ~/dojo/antes-crudo.txt'
```
→ `### j6 antes` (≈ 10 s; `sudo` pide la contraseña de tu usuario).
```bash
ssh -t jetson-dojo 'sudo systemctl set-default multi-user.target && sudo reboot'
```
→ `### j6 default`. ≈ 1 min después:
```bash
ssh -t jetson-dojo 'sudo python3 ~/dojo/jetson/leer-jetson.py'
mkdir -p entrada/anteriores && for f in antes-crudo jetson-crudo; do mv entrada/$f.txt entrada/anteriores/$f-$(date +%Y%m%d-%H%M%S).txt; done
scp jetson-dojo:~/dojo/antes-crudo.txt jetson-dojo:~/dojo/jetson-crudo.txt entrada/
```
→ `### j6 leer`.

**6. La energía (Jetson, ≈ 8 min).** Jetson en la mesa, barril y J48, nadie más usándola.
```bash
ssh jetson-dojo 'sudo nvpmodel -q'
```
→ `### j7 nvpmodel` (si no dice MAXN y 0: `ssh -t jetson-dojo 'sudo nvpmodel -m 0'` y otra vez `-q`).
```bash
ssh jetson-dojo 'sudo timeout 5 tegrastats --interval 1000'
```
→ `### j7 tegrastats` (y prueba también **sin** `sudo`: ¿sale igual?).
```bash
ssh jetson-dojo 'sudo python3 ~/dojo/jetson/carga.py 5'
mv entrada/carga-crudo.txt entrada/anteriores/carga-crudo-$(date +%Y%m%d-%H%M%S).txt
scp jetson-dojo:~/dojo/carga-crudo.txt entrada/
```
→ `### j7 carga` (≈ 6.5 min).

**7. Todo junto (Mac, 1 min).**
```bash
python3 pipeline/ficha.py && python3 pipeline/tegra.py && python3 pipeline/revisar.py
python3 verificar.py
```
(con la solución en `pipeline/`, o la tuya) → `### m9 verificar`. Luego, en `kits/borde-conoce-solucion/`: `bash probar.sh <carpeta> && bash probar-fallas.sh <carpeta> && python3 contenido.py <carpeta>`, `node tools/check.mjs`, y publicar.

**Lo que la corrida real confirma (y dónde se corrige):**
- el tamaño descomprimido de la imagen y su sha256 (`caso.env` → `SHA256_IMAGEN`; precálculo «sd» en `contenido.py`);
- cómo alimenta el Waveshare JetBot a la Nano (¿por los pines de 5 V, por el barril?) y si el J48 está en la orilla de la tarjeta (CLAUDE.md, «La identificación»; `a-mano.json`);
- los supuestos de `caso.env`: `MEM_DISPONIBLE_MIN_MB` (2,800), `DISCO_LIBRE_MIN_GB` (16), `VOLTAJE_MIN_MV` (4,750), `TEMP_OJO`;
- si `tegrastats` necesita `sudo` en la Nano, y los nombres reales de los rieles (`POM_5V_IN`, `POM_5V_GPU`, `POM_5V_CPU`) y su ruta en `/sys/bus/i2c/drivers/ina3221x/6-0040/iio:device0/`;
- el tamaño de zram (¿4 × 506,368 kB = 1,978 MiB?) y cuánto cuesta el escritorio (la muestra dice 842 MiB);
- los tiempos de CLAUDE.md (primer arranque, `usuario.sh`, `carga.py 5`).

## Fase B2: lo que quedó (2026-12-13)

**Publicado**: el commit 1e4f5d0 (la estación) está en `main` (BUILD f35f6f2ce620), con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-13:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js` (f35f6f2ce620);
- <https://dojo.trueml.app/borde/tensorrt/> es idéntica a `dist/borde/tensorrt/index.html`, con 14 cajas de «Salida pendiente»;
- la portada muestra «IA en el borde» con «2 de 8 listas»;
- el zip <https://dojo.trueml.app/kits/borde-tensorrt.zip> baja (361,070 bytes), es idéntico al de `dist/` y, recién descomprimido, pasa `python3 verificar.py mundo scripts contrato capturas` (4/4, sin venv).

Antes del push se revisó que ninguna otra rama tuviera commits de `apps/taller-ai` sin merge: ninguna, y `main` no había cambiado desde 7740fc3.

**Lo que se construyó** (`apps/taller-ai`):
- **Kit** `kits/borde-tensorrt/`. En la Mac, el pipeline de la persona solo usa la biblioteca estándar (como B1). Dos scripts de la Mac usan el venv de la estación 4 (`~/dojo-a4/.venv`) y lo dicen: `mac/tensores.py` y `mac/resnet50-imagenet.py`.
  - **`jetson/`** (Python 3.6 y bash; numpy del sistema más Pillow; sin pycuda):
    - `preparar.sh`: `python3-pip` de apt, pip 21.3.1 y Pillow 8.4.0 en `--user` (el pip 9 de Ubuntu 18.04 no entiende las ruedas manylinux2014). Se queda el numpy 1.13.3 de apt: el 1.19.5 de pip da «Illegal instruction» en la Nano. Probado en `ubuntu:18.04` arm64.
    - `capacidades.py`: la versión de TensorRT, `platform_has_fast_fp16` y `platform_has_fast_int8`, los núcleos DLA, y la compute capability por ctypes a `libcudart` (atributos 75 y 76).
    - `onnx_info.py`: lee el opset del ONNX sin el paquete `onnx`.
    - `construir.sh <fp32|fp16|int8>`: `trtexec --onnx … --saveEngine ~/dojo/motores/resnet50-<p>.engine --workspace=1024 --shapes=input:1x3x224x224`, con `tegrastats` en paralelo y una guarda de memoria: se detiene si no quedan `WORKSPACE_MIB` + `RESERVA_CONSTRUIR_MIB` disponibles, o si el opset es mayor que 13.
    - `medir.sh <p>`: `trtexec --loadEngine …` con calentamiento de 2 s, 30 s de medición y `tegrastats`.
    - `motor.py`: la clase `Motor` con la API de TensorRT 8.2 (`deserialize_cuda_engine`, bindings, `set_binding_shape`, `execute_v2`) y `cudaMalloc`/`cudaMemcpy` por ctypes.
    - `inferir.py`: una o varias fotos → top-3.
    - `evaluar.py <p>`: las 1,601 fotos de prueba de las 13 clases, más la paridad con los tensores de PyTorch.
    - `preprocess.py`: el de la estación 4, byte por byte; `verificar.py` compara su sha256.
  - **`mac/`**:
    - `llevar.sh <carpeta A4>`: revisa el opset, la huella contra `export.json` y el preprocesado; arma los tensores de la paridad; manda ≈ 150 MB a `jetson-dojo:~/dojo/`. Tiene `--sin-fotos` y `--local DIR`.
    - `traer.sh`: las capturas → `entrada/`; las anteriores, a `entrada/anteriores/`.
    - `tensores.py`.
    - `contenedor.sh`: un Ubuntu 18.04 arm64 con Python 3.6.9, numpy 1.13.3 y Pillow 8.4.0, para probar `jetson/` en la Mac.
    - `sesgo.py`: mide cuánto cambia el tensor con el Pillow de la Jetson.
    - `resnet50-imagenet.py`: el plan B, una ResNet-50 de ImageNet en opset 13 con el mismo contrato. Así no hay tabla de exactitud del súper: solo velocidad y paridad.
  - Además: `caso.env` (cada número con su fuente o `[supuesto]`), 21 muestras marcadas «MUESTRA del kit» (capacidades, construir FP32/FP16/INT8, una construcción detenida por opset 18 y otra por memoria, medir, evaluar, preparar, inferir y el contrato de ejemplo), `verificar.py` y `romper.py`, README, CLAUDE.md y BITACORA.md.
    - Los 9 checks: mundo, scripts, contrato, capturas, construir, medir, exactitud, tabla y listo.
    - Las 6 fallas: opset18, workspace, bgr, py37, 5w y labels.
- **Solución** `kits/borde-tensorrt-solucion/`: `pipeline/{motores,exactitud,tabla}.py`, `hacer_muestras.py`, `hacer_esqueleto.py`, `probar.sh`, `probar-fallas.sh`, `contenido.py` y `corridas/LEEME.md`.
- **Página** `/borde/tensorrt/`: 5 precálculos, 14 conceptos, el Guiado del 0 al 8, 9 objetivos y 6 fallas. Tiene 14 cajas de «Salida pendiente»: las secciones `m2`, `j3` a `j6` y `m8` de la hoja de abajo.
- `content/teoria-ramas.json` → `borde.tensorrt`: Sensei «Export, engine y paridad» (`e05-export`), más `numeros-maquina` y `e06-serving`. `sync.mjs` también tocó otras apps: se revirtió, y solo quedó `taller-ai/content/sensei.json`.

**Probado en la Mac** (M4, Python 3.14.3, Docker 29.2.0):
- `verificar.py` da 9/9 con la solución y 0/5 con el esqueleto; cada falla dice su paso.
- Cada una de las 6 fallas rompe su check, se confirma con el comando de la página y vuelve a 9/9.
- `check.mjs` en «todo bien»; `/borde/tensorrt/` pasa a 375, 768 y 1024 px, y a 375 en oscuro.
- `jetson/` compila y corre en Python 3.6: `preparar.sh` en `ubuntu:18.04` arm64 dejó Pillow 8.4.0 con `exif_transpose`, numpy 1.13.3 y el sha256 del preprocesado de la estación 4.
- `llevar.sh --local`, con el modelo de ensayo de la estación 4: 1,601 fotos (37 MB) y ≈ 146 MB en total.
- **Hallazgo medido: el mismo `preprocess.py` no da el mismo tensor.** El Pillow 8.4.0 de la Jetson (libjpeg 9.0 de IJG) decodifica distinto que el de la Mac (libjpeg-turbo).
  - En las 32 fotos de la paridad, el tensor difiere hasta 0.749 (0.008 en promedio) y los logits hasta 0.489. El top-1 es igual en las 32.
  - En las 1,601 fotos, con ONNX Runtime, la exactitud no cambia, pero 40 fotos cambian de top-1.
  - Por eso la paridad se parte en dos. La **paridad del engine** usa los mismos tensores que vio PyTorch (`tensores-paridad`), y es la que decide. La **deriva del preprocesado** compara el tensor de la Jetson contra el de la Mac y los logits de punta a punta: se reporta y se explica, pero no tumba la estación.
- **No se probó**: nada en una Jetson. Faltan TensorRT, `trtexec`, `motor.py` con `libcudart` por ctypes (lo menos probado), `tegrastats`, `nvpmodel`, y `llevar.sh` y `traer.sh` por SSH. Las cifras de la página son de las MUESTRAS: FP16 elegido a 21.8 FPS de punta a punta (p99 51.5 ms); exactitud de 95.19 % con FP16 y 95.25 % con FP32.

**Revisión de hechos** (2026-12-12; detalle en la carpeta de la sesión, `b2-notas.md`):
- **trtexec 8.2.1** (`samples/common/sampleOptions`, `sampleReporting` y `sampleEngines` de la etiqueta `8.2.1` de NVIDIA/TensorRT):
  - valores por omisión: workspace de 16 MiB, warmUp de 200 ms, 3 s de duración, percentil 99;
  - el formato del log, `&&&& PASSED TensorRT.trtexec [TensorRT v8201]` y «Engine built in X sec.»;
  - `--int8` sin `--calib` pone rangos inventados (2.0 y 4.0).
- Un log real de una Nano con JetPack 4.6.1 (foro de NVIDIA, tema 229241): GoogLeNet FP32, «Engine built in 128.515 sec», «Compute Capability: 5.3».
- «TensorRT 8.2 supports operators up to Opset 13» (onnx-tensorrt, rama 8.2-GA). El parser **no rechaza** un opset mayor; el kit se detiene antes, por regla.
- La API de Python 8.2.1 se revisó en `pyCore.cpp`. `cudaDevAttrComputeCapabilityMajor/Minor` = 75/76 (CUDA 10.2, `driver_types.h`).
- Los 36 FPS de ResNet-50 (batch 1, FP16, JetPack 4.2) y los 472 GFLOPS en FP16 son del blog de NVIDIA de marzo de 2019. FP32 ≈ 236 GFLOPS es una cuenta, no una cifra publicada.
- Pillow 8.4.0 es el último con `cp36` y tiene rueda `manylinux2014_aarch64` (PyPI). pip 21.3.1 es el último para 3.6. `exif_transpose` existe desde Pillow 6.0.
- El aviso «Int8 support requested on hardware without native Int8 support…» viene de los foros de NVIDIA (TensorRT 2.1 a 7.x, uno en una Nano). **En 8.2.1 no está confirmado**: la página dice que «puede aparecer». Lo que decide es `platform_has_fast_int8`.

**Decisiones sin el dueño** (regla 9; las 13 están en `b2-notas.md`):
- Las carpetas: en la Jetson, `~/dojo/{tensorrt,modelo,fotos,motores}/`; en la Mac, `~/dojo-b2/`. El contrato va en `entrada/contrato/`, porque `build.mjs` saca del zip cualquier carpeta `modelo/`.
- La memoria de la GPU va por ctypes y no por pycuda, para no compilar nada en la Nano.
- `trtexec` construye y mide; Python solo infiere y evalúa.
- INT8 se construye para ver lo que dice TensorRT, pero no compite: sin calibración ni hardware, su exactitud no cuenta.
- Los umbrales `[supuesto]` de `caso.env`: `WORKSPACE_MIB=1024`, `RESERVA_CONSTRUIR_MIB=1300`, 30 s de medición, paridad FP32 ≤ 0.01 y FP16 ≤ 0.1, una caída de exactitud de hasta 0.5 puntos para quedarse con FP16, y un acuerdo FP32/FP16 ≥ 0.99.
- **El engine que se lleva la estación 3** sale de `decision.json` (con las muestras, FP16), en `~/dojo/motores/resnet50-<p>.engine`.

### Hoja de corrida para el dueño (estación 2, ≈ 45–75 min con la Jetson, casi todo esperando)

Pide la estación 1 hecha (`ssh jetson-dojo` entra como `dojo`; sin escritorio; MAXN; la fuente de barril) y la 4 en la Mac, en `~/dojo-a4/` con su `.venv` y su `modelo/` (si no está, el plan B de abajo). Cada salida se pega tal cual en `kits/borde-tensorrt-solucion/corridas/jetson.log`, bajo su encabezado `### …`, y las 10 capturas de `~/dojo/tensorrt/capturas/` se copian a `corridas/capturas/`.

**0. Preparar** · **Mac** · ≈ 1 min. No se pega nada.
```bash
cd ~/Documents/ML_from_scratch && git pull
cp -R apps/taller-ai/kits/borde-tensorrt ~/dojo-b2
mkdir -p ~/dojo-b2/pipeline && cp apps/taller-ai/kits/borde-tensorrt-solucion/pipeline/*.py ~/dojo-b2/pipeline/
cd ~/dojo-b2
python3 verificar.py mundo scripts contrato capturas
ls ~/dojo-a4/modelo/ ~/dojo-a4/.venv/bin/python
```
- Lo que deberías ver: 4/4 en verde y los 5 archivos del contrato (`model.onnx`, `labels.json`, `preprocesado.json`, `paridad.json`, `export.json`).
- **Plan B**, si `~/dojo-a4/modelo/` no existe: `~/dojo-a4/.venv/bin/python mac/resnet50-imagenet.py ~/dojo-a4 ~/dojo-b2-imagenet`. En los pasos de abajo, cambia `~/dojo-a4` por `~/dojo-b2-imagenet`. Sin las 13 clases, la tabla sale sin exactitud: solo velocidad y paridad.

1. **`### m2 llevar`** · **Mac** · ≈ 1–2 min (≈ 150 MB por la red).
   ```bash
   bash mac/llevar.sh ~/dojo-a4
   ```
2. **`### j3 preparar`** · **Jetson** · 1–3 min. Pide la contraseña de `dojo` para `sudo apt`.
   ```bash
   ssh -t jetson-dojo 'bash ~/dojo/tensorrt/preparar.sh'
   ```
3. **`### j3 capacidades`** · **Jetson** · segundos.
   ```bash
   ssh jetson-dojo 'python3 ~/dojo/tensorrt/capacidades.py'
   ```
   - Lo que deberías ver (no medido): TensorRT 8.2.1.x, compute capability 5.3, `platform_has_fast_fp16 True` y `platform_has_fast_int8 False`. **Pega el texto exacto**: confirma la versión y la razón de «INT8 no».
4. **`### j4 fp32`**, **`### j4 fp16`** y **`### j4 int8`** · **Jetson** · 4–8 min cada una (estimado). Que no haya nada más corriendo.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/tensorrt/construir.sh fp32'
   ssh jetson-dojo 'bash ~/dojo/tensorrt/construir.sh fp16'
   ssh jetson-dojo 'bash ~/dojo/tensorrt/construir.sh int8'
   ```
   - En `int8`, busca si sale el aviso «Int8 support requested on hardware without native Int8 support» y pégalo tal cual, salga o no.
   - Si se detiene con `### alto` por memoria, revisa `ssh jetson-dojo 'systemctl get-default'` (debe decir `multi-user.target`). Si la Jetson se reinicia sola mientras construye, es la fuente.
5. **`### j5 fp32`**, **`### j5 fp16`** y **`### j5 int8`** · **Jetson** · ≈ 1 min cada una.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/tensorrt/medir.sh fp32'
   ssh jetson-dojo 'bash ~/dojo/tensorrt/medir.sh fp16'
   ssh jetson-dojo 'bash ~/dojo/tensorrt/medir.sh int8'
   ```
   - Lo que deberías ver (no medido): FP16 cerca de los 36 FPS que publica NVIDIA (≈ 28 ms) y FP32 cerca de la mitad; INT8, no mejor que FP32.
6. **`### j6 inferir`** · **Jetson** · segundos. Es lo menos probado del kit (`motor.py` con `libcudart` por ctypes): si truena, pega el error completo.
   ```bash
   ssh jetson-dojo 'cd ~/dojo/fotos && python3 ~/dojo/tensorrt/inferir.py fp16 test/Fruit/Apple/Golden-Delicious/Golden-Delicious_001.jpg test/Vegetables/Tomato/Vine-Tomato/Vine-Tomato_040.jpg'
   ```
7. **`### j6 fp32`** y **`### j6 fp16`** · **Jetson** · unos minutos cada una (estimado: ≈ 14 ms de preprocesado por foto más la red, por 1,601 fotos).
   ```bash
   ssh jetson-dojo 'python3 ~/dojo/tensorrt/evaluar.py fp32'
   ssh jetson-dojo 'python3 ~/dojo/tensorrt/evaluar.py fp16'
   ```
8. **`### m8 traer`** y **`### m8 verificar`** · **Mac** · segundos.
   ```bash
   bash mac/traer.sh
   python3 pipeline/motores.py && python3 pipeline/exactitud.py && python3 pipeline/tabla.py
   python3 verificar.py
   ```
   - Lo que deberías ver: 9/9, y `listo` diciendo «tu Jetson», con el engine elegido y sus FPS.
9. **Manda a la sesión**: `jetson.log`, las 10 capturas, `tabla.md` y `decision.json`. Los engines se quedan en la Jetson (`~/dojo/motores/`): la estación 3 usa el elegido.

**Después de la corrida** (la sesión que la reciba): pegar `jetson.log` y las capturas en `kits/borde-tensorrt-solucion/corridas/`, seguir `corridas/LEEME.md` (rehacer la página con `contenido.py`) y revisar lo que la corrida confirma:
- la versión de `trt.__version__`, `platform_has_fast_int8` y el aviso de INT8 en 8.2.1;
- que `cudaMemcpy` y `libcudart.so.10.2` funcionen por ctypes;
- los tiempos de construir y evaluar, y el pico de memoria al construir (contra `RESERVA_CONSTRUIR_MIB`);
- los umbrales `[supuesto]` de `caso.env`;
- si la deriva del Pillow de la Jetson es la que midió `mac/sesgo.py` (dmax ≈ 0.75 en el tensor);
- y que las muestras de `mundo/muestras/` tengan la forma de las capturas reales. Si no la tienen, se corrige `hacer_muestras.py`.

## Fase B3: lo que quedó (2026-12-13)

**Publicado**: dos commits en `main`. El 7e9be1d trae la estación y el 5611abf corrige la ruta de `decision.json` de la estación 2: es `~/dojo-b2/decision.json`, como la deja la hoja de B2, no `~/dojo-b2/borde-tensorrt/…`. El BUILD es ec6a334af308, con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-13:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js` (ec6a334af308);
- <https://dojo.trueml.app/borde/camara/> es idéntica a `dist/borde/camara/index.html` y tiene 18 cajas de «Salida pendiente»;
- la portada dice «IA en el borde» con «3 de 8 listas»;
- el zip <https://dojo.trueml.app/kits/borde-camara.zip> (478,531 bytes, 54 archivos) es idéntico al de `dist/`. Recién descomprimido, pasa `python3 verificar.py mundo scripts capturas` (3/3, sin venv).

Antes de cada push se revisó que ninguna otra rama tuviera commits de `apps/taller-ai` sin merge: no había ninguna. Los dos entraron a `main` sin merge (fast-forward).

**Lo que se construyó** (`apps/taller-ai`):
- **Kit** `kits/borde-camara/`. En la Mac, el pipeline de la persona solo usa la biblioteca estándar. `mac/hacer-video.py` usa el venv de la estación 4 (Pillow) y `ffmpeg`.
  - **`jetson/`** (Python 3.6 y bash, sin instalar nada: JetPack ya trae OpenCV 4.1.1 y GStreamer 1.14.5):
    - `gst.py`: arma las cadenas de GStreamer. La de cámara es `nvarguscamerasrc sensor-id=0 ! video/x-raw(memory:NVMM),width=1280,height=720,framerate=30/1,format=NV12 ! nvvidconv flip-method=0 …`. La del video es `filesrc ! qtdemux ! queue ! h264parse ! nvv4l2decoder ! …`. Las dos terminan en `video/x-raw,format=BGRx ! videoconvert ! video/x-raw,format=BGR ! appsink drop=true max-buffers=1 sync=false`. Con `--pre vic`, `nvvidconv` además recorta `left=325 top=45 right=955 bottom=675` y escala a 224×224 con `interpolation-method=1` (bilineal). Tiene `--imprimir` y `--probar`, y corre también en la Mac.
    - `camara.py`: la estación entera. Tiene dos lectores:
      - `--lector opencv` (por omisión): `cv2.VideoCapture(cadena, cv2.CAP_GSTREAMER)`.
      - `--lector tubo` (plan B): `gst-launch-1.0 … ! queue max-size-buffers=1 leaky=downstream ! fdsink fd=1`; Python lee del pipe los cuadros BGR crudos.
      Por cada cuadro: preprocesado (`cpu` con el `preprocess.py` de la estación 4, o `vic`), el engine de `decision.json` con `motor.py` de B2, softmax, veredicto del cuadro con `UMBRAL_P` y voto de `VOTO_VENTANA` cuadros por producto. Mide `espera`, `pre`, `inf`, `pos` y `total` por cuadro, y corre `tegrastats` en paralelo.
      Opciones: `--fuente camara|video`, `--cada-cuadro` (el video sin tirar cuadros), `--orden <clase>`, `--segundos`, `--ver <puerto>` (MJPEG por HTTP con `ThreadingMixIn`, porque Python 3.6 no trae `ThreadingHTTPServer`), `--guardar-cada <s>`, `--salida` e `--info`. Si algo no está, se detiene con `### alto` y el arreglo de esa causa.
    - `captura.py`: escribe la captura y el voto; `hacer_muestras.py` lo importa, así las muestras salen del mismo código.
    - `probar-camara.sh`: el daemon `nvargus-daemon`, `dmesg | grep imx219`, `/dev/video0`, los modos `GST_ARGUS`, una foto de 30 cuadros con `nvjpegenc` y los FPS con `fpsdisplaysink`.
    - `preparar.sh`: solo revisa, no instala nada. Revisa los elementos de GStreamer, el cv2 con su línea de GStreamer y el engine de la estación 2.
    - `grabar.sh <s>`: graba la cámara a `video/grabado.mp4` con `nvv4l2h264enc`.
    - `stream.sh <IP de la Mac>`: manda la cámara por RTP H.264 con `rtph264pay config-interval=1 pt=96` y `udpsink port=5000`.
    - Copias byte por byte de `motor.py` (B2) y de `preprocess.py` (A4); sus sha256 van en `caso.env`.
  - **`mac/`**:
    - `hacer-video.py <A4> entrada/video`: arma `banda.mp4` (40 productos de las fotos de prueba, 1,800 cuadros, 60 s, 1280×720 a 30 FPS, H.264 Main, ≈ 4.3 MB) y su `guion.csv`. Es determinista: dos corridas dan el mismo sha256. 8 de los 40 productos traen una orden de otra clase.
    - `llevar.sh` (`--local DIR`): `jetson/`, `caso.env`, la `decision.json` de la estación 2 y, si ya existe, el video, todo a `jetson-dojo:~/dojo/camara/`. Por SSH revisa que el engine de esa decisión esté en la Jetson.
    - `traer.sh` (`--local DIR`): las 5 capturas a `entrada/` (las anteriores van a `entrada/anteriores/`) y los JPEG a `entrada/cuadros/`.
    - `ver-stream.sh`: escribe `stream.sdp` con la IP de la Mac y abre `ffplay -protocol_whitelist file,udp,rtp`.
    - `contenedor.sh`: imagen `dojo-camara-py36:jp46` (Ubuntu 18.04 arm64, Python 3.6.9, GStreamer 1.14.5 en software) para probar `jetson/` en la Mac.
  - **Lo demás**:
    - `caso.env`: cada número con su fuente o `[supuesto]`.
    - `mundo/imx219.json`: los 5 modos del sensor. `mundo/camara.sdp`.
    - 5 capturas MUESTRA: `probar-camara`, `correr-camara-cpu`, `correr-camara-vic`, `correr-video-cpu` y `correr-video-vic`. También `estacion2/decision.json` (la MUESTRA de B2) y `video/guion.csv` (el real que sale de `hacer-video.py`).
    - 4 variantes para las fallas.
    - `verificar.py` con 8 checks: mundo, scripts, camara, capturas, tiempos, video, presupuesto y listo.
    - `romper.py` con 6 fallas: `bgr` (cae en scripts), `sin-drop` (tiempos), `argus` (camara), `modo-sensor` (mundo), `ventana` (video) y `otro-engine` (capturas). Ninguna toca `pipeline/`.
    - README, CLAUDE.md, BITACORA.md y `taller/`.
- **Pipeline de la persona** (`pipeline/`; la solución está en `kits/borde-camara-solucion/pipeline/`):
  - `tiempos.py` → `tiempos.json` y `tiempos.md`: FPS de punta a punta, p50/p99 de cada parte, el cuello de botella, la cola si no hay `drop`, y `tegrastats` con `VIC_FREQ`.
  - `veredictos.py` → `veredictos.json` y `veredictos.md`: el video contra su guion, falsos ok y falsos no, y el acuerdo cuadro por cuadro entre cpu y vic.
  - `presupuesto.py` → `presupuesto.json`, `presupuesto.md` y `decision.json` (esquema `borde/camara v1`, lo que recibe la estación 4 del borde; `presupuesto.json` lleva `borde/presupuesto v1`). Compara cada modo contra `FPS_META=15`, `LAT_META_MS=100` y `FALSOS_OK_MAX=0`.
- **Solución** `kits/borde-camara-solucion/`:
  - `hacer_muestras.py`, `hacer_esqueleto.py`, `colores.py` + `colores.json`;
  - `jetson_falsa.py`: un TensorRT falso que clasifica por color, solo para el contenedor. No viene en el zip y su exactitud es FALSA;
  - `probar.sh`, `probar-fallas.sh`, `probar-jetson.sh`, `contenido.py` y `corridas/LEEME.md`.
- **Página** `/borde/camara/`:
  - 17 conceptos, 5 precálculos (píxeles por segundo, la caja del recorte, el presupuesto de 66.7 ms, cuadros por producto y ancho de banda);
  - el Guiado del 0 al 8 (mundo, scripts, la cámara, la cadena, tiempos, video y veredicto, cpu contra vic, verla desde la Mac, presupuesto y listo);
  - 8 objetivos, 6 fallas y el repaso;
  - 18 cajas de «Salida pendiente»: las de la hoja de abajo.
  - Lo que corrió en el contenedor lleva `donde: "contenedor"` y lo dice.
- `content/teoria-ramas.json` → `borde.camara`: Sensei `latencia`, más `imagenes` y `colas`; requisitos `percentiles`, `cpu-gpu` y `unidades`. `sync.mjs` también tocó otras apps: se revirtió, y solo quedó `taller-ai/content/sensei.json`.

**Probado en la Mac** (M4, Docker 29.2, `ffmpeg`, con el modelo de ensayo de la estación 4):
- `probar.sh`: `verificar.py` 8/8 con la solución. Con el esqueleto falla `p0 esqueleto`, como debe.
- `probar-fallas.sh`: cada una de las 6 fallas rompe su check, se confirma con el comando de la página, se arregla y vuelve a 8/8.
- `probar-jetson.sh`, en un Ubuntu 18.04 arm64 con Python 3.6.9 y GStreamer 1.14.5 en software (`videotestsrc` y `avdec_h264` en lugar de Argus y `nvv4l2decoder`, `videocrop` + `videoscale` en lugar de `nvvidconv`, y la Jetson falsa):
  - el video de 1,800 cuadros, procesado cuadro por cuadro en cpu y en vic;
  - la cámara de prueba a 29.7 FPS;
  - `--ver 8080` responde HTTP 200 `multipart/x-mixed-replace`;
  - Ctrl+C deja 0 `gst-launch` vivos;
  - el video en tiempo real con `identity sync=true` da 118 cuadros en 4 s. Sin él, la cola tiraba casi todo: 4 cuadros en 4 s;
  - `traer.sh --local`, y la solución lee esas capturas.
- `check.mjs` en «todo bien»: `/borde/camara/` a 375, 768 y 1024 px, y 375 en oscuro.
- **No se probó** (falta una Jetson con cámara):
  - Argus, el ISP, `nvvidconv` en el VIC (la caja y la interpolación), `nvv4l2decoder`/`nvv4l2h264enc`/`nvjpegenc`, `tegrastats` y el engine real;
  - **el lector `opencv` con el OpenCV 4.1.1 de JetPack**: el `python3-opencv` 3.2 de Ubuntu 18.04 viene sin GStreamer, y compilar el 4.1.1 en Docker lo negó el permiso de la sesión. Solo se probó su `### alto`; el lector `tubo` sí se probó de punta a punta;
  - el RTP hacia `ffplay` (solo `bash -n` y su uso) y `grabar.sh`.
  Las cifras de la página son de las MUESTRAS: camara-cpu 18.83 FPS y ≈ 89.5 ms; camara-vic 28.2 FPS y ≈ 69.4 ms; en video, 38 de 40 productos bien y 0 falsos ok. La decisión: camara-vic.

**Revisión de hechos** (2026-12-13; el detalle está en la carpeta de la sesión, `b3-hechos.md`):
- **OpenCV 4.1.1** en JetPack 4.6/4.6.1, sin CUDA. Que traiga `WITH_GSTREAMER=ON` lo dice personal de NVIDIA en los foros (tema 232087); no hay una salida real de `getBuildInformation()` de 4.6.1, y hay un reporte de «GStreamer: NO» en una Xavier NX. Por eso `--info` lo revisa y existe el plan B.
- **El `appsink` de OpenCV 4.1.1** (`cap_gstreamer.cpp`, etiqueta 4.1.1) acepta BGR, GRAY8 y algunos YUV, **no BGRx**: de ahí el `videoconvert` en la CPU. Con una cadena escrita a mano no pone `drop`, así que va explícito. `CAP_PROP_POS_MSEC` es la posición de la cadena, no el PTS del cuadro, y no se usa.
- **nvvidconv** (guía de L4T 32.7.1): saca BGRx/RGBA/I420/NV12/GRAY8, no BGR. Tiene `flip-method` 0–7 e `interpolation-method` 0–5 (omisión 4, «Smart»; 1 es bilineal). `left/top/right/bottom` son coordenadas, deducido del único ejemplo de la guía. Que corra en el VIC es práctica común, pero la guía no lo dice literal: la página dice «en la práctica».
- **IMX219**: el formato de la línea `GST_ARGUS: … FR = …` sale del código de `nvarguscamerasrc`. Los modos salen de un log real en una Nano (foro, tema 217598): 3264×2464@21, 3264×1848@28, 1920×1080@30, 1640×1232@30 y 1280×720@60. El de 1280×720@120 se quitó en JP 4.5 (tema 174327).
- **El JetBot** (`jetbot/camera/opencv_gst_camera.py`) usa `sensor-mode=3`, 816×616 y `nvvidconv ! BGRx ! videoconvert ! appsink`: la misma forma de cadena.
- **Waveshare IMX219-160 rojiza**: `camera_overrides.isp` va en `/var/nvidia/nvcam/settings/` (664, root:root), según la wiki de Waveshare. Reiniciar `nvargus-daemon` después es práctica de los foros.
- **Errores de Argus**: «Failed to create CaptureSession» se arregla con `sudo systemctl restart nvargus-daemon`; el mensaje EGL no es «inofensivo» según NVIDIA. Las dos cosas son solo de los foros, y la página lo dice así.
- **H.264, JPEG y RTP**: guía 32.7.1 (`qtdemux ! queue ! h264parse ! nvv4l2decoder`, `nvv4l2h264enc insert-sps-pps=true`, `rtph264pay pt=96`, `nvjpegenc`). `ffplay` necesita `-protocol_whitelist file,udp,rtp`.
- **GStreamer 1.14.5**: `fpsdisplaysink` (el formato de `last-message`) y `appsink` (`drop=false`, `max-buffers=0` y `sync=true` por omisión), del código.
- **Python 3.6**: no trae `ThreadingHTTPServer` (llegó en 3.7).
- **`tegrastats`**: `VIC_FREQ carga%@MHz` (guía 32.7.1, apéndice).

**Decisiones sin el dueño** (regla 9; las 19 del constructor y las 4 de la página están en `b3-notas.md`):
- **Dos lectores de cuadros.** `opencv` es el que se usa por omisión, porque es lo que usa el JetBot. `tubo` es el plan B, por si el cv2 de la Jetson dice «GStreamer: NO». Sin un OpenCV con GStreamer en la Mac, el `tubo` es lo único probado de punta a punta.
- **Captura a 1280×720@30** (`CAP_*` en `caso.env`, `[supuesto]`). Usa el modo de 60 FPS del sensor, que Argus baja a 30. No es el `sensor-mode=3` del JetBot: 1280×720 deja un recorte cuadrado de 630 px al centro.
- **El recorte en `vic`** es la caja `325,45,955,675`. La receta de la estación 4 (resize a 256 y centro de 224) cae en 323.4–953.4, así que hay 2 px de diferencia; se explica como parte de la deriva cpu contra vic.
- **La latencia** se estima como p99 del total + 1000/fps de la fuente. El tiempo del sensor al `appsink` no se mide, y la página lo dice.
- **5 capturas, no más.** Las de cámara deciden FPS y latencia; las de video (siempre `--cada-cuadro`) deciden falsos ok y el acuerdo cpu/vic, cuadro por cuadro contra el mismo guion.
- **Umbrales `[supuesto]`**: `UMBRAL_P=0.6`, `VOTO_VENTANA=5`, `SEG_PRODUCTO=1.5`, `FPS_META=15`, `LAT_META_MS=100` y `FALSOS_OK_MAX=0`.
- `preparar.sh` solo revisa: instalar el `opencv-python` de pip taparía el cv2 de JetPack, que trae GStreamer.
- `llevar.sh` se corre dos veces. En el paso 1 lleva los scripts y la decisión; en el paso 5, el video.
- `j7 ver` escribe a `--salida /tmp/ver.txt` para no pisar la captura del paso 4. Sus JPEG se traen con `scp`; con `traer.sh` las capturas se moverían a `anteriores/` otra vez.
- En la Jetson todo vive en `~/dojo/camara/`; en la Mac, en `~/dojo-b3/`. El engine es el que dice la `decision.json` de la estación 2.

### Hoja de corrida para el dueño (estación 3, ≈ 25–35 min con la Jetson)

Pide:
- **la estación 1 hecha**: `ssh jetson-dojo` entra; sin escritorio; MAXN; la fuente de barril.
- **la estación 2 hecha**: el engine elegido en `~/dojo/motores/` y `~/dojo-b2/decision.json` en la Mac.
- **la estación 4 en la Mac**: en `~/dojo-a4/`, con su `.venv`.
- **`ffmpeg` en la Mac**: `brew install ffmpeg`.
- **la cámara en CAM0**, conectada con la Jetson **apagada**: conectarla en caliente puede dañar la cámara o el puerto.

Cada salida se pega tal cual en `kits/borde-camara-solucion/corridas/jetson.log`, bajo su encabezado `### …`. Las 5 capturas de `~/dojo/camara/capturas/`, `prueba.jpg` y unos JPEG de `cuadros/` se copian a `corridas/capturas/`.

**0. Preparar** · **Mac** · ≈ 1 min. No se pega nada.
```bash
cd ~/Documents/ML_from_scratch && git pull
cp -R apps/taller-ai/kits/borde-camara ~/dojo-b3
mkdir -p ~/dojo-b3/pipeline && cp apps/taller-ai/kits/borde-camara-solucion/pipeline/*.py ~/dojo-b3/pipeline/
cd ~/dojo-b3
python3 verificar.py mundo scripts capturas
ls ~/dojo-b2/decision.json ~/dojo-a4/.venv/bin/python && ffmpeg -version | head -1
```

1. **`### m1 llevar`** · **Mac**, con la Jetson prendida · segundos.
   ```bash
   cp ~/dojo-b2/decision.json entrada/estacion2/
   bash mac/llevar.sh
   ```
   - Debe nombrar tu engine, ya sin «MUESTRA». Mientras no traigas tus capturas, `verificar.py capturas` dirá «otro engine»: es esperado.
2. **`### j1 preparar`** y **`### j1 info`** · **Jetson** · ≈ 10 s y segundos.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/camara/preparar.sh'
   ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --info'
   ```
   - La línea que decide todo: «cv2 4.1.1 · GStreamer: YES». **Si dice NO**, agrega `--lector tubo` a cada `camara.py` de abajo y dilo en el log. Además pega la salida de `ssh jetson-dojo "python3 -c 'import cv2; print(cv2.__file__)'"`.
3. **`### j2 probar-camara`** y **`### j2 gst-launch`** · **Jetson**, sin nada más usando la cámara · ≈ 30 s y ≈ 5 s.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/camara/probar-camara.sh'
   ssh jetson-dojo "gst-launch-1.0 -e nvarguscamerasrc sensor-id=0 num-buffers=90 ! 'video/x-raw(memory:NVMM), width=1280, height=720, framerate=30/1, format=NV12' ! fakesink"
   ```
   - Pega completas las líneas `GST_ARGUS: … FR = …`: confirman los modos de `mundo/imx219.json`.
4. **`### m2 foto`** · **Mac** · segundos.
   ```bash
   bash mac/traer.sh && open entrada/cuadros/prueba.jpg
   ```
   - Agrega una línea al log: ¿la foto sale enfocada, del color correcto y al derecho? Si sale rojiza, mira «Si algo se detiene». Si sale de cabeza, `CAP_FLIP=2` en `caso.env` y vuelve a correr `bash mac/llevar.sh`.
5. **`### j3 cadena`** · **Jetson** · ≈ 10 s. Es la cadena real con `nvvidconv` en el VIC, sin Python.
   ```bash
   ssh jetson-dojo 'cd ~/dojo/camara && timeout -s INT 10 gst-launch-1.0 -e -v $(python3 gst.py --imprimir camara vic | sed "s/appsink.*/fpsdisplaysink video-sink=fakesink text-overlay=false sync=false/") 2>&1 | grep -o "rendered.*" | tail -3'
   ```
   - Debe dar `average:` cerca de 30. Si sale «could not link» o «erroneous pipeline», pégalo: confirma o corrige la caja y `interpolation-method=1`.
6. **`### j4 camara-cpu`** y **`### j4 camara-vic`** · **Jetson**, con un cartón de leche frente a la cámara · ≈ 70 s cada una.
   ```bash
   ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente camara --pre cpu --orden Milk'
   ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente camara --pre vic --orden Milk'
   ```
   - Lo que deberías ver (no medido; muestra): cpu cerca de 19 FPS y vic cerca de 28. La primera confirma o corrige los ≈ 19.6 ms del preprocesado en la CPU.
7. **`### m5 llevar`** · **Mac** · ≈ 15 s.
   ```bash
   ~/dojo-a4/.venv/bin/python mac/hacer-video.py ~/dojo-a4 entrada/video
   bash mac/llevar.sh
   ```
8. **`### j5 video-cpu`** y **`### j6 video-vic`** · **Jetson** · ≈ 1.5 min y ≈ 1 min.
   ```bash
   ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente video --pre cpu --cada-cuadro'
   ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente video --pre vic --cada-cuadro'
   ```
9. **`### j7 ver`** · **Jetson**, más el navegador de la Mac · 60 s.
   ```bash
   ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente camara --pre vic --orden Milk --segundos 60 --ver 8080 --guardar-cada 5 --salida /tmp/ver.txt'
   ```
   - Mientras corre, abre `http://jetson-dojo.local:8080/` en la Mac. Si no abre, usa la IP de `ssh jetson-dojo hostname -I`. Anota qué se veía y con cuánto retraso, a ojo.
10. **`### m7 cuadros`** · **Mac** · segundos.
    ```bash
    mkdir -p entrada/cuadros && scp 'jetson-dojo:dojo/camara/cuadros/*.jpg' entrada/cuadros/ && ls entrada/cuadros && open entrada/cuadros
    ```
11. **`### j7 stream`** · **Mac** (2 terminales) y **Jetson** · ≈ 1 min.
    ```bash
    bash mac/ver-stream.sh
    ```
    En otra terminal de la Mac, con la IP que imprimió `ver-stream.sh`:
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/camara/stream.sh <IP de tu Mac>'
    ```
    - Ctrl+C en la Jetson para parar. Pega lo que imprimió cada uno y si `ffplay` mostró la cámara. Si no muestra nada, revisa que el firewall de la Mac deje entrar UDP 5000.
12. **`### j7 grabar`** · **Jetson** · ≈ 15 s.
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/camara/grabar.sh 10'
    ```
13. **`### m8 traer`** y **`### m8 verificar`** · **Mac** · segundos.
    ```bash
    bash mac/traer.sh
    python3 pipeline/tiempos.py && python3 pipeline/veredictos.py && python3 pipeline/presupuesto.py
    python3 verificar.py
    ```
    - Debe dar 8/8, y `listo` debe decir «tu Jetson», con el modo elegido, sus FPS y la latencia.
14. **Manda a la sesión** `jetson.log`, las 5 capturas, `prueba.jpg`, 2 o 3 JPEG de `cuadros/`, `presupuesto.md` y `decision.json`. `grabado.mp4` se queda en la Jetson (`~/dojo/camara/video/`).

**Si algo se detiene**:
- «Failed to create CaptureSession» o «No cameras available»:
  1. `ssh jetson-dojo "ps aux | grep -E 'gst-launch|camara.py'"` y cierra lo que siga vivo.
  2. `ssh -t jetson-dojo 'sudo systemctl restart nvargus-daemon'`.
  3. Si sigue igual, apaga la Jetson, revisa que el cable CSI esté derecho y bien asentado en los dos extremos, y prende.
- Foto rojiza (la IMX219-160 de Waveshare): el `camera_overrides.isp` de la wiki de Waveshare va en `/var/nvidia/nvcam/settings/` (664, root:root); después, reinicia `nvargus-daemon`. Es una descarga: decide tú.
- `### alto` de `camara.py`: pégalo completo, con el arreglo que propone.
- «nvbuf_utils: Could not get EGL display connection»: pégalo y di si la cadena siguió corriendo.

**Después de la corrida** (la sesión que la reciba):
1. Pegar `jetson.log` y las capturas en `kits/borde-camara-solucion/corridas/` y seguir `corridas/LEEME.md`: `probar.sh`, `probar-fallas.sh`, `probar-jetson.sh`, `python3 contenido.py <dir> ~/dojo-a4 <dir-pj>` y `node tools/build.mjs && node tools/check.mjs`.
2. Revisar lo que la corrida confirma:
   - el OpenCV 4.1.1 con «GStreamer: YES» (y si no, que el `tubo` aguante solo);
   - la caja, `interpolation-method=1` y el `VIC_FREQ` de `tegrastats` mientras corre `vic`;
   - los modos del IMX219 y el formato de `GST_ARGUS` contra `mundo/imx219.json` y la regex de `tiempos.py`;
   - si hizo falta el `.isp`;
   - los ≈ 19.6 ms del preprocesado en la CPU y los FPS de cada modo;
   - `UMBRAL_P`, `VOTO_VENTANA` y las metas de `caso.env`, con los falsos ok del video;
   - que el RTP llegue a `ffplay` y que `grabar.sh` deje un mp4 que abra;
   - que las muestras de `mundo/muestras/` tengan la forma de las capturas reales. Si no la tienen, se corrige `hacer_muestras.py`.

## Fase B4: lo que quedó (2026-12-13)

**Publicado**: el commit 51defcb (la estación, con sus WIP 299db0e…93d46a1) está en `main`. El BUILD es 6f8430da60a6, con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-13:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js` (6f8430da60a6);
- <https://dojo.trueml.app/borde/memoria/> es idéntica a `dist/borde/memoria/index.html` y tiene 22 cajas de «Salida pendiente»;
- la portada dice «IA en el borde» con «4 de 8 listas»;
- el zip <https://dojo.trueml.app/kits/borde-memoria.zip> (350,538 bytes, 80 archivos) es idéntico al de `dist/`. Recién descomprimido, pasa `python3 verificar.py mundo scripts capturas` (3/3, sin venv).

Antes del push se revisó que ninguna otra rama tuviera commits de `apps/taller-ai` sin merge: no había ninguna. Entró a `main` sin merge (fast-forward desde 1c8100e).

**Lo que se construyó** (`apps/taller-ai`):
- **Kit** `kits/borde-memoria/`. En la Mac, el pipeline de la persona solo usa la biblioteca estándar.
  - **`jetson/`** (Python 3.6 y bash, sin instalar nada; viaja a `~/dojo/memoria/`):
    - `registrar.py`: el registrador de `tegrastats`. Corre `tegrastats --interval <ms>` (con `--sudo`, por `sudo`), parsea cada línea con `parsear()` y escribe un CSV de columnas fijas (RAM, swap y su caché, los 4 núcleos con `off`, EMC, GR3D, VIC, las zonas térmicas, `POM_5V_IN/GPU/CPU` en cualquier orden y los topes `cpu_max_mhz`/`gpu_max_mhz` leídos de `/sys` en cada fila) y las líneas crudas aparte (`<base>.tegrastats.txt`, `t=<s> <línea>`). `flush()` en cada fila y `os.fsync()` cada 10: un corte de luz pierde a lo más 10 s. Rota con `--rotar-s`; Ctrl+C y SIGTERM cierran limpio y matan a `tegrastats`. Acepta `GR3D_FREQ 0%` sin `@MHz` (sin permisos) y un prefijo de fecha.
    - `escalones.py` + `cuda_ctx.py`: la memoria por escalones, como la caída de `MemAvailable` (no `MemFree`): `reposo` → `gstreamer` (la cadena de la B3 a `fakesink`, con Argus) → `cuda` (`cudaFree(0)` por ctypes) → `engine` (el engine de la decisión de la B3 con el `motor.py` de B2; incluye cuDNN, cuBLAS y TensorRT) → `pipeline` (`camara.py` solo, medido a los 20 s). Por escalón: `/proc/meminfo` completo (con `NvMapMemUsed`), la RAM de `tegrastats`, el RSS de los procesos y, con root, `/sys/kernel/debug/nvmap/iovmm/clients`. `--falso` para el contenedor.
    - `presion.py <--config zram|archivo|sin-swap> [--con-camara]`: pide memoria en trozos de 64 MiB y los toca; por trozo, el tiempo, `pswpin/pswpout` de `/proc/vmstat` y los sectores escritos a `mmcblk0` de `/proc/diskstats`. Con `--con-camara` corre la pipeline de la B3 al mismo tiempo y mide sus FPS. Guarda: se detiene si `MemAvailable + SwapFree − paso` baja de `RESERVA_PRESION_MB` (también mira el límite del cgroup), y se pone `oom_score_adj` 1000.
    - `swap.sh <ver|archivo|quitar-archivo|zram-off|zram-on> [--simular]`: el archivo de swap con `dd` (no `fallocate`), `chmod 600`, `mkswap`, `swapon -p 0` y **sin tocar `/etc/fstab`**; zram se apaga con `swapoff /dev/zramN` + `echo 1 > /sys/block/zramN/reset` y se prende con `systemctl start nvzramconfig` (`systemctl stop` no lo apaga: el servicio no tiene `ExecStop`).
    - `sostenido.sh <0|1> <si|no> [--clocks] [--minutos N]`: el modo con `nvpmodel -m`, el ventilador a mano (`temp_control=0` + `target_pwm` 255 o 0), `jetson_clocks` (con `rm -f` antes de `--store`, porque pregunta «Can I overwrite it?») y 10 min de `camara.py --fuente camara` con `registrar.py` en paralelo; espera a que la temperatura baje de `TEMP_INICIO_MAX` antes de empezar. Al salir, por `trap`, restaura: modo 0, `jetson_clocks --restore`, `temp_control=1`. Aborta a `TEMP_ABORTAR` (95 °C, en las zonas CPU/GPU) con código 3; Ctrl+C da 130.
    - `por_segundo.py` (los FPS por segundo de la captura de `camara.py`) y `preparar.sh` (solo revisa).
  - **`mac/`**: `llevar.sh` y `traer.sh` (los dos con `--local DIR`), `contenedor.sh` (la imagen `dojo-camara-py36:jp46` de la B3, con `--memoria 512m`).
  - **Lo demás**: `caso.env` (cada número con su fuente o `[supuesto]`), 11 capturas y 6 registros MUESTRA en `mundo/muestras/laboratorio/` (con `prediccion.json` y la `estacion3/decision.json` de la B3), variantes para las fallas, `verificar.py` con 8 checks (mundo, scripts, capturas, registro, presupuesto, swap, energia y listo), `romper.py` con 6 fallas (`memfree`, `escritorio`, `sin-flush`, `fstab`, `olvido-swap`, `sin-enfriar`; ninguna toca `pipeline/`), README, CLAUDE.md, BITACORA.md y `taller/`.
- **Pipeline de la persona** (`pipeline/`; la solución en `kits/borde-memoria-solucion/pipeline/`):
  - `registro.py`: `parsear()` de una línea cruda (el check `registro` la compara contra lo que escribió `registrar.py`), `leer_csv()`, `por_minuto()`, `resumen()`.
  - `presupuesto.py` → `presupuesto.json` y `.md`: la predicción (6 partidas: sistema, gstreamer, cuda, bibliotecas, engine, resto de la pipeline) contra los escalones, lo que queda libre y si cabe un segundo engine (lo que pide el *shadow mode* de la estación 7) con `MARGEN_MB`.
  - `swap.py` → `swap.json` y `.md`: MiB que se pudieron pedir, ms por trozo, FPS durante la presión y MB escritos a la microSD (`ESCRITO_MAX_MB=100`).
  - `energia.py` → `energia.json`, `energia.md` y `decision.json` (esquema `borde/memoria v1`, lo que reciben las estaciones 5 y 7): por corrida, FPS por minuto y su peor minuto, temperaturas y su pendiente final, throttling (el tope de frecuencia baja respecto del inicio, o CPU ≥ 97 °C / GPU ≥ 97.5 °C), potencia media de `POM_5V_IN` y **mJ por cuadro**. Elige la de menos mW que sostiene `FPS_META` sin throttling y estable (`PENDIENTE_MAX`, `TEMP_OK_MAX`), sumando `FAN_MW` a las de ventilador; si ninguna sin ventilador sirve, «ventilador obligatorio».
- **Solución** `kits/borde-memoria-solucion/`: `hacer_muestras.py`, `hacer_esqueleto.py`, `falsos.py` (la Jetson de mentira para el contenedor: `tegrastats`, `nvpmodel`, `jetson_clocks`, el ventilador y las zonas térmicas; no viene en el zip), `probar.sh`, `probar-fallas.sh`, `probar-jetson.sh`, `contenido.py` y `corridas/LEEME.md` (las 22 secciones que lee `contenido.py`).
- **Página** `/borde/memoria/`: 18 conceptos (memoria unificada, `MemFree` contra `MemAvailable`, page cache, RSS, nvmap y CMA, contexto de CUDA, las bibliotecas, OOM killer, swap, zram, swappiness, desgaste de la microSD, DVFS, `nvpmodel`, `jetson_clocks`, throttling, energía por cuadro, ventilador PWM…), 7 precálculos (registro por hora, presupuesto, segundo engine, microSD, energía por cuadro, el modo de 5 W, minutos al freno), el Guiado del 0 al 8 (mundo, scripts, registro, presupuesto, swap, energía, calor, decisión, listo), 8 objetivos, 6 fallas y el repaso. 22 cajas de «Salida pendiente»: las de la hoja de abajo. Lo que corrió en el contenedor lleva `donde: "contenedor"` y lo dice.
- `content/teoria-ramas.json` → `borde.memoria`: Sensei `memoria` («Memoria, caché y disco»), más `cpu-gpu` y `sistema-operativo`; requisitos `unidades`, `programa-proceso` y `percentiles`. `sync.mjs` también tocó otras apps: se revirtió, y solo quedó `taller-ai/content/sensei.json`.

**Probado en la Mac** (M4, Docker, Python 3.6.9 en `dojo-camara-py36:jp46`):
- `probar.sh`: `verificar.py` 8/8 con la solución; con el esqueleto falla `p0 esqueleto`, como debe.
- `probar-fallas.sh`: cada una de las 6 fallas rompe su check, se confirma, se arregla y vuelve a 8/8.
- `probar-jetson.sh` (con `falsos.py`): `registrar.py` cierra limpio con Ctrl+C; con `kill -9` quedan 7 filas = 7 líneas crudas; la rotación da 3 partes. `presion.py` en un contenedor de 512 MiB se detiene en 320 MiB por la guarda, sin OOM kill. `escalones.py --falso`, `swap.sh --simular` y `sostenido.sh --simular` corren; `sostenido.sh` restaura todo al terminar, con Ctrl+C (130) y al abortar a 96 °C (3).
- `check.mjs` en «todo bien»: `/borde/memoria/` a 375, 768 y 1024 px, y a 375 en oscuro.
- **No se probó** (falta la Jetson): `tegrastats` real (con y sin `sudo`, por un tubo), `nvpmodel`, `jetson_clocks --store/--restore`, el ventilador, zram (`swapoff`, `reset`, `nvzramconfig`), el `dd` en la microSD, `drop_caches`, nvmap en debugfs, el contexto de CUDA y el engine reales, `/sys` de la GPU, el aviso del EMC en `dmesg` y la cámara durante 10 min.
  Las cifras de la página son de las MUESTRAS: libre con la pipeline 2,215 MiB y un segundo engine cabe; swap elegido zram (el archivo en la microSD cae a 9.4 FPS y escribe 1.1 GB); modo elegido 5 W sin ventilador, 18.8 FPS sostenidos y 244 mJ por cuadro (MAXN da 28.2 FPS a 262 mJ; MAXN sin ventilador queda fuera por la temperatura que sigue subiendo).

**Revisión de hechos** (2026-12-13; el detalle está en la carpeta de la sesión, `b4-hechos.md`):
- **`tegrastats`** da la RAM en MiB (base 1024): 3956/1978 cuadra con el script de zram. Sin permisos sale `GR3D_FREQ 0%` sin `@MHz`. `PMIC@100C` es un valor fijo, no una medida.
- **Memoria de la GPU**: en la Nano sale de la RAM del sistema y no aparece en el RSS del proceso. `NvMapMemUsed` está en `/proc/meminfo` de L4T 32.7.1 (sin `sudo`). `/sys/kernel/debug/nvmap/iovmm/clients` existe (root), con `CLIENT PROCESS PID SIZE` y una fila `total`.
- **Bibliotecas**: cuDNN, cuBLAS y TensorRT ocupan «600~800MiB» en la Nano (personal de NVIDIA); en una medición de NVIDIA, cuBLAS 113 MB, cuDNN 391 MB y TensorRT 77 MB, y no se liberan hasta que termina el proceso. El costo del contexto de CUDA solo **no tiene cifra publicada** (`[sin fuente]`: lo da la medición).
- **zram** (`nvzramconfig`): 4 dispositivos que suman la mitad de MemTotal, `lzo`, prioridad 5, `swappiness` 60. El servicio es `Type=simple` sin `ExecStop`. El `man swapon` de Ubuntu 18.04 pide `dd` en ext4. MicroSD A1 = 1,500/500 IOPS y A2 = 4,000/2,000 (4 KB, SD Association).
- **Energía**: `nvpmodel -q` imprime `NV Power Mode: MAXN` y `0`, y el modo se queda al reiniciar. 5 W: la guía dice CPU 918 MHz y GPU 640 MHz; en `/sys` se lee CPU 921,600 kHz, y la GPU probablemente 614.4 MHz **[por verificar con `j1 sys`]**. La ruta de la GPU es `/sys/devices/gpu.0/devfreq/57000000.gpu/`.
- **`jetson_clocks`** no prende el ventilador sin `--fan` desde L4T 32.4. El ventilador arranca solo por temperatura (`temp_control=1`, desde ≈ 51 °C).
- **Throttling**: CPU 97 °C y GPU 97.5 °C; apagado a 102 °C y 102.5 °C (la guía térmica de NVIDIA pide cuenta: la cifra viene de un foro). PLL-therm a 70 °C activa un refresh doble de la DRAM y lo dice `dmesg`; su efecto en los FPS no tiene fuente. Se detecta por el tope (`max_freq`), no por `cur_freq`.
- **Calor publicado** (CNX Software, 2019): con solo el disipador en MAXN, la inferencia sola llegó a 77 °C en la CPU sin frenar; CPU más inferencia llegó a ≈ 97 °C y frenó. No hay FPS publicados de 5 W contra MAXN.

**Decisiones sin el dueño** (regla 9; el detalle está en `b4-notas.md`):
- **Las corridas de 10 min usan la cámara**, no el video de la B3 (dura 60 s). Una por modo: `m0-ven`, `m0-ven-clocks`, `m1-ven`, `m1-sin` y `m0-sin` (la más caliente al final).
- **«Sin ventilador» es `temp_control=0` + `target_pwm=0`**, no desconectarlo; `sostenido.sh` pide mirar que de verdad se pare.
- **El swap en la microSD nunca va a `/etc/fstab`**: se va al reiniciar. La recomendación que espera la página (zram sí, el archivo en la microSD no) se dice como «lo que deberías ver».
- **La predicción va antes de medir** (`entrada/prediccion.json`, caja `m3 prediccion`), con la partida «bibliotecas» que pide la revisión de hechos.
- `presion.py --con-camara` corre la pipeline él mismo, en lugar de pedir otra sesión de SSH.
- Las fallas `throttle-oculto` y `mib` del diseño se cambiaron por `olvido-swap` y `sin-enfriar`; el throttling se enseña en el paso 6 con casos armados a mano.
- **Umbrales `[supuesto]`** de `caso.env`: `MARGEN_MB=300`, `RESERVA_PRESION_MB=300`, `SWAP_ARCHIVO_MB=2048`, `ESCRITO_MAX_MB=100`, `TEMP_ABORTAR=95`, `TEMP_INICIO_MAX=45`, `ENFRIAR_S=300`, `PENDIENTE_MAX=0.5` °C/min, `TEMP_OK_MAX=82`, `FAN_MW=300`.
- En la Jetson todo vive en `~/dojo/memoria/`; en la Mac, en `~/dojo-b4/`. El engine es el de la `decision.json` de la B3 (`borde/camara v1`).

### Hoja de corrida para el dueño (estación 4, ≈ 2 h con la Jetson: 5 corridas de 10 min más enfriar)

Pide:
- **las estaciones 1 a 3 hechas**: `ssh jetson-dojo` entra; sin escritorio; la fuente de barril con J48; el engine de la estación 2 en `~/dojo/motores/`; `~/dojo/camara/` de la estación 3 y `~/dojo-b3/decision.json` en la Mac;
- **la cámara en CAM0** apuntando a un cartón de leche **con buena luz** (cada corrida dura 10 min);
- **el ventilador en J15** y la Jetson en la mesa, sin nada más corriendo.

Cada salida se pega tal cual en `kits/borde-memoria-solucion/corridas/jetson.log`, bajo su encabezado `### …`. Todo `~/dojo/memoria/capturas/` se copia a `corridas/capturas/`.

**Si algo se corta a la mitad** (el modo de `nvpmodel` sobrevive al reinicio):
```bash
ssh -t jetson-dojo 'sudo nvpmodel -m 0; echo 1 | sudo tee /sys/devices/pwm-fan/temp_control; bash ~/dojo/memoria/swap.sh ver'
```

**0. Preparar** · **Mac** · ≈ 1 min. No se pega nada.
```bash
cd ~/Documents/ML_from_scratch && git pull
cp -R apps/taller-ai/kits/borde-memoria ~/dojo-b4
mkdir -p ~/dojo-b4/pipeline && cp apps/taller-ai/kits/borde-memoria-solucion/pipeline/*.py ~/dojo-b4/pipeline/
cd ~/dojo-b4
python3 verificar.py mundo scripts capturas
ls ~/dojo-b3/decision.json
```

1. **`### m1 llevar`** · **Mac**, con la Jetson prendida · segundos.
   ```bash
   cp ~/dojo-b3/decision.json entrada/estacion3/ && bash mac/llevar.sh
   ```
2. **`### j1 preparar`** · **Jetson** · ≈ 5 s.
   ```bash
   ssh -t jetson-dojo 'sudo -v && bash ~/dojo/memoria/preparar.sh'
   ```
3. **`### j1 sys`** · **Jetson** · segundos. Resuelve casi todos los `[por verificar]`: las rutas de `/sys`, los topes, las zonas térmicas, el ventilador, `NvMapMemUsed`, `CmaTotal` y el servicio de zram.
   ```bash
   ssh jetson-dojo 'nvpmodel -q; cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq; ls /sys/class/devfreq/; cat /sys/devices/gpu.0/devfreq/57000000.gpu/max_freq /sys/devices/gpu.0/devfreq/57000000.gpu/available_frequencies; for z in /sys/devices/virtual/thermal/thermal_zone*; do echo $z $(cat $z/type) $(cat $z/temp); done; ls /sys/devices/pwm-fan/; cat /sys/devices/pwm-fan/temp_control /sys/devices/pwm-fan/target_pwm; grep -i nvmap /proc/meminfo; grep -e MemTotal -e CmaTotal /proc/meminfo; systemctl cat nvzramconfig | head -20; cat /proc/swaps; lsblk -d'
   ```
4. **`### j2 tegrastats`** · **Jetson** · ≈ 10 s. Sin `sudo`, con `sudo` y por un tubo: ¿sale igual, y llega línea por línea?
   ```bash
   ssh -t jetson-dojo 'sudo -v && timeout 3 tegrastats --interval 1000; timeout 3 sudo tegrastats --interval 1000; timeout 4 tegrastats --interval 1000 | cat'
   ```
5. **`### j2 registrar`** · **Jetson** · ≈ 35 s.
   ```bash
   ssh -t jetson-dojo 'sudo -v && python3 ~/dojo/memoria/registrar.py --etiqueta prueba --segundos 30 --sudo && tail -3 ~/dojo/memoria/capturas/registrar-prueba.csv'
   ```
6. **`### j2 kill9`** · **Jetson** · ≈ 15 s. Un corte a la mala: ¿cuántas filas quedan y la última está entera?
   ```bash
   ssh jetson-dojo 'cd ~/dojo/memoria && (python3 registrar.py --etiqueta corte > /dev/null 2>&1 &); sleep 12; pkill -9 -f "[r]egistrar.py --etiqueta corte"; sleep 1; pkill -f "[t]egrastats --interval"; grep -c "^[0-9]" capturas/registrar-corte.csv; tail -1 capturas/registrar-corte.csv'
   ```
7. **`### m3 prediccion`** · **Mac** · lo que tardes. **Antes** del paso 8, llena `entrada/prediccion.json` con tus 6 partidas en MiB (sistema, gstreamer, cuda, bibliotecas, engine, resto) y de dónde sacaste cada una.
   ```bash
   cat entrada/prediccion.json
   ```
8. **`### j3 escalones`** · **Jetson** · ≈ 2 min (usa la cámara).
   ```bash
   ssh -t jetson-dojo 'sudo -v && python3 ~/dojo/memoria/escalones.py'
   ```
   - Lo que deberías ver (no medido; muestra): el escalón `engine` cuesta ≈ 10 veces lo que pesa el engine en disco, por las bibliotecas.
9. **`### j4 swap-ver`** · **Jetson** · segundos.
   ```bash
   ssh -t jetson-dojo 'bash ~/dojo/memoria/swap.sh ver'
   ```
10. **`### j4 presion-zram`** · **Jetson** · ≈ 1–2 min.
    ```bash
    ssh -t jetson-dojo 'python3 ~/dojo/memoria/presion.py --config zram --con-camara'
    ```
11. **`### j4 archivo`** · **Jetson** · ≈ 2–4 min (`dd` de 2 GB a la microSD).
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/memoria/swap.sh zram-off && bash ~/dojo/memoria/swap.sh archivo'
    ```
12. **`### j4 presion-archivo`** · **Jetson** · ≈ 5–10 min (es la microSD: lento a propósito).
    ```bash
    ssh -t jetson-dojo 'python3 ~/dojo/memoria/presion.py --config archivo --con-camara'
    ```
13. **`### j4 sin-swap`** · **Jetson** · ≈ 1–2 min.
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/memoria/swap.sh quitar-archivo && cat /proc/swaps && python3 ~/dojo/memoria/presion.py --config sin-swap --con-camara'
    ```
14. **`### j4 zram-on`** · **Jetson** · segundos. Debe quedar como de fábrica.
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/memoria/swap.sh zram-on && bash ~/dojo/memoria/swap.sh ver'
    ```
15. **Las 5 corridas de 10 min** · **Jetson** · ≈ 12–17 min cada una (enfría sola antes de empezar: ventilador al máximo hasta < 45 °C, hasta 5 min; si no baja, no corre y lo dice: espera unos minutos y repite el mismo comando). No uses `--sin-esperar`. Si una sale «abortada» (código 3), pégala igual: la Jetson regresa sola.
    - **`### j5 m0-ven`**:
      ```bash
      ssh -t jetson-dojo 'bash ~/dojo/memoria/sostenido.sh 0 si'
      ```
    - **`### j5 m0-ven-clocks`**:
      ```bash
      ssh -t jetson-dojo 'bash ~/dojo/memoria/sostenido.sh 0 si --clocks'
      ```
    - **`### j5 m1-ven`**:
      ```bash
      ssh -t jetson-dojo 'bash ~/dojo/memoria/sostenido.sh 1 si'
      ```
    - **`### j5 m1-sin`** (mira si el ventilador de verdad se para y anótalo):
      ```bash
      ssh -t jetson-dojo 'bash ~/dojo/memoria/sostenido.sh 1 no'
      ```
    - **`### j5 m0-sin`** (la más caliente, al final):
      ```bash
      ssh -t jetson-dojo 'bash ~/dojo/memoria/sostenido.sh 0 no'
      ```
16. **`### j5 despues`** · **Jetson** · segundos. Debe decir MAXN, `temp_control` 1, zram en `/proc/swaps` y 0 líneas de swap en `/etc/fstab`.
    ```bash
    ssh jetson-dojo 'nvpmodel -q; cat /sys/devices/pwm-fan/temp_control; cat /proc/swaps; grep -c swap /etc/fstab'
    ```
17. **`### m8 traer`** y **`### m8 verificar`** · **Mac** · segundos.
    ```bash
    bash mac/traer.sh
    python3 pipeline/registro.py && python3 pipeline/presupuesto.py && python3 pipeline/swap.py && python3 pipeline/energia.py
    python3 verificar.py
    ```
    - Debe dar 8/8, y `listo` debe decir «tu Jetson», con lo libre, el swap, el modo y el ventilador elegidos.
18. **Manda a la sesión** `jetson.log`, todo `capturas/`, `presupuesto.md`, `swap.md`, `energia.md` y `decision.json`.

**Después de la corrida** (la sesión que la reciba):
1. Pegar `jetson.log` y las capturas en `kits/borde-memoria-solucion/corridas/` y seguir `corridas/LEEME.md`: `probar.sh`, `probar-fallas.sh`, `probar-jetson.sh`, `python3 contenido.py <dir> <dir-pj>` y `node tools/build.mjs && node tools/check.mjs`.
2. Revisar lo que la corrida confirma (la tabla de `[por verificar]` está en `b4-notas.md` y en `mundo/muestras/LEEME.md`):
   - con `j1 sys`: las rutas de `max_freq` de la GPU, los topes reales del modo 5 W (¿921.6 y 614.4?), los nombres y el orden de las zonas térmicas, la forma de `pwm-fan`, `CmaTotal`, `NvMapMemUsed` y el servicio `nvzramconfig`;
   - con `j2 tegrastats`: si hace falta `sudo`, si sale línea por línea por un tubo y el formato exacto de la línea en 4.6.1;
   - el costo real del contexto de CUDA y de las bibliotecas (contra los 600–800 MiB de NVIDIA), y si cabe un segundo engine para la estación 7;
   - lo que tarda el `dd` de 2 GB, los MB escritos a la microSD y los FPS con el archivo de swap;
   - que `temp_control=0` + `target_pwm=0` pare el ventilador del JetBot, cuánto consume (`FAN_MW`) y si está fuera de `POM_5V_IN`;
   - los FPS de 5 W (la muestra los escala con la GPU: 18.8), si MAXN sin ventilador llega al freno, y el texto de `dmesg` del refresh de la DRAM;
   - los umbrales `[supuesto]` de `caso.env`;
   - que las muestras de `mundo/muestras/` tengan la forma de las capturas reales. Si no la tienen, se corrige `hacer_muestras.py`.

## Fase B5: lo que quedó (2026-12-13)

**Publicado**: el commit efd4bb9 (la estación, con sus WIP 937bcc5 y 7e093f2) está en `main`. El BUILD es c92a966b8bea, con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-13:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js` (c92a966b8bea);
- <https://dojo.trueml.app/borde/contenedor/> es idéntica a `dist/borde/contenedor/index.html` y tiene 19 cajas de «Salida pendiente»;
- la portada dice «IA en el borde» con «5 de 8 listas»;
- el zip <https://dojo.trueml.app/kits/borde-contenedor.zip> (220,414 bytes) es idéntico al de `dist/`. Recién descomprimido, pasa `python3 verificar.py mundo scripts` (2/2, sin venv ni Docker).

Antes del push se revisó que ninguna otra rama tuviera commits de `apps/taller-ai` sin merge: no había ninguna. Entró a `main` sin merge (fast-forward desde 1bcc5a5).

**Lo que se construyó** (`apps/taller-ai`):
- **Kit** `kits/borde-contenedor/`. En la Mac, el pipeline de la persona solo usa la biblioteca estándar; los scripts de `mac/` usan Docker Desktop.
  - **`imagen/`**: `Dockerfile`, `.dockerignore`, `arranque.py` (Python 3.6) y `camara/` (copias byte por byte de `camara.py`, `gst.py`, `captura.py` y el `caso.env` de B3, `motor.py` de B2 y `preprocess.py` de A4; sus sha256 en `caso.env`).
    - El `Dockerfile` usa `ARG BASE=nvcr.io/nvidia/l4t-base:r32.7.1@sha256:a374d81695f172fcda9da8db23f60d8bc35948762f71f3ee69564b4f6be5ef1c` y `FROM ${BASE}`: el tag es para leer, el digest manda.
    - Las capas van de la que menos cambia a la que más: apt `python3-numpy python3-pip` (numpy 1.13.3, el de la Jetson) → `pip==21.3.1 Pillow==8.4.0` → `COPY modelo/` (el ONNX y su contrato, ≈ 94 MB) → `COPY camara/` → `arranque.py`, `caso.env`, `contrato.json` y `HUELLA`.
    - Además: `VOLUME /motores`, `STOPSIGNAL SIGINT`, `HEALTHCHECK --interval=30s --timeout=5s --start-period=15m --retries=3` (sin `--start-interval`, que pide Engine 25+), `ENTRYPOINT python3 /opt/dojo/arranque.py` y labels OCI con la base, su digest, la huella y el sha256 del ONNX.
    - **Sin CUDA, cuDNN, TensorRT ni bibliotecas de Tegra** (las monta el runtime de NVIDIA desde la Jetson), **sin engine** y sin tocar `NVIDIA_VISIBLE_DEVICES` (la base trae `=all`, y sin esa variable el runtime no monta nada).
  - **`arranque.py`**:
    - **Revisa la GPU antes de todo**: `/dev/nvhost-ctrl-gpu` y `/dev/nvmap`, `libcudart.so.10.2` por ctypes, `import tensorrt` con versión `8.2` por prefijo (JP 4.6.1 trae 8.2.1.8; 4.6.3+ trae 8.2.1.9) y `NVIDIA_VISIBLE_DEVICES`. Si algo falta: `### alto` con el arreglo, código 3.
    - **Construye el engine al primer arranque, en el volumen**: la llave es el sha256 de (ONNX, TensorRT, compute capability, tarjeta, precisión, workspace, entrada). Usa la API de Python de TensorRT 8.2 (`build_serialized_network` + `max_workspace_size`) y escribe de forma atómica: temporal, `fsync` y `rename`. Con la llave igual, lo reusa.
    - Guarda de memoria (`RESERVA_CONSTRUIR_MIB`) y `alto 6` si el límite del contenedor no alcanza para construir.
    - Luego corre `camara.py --lector tubo` (no hay `.csv` de OpenCV, así que el cv2 con GStreamer de JetPack no llega al contenedor) y deja `/tmp/banda.lista` para el `HEALTHCHECK`.
  - **`mac/`** (bash 3.2):
    - `contexto.sh` (→ `~/dojo-b5/contexto/` con el modelo de `~/dojo-a4/modelo/`).
    - `construir.sh` (`docker buildx build --platform linux/arm64 --provenance=false --sbom=false --load -t dojo/banda:<huella>`; `--sin-cache`, `--plataforma`).
    - `inspeccionar.sh` (→ `entrada/imagen.json`).
    - `respaldar-base.sh` (→ `~/dojo-b5/respaldo/l4t-base-r32.7.1-arm64.tar.gz` + `.sha256`).
    - `registro.sh subir|ver|parar` (`registry:3` en el puerto 5005: `registry:2` está congelada desde 2025 y el 5000 de la Mac es de AirPlay).
    - `mandar.sh` (`docker save --platform linux/arm64 | gzip -1 | ssh jetson-dojo 'gunzip | docker load'`).
    - `viejo.sh` (la prueba del Docker de la Jetson en un `docker:20.10.21-dind`).
    - `llevar.sh` y `traer.sh`.
  - **`jetson/`** (Python 3.6 y bash; viaja a `~/dojo/contenedor/`):
    - `preparar.sh` (solo revisa).
    - `daemon_json.py` (`--ver/--agregar/--quitar/--deshacer`): fusiona `insecure-registries` con lo que ya hay, valida con `json.load` antes de escribir, deja respaldo y no escribe si el cambio quitaría `runtimes`.
    - `jalar.sh`.
    - `correr.sh`: el `docker run` completo, con `--runtime nvidia`, `-v dojo-motores:/motores`, `-v /tmp/argus_socket:/tmp/argus_socket --ipc=host --cap-add SYS_PTRACE`, `--network host`, `--memory`, `-e DOJO_TARJETA` y `-v /etc/nv_tegra_release:ro`.
    - `arranques.sh` (primer arranque con el volumen vacío, segundo, y uno sin `--runtime nvidia`).
    - `sobrecosto.sh` + `muestrear.py` (los mismos 60 s de cámara fuera y dentro, con el pico del cgroup, `NvMapMemUsed` y `MemAvailable`).
  - **Lo demás**:
    - `caso.env`: cada número con su fuente o `[supuesto]`.
    - `mundo/csv-jetpack461/`: el `l4t.csv` real (del .deb de 32.7.4, y lo dice); `tensorrt.csv` y `cuda.csv` reconstruidos de fuentes; `cudnn.csv` y `visionworks.csv` sin fuente, marcados así.
    - `mundo/daemon-json-jetpack461.json`.
    - 21 muestras: 12 REALES de la Mac (con la ruta cambiada a `~/dojo-b5` y el host a `tu-mac`) y 9 de la Jetson, marcadas «MUESTRA del kit». También 4 variantes para las fallas.
    - `verificar.py` con 8 checks: mundo, scripts, imagen, mac, capturas, arranques, contenedor y listo.
    - `romper.py` con 7 fallas: `engine-en-imagen`, `sin-digest`, `cuda-en-imagen`, `sin-volumen`, `daemon-json`, `amd64` y `memoria-corta`. Ninguna toca `pipeline/`.
    - README, CLAUDE.md, BITACORA.md y `taller/`.
- **Pipeline de la persona** (`pipeline/`; la solución está en `kits/borde-contenedor-solucion/pipeline/`):
  - `imagen.py` → `imagen.md`: arm64, la base por digest, sin engine ni bibliotecas de CUDA propias, las capas y lo que viaja.
  - `arranques.py` → `arranques.md`: el primer arranque contra el segundo, la llave y el sin-runtime.
  - `contenedor.py` → `contenedor.md` y `decision.json` (esquema `borde/contenedor v1`, lo que reciben las estaciones 6 y 7). Calcula el sobrecosto de FPS y memoria contra la pipeline sin contenedor y el límite de memoria. La decisión guarda los flags de `docker run` (con `DOJO_TARJETA`: sin ella la llave cambia y reconstruye).
- **Solución** `kits/borde-contenedor-solucion/`:
  - `hacer_muestras.py` y `hacer_esqueleto.py`;
  - `falsa/`: la Jetson de mentira, con un `libcudart` y un `tensorrt` falsos. Solo prueba que el engine nace en el volumen y se reusa; no viene en el zip;
  - `reales/`: las capturas REALES de la Mac;
  - `probar.sh`, `probar-fallas.sh`, `probar-jetson.sh`, `contenido.py` y `corridas/LEEME.md`.
- **Página** `/borde/contenedor/`:
  - 17 conceptos: imagen y contenedor, capas, Dockerfile, arquitectura, buildx, digest, registro, save/load, runtime OCI, los `.csv` de JetPack 4 contra JetPack 5+, `--runtime nvidia` y `NVIDIA_VISIBLE_DEVICES`, volumen, llave, escritura atómica, cgroup, HEALTHCHECK y la copia de la base;
  - 5 precálculos: peso, viaje, orden de capas, arranque y límite;
  - el Guiado del 0 al 9: mundo, receta, construir, qué va dentro, viaje, Docker viejo, a la Jetson, arranques, sobrecosto y límite, listo;
  - 8 objetivos, 7 fallas y el repaso.
  - 19 cajas de «Salida pendiente»: las de la hoja de abajo. Las 11 salidas REALES de la Mac llevan fecha y equipo. El Docker 20.10 lleva `donde: "contenedor"` y dice que corrió en la Mac. La Jetson falsa dice «no es medición».
- `content/teoria-ramas.json` → `borde.contenedor`: Sensei `e07-empaquetado`, más `e08-cicd` y `sistema-operativo`; requisitos `programa-proceso`, `red` y `memoria`. `sync.mjs` también tocó otras apps: se revirtió, y solo quedó `taller-ai/content/sensei.json`.

**Medido de verdad en la Mac** (2026-12-13; M4 arm64, macOS 26.7.3, Docker Desktop 29.2.0, buildx v0.31.1). El detalle está en la carpeta de la sesión, `b5-notas.md`:
- **`l4t-base:r32.7.1`**:
  - digest `sha256:a374d816…ef1c` (el mismo que da NGC), con un manifiesto de una sola plataforma, arm64;
  - bajó en 32 s y pesa 245.5 MB comprimida;
  - trae Python 3.6.9 y GStreamer 1.14.5 (solo los de software); no trae numpy;
  - `/usr/local/cuda-10.2/targets/aarch64-linux/lib` está vacío y no existe `/usr/lib/aarch64-linux-gnu/tegra`, aunque `ld.so.conf.d` ya lo lista. Son los huecos donde monta el host.
- **Construir para arm64**: 26.7 s desde cero (apt 10.1 s y pip 13.6 s bajan de internet), 0.4 s con caché y 1.4 s una actualización de solo código. buildx no emula en Apple Silicon: la base y la Mac son arm64. `--platform linux/amd64` **no falla**: avisa `InvalidBaseImagePlatform`, etiqueta la imagen como amd64, y por dentro sigue siendo aarch64.
- **La imagen**: 854 MB en 39 capas (24 de la base, 700.7 MB). Las propias: apt 33.8 MB, pip 25.7 MB, modelo 94.1 MB, cámara 78 KB y código 57 KB. `docker save | gzip -1` da 348.6 MB en 5 s.
- **Sin GPU**: `### alto`, código 3. `--runtime nvidia` en la Mac: «unknown or invalid runtime name: nvidia», código 125.
- **Registro**: el primer push manda 22 capas (351 MB). Una actualización de código manda **1 capa**, y 21 «Layer already exists». Con el orden de capas al revés (código antes que el modelo), cada cambio de código vuelve a mandar el modelo (87.4 MB comprimidos).
- **El Docker de la Jetson, probado en la Mac** (`docker:20.10.21-dind`, con el `daemon.json` de fábrica de nvidia-docker2):
  - carga el tar de un Docker 29 a 36 MB/s, con el mismo config ID;
  - la imagen corre y se detiene en el alto 3; con `--runtime nvidia`: «"nvidia-container-runtime": executable file not found», código 127;
  - el pull sin `insecure-registries` falla con «HTTP response to HTTPS client»;
  - `daemon_json.py` fusiona y conserva `runtimes.nvidia`; con `pkill -HUP dockerd`, un contenedor que corría sigue vivo.
- **La copia propia de la base**: 243 MB (gz) en 3.75 s. `docker load` no trae RepoDigests, así que el build por digest intenta jalar de nvcr.io y sin red falla (REAL); por tag (`--build-arg BASE=nvcr.io/nvidia/l4t-base:r32.7.1`) construye en 14.9 s.
- **La Jetson falsa** (no es medición): el primer arranque construye en el volumen y el segundo reusa (0.06 s).
- **No se probó** (falta la Jetson):
  - el runtime de NVIDIA montando de verdad y TensorRT construyendo dentro (su tiempo y su memoria);
  - `libcudart` por ctypes dentro, la cámara CSI dentro y `/proc/device-tree` dentro (por eso `DOJO_TARJETA`);
  - el cgroup v1 de la Nano, y si nvmap cuenta contra `--memory` (deducción: no; el kernel no le cobra esas páginas al cgroup);
  - el sobrecosto real, `docker load` en la microSD, la versión real de Docker y `HEALTHCHECK` en 20.10.
  - Las cifras de la página son de las MUESTRAS:
    - el primer arranque construye en ≈ 442 s; el segundo arranca en ≈ 4.7 s;
    - el sobrecosto es 0.6 % (18.80 → 18.69 FPS);
    - el límite de memoria es 1,152 MB. El pico del primer arranque (1,243 MB) lo pasa, así que `arranque.py` da `alto 6` y pide `correr.sh --solo-engine` sin límite.

**Revisión de hechos** (2026-12-13; el detalle está en la carpeta de la sesión, `b5-hechos.md`):
- **Los `.csv` de JetPack 4.6.1**: son cinco (`l4t`, `cuda`, `cudnn`, `tensorrt` y `visionworks`), con líneas `lib|sym|dir|dev, /ruta`. No hay uno de OpenCV.
  - `l4t.csv` (en 32.7.4) monta los plugins de GStreamer de NVIDIA (`libgstnvarguscamerasrc.so`, `libgstnvvidconv.so`, `libgstnvvideo4linux2.so`) y los `dev` (`/dev/nvhost-ctrl-gpu`, `/dev/nvmap`).
  - `tensorrt.csv` monta `/usr/lib/python3.6/dist-packages/tensorrt` y `/usr/src/tensorrt` (donde vive `trtexec`). Eso se vio en JP 4.6 (foro); para 8.2.1 lo confirma un tercero.
  - Si falta en el host una ruta de un `.csv`, el contenedor no arranca: «mount error: stat failed» (foro).
- **El runtime solo monta si el contenedor tiene `NVIDIA_VISIBLE_DEVICES`** (código del hook, toolkit 1.7.0).
- **Versiones de JP 4.6.1** (índice apt r32.7): nvidia-docker2 2.8.0-1, nvidia-container-toolkit 1.7.0-1, nvidia-container-runtime 3.7.0-1 y libnvidia-container0 0.10.0+jetpack. TensorRT 8.2.1.8.
- **`daemon.json` de fábrica**: solo `runtimes.nvidia` (`"path": "nvidia-container-runtime"`, `"runtimeArgs": []`), sin `default-runtime`. `nvidia-ctk` no existe en el toolkit 1.7.0.
- **Docker de la Jetson**: `docker.io` de Ubuntu 18.04, 20.10.7 en 2022 y 20.10.21 la última de bionic. El usuario no está en el grupo `docker` de fábrica.
- **`l4t-base`**:
  - r32.7.1 es la última tag R32 y se baja sin cuenta;
  - el texto oficial: «Starting with the r34.1 release… the l4t-base will not bring CUDA, CuDNN and TensorRT from the host»;
  - existe `l4t-tensorrt:r8.2.1-runtime`, que pesa 1.70 GB, con CUDA, cuDNN y TensorRT dentro;
  - la cámara CSI en un contenedor va con `-v /tmp/argus_socket:/tmp/argus_socket`; el ejemplo de la wiki de NVIDIA suma `--ipc=host --cap-add SYS_PTRACE`.
- **TensorRT 8.2.1 en Python** (código de la etiqueta 8.2.1): `build_serialized_network`, `max_workspace_size` (aún no obsoleta), `OnnxParser`, `EXPLICIT_BATCH`, `BuilderFlag.FP16` y `deserialize_cuda_engine`. `set_memory_pool_limit` llega en 8.4.
- **`docker save` de hoy contra `docker load` de 20.10**: desde Engine 25 el tar es OCI, pero sigue llevando `manifest.json`, que es lo que lee el 20.10. `docker save --platform` existe desde Docker 28. La provenance de buildx viene por omisión desde la 0.10.
- **Sin fuente**:
  - que la plataforma nativa no use emulación (la documentación de Docker no lo dice; la prueba es la medición de arriba);
  - que nvmap no cuente contra `--memory` (es deducción del código del kernel de L4T 32.7);
  - que sobrescribir `daemon.json` borre el runtime `nvidia`: el síntoma «Unknown runtime specified nvidia» está documentado, la causa es deducción.

**Decisiones sin el dueño** (regla 9; el detalle está en `b5-notas.md`):
- **Lo que va en la imagen**: el código y el ONNX, que sirven en cualquier Jetson. El engine no: nace en el volumen `dojo-motores`.
- **El engine se construye con la API de Python dentro del contenedor**, no con `trtexec`, que queda de respaldo porque también llega del host.
- **Lector `tubo` dentro del contenedor**: no hay `.csv` de OpenCV.
- **`--restart unless-stopped` se deja a la estación 6**: `correr.sh` es un corredor de pruebas, no el servicio de la banda. `decision.json` lleva los flags para las estaciones 6 y 7.
- **El registro es local** (`registry:3` en la Mac, puerto 5005), porque la bodega no tiene internet. Docker Hub y NGC solo se mencionan.
- **La recarga de dockerd es con `sudo pkill -SIGHUP dockerd`** (lo que hace la wiki de NVIDIA), sin reiniciar el servicio: los contenedores siguen vivos.
- **El límite de memoria** es el pico del contenedor + `MARGEN_MB`, sin pasar de lo libre de la estación 4 más lo que ya usa la pipeline. El primer arranque se hace sin límite (`--solo-engine`).
- **Umbrales `[supuesto]`** de `caso.env`: `IMAGEN_MAX_MB=1400`, `WORKSPACE_MIB=1024`, `RESERVA_CONSTRUIR_MIB=1300`, `ARRANQUE_REUSO_MAX_S=30`, `SOBRECOSTO_FPS_MAX_PCT=5`, `MEMORIA_PRUEBA_MB=1536`, `MARGEN_MB=300` y `RED_MB_S=10`.
- En la Jetson todo vive en `~/dojo/contenedor/` y en el volumen `dojo-motores`; en la Mac, en `~/dojo-b5/` (el kit en `~/dojo-b5/borde-contenedor/`, más `contexto/` y `respaldo/`). El contenedor se llama `banda` y la imagen `dojo/banda:<huella>`.

### Hoja de corrida para el dueño (estación 5, ≈ 45 min: ≈ 15 son los arranques)

Pide:
- **las estaciones 1 a 4 hechas**: `ssh jetson-dojo` entra; sin escritorio; la fuente de barril con J48; el engine de la estación 2 y `~/dojo/camara/` de la estación 3 en la Jetson; `~/dojo-b4/decision.json` en la Mac;
- **la estación 4 de «Tu GPU en casa»** con su modelo en `~/dojo-a4/modelo/` (es el ONNX que va dentro de la imagen);
- **Docker Desktop prendido en la Mac**;
- **la cámara en CAM0** apuntando a un cartón de leche, y la Jetson sin nada más corriendo.

Cada salida se pega tal cual en `kits/borde-contenedor-solucion/corridas/jetson.log`, bajo su encabezado `### …`. Todo `entrada/` de la Mac y `~/dojo/contenedor/capturas/` de la Jetson se copian a `corridas/capturas/`. Donde dice `<ip_mac>` va la IP que imprime `registro.sh`, y donde dice `<huella>`, la etiqueta que imprime `construir.sh` (también está en `entrada/registro.txt`, sección `### jetson`).

**Si algo se corta a la mitad**:
```bash
ssh jetson-dojo 'docker rm -f banda; docker ps -a'
```
Si `daemon.json` quedó mal:
```bash
ssh -t jetson-dojo 'sudo python3 ~/dojo/contenedor/daemon_json.py --deshacer && sudo pkill -SIGHUP dockerd'
```

**0. Preparar** · **Mac** · ≈ 1 min. No se pega nada.
```bash
cd ~/Documents/ML_from_scratch && git pull
mkdir -p ~/dojo-b5 && cp -R apps/taller-ai/kits/borde-contenedor ~/dojo-b5/borde-contenedor
mkdir -p ~/dojo-b5/borde-contenedor/pipeline && cp apps/taller-ai/kits/borde-contenedor-solucion/pipeline/*.py ~/dojo-b5/borde-contenedor/pipeline/
cd ~/dojo-b5/borde-contenedor
ls ~/dojo-b4/decision.json ~/dojo-a4/modelo/model.onnx && docker version --format '{{.Server.Version}}'
```

1. **`### m1 estacion4`** · **Mac** · segundos.
   ```bash
   cp ~/dojo-b4/decision.json entrada/estacion4/ && python3 verificar.py mundo scripts
   ```
2. **`### m2 contexto`** y **`### m2 construir`** · **Mac** · ≈ 10 s y 1–3 min (la primera vez baja `l4t-base`, ≈ 245 MB).
   ```bash
   bash mac/contexto.sh
   bash mac/construir.sh
   ```
   - Anota la `<huella>` que imprime. Si el `docker` se queda colgado sin imprimir nada, es el *credential helper* de Docker Desktop: abre Docker Desktop y vuelve a intentar.
3. **`### m3 inspeccionar`** · **Mac** · ≈ 30 s.
   ```bash
   bash mac/inspeccionar.sh
   ```
   - Lo que deberías ver (medido en la Mac de la sesión): arm64, la base por digest, ≈ 854 MB, y el `### alto` de la GPU con código 3.
4. **`### m4 respaldar`** · **Mac** · ≈ 10 s. Es tu copia propia de la base (riesgo 6): guárdala fuera de la Mac también.
   ```bash
   bash mac/respaldar-base.sh
   ```
5. **`### m4 registro`** · **Mac** · 10–30 s (la primera vez baja `registry:3`). Anota la `ip_mac` que imprime.
   ```bash
   bash mac/registro.sh subir
   ```
6. **`### m5 viejo`** · **Mac** · 1–5 min. Es la prueba del Docker 20.10 en la Mac (baja `docker:20.10.21-dind`).
   ```bash
   bash mac/viejo.sh --base ~/dojo-b5/respaldo/l4t-base-r32.7.1-arm64.tar.gz
   ```
7. **`### m6 llevar`** · **Mac**, con la Jetson prendida · segundos.
   ```bash
   bash mac/llevar.sh
   ```
8. **`### j1 preparar`** · **Jetson** · ≈ 5 s.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/contenedor/preparar.sh'
   ```
   - Si dice que `dojo` no está en el grupo `docker`, corre `ssh -t jetson-dojo 'sudo usermod -aG docker dojo'`, vuelve a entrar y repite. Pégalo también.
9. **`### j1 docker`** · **Jetson** · segundos. Resuelve la versión de Docker, los `.csv` reales y el `daemon.json` de fábrica.
   ```bash
   ssh jetson-dojo 'docker version; docker info 2>/dev/null | grep -iE "runtimes|default runtime|cgroup|storage driver|insecure"; ls -la /etc/nvidia-container-runtime/host-files-for-container.d/; wc -l /etc/nvidia-container-runtime/host-files-for-container.d/*.csv; cat /etc/nvidia-container-runtime/host-files-for-container.d/{cuda,cudnn,tensorrt,visionworks}.csv; cat /etc/docker/daemon.json; dpkg -l | grep -E "nvidia-container|nvidia-docker|docker.io" | cut -c1-90'
   ```
   - Copia además los 5 `.csv` reales a `corridas/capturas/csv/`: `scp 'jetson-dojo:/etc/nvidia-container-runtime/host-files-for-container.d/*.csv' <repo>/apps/taller-ai/kits/borde-contenedor-solucion/corridas/capturas/csv/`.
10. **`### m7 mandar`** · **Mac** · minutos (≈ 350 MB por la red y `docker load` en la microSD).
    ```bash
    bash mac/mandar.sh
    ```
11. **`### j2 daemon-json`** · **Jetson** · segundos. Pide la contraseña de `dojo`.
    ```bash
    ssh -t jetson-dojo 'sudo python3 ~/dojo/contenedor/daemon_json.py --agregar <ip_mac>:5005 && sudo pkill -SIGHUP dockerd && sleep 2 && docker info 2>/dev/null | grep -A3 -iE "runtimes|insecure"'
    ```
    - Debe seguir apareciendo `nvidia` en `Runtimes`, ahora con tu registro en `Insecure Registries`.
12. **`### j2 jalar`** · **Jetson** · 1–3 min. Las capas que ya trajo `mandar` salen como «Already exists».
    ```bash
    ssh jetson-dojo 'bash ~/dojo/contenedor/jalar.sh <ip_mac>:5005/dojo/banda:<huella>'
    ```
13. **`### j3 nvidia`** · **Jetson** · ≈ 5 s. Es lo que el runtime monta de verdad.
    ```bash
    ssh jetson-dojo 'docker run --rm --runtime nvidia --entrypoint sh dojo/banda:<huella> -c "env | grep NVIDIA; ls /dev/nvhost-ctrl-gpu /dev/nvmap; ls /usr/lib/aarch64-linux-gnu/libnvinfer.so.8* /usr/local/cuda-10.2/lib64/libcudart.so*; python3 -c \"import tensorrt; print(tensorrt.__version__)\"; cat /proc/device-tree/model; echo; ls /sys/firmware"'
    ```
    - Lo que deberías ver (no medido): `NVIDIA_VISIBLE_DEVICES=all`, los dos `/dev`, `libnvinfer.so.8.2.1` y `libcudart.so.10.2` (que dentro de la imagen no existen) y `8.2.1.8`. Si `/proc/device-tree/model` no se lee, se confirma por qué `correr.sh` pasa `DOJO_TARJETA`.
14. **`### j3 arranques`** · **Jetson** · 10–15 min (el primer arranque construye el engine).
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/contenedor/arranques.sh'
    ```
    - A la mitad, en otra terminal de la Mac, pega también la salida de `ssh jetson-dojo 'docker ps; docker stats --no-stream banda'` (la columna STATUS dice si el `HEALTHCHECK` va `starting` o `healthy`).
    - Lo que deberías ver (muestra): el primer arranque construye en minutos (B2 estimó 4–8) y el segundo reusa en segundos. El tercero, sin `--runtime nvidia`, sale con el alto 3.
15. **`### j4 sobrecosto`** · **Jetson** · ≈ 3 min. Son los mismos 60 s de cámara, fuera y dentro del contenedor.
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/contenedor/sobrecosto.sh'
    ```
16. **`### j4 cgroup`** · **Jetson** · segundos.
    ```bash
    ssh jetson-dojo 'docker volume ls; docker system df; ls /sys/fs/cgroup/memory/docker | head -3; grep -i nvmap /proc/meminfo; ls ~/dojo/contenedor/capturas'
    ```
17. **`### m8 traer`** y **`### m8 verificar`** · **Mac** · segundos.
    ```bash
    bash mac/traer.sh
    python3 pipeline/imagen.py && python3 pipeline/arranques.py && python3 pipeline/contenedor.py
    python3 verificar.py
    ```
    - Debe dar 8/8, y `listo` debe decir «tu Jetson», con la imagen y su digest, el primer arranque contra el reuso, el sobrecosto y el límite de memoria.
18. **Manda a la sesión**: `jetson.log`, todo `entrada/` y `capturas/`, los 5 `.csv`, `imagen.md`, `arranques.md`, `contenedor.md` y `decision.json`. La imagen y el volumen `dojo-motores` se quedan en la Jetson: la estación 6 arranca desde ahí. Guarda `~/dojo-b5/respaldo/` en un disco aparte.

**Después de la corrida** (la sesión que la reciba):
1. Pegar `jetson.log` y las capturas en `kits/borde-contenedor-solucion/corridas/` y seguir `corridas/LEEME.md`: `probar.sh`, `probar-fallas.sh`, `probar-jetson.sh` (con `DOCKER_CONFIG` sin `credsStore` si Docker se cuelga), `python3 contenido.py <dir> <dir-pj>` y `node tools/build.mjs && node tools/check.mjs`.
2. Revisar lo que la corrida confirma (la tabla de `[por verificar]` está en `b5-notas.md`, `mundo/muestras/LEEME.md` y `mundo/csv-jetpack461/LEEME.md`):
   - con `j1 docker`: la versión real de Docker (20.10.7 o 20.10.21) en `caso.env` (`DOCKER_VIEJO`) y los 5 `.csv` reales, que reemplazan los reconstruidos de `mundo/csv-jetpack461/` (y si hay algún `.csv` de OpenCV);
   - con `j3 nvidia`: que el runtime monte TensorRT y la GPU en esta imagen, `tensorrt.__version__` dentro y si `/proc/device-tree` se esconde;
   - con `j3 arranques`: el tiempo real de construir el engine dentro (contra la estación 2), `RESERVA_CONSTRUIR_MIB`, `ARRANQUE_REUSO_MAX_S`, el `HEALTHCHECK` en el Docker 20.10 y la cámara con el lector `tubo` dentro;
   - con `j4 sobrecosto` y `j4 cgroup`: el sobrecosto real (`SOBRECOSTO_FPS_MAX_PCT`), los picos del cgroup v1 y si nvmap cuenta contra `--memory`;
   - con `m7 mandar` y `j2 jalar`: `RED_MB_S` y los tiempos de llevar la imagen;
   - que las muestras de `mundo/muestras/` tengan la forma de las capturas reales. Si no la tienen, se corrige `hacer_muestras.py` y el pipeline (`arranques.leer()`, `contenedor.sobrecosto()`), no la captura.

## Fase B6: lo que quedó (2026-12-13)

**Publicado**: los commits cfec68c (WIP), 4113833 (kit y solución) y 65d4d23 (la página) están en `main`, sin merge (fast-forward desde 673a820). El BUILD es bad5af706579, con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-13:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js` (bad5af706579; llegó ≈ 2 min después del push);
- <https://dojo.trueml.app/borde/offline/> es idéntica a `dist/borde/offline/index.html` y tiene 18 cajas de «Salida pendiente»;
- la portada dice «IA en el borde» con «6 de 8 listas»;
- el zip <https://dojo.trueml.app/kits/borde-offline.zip> (254,657 bytes) es idéntico al de `dist/`, no lleva `secretos/`, `recibido/` ni `*.db`, y recién descomprimido pasa `python3 verificar.py mundo scripts` (2/2, sin venv ni Docker).

Antes del push se revisó que ninguna otra rama tuviera commits de `apps/taller-ai` sin merge: de las 235 ramas, solo esta.

**Cómo se hizo**: un coordinador y tres agentes, como en la B5. El diseño, la revisión de hechos, las notas del kit y las de la página están en la carpeta de la sesión: `b6-diseno.md`, `b6-hechos.md`, `b6-notas.md` y `b6-pagina.md`, más los logs `b6-probar.log`, `b6-probar-fallas.log` y `b6-probar-py36.log`.

**Lo que se construyó** (`apps/taller-ai`):
- **Kit** `kits/borde-offline/`. En la Mac, el pipeline de la persona solo usa la biblioteca estándar; los scripts de `mac/` usan Docker Desktop.
  - **`imagen/`**: el `Dockerfile` hace `ARG BASE_B5` + `FROM ${BASE_B5}` (la imagen `dojo/banda:<huella>` de la estación 5) y suma **una sola capa**, `COPY offline/ /opt/dojo/offline/`. Además: `VOLUME /datos`, un `HEALTHCHECK` con `servicio.py sano`, `ENTRYPOINT servicio.py` y `CMD banda`. La imagen se llama `dojo/banda-offline:<huella>`. En `imagen/offline/` (Python 3.6, solo la biblioteca estándar):
    - `evento.py`: los campos del evento, `hacer_id` y `validar`. Lo comparten la Jetson y el receptor. Un evento lleva id, banda, arranque, `seq`, hora con zona, `hora_mono`, producto, orden, veredicto, top1, confianza, `p_min`, cuadros, modelo, engine y la foto (o `null`).
    - `buffer.py`: SQLite con `journal_mode=WAL`, `synchronous=FULL`, `busy_timeout` y `max_page_count` en cada `abrir()` (no se guarda en el archivo). La tabla tiene `n INTEGER PRIMARY KEY` e `id UNIQUE`, sin `AUTOINCREMENT`. `guardar(evento, seq, foto)` escribe **primero la foto, de forma atómica** (temporal, `fsync`, `rename` y `fsync` del directorio), y **después la fila**, en una transacción por evento.
      - Con el disco lleno sigue este orden: fotos enviadas → el archivo de reserva de 1 MB (`/datos/reserva`) → eventos enviados en lotes de 200, con `wal_checkpoint(PASSIVE)` entre lotes → `TRUNCATE`. Después reintenta una vez sin la foto; si tampoco cabe, el evento se cuenta como perdido y queda como hueco en `seq`.
      - Atrapa `database or disk is full`, `disk I/O error` y `ENOSPC`. Mide lo libre con `statvfs().f_bavail`.
    - `banda.py`: lee de la cámara, del video o de la fuente `sintetica`, que reproduce las filas `### cuadros` de una captura de la estación 3. Hay una copia byte por byte en `sintetica/correr-video-vic.txt`. Escribe un evento por producto con `seq` propio por arranque, asignado antes de guardar. Guarda 1 de cada `FOTO_CADA` fotos dudosas, con tope por hora y en disco. Sus avisos tienen tope (una vez por motivo y por minuto).
    - `enviador.py`: manda lotes por `POST /eventos` con `Authorization: Bearer` y marca enviado **solo lo que el receptor confirmó** (aceptados + duplicados). Después manda las fotos con `PUT /fotos/<id>.jpg` y `X-Sha256`. Atrapa `HTTPError` primero y luego `URLError`, `socket.timeout`, `OSError` y `HTTPException`. Reintenta con espera exponencial y *jitter*. Con 413 parte el lote a la mitad; con 401 o 403 se detiene con `### alto`. Deja su estado en `/datos/enviador.json`.
    - `servicio.py` (`banda | enviador | sano | info | revisar | linea | resumen`). Con `banda`, espera `/tmp/argus_socket` como socket (`S_ISSOCK`) hasta `ARGUS_ESPERA_S=60` y si no aparece sale con **8**. Luego corre `arranque.py --solo-engine` de la B5 (sale con su código si falla), deja `/run/banda.lista` y se vuelve `banda.py`. Cada «no está listo» es una salida distinta de 0, porque Docker no reintenta un contenedor que ni siquiera arrancó.
  - **`mac/`** (bash 3.2):
    - `token.sh` (`secrets.token_urlsafe(32)` → `~/dojo-b6/secretos/token`, permisos 600; con `--llevar`, a la Jetson);
    - `receptor.py` (Python 3.6+, `ThreadingMixIn`) y `receptor.sh arrancar|parar|estado`. El receptor escucha solo en la IP privada de la Mac, en el puerto 8765, y se niega a `0.0.0.0` sin `--todas-las-interfaces`. Las redes permitidas son RFC 1918, escritas a mano. Compara el token con `hmac.compare_digest` sobre bytes. Responde 401, 403, 413 y 400. Guarda con `INSERT OR IGNORE` en `~/dojo-b6/recibido/recibido.db` y las fotos con escritura atómica y sha256. Atiende `GET /salud` y `GET /resumen`;
    - `contexto.sh` (con mtimes que salen del contenido), `construir.sh`, `subir.sh` (al registro de la B5), `resumen.sh`, `llevar.sh` y `traer.sh`;
    - **`probar-py36.sh` + `pruebas_py36.py`**: la prueba de la tarea. El buffer y el enviador corren en `dojo-camara-py36:jp46` (Python 3.6.9 y SQLite 3.22.0, como `l4t-base:r32.7.1`); el receptor corre en `python:3.6-slim`.
  - **`jetson/`** (bash y Python 3.6; viaja a `~/dojo/offline/`):
    - `preparar.sh` (solo revisa);
    - `jalar.sh`;
    - `servicio.sh instalar|quitar|estado|logs`. Arranca `banda` y `enviador` con `--restart unless-stopped`, `-v dojo-datos:/datos`, `-v /tmp:/tmp` en lugar del socket suelto de la B5, el token con `--mount type=bind,…,readonly` y `--log-opt max-size=10m --log-opt max-file=3`. También revisa que `docker.service` esté habilitado;
    - `estado.sh`;
    - `sin-red.sh`: apaga la red con `nmcli` y la vuelve a prender sola. Mide el atraso, cuánto tarda en vaciarse y los sectores escritos al disco;
    - `despues-del-corte.sh [--antes]`: mide los segundos desde el arranque con el reloj monotónico (`/proc/uptime` − `etimes`), la integridad, los huecos, los `.tmp` sueltos, el socket de Argus, `failed to start container` en el journal y el reloj;
    - `disco-lleno.sh`: crea una imagen ext4 de 64 MB (`mkfs.ext4 -m 0`, `mount -o loop` en `/mnt/dojo-lleno`) y **nunca llena la microSD del sistema**;
    - `comun.sh`.
  - **Lo demás**:
    - `caso.env`: cada número con su fuente o `[supuesto]`;
    - `mundo/`, con `muestras/{laboratorio,variantes}`: 9 capturas REALES de la Mac, 7 MUESTRAS de la Jetson y 3 variantes;
    - `verificar.py` con 10 checks: mundo, scripts, receptor, py36, mac, capturas, entrega, cortes, disco y listo;
    - `romper.py` con 7 fallas: `id-al-enviar`, `sin-fsync`, `token-en-env`, `is-private`, `sin-restart`, `sincrono-off` y `disco-sin-guarda`. Ninguna toca `pipeline/`;
    - README, CLAUDE.md, BITACORA.md y `taller/`.
- **Pipeline de la persona** (`pipeline/`; la solución está en `kits/borde-offline-solucion/pipeline/`):
  - `offline.cuentas()` (paso 3): bytes por evento y por día, eventos contra video, fotos por día, días que aguanta el buffer y escrituras;
  - `entrega.entrega()` (paso 4): generados contra recibidos, duplicados ignorados, huecos por `(arranque, seq)`, atraso máximo y segundos en vaciar;
  - `cortes.cortes()` (paso 5): el arranque solo, la integridad y los perdidos contra `PERDIDOS_LUZ_MAX=1`. No usa `RestartCount`;
  - `disco.disco()` (paso 6): qué se descartó y en qué orden, y que la banda no se cayó;
  - `offline.py` → `decision.json`, esquema `borde/offline v1`, para las estaciones 7 y 8. Lleva la imagen y la base de la B5, los contenedores, los volúmenes, el `docker_run` de `banda` y `enviador`, el receptor, el token (Mac, Jetson y contenedor), lo recibido (la base y `~/dojo-b6/recibido/fotos/`), el evento, la entrega, los topes, las cuentas y las huellas.
- **Solución** `kits/borde-offline-solucion/`: `hacer_muestras.py`, `hacer_esqueleto.py`, `reales/` (las capturas REALES crudas), `probar.sh`, `probar-fallas.sh`, `probar-jetson.sh` (= `mac/probar-py36.sh --salida reales/`, ≈ 10 min), `contenido.py` (`python3 contenido.py <carpeta con los tres logs b6-*.log>`; los logs no van al repo, como en la B5) y `corridas/LEEME.md`.
- **Página** `/borde/offline/`:
  - 18 conceptos: evento contra flujo, *store-and-forward*, SQLite y transacción, WAL y `synchronous`, `fsync` y caché de páginas, escritura atómica, idempotencia, *at-least-once* + id, *ack*, *backoff* con *jitter*, *backlog*, `--restart`, disco lleno, token, RFC 1918, reloj sin NTP…;
  - 6 precálculos: bytes, escrituras, lotes, fotos, buffer y vaciar;
  - el Guiado del 0 al 8, 10 objetivos (uno por check), 7 fallas y el repaso.
  - 18 cajas de «Salida pendiente»: las 18 filas de la hoja de abajo.
  - Cada salida dice de dónde sale: REAL en la Mac, REAL en un contenedor de la Mac con Python 3.6.9 y SQLite 3.22.0 (y dice que no es la Jetson), o MUESTRA de la Jetson.
  - El riesgo de HTTP en claro va escrito. HMAC, TLS, `fake-hwclock`, una microSD industrial o un UPS, y un drop-in de `docker.service` van en «lo que cambia».
- `content/teoria-ramas.json` → `borde.offline`: Sensei `fallas-red`, más `colas` y `bases-de-datos`; requisitos `http`, `red` y `sistema-operativo`. `sync.mjs` también tocó otras apps: se revirtió, y solo quedó `taller-ai/content/sensei.json`.

**Medido de verdad en la Mac** (2026-12-13; M4, macOS 26, Docker Desktop 29.2.0). Del lado «Jetson», Python 3.6.9 y SQLite 3.22.0; el receptor en `python:3.6-slim` (3.6.15). `pruebas_py36.py` pasó 21/21.
- **UPSERT en SQLite 3.22**: `near "ON": syntax error`. Por eso el receptor usa `INSERT OR IGNORE`.
- **La imagen**: `dojo/banda-offline:22e4df348ecc` = las 22 capas de `dojo/banda:9948ce17f47b` (la B5) **+ 1 nueva**. Con caché se construye en ≈ 0.4 s.
- **Escrituras** (2,000 commits con `synchronous=FULL` en WAL): un evento de 320 B escribe **18,844 B** (59×), ≈ 1,085 MB/día a 57,600 eventos. Después de `TRUNCATE`, la base queda en 469 B por evento.
- **Arranque**: sin el socket de la cámara, `servicio.py` sale con 8. Con un socket falso, el `arranque.py` de la B5 para con 3 (no hay GPU).
- **Sin red 60 s** (`docker network disconnect`): el atraso llegó a 445 eventos, **se vació en 11.1 s**, con 0 huecos y 0 perdidos.
- **`kill -9` del enviador** entre «la Mac guardó» y «marqué enviado»: Docker lo reinicia (`RestartCount` 0 → 1) y el reenvío sale como «duplicados ignorados». **`kill -9` de `banda.py`**: también se reinicia.
- **`docker kill`**: el contenedor queda `exited 137` y **no vuelve**, porque cuenta como parado a mano. Cinco rondas de `docker kill` a media escritura: `integrity_check ok` las cinco, sin temporales sueltos.
- **Disco lleno** (tmpfs de 16 MB, la banda a toda velocidad): se llenó en 31.8 s y se perdieron 7,600 eventos al llenarse. La banda siguió corriendo, sin un solo *traceback*, y la integridad dio ok.
- **Seguridad**: sin token o con el token equivocado, 401; con un token no ASCII, 401 (no 500); un cuerpo de 2 MB, 413; JSON roto, 400; desde otra red, 403. El token no aparece en `docker inspect`, se monta de solo lectura y no se puede escribir desde el contenedor.
- **No se probó** (falta la Jetson):
  - la cámara y el engine dentro del servicio;
  - un corte de luz de verdad: ext4 en la microSD, el orden de `docker.service` y `nvargus-daemon`, y el reloj;
  - lo que escribe la microSD por evento (en Docker Desktop, `### escrituras` dice `disco sin_dato`);
  - el disco lleno en el ext4 de 64 MB, `nmcli networking off` y `--network host` en la Jetson;
  - el receptor nativo detrás del firewall de macOS (en la Mac corrió en Docker).
  Las cifras de la Jetson que muestra la página son MUESTRAS.

**Revisión de hechos** (2026-12-13; el detalle con fuentes está en `b6-hechos.md`):
- **SQLite**: Ubuntu 18.04 trae la 3.22.0 y UPSERT llegó en la 3.24.0. WAL con `synchronous=FULL` es ACID y aguanta un corte de luz; con `NORMAL` puede perder los últimos commits, pero no se corrompe. WAL funciona entre dos procesos del mismo host; se midió con dos contenedores sobre un volumen con nombre (80,000 filas, integridad ok). Con el disco lleno, **borrar también falla** (`DELETE` y `wal_checkpoint(TRUNCATE)` dan `database or disk is full`): de ahí la reserva de 1 MB. `AUTOINCREMENT` deja huecos falsos y escribe más (≈ 14.0 KB contra 9.9 KB de WAL por evento).
- **Docker 20.10**:
  - la espera entre reintentos empieza en 100 ms, se duplica hasta 1 min, y vuelve a cero después de 10 s arriba;
  - `unless-stopped` vuelve después de reiniciar el equipo; `on-failure` no;
  - un contenedor `unhealthy` no se reinicia sin swarm;
  - `docker kill` cuenta como parado a mano;
  - si un contenedor falla **al crearse** durante el arranque, solo se registra `failed to start container` y no hay reintento;
  - la documentación de Docker recomienda sus políticas de reinicio en lugar de systemd, y no mezclar las dos.
- **La cámara después de un corte**: Ubuntu 18.04 vacía `/tmp` al arrancar. Si `banda` arranca antes que `nvargus-daemon`, `dockerd` crea `/tmp/argus_socket` como directorio (se leyó en su código). Por eso se monta `-v /tmp:/tmp`, como sugiere personal de NVIDIA en su foro, y `servicio.py` espera el socket.
- **El reloj**: el devkit de la Nano no tiene RTC con pila. Sin NTP, después de un corte la hora es la de la última sincronización o 2000-01-01. Por eso cada evento lleva `hora_mono` y `arranque`, y el receptor anota su propia hora de llegada.
- **Python 3.6**:
  - el *timeout* de lectura es `socket.timeout`, que no es un `URLError`;
  - `hmac.compare_digest` truena con un `str` no ASCII;
  - `is_private` cubre más que RFC 1918;
  - no hay `ThreadingHTTPServer` ni `fromisoformat`.
- **Video**: el bitrate por omisión de `nvv4l2h264enc` es 4 Mb/s (43.2 GB/día), ≈ 2,500 veces lo que pesan los eventos. Una foto de 224 × 224 pesa ≈ 5–11 KB.
- **La microSD puede dañarse en un corte aunque el software esté bien**: se cita la fuente en la página. Lo que la protege es una tarjeta industrial con protección contra cortes o un UPS.
- La cita de «al menos una vez + id = una vez efectiva» es de la documentación de Kafka 3.9. El firewall de macOS «suele venir apagado»: eso solo lo dicen fuentes de terceros.

**Decisiones sin el dueño** (regla 9):
- **Dos contenedores de la misma imagen**, `banda` y `enviador`, que comparten el volumen `dojo-datos`. Si el enviador truena o se cae la red, la banda ni se entera.
- **La imagen de la B6 se construye encima de la de la B5**, así que la actualización viaja como una capa por el registro de la Mac.
- **El id nace al guardar**, no al enviar: `<banda>-<arranque8>-<seq>`. El `seq` es un contador propio de `banda.py`, así que un evento perdido es un hueco que el receptor ve.
- **Un commit por evento**, sin lotes: un corte de luz pierde a lo más el evento en curso (`PERDIDOS_LUZ_MAX=1`). Cuesta ≈ 1 GB/día de escrituras, medido en la Mac. Los lotes quedan como «lo que cambia» si sube el ritmo.
- **HTTP en claro con token Bearer**, solo en la red local. La página dice el riesgo: alguien en la misma red puede leer el token y meter fotos falsas al reentrenamiento de la estación 7. La firma HMAC y TLS no se construyen.
- **`--restart unless-stopped`**, no systemd: es lo que recomienda Docker. El drop-in de `docker.service` con `After=nvargus-daemon.service` es contexto.
- **El disco lleno se prueba en un ext4 de 64 MB montado aparte**, nunca en la microSD del sistema.
- **Umbrales `[supuesto]`** de `caso.env`: `UMBRAL_DUDA=0.82`, `FOTO_KB=8`, `ARRANQUE_MAX_S=180`, `VACIAR_MAX_S=120`, `PUERTO_RECEPTOR=8765`, `ARGUS_ESPERA_S=60`, `RESERVA_ARCHIVO_MB=1` y `VIDEO_MBPS=4`. Además, `FOTO_CADA`, `FOTO_MAX_HORA`, `FOTOS_MAX_MB`, `BUFFER_MAX_MB`, `LOTE` y `ESPERA_MAX_S`.
- En la Jetson todo vive en `~/dojo/offline/` y en los volúmenes `dojo-motores` (B5) y `dojo-datos`. En la Mac, en `~/dojo-b6/`: el kit en `~/dojo-b6/borde-offline/`, más `secretos/` y `recibido/`.

**Encontrado y no arreglado** (son de la B5; quedan para su sesión de correr o una aparte):
- `kits/borde-contenedor/mac/contexto.sh` fija el mtime de los archivos del contexto. BuildKit compara mtime y tamaño, así que un archivo que cambia sin cambiar de tamaño (la `HUELLA`) puede quedarse viejo dentro de la imagen. En la B6 se arregló con mtimes que salen del contenido.
- La tabla «En la nube / En el dojo» de la página de la B5 escapa sus dos primeras columnas y muestra `<code>` literal.

### Hoja de corrida para el dueño (estación 6, ≈ 45 min con la Jetson, más ≈ 10 min de la prueba en Docker)

Pide:
- **la estación 5 hecha**: la imagen `dojo/banda:<huella>` en la Mac y en la Jetson; el volumen `dojo-motores` con el engine; el registro de la Mac en el 5005, en `insecure-registries` de la Jetson; y `~/dojo-b5/borde-contenedor/decision.json`;
- **Docker Desktop prendido**, y la Mac y la Jetson en la misma red, por cable;
- **la cámara en CAM0** y la Jetson con la fuente de barril. En el paso 12 se le corta la luz a propósito.

Cada salida se pega tal cual en `kits/borde-offline-solucion/corridas/jetson.log`, bajo su encabezado `### …`. Todo `entrada/` de la Mac y `~/dojo/offline/capturas/` de la Jetson se copian a `corridas/capturas/`. Donde dice `<ip_mac>` va la IP de la Mac; donde dice `<huella>`, la etiqueta que imprime `construir.sh`.

**Si algo se corta a la mitad**:
```bash
ssh jetson-dojo 'bash ~/dojo/offline/servicio.sh quitar; docker ps -a'
```
Si la red de la Jetson se quedó apagada (`sin-red.sh` la vuelve a prender sola), reconecta el cable o, por la consola serie de la estación 1:
```bash
sudo nmcli networking on
```

**0. Preparar** · **Mac** · ≈ 1 min. No se pega nada.
```bash
cd ~/Documents/ML_from_scratch && git pull
mkdir -p ~/dojo-b6 && cp -R apps/taller-ai/kits/borde-offline ~/dojo-b6/borde-offline
mkdir -p ~/dojo-b6/borde-offline/pipeline && cp apps/taller-ai/kits/borde-offline-solucion/pipeline/*.py ~/dojo-b6/borde-offline/pipeline/
cd ~/dojo-b6/borde-offline
ls ~/dojo-b5/borde-contenedor/decision.json && docker images dojo/banda
```

1. **`### m1 estacion5`** · **Mac** · segundos.
   ```bash
   cp ~/dojo-b5/borde-contenedor/decision.json entrada/estacion5/ && python3 verificar.py mundo scripts receptor
   ```
2. **`### m2 construir`** · **Mac** · ≈ 10 s. Anota la `<huella>`.
   ```bash
   bash mac/contexto.sh && bash mac/construir.sh
   ```
   - Lo que deberías ver (medido en la Mac de la sesión): las capas de la B5 y **1 capa nueva**. Si `docker` se queda colgado sin imprimir nada, es el *credential helper* de Docker Desktop: ábrelo y vuelve a intentar.
3. **`### m2 subir`** · **Mac** · segundos. Anota la línea que imprime para `jalar.sh`.
   ```bash
   bash mac/subir.sh
   ```
4. **`### m3 probar-py36`** · **Mac** · ≈ 10 min. Es la prueba del receptor y del buffer con Python 3.6 en Docker. Las capturas quedan en `entrada/`.
   ```bash
   bash mac/probar-py36.sh
   ```
5. **`### m4 token-receptor`** · **Mac** · segundos. El token **no** se imprime. Si macOS pregunta si Python puede recibir conexiones, di que sí.
   ```bash
   bash mac/token.sh && bash mac/receptor.sh arrancar && bash mac/token.sh --llevar && bash mac/llevar.sh
   ```
6. **`### j1 preparar`** · **Jetson** · ≈ 5 s.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/offline/preparar.sh'
   ```
7. **`### j1 jalar`** · **Jetson** · segundos (una capa).
   ```bash
   ssh jetson-dojo 'bash ~/dojo/offline/jalar.sh <ip_mac>:5005/dojo/banda-offline:<huella>'
   ```
8. **`### j2 servicio`** · **Jetson** · ≈ 1 min.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/offline/servicio.sh instalar'
   ```
9. **`### j2 estado`** · **Jetson** · ≈ 1 min.
   ```bash
   ssh jetson-dojo 'sleep 60; bash ~/dojo/offline/estado.sh; ls -la /tmp/argus_socket; docker logs banda 2>&1 | head -30'
   ```
   - Lo que deberías ver (no medido): `banda` y `enviador` `Up … (healthy)`, `/tmp/argus_socket` como socket (`srw…`), y el atraso del buffer en 0 o casi.
10. **`### j3 sin-red`** · **Jetson** · ≈ 7 min (5 sin red). Pega lo del segundo comando.
    ```bash
    ssh jetson-dojo 'sudo -v && bash ~/dojo/offline/sin-red.sh'
    ssh jetson-dojo 'cat ~/dojo/offline/capturas/sin-red.log; tail -5 ~/dojo/offline/capturas/sin-red.txt'
    ```
    - Lo que deberías ver (no medido): el atraso crece mientras no hay red y se vacía en segundos cuando vuelve, con 0 huecos y 0 perdidos. En `### escrituras` sale **lo que escribe la microSD por evento**, la primera medición real.
11. **`### m5 resumen`** · **Mac** · segundos. Da el tamaño real de las fotos (`FOTO_KB`).
    ```bash
    bash mac/resumen.sh; ls -la ~/dojo-b6/recibido/fotos | head; du -sh ~/dojo-b6/recibido/fotos
    ```
12. **`### j4 antes`** · **Jetson** · segundos. Justo después, **desconecta la corriente de la Jetson 10 s** y vuelve a conectarla.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/offline/despues-del-corte.sh --antes'
    ```
13. **`### j4 despues`** · **Jetson** · segundos. Cuando vuelva el SSH (≈ 1–2 min), sin arrancar nada a mano:
    ```bash
    ssh jetson-dojo 'bash ~/dojo/offline/despues-del-corte.sh; date; timedatectl'
    ```
    - Lo que deberías ver (no medido): `banda` y `enviador` arriba solos, `integrity_check ok`, a lo más 1 perdido, sin `.tmp` sueltos, el socket de Argus como socket, y los segundos desde el arranque por debajo de `ARRANQUE_MAX_S` (180). La hora puede estar mal: no hay pila ni NTP.
14. **`### j4 sin-cable`** · **Jetson** · ≈ 5 min · opcional. Es lo mismo, pero con el cable de red quitado durante el arranque: `--antes`, corta la luz, quita el cable, conecta la luz, espera 3 min, pon el cable y corre `despues-del-corte.sh`. Dice cuánto retrasa `NetworkManager-wait-online`.
15. **`### j5 disco-lleno`** · **Jetson** · ≈ 5 min. Pide `sudo` (`mkfs.ext4` y `mount -o loop` de una imagen de 64 MB; la microSD del sistema no se llena).
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/offline/disco-lleno.sh'
    ```
16. **`### j5 limpieza`** · **Jetson** · segundos. Confirma que no quedó nada montado.
    ```bash
    ssh jetson-dojo 'mount | grep dojo-lleno; docker ps -a; df -h /'
    ```
17. **`### m6 traer`** · **Mac** · segundos.
    ```bash
    bash mac/traer.sh
    ```
18. **`### m6 verificar`** · **Mac** · segundos.
    ```bash
    python3 pipeline/entrega.py && python3 pipeline/cortes.py && python3 pipeline/disco.py && python3 pipeline/offline.py && python3 verificar.py
    ```
    - Debe dar 10/10, y `listo` debe decir «tu Jetson», con la entrega sin huecos, el arranque solo después del corte y el disco lleno sin caerse.
19. **Manda a la sesión**: `jetson.log`, todo `entrada/` y `capturas/`, `entrega.md`, `cortes.md`, `disco.md`, `offline.md` y `decision.json`. Los dos contenedores se quedan corriendo en la Jetson, y el receptor en la Mac (`bash mac/receptor.sh parar` lo detiene). La estación 7 parte de las fotos dudosas en `~/dojo-b6/recibido/fotos/`.

**Después de la corrida** (la sesión que la reciba):
1. Pegar `jetson.log` y las capturas en `kits/borde-offline-solucion/corridas/` y seguir `corridas/LEEME.md`: `probar.sh`, `probar-fallas.sh`, `python3 contenido.py <carpeta de logs>` y `node tools/build.mjs && node tools/check.mjs`.
2. Revisar lo que la corrida confirma (la tabla de `[por verificar]` está en `b6-notas.md`):
   - con `j3 sin-red`: las escrituras reales por evento en la microSD (la MUESTRA dice 14,208 B), `VACIAR_MAX_S` y `ESPERA_MAX_S`;
   - con `m5 resumen`: `FOTO_KB`, `UMBRAL_DUDA`, `FOTO_CADA` y `FOTO_MAX_HORA`;
   - con `j4 despues` y `j4 sin-cable`: `ARRANQUE_MAX_S`, `failed to start container` en el journal, el orden de `docker.service` y `nvargus-daemon`, el reloj después del corte y `NetworkManager-wait-online`;
   - con `j1 preparar`: la versión real de Docker 20.10.x y las opciones de montaje de `/`;
   - con `j5 disco-lleno`: que en ext4 se porte como en el tmpfs de la Mac;
   - que las muestras de `mundo/muestras/` tengan la forma de las capturas reales. Si no la tienen, se corrige `hacer_muestras.py` y el pipeline, no la captura.

## Fase B7: lo que quedó (2026-12-13)

**Publicado**: los commits e2f7cc9 y 7b020ae (WIP del kit y la solución), c52020a (la página) y afe4c60 (arreglo de `CLAUDE.md`) están en `main` por fast-forward desde b016c7e. El BUILD es 0bc3af1f0fb1, con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-13:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js` (0bc3af1f0fb1; llegó ≈ 1 min después del push);
- <https://dojo.trueml.app/borde/ota/> es idéntica a `dist/borde/ota/index.html` y tiene 23 cajas de «Salida pendiente», una por fila de la hoja de abajo;
- la portada de la rama dice «7 de 8 estaciones listas»;
- el zip <https://dojo.trueml.app/kits/borde-ota.zip> (289,772 bytes) es idéntico al de `dist/`. No lleva `secretos/`, `campo/`, `*.db`, `*.onnx` ni `*.pt`, y recién descomprimido pasa `python3 -I verificar.py mundo scripts` (2/2, sin venv ni Docker).

Antes del push se revisó que ninguna otra rama (237 refs) tuviera commits de `apps/taller-ai` sin merge a `main`.

**Cómo se hizo**: un coordinador y tres agentes (diseño y hechos, kit y solución, página), como en la B6. En la carpeta de notas de la sesión quedaron:
- el diseño (`b7-diseno.md`), con su sección final de cambios por la revisión de hechos, que manda sobre el resto;
- los hechos (`b7-hechos.md`), las notas del kit (`b7-notas.md`) y las de la página (`b7-pagina.md`);
- los logs `b7-probar.log`, `b7-probar-fallas.log`, `b7-probar-rollback.log`, `b7-probar-py36.log` y `b7-probar-jetson.log`.

**Lo que se construyó** (`apps/taller-ai`):
- **Kit** `kits/borde-ota/` (sin `pipeline/`: `tools/build.mjs` pone ahí el esqueleto al armar el zip).
  - **`imagen/`**: `ARG BASE_B6` + `FROM ${BASE_B6}` (la imagen `dojo/banda-offline:<huella>` de la B6) más **una sola capa**, `COPY ota/ /opt/dojo/ota/`, con `HEALTHCHECK` y `ENTRYPOINT servicio_ota.py`. La imagen es `dojo/banda-ota:<huella>`. Su código está en `imagen/ota/` (Python 3.6, biblioteca estándar más el numpy de la imagen):
    - `ranuras.py`: el orquestador de las **ranuras A/B** en el volumen `dojo-modelos` (`/modelos`). Las subórdenes son `estado`, `adoptar`, `instalar`, `construir [--ventana]`, `verificar`, `sombra iniciar|parar`, `evaluar`, `promover [--forzar]`, `regresar`, `historial` y `reparar`.
      - El puntero es `estado.json`, escrito de forma atómica. La ranura nueva se escribe en `.x.tmp` y entra con dos `rename` (la vieja pasa a `.x.viejo`); `reparar` limpia lo que haya quedado a medias y corre en cada arranque.
      - `instalar` revisa el sha256 de cada archivo y el contrato de 13 clases. Nunca pisa la ranura activa ni la «anterior» mientras hay sombra o vigilancia (código 11).
      - `promover` exige un engine listo (14), una `evaluacion.json` hecha con el sha256 de `criterio.json` (12) y una evaluación que diga promover (13).
    - `servicio_ota.py`: el supervisor que corre la banda de la B6 como proceso hijo.
      - Lleva el contador de arranques durante la vigilancia y abre la **ventana de mantenimiento**: con `fase=construir` sale con 9, Docker lo levanta y construye el engine antes de arrancar la pipeline.
      - Si la banda no llega a sana en `ARRANQUE_MAX_S`, sale con 17.
      - **Regresa solo** a la ranura anterior después de 3 arranques fallidos, o cuando la vigilancia de 400 productos dice que el modelo nuevo es peor (z = 3 o FPS por debajo de la meta).
    - `sombra.py`: el segundo engine **en el mismo proceso** (así no paga los ≈ 900 MiB de un segundo proceso). Corre en 1 de cada `SOMBRA_CADA` cuadros, nunca decide, guarda los ms crudos en `sombra-<version>-ms.csv` y se apaga tras `CAIDAS_APAGAR`.
    - `falso.py`: engines falsos (`DOJO_OTA_FALSO=1`, con los comportamientos `bueno`, `lento`, `cae-al-cargar`, `peor` y `corrupto`) para probar todo en la Mac.
  - **`mac/`**:
    - el ciclo de la imagen: `contexto.sh`, `construir.sh`, `subir.sh`, `llevar.sh` (con `--paquete`, por `tar|ssh` a `.V.llegando` y `rename`; mide bytes y segundos), `traer.sh`;
    - el lazo: `juntar.py` (lee `~/dojo-b6/recibido/recibido.db` en solo lectura y revisa el sha256 de cada foto) y `etiquetar.py` (la etiqueta empieza vacía y la sugerencia es **la orden**, nunca el top-1 del modelo; tiene `--abrir`, `--revisar` y `--desde-verdad`, este último solo para el ensayo);
    - `simular_campo.py` (el ensayo sin Jetson) y `reentrenar-laptop.sh`;
    - las pruebas: `probar-ranuras.sh`, `probar-py36.sh` y `probar-rollback.sh`.
  - **`laptop/reentrenar.py` (+ `.sh`)**: corre en el contenedor PyTorch de la A4 e importa el pipeline de la A4. Parte de los pesos de la A4, mezcla sus 1,710 fotos de entrenamiento (*rehearsal*) con campo-train y usa AdamW con `LR_REENTRENO`. Mide antes y después en la prueba de la A4 y en campo-test, y exporta ONNX opset 13 con paridad. Guarda `pesos.pt` con `meta` de tipos simples, así que carga con `weights_only=True`.
  - **`jetson/`** (viaja a `~/dojo/ota/`): `comun.sh`, `preparar.sh`, `jalar.sh`, `servicio.sh`, `ota.sh`, `construir.sh` (la ventana), `vigilar.sh` y `estado.sh`.
  - **Lo demás**:
    - `entrada/criterio.json`: 11 números escritos **antes** de la sombra, cada uno con su fuente;
    - 17 capturas en `entrada/`: 5 REALES de la Mac, 11 MUESTRAS de la Jetson y 1 MUESTRA de la laptop;
    - `mundo/de-otras/`: copias byte por byte de la B3, la B5 y la B6, con `SHA256SUMS`;
    - `caso.env`, `verificar.py` (10 checks: mundo, scripts, lazo, paquete, ranuras, criterio, rollback, mac, capturas y listo) y `romper.py` (9 fallas);
    - README, CLAUDE.md, BITACORA.md y `taller/`.
- **Pipeline de la persona** (solución en `kits/borde-ota-solucion/pipeline/`):
  - `lazo.py` (paso 1): separa por `sha256(semilla|id)` (30 % a campo-test) y cuenta por clase;
  - `paquete.py` (paso 3): el gate (la prueba de la A4 cae ≤ 0.5 pt, campo-test mejora ≥ 2 pt, con su EE), el manifiesto con el sha256 de cada archivo y `verificacion/` (32 recortes uint8 más los logits de ORT);
  - `criterio.py` (paso 6, Python 3.6, va dentro de la imagen): `evaluar_sombra` y `evaluar_vigilancia`;
  - `ota.py` (paso 9): `ventana` e `historial` → `decision.json`, esquema `borde/ota v1`, para la estación 8.
- **Solución** `kits/borde-ota-solucion/`: `hacer_esqueleto.py`, `hacer_muestras.py`, `probar.sh` (pide `DOJO_A4` y `DOJO_A4_PY`), `probar-fallas.sh`, `probar-jetson.sh` (la hoja de la Jetson en contenedores falsos), `reales/`, `contenido.py` (`python3 contenido.py "<notas>/b7-probar"`; los logs no van al repo) y `corridas/LEEME.md`.
- **Página** `/borde/ota/`:
  - 18 conceptos, cada uno con su término en inglés: OTA, ranuras A/B, `rename` atómico, contador de arranques y *commit*, la ventana de mantenimiento, *shadow mode* y *champion/challenger*, criterio escrito antes, no inferioridad y error estándar, *bake time*, *rollback* automático, sesgo de confirmación al etiquetar, fuga de datos, olvido catastrófico y *rehearsal*, *fine-tuning*…;
  - 8 precálculos, cada uno dentro de su paso;
  - el Guiado del 0 al 9, 10 objetivos, 9 fallas y 8 sustituciones.
  - Cada salida dice de dónde sale: REAL de la Mac, REAL en un contenedor de la Mac (que no es la Jetson ni TensorRT: el rollback usa engines falsos) o MUESTRA.
- `content/teoria-ramas.json` → `borde.ota`: Sensei `e10-rollout`, más `e04-gate`, `e12-monitoreo` y `e01-datos`; requisitos `ruido`, `tiempo-hash` y `aprendio`. `sync.mjs` también tocó otras apps: se revirtió, y solo quedó `taller-ai/content/sensei.json`.

**Medido de verdad en la Mac** (2026-12-13; M4, macOS 26, Docker Desktop 29.2.0):
- **Imagen**: `dojo/banda-ota:1ee99bb49f6e` sobre `dojo/banda-offline:22e4df348ecc` agrega **1 capa** (24 contra 23; 351,175,122 B contra 351,140,837).
- **`probar-ranuras`**: 11 reglas sin fallas, con Python 3.14 en la Mac y otra vez dentro de la imagen con Python 3.6.9.
- **`probar-py36`**: corre con Python 3.6.9 + numpy 1.13.3 en la imagen y con 3.6.15 en `python:3.6-slim`. No usa nada que 3.6 no tenga.
- **`probar-rollback`** (Docker, la imagen real, engines falsos, banda sintética): 5 escenarios, 0 fallas, 281.6 s.
  - (a) Un candidato bueno pasa por la ventana, la sombra y la promoción, y la vigilancia lo confirma.
  - (b) Un candidato que se cae en la banda: la sombra lo rechaza. Promovido a la fuerza, no llega a sano 3 veces y **regresa solo** a `a`.
  - (c) Un candidato peor en dudosos: la sombra lo rechaza, `promover` sin evaluar sale con 13, y forzado, la vigilancia lo regresa.
  - (d) Un engine corrupto: la ranura queda `fallida` y nadie lo usa.
  - (e) `docker kill` a media ventana: `unless-stopped` **no** la levanta. Con `docker start` a mano, termina de construir. Con `docker kill` a media copia, el estado queda intacto y `reparar` borra `.b.tmp-1`.
- **Lazo y reentreno corto en MPS** (el `.venv` de la A4, subconjunto 8, 1 época):
  - campo simulado de 175 fotos, en el que la A4 acierta 49.7 %; quedan 115 en campo-train y 60 en campo-test;
  - campo-test pasa de 0.550 a **0.683**, pero con 60 fotos el EE es de ± 6 pt;
  - la prueba de la A4 se queda en 0.875;
  - el ONNX es **reproducible**: dos corridas dieron el mismo sha256 (`c600309dae43…`).
- **Paquete** `m2-c600309dae43`: pasa el gate (+13.3 ± 6.0 pt) y pesa 98.9 MB (`verificacion/` 4.8 MB). `np.load` y `revisar_paquete` funcionan dentro de la imagen.
- **`verificar.py`**: 10/10 con la solución. Con el esqueleto fallan solo `lazo`, `paquete`, `criterio` y `listo`, cada uno en su paso. `probar.sh` termina con rc 0.
- **`probar-fallas.sh`**: cada una de las 9 fallas rompe su check y el arreglo vuelve a 10/10.
- **Limpieza**: shellcheck limpio en los 22 `.sh`, LF en todo, y no quedan contenedores ni volúmenes `dojo-prueba-*`.

**No se probó** (no hay Jetson ni laptop en la sesión): la GPU, TensorRT construyendo el engine nuevo, dos engines en el mismo proceso, la memoria y los FPS reales, el reentreno con CUDA y FP16 con datos completos, la red Mac→Jetson y Mac→laptop, `docker update --memory` en caliente con Docker 20.10, y `juntar.py` contra un `recibido.db` real (se probó con una base de mismo esquema: copió 4, rechazó 1 con sha256 malo y no repitió). Las cifras de la Jetson y la laptop que muestra la página son MUESTRAS; las de la sombra (−1.4 ± 0.9 pt, acuerdo 0.986) son ilustrativas, porque los engines falsos dan salidas idénticas.

**Revisión de hechos** (2026-12-13; detalle con fuentes en `b7-hechos.md`):
- **Engines**: un engine no se puede llevar de una tarjeta a otra, así que se construye en la Jetson.
  - Un segundo engine en el mismo proceso cuesta sus pesos más las activaciones. Con la API de TensorRT 8.2.1, `device_memory_size` y `create_execution_context_without_device_memory` permiten compartirlas.
  - Construir con la banda corriendo no cabe en la guarda de la B2 (2,324 MiB contra ≈ 2,106–2,215 libres): de ahí la ventana dentro del contenedor.
- **Docker**:
  - `unless-stopped` reinicia con cualquier código de salida, incluido 0;
  - `docker kill` cuenta como parado a mano;
  - el `HEALTHCHECK` no reinicia nada, por eso el supervisor tiene su propio `ARRANQUE_MAX_S`;
  - la espera entre reintentos va de 100 ms, duplicándose, hasta 1 min;
  - `docker update --memory` funciona en caliente (en la Mac, de 1152m a 1408m).
- **A/B**: es el patrón de U-Boot bootcount, Mender, RAUC y Android `markBootSuccessful`.
- **Estadística**: con 8 % contra 5 % de dudosos hacen falta ≈ 1,059 pares. Con 300 pares el EE es de 1.6 pt, y una regla «cociente ≤ 1.0» rechaza a un modelo igual ≈ 47 % de las veces. Por eso hay 1,000 pares, un margen de no inferioridad de 1 pt con EE pareado, y acuerdo ≥ 0.97 medido solo en los ok firmes.
- **PyTorch 2.15**: `weights_only=True` es el valor por omisión desde la 2.6; el exportador clásico (`dynamo=False`) con opset 13 sigue disponible.
- **Sin fuente** (se dice así en la página): que no haya MPS en la Nano, cuánto ocupa `device_memory_size` con este modelo, la velocidad de `scp` y de sha256 en la Nano, cuántas escrituras aguanta la microSD, y si los engines cuentan contra `--memory`.

**Decisiones sin el dueño** (regla 9):
- **Las ranuras son del modelo, no del sistema.** El supervisor viene en la imagen y el paquete solo trae el modelo: lo que cuenta los arranques no se actualiza junto con lo que cuenta. Actualizar el código es actualizar la imagen (estación 5).
- **La ventana de mantenimiento la abre el contenedor** (`fase=construir`): `construir.sh` primero intenta en caliente y deja el código 6 en la captura, para que se vea por qué. Con la banda parada se pierden ≈ 321 productos sin revisar (MUESTRA de 481.2 s).
- **El tope de memoria** sube a 3072 MB en la ventana y a 1408 MB en la sombra con `docker update`, y vuelve a 1152 después. `[supuesto]`; si los engines cuentan contra el cgroup está `[por verificar]`.
- **El criterio**: `pares_min` 1000, `margen_no_peor` 1 pt, `acuerdo_ok_min` 0.97, `p99_max_vs_campeon` 1.5 (con ≥ 500 cuadros), `caidas_max` 0, `intentos_max` 3 y vigilancia de 400 productos con z = 3 o FPS < 15. Son `[supuesto]`: el acuerdo, el margen, los intentos y la z.
- **Etiquetado y lazo**: la etiqueta empieza vacía y la sugerencia es la orden; se puede descartar. `CAMPO_TEST_PCT=30` y `ETIQUETADAS_MIN_CLASE=5` son `[supuesto]`. La separación es por hash del id, no por bloque de tiempo (eso va en «lo que cambia»).
- **Reentreno**: parte de los pesos de la A4, 2 épocas con LR 1e-4, sin estado del optimizador (la A4 no lo guarda), con *rehearsal* de las 1,710. Son `[supuesto]`.
- **Gate**: la prueba cae ≤ 0.5 pt (la tolerancia FP16 de la B2) y campo-test mejora ≥ 2 pt (`[supuesto]`).
- **Paquete**: ≈ 99 MB, con sha256 por archivo y **sin firma**, porque Python 3.6 de biblioteca estándar no trae Ed25519. La firma (Ed25519, TUF, cosign) va en «lo que cambia».
- **`adoptar`**: el modelo de la imagen entra a la ranura `a` como `m1-<sha12>` y reusa el engine de `dojo-motores` si la llave es la misma.
- **El regreso que se enseña es el automático.** `ota.sh regresar` existe, pero no está en la hoja. Si la sombra rechaza, el camino es `ota.sh sombra parar` y volver al lazo con más etiquetas.
- En la Mac todo vive en `~/dojo-b7/` (kit, `campo/`, `reentreno/`, `paquete/`); en la Jetson, en `~/dojo/ota/` y los volúmenes `dojo-motores`, `dojo-datos` y `dojo-modelos`.

**Encontrado y no arreglado**:
- `entrada/servicio.txt` (MUESTRA) salió de contenedores de la Mac: muestra el enviador reiniciándose, `runtime=runc` y los logs vacíos. La página lo advierte. Se reemplaza con la captura real de `j3`, o se regenera con `hacer_muestras.py`.
- En la MUESTRA de la sombra, los `desde` dicen 2026-12-13 y los encabezados 2026-12-14.
- Las imágenes de prueba `dojo/banda-ota:*` siguen en la Mac de la sesión (`docker image rm` las quita).

### Hoja de corrida para el dueño (estación 7, ≈ 2 h 30 min con la Jetson y la laptop: ≈ 40 min son etiquetar a mano y ≈ 35 min, esperar la sombra y la vigilancia)

Pide:
- **la estación 6 hecha**: `banda` y `enviador` corriendo en la Jetson con `dojo/banda-offline:<huella>`; el receptor en la Mac con `~/dojo-b6/recibido/` lleno de eventos y fotos dudosas (mientras más, mejor; ≈ 400 es un buen lazo); el registro `registry:3` en el 5005; y `~/dojo-b6/borde-offline/decision.json`;
- **la estación 4 de «Tu GPU en casa» hecha**: en la laptop, `~/dojo/entrenar/` con el dataset, la imagen PyTorch y `corridas/laptop-fp16/pesos.pt`; en la Mac, `~/dojo-a4/` con su `.venv` y `modelo/`;
- `ssh jetson-dojo` y `ssh laptop-dojo` sin contraseña, Docker Desktop prendido y todo en la misma red, por cable;
- **ningún** tiempo de esta hoja se midió en la Jetson ni en la laptop: son estimaciones del kit.

Cada salida se pega tal cual en `kits/borde-ota-solucion/corridas/jetson.log`, bajo su encabezado `### …`. Todo `entrada/` de la Mac y `~/dojo/ota/capturas/` de la Jetson se copian a `corridas/capturas/`. Donde dice `<ip_mac>` va la IP de la Mac; `<huella>` es la etiqueta que imprime `construir.sh`; `<version>` es la `m2-<sha12>` que imprime `paquete.py`.

**Si algo se corta a la mitad**: el modelo activo no cambia hasta `promover`. Para ver dónde quedó:
```bash
ssh jetson-dojo 'bash ~/dojo/ota/estado.sh; docker ps -a'
```
Si la banda quedó parada después de un `docker kill` o de un corte, `unless-stopped` no la levanta: `ssh jetson-dojo 'docker start banda'`. Al arrancar, `reparar` limpia las copias a medias.

**0. Preparar** · **Mac** · ≈ 1 min. No se pega nada.
```bash
cd ~/Documents/ML_from_scratch && git pull
mkdir -p ~/dojo-b7 && cp -R apps/taller-ai/kits/borde-ota ~/dojo-b7/borde-ota
mkdir -p ~/dojo-b7/borde-ota/pipeline && cp apps/taller-ai/kits/borde-ota-solucion/pipeline/*.py ~/dojo-b7/borde-ota/pipeline/
cd ~/dojo-b7/borde-ota
ls ~/dojo-b6/borde-offline/decision.json ~/dojo-b6/recibido/recibido.db ~/dojo-a4/modelo/model.onnx && docker images dojo/banda-offline
```

1. **`### m1 estacion6`** · **Mac** · segundos.
   ```bash
   cp ~/dojo-b6/borde-offline/decision.json entrada/estacion6/ && python3 verificar.py mundo scripts
   ```
2. **`### m2 construir`** · **Mac** · ≈ 30 s. Anota la `<huella>`.
   ```bash
   bash mac/contexto.sh && bash mac/construir.sh
   ```
   - Lo que deberías ver (medido en la Mac de la sesión): las capas de la B6 y **1 capa nueva**.
3. **`### m3 subir`** · **Mac** · segundos. Anota la línea que imprime para `jalar.sh`.
   ```bash
   bash mac/subir.sh
   ```
4. **`### m4 pruebas`** · **Mac** · ≈ 7 min.
   ```bash
   bash mac/probar-ranuras.sh && bash mac/probar-py36.sh && bash mac/probar-rollback.sh
   ```
   - Lo que deberías ver (medido en la Mac de la sesión): las 11 reglas, Python 3.6 OK y los 5 escenarios del rollback, todos con `fallas 0`.
5. **`### m5 llevar`** · **Mac** · segundos. Copia los scripts a `~/dojo/ota/` de la Jetson.
   ```bash
   bash mac/llevar.sh
   ```
6. **`### j1 preparar`** · **Jetson** · ≈ 10 s.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/ota/preparar.sh'
   ```
   - Lo que deberías ver (MUESTRA): la imagen de la B6, los volúmenes, la banda arriba y MemAvailable con la banda (la B4 dio ≈ 2,106 MiB en su muestra).
7. **`### j2 jalar`** · **Jetson** · segundos (una capa).
   ```bash
   ssh jetson-dojo 'bash ~/dojo/ota/jalar.sh <ip_mac>:5005/dojo/banda-ota:<huella>'
   ```
8. **`### j3 servicio`** · **Jetson** · ≈ 1 min. Reinstala `banda` y `enviador` con la imagen nueva y el volumen `dojo-modelos`.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/ota/servicio.sh instalar'
   ```
   - Lo que deberías ver (no medido): `banda` y `enviador` `(healthy)`. La MUESTRA de este paso salió de la Mac y no se parece en el enviador ni en los logs: manda la tuya.
9. **`### j4 adoptar`** · **Jetson** · segundos.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/ota/ota.sh adoptar'
   ```
   - Lo que deberías ver (MUESTRA): la ranura `a` lista con `m1-<sha12>` y el engine de la B5 reusado (la misma llave, sin construir).
10. **`### m6 juntar`** · **Mac** · segundos.
    ```bash
    python3 mac/juntar.py
    ```
    - Lo que deberías ver: `~/dojo-b7/campo/eventos.csv` y las fotos copiadas, cada una con su sha256 revisado.
11. **`### m7 etiquetar`** · **Mac** · ≈ 40 min a mano (estimación para ≈ 400 fotos). Abre las fotos de 20 en 20 y llena la columna `etiqueta` del CSV que dice el script; repite hasta que `--revisar` diga 0 vacías. Pega solo la salida de `--revisar`.
    ```bash
    python3 mac/etiquetar.py && python3 mac/etiquetar.py --abrir 20
    python3 mac/etiquetar.py --revisar
    ```
    - La sugerencia es la orden, no lo que dijo el modelo. Si la foto no sirve, márcala para descartar. Anota cuántas veces corregiste la orden.
12. **`### m8 lazo`** · **Mac** · segundos.
    ```bash
    python3 pipeline/lazo.py && cat ~/dojo-b7/campo/lazo.md
    ```
    - Lo que deberías ver: ≈ 30 % de las fotos en campo-test y al menos 5 etiquetadas por clase.
13. **`### l1 reentreno`** · **Mac → laptop** · ≈ 1 min de copias + ≈ 2–5 min en la GPU (estimación).
    ```bash
    bash mac/reentrenar-laptop.sh && cat entrada/reentreno.txt
    ```
    - Lo que deberías ver (MUESTRA de la laptop; el ensayo REAL fue en MPS): `cuda fp16`, campo-test antes y después, la prueba de la A4 sin caer más de 0.5 pt, y la paridad del ONNX OK.
14. **`### m9 paquete`** · **Mac** · ≈ 30 s. Anota la `<version>`.
    ```bash
    ~/dojo-a4/.venv/bin/python pipeline/paquete.py --reentreno ~/dojo-b7/reentreno
    ```
    - Si **no pasa el gate**, no sigas: vuelve al paso 11 con más fotos (con 60 fotos de campo-test el EE es de ± 6 pt; para ± 2 pt hacen falta ≈ 525).
15. **`### m10 llevar-paquete`** · **Mac** · 1–10 s por cable (lo mide). Pega también `entrada/llevar-<version>.txt`.
    ```bash
    bash mac/llevar.sh --paquete ~/dojo-b7/paquete/<version> && cat entrada/llevar-<version>.txt
    ```
16. **`### j5 instalar`** · **Jetson** · ≈ 10–20 s.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/ota/ota.sh instalar <version>'
    ```
    - Lo que deberías ver (MUESTRA): la ranura `b` copiada y la activa sigue siendo `a`.
17. **`### j6 construir`** · **Jetson** · ≈ 8 min con la banda parada (la MUESTRA de la B5 da 446.53 s de construir).
    ```bash
    ssh jetson-dojo 'bash ~/dojo/ota/construir.sh b'
    ```
    - Lo que deberías ver (MUESTRA): primero el intento en caliente sale con **código 6** (no hay memoria con la banda corriendo); luego la ventana, `resultado lista`, `s_construir`, `s_parada` y `verificacion True`. Si el intento en caliente **sí** construye, anótalo: entonces la ventana sobra.
18. **`### j7 sombra`** · **Jetson** · ≈ 26 min de espera. Mira los pares con `estado.sh` cada tanto; pega el primer comando y el último `estado.sh`.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/ota/ota.sh sombra iniciar b'
    ssh jetson-dojo 'bash ~/dojo/ota/estado.sh'
    ```
    - Lo que deberías ver (no medido): el tope del contenedor en 1408 MB, la banda sin caer de 15 FPS, y los pares subiendo hasta 1,000.
19. **`### j8 evaluar`** · **Jetson** · segundos.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/ota/ota.sh evaluar'
    ```
    - Dice `promover`, `esperar` (faltan pares) o `rechazar`, con sus razones. Si rechaza: `ssh jetson-dojo 'bash ~/dojo/ota/ota.sh sombra parar'`, salta al paso 22 y anota por qué.
20. **`### j9 promover`** · **Jetson** · segundos. Solo si `evaluar` dijo promover.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/ota/ota.sh promover'
    ```
21. **`### j10 vigilar`** · **Jetson** · ≈ 10–11 min.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/ota/vigilar.sh'
    ```
    - Lo que deberías ver (no medido): `confirmar` después de ≥ 400 productos, o el regreso solo a `a` con su razón.
22. **`### j11 historial`** · **Jetson** · segundos.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/ota/ota.sh historial'
    ```
23. **`### m11 traer`** · **Mac** · segundos.
    ```bash
    bash mac/traer.sh && python3 pipeline/ota.py && python3 verificar.py
    ```
    - Debe dar 10/10, y `decision.json` no debe decir `"muestra"`.
24. **Manda a la sesión**: `jetson.log`, todo `entrada/` y `capturas/`, `~/dojo-b7/campo/lazo.md`, `~/dojo-b7/reentreno/reentreno.json`, `ota.md` y `decision.json`, más cuántas etiquetas corregiste. La banda se queda corriendo con el modelo que haya ganado.

**Opcional, no está en la hoja**: ver el regreso automático de verdad promoviendo con `ota.sh promover --forzar` una ranura que la sombra rechazó. Deja la banda ≈ 3 arranques sin el modelo nuevo antes de regresar.

**Después de la corrida** (la sesión que la reciba):
1. Pegar `jetson.log` y las capturas en `kits/borde-ota-solucion/corridas/` y seguir `corridas/LEEME.md`: `probar.sh`, `probar-fallas.sh`, `python3 contenido.py <carpeta de logs>` y `node tools/build.mjs && node tools/check.mjs`.
2. Revisar lo que la corrida confirma (la lista de `[por verificar]` completa está en `b7-notas.md` §7):
   - con `j1` y `j7`: MemAvailable con la banda y con dos engines, y si la banda aguanta 15 FPS con la sombra (se estimaron ≈ 16 FPS de promedio);
   - con `j6`: si construir en caliente falla de verdad (la guarda de 2,324 MiB es `[supuesto]` de la B2), los segundos de la ventana y si `docker update --memory` en caliente funciona con Docker 20.10;
   - con `j6` y `j7`: si los engines cuentan contra `--memory` (nvmap);
   - con `m10` y `j5`: los MB/s reales por cable y cuánto tarda el sha256 de 99 MB en la Nano;
   - con `l1`: el tiempo del reentreno en la laptop, y si campo-test mejora ≥ 2 pt sin que la prueba caiga más de 0.5;
   - con `m7`: cuántas etiquetas corrigió la persona contra la orden;
   - las escrituras a la microSD durante una OTA (`/sys/block/mmcblk0/stat`) y los segundos hasta el regreso automático;
   - que las muestras de `mundo/muestras/` tengan la forma de las capturas reales. Si no la tienen, se corrige `hacer_muestras.py` y el pipeline, no la captura.

**Para la estación 8 (`vigila`)**: parte de `decision.json` (`borde/ota v1`): la ranura activa, la versión, el historial de promociones y regresos, y el criterio con su sha256. La sombra deja `sombra-<version>.csv` (los pares), `sombra-<version>-ms.csv` (los ms crudos) y `evaluacion.json` en `/datos/ota/` (volumen `dojo-datos`); el puntero `estado.json` y las ranuras viven en `/modelos` (volumen `dojo-modelos`). La vigilancia lee las cuentas en vivo de `/dev/shm/dojo-banda.json` (B6) y deja su veredicto en `estado.json`. Las métricas de campo llegan por el buffer de la B6.

## Fase B8: lo que quedó (2026-12-13)

**Publicado**: los commits 73b5d94, fcf3558, 5138462 y 6d9d0ab (WIP del kit y la solución) y 8ed10cb (la página) están en `main` por fast-forward desde 7814a20. El BUILD es d3ec8b87d367, con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-13:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js` (d3ec8b87d367; llegó ≈ 2 min después del push);
- <https://dojo.trueml.app/borde/vigila/> es idéntica a `dist/borde/vigila/index.html` y tiene 16 cajas de «Salida pendiente», una por fila de la hoja de abajo;
- la portada de la rama dice «8 de 8 estaciones listas» y ya no dice «próximamente»;
- el zip <https://dojo.trueml.app/kits/borde-vigila.zip> (470,253 bytes) es idéntico al de `dist/`. No lleva `secretos/`, `*.db`, `*.onnx` ni `*.pt`, y recién descomprimido pasa `python3 -I verificar.py mundo scripts` (2/2, sin venv ni Docker).

Antes del push se revisó que ninguna otra rama (238 refs) tuviera commits de `apps/taller-ai` sin merge a `main`.

**Con esta estación la rama «IA en el borde» queda construida completa (8 de 8)**: todo lo de la Jetson sigue en «Salida pendiente» hasta las corridas con el dueño. Sigue la revisión final de la rama B.

**Cómo se hizo**: un coordinador y tres agentes (hechos, kit y solución, página), como en la B6 y la B7. En la carpeta de notas de la sesión quedaron el diseño (`b8-diseno.md`), los hechos (`b8-hechos.md`, con 15 «Cambios al diseño» que mandan sobre el diseño, y `b8-emisor-rw.py`, el emisor de *remote write* a mano que se probó primero), las notas del kit (`b8-notas.md`), las de la página (`b8-pagina.md`) y los logs `b8-probar.log`, `b8-probar-fallas.log`, `b8-probar-py36.log`, `b8-probar-vigila.log` y `b8-promtool.log`.

**Lo que se construyó** (`apps/taller-ai`):
- **Kit** `kits/borde-vigila/` (sin `pipeline/`: `tools/build.mjs` pone ahí el esqueleto al armar el zip).
  - **`imagen/`**: `ARG BASE_B7` + `FROM ${BASE_B7}` (la imagen `dojo/banda-ota:<huella>` de la B7) más **una sola capa**, `COPY vigila/ /opt/dojo/vigila/`. La imagen es `dojo/banda-vigila:<huella>`. Su código está en `imagen/vigila/` (Python 3.6, biblioteca estándar más el numpy de la imagen):
    - `vigia.py`: el **muestreador**, un proceso aparte dentro del contenedor `banda`. Cada `MUESTRA_S` (10 s) lee las zonas térmicas de `/sys`, `/proc/meminfo` (con `NvMapMemUsed`), la carga y el tope de la GPU, los núcleos en línea (el modo de energía se deduce de sysfs), las cuentas de `/dev/shm` de la banda y del supervisor de la B7, la ranura activa de `/modelos/estado.json`, el atraso del buffer y el disco libre. Cada `VENTANA_S` (60 s) guarda **un registro** con mín/media/máx. Con `DOJO_VIGIA_RAIZ` lee un `/sys` y un `/proc` falsos (los de la Mac).
    - `gancho.py`: envuelve el `motor.Motor` que haya (el de la B5 o el `MotorDoble` de la sombra de la B7) sin tocar `banda.py`. En 1 de cada `IMAGEN_CADA` (5) cuadros mide **lo que ve el modelo** (el tensor de entrada, des-normalizado): brillo y nitidez, en histogramas fijos de 16 bins que viven en `/dev/shm` (ni una escritura a la microSD). Si medir truena, cuenta el error y la banda sigue.
    - `medidas.py`: gris BT.601, brillo y nitidez = `log10(1 + var(laplaciano))`, con numpy puro. Las mismas funciones miden en la Jetson y en la referencia de la Mac.
    - `metricas.py`: el registro (`metricas v1`, `validar`, id `<banda>-<arranque8>-m<seq>`) y la tabla `metricas` **en la misma base de la B6** (`buffer.db`), con el mismo `max_page_count` que la B6 más su propio tope (`METRICAS_MAX_MB`), sin cambiar `user_version`. Con el disco lleno se sacrifican las métricas, nunca un evento: primero las enviadas, luego 1 de cada 2 de las viejas (*downsampling*).
    - `enviador_vigila.py`: `class EnviadorVigila(enviador.Enviador)`. Cada vuelta manda primero lo de la B6 (eventos y fotos) y **después** `POST /metricas`, con el mismo token, *backoff* y *ack*.
    - `servicio_vigila.py` (el ENTRYPOINT), `vigia_banda.py` (el hijo que corre el supervisor de la B7 en lugar de `sombra.py`) y `falso_imagen.py` (tensores falsos con escena `normal`, `oscura`, `borrosa` o `brillante`, para la Mac).
  - **`mac/`**:
    - `receptor_vigila.py` + `receptor.sh`: el receptor de la B6 más `POST /metricas`, en el mismo puerto (8765), la misma base y el mismo token. Reemplaza al de la B6 (se niega a arrancar si el de la B6 corre).
    - `puente.py`: lee lo recibido y lo empuja a Prometheus por **remote write 1.0 hecho a mano** (protobuf y snappy de solo literales, sin instalar nada) con la **hora de origen** de cada muestra, reconstruida por `boot_id`. Ordena cada serie por tiempo, aparta lo que ya no cabe en la ventana OOO y lo que viene del futuro, y parte el lote a la mitad ante un 400. Evalúa el drift en cada múltiplo de `DRIFT_PASO_S` de hora de origen. Expone `/metrics` con `dojo_ultimo_contacto_timestamp_seconds`: Prometheus le hace *pull* **en la Mac**.
    - `vigilancia.sh` + `vigilancia/`: el stack `dojo-vigila` en 127.0.0.1:9982–9984. Prometheus v3.16.0 con `--web.enable-remote-write-receiver`, `out_of_order_time_window: 7d` y retención de 15 d en `prometheus.yml`; Alertmanager v0.35.1 con rutas por `familia` e inhibición de `Silencio` sobre modelo y equipo (`equal [banda]`); **Grafana 13.4.0** con el tablero «Banda vigilada» aprovisionado desde archivos (anónimo de solo lectura).
    - `buzon.py` (los *webhooks* de Alertmanager a `~/dojo-b8/buzon.jsonl`), `raiz_falsa.py`, `reproducir.py` (la corrida de MUESTRA como si llegara ahora), `contexto.sh`, `construir.sh`, `subir.sh`, `llevar.sh`, `traer.sh`, y las pruebas `probar-py36.sh` (+ `pruebas_py36.py`) y `probar-vigila.sh`.
  - **`jetson/`** (viaja a `~/dojo/vigila/`): `comun.sh`, `preparar.sh` (solo lee, y es la primera vez que se ve el `/sys` real), `jalar.sh`, `servicio.sh instalar|quitar|estado|logs|regresar` (envuelve el de la B7 con la imagen nueva; `regresar` vuelve a la de la B7), `vigia-una-vez.sh`, `estado.sh`, `sin-red.sh` (un `REJECT` de iptables solo hacia el receptor, que se quita solo) y `cambiar-luz.sh`.
  - **Lo demás**:
    - `mundo/referencia-a4.json` (REAL, medida con la A4 en la Mac: 1,710 fotos), `mundo/muestras/corrida/` (4 h inventadas con semilla fija: corte de red, luz baja, banda parada, corte de luz con el reloj −420 s, reinicio y un modelo que duda más) y `mundo/de-otras/` (19 copias byte por byte de la B3, B5, B6 y B7, con `SHA256SUMS`);
    - `entrada/`: 4 capturas REALES de la Mac (`construir`, `mac-py36`, `mac-reglas`, `mac-vigila`) y 7 MUESTRAS de la Jetson;
    - `caso.env`, `verificar.py` (11 checks: mundo, scripts, hora, registro, referencia, drift, huecos, reglas, vigila, capturas y listo) y `romper.py` (8 fallas);
    - README, CLAUDE.md, BITACORA.md y `taller/`.
- **Pipeline de la persona** (solución en `kits/borde-vigila-solucion/pipeline/`):
  - `hora.py`: el desfase por `boot_id` = mín(`recibida − hora_mono`) y la hora real;
  - `registro.py`: bytes por registro, escrituras por día y días que aguanta el buffer;
  - `referencia.py`: la referencia del entrenamiento (la A4) y la **de campo** (las primeras `REF_CAMPO_H` = 2 h con ≥ 400 productos del modelo activo);
  - `drift.py`: PSI de brillo, nitidez, confianza y clases, y la z de dudosos, por ventana de **hora de origen**, con `DRIFT_MIN_N` = 400 productos («sin datos suficientes» por debajo, nunca «sin drift»);
  - `huecos.py`: cada silencio y su causa (red, luz, proceso o ventana de la B7);
  - `reglas.yml` + `pruebas.yml`: 8 reglas y 6 pruebas de `promtool test rules`;
  - `vigila.py` → `decision.json`, esquema `borde/vigila v1`.
- **Solución** `kits/borde-vigila-solucion/`: `hacer_esqueleto.py`, `hacer_muestras.py` + `capturas_muestra.py`, `probar.sh`, `probar-fallas.sh`, `contenido.py` (la página) y `corridas/LEEME.md`.
- **Página** `/borde/vigila/`: 
  - 18 conceptos, cada uno con su analogía y su término en inglés: observabilidad, *push* contra *pull*, agregar por ventana, histograma de bins fijos, hora de origen contra hora de llegada, reloj monotónico y `boot_id`, *downsampling*, las medidas de imagen, *data drift*, PSI, error estándar, contador acumulado y su reinicio, *remote write*, *out-of-order*, `for:` y mínimo de muestras, inhibición, ausencia de datos y tablero aprovisionado;
  - 8 precálculos, cada uno dentro de su paso: cpu (1), desfase (2), escrituras, buffer y atraso (3), azar (5), y ooo y avisa (7);
  - el Guiado del 0 al 8 (las 16 filas de la hoja van en el paso 8, en su orden), 11 objetivos (uno por check), 8 fallas y 8 sustituciones;
  - dice como decisión qué se reusa (Prometheus y Alertmanager de IA Privada 7, `promtool` como en `c01-monitoreo`) y que Grafana es nueva, y avisa tres cosas: `ImagenesCambiaron` sigue ≈ 60 min después de arreglar la luz; la A4 son fotos de teléfono, así que contra el entrenamiento hay drift desde el primer minuto (PSI ≈ 2.48 con luz normal); y los cortes 0.1 y 0.25 del PSI son una convención bancaria.
  - Cada salida dice de dónde sale: REAL de la Mac, REAL en contenedores de la Mac (con `/sys` y engines falsos: no es la Jetson) o MUESTRA.
- `content/teoria-ramas.json` → `borde.vigila`: la lección Sensei `e12-monitoreo`, más `distribuciones`, `tiempo-hash` y `fallas-red`; requisitos `probabilidad`, `imagenes` y `unidades`. `sync.mjs` también tocó otras apps: se revirtió, y solo quedó `taller-ai/content/sensei.json`.

**Medido de verdad en la Mac** (2026-12-13; M4, macOS 26, Docker Desktop 29.2.0). Lo de los contenedores corrió con un `/sys` falso y engines falsos: **no es la Jetson**.
- **Imagen**: `dojo/banda-vigila:e6a03c17778a` agrega 1 capa sobre las 24 de la B7.
- **`probar-py36.sh`**: 27/27 con Python 3.6.9, numpy 1.13.3 y SQLite 3.22.0.
  - Medir una imagen cuesta 0.338 ms de mediana (p95 0.359, n 300, en la VM de Docker).
  - Un registro pesa 1,090 B y su commit escribe 19,206 B: ≈ 27.7 MB/día (con un commit por muestra serían 166).
  - Disco lleno: 4,429 registros, 1,107 adelgazados, 0 eventos sin enviar borrados.
- **`promtool test rules`** (v3.16.0): `SUCCESS`, 8 reglas y 6 pruebas.
- **`probar-vigila.sh`**: 0 fallas en 348.8 s, con los tiempos escalados (Silencio a 20 s, `for` de 5–10 s, ventana de drift de 45 s):
  - (a) las métricas llegan a Prometheus en 4.2 s, con 22 series, y Grafana responde con el tablero;
  - (c) luz oscura → `ImagenesCambiaron` en 29.3 s (PSI de brillo 3.10, z 0.03), sin `ModeloEmpeoro`;
  - (d) un modelo que duda más (0.30) → `ModeloEmpeoro` en 33.4 s (z 7.37, PSI de brillo 0.00004), sin `ImagenesCambiaron`;
  - (b) red cortada → `Silencio` en 27.2 s y ninguna de modelo: la compuerta de PromQL y la inhibición callan las de esa banda y no las de otra. Al volver, el atraso queda en Prometheus **con su hora de origen dentro del hueco**, y `huecos.py` dice «red»;
  - (e) corte de luz (otro `boot_id`, reloj −300 s) → `dojo_reloj_desfase_seconds` −300.6 en 8.5 s, y `huecos.py` dice «luz»;
  - (f) disco lleno: el de `probar-py36`.
- **La corrida reproducida** (4 h de MUESTRA que terminan «ahora»): 227 registros con hora de hasta ≈ 4 h atrás aceptados por la ventana OOO (5,907 muestras en una petición, 0 rechazadas), y 50 puntos de drift con el PSI de brillo alto justo en el rato de luz baja, aunque llegó tarde.
- **`verificar.py`** 11/11 con la solución; con el esqueleto fallan solo hora, registro, referencia, drift, huecos, reglas y listo. **`probar.sh`** rc 0. **`probar-fallas.sh`** rc 0: cada una de las 8 fallas rompe su check y el arreglo vuelve a 11/11. Shellcheck limpio y LF en todo.

**Revisión de hechos** (2026-12-13; detalle con fuentes en `b8-hechos.md`):
- **Remote write 1.0** (probado en vivo contra Prometheus v3.16.0): protobuf y snappy **en bloque** de solo literales dan 204, y `query_range` devuelve las horas enviadas; el snappy *framed* o sin snappy da `400 s2: corrupt input`. **Una muestra mala rechaza todo el lote** (400), y la especificación prohíbe reintentar un 4xx; muestras desordenadas de una serie en la misma petición se tiran en silencio con 204.
- **Fuera de orden**: la ventana se mide desde la muestra más nueva que tiene Prometheus, no desde «ahora». Con 2 d, se aceptaron 6 h, 30 min y 47 h; 49 h dio `too old`. Sin ella, 6 h dio `out of bounds`. Nada se adelanta más de 10 min al futuro. `--storage.tsdb.retention.time` está deprecada en v3.16: la retención va en `prometheus.yml`.
- **Reglas con datos atrasados**: una regla evaluada «ahora» ve lo que llegó tarde con hora dentro de su rango, pero lo que ya registró no se recalcula. Por eso el drift se calcula en el puente por hora de origen.
- **promtool no evalúa `inhibit_rules`** (y `amtool config routes test` solo prueba rutas). Sin marcas de *stale*, una serie sigue visible 5 min. De ahí la compuerta en PromQL, la inhibición como segunda capa probada en vivo (`/api/v2/alerts`), y las alertas `PuenteCaido` y `Watchdog`.
- **SQLite 3.22**: un segundo proceso puede crear la tabla en la base WAL (esperó 1.2 s), e `integrity_check` cubre todo el archivo. Pero **`max_page_count` es por conexión**: sin él, el vigía hizo crecer la base y el escritor de eventos empezó a fallar con «database or disk is full».
- **PSI**: los cortes 0.1 y 0.25 son una convención bancaria (Lewis 1994, Siddiqi 2006), no una prueba estadística (Yurdakul y Naranjo 2020). Sin ningún cambio, el PSI promedia ≈ (B − 1)(1/n + 1/m): con 16 bins y n = 200, un tercio de las horas daría el aviso de 0.1. De ahí n ≥ 400 productos y la **referencia de campo** (las fotos de la A4 son de teléfono en tiendas: el brillo y la nitidez de la banda pueden marcar drift desde el primer día).
- **Dentro del contenedor** (visto en la Mac): `/proc/meminfo`, `boot_id` y el reloj monotónico son los del host y `/sys` va de solo lectura. La VM de Docker Desktop no tiene zonas térmicas: las rutas las confirma la Jetson. El archivo de estado de `nvpmodel` existe, pero su formato `pmode:` no tiene fuente: el modo se deduce de sysfs.
- **Nombres**: unidades base en inglés (`_celsius`, `_bytes`, `_hertz`, `_seconds`, `_timestamp_seconds`, `_ratio`, `_total` acumulados, `_info` para la ranura y el modo).
- **Versiones**: `grafana/grafana:13.4.0` (`grafana-oss` dejó de actualizarse), Alertmanager v0.35.1 y Prometheus v3.16.0, la de IA Privada 7 (la v3.17.0 salió el 2026-12-11). Las tres traen arm64.

**Decisiones sin el dueño** (regla 9):
- **Qué se reusa**: la forma y las versiones de Prometheus y Alertmanager de IA Privada 7, y el patrón de reglas con `promtool test rules` de `c01-monitoreo`. **IA Privada 7 no tiene Grafana** (ningún kit del Dojo la tenía): Grafana es nueva aquí. El Pushgateway de `c01-monitoreo` no sirve, porque pone la hora en que Prometheus lo lee, no la del dato.
- **«El mismo buffer»**: la misma base SQLite de la B6, con una tabla nueva, y el mismo enviador extendido por herencia. Las métricas van **después** de los eventos y se sacrifican primero.
- **Un registro por minuto, no por muestra** (27.7 contra 166 MB/día de escrituras).
- **Prometheus hace *pull* solo en la Mac** (al puente); a la Jetson nunca.
- **El histograma de imagen cuenta cuadros medidos** (1 de cada 5), porque la banda no sabe en el cuadro dónde empieza un producto; el mínimo que decide «sin datos» sí cuenta productos.
- **Dos referencias**: la del entrenamiento informa; la de campo (2 h y ≥ 400 productos del modelo activo; se reinicia cuando la B7 promueve otro) es la que alerta.
- **Umbrales `[supuesto]`**: `MUESTRA_S=10`, `VENTANA_S=60`, `IMAGEN_CADA=5`, `SILENCIO_S=180`, `OOO_VENTANA=7d` (≥ los días que aguanta el buffer), `DRIFT_VENTANA_MIN=60`, `DRIFT_PASO_S=300`, `DRIFT_MIN_N=400`, `REF_CAMPO_H=2`, `REF_CAMPO_MIN_N=400`, `Z_ALERTA=3`, `TEMP_ALERTA=85`, `RELOJ_MAX_S=120`, los bordes de los histogramas, y `for:`/`query_offset: 2m` en las reglas.
- **`romper.py` nunca toca `pipeline/`**, como en la B7. La falla de las reglas es `sin-inhibir` (quita la segunda capa), porque la compuerta es código de la persona.
- **La prueba grande escala las reglas con `sed`** sobre una copia: prueba la lógica (compuertas, inhibición, causa), no los tiempos reales.
- **Grafana** con contraseña de admin de práctica (`dojo-vigila-practica`), solo en 127.0.0.1.
- En la Mac todo vive en `~/dojo-b8/` (el kit en `~/dojo-b8/borde-vigila/`, `puente.json`, `buzon.jsonl`) y en `~/dojo-b6/recibido/recibido.db` (la tabla `metricas`); en la Jetson, en `~/dojo/vigila/` y los volúmenes de la B5–B7.

**Encontrado y no arreglado**:
- `ImagenesCambiaron` sigue prendida ≈ 60 min después de arreglar la luz, porque la ventana de drift todavía tiene la hora mala. Es una decisión, y la página lo dice: una ventana más corta da más falsas alarmas.
- En `probar-vigila.sh` (b), el check «≥ 3 muestras con hora dentro del hueco» salió con 3 justas: en una Mac lenta puede fallar de vez en cuando.
- `entrada/mac-vigila.txt` salió de la versión de `probar-vigila.sh` de antes de un arreglo de limpieza (el receptor de la prueba quedaba vivo en 127.0.0.1:9997). Los resultados no cambian; la limpieza nueva no se corrió completa.
- **Un error de bash 3.2 de macOS**: un `\"` dentro de `"$(…)"` hacía que las esperas de `probar-vigila.sh` nunca vieran la alerta. Se arregló aquí; los `probar-*.sh` de la B6 y la B7 pueden tener lo mismo (no se revisaron).
- Los 12 paneles de Grafana se aprovisionan y la API responde, pero no se revisaron a ojo.
- `pipeline/hora.py` imprime `reloj de la Jetson -0 s` (cosmético).
- El costo del gancho en la Jetson que usa la página (≈ 1.3 % de un núcleo) es `[supuesto]`: 10 veces lo medido en la Mac. Lo da `j4`.

### Hoja de corrida para el dueño (estación 8, ≈ 3 h 30 min con la Jetson: ≈ 13 min de pruebas en la Mac, 2 h de banda antes de la referencia de campo, 20 min sin red y 30–40 min con la luz cambiada)

Pide:
- **la estación 7 hecha**: `banda` y `enviador` con `dojo/banda-ota:<huella>` en la Jetson, `~/dojo/ota/` y `~/dojo/offline/` en la Jetson, el receptor de la B6 en la Mac con `~/dojo-b6/recibido/`, el registro `registry:3` en el 5005 y `~/dojo-b7/borde-ota/decision.json`;
- `ssh jetson-dojo` sin contraseña y `sudo` para `sin-red.sh` (iptables); Docker Desktop prendido; la A4 en `~/dojo-a4` (solo para la referencia);
- **ninguno** de estos tiempos se midió en la Jetson: son estimaciones del kit.

Cada salida se pega tal cual en `kits/borde-vigila-solucion/corridas/jetson.log`, bajo su encabezado `### …`. Todo `entrada/` de la Mac y `~/dojo/vigila/capturas/` de la Jetson se copian a `corridas/capturas/`. Donde dice `<ip_mac>` va la IP de la Mac; `<huella>` es la etiqueta que imprime `construir.sh`.

**Si algo se corta a la mitad**: `sin-red.sh` quita su regla de iptables solo al terminar (con `nohup`). Para volver a la imagen de la B7:
```bash
ssh jetson-dojo 'bash ~/dojo/vigila/servicio.sh regresar; docker ps -a'
```
Para volver al receptor de la B6 en la Mac: `bash mac/receptor.sh parar && bash ~/dojo-b6/borde-offline/mac/receptor.sh arrancar`.

**0. Preparar** · **Mac** · ≈ 1 min. No se pega nada.
```bash
cd ~/Documents/ML_from_scratch && git pull
mkdir -p ~/dojo-b8 && cp -R apps/taller-ai/kits/borde-vigila ~/dojo-b8/borde-vigila
mkdir -p ~/dojo-b8/borde-vigila/pipeline && cp apps/taller-ai/kits/borde-vigila-solucion/pipeline/* ~/dojo-b8/borde-vigila/pipeline/
cd ~/dojo-b8/borde-vigila
ls ~/dojo-b7/borde-ota/decision.json ~/dojo-b6/recibido/recibido.db && docker images dojo/banda-ota
```

1. **`### m1 estacion7`** · **Mac** · segundos.
   ```bash
   cp ~/dojo-b7/borde-ota/decision.json entrada/estacion7/ && python3 verificar.py mundo scripts
   ```
   - Lo que deberías ver: `mundo` en verde con la imagen de abajo `dojo/banda-ota:<tu huella>` (en el kit, la MUESTRA `1ee99bb49f6e`).
2. **`### m2 construir`** · **Mac** · ≈ 1 min. Anota la `<huella>` y la línea para `jalar.sh`.
   ```bash
   bash mac/contexto.sh && bash mac/construir.sh && bash mac/subir.sh
   ```
   - Lo que deberías ver (medido en la Mac de la sesión): las capas de la B7 y **1 capa nueva**; `subir` solo sube esa (≈ 100 KB).
3. **`### m3 pruebas`** · **Mac** · ≈ 13 min.
   ```bash
   bash mac/probar-py36.sh && bash mac/probar-vigila.sh
   ```
   - Lo que deberías ver (medido en la Mac de la sesión): `ok 27/27` y `fallas 0`.
4. **`### m4 receptor y vigilancia`** · **Mac** · ≈ 1 min (la primera vez baja Prometheus, Alertmanager y Grafana). Si macOS pregunta si Python puede recibir conexiones, di que sí.
   ```bash
   bash ~/dojo-b6/borde-offline/mac/receptor.sh parar; bash mac/receptor.sh arrancar && bash mac/vigilancia.sh arrancar && bash mac/vigilancia.sh estado
   ```
   - Lo que deberías ver: el receptor en el 8765 con `/metricas`; Prometheus, Alertmanager y Grafana en 127.0.0.1:9982–9984; `Watchdog` prendida y, en `python3 mac/buzon.py leer 5`, un latido por minuto.
5. **`### m5 llevar`** · **Mac** · segundos.
   ```bash
   bash mac/llevar.sh
   ```
6. **`### j1 preparar`** · **Jetson** · ≈ 10 s. **Pega todo**: es la primera vez que se ve el `/sys` real.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/vigila/preparar.sh'
   ```
   - Lo que deberías ver (MUESTRA): las zonas `AO-therm CPU-therm GPU-therm PLL-therm PMIC-Die thermal-fan-est`, con PMIC-Die fija en 100000; `System clock synchronized: no` si la bodega no tiene internet; en 5 W, 2 núcleos en línea y la GPU a 640 MHz.
7. **`### j2 jalar`** · **Jetson** · segundos (una capa).
   ```bash
   ssh jetson-dojo 'bash ~/dojo/vigila/jalar.sh <ip_mac>:5005/dojo/banda-vigila:<huella>'
   ```
8. **`### j3 servicio`** · **Jetson** · ≈ 1–2 min.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/vigila/servicio.sh instalar'
   ```
   - Lo que deberías ver: `banda` y `enviador` `(healthy)` con la imagen `banda-vigila`, el supervisor de la B7 con su ranura activa y `fase normal`, y en `### vigia` los procesos `vigia.py` y `vigia_banda.py` (así salió REAL en los contenedores de la Mac).
9. **`### j4 vigia-una-vez`** · **Jetson** · ≈ 2 s.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/vigila/vigia-una-vez.sh'
   ```
   - Lo que deberías ver: `### validar ok`, el modo deducido de sysfs, `### imagen n … errores 0 ms …` y un registro de ≈ 1.1 KB. **Anota los `ms` del gancho**: en la Mac son 0.338 ms; en el Cortex-A57 se esperan 10 veces más o peor `[por verificar]`.
10. **`### m6 hora y registro`** · **Mac** · segundos, después de ≥ 10 min de banda.
    ```bash
    python3 pipeline/hora.py && python3 pipeline/registro.py
    ```
    - Lo que deberías ver: un `boot_id` con atraso mediano ≈ 1 s, y `reloj_jetson_s` ≈ 0 si la Jetson tiene NTP (o el desfase real si no); ≈ 1.1 KB por registro y ≈ 27 MB/día escritos (la microSD puede escribir más `[por verificar]`).
11. **`### j5 estado`** · **Jetson** · segundos.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/vigila/estado.sh'
    ```
    - Lo que deberías ver: `registros N · sin_enviar 0` y el enviador con `atraso_metricas 0`.
12. **`### m7 referencia`** · **Mac** · ≈ 1 min, después de 2 h de banda (`REF_CAMPO_H`).
    ```bash
    ~/dojo-a4/.venv/bin/python pipeline/referencia.py --a4 ~/dojo-a4
    ```
    - Lo que deberías ver: `campo …` con ≥ 400 productos y la distancia al entrenamiento. Un PSI de brillo alto contra la A4 es normal: la cámara no es un teléfono.
13. **`### j6 sin-red`** · **Jetson** · 20 min.
    ```bash
    ssh jetson-dojo 'sudo -v && bash ~/dojo/vigila/sin-red.sh 20'
    ```
    - Lo que deberías ver: en la Mac, `Silencio` en el buzón a los ≈ 4 min (180 s + `for: 1m`) y ninguna de modelo ni de equipo. Al volver, las métricas de esos 20 min en Grafana **en su hora**, no amontonadas, y `huecos.py` dice `red`.
14. **`### j7 cambiar-luz`** · **Jetson** (y tú junto a la banda) · ≈ 30–40 min con la luz cambiada.
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/vigila/cambiar-luz.sh'
    ```
    - Lo que deberías ver: el PSI de brillo pasa 0.25 y `ImagenesCambiaron` llega ≈ 12 min después del cambio (`query_offset` 2 min + `for: 10m`), **no** `ModeloEmpeoro`. Sigue prendida ≈ 60 min después de regresar la luz.
15. **`### m8 drift, huecos y reglas`** · **Mac** · segundos.
    ```bash
    python3 pipeline/drift.py && python3 pipeline/huecos.py && bash mac/vigilancia.sh probar-reglas && bash mac/vigilancia.sh recargar
    ```
    - Lo que deberías ver: `drift.md` con la ventana de la luz en `alerta/imagenes`, `huecos.md` con el silencio de j6 como `red`, y `SUCCESS` de promtool.
16. **`### m9 traer y cerrar`** · **Mac** · segundos.
    ```bash
    bash mac/traer.sh && python3 pipeline/vigila.py && python3 verificar.py
    ```
    - Debe dar 11/11, y `decision.json` no debe decir `"muestra": true`.
17. **Manda a la sesión**: `jetson.log`, todo `entrada/` y `capturas/`, `drift.md`, `huecos.md`, `vigila.md`, `decision.json` y una captura de pantalla del tablero «Banda vigilada» en <http://127.0.0.1:9984>. La banda se queda corriendo con el vigía, y el stack de vigilancia en la Mac (`bash mac/vigilancia.sh parar` lo detiene).

**Opcional, no está en la hoja**: desconectar la Jetson de la corriente 2 min para ver `luz` de verdad en `huecos.py` y cuánto se va el reloj sin pila ni NTP. No va en la hoja porque apagar en caliente arriesga la microSD, y la B6 ya probó su buffer así.

**Después de la corrida** (la sesión que la reciba):
1. Pegar `jetson.log` y las capturas en `kits/borde-vigila-solucion/corridas/` y seguir `corridas/LEEME.md`: `probar.sh`, `probar-fallas.sh`, `python3 contenido.py <carpeta de logs>` y `node tools/build.mjs && node tools/check.mjs`.
2. Revisar lo que la corrida confirma (la tabla completa de `[por verificar]` está en `b8-notas.md` §7):
   - con `j1` y `j4`: los nombres de las zonas térmicas leídos **desde el contenedor** sin `--privileged`, el `devfreq` y la carga de la GPU, y el modo deducido de sysfs;
   - con `j4`: los ms del gancho en el Cortex-A57 con numpy 1.13, y con `j3`/`j5`, si la banda sigue en ≈ 18.8 FPS con el gancho (1 de cada 5 cuadros);
   - lo que escribe un registro por minuto en la microSD (`/sys/block/mmcblk0/stat` antes y después de 1 h; no está en la hoja);
   - con `j1`: `System clock synchronized` en la bodega;
   - con `j6`: iptables con `sudo` en la Jetson, la latencia real vigía → Prometheus y que lo atrasado entre en su hora;
   - con `j7`: `ImagenesCambiaron` con la cámara y una luz de verdad, y si los bordes de los histogramas cubren esa cámara;
   - con `m7`: la tasa de dudosos de campo (la base de la z);
   - que las muestras de `mundo/muestras/` tengan la forma de las capturas reales. Si no la tienen, se corrige `hacer_muestras.py` y el pipeline, no la captura.

## Estado de la cadena (2026-12-13)

La cadena sin el dueño terminó: las 16 estaciones, las dos revisiones y las dos hojas de corridas están en `main`. Lo que sigue pide el equipo.

**Publicado** (en `main` y en vivo en <https://dojo.trueml.app>):
- **Las dos ramas completas, 8 de 8 cada una**:
  - «Tu GPU en casa» (`/gpu-casa/`, A1 a A8);
  - «IA en el borde» (`/borde/`, B1 a B8).

  Cada estación tiene kit, solución y página. Cada comando que corre en la laptop o en la Jetson dice «Salida pendiente», y sus cifras son MUESTRA, supuesto, cuenta o fuente publicada.
- **Las dos revisiones finales**: la de A (2026-12-12) y la de B (2026-12-13, abajo).
  - La tarjeta «La teoría» de cada estación enlaza su lección de Sensei o de IA Privada (`content/teoria-ramas.json`).
  - En la rama B, la tarjeta suma un simulador de Arma tu servidor para contrastar, sin mezclar cifras.
- **Las dos hojas de corridas**, que mandan sobre las «Hoja de corrida para el dueño» de este documento:
  - [`docs/corridas-gpu-casa.md`](corridas-gpu-casa.md): la identificación, A1 a A8 y los cierres de IA Privada 7 y 8;
  - [`docs/corridas-borde.md`](corridas-borde.md): B1 a B8; la B7 usa también la laptop.

**Lo que espera al dueño**, en este orden:
1. **La hoja de la laptop**, `corridas-gpu-casa.md`, de la identificación a A8: ≈ 9 h en 4 tardes. Cada estación se cierra con una sesión nueva de Claude Code («corre la estación AN de Tu GPU en casa con esto» y su `laptop.log`).
2. **Los cierres de IA Privada 7 y 8**, en la última sección de la misma hoja: ≈ 3 a 4.5 h en dos días.
   - IA Privada 7: la ruta «tu propia GPU» de «Observabilidad».
   - IA Privada 8: la variante para una GPU NVIDIA de «Entrega sin internet».
   - Si se hacen antes de A7, no hay que bajar la casa de A8.
3. **La hoja del JetBot**, `corridas-borde.md`, de B1 a B8: ≈ 12 a 13 h en 5 tardes.
   - B2 pide la A4 hecha: su modelo en `~/dojo-a4/modelo/`.
   - La B7 vuelve a la laptop para reentrenar.
   - Cada estación se cierra con «corre la estación BN de IA en el borde con esto» y su `jetson.log`.
4. **Las cifras a Arma tu servidor** (la última fase de la tabla de la sección 6): el dato de la RTX 2060 de laptop en el simulador 02 y la nota de contraste en el 01, en español y en inglés. Es una sesión sin el dueño, pero va después de las corridas, porque necesita las mediciones.

**Supuestos por confirmar** (los tumba o confirma la corrida de la estación que se dice; el detalle está al principio de cada hoja y en «Lo que la corrida real confirma» de cada estación):
- **La laptop** (A1): una RTX 2060 Mobile de 6 GB que no es Max-Q, Windows 11 22H2 o más nuevo, 16 GB de RAM, el driver viejo y sin batería.
- **El JetBot** (B1):
  - una Nano de 4 GB B01 con la cámara IMX219 de 160°;
  - la fuente de barril de 5 V ⎓ 4 A con el J48;
  - la microSD de 64 GB;
  - si trae ventilador.
- **Lo que solo se sabe con la laptop**:
  - vLLM 0.35.0 en WSL: el KV de ≈ 10,318 tokens, `TRITON_ATTN` y AWQ por Marlin (A5, A6);
  - el freno térmico de la tarjeta contra 85 °C (A7);
  - el modo `mirrored` y la cadena de arranque de A8;
  - los riesgos de IA Privada 7 y 8 que lista la revisión A.
- **Lo que solo se sabe con la Jetson**:
  - que `nvpmodel -q` y `tegrastats` funcionen **sin** `sudo`, porque `construir.sh` y `medir.sh` de B2 los corren así (la hoja de B1 lo prueba antes);
  - que el OpenCV 4.1.1 de JetPack traiga GStreamer (el lector `opencv` de B3; si no, el plan B `tubo`);
  - `nvvidconv` en el VIC, y el `k` de zram (≈ 0.52 en la muestra, B4);
  - las frecuencias reales del modo de 5 W, y si `nvpmodel -m 1` pide reiniciar;
  - el runtime de NVIDIA montando TensorRT dentro del contenedor, y si nvmap cuenta contra `--memory` (B5, B7);
  - el orden de `nvargus-daemon` y Docker después de un corte de luz (B6);
  - dos engines en un proceso y su memoria (B7);
  - las rutas reales de `/sys` y el costo del gancho, ≈ 1.3 % de un núcleo supuesto (B8).
- **Todos los tiempos** de las dos hojas, salvo los de la Mac.

**Fuera de la cadena, pendiente**:
- ~~**Publicar lo que `apps/trueml/sync.mjs` cambia en otras apps**~~: hecho el 2026-12-13.
  - Se publicaron `apps/portada/data/dojo.json` y `apps/sensei/content/dojo.json`, con las ramas `gpu-casa` y `borde` en `ramas`.
  - También `apps/ia-privada/content/datos/glosario-sensei.json`, con «Medir el desfase después» de Sensei: deriva, votación y mínimos cuadrados.
  - Los tres sitios construidos quedan idénticos a los de antes: ni la portada ni Sensei pintan `ramas` todavía, e IA Privada no usa esos términos. Para que la portada y Sensei muestren las ramas, hace falta tocar sus `build.mjs`.
- **Quitar la ruta de la Mac** que muestran `/ia-privada/modelo-local/` y `/ia-privada/cuantizacion/`. Es una tarjeta aparte que dejó la B5, y no había corrido al publicar esta revisión.

## Fase revisión B: lo que quedó (2026-12-13)

**Publicado**: el commit f6f33ad está en `main` (fast-forward desde ecf8792). El BUILD es 0383ef1a540c, con `check.mjs` en «todo bien» y 20 de 20 pruebas del tablero. Se verificó en vivo el 2026-12-13:
- el BUILD de <https://dojo.trueml.app/sw.js> es el de `dist/sw.js` (llegó ≈ 2.5 min después del push);
- las 8 páginas de `/borde/` son idénticas a `dist/`, con sus cajas de «Salida pendiente» intactas (17, 14, 18, 22, 19, 18, 23 y 16);
- la tarjeta «La teoría» de B1, B2, B3, B4 y B6 trae el enlace a Arma tu servidor, y ninguna página muestra `<code>` escrito;
- los 8 zips son idénticos a los de `dist/`, no traen `__pycache__` ni rutas de la Mac y, recién descomprimidos, pasan `python3 -I verificar.py mundo scripts` (2/2 cada uno).

Antes del push se revisó que ninguna otra rama tuviera commits de `apps/taller-ai` sin merge: ninguna, y `main` no había cambiado desde ecf8792.

**La hoja de corridas del dueño**: [`docs/corridas-borde.md`](corridas-borde.md), con la misma forma que la de la rama A. Arriba trae:
- qué hace falta a la mano, con los supuestos de equipo y qué cambia si uno falla;
- las máquinas, las carpetas, lo que pasa de una estación a otra y los puertos;
- el reparto en 5 tardes.

Después siguen las 8 hojas de B1 a B8 con las correcciones de esta revisión. **Manda sobre las hojas de este documento.** Se arma con un script que toma las hojas de aquí y les aplica una lista de parches, cada uno revisado para que aparezca una sola vez.

**Cómo se hizo**: un coordinador y cuatro revisores, uno por pareja de estaciones. Cada informe está en la carpeta de notas de la sesión (`revision-b-b1-b2.md`, `revision-b-b3-b4.md`, `revision-b-b5-b6.md` y `revision-b-b7-b8.md`), con las fuentes. La consistencia entre estaciones, los enlaces, la hoja y la publicación los hizo el coordinador.

**Lo que se arregló** (de mayor a menor gravedad):
- **B6, `jetson/sin-red.sh`: el corte de red nunca ocurría.**
  - Con el `sudo` 1.8.21p2 de Ubuntu 18.04, el permiso de `sudo -v` vale por terminal, y el proceso que se suelta (`setsid` + `nohup`) no tiene terminal.
  - Ahora deja un interruptor de root con `sudo -n -b` antes de soltarse, que vuelve a prender la red a más tardar `SIN_RED_S` + 120 s después.
  - Probado con `sudo` real en `dojo-camara-py36:jp46`: el script viejo daba «✗ no pude cortar», y el nuevo corta y vuelve con código 0.
- **B8, `jetson/sin-red.sh`: la regla REJECT de iptables se quedaba puesta** (el mismo problema). Ahora un proceso de root la quita a los N minutos aunque se caiga el SSH, y sin `ssh -t` no corta nada (imprime ✗). Se probó la corrida normal, Ctrl+C, la terminal muerta y la corrida sin `sudo -v`.
- **B5, `mac/contexto.sh`: la imagen podía llevar el modelo viejo con la etiqueta nueva.**
  - BuildKit compara mtime y tamaño, y un ONNX reentrenado con la misma arquitectura mide lo mismo.
  - Ahora los mtimes salen del contenido, como en la B6.
  - Probado con buildx: antes, las tres capas `COPY` salían `CACHED` con el archivo viejo; ahora entra el nuevo.
- **B4, `presion.py`: la guarda contaba el zram libre como memoria libre.** El zram guarda sus páginas comprimidas en la misma RAM, así que la prueba podía seguir con la RAM agotada hasta el OOM killer (la MUESTRA vieja tenía `MemAvailable` −241 MiB). Ahora el zram cuenta × (1 − k), con k leído de `/sys/block/zram*/mm_stat`.
- **B4, `sostenido.sh`: si se caía el SSH, no restauraba nada** (la cámara seguía, el modo cambiado y el ventilador parado). Ahora atrapa también HUP y la captura dice `restaurado si|NO`. Probado con `kill -HUP` (código 129, todo de vuelta).
- **B1, `grabar-sd.sh`**, guardas nuevas:
  - exige una sola `.img` en el zip;
  - rechaza el APFS Physical Store del disco de arranque y los discos virtuales;
  - rechaza un disco más chico que la imagen;
  - pide `sudo -v` antes de desmontar.

  Probado con `diskutil`, `sudo` y `dd` falsos, sin tocar un disco real. El tamaño real de la imagen ya se sabe sin bajarla: `sd-blob-b01.img`, 13,816,037,376 bytes, del índice del zip de NVIDIA.
- **`ssh` con `sudo` sin `-t`**: en la Nano no hay NOPASSWD, así que falla con «no tty present». La hoja usa `ssh -t` en todos esos comandos (B1, B6 y B8), y `sudo -v` antes de `disco-lleno.sh` de la B6.
- **B7, `mac/reentrenar-laptop.sh`**: `scp "host:…/{a,b}"` falla con OpenSSH ≥ 9 (usa SFTP, que no expande llaves). Ahora va un archivo por ruta.
- **B8, `probar-vigila.sh`**: el check del hueco salía en el mínimo justo. Ahora cuenta muestras guardadas (encontró 7).
- **El bug de bash 3.2**: la causa no es `\"`, sino la expansión de `{a,b}` dentro de una cadena entre comillas dobles dentro de `"$(…)"`. El comentario de la B8 se corrigió, y ningún `.sh` de B5 a B8 tiene el patrón.
- **B3**:
  - `stream.sh` con `idrinterval`: un cuadro clave por segundo, así que `ffplay` se engancha en ≈ 1 s;
  - la foto de `probar-camara.sh` pasa por `nvvidconv` e I420, como el ejemplo de la guía de L4T.
- **Hechos**:
  - En OpenSSH 7.6, `KbdInteractiveAuthentication` existe pero toma su valor de `ChallengeResponseAuthentication`.
  - El TensorRT de JetPack 4.5.1 es 7.1.3, con fuente.
  - `carga.py` acepta los rieles `POM_5V_IN` o `VDD_IN`.
  - `torchvision` 0.29.2 en la muestra de la laptop (la 0.30.0 no existe).
- **Cifras**:
  - «hasta 58 niveles» (B2) era una cifra sin salida que la respaldara: ahora dice ≈ 44, medido con `sesgo.py`.
  - Los 236 GFLOPS de FP32 se dicen como cuenta.
  - Se quitó «A1/U3 64 GB: la mitad del tiempo», que no tenía fuente.
  - Las fechas de la MUESTRA de la sombra de la B7 ya cuadran.
- **Claridad**:
  - B5: «runtime OCI» se define en el paso 1, antes de usarse.
  - B7: la regla de no inferioridad compara la diferencia medida con el margen de 1 punto, y el error estándar se reporta pero no decide. Con 1,000 pares, un candidato igual se rechaza ≈ 16 % de las veces.
- **La tabla «En la nube / En el dojo»**: el `<code>` escrito no era solo de la B5. `tools/dojo.mjs` escapaba sus dos primeras columnas en ≈ 100 celdas de todo el Dojo (C01, RAG, IA Privada). Ahora son HTML, como la tercera; se revisó que ninguna celda tenga un `<` o un `&` sueltos.
- **Enlaces**:
  - Sensei: las 8 estaciones ya tenían su lección.
  - Arma tu servidor: ninguna página lo enlazaba, aunque la sección 5 lo prometía. Ahora `content/teoria-ramas.json` lleva un campo `arma` (URL, título y nota), que pintan `tools/build.mjs` y `tools/dojo.mjs`; `sync.mjs` no lo toca. Va así:
    - B1 → «Tu primera IA en una Jetson» (es la Orin Nano Super, no esta Nano);
    - B2 y B3 → «Visión en tiempo real»;
    - B4 → «La caja de memoria unificada»;
    - B6 → «Visión en tiempo real» (allá se acaban la red y el disco del video; aquí viajan eventos).

**Consistencia** (revisada entre las 8 y con la A4):
- el `preprocess.py` de la A4 es el mismo en sus 6 copias (sha256 `2fa4c527dcae…`);
- `motor.py` es el mismo en sus 3 copias;
- los archivos de la B3 que lleva la imagen de la B5 son idénticos, y todos los `SHA256SUMS` de `mundo/de-otras/` pasan;
- las entregas cuadran, cada una con su ruta y su esquema: A4 → B2, B2 → B3, B3 → B4, B4 → B5, B5 → B6, B6 → B7 y B8, A4 → B7, B7 → B8;
- los puertos no chocan;
- la B5 tomó la decisión nueva de la B4, que solo cambió en sus huellas.

**Las rutas de la Mac se quedan en dos formas**, porque los scripts las fijan: B1 a B4 tienen el kit directo en `~/dojo-bN/`; B5 a B8, en `~/dojo-bN/borde-<id>/`. La hoja lo explica y ya no corre B1 dentro del repositorio. Cada copia usa `/.`, así que no se anida si la carpeta existe.

**`verificar.py` contra la solución** (después de todos los arreglos):

| Estación | Checks | Fallas | Otras pruebas |
|---|---|---|---|
| B1 | 8/8 | 6/6 | `carga.py` y `leer-jetson.py` en `python:3.6-slim` |
| B2 | 9/9 | 6/6 | — (no cambió `jetson/`) |
| B3 | 8/8 | 6/6 | `probar-jetson.sh`: el mismo top-1 en 1,800 de 1,800 |
| B4 | 8/8 | 6/6 | `probar-jetson.sh` código 0; `presion.py` en Python 3.6.9; `sostenido.sh` con HUP |
| B5 | 8/8 | 7/7 | buildx con un archivo del mismo tamaño |
| B6 | 10/10 | 7/7 | `sin-red.sh` con `sudo` real |
| B7 | 10/10 | 9/9 | `scp` con y sin llaves en contenedores |
| B8 | 11/11 | 8/8 | `probar-vigila.sh` 0 fallas (385.9 s); `sin-red.sh` con `sudo` real |

No se volvieron a correr `probar-py36.sh` (B6, B7), `probar-rollback.sh` (B7) ni `probar-jetson.sh` (B5): lo que cubren no cambió. El de la B5 necesita además el modelo de la A4.

**Decisiones sin el dueño** (regla 9):
- La hoja de corridas manda sobre las del plan, como en la rama A. Las rutas de la Mac no se movieron.
- El arreglo de la tabla va en `tools/dojo.mjs`, no en los datos de la B5, porque afecta a todo el Dojo.
- El enlace a Arma va en la tarjeta de la teoría, y solo donde hay un simulador que contrasta de verdad (B1 a B4 y B6).
- `construir.sh` y `medir.sh` de B2 siguen corriendo `nvpmodel -q` y `tegrastats` sin `sudo`, porque no se puede probar en la Mac. La hoja de B1 lo prueba primero (`### j7 nvpmodel-sin-sudo`) y dice qué hacer si falla.

**Encontrado y no arreglado**:
- **B2**: si `nvpmodel -q` sin `sudo` no imprime el modo, `tabla.py` descarta todas las precisiones. El arreglo propuesto es leer `/var/lib/nvpmodel/status` de respaldo, pero su formato no tiene fuente.
- **B3**: `gst.py` aplica `CAP_FLIP` también al video. Con el 0 de `caso.env` no pasa nada. Arreglarlo cambia el sha256 que fija la B5 (`GST_SHA256`), así que va junto con la corrida de la B3.
- **B6**: el docstring de `receptor.py` dice que 127/8 entra por omisión, y el código no lo deja. La B8 tiene una copia byte por byte.
- **B8**:
  - si se vuelve a correr `sin-red.sh` antes de que pasen sus N minutos, el proceso anterior quita la regla nueva antes de tiempo (la hoja lo avisa);
  - «ImagenesCambiaron ≈ 12 min» no cuenta lo que tarda en llenarse la ventana del PSI;
  - la imagen local de prueba `dojo/banda-vigila:e6a03c17778a` es anterior a la línea `REGISTRO_IMAGEN` de `caso.env`, y las capturas REALES la nombran así.
- **`grabar-sd.sh`** acepta, después de escribir el disco otra vez, un disco externo fijo de ≤ 128 GB, porque algunos lectores USB de SD se reportan como fijos.
- **Otros `verificar.py`** del borde pueden tronar si hay un `jetson/__pycache__/`. El de la B4 ya no truena; los demás no se revisaron.
- **El ensayo de la A4** con que se prueba B2 vive en carpetas temporales de otras sesiones, y `~/dojo-a4` no existe en la Mac de las sesiones. Si se borran, B2 no se puede volver a probar sin rehacer la A4.
- **`/ia-privada/modelo-local/` y `/ia-privada/cuantizacion/`** siguen mostrando la ruta de la Mac: la tarjeta aparte de la B5 no había corrido al publicar.

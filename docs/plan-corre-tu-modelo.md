# Plan: «Corre tu modelo», la entrada por modelo de la calculadora de Arma tu servidor

Versión 1, del 2026-12-09. **Completo el 2026-12-09 (fases 1 a 6, publicadas), salvo la parte B de «El modelo gigante»** (las paradas 3 a 5; ver «Fase 6: lo que quedó»). Es la continuación de `docs/plan-calculadora-servidor.md` (la calculadora «¿Qué servidor necesito?», completa desde el 2026-12-09) y vive en el mismo lugar: `apps/arma-tu-servidor` (armaservidor.trueml.app), en español y en inglés.

Lo pidió el usuario el 2026-12-09: una opción **«Quiero ejecutar esta LLM en mi propio servidor»**. Eliges el modelo (también los gigantes, como el que acaba de publicar Amazon), y la página te da las cuentas y lo que hace falta. Y una pregunta: ¿hace falta otro simulador, para un servidor más potente?

## 1. Qué es

La calculadora de hoy empieza por **la tarea** («un chat para 200 personas») y el modelo es una de las preguntas, con 7 opciones. «Corre tu modelo» empieza por **el modelo**: «ya sé cuál quiero; ¿en qué lo corro, a cuántas personas atiende y qué tengo que medir antes de comprar?».

No cambia lo que la calculadora es (sección 1 de su plan): **no dice «compra esto»**. Dice el escalón que conviene probar, la banda, las suposiciones que más mueven el resultado y **qué medir en un piloto**. Con los modelos gigantes esto pesa más, porque casi nada está medido en público y un error cuesta cientos de miles de dólares.

Cuatro pasos, como la calculadora:

1. **El modelo**: de un catálogo con fuente, pegando su `config.json` de Hugging Face, o a mano.
2. **Cómo lo vas a usar**: el formato de los pesos, el contexto que de verdad usas, cuántas conversaciones a la vez, las metas de velocidad, si los datos pueden salir, si se puede caer y el lugar.
3. **Las cuentas paso a paso**: la memoria de los pesos, el KV cache por conversación, la velocidad al escribir, el tiempo de leer el prompt, en cuántas GPUs se reparte y por qué cable.
4. **El resultado**: el escalón más chico que pasa (o «API / renta»), el porqué, qué medir en el piloto, el simulador que toca, la memoria imprimible y la guía.

## 2. Lo que hoy no se puede (visto en el código)

Esto es lo que encontré al leer el motor. Es la razón de que haga falta un plan y no un modelo más en la lista:

| Hoy | Dónde | Qué pasa con un gigante |
|---|---|---|
| El catálogo son 7 modelos y termina en Llama 3.1 405B | `content/calculadora/calculadora.json`, `modelos` | No hay forma de meter otro sin tocar el archivo y el build |
| La herramienta de sizing reparte una copia en 1, 2, 4 u **8 GPUs como máximo** | `content/datos/calculadoras/sizing.json` (es de IA Privada): `n = nr <= 1 ? 1 : nr <= 2 ? 2 : nr <= 4 ? 4 : 8` | Un modelo que no cabe en 8 GPUs sale «no cabe» en **todos** los escalones, también en «varios racks» (`escRacks` en `motor/dimensionar.mjs` solo suma copias de 8 GPUs) |
| El KV cache se cuenta como `2 × L × g × d × b_kv` por token | la misma herramienta, `mtok` | Vale para atención normal (GQA). No vale para MLA (la de DeepSeek) ni para capas con ventana deslizante |
| Un MoE lee, al escribir, solo sus parámetros activos (`Wd = W × A ÷ P`) | la misma herramienta | Es el mejor caso, con una sola conversación. Con muchas a la vez, cada una despierta expertos distintos. Hoy solo sale el aviso `moe_optimista` |
| El contexto más grande que se prueba es el de una pregunta (6,000 + 500 tokens en el despacho) | los típicos de `calculadora.json` | Con 1 millón de tokens de contexto, el KV de **una** conversación puede pesar más que los pesos del modelo |
| Arriba del DGX B200 solo hay réplicas | `escEscala` y `escRacks`; «La escala» es una visita y «La fila de racks» sirve 64 réplicas, una por GPU | No existe «un solo modelo repartido en más de un servidor», que es justo lo que pide un gigante |

## 3. La entrada y el flujo

### Dónde va

**Una página propia, `/calculadora/tu-modelo/`** (en inglés `/en/calculadora/tu-modelo/`, «Run Your Model»), con dos puertas hacia ella:

- **En `/calculadora/`**, arriba del paso 1, dos puertas del mismo tamaño: **«Tengo una tarea»** (lo de hoy) y **«Ya tengo un modelo»** (la nueva). Y en la pregunta «modelo» de la calculadora de hoy, una línea: «¿El tuyo no está? Córrelo aquí».
- **En la portada**, la tarjeta de la calculadora gana un segundo botón.

Por qué página aparte y no una tarea más: las preguntas son otras (no hay «personas» ni «preguntas al día» al principio), la ficha del modelo ocupa lugar, y `/calculadora/` ya es larga. Es la misma decisión que se tomó con la guía (fase 7, decisión 1). Pero **comparte todo lo demás**: las tablas horneadas, la regla de selección, la vista del resultado (`site/calculadora-vista.js`), el Worker, la memoria imprimible, el enlace permanente y la guía.

Las dos páginas se pasan la consulta: desde «Corre tu modelo» puedes ir a «¿y con mi tarea?» con el modelo puesto (si es uno de los 7), y al revés.

### Las preguntas

Cada una con su valor típico y su fuente, o la etiqueta **supuesto**, igual que hoy.

| Pregunta | Típico | Por qué se pregunta |
|---|---|---|
| **El modelo** (sección 4) | Uno del catálogo | Todo sale de aquí |
| **El formato de los pesos** | El nativo del checkpoint | Es lo que más mueve la memoria. Opciones: el nativo, BF16 (16 bits), FP8 (8 bits) y 4 bits. Solo se ofrecen sin aviso los formatos que **existen publicados** para ese modelo (con su enlace); los demás dicen «tendrías que cuantizarlo tú: la calidad queda sin medición» |
| **El contexto que usas** | 8,192 tokens (supuesto) | No es el máximo del modelo: es lo que mide una conversación tuya (prompt + respuesta). Botones: «un correo», «un contrato de 50 páginas», «un repositorio», «todo lo que acepta el modelo» |
| **El formato del KV cache** | 16 bits; FP8 como opción avanzada | Con contextos largos, parte la memoria del KV a la mitad (vLLM: `--kv-cache-dtype fp8`); la calidad va al piloto |
| **Conversaciones a la vez** | 1 | La pregunta directa. Con un botón «no sé»: abre personas, preguntas al día, horas y pico, y las convierte con la ley de Little, como el chat de la calculadora |
| **El largo del prompt y de la respuesta** | Los del despacho | Para el prefill y la duración de cada respuesta |
| **¿Razona (thinking)?** y cuántos tokens | No | Los tokens de razonamiento se escriben antes de la primera palabra visible |
| **Meta de TTFT** y **meta de tokens/s** | Las del despacho (2 s y 20 tokens/s) | Son los filtros de tiempo. Con contexto gigante, la página propone subir la meta de TTFT y dice por qué |
| **¿Prefix caching?** | Sí | Con un contexto largo que se repite (el mismo repositorio, el mismo expediente), el prefill se paga una vez. Sin él, la cuenta sobredimensiona y se dice |
| **¿Los datos pueden salir?** | No | Si sí, la salida principal es «API / renta» (paso 1 de la regla de selección) |
| **¿Se puede caer?** | Sí | N+1: con un gigante significa **otro servidor entero** (sección 6) |
| **El lugar** | Oficina | Se agrega una opción a las cuatro de hoy: **«centro de datos o colocation»** |
| **Presupuesto** (opcional) | — | Solo para decir «no alcanza» |

**TTFT** es el tiempo hasta la primera palabra de la respuesta. **Prefill** es leer el prompt completo antes de escribir; **decode** es escribir la respuesta, un token a la vez. **KV cache** es la memoria donde el modelo guarda lo que ya leyó de cada conversación, para no releerlo en cada token. La página los define así antes de usarlos y enlaza el glosario.

## 4. Elegir el modelo

Tres caminos, y los tres terminan en lo mismo: **la ficha del modelo**, una lista corta de números de la que salen todas las cuentas.

### La ficha del modelo

| Dato | Qué es, en llano | Para qué se usa |
|---|---|---|
| Parámetros totales, `P` | Todos los números que guarda el modelo | La memoria de los pesos |
| Parámetros activos por token, `A` | En un **MoE** (mixture of experts: un modelo con muchos «expertos», de los que cada token usa unos pocos), los que de verdad trabajan en cada token. En un modelo denso, `A = P` | La velocidad al escribir y el cómputo del prefill |
| Tabla de tokens, `E` | La tabla que convierte cada token en números; se queda en 16 bits aunque el resto se cuantice | La memoria de los pesos |
| Capas `L`, ancho `h`, cabezas `q` | La forma del modelo | KV cache, tensor parallel (el número de GPUs tiene que dividir las cabezas), lo que cruza el cable |
| Juegos de K y V por capa `g`, y su tamaño `d` | Cuánto guarda cada capa por cada token leído | El KV cache |
| El tipo de atención, **capa por capa** | Completa, con ventana (solo ve los últimos tokens), lineal (guarda un estado de tamaño fijo), comprimida (MLA) o dispersa (elige a qué tokens mirar) | El KV cache y el prefill: cada tipo tiene su cuenta (secciones 5.2 y 5.4) |
| Expertos: cuántos hay, cuántos usa cada token, cuántos son compartidos, cuántas capas del principio son densas | La forma del MoE | Cuánto se lee de verdad con varias conversaciones a la vez (sección 5.3) y lo que se manda de GPU a GPU (sección 5.5) |
| El formato nativo de los pesos y **lo que pesa el checkpoint en disco** | En qué precisión lo publicó su autor | La memoria, sin suponer nada: si el autor ya lo publicó en 4 bits, ese es el punto de partida |
| Contexto máximo | Lo más que acepta | El tope de la pregunta «contexto» |
| Licencia y quién lo sirve | Si se puede usar en una empresa, y si vLLM o SGLang ya lo soportan | Dos avisos antes de hacer cuentas: «revisa la licencia» y «tu motor de inferencia lo tiene que soportar» |
| Precio por API, si existe | US$ por millón de tokens de entrada y de salida | La comparación «API / renta» |

### Camino 1: el catálogo

Un archivo nuevo, `content/calculadora/modelos.json`, con una ficha por modelo y **cada número con su fuente y su fecha** (el `config.json`, la model card, el aviso del autor). El catálogo propuesto está en la sección 10, con lo que ya se verificó el 2026-12-09 y lo que no.

Criterio para entrar al catálogo: pesos abiertos, `config.json` público, y que sea **el que la gente pregunta** (los gigantes recientes) o **un peldaño de la escalera** (uno que cabe en cada escalón, para que el catálogo recorra de la Jetson al rack). Los 7 modelos de hoy entran tal cual, con sus fichas de siempre.

Cada modelo del catálogo lleva `revisado` con su fecha. Un modelo nuevo es un cambio de datos, no de código.

### Camino 2: «Otro», pegando el `config.json`

Un cuadro de texto: pegas el `config.json` de la página del modelo en Hugging Face. **Se lee en tu navegador y no se manda a ningún lado** (la app funciona sin conexión). El lector (`motor/ficha.mjs`, sin DOM) busca:

| Qué | Llaves que busca (los nombres cambian entre familias) |
|---|---|
| Capas, ancho, cabezas | `num_hidden_layers`, `hidden_size`, `num_attention_heads` |
| KV | `num_key_value_heads`, `head_dim` (si falta: ancho ÷ cabezas) |
| Tabla de tokens | `vocab_size`, `tie_word_embeddings` |
| MLP | `intermediate_size` |
| MoE | `num_experts` / `n_routed_experts` / `num_local_experts`; `num_experts_per_tok` / `experts_per_token`; `n_shared_experts`; `moe_intermediate_size`; `first_k_dense_replace` |
| MLA | `kv_lora_rank`, `qk_rope_head_dim`, `qk_nope_head_dim`, `v_head_dim` |
| El tipo de cada capa | `layer_types` (lista por capa), `sliding_window`, `sliding_window_pattern`, y las llaves de cada familia para capas lineales o dispersas (se fijan en la fase 1, con el `config.json` de cada modelo del catálogo abierto) |
| Formato | `quantization_config` (método y bits), `torch_dtype` / `dtype` |
| Contexto | `max_position_embeddings` y parecidas |

Lo que el `config.json` **no trae** son los parámetros totales ni los activos. El lector hace dos cosas:

1. **Los cuenta desde la forma**: por capa, la atención (Q, K, V y O con sus cabezas) más el MLP (denso, o expertos × su tamaño), más la tabla de tokens. Los activos: la atención más los expertos que usa cada token más los compartidos.
2. **Te pide el total de la model card** como cruce. Si lo contado y lo declarado difieren más de ≈ 5 %, lo dice y usa el declarado para la memoria.

Y es honesto con lo que no entiende:

- **Familia no reconocida** (llaves que no conoce, capas que no son de atención, un `auto_map` a código propio): no adivina. Muestra lo que sí leyó, marca lo que falta y te pasa al camino 3 con esos campos ya llenos.
- **Cada campo dice de dónde salió**: «de tu config.json», «contado», «lo pusiste tú» o «supuesto».
- La prueba que lo sostiene: **el conteo reproduce el total publicado de cada modelo del catálogo** dentro de una tolerancia. La familia que no cuadre queda como «no reconocida» en vez de dar un número malo.

### Camino 3: a mano

Los campos de la ficha, cada uno con su explicación y con el valor de un modelo parecido como ejemplo. Para quien tiene un modelo sin `config.json` público o quiere jugar con «¿y si tuviera el doble de expertos?».

### Los casos difíciles, dichos de frente

- **MoE: activos contra totales.** La memoria la mandan los totales; la velocidad, los activos. Decir solo «55B activos» hace creer que el modelo es chico; decir solo «1.1T» hace creer que es lento. La página pone los dos números juntos desde la ficha.
- **Checkpoints que ya vienen cuantizados.** Si el autor publicó en 4 bits, «pasarlo a FP8» no lo mejora y pesa el doble. Se usa **lo que pesa el checkpoint en disco** (un hecho), no bits × parámetros. Y no todo el checkpoint está en 4 bits: suelen quedarse en 16 la tabla de tokens y, en algunos, la atención.
- **KV con MLA.** Lo que se guarda por token depende del **motor de inferencia**, no solo del modelo. vLLM y SGLang guardan el vector comprimido (visto en su código, sección 10); la página dice cuál supuso, y con otro motor usa la cuenta normal, que es el lado seguro.
- **Atención mixta: ya es lo normal en los gigantes.** De los modelos de 1 billón de parámetros o más que se revisaron (1 billón = 10¹², lo que las model cards escriben «1T»), solo Kimi K2 guarda todo el contexto en todas sus capas; los demás mezclan capas (sección 10). Las capas con ventana guardan a lo más la ventana; las lineales, un estado fijo; solo las completas crecen con el contexto. La cuenta ya existe en la calculadora para un caso (`bkvVentana`, para Qwen3.5/3.8) y se generaliza a «grupos de capas».
- **Capas que no sabemos contar.** Si un tipo de capa no tiene su tamaño publicado (pasa hoy con el estado de las capas KDA de Kimi K3), el renglón dice **«sin dato»** y la suma lo deja fuera, avisando que el resultado es un piso.
- **El contexto de 1 millón.** Que el modelo lo acepte no quiere decir que tu servidor lo aguante con varias personas. Es una cuenta aparte (sección 5.2), con su propia fila en el resultado.

## 5. Las cuentas

Cada cuenta sale en la página con su ecuación en símbolos, los números sustituidos y la fuente de cada dato, como hoy. Las fórmulas que ya existen en las calculadoras de IA Privada se usan tal cual; las nuevas se escriben **en el mismo formato de spec** (para que `evaluar()` las corra y la página las muestre igual) en un archivo propio de Arma, cada una con su fuente.

Dos números de la herramienta de sizing aparecen en casi todas: la **eficiencia de la memoria** (`η_m` = 0.7) y la **del cálculo** (`η_c` = 0.5). Son los supuestos de la lección de IA Privada, pensados para modelos de hasta 70B en pocas GPUs. **Para un MoE gigante repartido en 8 GPUs o más no los sostiene ninguna medición pública**, y la única que hay los contradice al escribir (sección 5.3). La página lo dice en cada cuenta que los usa, da el resultado como banda y lo manda al piloto.

Los ejemplos de esta sección son **estimaciones hechas con las fórmulas de hoy y los hechos de la sección 10**, para mostrar de qué tamaño salen las cosas. No son resultados de la app (el motor no existe) y ninguno está medido.

### 5.1 La memoria de los pesos

- Si el formato elegido **está publicado**: `W` = lo que pesa ese checkpoint en disco (un hecho con enlace).
- Si no: `W = (P − E) × bits ÷ 8 + E × 2` (la cuenta de hoy), con los bits efectivos del formato, y la etiqueta «estimado».
- Más el programa que sirve el modelo (2 GB por copia) y el margen que el servidor deja libre (10 %), como hoy.

La página enseña las precisiones lado a lado, con cuál existe publicada. El ejemplo que pidió el usuario, Amazon Ergo, tiene las tres publicadas: **626 GB** en 4 bits (MXFP4, el repositorio por omisión), **1,167 GB** en 8 bits y **2,216 GB** en 16. Kimi K3 solo existe en 4 bits (así se entrenó): **1,561 GB**.

Y el **disco**: lo que pesa el checkpoint, y el doble si lo vas a cuantizar tú.

### 5.2 El KV cache por conversación

Lo que cada conversación ocupa mientras está viva. Ya no es una sola fórmula: **se suma por grupos de capas**, cada grupo con la cuenta de su tipo.

| Tipo de capa | Bytes que guarda, con `N` tokens leídos | Nota |
|---|---|---|
| Completa (GQA) | `2 × g × d × b_kv × N` | La de hoy |
| Con ventana `w` | `2 × g × d × b_kv × min(w, N)` | Deja de crecer al pasar la ventana |
| Comprimida (MLA) | `(r_kv + d_rope) × b_kv × N` | Si el motor guarda el vector comprimido: vLLM y SGLang lo hacen (sección 10) |
| Lineal (estado fijo) | `S` | No crece con el contexto. `S` sale de la model card o del código del motor; si no está publicado, **«sin dato»** |
| Dispersa (elige a qué tokens mirar) | Como la completa o la comprimida, más su índice | Guarda todo igual; lo que ahorra es cómputo (5.4). El tamaño del índice, con fuente o «sin dato» |

`b_kv` son los bytes por número (2 en 16 bits, 1 en FP8). `N` es el contexto que usas.

De ahí salen dos renglones del resultado:

- **Cuántas conversaciones caben**: `b_mem = ⌊(memoria útil − W − programa) ÷ KV(N)⌋`.
- **La tabla del contexto**: lo que pesa **una** conversación a 8 mil, 128 mil tokens y al máximo del modelo, y cuántas caben en cada caso. Es la respuesta a «¿y el millón de contexto?».

**Ejemplo (estimación).** En un DGX B200 (8 GPUs de 180 GB; útiles 1,296 GB con el margen de 10 %):

| Modelo y formato | Pesos | KV por token | Una conversación de 1 millón de tokens | Caben a 8 mil / 128 mil / 1 millón |
|---|---|---|---|---|
| Amazon Ergo, 4 bits | 626 GB | 65.5 KB (solo sus 16 capas globales crecen) | ≈ 66 GB | ≈ 1,000 / 76 / **10** |
| Amazon Ergo, 8 bits | 1,167 GB | igual | ≈ 66 GB | ≈ 200 / 14 / **1** |
| Llama 3.1 405B, FP8 (atención completa en sus 126 capas) | ≈ 406 GB | 516 KB | (su máximo son 131 mil tokens: ≈ 68 GB) | ≈ 210 / 13 / — |
| Kimi K3, 4 bits | 1,561 GB | 27.6 KB (sus 24 capas MLA) + el estado de 69 capas KDA, **sin dato** | ≈ 28 GB + sin dato | **No cabe**: los pesos pasan de la memoria útil |

Dos lecciones que la página debe dejar ver: el mismo modelo en 8 bits en lugar de 4 pasa de 10 conversaciones largas a 1; y un modelo de 2024 con atención completa gasta 8 veces más memoria por token leído que uno de 2026 tres veces más grande.

Con **prefix caching**, el prefijo que comparten las conversaciones se guarda una vez: `KV total = KV(prefijo) + b × KV(lo propio)`.

### 5.3 La velocidad al escribir (decode)

Para escribir un token, la GPU tiene que **leer de su memoria** los pesos que ese token usa y el KV de la conversación. La cuenta de hoy pone ahí el techo:

`t_mem(b) = (W_leído(b) + b × KV(N_m)) ÷ (n × B × η_m)`

con `n` GPUs en la copia, `B` el ancho de banda de cada una y `N_m` el contexto medio.

**Primer cambio: `W_leído(b)` en un MoE.** Con una conversación, se leen solo los activos. Con `b` conversaciones en el mismo paso, cada una despierta sus propios expertos, y entre todas tocan más:

`W_leído(b) = W_fijo + W_expertos × (1 − (1 − k ÷ E)^b)`

donde `W_fijo` es lo que todos usan (atención, expertos compartidos, capas densas), `E` los expertos por capa y `k` los que usa cada token. Supone que los tokens se reparten parejo entre expertos, que **es un supuesto** (el reparto real es disparejo).

**Segundo cambio: los costos fijos por capa.** Con un MoE gigante y una sola conversación, lo que se lee es tan poco que la memoria deja de ser el freno. Mandan los costos que no dependen de los bytes: cada intercambio entre GPUs (`α`), lanzar cada operación, elegir los expertos. La calculadora de tensor parallel ya tiene uno (`2 × L × α`); el paso completo queda:

`t_paso(b) = t_mem(b) + t_fijo` y `tokens/s por conversación = 1 ÷ t_paso`

**Por qué no se puede omitir.** Hay una medición pública para cruzar: NVIDIA reportó **«más de 250 tokens por segundo por usuario»** con DeepSeek-R1 (671B totales, 37B activos) en un DGX B200, con pesos de 4 bits y TensorRT-LLM, y más de 30,000 tokens por segundo en total con muchos usuarios. La fórmula de la memoria sola, con los pesos FP8 de ese modelo, daría ≈ 1,180 tokens por segundo con una conversación; sumando solo el `α` de 10 µs de la lección, ≈ 480. **La cuenta de hoy queda entre ≈ 2 y ≈ 5 veces arriba de lo único medido** (la medición dice «más de 250», y es con otro formato y otro motor, así que la distancia exacta no se conoce). Por eso:

- el resultado es una **banda**: techo (solo los activos, sin costos fijos), esperado (las dos correcciones) y piso (se leen todos los expertos);
- **`t_fijo` no tiene medición propia**: se ajusta en la fase 2 contra las tres mediciones públicas de la sección 10, se etiqueta «ajustado a mediciones de otros, no medido aquí», y si no se logra un ajuste que las reproduzca, la página enseña la medición pública más cercana **en lugar de** un número propio;
- es lo primero de la lista del piloto.

Esto reemplaza el aviso `moe_optimista` de hoy por cuentas con su banda.

### 5.4 Leer el prompt (prefill) y el TTFT

`F_pre = 2 × A × N_p + (la atención, por grupos de capas)` y `t_pre = max(F_pre ÷ (n × F × η_c), lo que tarda la memoria)`

La atención de una capa completa cuesta `2 × q × d × N_p²`: crece con **el cuadrado** del prompt. La de una capa con ventana, `2 × q × d × N_p × w`; la de una lineal crece parejo con el prompt; la de una dispersa, con `N_p × k` (los tokens que elige mirar). Con prompts de una pregunta, el cuadrado casi no se nota. Con cientos de miles de tokens, manda él, y **el tipo de capas decide si son segundos o minutos**.

**Ejemplo (estimación, DGX B200, cómputo en FP8, `η_c` = 0.5):** leer 1 millón de tokens por primera vez tardaría ≈ 21 s con Amazon Ergo (16 capas completas de 64) y ≈ 170 s con DeepSeek-V3 (61 capas completas; su máximo real son 128 mil tokens, donde serían ≈ 3 s). Son cuentas sin medición: van al piloto.

La página lo pinta («de tus X segundos, Y son la atención») y saca lo práctico:

- la primera lectura de un contexto enorme no cumple una meta de TTFT de 2 s en ningún equipo de esta escalera: la página propone separar **la primera lectura** de **las preguntas siguientes** y poner una meta a cada una;
- con prefix caching, la primera se paga una vez y las siguientes solo leen lo nuevo.

El TTFT p95 con fila usa la tanda de siempre (`motor/tanda.mjs`), más el razonamiento si lo hay.

### 5.5 En cuántas GPUs se reparte, y por qué cable

Tres formas de repartir **una copia** del modelo. La página las define antes de usarlas:

| Forma | En llano | Qué cruza el cable | Qué da | Quién lo soporta hoy |
|---|---|---|---|---|
| **Tensor parallel (TP)** | Cada capa se parte entre `n` GPUs, que trabajan juntas en cada token | Dos all-reduce por capa: `2 × L × (α + 2(n−1)÷n × b × h × 2 ÷ B_enl)` (la calculadora de IA Privada) | Memoria y velocidad. `n` tiene que dividir las cabezas | vLLM dentro de un servidor; SGLang también entre servidores (`--tp` cuenta el total) |
| **Pipeline parallel (PP)** | Las primeras capas viven en un servidor y las demás en otro; el token pasa de uno a otro | Una vez por frontera: `(s − 1) × (α_red + b × h × 2 ÷ B_red)` | **Memoria, no velocidad**: cada token sigue pasando por todas las capas, una tras otra | vLLM: TP = GPUs por servidor, PP = servidores (su documentación lo recomienda así) |
| **Expert parallel (EP)** | Los expertos se reparten entre GPUs; cada token viaja a donde están los suyos y regresa (all-to-all) | Dos veces por capa MoE: `2 × L_moe × (α + b × k × h × 2 × (n−1)÷n ÷ B_enl)` | Memoria, y throughput con muchas conversaciones | vLLM (`--enable-expert-parallel`) y SGLang, con DeepEP entre servidores |

`α` es la latencia fija de cada intercambio y `B_enl` el ancho de banda del cable. La lección que la página enseña con estos números: **con una conversación manda la latencia** (cuántos intercambios hay por token × `α`); **con muchas, el ancho de banda**.

**El cable, con lo verificado:** dentro de un DGX B200, cada GPU tiene 1.8 TB/s de NVLink (NVIDIA lo cuenta sumando los dos sentidos); hacia otro servidor, una tarjeta de 400 Gb/s por GPU, es decir 50 GB/s por sentido. Comparando igual con igual, **≈ 18 veces menos**. En el DGX B300 las tarjetas son de 800 Gb/s: ≈ 9 veces menos. En un rack NVL72 las 72 GPUs comparten NVLink: no hay «entre servidores».

Tres reglas honestas:

1. **Solo se ofrecen los repartos de la columna «quién lo soporta hoy»**, con el enlace a su documentación y su fecha. Si el modelo trae receta oficial (vLLM y SGLang las publican para Ergo y Kimi K3), el resultado la enlaza.
2. **Nunca se recomienda menos que el mínimo del fabricante.** Si la receta dice «al menos 8 GPUs de tal tipo» y la cuenta de memoria dice que caben en 4, salen los dos números y se recomienda el del fabricante. (Pasa con Ergo en 4 bits: por memoria cabría, apretado, en 4 B200; la receta de SGLang pide 8.)
3. **El `α` entre servidores y la pérdida de TP por InfiniBand no tienen número oficial.** Entran como supuesto con banda. Un paper de 2025 identifica el all-reduce como el cuello del TP entre servidores (sección 10): sirve para decir por dónde aprieta, no cuánto.

### 5.6 A cuántas personas atiende

`lugares = min(b_mem, b_lat) × copias`: las conversaciones que caben en la memoria y las que escriben a la meta de velocidad, lo que sea menor. Con «no sé cuántas a la vez», la ley de Little las saca de personas y preguntas, como el chat.

### 5.7 Si se cae una GPU

Un gigante es **una sola copia en todas las GPUs**: si una falla, se cae la copia entera (lo que «La escala» ya enseña con NCCL y con la bitácora de vLLM). Así que **N+1 quiere decir otro servidor entero con otra copia**, y la página lo dice con su precio en vez de esconderlo. La alternativa honesta que se muestra: aceptar la caída y medir cuánto tarda en volver (5.8).

### 5.8 Cargarlo

`t_carga = lo que pesa el checkpoint ÷ el tramo más angosto` (los discos, la red de almacenamiento o el PCIe), con los caminos y los números de «El DGX por dentro» («Mueve los datos»). Para un checkpoint de más de 1 TB es parte del diseño: es lo que tarda cada arranque y cada recuperación.

### 5.9 La luz y el calor

No hay cuenta nueva: los kW del equipo de referencia, los amperes, las toneladas de calor y si alcanza el aire o hace falta líquido, con los motores de «La escala» y «La fila de racks».

### 5.10 API, renta o propio

- **API**: tus tokens al mes × el precio por millón, si el modelo está en una API (un hecho del catálogo: Ergo en Bedrock, US$1 de entrada y US$3 de salida; Kimi K3 en la API de Moonshot, US$3 y US$15). Para «Otro», dos campos para que pongas el precio de tu proveedor.
- **Renta**: las GPUs del reparto × el precio por hora × las horas. Los precios de `gpus.json`; lo revisado el 2026-12-09 va de US$5.98 a US$14.38 por hora de B200 según el proveedor.
- **Propio**: la calculadora de TCO de siempre, con el precio del equipo de referencia. Si el equipo no tiene precio público con fuente (hoy: el DGX B300 y los racks NVL72), dice **«sin precio público»** y no suma.

Y un renglón que con los gigantes hay que ver: **lo que te cuesta cada millón de tokens en el servidor propio con tu uso**, al lado del precio de la API. Con pocas conversaciones al día el propio sale mucho más caro por token; es la lección de TCO de la app (el servidor propio se justifica por privacidad, no por precio), y aquí se ve con más fuerza que en ningún otro escalón.

## 6. La escalera arriba del DGX B200 y la regla de selección

### Lo que cambió con los hechos

El supuesto de partida era que un gigante pide un rack con enfriamiento líquido. Lo verificado dice otra cosa:

- **Amazon Ergo cabe en un DGX B200** (el servidor de 8 GPUs que la app ya tiene), en 4 bits con mucho lugar y en 8 bits con poco.
- **Kimi K3, el modelo abierto más grande que se encontró (2.8 billones de parámetros), cabe en un solo DGX B300**: 8 GPUs de 288 GB, 10U, **enfriado por aire**, ≈ 15 kW. Es una caja del mismo tamaño que el DGX B200. La receta de SGLang lo confirma (B300: 1 servidor de 8; B200: 2 de 8).
- **Más de un servidor hace falta cuando**: el modelo solo está en 16 bits o lo quieres así (Ergo en BF16 pide 16 GPUs; Qwen3.8-2.4T pesa 4.9 TB en BF16), quieres muchas conversaciones con contexto largo, quieres N+1, o tienes B200 o H200 y no B300. La receta de vLLM para Kimi K3 lo dice a su modo: «al menos 8» GPUs para arrancar, y varios servidores para producción.

Así que la escalera crece con **un peldaño que casi no cambia el edificio** (el DGX B300) y dos que sí.

### Las configuraciones nuevas

Las ocho salidas de la calculadora se quedan. Dos de ellas ganan configuraciones:

| Salida | Hoy | Se agrega | Requisito que se dice |
|---|---|---|---|
| **La escala** (un servidor de 8 GPUs) | 8 × B200 | **DGX B300** (8 × 288 GB, aire) | Centro de datos o cuarto con ≈ 15 kW y su aire (lo que enseña «La escala») |
| **Varios racks** | Copias de 8 B200, una por servidor | **Una copia en 2 a 8 servidores**, unidos por InfiniBand, con el reparto que soporte el motor (5.5) | Centro de datos, red entre servidores |
| | | **Un rack NVL72** (GB200: 72 GPUs de 186 GB; GB300: 72 de 288 GB), todo por NVLink | Centro de datos con **enfriamiento líquido**, 132 a 142 kW por rack |

Para cada una, el motor prueba la lista corta de repartos de 5.5 y se queda con el más chico que pasa.

### La regla, con sus cambios

Los 7 pasos de la sección 4 del plan de la calculadora se quedan en su orden. Lo que cambia:

1. **¿Los datos pueden salir?** Igual. Si el modelo no está en ninguna API y no pusiste precio, la salida «API» dice «este modelo no se vende por token: solo renta».
2. **Cada escalón con su motor.** De la Jetson al 4U, los motores de hoy, con la ficha del modelo en lugar de un preajuste. Donde esos motores usan eficiencias medidas por modelo (llama.cpp en la Jetson, tu compu y la memoria unificada), se usa la del modelo medido más cercano y **se dice**: «sin medición para tu modelo». De la escala para arriba, `motor/modelo.mjs`.
3. **Filtros duros.** Memoria (con el contexto y las conversaciones que dijiste), metas, N+1 y el lugar, más dos nuevos:
   - **el formato existe**: si pediste un formato que nadie ha publicado, no descarta, pero el resultado lleva el aviso arriba;
   - **el mínimo del fabricante** (5.5, regla 2).
4. **El más chico que pasa.** Igual.
5. **Empate memoria unificada contra workstation.** Igual.
6. **Margen menor de ≈ 20 %.** Igual, y aquí importa: un modelo que cabe con 20 GB libres no deja lugar ni para una conversación larga.
7. **Piloto primero.** Con los gigantes el piloto es **rentado**: qué medir (la banda de 5.3, el TTFT de la primera lectura, el `α` entre servidores, la calidad en el formato elegido), en cuántas GPUs rentadas y cuánto cuesta por hora.

Si **nada pasa** (por ejemplo, 50 conversaciones de 1 millón de tokens), la página lo dice con lo que quedó más cerca y qué soltar primero: el contexto, las conversaciones a la vez o el formato. Y repite la respuesta honesta de «varios racks»: **esto se renta o se contrata**.

## 7. ¿Hace falta otro simulador?

**Decidido por el usuario el 2026-12-09: se hace «El modelo gigante».** La respuesta del plan era: sí, uno, y más chico de lo que parecía. Y no es para «un servidor más potente»: es para lo que ningún simulador de hoy enseña, un solo modelo repartido en muchas GPUs.**

Por qué la respuesta no es «un simulador del rack NVL72»:

- Lo verificado (sección 6) dice que el servidor más chico que corre a los gigantes de hoy, con una copia y pocas conversaciones, es **una caja de 8 GPUs enfriada por aire**: el DGX B200 o el DGX B300. Esa caja ya está en la app, pieza por pieza, en «El DGX por dentro».
- Lo que falta no es hardware, es **lo que pasa adentro al servirlo**. «La escala» reparte un 70B o el 405B en 8 GPUs y enseña la luz, el aire y el radio de la falla. «La fila de racks» sirve 64 réplicas de un 70B, una por GPU, y su red entre servidores «casi no se usa». Ninguno enseña la memoria que se llena con el contexto, los expertos, ni un modelo partido entre dos servidores.

### El simulador que se propone: «El modelo gigante» (el 16)

Sobre escenas que ya existen (como «La workstation» reusó la torre y «La escala» reusó el cuarto), con un panel y un motor nuevos. **Tiene motor continuo**: recibe la ficha del modelo y tus respuestas de «Corre tu modelo».

| Parada | Qué se ve | Qué se aprende |
|---|---|---|
| **1. Una caja** (DGX B200 o B300) | Las 8 GPUs como barras de memoria: los pesos, y encima el KV de cada conversación. Subes el contexto y las conversaciones | La memoria se llena con el contexto, no con el modelo. Qué pasa cuando no cabe la siguiente conversación. 4 bits contra 8 |
| **2. Los expertos** | Cada conversación enciende sus expertos en cada capa. Con una, casi todo está apagado; con 32, casi todo prendido | Por qué un MoE es rápido con uno y no tanto con muchos. La banda de 5.3 y la medición pública al lado |
| **3. Dos cajas** (la escena de «La fila de racks») | El modelo partido en dos servidores: por capas (PP) o repartiendo expertos (EP). Lo que cruza la fibra en cada token | Dos servidores dan memoria, no velocidad. NVLink contra InfiniBand, con una conversación y con muchas |
| **4. Se cae una** | Falla una GPU: se apaga la copia entera, en una caja o en dos | N+1 es otro servidor. Cuánto tarda en volver a cargar 1.5 TB |
| **5. El rack** (el NVL72 de «La escala») | Las 72 GPUs por NVLink, el líquido, los kW | Cuándo se llega aquí: muchas conversaciones largas, 16 bits, o no hay B300 |

Fallas, como en los demás: el contexto que no cabe, el formato que duplica la memoria, el reparto que el motor de inferencia no soporta, el número de GPUs que no divide las cabezas, la fibra a medias (ya existe en la fila), una GPU que se cae.

### Lo que no se propone

- **No un desarme 3D del rack NVL72** pieza por pieza (como el del DGX). Sería el trabajo más grande de todo este plan, y lo verificado dice que no es donde corren estos modelos en una empresa. Queda como **parte B opcional**, a decisión del usuario.
- **No rehacer «El DGX por dentro» para la B300.** Su armado sigue el manual de servicio del DGX B200, y el B300 cambia por dentro (12 fuentes o barra de corriente, tarjetas de red de 800 Gb/s, otros CPUs). Lo que sí: una **tarjeta «El DGX B300: qué cambia»** con los hechos verificados lado a lado, y el B300 como opción en «El modelo gigante» y en los paneles de «La escala» donde solo cambian los números.

### Si no se hace

La calculadora queda completa sin él. El resultado de un gigante enlaza «El DGX por dentro», «La escala» y «La fila de racks» con una línea que dice qué enseña cada uno y qué no.

## 8. Precarga, memoria imprimible, guía e inglés

Todo sigue lo que la calculadora ya hace; aquí va solo lo que cambia.

### El enlace permanente

- Modelo del catálogo: `?m=<id>` más lo que se aparte del típico, como hoy.
- «Otro»: **la ficha va en la URL**, compacta (solo números y un nombre corto). El `config.json` pegado no se guarda ni viaja: se guarda la ficha que salió de él.
- El nombre que escribas es texto: la página lo escapa siempre (la misma prueba con texto malicioso que hizo la fase 6 de la calculadora).

### La precarga a los simuladores

| Si el resultado es… | Va a… | Cómo |
|---|---|---|
| Jetson, tu compu, memoria unificada, workstation, 4U | Los cuatro simuladores con motor continuo, como hoy | Con el modelo **más cercano por parámetros** que ese simulador tenga, y lo dice con tu nombre («tu modelo no está en este simulador: corre X, el más cercano»). Es la decisión 6 de la fase 6 |
| Un servidor de 8 GPUs, varios servidores o un rack | **El simulador nuevo**, «El modelo gigante» (sección 7) | Con tu ficha y tus respuestas en la URL. Nace con motor continuo para recibirlas, abre en la parada que toca (una caja, dos cajas o el rack) y dice lo que redondeó |
| Lo mismo | «El DGX por dentro», «La escala» y «La fila de racks» | Un enlace, sin números: sus textos se llenan en el build |

Mientras el simulador nuevo no exista, el resultado de un gigante enlaza los tres de abajo con una línea honesta: «estos enseñan la caja por dentro, la luz, el aire y lo que se cae; **ninguno enseña la memoria que se llena con el contexto ni un modelo repartido entre servidores**».

### La memoria de cálculo

La misma página imprimible, con cuatro bloques nuevos:

1. **La ficha del modelo**, cada campo con su origen: el hecho del catálogo con enlace y fecha, «de tu config.json», «contado desde la forma», «lo pusiste tú».
2. **Las precisiones lado a lado** y la tabla del contexto (sección 5.2).
3. **El reparto**: cuántas GPUs, de qué forma, por qué cable y qué motor de inferencia lo soporta.
4. **Los supuestos que más mueven el resultado**, en orden: `η_m` y `η_c`, el reparto parejo entre expertos, el `α` entre servidores, lo que guarda el motor con MLA.

Y el pie de siempre: la fecha de los datos, el BUILD, el día y el enlace permanente.

### La guía

`/calculadora/guia/` ya lee la misma consulta. Gana el camino del modelo:

- **Las partes de referencia**: el servidor del escalón, con su precio y su fecha; donde no hay precio público con fuente, lo dice.
- **El índice de lo verificado**: «Ármalo» de «El DGX por dentro», «Ármala» de «La fila de racks», la estación de vLLM del Dojo, y la documentación del fabricante sobre servir en varias GPUs y en varios servidores, cada una «vigente al» su fecha.
- **Las pruebas de aceptación con tus números** (nuevas):

| Prueba | Umbral | La calculadora espera |
|---|---|---|
| Arranca y carga el modelo | El tiempo que tú toleres | La cuenta 5.8 |
| Caben tus conversaciones con tu contexto | Sin errores de memoria ni conversaciones expulsadas, con `b` a la vez | `b_mem` de 5.2 |
| Tokens por segundo con 1 y con `b` a la vez | Tu meta | La banda de 5.3 (techo, esperado, piso) |
| TTFT de la primera lectura del contexto largo, y de las siguientes | Tu meta | 5.4, con y sin prefix caching |
| El cable entre servidores | — | El `α` y el ancho de banda medidos contra los supuestos de 5.5 |
| Tumbar una GPU | Que vuelva en el tiempo que toleres | 5.7 y 5.8: se cae la copia entera |
| El examen de calidad en el formato elegido | El tuyo | Sin cuenta: la calidad no tiene fórmula |
| La luz | Los circuitos o las PDU del escalón | Lo de hoy. Con líquido: «lo recibe el centro de datos», fuera de la guía |

### El inglés

Va en cada fase: `tools/idiomas.mjs` ya hace fallar el build si `en.json` no tiene las mismas llaves. Los nombres de los modelos no se traducen; las etiquetas de los hechos nuevos van en `en-datos.json`. La página en inglés se llama «Run Your Model».

## 9. Técnica

- **Datos nuevos, en archivos propios de Arma** (como `vision.json`), cada número un `hecho` con fuente y fecha:
  - `content/calculadora/modelos.json`: el catálogo de fichas.
  - `content/calculadora/gigantes.json`: los equipos arriba del DGX B200, los cables entre servidores y **qué reparto soporta cada motor de inferencia**.
  - `content/calculadora/calc/`: las specs nuevas (el KV según la atención, lo que lee un MoE con `b` conversaciones, PP y EP), en el formato de las calculadoras de IA Privada.
- **`motor/ficha.mjs`** (sin DOM): lee un `config.json`, cuenta los parámetros y devuelve la ficha con el origen de cada campo.
- **`motor/modelo.mjs`** (sin DOM): las cuentas de la sección 5 para una ficha y un equipo. Evalúa una spec de sizing **extendida**: la de IA Privada sin el tope de 8 GPUs y con las tres generalizaciones (atención, MoE con `b`, reparto).
  - **La prueba que la amarra**: donde las dos aplican (atención normal, hasta 8 GPUs, una conversación en un MoE), la extendida da **exactamente** lo mismo que la de IA Privada. Así, Qwen3 32B o el 405B por «Corre tu modelo» dan el mismo servidor que por la calculadora de tareas.
- **`motor/dimensionar.mjs`** gana el camino `modelo`, como ya tiene visión, audio y LoRA: la misma regla de 7 pasos, con los escalones evaluados por `modelo.mjs` y los motores de cada escalón donde hay medición.
- **La página**: `paginaModelo()` en `tools/build.mjs` y `site/modelo.js`; la vista del resultado es la de la calculadora, el cálculo va en el mismo Worker. El build hornea el catálogo en `tablas.json`. El service worker guarda la página y sus módulos; los scripts salen de `/v/<BUILD>/`, como desde la fase 8.
- **El `config.json` pegado**: se lee con `JSON.parse` dentro de un `try`, con un tope de tamaño, y todo lo que salga de él se pinta como texto.
- **Pruebas** (`tools/prueba.mjs` y `tools/check.mjs --solo modelo`): el conteo contra el total publicado de cada modelo; la igualdad con la calculadora de tareas; un caso por escalón (del modelo chico en la Jetson al gigante que pide el rack); el que no cabe en nada; la vista en es y en sin `undefined`, `NaN` ni marcadores; los anchos a 375, 768 y 1024; sin JS; el enlace permanente con un modelo a mano.

## 10. Los hechos, verificados el 2026-12-09

Dos subagentes revisaron la web ese día (uno los modelos, otro los equipos y el software), abriendo el `config.json`, la model card y la API de Hugging Face de cada repositorio, y las páginas de NVIDIA, vLLM y SGLang. En la sesión que escribió el plan se volvieron a buscar los dos datos que más lo mueven (el repositorio de Ergo con sus 626 GB, y el DGX B300 de 10U con 8 × 288 GB), y coinciden.

**Esto es la base del plan, no los datos de la app.** La fase 1 vuelve a abrir cada página y escribe cada número como `hecho`, con su enlace y su fecha, antes de que exista un motor.

### Correcciones a lo que se creía al empezar

| Se creía | Lo verificado |
|---|---|
| Kimi K3 pesa ≈ 1.4 TB | **1,561 GB** (1.56 TB). «1.4» solo es cierto en TiB |
| Kimi K3 y K3.1 Pro salieron el 2026-07-27 | Solo K3. **K3.1 Pro es otro repositorio**, del 2026-11-02, con otra atención en 24 de sus capas |
| La precisión nativa de Ergo no se conocía | El repositorio por omisión es **MXFP4, 626 GB**. Su card lo declara cuantizado desde el de 16 bits (no dice que se entrenara así, a diferencia de Kimi K3). También hay MXFP8 (1,167 GB) y BF16 (2,216 GB) |
| Ergo en 8 bits «apenas cabe» en un DGX B200 | Cabe (≈ 127 GB libres), y **en 4 bits cabe con ≈ 670 GB libres** |
| Kimi K3 pide dos servidores o un rack NVL72 | **Cabe en un DGX B300**, de 8 GPUs y enfriado por aire. Con B200 sí son dos servidores |
| El HGX B300 quizá tiene 16 GPUs | **8 GPUs** de 288 GB. «NVL16» es un nombre de producto, no 16 GPUs |
| GB200 NVL72: GPUs de ≈ 180 GB, rack de ≈ 120 kW | **186 GB por GPU** (13.4 TB). Supermicro da **132 kW** para su rack. La app tiene hoy 120 kW (de la guía del DGX GB200) en «La escala»: la fase 1 revisa cuál se queda |
| GB300 NVL72: 135 kW | La arquitectura de referencia de NVIDIA dice **hasta 142 kW**. La app tiene 135 kW (de Lenovo): se revisa igual |
| Kimi K2 se sirve en 16 H100 | La guía de Moonshot dice **16 H200** (o H20) como unidad mínima en FP8 |

### Los modelos (el catálogo propuesto)

Los 7 de hoy se quedan. Se proponen 12 más: los gigantes por los que la gente pregunta y peldaños intermedios. «Totales / activos» en miles de millones (B) o billones (T, 10¹²), como en las model cards.

| Modelo (repositorio en Hugging Face) | Totales / activos | Capas / ancho / cabezas | Expertos (por token) | Atención | Formato publicado y peso | Contexto | Licencia |
|---|---|---|---|---|---|---|---|
| gpt-oss-20b (`openai/gpt-oss-20b`) | 21B / 3.6B | 24 / 2,880 / 64 | 32 (4) | Alterna ventana de 128 y completa | MXFP4, 13.8 GB | 131,072 | Apache-2.0 |
| gpt-oss-120b (`openai/gpt-oss-120b`) | 117B / 5.1B | 36 / 2,880 / 64 | 128 (4) | Igual | MXFP4 en los expertos, el resto en 16 bits: 65.3 GB | 131,072 | Apache-2.0 |
| MiniMax-M2 (`MiniMaxAI/MiniMax-M2`) | 230B / 10B | 62 / 3,072 / 48 | 256 (8) | Completa | FP8, 230.2 GB | 196,608 | MIT modificada |
| Qwen3 235B-A22B (`Qwen/Qwen3-235B-A22B`) | 235B / 22B | 94 / 4,096 / 64 | 128 (8) | Completa | BF16, 470.2 GB | 32,768 (131,072 con YaRN) | Apache-2.0 |
| DeepSeek-V3 y R1 (`deepseek-ai/DeepSeek-V3`, `DeepSeek-R1`) | 671B / 37B | 61 / 7,168 / 128 | 256 (8) + 1 compartido | MLA (512 + 64) | FP8, 688.6 GB | 128 mil | R1: MIT. V3: la card no trae etiqueta; falta leer su archivo de licencia |
| GLM-5 (`zai-org/GLM-5`) | 744B / 40B | 78 / 6,144 / 64 | 256 (8) + 1 | MLA con atención dispersa | BF16, 1,508 GB (GLM-5.3 existe en FP8, 755.7 GB, sin activos publicados) | 202,752 | MIT |
| Kimi K2 (`moonshotai/Kimi-K2-Instruct-0905`) | 1T / 32B | 61 / 7,168 / 64 | 384 (8) + 1 | MLA (512 + 64) | FP8, 1,029 GB | 262,144 | MIT modificada |
| Mistral Large 4 (`mistralai/Mistral-Large-4-1T-A52B`) | ≈ 1T / 52B | 72 / 6,144 / 64 | 128 (4) + 1 | MLA con índice en las 72 capas | FP8, 1,061 GB | 1,048,576 | Propia; dar el modelo como servicio pide licencia comercial |
| **Amazon Ergo** (`Amazon-FMR/Ergo`) | 1.1T / 55B | 64 / 8,192 / 64 (8 juegos de K y V, de 128) | 256 (8) + 1; 1 capa densa | 48 capas con ventana de 512 y 16 completas | MXFP4 626.1 GB; MXFP8 1,167 GB; BF16 2,216 GB | 1,048,576 (salida 131,072) | Amazon Ergo Open-Weights License: uso comercial permitido; quien lo venda como servicio y pase de US$20 M en 12 meses necesita acuerdo |
| DeepSeek-V4-Pro (`deepseek-ai/DeepSeek-V4-Pro`) | 1.6T / 49B | 61 / 7,168 / 128 | 384 (6) + 1 | Mixta con compresión; su card dice ≈ 10 % del KV de V3.2 a 1 millón | Expertos en 4 bits y el resto en FP8: 864.7 GB | 1,048,576 | MIT |
| Qwen3.8 2.4T-A95B (`Qwen/Qwen3.8-2.4T-A95B`) | 2.4T / 95B | 92 / 8,192 / 64 | 512 (10) + 1 | 69 capas lineales (Gated DeltaNet) y 23 completas | BF16, 4,892 GB; hay repositorio FP8 (falta leer su peso) | 262,144 (hasta ≈ 1 millón) | Qwen3.8-Max License (falta leerla) |
| **Kimi K3** (`moonshotai/Kimi-K3`) | 2.8T / 104B | 93 / 7,168 / 96 | 896 (16) + 2; 1 capa densa | 69 capas lineales (KDA) y 24 MLA (512 + 64) | MXFP4 nativo (se entrenó así), 1,561 GB | 1,048,576 | Kimi K3 License: tipo MIT, con la misma cláusula de US$20 M |

Quedan anotados para una segunda tanda: Kimi K3.1 Pro, DeepSeek-V3.2, GLM-5.3, Qwen3.5 397B-A17B, Llama 4 Maverick (su repositorio pide permiso), MiniMax-M3, Mistral Large 3, MiMo-V2.6-Pro y Beam 1.0. **Llama 4 Behemoth no está publicado.** Mistral Large 2 es de pesos abiertos pero solo para investigación: si entra, lleva el aviso.

Precios por API encontrados en fuente primaria: Ergo en Bedrock, US$1.00 de entrada y US$3.00 de salida por millón (perfil global; US$1.10 y US$3.30 en el de Estados Unidos); Kimi K3 en la API de Moonshot, US$3.00 y US$15.00. El de K3.1 Pro no salió en fuente primaria.

### Lo que guarda cada motor con MLA

- **vLLM**: un solo vector por token y por capa, de `kv_lora_rank + qk_rope_head_dim` (576 en DeepSeek-V3), con una sola «cabeza» de KV. Está en su código (`mla_attention.py`).
- **SGLang**: lo mismo (`MLATokenToKVPool` en `memory_pool.py`).
- **Kimi K3**: los dos motores llevan aparte el KV de las capas MLA y el estado de las capas KDA. **El tamaño de ese estado no se encontró**: es el «sin dato» de la sección 5.2.

### Los equipos arriba de lo que la app ya tiene

| Equipo | Lo verificado | Fuente |
|---|---|---|
| DGX B200 | 8 × B200, 1,440 GB, 10U, 14.3 kW, aire, NVLink 14.4 TB/s en total, 8 tarjetas de 400 Gb/s | Guía de usuario del DGX B200 (ya son hechos de la app) |
| **DGX B300** | 8 × B300, **8 × 288 GB = 2.3 TB**, 10U, 14.5 kW de consumo y 15 kW de máximo, aire, 12 fuentes o barra de corriente, 8 tarjetas de 800 Gb/s. NVIDIA dice «Shipping Now» | Guía de usuario del DGX B300. Su página de producto dice «2.1 TB» (son los mismos 2,304 GB contados en TiB) |
| GB200 NVL72 | 72 GPUs y 36 CPUs Grace, 13.4 TB (186 GB por GPU), NVLink de 130 TB/s, líquido; el rack de Supermicro, 132 kW | Páginas de NVIDIA y de Supermicro |
| GB300 NVL72 | 72 GPUs Blackwell Ultra, 20 TB (la página en español dice 21), 18 bandejas de 4 GPUs, 9 bandejas de NVLink, hasta 142 kW, líquido | Página de NVIDIA y su arquitectura de referencia |
| Vera Rubin NVL72 | 72 GPUs de 288 GB, 20.7 TB. NVIDIA dijo el 2026-11-17 que ya la envía en volumen. Potencia del rack: no encontrada en NVIDIA | Página de NVIDIA y su nota de prensa |
| AMD | MI355X: 288 GB (ya está en `gpus.json`). MI455X: 432 GB; el rack Helios, 72 GPUs y 31 TB. SGLang lista 8 MI355X para Kimi K3 | Páginas de AMD (algunas solo se leyeron como extracto de búsqueda) |

**Sin dato, y hace falta:** el ancho de banda de memoria de la B300 (NVIDIA no lo publica para el DGX; del rack GB300 sale 8 TB/s por GPU, igual que la B200), sus TFLOPS densos (no se buscaron: es de la fase 1; sin ellos no hay prefill en el DGX B300, y si NVIDIA no los publica se usan los de la B200 como piso, dicho en la cuenta), un precio público del DGX B300 (solo cifras de revendedores sin verificar) y un precio oficial de los racks NVL72 (no existe; solo estimaciones de terceros, que no se usan).

### El software y lo medido por otros

- **vLLM**: tensor parallel dentro del servidor y pipeline parallel entre servidores («TP = GPUs por nodo, PP = nodos»), con Ray; expert parallel con `--enable-expert-parallel`. **SGLang**: tensor parallel contando las GPUs de todos los servidores (`--tp 16 --nnodes 2`), y expert parallel.
- **Recetas oficiales por modelo**: las de vLLM y SGLang para Ergo y para Kimi K3, con el mínimo de GPUs por tipo. Se enlazan desde el resultado.
- **Mediciones públicas** (para cruzar la banda de la sección 5.3, nunca como dato de la app):
  - DeepSeek-R1 en un DGX B200: más de 250 tokens/s por usuario con uno solo, más de 30,000 tokens/s en total (NVIDIA, 2025-03-18, pesos de 4 bits, TensorRT-LLM).
  - DeepSeek en 96 H100 con SGLang: 52.3 mil tokens/s de entrada y 22.3 mil de salida por servidor, con prompts de 2,000 tokens (solo se leyó el extracto).
  - Kimi K2 en 128 H200 con SGLang: 224 mil tokens/s leyendo y 288 mil escribiendo en total.
- **Renta, por GPU y hora** (páginas de cada proveedor): B200 de US$5.98 a US$8.99 en RunPod, US$7.69 a US$7.99 en Lambda, US$14.38 en CoreWeave; H200 de US$3.59 a US$8.14. El GB200 NVL72 se renta en CoreWeave por instancias de 4 GPUs (US$13.77 por GPU), no por rack.

### Lo que habría que agregar a los datos de Sensei

`gpus.json` y `equipos.json` son de Sensei y este plan no los toca. Mientras no cambien, lo nuevo vive como `hechos` en `content/calculadora/gigantes.json`. Para que deje de estar en dos lugares, a Sensei le faltaría:

- **En `gpus.json`**: la **B300** (288 GB; el ancho de banda y los TFLOPS, cuando tengan fuente; su NVLink; renta si alguien la publica); la B200 de los racks GB200 (186 GB, distinta de la de 180 GB del HGX); la GPU Rubin (288 GB); y, si se quiere el camino de AMD, la MI455X (432 GB).
- **En `equipos.json`**: el **DGX B300** (sin precio público por ahora) y los racks GB200 y GB300 NVL72 (sin precio oficial).
- **Renta de la B200**: `gpus.json` ya tiene tres precios; el más bajo revisado hoy (US$5.98, RunPod «community») no está.

## 11. Fases

Cada fase cabe en una sesión con Claude Code (dentro del límite de 5 horas), va en su propia sesión, una tras otra, lleva su inglés y se publica (merge a `main` + push, con el BUILD verificado en vivo). Los datos se revisan antes de escribir un motor.

| Fase | Qué | Termina cuando |
|---|---|---|
| 1 | **Los datos y el lector.** `modelos.json` (los 7 de hoy + los 12 nuevos) y `gigantes.json` (DGX B300, varios servidores, NVL72, los cables, lo que soporta cada motor, las recetas y las mediciones públicas), con revisores en paralelo abriendo cada página. `motor/ficha.mjs`: leer un `config.json` y contar parámetros | Cada número es un `hecho` con fuente y fecha, o dice «sin dato». **El conteo reproduce el total publicado de cada modelo del catálogo** dentro de la tolerancia; la familia que no cuadre queda como «no reconocida». Se publica sin página (cambia `tablas.json` y el BUILD) |
| 2 | **El motor.** Las specs nuevas (KV por grupos de capas, lo que lee un MoE, los costos fijos, PP y EP), `motor/modelo.mjs`, el camino `modelo` en `dimensionar.mjs` y las configuraciones nuevas de la escalera | Qwen3 32B y el 405B dan **lo mismo** que por la calculadora de tareas. Un caso por escalón. Ergo sale en un DGX B200 y Kimi K3 en un DGX B300, nunca por debajo del mínimo de su receta. La banda de 5.3 contiene las mediciones públicas, o la página enseña la medición en lugar de la cuenta. Se publica sin página |
| 3 | **La página `/calculadora/tu-modelo/`** (y en inglés): el catálogo, pegar el `config.json`, a mano; las preguntas; el resultado con la vista de la calculadora; la tabla del contexto; «API / renta»; la memoria imprimible; el enlace permanente; las dos puertas | **Se publica: aquí ya es útil.** Se usa completa en el teléfono y sin conexión. Los enlaces a «El DGX por dentro», «La escala» y «La fila de racks» dicen qué enseña cada uno y qué no |
| 4 | **La guía y la precarga.** El camino del modelo en `/calculadora/guia/` con sus pruebas de aceptación; la precarga a los cuatro simuladores de hoy con el modelo más cercano; la tarjeta «El DGX B300: qué cambia» | Cada enlace vivo, cada prueba con tus números. Un modelo chico de «Corre tu modelo» abre su simulador con lo redondeado dicho |
| 5 | **El simulador «El modelo gigante»** (el 16), sobre las escenas de «El DGX por dentro», «La fila de racks» y «La escala»: las cinco paradas, sus fallas y la precarga desde la página | Abre con tu ficha y da los mismos números que la calculadora (una prueba lo fija, como en visión). Si sale tan grande como el DGX, las paradas 3 a 5 pasan a una parte B |
| 6 | **Revisión final de hechos y de textos** (es y en), como la fase 8 de la calculadora | Cada hecho vuelto a abrir; los pendientes de las fases 1 a 5 cerrados o anotados |

Fuera del plan, y solo si el usuario la pide después: **el rack NVL72 por dentro**, pieza por pieza (dos sesiones, como «El DGX por dentro»).

**Si se corta después de la fase 3**, queda la calculadora por modelo completa, con su memoria imprimible, y sin simulador propio para los gigantes. **Si se corta después de la fase 4**, queda además con guía y precarga. La fase 5 es la única que construye una escena.

## 12. Decisiones y preguntas abiertas

### Tomadas en este plan (se pueden cambiar)

1. **Página aparte con la misma maquinaria**, no una tarea más en `/calculadora/`.
2. **El `config.json` se pega; la app no va a buscarlo.** Sigue funcionando sin conexión y no manda a ningún lado el nombre de tu modelo.
3. **Los formatos que nadie ha publicado se pueden elegir, con aviso.** No se esconden: «¿y si lo cuantizo?» es una pregunta legítima.
4. **Las fórmulas nuevas van como specs propias de Arma**, amarradas con una prueba a las de IA Privada donde se traslapan. No se edita lo de IA Privada.
5. **Nunca por debajo del mínimo del fabricante**, y se enseñan los dos números.
6. **La velocidad de un MoE gigante sale como banda cruzada con mediciones públicas**, no como un número.
7. **Lo que no tiene fuente dice «sin dato» o «sin precio público»** y no entra a las sumas.
8. **El simulador nuevo reusa escenas**; el desarme del NVL72 no entra.

### Tomadas por el usuario (2026-12-09)

- **El simulador: «El modelo gigante»**, sobre escenas que ya existen (la opción b). Es la fase 5. El rack NVL72 por dentro no entra.

### Para el usuario

1. **El nombre**: «Corre tu modelo» en `/calculadora/tu-modelo/`, y «Run Your Model» en inglés. ¿Así, o prefieres la frase larga («Quiero ejecutar esta LLM en mi propio servidor») como título?
2. ~~**El simulador**~~ **Decidido (2026-12-09): «El modelo gigante».**
3. **¿El simulador nuevo es gratis** (como «El DGX por dentro» y «La fila de racks») o de los de pago, cuando haya cobro?
4. **El catálogo**: ¿los 12 propuestos, o hay alguno que quieras a fuerza o que sobre? ¿Entran los que tienen licencia restringida, con su aviso?
5. **AMD**: `gpus.json` ya tiene la MI355X de 288 GB, y SGLang la lista para Kimi K3. ¿Sale como una línea en el resultado («también cabría en 8 MI355X, sin medición en la app») o se queda fuera?
6. **Los datos de Sensei**: ¿se abre una sesión corta en Sensei para agregar la B300 y los racks a `gpus.json` y `equipos.json` antes de la fase 2, o se quedan como hechos de Arma hasta la revisión final?
7. **Un botón «traer de Hugging Face»** (opcional, pediría conexión y mandaría el nombre del modelo a huggingface.co): hoy está fuera. ¿Lo quieres como mejora después?

### Respuestas del usuario (2026-12-09)

1. **El nombre**: «Corre tu modelo», en `/calculadora/tu-modelo/` («Run Your Model» en inglés).
2. **El simulador**: (b), «El modelo gigante» sobre escenas que ya existen. El rack NVL72 por dentro no entra.
3. **El simulador nuevo es de pago** cuando haya cobro (a diferencia de «El DGX por dentro» y «La fila de racks»).
4. **El catálogo**: los 12 propuestos, con los de licencia restringida incluidos y su aviso.
5. a 7. Sin respuesta explícita; se toman por omisión: **AMD** sale como una línea en el resultado («también cabría en 8 MI355X, sin medición en la app»); **la B300 y los racks** quedan como hechos de Arma (no se edita Sensei) hasta la revisión final; **el botón «traer de Hugging Face»** queda fuera, como mejora posible después.

### Fuera de alcance

- **La calidad del modelo** y la que se pierde al cuantizar: no tiene fórmula; es el examen del piloto.
- **Afinar o entrenar** un gigante.
- **La configuración exacta del software** (los flags de vLLM o SGLang): se enlaza la receta oficial «vigente al» su fecha; no se copia.
- **Separar el prefill del decode en servidores distintos** (lo que hacen NVIDIA Dynamo y SGLang a gran escala): se nombra como lo que hace quien sirve a miles; no se dimensiona.
- **Varios modelos en el mismo servidor.**
- **Vera Rubin y el rack Helios de AMD** como escalones: sin potencia o sin fecha firme en fuente oficial.
- **Un precio para lo que no lo publica** (DGX B300, racks NVL72).
- **Voz en tiempo real y entrenar desde cero**, como en la calculadora.

## Fase 1: lo que quedó

Hecha y publicada el 2026-12-09: los datos de «Corre tu modelo» y el lector de `config.json`. Va **sin página**: cambia `tablas.json` (lleva una llave nueva, `tu_modelo`) y el BUILD. Main `0795955`, BUILD `5da5d8918a59`, verificado en vivo en `/sw.js`. El service worker guarda `motor/ficha.mjs`, y la calculadora de hoy carga igual desde `/v/5da5d8918a59/`.

**Lo que existe**

- **`motor/ficha.mjs`** lee un `config.json` y da la ficha del modelo. Corre en el navegador (no usa `node:` ni el DOM) y no sabe nada de la app.
  - Lo que lee:
    - la familia (`model_type`);
    - los campos de siempre (capas, ancho, cabezas, KV, cabeza, vocabulario, intermedio, contexto, tablas atadas), cada uno con su origen: `config`, `contado` o `supuesto`;
    - el formato de los pesos (`quantization_config`).
  - Lo que cuenta:
    - los parámetros totales (P), los activos por token (A) y los de los expertos (E);
    - las partes;
    - el MoE: expertos, activos, compartidos, router y el MoE «latente» de Kimi K3;
    - los **grupos de KV por tipo de capa**, que la fase 2 usa para la memoria. Tipos: `completa`, `ventana` (con su `w`), `mla` (con `r` y `rope`), `dispersa`, `gated_deltanet`, `kda` y `comprimida_N`.
  - Reconoce 20 valores de `model_type` con 13 recetas de conteo:
    - densas con GQA: Llama, Mistral, Qwen2 y Qwen3;
    - MoE: Qwen3-MoE, Qwen3.5/3.6/3.8 (texto y MoE), gpt-oss, MiniMax-M2;
    - los gigantes: DeepSeek-V3 (también Kimi K2), GLM-5, Mistral Large 4, Amazon Ergo, DeepSeek-V4, Kimi K3 (también `kimi_linear`).
  - Si la familia no está en la lista, o falta un dato de su receta, dice **«no reconocida»** con su porqué (`familia_desconocida`, `sin_model_type`, `faltan_campos`) y no da un total. Los campos que sí leyó quedan visibles.
  - Si el `config.json` trae `auto_map` (código propio del autor), lo avisa.
  - Con un total declarado, cruza los dos. Si difieren más de 5 % (`TOLERANCIA`), usa el declarado y avisa `no_cuadra_con_la_card`.
  - Errores de lectura: `vacio`, `grande` (más de 200 KB), `json` y `no_objeto`.
- **`content/calculadora/modelos.json`**: los 19 modelos, los 7 de la calculadora de tareas (`en_calculadora`) y los 12 nuevos, con **165 hechos**. Cada modelo tiene:
  - su `config.json` copiado sin cambios en `content/calculadora/configs/<id>.json` (92 KB en total);
  - el total y los activos que declara su model card, más el conteo del checkpoint (la suma de los tensores de sus `.safetensors`);
  - lo que pesa cada formato publicado por su autor, con cuál es el nativo;
  - el contexto, la licencia (y si tiene condiciones), el precio por API cuando existe, y la fecha de publicación.
- **`content/calculadora/gigantes.json`** (92 hechos):
  - 7 equipos:
    - DGX B200 y DGX B300 (escalón «La escala»);
    - varios DGX B200 o B300 unidos por InfiniBand, una copia en 2 a 8 servidores;
    - los racks GB200 y GB300 NVL72;
    - la línea de AMD con 8 MI355X.
    - En cada campo de un equipo, el primer número del hecho ya está en la unidad del campo: GB, GB/s, TFLOPS, Gb/s o kW.
  - 3 cables: NVLink 14,400 Gb/s con los dos sentidos sumados, ConnectX-7 de 400 y ConnectX-8 de 800.
  - Lo que hace cada motor:
    - vLLM: TP por servidor y PP entre servidores, o TP entre servidores en sus recetas; el lanzador; EP; KV en FP8; MLA de 576.
    - SGLang: TP entre servidores, EP con DeepEP, MLA de 576.
  - 15 recetas oficiales con el mínimo de GPUs por tipo.
  - 8 mediciones públicas.
  - La renta por GPU y hora: B200, H200, GB200 y B300.
  - 28 renglones de «sin dato».
- **`tools/datos.mjs` → `datosTuModelo`** resuelve los dos archivos contra sus hechos. Lee cada `config.json` del catálogo con el mismo `motor/ficha.mjs` que usará quien pegue el suyo. **El build falla** si un modelo del catálogo no se reconoce. Lo hornea en `tablas.json` → `tu_modelo` (`modelos[]` con su ficha, y `gigantes`).
- **`tools/build.mjs`**: `modelos.json` y `gigantes.json` entran a `revisarHechos`: id, valor, fuente https, `revisado` y sin ids repetidos.
- **Pruebas** (`tools/prueba.mjs`, sección «"Corre tu modelo", fase 1»):
  - los 19 totales contra la card y el checkpoint;
  - los activos;
  - los 4 preajustes de `sizing.json`, que dan la misma forma;
  - los grupos de KV de los modelos con atención mixta;
  - los formatos, la licencia y el contexto de cada uno;
  - los errores de lectura, una familia desconocida y un config al que le falta un dato;
  - los equipos, cables, recetas, motores, mediciones y renta de `gigantes.json`.
- **Check en el navegador** (`tools/check.mjs --solo modelo`): en `/calculadora/` y `/en/calculadora/` importa `motor/ficha.mjs` desde `/v/<BUILD>/` y vuelve a leer los 19 `config.json`. Revisa que P y A sean los horneados, que un JSON roto dé `json`, que una familia desconocida no dé total, y que exista `dgx_b300`.

**El conteo, modelo por modelo** (lo que da `ficha.mjs` contra la card y el checkpoint):

| Modelo | Cuenta | Card | Checkpoint |
|---|---|---|---|
| Llama 3.1 8B | 8.03 B | — | 8.03 B (Hugging Face) |
| Qwen3.5 9B | 8.95 B | 9B | 8.95 B (sin la torre de visión) |
| Qwen3.8 27B | 26.90 B | 27B | 26.90 B (sin la torre de visión) |
| Qwen3 30B-A3B | 30.53 B | 30.5B | 30.53 B |
| Qwen3 32B | 32.76 B | 32.8B | 32.76 B |
| Llama 3.3 70B | 70.55 B | — | 70.55 B |
| Llama 3.1 405B | 405.85 B | — | 405.85 B |
| gpt-oss-20b | 20.91 B | 21B | 20.91 B |
| gpt-oss-120b | 116.79 B | 117B | 116.83 B |
| MiniMax-M2 | 228.69 B | 230B | 228.69 B |
| Qwen3 235B-A22B | 235.09 B | 235B | 235.09 B |
| DeepSeek-V3 / R1 | 671.03 B | 671B | 671.03 B |
| GLM-5 | 743.91 B | 744B | 743.91 B |
| Kimi K2-0905 | 1,026.4 B | 1T | 1,026.4 B |
| Mistral Large 4 | 1,050.1 B | «~1T» | 1,049.4 B |
| Amazon Ergo | 1,105.4 B | 1.1T | 1,105.4 B |
| DeepSeek-V4-Pro | 1,572.9 B | 1.6T | 1,573.0 B |
| Qwen3.8 2.4T | 2,419.8 B | 2.4T | 2,419.8 B |
| Kimi K3 | 2,779.5 B | 2.8T | 2,779.5 B |

**Decisiones tomadas sin preguntar**

1. **La referencia exacta es el checkpoint, no la card.** Las cards redondean («1T», «~1T»). El cruce de `datosTuModelo` se hace contra la suma de los tensores. Contra la card, la prueba pide 5 %, o el doble si la card misma es aproximada (`aprox: true`). Solo Mistral Large 4 lo es: «~1T» contra 1.05 billones, un 5.0 % de diferencia.
2. **Qué no se cuenta:**
   - las capas de predicción de varios tokens (MTP / `nextn`);
   - las torres de visión;
   - las normas, que son despreciables;
   - las escalas de la cuantización.

   Los pesos empacados de 4 bits (U8/I8) cuentan 2 por byte. Así cuadran las cards que se fijaron.
3. **Los activos tienen tres convenciones**, y la prueba acepta cualquiera dentro de 5 %:
   - con las dos tablas de tokens: DeepSeek y los 52B de Mistral;
   - sin la de entrada: gpt-oss;
   - sin ninguna: MiniMax y los 49B de Mistral.

   `ficha.mjs` da siempre A con las dos tablas: es lo que lee la GPU en cada token.
4. **Formatos: solo los que publica el autor** del modelo, en su organización de Hugging Face (las cuantizaciones de terceros no entran). El nativo es el del repositorio principal. Lo que pesa cada uno es la suma de sus `.safetensors` de la raíz, sin subcarpetas, porque gpt-oss trae una copia en `original/`.
5. **Llama**: los repositorios de Meta piden permiso para abrirlos, así que los `config.json` son las copias públicas de unsloth (misma arquitectura). Para el 405B es la de `bnb-4bit`, con su `quantization_config`, y el lector lo lee como 4 bits. El total viene de la API de Hugging Face sobre el repositorio de Meta.
6. **Una sola tarifa de API por modelo**, y las otras van en la nota:
   - Ergo: Bedrock, perfil global (US$1.00 / US$3.00);
   - DeepSeek-V4-Pro: la tarifa pico (US$1.32 / US$3.96);
   - Qwen3.8 2.4T: Qwen3.8-Max internacional (US$2 / US$6).

   Sin precio vigente: MiniMax-M2, Kimi K2-0905, DeepSeek-V3/R1 (salieron de la API) y gpt-oss (OpenAI no lo vende).
7. **Licencias con condiciones** (`licencia_condiciones`): Llama, MiniMax-M2, DeepSeek-V3, Kimi K2, Mistral Large 4, Ergo, Qwen3.8 2.4T y Kimi K3. Sin condiciones: Apache 2.0 (Qwen, gpt-oss), MIT (GLM-5, DeepSeek-V4-Pro).
8. **La potencia de los racks es la de NVIDIA.**
   - GB200 NVL72: ≈ 120 kW (guía del DGX GB200).
   - GB300 NVL72: hasta 142 kW (su arquitectura de referencia).

   Los 132 kW de Supermicro son lo que dan sus fuentes, no lo que jala el rack. Los 135 kW de Lenovo quedan como otro hecho. «La escala» sigue citando 135 kW de Lenovo para el GB300 (`gb300_kw`). La revisión final decide si se igualan.
9. **El DGX B300 usa la guía de usuario**, que da 8 × 288 GB y 14.5 kW (15 kW de máximo). La página de producto dice «2.1 TB» y «~14 kW»: queda como hecho aparte, con la discrepancia escrita.
10. **AMD es una línea, no un escalón** (`amd_mi355x`). Su memoria y su ancho de banda son de la MI355X; no hay potencia, tamaño, red ni precio de un servidor con fuente.
11. **Sin texto visible, sin llaves en inglés.** Esta fase no muestra nada: `en.json` y `en-datos.json` no cambian, y `idiomas.mjs` pasa. La fase que muestre estos hechos agrega sus llaves.
12. **El estado de las capas KDA de Kimi K3 se deja en `null`** en su grupo de KV. No está en la card ni en el informe técnico. Sí está en el código de vLLM y en la calculadora de SGLang, y es un hecho de `gigantes.json` (`kimi_k3_estado_kda_total`): ≈ 428.6 MiB por petición en total, ≈ 54 MB por GPU con TP8, fijo y no por token. La fase 2 lo toma de ahí.

**Correcciones al plan (sección 10), con la revisión de hoy**

- **Kimi K3 no se entrenó «nativamente en MXFP4».** Usa entrenamiento consciente de la cuantización desde la etapa SFT, y solo los pesos de los expertos van en MXFP4. Los pesos salieron el 2026-07-27; el anuncio y la API, antes (16 de julio según la prensa).
- **El umbral de US$20 millones de Ergo y de Kimi K3** se cuenta sobre los ingresos totales de la empresa en 12 meses seguidos, y solo si tiene un negocio de modelo como servicio. Kimi K3 además pide mostrar «Kimi K3» arriba de 100 millones de usuarios al mes o US$20 millones al mes.
- **MiniMax-M2** pide atribución arriba de 100 millones de usuarios al mes o US$30 millones **al año**. **Kimi K2**: 100 millones o US$20 millones **al mes**.
- **Qwen3.8 2.4T** tiene dos umbrales: mostrar el nombre (100 millones de usuarios o US$20 millones al mes) y una licencia aparte para modelo como servicio o «AI Work Assistant» arriba de US$50 millones en 12 meses.
- **Mistral Large 4**: cualquier negocio de modelo como servicio necesita licencia comercial, sin umbral.
- **DeepSeek-V3** va bajo la DeepSeek License (con restricciones de uso); R1 y V4-Pro, bajo MIT.
- **GLM-5**: MIT solo como etiqueta en Hugging Face; su repositorio de código es Apache 2.0.
- **DGX B300, «2.1 TB = TiB»**: no se confirmó. La guía dice 8 × 288 GB = 2.3 TB; el «2.1 TB» de la página encaja mejor con ≈ 270 GB utilizables por GPU, lo que lista CoreWeave. La guía no dice «typical» en los 14.5 kW, y no dice «aire» con esa palabra (sí da ventiladores y flujo de aire).
- **Lo que «no se encontró» en el plan sí se encontró:**
  - el ancho de banda de la B300, 8 TB/s (blog de NVIDIA);
  - sus TFLOPS densos: FP8 5,000 y FP4 15,000 por GPU, aunque el HGX da 13.5 PF de FP4 por GPU;
  - renta de B300: RunPod de US$6.94 a 9.29; CoreWeave ≈ US$18.80 (cuenta).
- **vLLM entre servidores**: Ray es lo de omisión, pero sus recetas usan su lanzador propio (`--nnodes`) y TP16 entre 2 servidores con InfiniBand. TP8 × PP2 es la alternativa. La receta de vLLM para Ergo **no lista la B200**; la de SGLang sí (8 B200 en MXFP4).
- **Mediciones**:
  - DeepSeek-R1 en un DGX B200 usó una versión interna de TensorRT-LLM, con 1,024 tokens de entrada y 2,048 de salida.
  - Kimi K2 en 128 H200 es del Mooncake Team (blog de LMSYS), y las cifras son del clúster.
  - Kimi K3 en 8 B300: 8.51 ms por token con uno solo, ≈ 117 tokens/s (cookbook de SGLang).
- **Lambda** no renta H200 ni B300. Los precios por GPU de CoreWeave son solo para su plataforma de inferencia; la renta general es por instancia.

**Revisado a mano**

- Tres revisores en paralelo abrieron cada página: equipos, software y modelos (licencias, precios, contextos, fechas). Lo que no encontraron está en `sin_dato` con dónde se buscó.
- Los 19 `config.json` y los encabezados de los `.safetensors` se leyeron de Hugging Face el 2026-12-09.
- `npm run check` completo pasa:
  - el build;
  - las pruebas (502 bien, 0 mal);
  - los checks en el navegador, también `--solo modelo` en es y en.

**Lo que falta (para las fases que siguen)**

- **Fase 2** (el motor):
  - tomar `tu_modelo.modelos[].ficha.grupos_kv` para la memoria;
  - tomar `moe` y `partes` para lo que lee cada token;
  - tomar `gigantes.equipos` para las configuraciones nuevas;
  - tomar `gigantes.recetas` para «nunca por debajo del mínimo de su receta»;
  - tomar `gigantes.mediciones` para cruzar la banda.
- La B200 del DGX B200 sigue saliendo de `gpus.json` (Sensei) para el ancho de banda, los TFLOPS y el precio. La B300 y los racks son hechos de Arma.
- **Sin dato**, y se queda así hasta que alguien lo publique:
  - el precio de lista del DGX B300 (solo hay uno de un revendedor del Reino Unido, en libras, que no se usa);
  - el precio de los racks NVL72;
  - la potencia del rack Vera Rubin y la del Helios;
  - la medición de Ergo por usuario en un DGX (solo hay una de Vultr, un tercero);
  - la medición de Kimi K3 en B200;
  - la precisión de los blogs de LMSYS;
  - la bandera de KV en FP8 de SGLang, que no se revisó.
- **Sensei**: a `gpus.json` le faltan la B300 (con 8 TB/s y 5,000 TFLOPS FP8 ya con fuente), la B200 de 186 GB de los racks, la Rubin y la MI455X. A `equipos.json`, el DGX B300 y los racks.

**Notas para las fases que siguen**

- Un modelo nuevo en el catálogo es un cambio de datos:
  1. copiar su `config.json` en `content/calculadora/configs/`;
  2. agregar su entrada y sus hechos en `modelos.json`.

  Si su familia es nueva, falla el build, a propósito: hay que agregarle receta a `ficha.mjs`.
- `ficha.campos` dice de dónde salió cada número (`config`, `contado` o `supuesto`). La página de la fase 3 puede mostrarlo tal cual.
- Los generadores de los dos JSON quedaron fuera del repositorio (eran de una sola vez). La fuente de verdad son los JSON mismos.

## Fase 2: lo que quedó

Hecha y publicada el 2026-12-09: el motor de «Corre tu modelo». Va **sin página** (la página es de la fase 3): cambia `tablas.json` (`tu_modelo.preguntas` y `tu_modelo.calc`), `motor/dimensionar.mjs` y el BUILD. Main `feebf9b`, BUILD `24d15f8e17a3`, verificado en vivo en `/sw.js`. La calculadora de tareas da lo mismo que antes: sus pruebas no cambiaron.

**Lo que existe**

- **Seis specs nuevas** en `content/calculadora/calc/`, en el formato de las calculadoras de IA Privada (`entradas`, `calculos`, `salidas`) y evaluadas con el mismo `evaluar()`. El build las hornea en `tablas.json` → `tu_modelo.calc`.
  - `kv-capas`: el KV de una conversación, sumado grupo por grupo de capas. Tipos:
    - completa;
    - ventana, que deja de crecer en `w` tokens;
    - MLA, con 576 valores por token;
    - dispersa, con su índice (contado como supuesto);
    - comprimida (DeepSeek V4), con su razón de compresión, su ventana y su índice;
    - las lineales, con un estado fijo por conversación que no crece.
  - `moe-leido`: lo que se lee de los pesos con b conversaciones en el mismo paso. W_leído = W_fijo + W_expertos × (1 − (1 − k ÷ E)^b). La parte fija y la de los expertos se reparten por su parte de los parámetros: es un supuesto, el mismo formato en todas las partes.
  - `tiempo-fijo`: el costo fijo de cada capa MoE (τ), ajustado a una medición pública. τ = (t_medido − (W₁ + K) ÷ (n × B × η_m)) ÷ L_moe; t_fijo = L_moe × τ. Un modelo denso tiene 0 capas MoE y t_fijo = 0.
  - `pp`: lo que cruza el cable con pipeline parallel, (s − 1) saltos de α + b × h × 2 bytes ÷ B_red.
  - `ep`: lo que cruza con expert parallel, dos all-to-all por capa MoE con los k expertos de cada token.
  - `sizing-modelo`: la herramienta de sizing de IA Privada, extendida:
    - n puede pasar de 8 GPUs, en múltiplos de 8;
    - el KV, la atención, el MoE y el cable entran de afuera;
    - con pipeline parallel, cada GPU lee 1 ÷ s de lo de su copia (nl = n ÷ s);
    - prefill en FP8 si la GPU no da BF16.
- **`motor/modelo.mjs`** (sin `node:` y sin DOM): elige los números de cada spec. De ahí salen:
  - la ficha (`modeloDe`): del catálogo o una tuya (`r.ficha`);
  - los pesos (`pesosDe`): el formato nativo, uno publicado por bits, uno estimado (`formato_no_publicado`) o bits a mano;
  - el KV por grupos (`kvDe`) y la atención (`atencionDe`);
  - lo leído con b (`leidoDe`) y τ (`tauDe`);
  - el equipo (`equipoDe`): DGX B200 y B300, varios servidores y los racks NVL72, con su memoria, ancho de banda, TFLOPS, red, potencia y precio cuando lo hay;
  - el mínimo de la receta (`recetaMin`): el más chico de las recetas de ese modelo y esa GPU;
  - una copia evaluada (`evaluarCopia`): busca el b más grande que todavía escribe a tu meta (con un MoE, lo leído crece con b) y da la banda de la velocidad;
  - el cruce con las mediciones públicas (`cruces`) y la medición que manda (`medicionPara`): de primera mano, mismo modelo, equipo y concurrencia;
  - la tabla del contexto (`tablaContexto`): lo que pesa una conversación a 8 mil, 128 mil y al máximo del modelo, y cuántas caben;
  - la línea de AMD (`lineaAmd`).
- **El camino `tarea: 'modelo'` en `motor/dimensionar.mjs`**, con las mismas 7 etapas, la misma memoria de cálculo y el mismo resultado que las otras tareas, más `modelo`, `contexto_tabla`, `contexto_equipo`, `primera_lectura` y `amd`.
  - **Las preguntas** (`modelos.json` → `preguntas`, horneadas en `tu_modelo.preguntas`):
    - modelo;
    - formato: nativo, BF16, FP8 o INT4;
    - contexto;
    - KV en 16 u 8 bits;
    - cómo conoces tu carga: cuántas conversaciones a la vez, o personas y preguntas al día;
    - prefix caching;
    - motor: vLLM o SGLang;
    - lugar, que suma colocation;
    - las comunes de la calculadora.
  - **Con «a la vez»**: b conversaciones escribiendo a tu meta piden λ = b × v ÷ No preguntas por segundo (Little al revés).
  - **Sin prefix caching**, cada pregunta vuelve a leer la conversación: Np = contexto − No, y se avisa que sobredimensiona.
  - **De la Jetson al 4U, los motores de hoy.**
    - Los 7 de la calculadora usan su preajuste.
    - Un formato publicado entra como P′, los parámetros que con esos bits dan lo que pesa el checkpoint.
    - El KV de los grupos de capas entra como b_kv′.
    - Un modelo fuera de los 7 entra a la Jetson, tu compu y la memoria unificada como `__tu`, con la eficiencia medida de otro modelo en ese equipo. Se avisa (`sin_medicion_tu_modelo`).
  - **«La escala»**: un DGX B200 o un DGX B300.
  - **«Varios racks»**:
    - una copia en 2 a 8 servidores, con los repartos que soporta tu motor (TP entre servidores, TP + PP, o EP);
    - las copias que pida la carga (con N+1, una más);
    - o un rack GB200 o GB300 NVL72, todo por NVLink.
  - **Nunca por debajo del mínimo de su receta.** El mínimo es el punto de partida de n (`receta_sube` si la memoria sola pedía menos). Un equipo con menos GPUs que el mínimo falla con `filtro: 'receta'`.
  - **Las cabezas de atención** se tienen que dividir entre las GPUs de tensor parallel.
  - **Los costos**: la API, la renta y el propio, más el millón de tokens en el propio. Las rentas son:
    - las de la calculadora;
    - para la B300 y los racks, la más baja de `gigantes.json`.

    El DGX B300 y los racks no tienen precio de lista: `sin_precio_publico`.
  - **El piloto**: con un gigante es rentado (las GPUs de una copia, 40 horas) y mide la banda, el TTFT de la primera lectura y el examen del formato. Con varios servidores también mide α.
  - **Los avisos**: `moe_banda` (escalón grande) o `moe_optimista` (escalones de hoy), `formato_no_publicado`, `licencia_condiciones`, `motor_lo_soporta` (una ficha tuya), `kv_piso`, `receta_sube`, `sin_medicion_tu_modelo`, `sin_gpus_en_mexico`, `sin_prefix_caching_sobredimensiona`, `no_alcanza`, `sin_precio_publico`, `solo_renta` y `nada_pasa`.
  - **Cuentas nuevas** en la memoria de cálculo, cada una con su spec y su fuente: `m_pesos`, `m_kv_<tipo>`, `m_kv`, `m_tau`, `m_t_fijo`, `m_leido`, `m_cable`, `m_banda`, `m_llegadas_b` y `m_sin_cache`.
- **`modelos.json`**: las preguntas, con su típico y su supuesto o su ficha.
- **`gigantes.json`**:
  - `mediciones[].cruce`: equipo, GPUs, concurrencia, tokens de entrada y salida, bits, unidad y si es un mínimo;
  - `ajuste.t_fijo`: qué medición ajusta τ y por qué;
  - `estados`: el estado de las capas KDA de Kimi K3, del hecho `kimi_k3_estado_kda_total`.
- **Pruebas** (`tools/prueba.mjs`, sección «"Corre tu modelo", fase 2»; 535 bien, 0 mal en total):
  - `sizing-modelo` con un servidor, sin costo fijo ni cable, es la herramienta de sizing: 282 entradas al azar, iguales en n, lugares, copias y GPUs, y en los tiempos a 2e-16;
  - el KV contra la cuenta a mano (V3, Ergo, Kimi K3), V4 contra V3.2, y Qwen3.8 como piso;
  - τ y las 3 mediciones dentro de su banda;
  - los 7 de la calculadora iguales a la calculadora de tareas;
  - un caso por escalón, Ergo y Kimi K3 con su receta, N+1, «nada pasa»;
  - el resultado se clona sin NaN ni undefined.
- **Check en el navegador** (`tools/check.mjs --solo modelo`, es y en): además del lector, importa `motor/dimensionar.mjs` desde `/v/<BUILD>/`. Corre Ergo (sale en un DGX B200 con 8 GPUs) y Kimi K3 (sale en un DGX B300, 117.5 tokens/s), en menos de un segundo, y revisa que el resultado se clone.

**Los casos, escalón por escalón** (lo típico de cada pregunta, con la carga en personas y preguntas al día; Kimi K3 sola, con una conversación a la vez)

| Caso | Sale | Notas |
|---|---|---|
| Llama 3.1 8B en INT4, en el borde, 3 personas | Jetson AGX | `formato_no_publicado` |
| Llama 3.1 8B en INT4, con tu RTX 4090, 2 personas | tu compu | |
| Qwen3 32B en INT4, 2 personas | memoria unificada (M5 Ultra) | |
| gpt-oss-120b, 30 personas | workstation, 1 Max-Q | `moe_optimista` |
| Qwen3 32B, 300 personas | 4U, 4 RTX PRO 6000 (2 copias de 2) | |
| Ergo (MXFP4 nativo) | DGX B200, 8 GPUs | la memoria sola pide 4; la receta de SGLang, 8 (`receta_sube`) |
| Ergo en BF16 (2,216 GB) | 2 DGX B200 con TP entre servidores | también pasan 2 DGX B300 y los dos racks NVL72 |
| Kimi K3, una conversación | DGX B300, 8 GPUs, 117.5 tokens/s | un solo DGX B200 falla por la receta (pide 16) |
| Kimi K3 con N+1 | 2 DGX B300 | |
| Kimi K3, 5,000 conversaciones a 1 millón | nada pasa | con la tabla del contexto en el DGX B300 |
| gpt-oss-20b en el borde, 1 persona | Jetson Thor | `sin_medicion_tu_modelo`: la eficiencia es la de otro modelo |

**La banda contra lo medido** (tokens por segundo por conversación)

| Medición | Medido | Piso | Esperado | Techo |
|---|---|---|---|---|
| DeepSeek-R1, 1 DGX B200, una conversación (NVIDIA) | más de 250 | 82.8 | 202.1 | 2,348.6 |
| Kimi K3, 8 B300, una conversación (SGLang) | 117.5 | 23.8 | 117.5 (es el ajuste) | 748.4 |
| Ergo, 8 B200, 16 a la vez (Vultr, un tercero) | 80 | 52.8 | 93.3 | 1,284 |

Las tres quedan dentro. El de R1 se cruza contra el techo porque es un mínimo («más de 250»), y en 4 bits estimados: NVIDIA usó un formato que DeepSeek no publica. Las otras 5 mediciones no se cruzan porque no dicen la concurrencia, son el total de un clúster o son de otro equipo.

**Decisiones tomadas sin preguntar**

1. **τ se ajusta a Kimi K3 en 8 B300** (SGLang, una conversación, 8,192 de entrada y 1,024 de salida, 8.51 ms por token): τ = 0.07798 ms por capa MoE. Es la única medición de primera mano con todo dicho. τ queda como «ajustado, no medido» (`ajustado_no_medido` en su cuenta) y se usa para todos los MoE. Lo mide el piloto.
2. **Lo que cruza NVLink dentro de un servidor o un rack no se cuenta**, como «La escala» de hoy. τ ya lo trae, porque la medición lo incluye. Solo se cuenta el cable entre servidores (InfiniBand, `red_gbps` ÷ 8 GB/s por GPU).
3. **α = 10 µs por salto**, el de la spec de comunicación de la calculadora. No hay número oficial; se avisa (`alfa_red_supuesto`) y lo mide el piloto.
4. **La banda**:
   - techo: solo los activos con b = 1, sin costo fijo;
   - esperado: lo leído con b, más el costo fijo;
   - piso: todos los expertos, más el costo fijo.
   - b es el número de conversaciones que de verdad escriben a la vez en cada copia. Con «a la vez», el que pediste; con personas, el de Little.
5. **Con expert parallel**, la parte fija la lee cada servidor (W_fijo × n ÷ 8) y los expertos se reparten entre todas las GPUs.
6. **Los 7 de la calculadora con un formato a mano usan sus pesos, sus activos y su atención del preajuste**, no los del conteo del `config.json` (difieren en la quinta cifra). Así el resultado es **el mismo** que la calculadora de tareas: equipo, n, copias, lugares, velocidad y TTFT, a 1e-9.
   - La etiqueta difiere: la calculadora le dice «8×b200» al DGX B200 y este camino, «DGX B200».
   - Con el formato publicado (por ejemplo, el INT4 de Qwen3 32B, 19.30 GB en disco), el equipo es el mismo y los números cambian poco: 53.39 contra 53.33 tokens/s.
7. **La receta manda sobre la memoria.** Ergo cabe en 4 B200, pero la única receta para B200 (SGLang) pide 8. Por eso sale en 8 y se avisa `receta_sube`.
8. **El mínimo de la receta es el más chico entre los motores**, no el del motor que elegiste. Una receta es un mínimo probado, no un tope. El motor elegido decide qué repartos entre servidores se prueban.
9. **La renta de la B300 y de los racks es la más baja** del rango de `gigantes.json`, como la de las demás GPUs de la calculadora.
10. **Un MoE en los escalones de hoy** (de la Jetson al 4U) sigue con la cuenta de la calculadora, que lee solo los activos, y se avisa `moe_optimista`. En «La escala» para arriba, la banda (`moe_banda`).
11. **El KV de V4** se cuenta con su razón de compresión, su ventana de 128 tokens y su índice de 128 valores de 1 byte: 9.86 GB a un millón. Es el 12.6 % del de V3.2 (V3 más su índice); su card dice «≈ 10 %».
12. **Qwen3.8 2.4T**: el estado de sus capas Gated DeltaNet es «sin dato». Su KV es un piso (`kv_piso`).
13. **Las cuentas del camino `modelo` se calculan con todas las GPUs de la copia** (n), no con un servidor. Con TP + PP cada GPU lee 1 ÷ s de lo suyo y el prefill corre en serie.
14. **Sin texto visible, sin llaves en inglés.** Los avisos y las cuentas nuevas son ids; la fase 3 les pone texto en `es.json` y `en.json`. `idiomas.mjs` pasa sin cambios.

**Revisado a mano**

- **El KV**, contra la cuenta a mano a un millón de tokens en 16 bits:
  - DeepSeek V3: 61 capas × 576 × 2 bytes = 70.27 GB.
  - Ergo: 16 capas completas (65.54 GB) más 48 de ventana fijas en 512 tokens (0.10 GB) = 65.64 GB; 68.82 GB a 1,048,576.
  - Kimi K3: 24 capas MLA (27.65 GB) más el estado de 0.45 GB = 28.10 GB.
- **τ**: (8.51 ms − 1.34 ms de leer los 59.2 GB de una conversación y su KV con 8 × 8,000 GB/s × 0.7) ÷ 92 capas MoE = 0.07798 ms. Lo esperado de Kimi K3 vuelve a dar 117.5 tokens/s.
- **Qwen3 32B y el 405B** dan lo mismo que la calculadora de tareas:
  - Qwen3 32B: 2 RTX PRO 6000 Blackwell Server, 12 lugares, 53.33 tokens/s, TTFT 1.77 s.
  - 405B en FP8: DGX B200 con 2 copias de 4, 50 lugares, 54.20 tokens/s, TTFT 0.56 s, la misma renta (US$45,910 al mes) y el mismo propio (US$13,857 al mes).
  - Los otros 5 también.
- **Tiempo**: un caso corre en 0.03 a 2 s en Node; en el navegador, Ergo y Kimi K3 juntos en 0.76 s.
- `npm run check` completo pasa: el build, las pruebas (535 bien, 0 mal) y los checks en el navegador.

**Lo que falta (para las fases que siguen)**

- **Fase 3** (la página):
  - El texto de cada aviso y cada cuenta nueva, en español y en inglés.
  - La tabla del contexto, la banda (con la medición al lado cuando existe), la línea de AMD y la primera lectura del contexto largo.
  - `dimensionar()` ya da todo; la página solo lo muestra. Lo corre el worker de la calculadora de siempre: el resultado ya se clona.
- **Sin medición**, y se queda así:
  - τ en otros modelos y equipos (se usa el de Kimi K3 en B300 para todos);
  - α entre servidores;
  - la eficiencia de un modelo fuera de los 7 en la Jetson, tu compu y la memoria unificada;
  - el estado de las capas Gated DeltaNet de Qwen3.8.
- **La GB200 usa los TFLOPS de la B200** de `gpus.json`. No hay TFLOPS densos con fuente para la GPU del rack; se avisa (`tflops_de_la_b200`).

**Notas para las fases que siguen**

- `dimensionar(T, { tarea: 'modelo', modelo, … })` acepta `ficha` y `nombre` en lugar de `modelo`: es el camino para un `config.json` pegado (lo que da `motor/ficha.mjs`), que la fase 3 conecta.
- `mejor.grande` marca una configuración de «La escala» para arriba. Esas traen `banda`, `kv_grupos`, `cable`, `n_memoria`, `receta` y, cuando existe, `medicion`.
- Un equipo nuevo es un cambio de datos (`gigantes.json` → `equipos`), más su línea en `GPU_RECETA` de `motor/modelo.mjs` si su GPU tiene nombre propio en las recetas.
- Una medición nueva con concurrencia y tokens dichos entra con su `cruce`, y la prueba la cruza sola.

## Fase 3: lo que quedó

Hecha y publicada el 2026-12-09: la página `/calculadora/tu-modelo/` y `/en/calculadora/tu-modelo/` («Run Your Model»). Main `e48c2ac`, BUILD `5769de364ea4`, verificado en vivo en `/sw.js` y en las dos páginas. **Aquí ya es útil**: se usa completa en el teléfono (375 px, sin salirse de ancho) y sin conexión (el service worker guarda la página, `modelo.js`, `modelo-vista.js`, `motor/tu-ficha.mjs` y `tablas.json`).

**Lo que existe**

- **La página** (`paginaModelo` en `tools/build.mjs`, `site/modelo.js`, `site/modelo-vista.js`). Corre `dimensionar(T, { tarea: 'modelo', … })` en el worker de la calculadora de siempre (con el respaldo en la página si no hay worker). Sin JavaScript, el HTML ya trae el resultado del modelo típico (Ergo) con su ficha, la memoria y los tres caminos.
- **Los tres caminos para decir tu modelo:**
  - **del catálogo**: los 19 modelos, en tres grupos (menos de 40B, de 40B a 500B, 500B o más), con su licencia;
  - **pego su `config.json`**: lo lee `motor/ficha.mjs` (fase 1) y enseña una tabla campo por campo: el dato, su valor y de qué llave del archivo sale. Si la familia no se reconoce, lo dice y no calcula;
  - **a mano**: totales, activos, capas, ancho, cabezas, KV, vocabulario y, para un MoE, expertos y cuántos por token, con los grupos de capas (completas, ventana, MLA, lineales). El botón «empezar con los números de…» copia los de un modelo del catálogo para cambiarlos. Si falta algo, dice qué.
- **Las preguntas** de la fase 2 (formato, contexto, KV, carga, prefix caching, motor, lugar y las comunes), con las avanzadas plegadas. El contexto tiene cuatro botones: un correo (2,048 tokens), un contrato (50 páginas × 805 tokens por página de la tarea RAG = 40,250), un repositorio (131,072) y «todo lo que acepta».
- **El resultado**, con la vista de la calculadora (`calculadora-vista.js`) y lo propio del modelo:
  - la línea del modelo (nombre, formato, lo que pesa) y su ficha;
  - la banda de la velocidad (piso, esperado, techo) con la medición pública al lado cuando existe;
  - la primera lectura del contexto largo;
  - la tabla del contexto (8 mil, 128 mil y el máximo: lo que pesa una conversación y cuántas caben);
  - las precisiones (cada formato, publicado o estimado, lo que pesa y lo que ocupa en disco si lo cuantizas tú);
  - el reparto entre GPUs y servidores, con las recetas de cada motor;
  - los tres simuladores para los gigantes, cada uno con **qué enseña y qué no**: «El DGX por dentro», «La escala» y «La fila de racks». A un resultado chico van los simuladores de su escalón, sin precarga;
  - «API / renta» con el precio por millón de tokens, el piloto rentado, los supuestos y la línea de AMD;
  - la memoria de cálculo imprimible, con cada cuenta nueva y su fuente.
- **El enlace permanente**: la URL lleva cada respuesta que no es la típica. Un modelo del catálogo va como `modelo=`. Una ficha tuya viaja compacta en `ficha=` (JSON en base64url, ≈ 300 caracteres, tope 4,000), más `nombre=` y el precio de la API que escribiste. `motor/tu-ficha.mjs` la arma y la revisa campo por campo: cualquier cosa rara da `null` y la página vuelve al catálogo y lo dice.
- **Las dos puertas**: en `/calculadora/`, «Tengo una tarea» / «Ya tengo un modelo» arriba, y una línea en la pregunta del modelo; la puerta lleva el modelo y las respuestas que comparten (salir, caída, lugar, presupuesto, personas…). En `/calculadora/tu-modelo/`, la puerta de vuelta (arriba y en el resultado) lleva el modelo si es uno de los 7 de la calculadora, y lo compartido. En la portada, un segundo botón.
- **Textos**: `calculadora.tu_modelo` en `es.json` y `en.json`, con cada aviso y cada cuenta de la fase 2; 10 términos nuevos en el glosario en inglés (`en-datos.json`). `idiomas.mjs` pasa.
- **Pruebas** (`tools/prueba.mjs`, sección «"Corre tu modelo", fase 3»; 550 bien, 0 mal en total):
  - la ficha compacta de los 19 modelos vuelve igual de la URL, y el motor da lo mismo con ella;
  - 9 URLs raras (basura, `<script>`, otra versión, llave de más, negativos, texto en un número, grupo inventado, demasiado larga) dan `null`;
  - a mano, los 19 modelos reproducen P y A (el más lejos, 0.09 %) y conservan sus capas con ventana;
  - la vista de 27 resultados en español y en inglés, sin marcadores sueltos ni undefined, con los nombres escritos escapados;
  - los botones del contexto, las puertas y la página sin JavaScript.
- **Check en el navegador** (`tools/check.mjs --solo modelo`, a 375 y en inglés): el catálogo, pegar un `config.json` (el de Qwen3 32B), a mano, el contexto máximo, la otra puerta, imprimir (el título es la memoria de cálculo), restaurar, y el enlace con un nombre malicioso y con una ficha rota. La página entra también en los checks de ancho, tema, glosario, sin conexión e inglés.

**Decisiones tomadas sin preguntar**

1. **Una página aparte** (`/calculadora/tu-modelo/`), no un modo de `/calculadora/`: reusa la vista, el worker y la memoria de la calculadora, y agrega lo suyo encima.
2. **El modelo va como `modelo=`** en la URL (no `m=`), igual que en la calculadora de tareas: la puerta lo pasa tal cual.
3. **El `config.json` nunca va en la URL.** Viaja la ficha compacta (lo que el motor necesita), el nombre y el precio de la API. Al abrir el enlace, la página dice que el archivo no viajó y que lo pegues otra vez para ver campo por campo.
4. **A mano, las capas lineales cuentan su estado como «sin dato»**, igual que Qwen3.8 en la fase 2: el KV queda como piso y se avisa.
5. **El botón de la guía se esconde** en esta página: el camino del modelo en la guía es de la fase 4.
6. **Un resultado chico** (de la Jetson al 4U) lleva enlaces sencillos a los simuladores de su escalón, sin precarga: la precarga con el modelo más cercano es de la fase 4.
7. **Los textos de datos en español** (nombres de formatos, licencias, notas de recetas) se enseñan por llaves de texto, para que `/en/` no tenga restos de español.
8. **El ejemplo de «a mano» es Llama 3.3 70B** (denso, conocido) y el modelo típico es Ergo, el de la fase 2.
9. **Los botones del contexto son supuestos** (en `modelos.json` → `contextos`), salvo los tokens por página, que son el hecho de la tarea RAG.
10. **Las capas comprimidas de DeepSeek V4, a mano, cuentan como completas**: el lado seguro (más KV). Del catálogo o de su `config.json` se cuentan con su razón de compresión.
11. **Con los datos fuera y un modelo sin API** (Kimi K3, por ejemplo), el resultado es el equipo, con el aviso `solo_renta`; antes daba la API como principal y la vista se rompía.
12. **Los marcadores de texto van en minúsculas** (`{tot}`, `{act}`, `{capas}`): los de mayúscula no se llenaban. La fórmula dice `W_leido`, sin acento, para que el revisor de inglés no la marque.

**Revisado a mano** (en el navegador, a 375 px)

- Ergo por defecto: DGX B200, 8 GPUs, banda 52.9 / 177.1 / 1,363.7 tokens/s con una conversación.
- El `config.json` de DeepSeek-V3 pegado: 671B en total y 37.6B activos; con un nombre `<img src=x onerror=…>`, se escribe como texto. El enlace restaura el camino, el nombre y el resultado.
- A mano desde Kimi K3: sale en un DGX B300; con «todo lo que acepta» (1,048,576 tokens), el contexto va a la URL.
- `/en/`: el resultado en inglés, sin restos de español (solo las variables de las fórmulas).
- La calculadora a 375 px con las puertas; la puerta lleva `modelo=qwen32&salir=mx&conocer=personas&personas=300`.
- `npm run check` completo pasa: el build, las pruebas (550 bien, 0 mal) y los checks en el navegador.

**Lo que falta (para las fases que siguen)**

- **Fase 4**: el camino del modelo en `/calculadora/guia/` (y volver a enseñar su botón en esta página), la precarga a los cuatro simuladores de hoy con el modelo más cercano y la tarjeta «El DGX B300: qué cambia».
- **Fase 5**: los enlaces a los tres simuladores son de hoy; «El modelo gigante» los reemplaza como primera opción.
- **Sin medición**, y sigue así: τ fuera de Kimi K3 en B300, α entre servidores, el estado de las capas lineales escritas a mano.

**Notas para las fases que siguen**

- `motor/tu-ficha.mjs`: `compacta(ficha, origen)`, `aUrl`, `deUrl` (revisa todo; `null` si algo no cuadra), `expandir`, `aMano` / `fichaAMano` y `nombreLimpio`. Es lo que la guía y «El modelo gigante» deben usar para recibir una ficha por URL.
- `vistaModelo(x, T, tx, { pre, build, enlace, hoy, puerta })` en `site/modelo-vista.js` da el HTML del resultado; la prueba de la fase 3 la corre en Node en los dos idiomas.
- La puerta desde `/calculadora/` (`puertaModelo` en `site/calculadora.js`) lista en `COMPARTIDAS` las respuestas que pasan de una página a la otra.

## Fase 4: lo que quedó

Hecha y publicada el 2026-12-09: el camino del modelo en `/calculadora/guia/`, la precarga desde «Corre tu modelo» a los simuladores de hoy y la tarjeta «El DGX B300: qué cambia». Main `de1cf36`, BUILD `8fe91808c75a`, verificado en vivo en `/sw.js` y en las páginas. **Aquí ya es útil**: desde el resultado de tu modelo, el botón de la guía abre las partes, el índice y las pruebas de aceptación **con tus números**, y un modelo chico abre el simulador de su escalón con lo que la calculadora usó, diciendo cada redondeo.

**Lo que existe**

- **La guía con tu modelo** (`motor/guia.mjs`, `site/guia-vista.js`, `site/guia.js`). Se abre con `?tarea=modelo&` + la consulta del enlace permanente de `/calculadora/tu-modelo/` (el botón del resultado ya sale ahí). `deConsultaModelo` lee cada pregunta con su tipo, el modelo del catálogo o tu ficha compacta (`motor/tu-ficha.mjs`: rota, se ignora y la línea de estado lo dice), tu nombre limpio y el precio de tu API. La vuelta lleva a `/calculadora/tu-modelo/` con tus respuestas.
  - **Las partes** de un gigante: las B200 a su precio implícito (techo, del servidor Exxact) y, con un solo servidor, el del integrador como otra cotización; el DGX B300 y los racks NVL72 dicen «sin precio público», con el enlace a su ficha y la fecha; la red InfiniBand cuando hay más de un servidor.
  - **El índice**: «La escala» y «El DGX por dentro»; «La fila de racks» con dos servidores o más; la tarjeta del B300 con un B300. Documentación nueva, cada una abierta y revisada el 2026-12-09: el paralelismo de vLLM, SGLang en varios nodos, nccl-tests y la guía de usuario del DGX B300, más las recetas oficiales del modelo (vLLM, SGLang) «vigentes al» día de su revisión.
  - **Las pruebas de aceptación**, cada una con el número de la calculadora y la cuenta de donde sale:
    - arrancar y cargar: la parte de cada servidor entre el tramo más angosto de «El DGX por dentro» (los 8 U.2 en RAID 0 con GDS, 55.2 GB/s) y, aparte, el almacenamiento en red (40 GB/s); Ergo (626 GB en su formato publicado de 4 bits) tarda ≈ 11.3 s y 15.7 s solo en mover los pesos;
    - caben tus conversaciones (por copia), los tokens/s con la banda (piso, esperado, techo y la medición pública), el TTFT p95 de las preguntas siguientes y la primera lectura (o, sin prefix caching, el de cada pregunta);
    - el cable entre servidores (α + bytes / ancho, por token) con nccl-tests;
    - tumbar una GPU: se cae la copia entera; con otra copia, contestan las demás;
    - el examen de calidad en tu formato (publicado o cuantizado por ti);
    - la luz: el DGX B200 con la tabla de NVIDIA (la prueba de siempre); el B300 y los racks con sus kW.
  - Los escalones chicos (Jetson a 4U) reusan las pruebas de la calculadora de tareas (circuito, UPS, luz de la torre); la carga y la primera lectura no tienen cuenta ahí y la prueba pide medirlas.
- **La precarga desde «Corre tu modelo»** (`urlPrecarga` en `site/calculadora-vista.js`, `motor/precarga.mjs`, `site/precarga.js`). El botón del simulador del escalón elegido lleva `desde=tu-modelo`:
  - la Jetson, tu compu y la memoria unificada reciben lo que corrió la calculadora: el preajuste de uno de los 7 modelos medidos o, con otro modelo, el más cercano por parámetros de la lista del simulador y el formato más cercano por bits; la caja dice «tu modelo, X, no está en este simulador: va Y, el más cercano» y, con uno de los 7 en otro formato, «tu formato es 16 bits; aquí va INT4, el que la calculadora usó para este equipo con tu modelo»;
  - la workstation recibe el modelo del taller más cercano (Qwen3 32B o Llama 3.3 70B) con tu nombre; el despacho, su opción y tu demanda;
  - la caja empieza con «Vienes de «Corre tu modelo»» y la vuelta regresa a `/calculadora/tu-modelo/` con tus respuestas;
  - un gigante no precarga nada (los DGX no tienen motor continuo): lleva sus enlaces.
- **«El DGX B300: qué cambia»** (`#b300` en `/simuladores/dgx-por-dentro/`, `tarjetaB300` en `tools/build.mjs`, filas en `content/simuladores/dgx-por-dentro.json` → `b300`). Una tabla B200 contra B300 de 9 filas (memoria por GPU y total, ancho de banda de memoria, NVLink, red por tarjeta, alto, potencia máxima, fuentes, CPUs), cada celda un hecho con su enlace y fecha (los del B300, de `gigantes.json`), y cinco puntos en lenguaje llano: cabe más modelo en un servidor, escribe casi igual de rápido, su red es más ancha, pide un poco más de luz y el doble de fuentes, se arma parecido pero aquí no se arma. Se llega desde el índice de la guía y desde el resultado de un modelo en B300.
- **Textos** en `es.json` y `en.json` (la tarjeta, las pruebas `m_*`, los documentos, la caja de la precarga, la vuelta); `idiomas.mjs` pasa.
- **El build revisa** la guía de 11 casos del modelo (cada escalón de la Jetson a los racks, el B300 en uno y en dos servidores, sin prefix caching, con los datos fuera): cada prueba con su texto, cada documento y cada receta con su nombre, y nada de `undefined`, `NaN`, `null` ni marcadores en lo que se pinta. Así encontró el «≈ null s» de la primera lectura en el 4U (ya corregido).
- **Pruebas** (`tools/prueba.mjs`, sección «"Corre tu modelo", fase 4»; 571 bien, 0 mal en total): la consulta del modelo con tipos, entradas raras, ficha rota y nombre malicioso; Ergo (partes, carga, cada número de la calculadora, el índice); Ergo en BF16 en dos servidores (la mitad por servidor, el cable, la red); Kimi K3 en B300 (sin precio, sus kW, la tarjeta); los chicos; la vista de la guía en 8 casos y dos idiomas; la precarga a los cinco simuladores (Jetson con el formato de la calculadora, tu compu, la Jetson con un modelo fuera de los 7, la memoria unificada, la workstation, el despacho) y la vuelta; la tarjeta en los dos idiomas; el enlace a la tarjeta y a la guía desde el resultado.
- **Check en el navegador** (`tools/check.mjs`): `--solo guia` abre la guía de Ergo en BF16 (375 px) y de Kimi K3 en inglés (1440, oscuro), con sus pruebas y la vuelta a tu-modelo; `--solo precarga` abre la Jetson y la workstation desde «Corre tu modelo» en los dos idiomas.

**Decisiones tomadas sin preguntar**

1. **La guía del modelo es la misma página** (`/calculadora/guia/?tarea=modelo&…`), no una nueva: reusa la vista, la impresión y el pie.
2. **El tiempo de carga sale de «El DGX por dentro»**: cada servidor carga su parte por el tramo más angosto de sus caminos (U.2 o red). El B300 usa los caminos del B200 y lo dice (no hay guía equivalente revisada); los racks NVL72 no tienen cuenta y la prueba pide medir.
3. **Lo que no tiene precio con fuente no se suma**: el B300 y los racks dicen «sin precio público» y enlazan su ficha; el precio en libras del B300 (Scan UK) no se usa.
4. **La luz**: el DGX B200 reusa la prueba de siempre (la tabla de NVIDIA); el B300 y los racks traen su propia prueba con sus kW.
5. **Las métricas de vLLM se nombran en genérico** (`/metrics`, TTFT, TPOT): los nombres exactos cambian entre versiones.
6. **La precarga manda lo que corrió la calculadora**, no tu formato: con uno de los 7 modelos medidos es su preajuste, y la caja lo dice con otra frase («el que la calculadora usó para este equipo»), no «el más cercano». Así el simulador y la calculadora dan lo mismo.
7. **El modelo más cercano es por parámetros totales**, dentro de la lista del simulador (sin los que no corren en la Jetson); el formato, por bits, sin los formatos «basura».
8. **La tarjeta del B300 vive en «El DGX por dentro»** (ancla `#b300`), no en una página nueva: es donde se arma el B200. Su texto no lleva números a mano; los números son las celdas, cada una con fuente.
9. **El ancho de banda por GPU del B200** es el total del servidor (64 TB/s) entre 8, y su NVLink pasa de TB/s a GB/s: la nota de la tarjeta lo dice.
10. **La potencia del B300 en la tarjeta es la máxima** (15 kW, para compararla con los 14.3 kW máximos del B200); la prueba de luz y la calculadora usan los 14.5 kW de su tabla física, como en la fase 2.

**Revisado a mano**

- La guía de Ergo, Ergo en BF16, Kimi K3, Qwen3 32B para 300 personas y gpt-oss-120b para 30, en los dos idiomas: las partes, el índice y cada prueba con los números de la calculadora.
- La tarjeta del B300 en `/simuladores/dgx-por-dentro/#b300` y `/en/…`: 288 contra 180 GB por GPU, 2,304 contra 1,440 GB, el mismo ancho de banda de memoria (8,000 GB/s), 800 contra 400 Gb/s, 15 contra 14.3 kW, 12 contra 6 fuentes.
- La caja de la precarga en la Jetson y la workstation desde «Corre tu modelo», a 375 px y en inglés.
- `npm run check` completo pasa: el build, las pruebas y los checks en el navegador.

**Lo que falta (para las fases que siguen)**

- **Fase 5**: «El modelo gigante» reemplaza a los tres simuladores de hoy como primera opción de un gigante, y la guía debe enlazarlo en su índice (hoy: «La escala», «El DGX por dentro», «La fila de racks» y la tarjeta del B300).
- **Del motor (fase 2), visto aquí y sin tocar**: con uno de los 7 modelos medidos, la Jetson, tu compu y la memoria unificada corren el formato de su preajuste aunque elijas otro (Llama 3.1 8B en BF16 sale en la Jetson con los números de int4). La precarga lo dice; la cuenta del escalón sigue sin tu formato.
- **Sin medición**, y sigue así: la carga de los pesos en un B300 o en un rack, la primera lectura en los escalones chicos.

**Notas para las fases que siguen**

- `guia(T, x)` en `motor/guia.mjs` sirve igual para el camino del modelo; `deConsulta(T, search)` reconoce `tarea=modelo`. `cargaS(T, gb, 'u2'|'red')` da el tiempo de mover `gb` por los caminos de «El DGX por dentro» (`T.guia.carga`, de `datosCaminos` en `tools/datos.mjs`).
- En el build, `CASOS_GUIA_MODELO` (arriba de `tools/build.mjs`) es la lista de casos que la guía revisa al armarse: si «El modelo gigante» trae pruebas nuevas, agrega su caso ahí.
- `urlPrecarga(id, x, T, tx, calc)` acepta resultados de `tarea: 'modelo'` y agrega `desde=tu-modelo`; `de_modelo`, `de_formato` y `de_formato_p` son las tres formas de decir un redondeo.
- `vista()` de `calculadora-vista.js` tiene `guiaQ` (lo que va primero en el enlace a la guía, sin repetir llaves).

## Fase 5: lo que quedó

Parte A hecha y publicada el 2026-12-09: el simulador 16 «El modelo gigante» con las paradas 1 «Una caja» y 2 «Los expertos», en `/simuladores/modelo-gigante/` y `/en/simuladores/modelo-gigante/`. Main `2bd921c`, BUILD `18437d0b4082`, verificado en vivo en `/sw.js` y en las dos páginas. **Aquí ya es útil**: el resultado de un gigante en «Corre tu modelo» abre primero este simulador con tu modelo (también uno tuyo, por su ficha), tu formato, tu contexto, la caja de tu resultado y tus conversaciones a la vez, y el panel da los mismos números que la calculadora. Las paradas 3 «Dos cajas», 4 «Se cae una» y 5 «El rack» quedan para la **parte B**.

**Lo que existe**

- **El motor** (`motor/gigante.mjs`, sin DOM). `caja(T, r, { equipo, b })` es la configuración «un servidor» de la calculadora, sin cuentas nuevas: `completar` y `cargaModelo` de `motor/dimensionar.mjs` (ahora exportado) y `evaluarCopia`, `recetaMin`, `leidoDe`, `medicionPara` de `motor/modelo.mjs`, con el mismo `n0` (el mínimo de la receta) y el mismo `bop` (las conversaciones de la copia más cargada, topadas por las que caben). Lo propio es repartir lo que ya da la cuenta para pintarlo:
  - la memoria de cada una de las 8 GPUs: pesos, programa y KV de las conversaciones de su copia, contra lo usable (`(1 − margen) × M`) y el total;
  - cuántas caben (`bmem × copias`), cómo se reparten tus conversaciones entre las copias y cuántas esperan;
  - los expertos: la parte que despiertan `bop` conversaciones (`1 − (1 − k/E)^b`, la spec `moe-leido`), lo leído por paso y con una sola;
  - las fallas en orden: contexto de más, la receta pide más GPUs, no caben los pesos o ni una conversación, cabezas que no se reparten, fila, más lento que la meta.
  - `sorteo(E, k, b, semilla)` prende los expertos de la rejilla (un ejemplo con semilla fija); `cajaDe(equipo)` lleva el equipo del resultado a una caja de 8 (B300 → DGX B300; B200 y GB200 → DGX B200; AMD, ninguna).
- **La página** (`giganteDe` y `htmlGigante` en `tools/build.mjs`, `content/simuladores/modelo-gigante.json`). Reusa la escena y las piezas de «El DGX por dentro» (`textos_de`, `hechos_de`, sin «Ármalo»). El panel: las dos paradas, 8 escenarios (Ergo en el B200, un millón de tokens, Ergo en FP8, Ergo en BF16, Kimi K3 en el B200 y en el B300, DeepSeek-V3 con 64 a la vez, Llama 3.1 405B denso), el modelo (los 19 del catálogo en tres grupos, más el tuyo si llegó), la caja, el formato, el contexto (de 2,048 a un millón), las conversaciones a la vez (de 1 a 1,024) y el KV en 8 bits. Las lecturas, las **8 columnas de memoria en HTML** (se ven sin WebGL), la rejilla de expertos de una capa, la consola y las notas de dónde sale cada número.
  - **En la escena** (`site/dgx.js`, `gigante(s)` y `estadoGigante()`): una columna «a rayos X» sobre cada GPU con cuatro mallas de instancias (hueco, pesos, KV, lo que rebasa: 4 llamadas de dibujo para las 8 GPUs), la etiqueta de la GPU más llena y el NVLink encendido cuando el modelo va partido. 206 llamadas a 375 px y 217 a 1440 (tope 250).
  - **Sin JavaScript**: la tabla de los 8 gigantes en las dos cajas (pesos, por GPU, KV, caben, velocidad, expertos con una y con 32, qué pasa), los escenarios, lo explicado desde cero (pesos, margen y programa, KV, expertos, la banda), «Lo que es aproximado» y los retos (la apuesta de los expertos, 6 metas y una pregunta para pensar). Cada número del texto es un marcador del build (`gg_*`), nada a mano.
- **El panel** (`site/gigante.js`): carga `/v/<BUILD>/calculadora/tablas.json` y corre `GI.caja` en cada cambio. `window.__gigante` para los checks.
- **La precarga desde «Corre tu modelo»**: `/simuladores/modelo-gigante/?desde=tu-modelo&calc=<tu consulta>&equipo=<la del resultado>&b=<tus conversaciones a la vez>`. El panel lee `calc` con `deConsulta` (lo que no viene es lo típico de la calculadora), pone tu modelo o tu ficha («Tu modelo: …» en la lista), la caja más parecida si el resultado era de varias cajas o un rack (y dice que eso es la parte B) y la vuelta a `/calculadora/tu-modelo/` con tus respuestas.
- **Los enlaces**: en el resultado de un gigante, «El modelo gigante» va primero (botón principal, con tu consulta) y luego «El DGX por dentro», «La escala» y «La fila de racks»; en la guía, el índice de un gigante empieza con «tu modelo en la caja» (`guia.armado.gigante`).
- **De pago**: `gratis: false`; la portada dice «De pago · abierto por ahora» («Paid · open for now») con `chip--pago`, porque todavía no hay cobro.
- **La ilustración** de la portada (`content/ilustraciones/modelo-gigante.svg`): la bandeja con una columna de memoria sobre cada GPU (una rebasada) y una capa de expertos.
- **Textos** en `es.json` y `en.json` (`simuladores.modelo-gigante`, `portada.pago`, `calculadora.tu_modelo.sims`, `calculadora.guia.a.gigante_memoria`); `idiomas.mjs` y `revisar.mjs` pasan.
- **Pruebas** (`tools/prueba.mjs`, sección «"Corre tu modelo", fase 5»): la caja contra `dimensionar(...).escalones.escala.configs` en 6 casos (Ergo, Ergo a un millón con 16, Kimi K3 en B300 con 12, 405B en FP8 con 8, DeepSeek-V3 con 64, GLM-5 con el KV en 8 bits en B300): n, copias, caben, pesos, KV y la banda iguales; las fallas (Kimi K3 en B200, Ergo en BF16, el contexto de más, la fila); el reparto por copia; la fórmula de los expertos; el sorteo; `cajaDe`; tu ficha por la consulta (GLM-5 como «Mi GLM») igual que la calculadora; la tabla sin JS; el chip de pago.
- **Check en el navegador** (`tools/check.mjs --solo gigante`): 375 px con WebGL, 1440 oscuro con WebGL y sin WebGL (los 8 escenarios, las columnas en HTML y en la escena, la rejilla, los controles, las metas, ≤ 250 llamadas); la precarga de Kimi K3 desde «Corre tu modelo» con los números que da la calculadora en node (125 conversaciones, 64.1 tokens/s); sin JS; el enlace desde el resultado y la guía. La página entró a `PAGES` (anchos, tema, globos, sin conexión) y al inglés.

**Decisiones tomadas sin preguntar**

1. **Parte A = paradas 1 y 2.** El simulador creció como el del DGX (motor, escena, panel, tabla, precarga, dos idiomas): las paradas 3, 4 y 5 van a la parte B, como dice la tarea.
2. **Una caja es la configuración «un servidor» de la calculadora**, no un motor aparte: así los números son los mismos por construcción y la prueba lo fija. Si la receta pide más de 8 GPUs, o los pesos no caben, la caja lo dice y pinta el modelo partido en las 8 para que se vea cuánto falta.
3. **Las conversaciones a la vez que llegan de la calculadora** son las que pediste (`b_pedido` o `a_la_vez`, hacia arriba), no las que caben: el panel las reparte y dice cuántas esperan, como la calculadora topa la banda en las que caben.
4. **La escena es la de «El DGX por dentro»** con columnas encima de cada GPU; la vista se va a «Las GPUs» al correr. La rejilla de expertos va en HTML (una capa: 8, 16 o 32 columnas según E), no en 3D: es más legible y no gasta llamadas de dibujo.
5. **El sorteo de la rejilla es un ejemplo** con semilla fija; las lecturas y la nota usan el valor esperado y lo dicen.
6. **El chip «De pago · abierto por ahora»**: el plan dice de pago cuando haya cobro; mientras, se ve y se usa entero.
7. **Ningún hecho nuevo**: todo sale de las tablas de «Corre tu modelo» (modelos, gigantes, recetas, mediciones) con sus fuentes; no se tocó `gpus.json` ni `equipos.json` de Sensei.

**Revisado a mano**

- Los 8 escenarios en el navegador: Ergo cabe en el B200 (78.5 GB por GPU de 162, 1,047 conversaciones, 177 tokens/s); a un millón con 16 caben 9 y esperan 7; en FP8 cabe 1 a un millón; en BF16 no caben los pesos (277 GB por GPU); Kimi K3 en el B200 pide 16 GPUs (vLLM) y no cabe; en el B300 cabe con 125; DeepSeek-V3 con 64 despierta 222 de 256 expertos (87 %) y lee 601 GB por paso; el 405B en FP8 va en dos copias de 4.
- La precarga desde `/calculadora/tu-modelo/?modelo=kimi_k3&contexto=131072&a_la_vez=12`: la caja dice lo que llegó, el panel da 125 y 64.06 tokens/s, igual que la calculadora.
- La página en inglés a 375 px en oscuro, y en vivo (`/en/simuladores/modelo-gigante/` corre: 1,047 conversaciones, 177 tokens/s).
- `npm run check` completo pasa (589 bien en las pruebas; todos los checks del navegador). En dos corridas salió un tropiezo que no es de esta fase y pasa solo: un tiempo agotado de «La escala» a 1024 oscuro y una ventana de 394 px en `/en/simuladores/tu-compu/` (dos corridas a la vez).

**Lo que falta (parte B y después)**

- **Parte B**: «Dos cajas» (el modelo partido entre dos DGX por InfiniBand: el cable por token de la calculadora, `m.cable`), «Se cae una» (se cae la copia entera; con otra copia contestan las demás) y «El rack» (NVL72: 72 GPUs en un dominio NVLink). La precarga ya lleva el equipo del resultado; hoy uno de varias cajas o de rack cae en la caja de 8 más parecida y lo dice.
- **Cobro**: cuando exista, `gratis: false` ya marca el simulador; falta la puerta.
- **Sin medición**, y sigue así: la velocidad es simulación salvo Kimi K3 en el DGX B300 (la medición pública coincide con el esperado).

**Notas para las fases que siguen**

- `GI.caja` devuelve todo lo que pinta el panel (`gpus`, `dentro`, `esperan`, `moe`, `fallas`, `banda`, `medicion`); para la parte B conviene un `dosCajas(T, r, …)` que reuse `evaluarCopia` con `servidores: 2` como `configGrande`.
- El panel acepta `?desde=tu-modelo&calc=…&equipo=…&b=…`; `modelo-vista.js` arma ese enlace con la consulta de `opts.enlace`.
- `escena.gigante(s)` en `site/dgx.js` toma `{ gpus: [{ pesos, kv, util, total } | null] × 8, etiqueta, nvlink }`; para dos cajas hace falta otra escena (la fila de racks) o dos DGX.

## Fase 6: lo que quedó

Hecha y publicada el 2026-12-09: la revisión final de hechos y de textos (es y en) de todo lo que agregaron las fases 1 a 5, más los pendientes que dejaron. Main `3fb0e0f`, BUILD `3e13d1515576`, verificado en vivo en `/sw.js`, en `/calculadora/tu-modelo/` y en `/simuladores/modelo-gigante/`, en español y en inglés. **Con esta fase el plan está completo, salvo la parte B de «El modelo gigante»** (abajo), que no se construyó.

Se hizo como la fase 8 de la calculadora: seis revisores en paralelo, cuatro de hechos con la web (los modelos chicos y medianos; los gigantes; los equipos y la renta; el software, las recetas y las mediciones) y dos de textos (la página `/calculadora/tu-modelo/`; el simulador, la guía y lo demás). Ningún revisor editó: cada uno dejó sus hallazgos con el «antes» exacto, y la sesión principal los aplicó con un script que comprueba que el «antes» siga igual. Cada hecho que cambió lleva `"consultado": "2026-12-09"` y una frase «Revisión final (2026-12-09): …» en su nota.

**Hechos (con la web, 2026-12-09)**

- **Los 19 modelos** (`modelos.json`, 165 hechos): los 19 `config.json` copiados son idénticos, byte por byte, a los de hoy en Hugging Face (los de Llama, contra las copias de unsloth). Los totales y activos de las cards, los conteos de los checkpoints (vueltos a sumar de los encabezados de los `.safetensors`), lo que pesa cada uno de los 35 formatos publicados (al byte), los contextos, las licencias (leídas enteras), los precios por API y las fechas cuadran. Se corrigieron notas:
  - `deepseek_v3_licencia`: la licencia no se llama a sí misma «OpenRAIL»; su Anexo A lista 11 usos prohibidos (el militar, entre ellos).
  - `ergo_licencia`: la prohibición de reconstruir los datos de entrenamiento es la cláusula 4 de la licencia, no de la política de uso.
  - `qwen38_24t_licencia`: la excepción por uso interno es solo de la segunda condición (la de US$50 millones), no de mostrar el nombre.
  - `glm5_contexto`: la card sí menciona 202,752, pero como el ajuste de una evaluación.
  - `minimax_m2_publicado`: los pesos estaban completos desde el 2025-10-23 (no el 25).
  - `llama70_contexto` y `llama70_publicado`: la fuente pasa a la model card oficial de Meta en GitHub.
  - `deepseek_v4_pro_checkpoint`: dice que tampoco se cuentan las 3 tablas fijas de ruteo `tid2eid` (I64).
  - El nombre «DeepSeek-V3 y R1» pasa a «DeepSeek-V3 / R1»: salía en español en las páginas en inglés.
- **Los equipos** (`gigantes.json`): cada número citado cuadra con su fuente. Cambió:
  - **El FP8 del DGX B300 es 4,500 TFLOPS densos por GPU**, no 5,000: su página da 72 PFLOPS con dispersión para 8 GPUs (hecho nuevo `dgx_b300_fp8_denso`). Los 5,000 del blog son el chip Blackwell Ultra en el GB300 NVL72, que se queda con ellos. La lectura del prompt en un DGX B300 sale ≈ 11 % más lenta.
  - **El GB200 NVL72 tiene sus propios TFLOPS** (5,000 FP8 densos por GPU, de su página: hecho nuevo `gb200_nvl72_fp8_denso`); ya no toma los de la B200 del HGX y el aviso `tflops_de_la_b200` deja de salir.
  - **El NVLink del GB300 NVL72** (1,800 GB/s por GPU, 130 TB/s el rack, de la arquitectura de referencia): hecho nuevo `gb300_nvl72_nvlink`.
  - **La potencia del DGX B300 en la calculadora es su máximo, 15 kW**, como el DGX B200 usa sus 14.3 kW máximos (la tarjeta del B300 ya usaba 15). La prueba de la luz del B300 en la guía pasa de 14.5 a 15 kW.
  - **Vera Rubin NVL72 ya tiene potencia publicada por NVIDIA** (227 kW en MaxP, documentación de DSX MaxLPS): hecho nuevo `rubin_nvl72_kw`, y sale de `sin_dato`.
  - **«La escala» pasa a los 142 kW de NVIDIA para el GB300 NVL72** (antes 135 kW de Lenovo), con `oficial: true`. Así la app da un solo número para el mismo rack, y su nota y sus textos ya no dicen que NVIDIA no publica la potencia (hoy es falso). Es un «hasta»; Lenovo da 135 de TDP y 155 de pico, y queda como hecho aparte. La de Vera Rubin en «La escala» ya no lleva `sin_revisar`.
  - El GB200 NVL72 se queda en los ≈ 120 kW de NVIDIA: los 132 de Supermicro son la capacidad de sus fuentes. El DGX B300 se queda en 8 × 288 GB (su guía); la nota cita que la capacidad de HBM «varía por SKU» y que la página de producto dice 2.1 TB sin explicar.
  - URLs que redirigían, actualizadas: Lenovo LP2357, la documentación de vLLM (sin `.html`), los blogs de LMSYS (`www.`) y los precios de DeepSeek.
- **El software** (`gigantes.json`): las 15 recetas se volvieron a pintar por GPU en recipes.vllm.ai y en el cookbook de SGLang: los 15 mínimos siguen iguales. Las líneas de código citadas de vLLM y SGLang siguen iguales hoy. Los cuatro documentos de la guía contestan 200. Se corrigieron:
  - `tp_multinodo_allreduce_paper`: el artículo dice que el all-reduce es «un cuello de botella común», no «el» cuello de botella.
  - Notas: los backends de expert parallel de SGLang; «PP2 × DCPEP8» en la receta de Kimi K3; SGLang reserva de 1 a 5 lugares de estado KDA por petición; su pool único opcional; solo la figura 3 de NVIDIA es «preliminar»; la medición de SGLang en el B300 es del 2026-09-05; la de Vultr con Ergo es en MXFP4 (`cruce.bits` = 4).
  - `ajuste.t_fijo` decía que la de Kimi K3 en B300 era «la única» medición con una conversación: no es cierto en la fuente (hay más en la misma tabla); ahora dice por qué se toma esa.
  - **Hechos nuevos**: `sglang_kv_fp8` (`--kv-cache-dtype fp8_e4m3`; cierra ese «sin dato») y `med_nvidia_dynamo_ergo_b200` (NVIDIA Dynamo: Ergo en MXFP8 en 8 B200, 82 tokens/s por usuario a 66 a la vez, con especulación y una traza sin tokens fijos). Esta no se cruza con la banda (no es una conversación, ni dice si es un DGX), y su página es la documentación «dev» de Dynamo; el «sin dato» de una conversación en un DGX sigue, con esta nota.

**Textos (es y en)**

- **La página** (`calculadora.tu_modelo`, 389 llaves por idioma): 54 cambios y 14 llaves nuevas. Lo falso contra el código o los datos:
  - las capas KDA decían «estado sin dato», y Kimi K3 sí lo trae;
  - el lugar decía que un servidor de 8 GPUs cabe en «un cuarto con aire», y el motor le pide un centro de datos (lo mismo en `calculadora.escalones.escala.d`);
  - el tiempo fijo decía que la medición es «de otro modelo» (es de Kimi K3);
  - TP + PP cruza el cable s − 1 veces, no «una por servidor»;
  - «ninguno de los tres» simuladores (ya son cuatro) y una «parte B» prometida;
  - «el KV pesa más que el modelo» solo con muchas conversaciones;
  - las capas dispersas y comprimidas no decían su índice ni su ventana;
  - faltaban textos: `motores.moonshot` (salía «moonshot» crudo con Kimi K2) y los nombres de las 6 cuentas nuevas (salía «kv-capas»).

  Además, definiciones antes de usar: model card, cuantizar, MLA, KDA, N+1, receta; «pasa tu meta» se leía al revés.
- **El simulador, la guía y lo demás** (364 llaves por idioma, más 10 entradas del glosario en inglés): 57 cambios. `[[pesos]]` y `[[token]]` sin texto pintaban «sus Parámetro» y «cada Token». El tiempo fijo por capa de expertos no estaba explicado en «desde cero» ni en «Lo que es aproximado». La comparación de Kimi K3 con su medición se presentaba como un acierto, y es el ajuste: ahora lo dice. **Cinco textos prometían la parte B en presente**: ya no la prometen; dicen lo que el simulador hace y mandan a «Corre tu modelo» para varias cajas y el rack. En inglés: «At Scale», «Run Your Model», comillas inglesas, «the vllm recipe» (era el id crudo del motor: `gg_kimi_receta_motor` ahora pasa por `motores`) y la entrada GQA del glosario (añadía «casi sin perder calidad», que el español no dice). En la guía, «tu tope es lo que tardará» (lo que tardará es lo medido) y la red InfiniBand describía tarjetas que ya trae el DGX.

**Los pendientes de las fases 1 a 5**

1. **El formato en los escalones chicos** (fase 4): con uno de los 7 modelos medidos, la Jetson, tu compu y la memoria unificada corren el formato de su preajuste aunque elijas otro, y el resultado callaba. Ahora sale el aviso `formato_del_escalon` con los bits de los dos («la cuenta corre el formato de 4.5 bits, no el tuyo de 16 bits»). La cuenta no cambia: es la medición que existe.
2. **«La escala» y el GB300** (fase 1, decisión 8): igualados a los 142 kW de NVIDIA (arriba).
3. **El DGX B300, «2.1 TB» y «~14 kW»** (fase 1): se queda la guía (2,304 GB) con la nota; la potencia de la calculadora pasa al máximo (15 kW).
4. **La bandera de KV en FP8 de SGLang** (fase 1, «sin dato»): cerrada.
5. **La potencia del rack Vera Rubin** (fase 1, «sin dato»): cerrada (NVIDIA). La del Helios sigue sin dato.
6. **Un contexto más largo que el del modelo** (visto aquí): solo salía «nada pasa». Ahora sale primero el aviso `contexto_pasa_maximo` con los dos números.
7. **La comparación de Kimi K3 con su medición** en «El modelo gigante» se hacía a 131,072 tokens contra una medición con 8,192 de entrada y 1,024 de salida: ahora se compara en las condiciones de la medición (sus tokens salen del `cruce`).
8. **Las cuentas propias** (`kv-capas`, `moe-leido`, `tiempo-fijo`, `pp`, `ep`, `sizing-modelo`) se atribuían a «IA Privada» con su id crudo: ahora dicen «cuenta «…» de esta app (en el formato de las calculadoras de IA Privada)», con su nombre; la de sizing enlaza a la herramienta de IA Privada que extiende.
9. Detalles de la vista: las eficiencias en porcentaje («al 70 %», no «al 0.7»); «50 páginas» y «1 conversaciones» sin decimales.
10. **Siguen sin medición**, y así se quedan: τ fuera de Kimi K3 en B300, α entre servidores, el estado de las capas Gated DeltaNet de Qwen3.8, la carga de los pesos en un B300 o en un rack, la primera lectura en los escalones chicos, una conversación de Ergo en un DGX (la de Dynamo es otra cosa), Kimi K3 en B200.
11. **Sin precio público**, y así se queda: el DGX B300 y los racks NVL72 (solo estimaciones de prensa y revendedores).

**Pruebas**

- `prueba.mjs` pasó de 589 a 596 bien (0 mal). Las nuevas fijan el aviso del formato en el escalón chico (es y en, sin marcadores), el aviso del contexto, el nombre y la atribución de las cuentas propias, las eficiencias en porcentaje y el formulario sin decimales de más. Se actualizaron las que fijaban los números viejos (el DGX B300 a 4,500 TFLOPS y 15 kW; el GB300 de «La escala» a 142 kW de NVIDIA).
- `npm run check` completo: el build y las pruebas (596 bien, 0 mal) pasan; de los checks del navegador, todos menos dos tropiezos de tiempo que pasan corridos solos (`--solo base` y `--solo dgx`, «todo bien»): «sin conexión» en español (el iframe de «Hazle una pregunta» no carga en sus 8 s; salió en las dos corridas completas, la de inglés pasa) y «las bandejas no vuelven a entrar» de «El DGX por dentro» a 1440 (salió en una de dos). Ninguno toca lo que cambió esta fase. Si el de «sin conexión» se repite en la próxima fase, conviene subirle la espera.
- Revisado a mano en el panel del navegador (375 px claro y 1440 px oscuro, es y en): `/calculadora/tu-modelo/` con Llama 3.1 8B en BF16 en el borde con 3 personas (sale el aviso «corre el formato de 4.5 bits, no el tuyo de 16 bits»; ahí se vio y se arregló «16.0 bits»), con Qwen3 32B a 131,072 (el aviso del contexto, en los dos idiomas) y con Kimi K3 (las fuentes «cuenta «El KV cache por grupo de capas» de esta app…» con su nombre); `/simuladores/modelo-gigante/` carga, dibuja y trae el ISL/OSL de la medición. Sin desbordes horizontales ni marcadores sueltos.

**Decisiones** (tomadas sin preguntar)

1. **Los revisores no editan**: proponen con el «antes» exacto y la sesión principal aplica. Así seis revisores no se pisan en `es.json` y `en.json` (760 KB cada uno).
2. **El FP8 del DGX B300 sale de su página, no del chip**: el servidor puede limitar la potencia de sus GPUs; el número del producto manda. Mueve resultados (≈ 11 % el prefill en B300), y las pruebas se actualizaron.
3. **El precio por API de Qwen3.8 27B no se agregó**: Model Studio lo lista (US$0.50 / US$3.00), pero su card todavía dice que el servicio «llega pronto», y agregarlo cambiaría el resultado de uno de los 7 modelos de la calculadora de tareas. Queda anotado.
4. **DeepSeek-V4-Pro sigue con el repositorio «preview»**: desde el 2026-08-13 existe `deepseek-ai/DeepSeek-V4-Pro-0813`, la versión oficial (892.7 GB, 2 capas más). Cambiarlo es una decisión de catálogo para el usuario (abajo).
5. **Los contextos de Mistral Large 4 y DeepSeek-V4-Pro se quedan en 1,000,000** (lo que dicen sus cards, «1M»), aunque su `config.json` dice 1,048,576: es el lado seguro.
6. **La medición de Dynamo entra como hecho, no como cruce**: no es una conversación sola, usa especulación y viene de la documentación «dev».
7. **La parte B no se construyó** (la tarea lo pedía así); los textos ya no la prometen.

**Lo que queda fuera del plan**

- **La parte B de «El modelo gigante»**: las paradas 3 «Dos cajas», 4 «Se cae una» y 5 «El rack» (fase 5, «Lo que falta»). Pide un `dosCajas(T, r, …)` que reuse `evaluarCopia` con `servidores: 2` y otra escena (la fila de racks o dos DGX). Mientras, la precarga de un resultado de varias cajas o de un rack cae en la caja de 8 más parecida y lo dice. Una sesión, si el usuario la pide.
- **La escena de «El modelo gigante» siempre es el DGX B200**: con el B300 elegido, su descripción y la tarjeta de energía heredada de «El DGX por dentro» (14,300 W, cinco fuentes) siguen siendo del B200. Las columnas y los números sí son del B300. Va con la parte B.
- **Para el usuario**: ¿el catálogo pasa a `DeepSeek-V4-Pro-0813`? ¿Se agrega el precio de Qwen3.8 27B por API? ¿Una sola regla para las recetas (solo el hardware «verificado» de la receta o también el de sus variantes)? Hoy Kimi K3 toma la H100 de una variante y Qwen3.8 2.4T no toma la B200, la GB200 ni la MI355X de las suyas.
- **Para una sesión de Sensei** (`gpus.json` y `equipos.json` no se tocaron):
  - `gpus.json`, B200 en RunPod (Secure): US$7.99 → **US$8.99** (página del 2026-12-03); la Community sigue en 5.98 y no está.
  - `gpus.json`, B200 en Lambda: el número (7.69) sigue bien; su nota («a partir del 16-nov, con sesión») está vieja.
  - Les faltan, con fuente en `gigantes.json`: la B300 (288 GB, 8,000 GB/s, 4,500 TFLOPS FP8 densos en el DGX y 5,000 en el GB300), la B200 de 186 GB de los racks (5,000 FP8), la Rubin (288 GB) y la MI455X (432 GB); en `equipos.json`, el DGX B300 y los racks NVL72 (sin precio).
  - Lo demás de la B200, la H200 y la MI355X cuadra con las páginas de hoy.
- **Detalles de texto que quedan** (no son errores): la lista de formatos del resumen repite «publicado»; DeepSeek-V4-Pro muestra dos cuentas con el mismo título (sus dos razones de compresión); «a la vez en el pico: 1.0» con decimal; «Lo que todavía no calcula» encima de «quedan fuera a propósito»; la tolerancia del 5 % y los cortes del catálogo (40B, 500B) escritos a mano; la consola de ejemplo del simulador dice `vllm serve` aunque la receta sea de SGLang; el glosario de IA Privada (`content/datos/glosario.json`, de otro dueño) usa `[[pesos]]` sin texto en `open-weight`. Con un modelo chico en la Jetson, tu compu o la memoria unificada, las tablas del contexto y de las precisiones se calculan en el DGX B300 (lo dicen: es la caja de referencia desde la fase 3), no en el equipo chico elegido.

## Parte B de «El modelo gigante»: lo que quedó

Hecha y publicada el 2026-12-09: las paradas 3 «Dos cajas», 4 «Se cae una» y 5 «El rack» del simulador 16, en español y en inglés. Main `3039607`, BUILD `2647e0e83450`, verificado en vivo en `/sw.js`, `/simuladores/modelo-gigante/` y `/en/simuladores/modelo-gigante/`. **Con esto el plan «Corre tu modelo» queda completo.** El simulador sigue de pago, con el chip «De pago · abierto por ahora».

**El motor** (`motor/gigante.mjs`): sin cuentas nuevas. La caja de la parte A se generalizó en `montar()`, que llama a `evaluarCopia` de `motor/modelo.mjs` como `configGrande` de la calculadora: `servidores`, `nodos`, `reparto` y el rack (72 GPUs, reparto «auto»: expertos con un MoE, cada capa con un denso). Encima van tres funciones públicas:

- `dosCajas(T, r, { caja, servidores, reparto, b })`: una copia en 2 a 8 DGX. El cable es el de la calculadora (t₀ + b × t_b). Además se dice cuántas veces se cruza la fibra por token (s − 1 por capas; 2 × capas MoE por expertos; 2 × L cada capa entre todas), la espera fija (α) contra el tráfico, y lo que daría una sola caja.
- `seCae(T, r, { montaje: una | dos | n1, … })`: la GPU 3 se cae y apaga su copia entera. Se calcula cuántas conversaciones se cortan y cuántas copias siguen. Volver es cargar su parte de los pesos con `cargaS` de la guía (U.2 y red, con los caminos del DGX B200; en el B300 se dice). N+1 cuesta una copia más, en cajas, kW y precio de la calculadora (el B300 no tiene precio público).
- `rack(T, r, { equipo })`: GB200 o GB300 NVL72, sus kW y su NVLink por GPU (hechos de `gigantes.json`).
- `paradaDe(equipo, { s, nodos })`, para la precarga:
  - un DGX abre «Una caja»;
  - una copia en varios abre «Dos cajas»;
  - una copia en cada uno abre «Se cae una» con N+1 (con más de 2, se dice);
  - un NVL72 abre «El rack»;
  - AMD no abre ninguna.

  `cajaDe` se queda (sus pruebas siguen).
- La calculadora ahora manda `s`, `nodos` y `rep` en el enlace a «El modelo gigante» (`site/modelo-vista.js`) cuando el resultado lleva varios servidores. **La advertencia «la parte B no existe» se quitó** (`precarga.parte_b`, `precarga.equipo_r`).

**La escena y el panel** (`site/gigante.js`, `site/dgx.js`, `site/arma.css`): la escena sigue siendo el DGX de «El DGX por dentro».

- «Dos cajas»: las columnas de la primera caja y el camino a la red (PCIe → ConnectX → OSFP → fibra) encendido, con la fibra como cuello y su etiqueta.
- «Se cae una»: la GPU 3 en rojo (la caja `gpu_caida` de Xid 79) y las columnas de su copia vacías.
- «El rack»: sin columnas, con el NVLink encendido y la nota de que el rack en 3D está en «La escala».

En HTML, las columnas van agrupadas por caja (con «Caja n» y la línea de la fibra entre la 1 y la 2) o en 18 bandejas de 4 en el rack. Cada parada tiene sus lecturas:

- la fibra en cada token y lo que daría una sola caja;
- si se cae la GPU 3, volver a cargar y lo que cuesta N+1;
- la luz del rack y su NVLink por GPU.

También tiene sus escenarios (6 nuevos), su frase, sus notas (de dónde sale cada número; α es un supuesto), su consola (`vllm serve --tensor-parallel-size 8 --pipeline-parallel-size s`, `--enable-expert-parallel`, «Xid 79… has fallen off the bus») y 3 metas nuevas: Kimi K3 en dos B200, que alguien conteste y Ergo BF16 en el rack.

**Arreglado lo que quedó de la fase 6:** con el DGX B300 elegido, la tarjeta de la luz decía la del B200 (14,300 W, cinco fuentes). Ahora dice los 15 kW y las 12 fuentes del B300 (`gigantes.json`); con dos cajas, su suma; en el rack, sus kW de NVIDIA. Bajo la tabla «La luz» (que es la del DGX B200 por dentro) sale una nota con lo que elegiste, y la descripción del lienzo también cambia.

**Contenido** (es y en):

- `paradas`, `escenarios`, `retos` y `avisos`.
- 4 bloques nuevos en «desde cero»:
  - las tres formas de partir una copia;
  - la latencia contra el tráfico del cable, con la analogía de la caseta de cobro;
  - si se cae una GPU, con la de la cadena y Xid 79;
  - el NVL72.
- La sección `#dos-cajas-y-el-rack`: la tabla de 4 modelos × 4 montajes (dos DGX B200, dos DGX B300, GB200 y GB300) y «Los números», 18 hechos cada uno con su fuente y fecha. α (10 µs) va como «supuesto, sin medición».
- Los textos que decían que el simulador no hace varias cajas ni el rack ahora dicen lo que hace: `resumen`, `linea`, `eyebrow`, `avisos`, `sigue`, `calculadora.tu_modelo.sims_honesto` y la guía (`gigante_dos`).
- Los números son los de `gigantes.json`, revisados con la web el 2026-12-09 en la fase 6: 120 kW (GB200, NVIDIA «≈»), 142 kW (GB300, NVIDIA «hasta»), 1,800 GB/s de NVLink por GPU, 400/800 Gb/s de red por GPU, 15 kW y 12 fuentes del B300. Esta parte no hizo una revisión nueva con la web.

**Pruebas**

- `prueba.mjs`: de 596 a 622 bien (0 mal). Las 26 nuevas fijan:
  - 13 montajes de la calculadora (escalón «racks»: varios B200/B300 por TP o PP, GB200 y GB300 con Kimi K3, Kimi K3 BF16, Ergo BF16 y Llama 405B BF16) con lo mismo por copia: GPUs, conversaciones, velocidad y cable;
  - los cruces (1 con dos cajas por capas, 7 con ocho, 126 de Ergo por expertos) y la falla «reparto» de un denso por expertos;
  - la caída (con una caja se cortan las 16 y nadie contesta; con N+1 sigue otra; con dos cajas cada una recarga su mitad);
  - el rack (120 y 142 kW, 72 GPUs en 18 bandejas, 1,800 GB/s);
  - `paradaDe`;
  - el enlace de la calculadora con `s`, `nodos` y `rep`;
  - las dos tablas sin JavaScript en los dos idiomas;
  - que ya no se promete la «parte B».
- `check.mjs --solo gigante`: dos corridas nuevas (375 claro y 1440 oscuro, con WebGL) recorren las tres paradas, la escena (la fibra, la GPU caída, el NVLink sin columnas, ≤ 250 llamadas de dibujo), la luz del B300 y la vuelta a una caja. Dos precargas nuevas (Kimi K3 BF16 → 3 DGX B300 por TP; Kimi K3 → GB200 NVL72) dan lo mismo que la calculadora por copia.
- `npm run check` completo: todo bien a la primera (622 bien en `prueba.mjs`; los checks del navegador, «✓ todo bien»). Esta vez no salieron los dos tropiezos de tiempo conocidos («sin conexión» y «las bandejas» a 1440).
- Revisado a mano en el panel del navegador, 375 px claro y 1440 px oscuro, en es y en. Ahí se vio y se arregló:
  - los botones de escenario de otras paradas seguían a la vista (una regla `display: flex` le ganaba a `[hidden]`);
  - el NVLink del rack salía «—» (el hecho horneado es un objeto);
  - «1 veces», «1 conversaciones» y «(GB)» repetido.

**Decisiones** (tomadas sin preguntar)

1. La escena sigue siendo el DGX (no hay un modelo 3D de dos cajas ni del NVL72): lo de varias cajas y el rack se ve en las columnas HTML, y la escena enciende el camino que toca.
2. La GPU que se cae es siempre la 3: la que ya tiene su caja de Xid 79 en la escena.
3. «Se cae una» muestra dos cajas como máximo. Con más, la precarga lo dice («tu resultado lleva n cajas; aquí se ven dos»).
4. «Dos cajas» acepta de 2 a 8 servidores (los botones son 2, 4 y 8; la precarga puede traer 3, 5…), para dar los números exactos de la calculadora.
5. Volver a cargar en un B300 usa los caminos del B200, y se dice: los del B300 no están publicados.
6. N+1 se cobra en kW y en el precio de compra de la calculadora; el B300 dice «sin precio público».

**Pendiente**

- Sigue sin medición α entre servidores (10 µs es el supuesto de la calculadora), igual que la carga de pesos en un B300 o un rack y cualquier medición de una copia en varias cajas.
- Sin escena 3D propia para dos cajas ni para el NVL72 (el rack 3D vive en «La escala»).
- El cobro del simulador (decisión del usuario).

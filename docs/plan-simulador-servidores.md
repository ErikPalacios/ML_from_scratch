# Plan: simulador de servidores de IA

Versión 2 del 2026-12-02. Junta el borrador con la crítica que le hizo Fable 5.2 ese mismo día, aplicada completa a pedido del usuario, y las decisiones que el usuario tomó después (sección 11): se llama **«Arma tu servidor»**, es una **app aparte que cobra** como How Its Wired (sección 6), lleva inglés al final y la Ronda espera a que termine el simulador.

Marcas en las cifras: **[web]** verificado en la web el 2026-12-02 · **[repo]** sale de la app · **[cuenta]** calculado con las fórmulas de la app · **[por verificar]** todavía no se confirma.

## 1. Qué es y para qué

Es un simulador interactivo para **montar servidores de IA propios**, desde la computadora que ya tienes hasta la gran escala de las noticias. La idea viene de How Its Wired (howitswired.org), que enseña la electricidad de una casa con 37 lecciones en 3D. Aquí se toma su forma, no su contenido.

Cada unidad es un **simulador** (no «lección»: esa palabra ya es otra cosa en IA Privada; hasta la fase 1 se llamaban «retos», y el usuario pidió el cambio el 2026-12-02: «llámalos simuladores, que sea atractivo»). Lo principal es la escena y lo interactivo; las metas, la apuesta y la pregunta de transferencia son **retos opcionales dentro del simulador**, plegados, nunca lo primero que se ve. Cada simulador tiene:

- **Un escenario principal**, de dos tipos:
  - `banco`: la escena 3D, cuando el tema es físico (energía, aire, montaje: qué cabe, qué se conecta, por dónde sale el calor).
  - `flujo`: el diagrama vivo de la petición, cuando el tema es VRAM, KV cache, cola, batching o TTFT. Esas cosas no tienen forma en el espacio, y ponerles un banco 3D sería adorno.

  En celular, solo el principal va arriba.
- **La pantalla**: una ventanita donde la respuesta se escribe a los tok/s simulados, después del TTFT simulado. Es el equivalente del foco que prende en How Its Wired: 3 contra 47 tok/s se siente, un número no.
- **Telemetría por simulador**: 3–4 lecturas con color (verde o ámbar), no siete fijas, y una **frase de estado** en vivo («Circuito al 91 %: aguanta, pero sin margen»).
- **Capas** Datos / Energía / Calor, con un solo flujo animado a la vez. En la capa Datos, las fichas que corren son peticiones de entrada; los tokens de salida se ven en la pantalla.
- **Un panel** con Objetivo, Piezas (el estado de cada pieza como texto vivo, que también es el equivalente accesible de la escena), Flujo y Cuentas.
- **Retos opcionales**, en un panel plegable: la **apuesta** («¿se bota o no?»), las **metas**, **fallas a propósito** con su **precio** (tarjetas equivocadas, minutos de SLA perdidos) y una **pregunta de transferencia**.
- **Explicaciones de una o dos líneas** por proceso: al tocar la pieza en la escena o su botón debajo («Qué pasa aquí»). Lo largo (cuentas, tabla del p95, qué estoy viendo) se pliega al final.

**Para quién:** lectores de IA Privada que quieren ver lo que las lecciones explican con números, y gente nueva que llega por el simulador. Cada término lleva su globo del glosario, así nadie necesita haber leído antes. La teoría se queda en las lecciones; el simulador enlaza la suya.

**Por qué funciona aquí:** lo difícil de How Its Wired es la física. Nosotros ya tenemos buena parte hecha y revisada, en las calculadoras de IA Privada (VRAM, velocidad, sizing, offload, circuito, comunicación entre GPUs, TCO), en `gpus.json` y `equipos.json`, y en las fichas de los 6 casos. Lo que falta (el tiempo, el calor, el breaker, el UPS) se modela aparte y se dice (sección 4).

**Dónde vive:** una app aparte con su subdominio (por ejemplo `arma.trueml.app`, decisión 11.1), no una sección de IA Privada. IA Privada es gratis y se queda gratis; mezclar simuladores de pago dentro de un curso gratuito confunde, y el cobro necesita cuentas y un servidor que las apps estáticas no tienen. Los datos y las fórmulas no se copian a mano: `apps/trueml/sync.mjs` ya copia `gpus.json` y `equipos.json` a cada app, y se extiende para copiar también las calculadoras y las fichas de los casos. Cada simulador enlaza su lección en IA Privada, y cada lección enlaza su simulador.

## 2. Lo que aprendimos de How Its Wired

Revisado en el navegador el 2026-12-02 **[web]**:

- three.js r187 con piezas hechas en código (`RoundedBoxGeometry`), sin modelos importados; ≈ 565 KB de JavaScript empaquetado. Por encima usa React con TanStack Start.
- La pestaña por omisión es **«Circuit»**: el esquemático vivo, una frase de estado y los controles. No el texto.
- Controles duplicados: clic en la pieza 3D o botones ON/OFF abajo. Telemetría fija arriba con metas (Goals 0/3).
- En celular el canvas mide **375 × 260 px** y nada queda fijo al deslizar. Ahí caben 5–7 piezas gordas, no un rack completo. Con viewport de celular, el banco tardó más de 4 s en pintar (era emulación; hay que medirlo en un teléfono real).
- Antecedente parecido: PC Anatomy (three.js, septiembre de 2026). Lo primero que le pidieron fue un modo de armado **[web]**.

- El cobro: las lecciones 1 y 2 son gratis y sin cuenta; las 37 se desbloquean con un pago único de US$5, o US$10 con el pase que incluye su otro curso. La compra queda ligada a una cuenta de Google y sirve en cualquier dispositivo; el progreso se guarda en el navegador.

**Lo que copiamos además de la forma:** el modelo de cobro (sección 6).

**Lo que no copiamos:** el framework (seguimos con JS sin framework) ni su contenido.

**Nuestra experiencia en 3D interactivo es cero.** `apps/video-portada/personaje/hamster-3d.html` es un cuadro fijo cargado desde CDN, sin bucle, clics ni cámara. El plan cuenta con eso: el 3D llega en la fase 2, después de que el motor y el flujo ya valen solos.

## 3. La escalera

### Orden de lectura: de lo chico a lo grande

**La portada empieza con la Jetson** (decidido el 2026-12-02): como How Its Wired empieza con un foco, el simulador 1 es «Tu primera IA en una Jetson» (cargar un modelo chico y verlo escribir) y «Hazle una pregunta» es el 2. La galería de la portada sigue este orden (`content/galeria.json`); lo que no está construido sale como «próximamente».

| Escalón | Hardware | La pregunta que contesta |
|---|---|---|
| 1. Tu compu | Lo que ya tienes: RTX 2060, RTX 3060 12 GB, RTX 4090/5090 | ¿Qué corre en lo que ya tengo, y cuándo deja de valer la pena? |
| 2. La caja de memoria unificada | Jetson Orin Nano Super, Mac mini, DGX Spark o Jetson AGX Thor, Mac Studio | Mucha memoria en una caja chica: cabe, escribe bien, pero ¿cuánto tarda en leer? |
| 3. La workstation | 1–2 GPUs en una torre | ¿Réplicas o tensor parallel? ¿Cuándo hay que llamar al electricista? |
| 4. El servidor del despacho | 4U con 3–4 L40S o 2 RTX PRO 6000 Server Edition | ¿Cuántas personas atiende bien, y qué pasa si se cae una réplica? |
| 5. El cuarto | Circuitos, UPS, aire, rack, red, BMC | ¿Qué necesita el edificio para que el servidor no se apague? |
| 6. La escala (visita, 1–2 simuladores) | HGX B200, rack NVL72 | ¿Por qué esto no cabe en una oficina? |

Cada escalón cierra con las mismas tres preguntas: **a cuántas personas atiende, cuánto cuesta por persona al mes, y qué pasa si lo rentas o lo mandas a colocation**. La lección de TCO ya concluye que el servidor propio se justifica por privacidad, no por precio, y el simulador lo debe mostrar.

**Sobre la Jetson:** se queda, como pidió el usuario, pero dicha con honestidad. Es la caja más chica que se compra y es hardware de borde (robots, cámaras), no el primer servidor de una oficina. El caso de la fábrica ya descarta una AGX Thor porque «un kit de desarrollo no es un equipo de planta» **[repo]**. La Jetson y el Mac comparten física (memoria unificada), por eso van en el mismo escalón.

### Orden de construcción: primero lo que las empresas compran

Los 6 casos de la app compran lo mismo: un servidor de rack 4U con 2–4 tarjetas PCIe **[repo]**. Por eso se construye primero el servidor del despacho y el cuarto, y después tu compu, la memoria unificada, la workstation y la escala. Si el proyecto se corta en la fase 4, lo de empresa queda completo.

### Metas y fallas por escalón

Las roturas que más enseñan cumplen tres cosas: funcionan en la demo y fallan el día que importa, son silenciosas y tienen precio.

| Escalón | Metas | Fallas para provocar | De dónde salen los números |
|---|---|---|---|
| Tu compu | Meter un 8B en Q4 completo en la VRAM. Encontrar cuántas capas en RAM dejan de valer la pena. | Offload: ≈ 47 → 12.5 → 7 tok/s (todo en GPU, mitad, todo en CPU) con un 8B en Q4 en una RTX 2060 con DDR4 de dos canales; los 2–3 tok/s solo salen con un 32B. En Windows el driver derrama a memoria compartida: no truena, se arrastra. `-np 4` reparte el contexto y el prompt largo da HTTP 400. Fuente por debajo de la recomendada (RTX 5090: 1,000 W de sistema **[web]**). La ranura x4, como mito: con una sola GPU casi no cambia los tok/s, solo la carga. | Calculadora de offload **[cuenta]**, corregida con una medición en la máquina del usuario; el derrame **[web, foros]**; `-np` **[repo, Dojo]** |
| Memoria unificada | Cargar un 3B y verlo escribir a ≈ 43 tok/s. Meter el 32B del despacho en un Mac Studio y darle el prompt de 6,000 tokens. | «8 GB no son 8 GB»: quitar el escritorio libera ≈ 800 MB, y sin él no hay error limpio sino swap. Cargar los pesos desde la microSD: 1–2 min contra ≈ 2 s del NVMe. Q2 contesta basura y no es más rápida que Q4. El prefill largo: ≈ 6 s en M5 Ultra, ≈ 30 s en M4 Max. | NVIDIA y Jetson AI Lab **[web]**; la tabla de calidad del Dojo **[repo]**; el prefill, tabla de llama.cpp escalada por tamaño **[cuenta]** |
| Workstation | Réplicas contra TP=2. Pasar de 1 a 2 GPUs: de «se enchufa» a «llama al electricista». | Tarjeta pasiva (sin ventilador) en una torre. Tarjetas apiladas donde la de arriba respira el escape de la de abajo. Circuito compartido: alguien prende el microondas. TP=3 no arranca (64 cabezas). Ranura x4 con TP: 7.9 GB cruzan el enlace en un prefill de 6,000 tokens, 0.25 s en Gen4 x16, ≈ 1 s en Gen4 x4, ≈ 2 s en Gen3 x4. | Puget Systems: 3 de 4 RTX 2080 de ventiladores con throttling (2018, −30 % en render); cuatro RTX 3090 de turbina, de 73 a 80 °C sin frenar (2020; el «74 contra 66 °C» era el promedio de Tom's Hardware) **[web]**; el enlace **[cuenta]**. *Hecho en la fase 7.* |
| Servidor del despacho | TTFT p95 ≤ 2 s a 0.21 preguntas/s. ≥ 20 tok/s con 8 conversaciones a la vez. Aguantar la caída de una réplica. | Prefill de 2.38 s con el servidor vacío. Balanceador al azar: p95 de 4.2 contra 2.38 s. «Caben 8, solo 2 van rápido» por L40S. Se cae una réplica en la hora pico: 533 < 750 preguntas/h. El expediente de 33–40 mil tokens: 8.7–10.6 GB de KV. La novena conversación espera en fila; preemption con la memoria recortada. | Ficha y lecciones **[repo]**; las dos últimas, probadas en el Dojo **[repo]** |
| El cuarto | Dos circuitos de 20 A a 220 V. Apagar bien con el UPS. Pasar el fin de semana entre 18 y 27 °C. La BMC en su VLAN. | El servidor en un contacto de pared a 127 V: 46 % en reposo, 91 % en oficina, 138 % en el pico; se bota a los minutos, el día que todos preguntan. La redundancia de mentira: a 127 V cada fuente da 1,000 W, y con un circuito caído quedan 2 × 1,000 W para 2,500 W. Viernes a las 19:00 se apaga el aire del edificio y el throttling es silencioso. UPS sin cable de señal. BMC expuesta a internet. | `el-cuarto.md` **[repo]**; curva del breaker **[web]** (Square D QO, fase 2); autonomía del UPS **[web]** (la tabla de Eaton del 9PX6K, fase 4A) |
| La escala | Meter un HGX B200 en el cuarto del despacho: 68 A, 4.1 toneladas de aire. | Radio de la falla: con TP=8, un error en una GPU tumba las 8; con 8 réplicas se pierde 1/8. El aire que haría falta para un rack de 120 kW. | `el-cuarto.md` **[repo]**; DGX B200, NCCL, el aire por kW de NVIDIA **[web]**. *Hecho en la fase 7.* |

**Lo que se quitó del borrador porque enseñaba algo falso:**

- La KV cache «llenándose» hasta el OOM: vLLM y llama.cpp reservan la KV al arrancar **[web]**. En su lugar, tres barras: pesos, reserva de KV y KV en uso.
- El breaker que se bota con 2–4 GPUs en torre: 2 RTX 5090 + 350 W = 1,500 W = 12.4 A a 127 V, el 83 % de 15 A **[cuenta]**. Un breaker sostiene el 100 % y dispara al 135 % en ≤ 1 h y al 200 % en ≈ 2 min (UL 489, fuentes secundarias **[web]**). Incumplir la regla del 80 % es otra cosa, y se dice así.
- «TP sin NVLink» como falla: ninguna tarjeta PCIe de la escalera tiene NVLink. Por PCIe 4.0 cuesta ≈ 7 % del paso de decode y ≈ 0.25 s de prefill **[repo]**: es un costo, no una falla. NVLink va al escalón de la escala.
- «Mucha memoria y poco ancho de banda» para el Mac: el M5 Ultra tiene 1,200 GB/s contra 864 de la L40S **[repo]**. Lo que le falta es cómputo para el prefill: «cabe y escribe bien, pero tarda en leer».
- «Un nodo lento frena a todos»: es de entrenamiento distribuido; con réplicas de inferencia no pasa. Se cambió por el radio de la falla.
- «Una fuente muere y no pasa nada»: solo es cierto a 220 V.

### Regla de los números

Ningún número se escribe a mano en el texto de un simulador. Todo sale de datos con fecha y con origen, y en pantalla cada número dice de dónde viene: **medido > herramienta > simulación**.

Dos casos donde la fórmula no basta:

- **La eficiencia fija de 0.7** no aguanta fuera de los centros de datos. En la Orin Nano Super, con 4.5 bits por peso supuestos, los 7 modelos que mide NVIDIA dan de 0.47 a 0.91 **[cuenta sobre datos web]**. En los escalones 1–2 se usan mediciones publicadas o propias.
- **La calidad no tiene fórmula.** «Q2 contesta basura» sale de una tabla medida, la del Dojo: Q8 12/12, Q4_K_M 12/12, Q2_K 0/12, y Q2 a 161 contra 164 tok/s de Q4 **[repo]**.

### Simuladores de los 6 casos (en lugar de un modo libre)

Un modo libre abierto sería un configurador con reglas de compatibilidad sin fondo, y alguien tomaría sus veredictos como consejo de compra. En su lugar: un simulador por caso (despacho, clínica, fábrica, financiera, gobierno, SaaS) sobre el banco del servidor. Todos usan el mismo chasis y sus fichas ya traen las metas: TTFT, tok/s, N+1 y presupuesto. *Hecho en la fase 4B (ver «Los 6 casos: lo que quedó»).*

### Datos que faltan

Se agregan en la fuente de Sensei (`gpus.json`, `equipos.json`) o en `content/banco/`, cada uno con fuente y fecha, y pasan por revisión de hechos con web.

**Equipos:**

| Equipo | Cifras | Estado |
|---|---|---|
| Jetson Orin Nano Super | 8 GB, 102 GB/s, modos de 7, 15 y 25 W, 67 TOPS INT8 con sparsity (33 densos), 17 TFLOPS FP16, US$249 (**US$399 desde julio de 2026**, tabla de NVIDIA), microSD o NVMe para el sistema (desde JetPack 7.2 ya no hay imagen para la microSD: se instala desde una memoria USB) y dos M.2. Medido por NVIDIA con MLC en INT4: Llama 3.2 3B 43.07 tok/s, Llama 3.1 8B 19.14, Gemma 2 9B 9.21. El kit original tenía 68 GB/s: los modos de energía cambian relojes, no solo watts. | **[web]** |
| Jetson AGX Orin 64 GB | 204.8 GB/s, 15–60 W, 275 TOPS (INT8 con sparsity, GPU más DLA), kit US$3,499 desde julio de 2026 (salió a US$1,999 en 2022, con 32 GB); FP16 43 TFLOPS densos. Generación anterior. | **[web]** (2026-12-03) |
| Jetson AGX Thor | 128 GB, 273 GB/s, 40–130 W, 2,070 TFLOPS FP4 con sparsity, US$3,499 al salir y **US$5,499** desde julio de 2026. La T4000: 64 GB, 40–70 W. | **[web]** (2026-12-03); disponibilidad de la T4000 **[por verificar]** |
| RTX 2060 | Escritorio: 6 GB, 192 bits, 336 GB/s, 160 W, 500 W de sistema. Laptop: 336 GB/s y 80–90 W (Max-Q: 264 GB/s, 65 W), de Wikipedia. Sin medición de llama.cpp: se estima con la 2060 SUPER. | **[web]** (2026-12-03); cuál tiene el usuario, decisión 11.6 |
| RTX 3060 12 GB | 192 bits, 360 GB/s (TechPowerUp), 170 W, 550 W de sistema, PCIe 4.0; llama-bench 75.57 y 2,137.5 | **[web]** (2026-12-03) |
| Rack NVL72 | «NVL72» nombra tres generaciones: GB200 (≈ 120 kW, guía del DGX GB200 de NVIDIA), GB300 (NVIDIA no la publica; Lenovo: 135 kW TDP, 155 de pico) y Vera Rubin (antes NVL144; NVIDIA no la publica; Lenovo: hasta 227 kW en MaxP y 187 en MaxQ). Se nombra siempre la generación. | **[web]** (2026-12-03, fase 7) |

**Datos que no son de GPU:**
- umbrales térmicos por GPU;
- ~~ancho de banda de DDR4 y DDR5~~ (fase 6);
- velocidades de PCIe (fase 6), microSD y NVMe (la Jetson);
- ~~curva de un interruptor de 15 A de fabricante y la norma mexicana equivalente~~ (hecho en la fase 2: Square D QO y NOM-001-SEDE-2012, ver «Enchúfalo: lo que quedó»);
- ~~tabla de autonomía de un UPS de 5–6 kVA a 2.5 kW (la del fabricante, no Wh ÷ W)~~ (hecho en la fase 4A: la del Eaton 9PX6K, ver «El cuarto: lo que quedó»);
- ~~bits por peso reales de GGUF~~ (fase 6: Q4_K_M 4.8944, Q8_0 8.5008, Q2_K 3.1593 del README de llama-quantize; el 3.35 de Q2_K era otro modelo) (la fórmula de pesos de la app es la de AWQ, con tablas en 16 bits);
- ~~tasas de prefill medidas~~ (fase 6: las tablas de llama.cpp #15013 y #4167), incluidas las de Apple y la DGX Spark, que hoy no tienen TFLOPS en `gpus.json` (la herramienta contesta «Sin pico publicado»). Referencia, llama.cpp #4167 con Llama 2 7B Q4_0 **[web]**: M5 Ultra 179 tok/s y 4,945 de prefill; M4 Max 83 y 886; RTX 4090 186 y 11,993;
- ~~potencia de sistema recomendada por NVIDIA para cada tarjeta de consumo~~ (fase 6).

## 4. El motor

Dos capas, probadas en node:

```
estado (piezas + controles + carga)
   ├─ estatico(estado)        → telemetría de estado estable (las calculadoras)
   └─ paso(estado, dt, rng)   → lo que cambia con el tiempo
                                        ↓
              flujo vivo, pantalla, banco 3D, metas, fallas
```

**La capa estática no reescribe ninguna fórmula.** Hoy las fórmulas son texto dentro de cada JSON de `content/calculadoras/`, y la de los pesos está copiada en 4 calculadoras **[repo]**. El motor evalúa esas mismas specs con `evaluar()` (de `tools/calculadora.mjs`) y un adaptador de nombres. Si una fórmula cambia en la calculadora, cambia en el simulador.

**La capa con tiempo** cubre solo cinco procesos: la cola, la carga de pesos, la temperatura, la batería del UPS y el interruptor. Es determinista, con semilla, y tiene reloj con pausa y ×1, ×10, ×600. Las metas tienen memoria (se cumplen y se quedan) y hay metas por evento («provoca el apagón», «apaga bien antes de que se acabe la batería»).

Tres modelos nuevos que no deben ser lineales:

- **Calor**: la lección del cuarto dice que los 5.5 °C por minuto son la cota de «solo el aire» y que lo real «solo se sabe midiendo» **[repo]**. Se muestra una banda, no un reloj exacto.
- **UPS**: la tabla de autonomía del fabricante.
- **Interruptor**: la curva de disparo, no un umbral instantáneo.

**El p95 nunca sale de la animación.** La propia app dice que el p95 de 60 preguntas no separa dos repartos **[repo]**. Se corre aparte una tanda de 200,000 llegadas, como en la lección, y se rotula así.

**Ya hay tres modelos del mismo servidor** con números distintos **[repo]**:

- la herramienta de sizing: TTFT 2.38 s sin cola;
- la simulación en Python de `requisitos-hardware.md` (`random.Random(7)`): p95 de 4.24, 3.28, 2.38 y 2.38 s según el reparto;
- `apps/taller-ai/kits/ia-privada-vllm/mundo/vllm_dojo.py` (577 líneas: batching continuo, prefill por pedazos, bloques de KV, preemption): ≈ 2.1 s sola y p95 ≈ 3.9 s.

El simulador no inventa un cuarto. Porta la cola de la lección y el paso de `vllm_dojo.py`. JavaScript no reproduce la secuencia de azar de Python, así que o se porta el generador, o se acepta una tolerancia y se dice.

**Valores esperados:** `content/banco/esperados.json`, con valor y tolerancia, probado en node contra las calculadoras y contra el motor. Ejemplos: 19.32 GB, 2.38 s, 1.724 s, 20.7 A, 3,290 VA, 10,236 BTU/h, la tabla del p95. Hoy IA Privada no tiene ninguna prueba numérica: `check.mjs` revisa el navegador (anchos, tema, sin conexión), no valores **[repo]**.

**Reparto con el Dojo:** el simulador rompe hardware que no tienes; el Dojo rompe software de verdad. Las 8 estaciones de IA Privada traen 6 fallas cada una en su `romper.py`, con síntoma, historia y explicación **[repo]**. Cada simulador enlaza su estación en vez de repetir sus fallas.

**Primero el 2D.** La regla de la casa es que «la página se ve completa sin JavaScript» **[repo, `apps/trueml/README.md`]**. El build deja el texto, las metas, las cuentas iniciales y un **SVG del estado inicial**. Ese SVG sirve también sin WebGL, con movimiento reducido y como imagen para compartir. La vista de flujo vivo parte de `apps/ml-system-design/js/ui/diagram.js` (1,069 líneas, IA Privada ya lo copia), que trae recorridos, tema, lista accesible y movimiento reducido; le faltan fichas que viajen por las aristas y estado vivo por nodo.

## 5. Decisiones técnicas

- **three empaquetado y fijado.** La 0.170.0 trae `three.module.min.js` de 692 KB; la 0.187.0 ya no trae minificados (`three.core.js` 1.47 MB + `three.module.js` 0.66 MB) **[web, jsDelivr]**. IA Privada se despliega con `installCommand: ""` **[repo]**. Así que se empaqueta y minifica una vez en local, solo con lo que se usa, y se guarda en `vendor/` con versión y hash.
- **Service worker:** hoy `addAll(CORE)` guarda todo al instalar y lo vuelve a bajar en cada deploy **[repo]**. three va en su propia caché, con la versión como llave. *Hecho en el rediseño:* se guarda al instalar solo si esa caché no lo tiene (así abre sin conexión desde la primera visita y no se baja en cada deploy).
- **Una página estática por simulador**, no `?leccion=`. El estado va en la URL, validado por el build como ya se validan los enlaces a herramientas. En los simuladores de pago, la página trae la portada, el objetivo y el SVG inicial (para que se vea qué hay y para los buscadores); los datos del simulador llegan del servidor después de revisar la compra (sección 6).
- **Bancos contra simuladores:** el banco es una plantilla de escena en código (≈ 6 en total); el simulador son datos (cámara, piezas visibles, controles, metas, fallas, textos).
- **Celular:** el límite es la legibilidad, no los fps.
  - Cámara fija por simulador, con botones frente / atrás / arriba.
  - Sin órbita libre al tacto, que roba el scroll de la página.
  - Dibujar solo cuando algo cambia y pausar fuera de pantalla.
  - Piezas repetidas con instancias; sin sombras suaves en tiempo real.
- **Accesibilidad:** la pestaña Piezas como texto vivo, botones reales, nunca solo color, todo con teclado.
- **Pruebas:** el motor en node contra `esperados.json`. La escena con fotos automáticas: hay precedente en `apps/video-portada/personaje/foto.mjs` y en `browser-check.mjs --shot`. Una hoja con 6–8 estados por simulador ahorra capturas.
- **Bloques `:::banco` dentro de las lecciones y los casos**, donde hoy hay un diagrama estático, más una galería en orden de escalera. Así no nace un segundo temario paralelo.
- **Español e inglés desde los datos.** Es la pieza de TrueML con menos texto y más alcance; 120 V y 15 A en Estados Unidos es el mismo problema.
- **Extras:** «mide tu máquina» (escribes tus tok/s y el simulador calcula tu eficiencia) y el sonido de los ventiladores, opcional.

## 6. Cobro

> **Cambio del 2026-12-09:** el usuario decidió **no cobrar** por los simuladores. Siguen gratis y la app gana con afiliados de Mercado Libre y referidos de GPU en la nube (RunPod y Vast.ai). El plan está en [`docs/plan-afiliados.md`](plan-afiliados.md). Lo de abajo queda como referencia por si algún día se vuelve al pago único; las decisiones 11.2 y 11.3 ya no bloquean nada.

El usuario quería cobrar como How Its Wired. El diseño lo prevé desde la fase 1, pero el cobro se prende hasta la fase 5, cuando ya hay algo que vender (el servidor del despacho, el cuarto y los simuladores de los 6 casos).

### El modelo

- **Gratis y sin cuenta:** los dos primeros simuladores, «Hazle una pregunta» y «Enchúfalo». Son la demo, y se publican en cuanto existen (fases 1–2).
- **De pago:** el resto, con un **pago único** que desbloquea todo para siempre, sin suscripción. How Its Wired cobra US$5; el precio y si hay precio en pesos son la decisión 11.2.
- **Curso de la universidad:** códigos de acceso para los alumnos (decisión 11.4).
- La teoría sigue gratis en IA Privada. Lo que se vende es la práctica interactiva.

### Cómo funciona por dentro

- **Cuenta con Google** (como How Its Wired): la compra queda ligada a la cuenta y sirve en cualquier dispositivo. El progreso se guarda en el navegador.
- **Una Vercel Function** revisa la sesión y entrega los datos de los simuladores de pago. Hay precedente en el tablero: Upstash Redis, una sola función y una cookie de sesión firmada con HMAC.
- **El procesador de pago** avisa por webhook cuando alguien paga, y la función marca la compra.
- **Sin conexión:** después de desbloquear, el service worker guarda los simuladores comprados.
- **Es un candado de cortesía**, como en cualquier curso web: quien paga no pierde nada, y quien quiera copiar los datos podrá. No se gasta en DRM.

### Lo que le toca al usuario antes de la fase 5

Claude no puede abrir cuentas ni firmar nada por el usuario. Esto es lo que hace falta:

1. **Procesador de pago** (decisión 11.3). Dos caminos, ya anotados en `docs/plan-lanzamiento.md`:
   - **Stripe México**: tarjetas, OXXO y SPEI; conviene si casi todo el público es de México.
   - **Un merchant of record** (Lemon Squeezy, Paddle u otro): vende a tu nombre y cobra los impuestos del comprador extranjero; conviene si el inglés va a traer compradores de otros países.

   Comisiones y condiciones **[por verificar]** antes de elegir.
2. **Contador:** los ingresos se declaran ante el SAT (por ejemplo, RESICO o actividad empresarial), y conviene saber si hay que facturar.
3. **Aviso de privacidad y términos** (LFPDPPP): Claude escribe el borrador; lo revisa el contador o un abogado.
4. **Vercel Pro** (≈ US$20 al mes **[por verificar]**): el plan Hobby es solo para uso no comercial.
5. **La marca:** una empresa estadounidense de cobranza tiene registrada TRUEML en EE. UU. Vender software con ese nombre, y más en inglés, sube el riesgo. Por eso el producto se llama «Arma tu servidor» y TrueML aparece como el sello educativo. Antes de vender en inglés, conviene una opinión de un abogado de marcas. *En la fase 8B (2026-12-04):* el inglés salió como páginas educativas, sin precios del producto ni compras, con el producto como «Build Your Server» y TrueML como sello.

**Nota:** `docs/plan-lanzamiento.md` puso condiciones para empezar a cobrar (500 visitantes semanales y 20 personas pidiendo algo de pago). Aquí el cobro va desde el diseño, pero las visitas de los simuladores gratis de las fases 1–4 sirven para revisar esas condiciones antes de prenderlo.

## 7. Fases

| Fase | Qué | Termina con |
|---|---|---|
| 1 ✓ | Motor con reloj, `esperados.json`, flujo vivo, la pantalla y el simulador **«Hazle una pregunta»**: prompt de 6,000 tokens, 2.38 s con el servidor vacío, de 1 a 8 conversaciones, reparto del balanceador. Sin three.js. | El motor pasa los valores esperados y el simulador ya vale solo en 2D. **Hecha y publicada el 2026-12-02** en armaservidor.trueml.app (ver «Fase 1: lo que quedó») |
| 1b ✓ | **Rediseño** que pidió el usuario al ver la fase 1: «retos» pasan a ser **simuladores** (con los retos opcionales y plegados dentro), la portada como galería con una ilustración por tarjeta y poco texto, y la escena 3D de «Hazle una pregunta» con three.js empaquetado (adelanta el 3D de la fase 2). La Jetson pasa a ser el simulador 1, «próximamente». | **Hecha y publicada el 2026-12-02** (ver «Rediseño: lo que quedó») |
| 1d ✓ | **«La torre de dos GPUs»** (pedido del usuario el 2026-12-02, antes de los demás): una workstation real en 3D a detalle, el escalón 3 de la escalera, para recorrer. Fase A de dos: la B la vuelve armable. Después, lo mismo con el servidor de rack. | **Fases A y B hechas el 2026-12-02** (ver «La torre: lo que quedó») |
| 1e ✓ | **«El servidor de rack»** (pedido del usuario el 2026-12-03): las mismas piezas de la torre en un chasis de 4U sobre rieles, en un rack con dos PDU. Fase A (verlo); la B lo vuelve armable. | **Fases A y B hechas el 2026-12-03** (ver «El rack: lo que quedó») |
| 1c ✓ | El simulador 1, **«Tu primera IA en una Jetson»**: la Jetson Orin Nano Super en 3D sobre la mesa, cargar un modelo chico (3B, 8B, 9B en INT4) y verlo escribir a la velocidad medida por NVIDIA; con su microSD contra NVMe y «8 GB no son 8 GB» como retos. Primero sus datos, con fuente y fecha, revisados en la web (los **[web]** de §3). | **Fases A y B hechas el 2026-12-03** (ver «La Jetson: lo que quedó»): «Córrele un modelo» y «Ármala» |
| 2 ✓ | Banco 3D con el simulador **«Enchúfalo»**: 127 o 220 V, circuitos A y B, carga en reposo, oficina o pico; fallas del contacto de pared y de la redundancia de mentira. Prueba en celular. | **Fases A y B hechas y publicadas el 2026-12-03** (ver «Enchúfalo: lo que quedó» y «Conéctalo: lo que quedó»). La decisión de seguir, con los criterios de abajo, queda para el usuario |
| 3 ✓ | El servidor del despacho completo | Sus simuladores en vivo (todavía gratis). **Hecha y publicada el 2026-12-03** como el simulador 6 (ver «El despacho: lo que quedó») |
| 4 | El cuarto y los simuladores de los 6 casos | **Primer corte:** lo de empresa queda completo. **4A, el cuarto, hecha y publicada el 2026-12-03** como el simulador 7 (ver «El cuarto: lo que quedó»); **4B, los 6 casos, hecha y publicada el 2026-12-03** como la tarjeta 8 (ver «Los 6 casos: lo que quedó»). El primer corte está completo |
| 5 | Cuentas y cobro (sección 6): Google, la función, el webhook, códigos para el curso, aviso de privacidad y términos | **Lanzamiento de pago** del primer corte, con una compra de prueba de punta a punta |
| 6 ✓ | Tu compu y el resto de la memoria unificada (Mac, DGX Spark; la Jetson ya va en la 1c), junto con la sesión de medición en la RTX 2060 del usuario | **Hecha y publicada el 2026-12-03** como los simuladores 2 y 3, con mediciones publicadas de llama.cpp (ver «Tu compu y la memoria unificada: lo que quedó»). La medición en la RTX 2060 del usuario queda pendiente: el hueco y los comandos ya están |
| 7 ✓ | La workstation y la visita a la escala | La escalera completa. **Hecha y publicada el 2026-12-03** como los simuladores 6 y 12 (ver «La workstation y la escala: lo que quedó») |
| 8 | Inglés y revisión final de hechos | Todo en vivo en los dos idiomas; después, el prototipo de la Ronda. **8A, la revisión final de hechos, hecha y publicada el 2026-12-03** (ver «Revisión final de hechos: lo que quedó»); **8B, el inglés, hecha y publicada el 2026-12-04** en `/en/` (ver «El inglés: lo que quedó») |

Los bloques `:::banco` entran en las lecciones al cerrar cada escalón.

**Criterios para seguir después de la fase 2:**

- Los valores esperados coinciden, de forma automática.
- En un Android de gama media (no el iPhone): primer cuadro en < 3 s, ≥ 30 fps, y banco, controles y telemetría visibles sin deslizar a 375 × 667.
- Tres personas que no leyeron la lección contestan después, sin el simulador, tres preguntas: por qué 220 V, por qué falla la redundancia, por qué 2.38 s con el servidor vacío. Se compara con tres que usaron solo la versión 2D. Si el 3D no gana, el 3D se queda solo en los simuladores físicos. Los alumnos del curso de la universidad pueden ser estos probadores.
- El segundo simulador cuesta menos de la cuarta parte del primero. Eso prueba que los simuladores son datos.
- Se anota el costo medido de las dos fases y se replanea.

Con el rediseño (1b) el 3D llegó antes, en un simulador de flujo y no de banco; la comparación contra el 2D sigue posible porque el 2D se quedó como respaldo (sin WebGL o con movimiento reducido).

**Proceso por fase:** no es el de las lecciones de IA Privada, porque aquí el texto es corto y lo caro es el código y las vueltas de captura.

- Sesión nueva de Claude Code por fase.
- Cada pieza 3D se hace con el escalón que la usa, no en una biblioteca previa. Cada pieza lleva una ficha (medidas, estados, colores, anclas) para que subagentes la hagan en paralelo y revisen su propia foto.
- Tope de iteración visual por pieza.
- Revisión de hechos con web para todo dato nuevo.
- Se publica al terminar (merge a main + push, verificado en vivo) y se anota el costo.

**Estimación** (opinión de la crítica, sin medir): las fases de código anteriores costaron 16–20 % del límite de 5 horas y 1–2 puntos semanales; con investigación, ≈ 46 % y hasta 6 **[repo]**. Las fases 1–2 juntas, 4–8 puntos semanales; cada escalón, 3–6.

### Fase 1: lo que quedó (2026-12-02)

**Costo medido** (get_usage al inicio y al final, una sesión de Claude Code con Opus): límite de 5 horas de **23 → 27 %** (+4 puntos) y semanal de todos los modelos **69 → 69 %** (menos de 1 punto); Fable sin cambio (5 %). Son lecturas de la cuenta entera: si otra sesión corría a la vez, cuenta también. Muy por debajo de la estimación (4–8 puntos semanales para las fases 1–2).

**Lo que hay** en `apps/arma-tu-servidor/` (detalles en su README):

- **El motor en dos capas**, el mismo en Node y en el navegador. `estatico()` evalúa las specs de `sizing` y `velocidad` de IA Privada con su `evaluar()`, que se separó a `apps/ia-privada/tools/evaluar.mjs` (calculadora.mjs lo reexporta; IA Privada construye igual) para que el sync lo copie sin arrastrar el resto del build. `paso()` es la cola con las réplicas del paso de `vllm_dojo.py` (batching continuo, chunked prefill de 2,048 tokens); determinista, con semilla y reloj de pausa, ×1, ×10 y ×600.
- **Sin tolerancia en la tanda:** se portó el Mersenne Twister de Python (`motor/azar.mjs`), así que la tanda de 200,000 llegadas reproduce la tabla de la lección a 6 decimales (4.240651 / 3.275030 / 2.38 / 2.38 s y las otras dos filas). La duda de la sección 4 («o se porta el generador, o se acepta una tolerancia») se resolvió portándolo.
- **El paso contra la herramienta:** con el servidor vacío, el motor da 2.3803 s de TTFT y 28.85 tokens/s, lo mismo que las calculadoras de sizing y de velocidad. Para lograrlo, el paso cuenta los FLOPs de la atención como la herramienta y no suma los 2 ms fijos de `vllm_dojo.py` (que por eso da ≈ 2.1 s); no modela bloques de KV ni preemption, porque con ≤ 8 conversaciones el KV cache de una L40S no se llena. Está dicho en la cabecera de `motor/servidor.mjs`.
- **`content/banco/esperados.json`** y `tools/prueba.mjs`: 33 pruebas (9 de calculadora, 8 del motor, 12 de la tanda, 4 del reto contra la ficha del despacho), todas pasan.
- **El reto «Hazle una pregunta»:** apuesta antes de tocar, flujo vivo sobre `diagram.js` con fichas que viajan por las aristas y la fila de cada réplica dibujada debajo, la pantalla escribiendo a los tokens/s simulados, 4 lecturas con color, la frase de estado, 3 metas con memoria y la pregunta de transferencia (la clínica con LiteLLM de fábrica). El SVG del estado inicial lo dibuja `diagram.js` en Node con un DOM mínimo.
- **Medido en el motor para elegir las metas** (8 conversaciones, 10 minutos simulados, 10 semillas): al azar, entre 11.6 % y ≈ 20 % de las preguntas esperan más de 1 s en fila y ≈ 30 % de las respuestas van a menos de 20 tokens/s; a la menos ocupada, a lo más 2.8 % en fila y ≈ 1 % lentas. Por eso la meta «Arreglarlo sin comprar nada» pide menos del 5 %: imposible al azar, segura a la menos ocupada (las pruebas lo revisan).
- **Revisión en el navegador:** `tools/check.mjs` en Chrome sin ventana (el usuario seguía por Remote Control y la vista previa de la app pedía aprobación en la computadora): sin desbordes a 375, 768 y 1024 px en claro y oscuro, tema, globo del glosario, el reto en vivo (TTFT 2.38 s, metas), el HTML sin JavaScript y el reto corriendo sin conexión. Capturas revisadas a mano.

**Publicada el 2026-12-02** en **https://armaservidor.trueml.app** (el usuario eligió ese subdominio; rechazó «arma.» porque suena a arma de fuego). Proyecto de Vercel `arma-tu-servidor` con la configuración de `ia-privada` (Root Directory `apps/arma-tu-servidor`, rama `main`, salto de build si la carpeta no cambia), publicado con push a main. Verificado en vivo: el BUILD de `/sw.js` es el de `dist/sw.js` (`38a1b0e6e84a`), la portada, el reto y el motor responden 200, el reto corre en Chrome (TTFT 2.38 s, meta cumplida) y `arma-tu-servidor.vercel.app` redirige al subdominio (308, como `ia-privada`). Lleva el botón de Ko-fi como las otras apps.

### Rediseño: lo que quedó (2026-12-02)

Lo pidió el usuario al ver la fase 1: «es un montón de texto en la portada», «no me gusta que se llamen retos, llámalos simuladores», «los retos adentro de cada simulador y opcionales», «lo principal es el simulador y lo interactivo», «explicaciones simples y rápidas», «entre más procesos se representen, mejor».

**Costo medido** (get_usage al inicio y al final, una sesión de Claude Code con Opus): límite de 5 horas de **30 → 35 %** (+5 puntos) y semanal de todos los modelos **70 → 70 %** (menos de 1 punto); Fable sin cambio (5 %), medido al cerrar el código, antes de publicar. Son lecturas de la cuenta entera: si otra sesión corría a la vez, cuenta también.

**Lo que cambió** en `apps/arma-tu-servidor/` (detalles en su README):

- **Simuladores, no retos.** `content/retos/` → `content/simuladores/`, las rutas `/retos/<id>/` → `/simuladores/<id>/` (redirección permanente en `vercel.json`), los textos en `es.json` bajo `simuladores.<id>`, con la apuesta, las metas y la pregunta para otro caso agrupadas en `retos`: un panel plegable con la marca «opcionales» y su contador de metas. Ya no hace falta apostar para preguntar.
- **La portada es una galería**: una ilustración isométrica por tarjeta (`tools/ilustraciones.mjs` → `content/ilustraciones/`, pintadas con los tokens del tema), número, título y una línea. «Cómo funciona» quedó en una línea y «Lo que no es», plegado en el pie. El orden sale de `content/galeria.json`: **la Jetson primero** («próximamente»), «Hazle una pregunta» segundo, luego Enchúfalo, el servidor del despacho y el cuarto.
- **La escena 3D de «Hazle una pregunta»** (`site/escena.js`, three.js 0.170.0 empaquetado con esbuild solo con las 26 clases que usa: ≈ 494 KB contra 692 del completo, con versión y sha256 en `vendor/three/version.json`, que el build revisa). Solo lee el estado del motor:
  - el cuarto: 3 escritorios con 9 lugares; las personas aparecen con «Conversaciones», teclean mientras escriben su pregunta, y su monitor se pone ámbar mientras esperan y verde con líneas mientras reciben; tu monitor escribe la respuesta de verdad (una textura que se redibuja solo cuando cambia el texto); el reloj de la pared marca el tiempo simulado;
  - el cable: la pregunta viaja como luz azul (la tuya, naranja) del monitor por el cable de su escritorio y el tronco hasta el balanceador, que parpadea, y de ahí a su GPU; los tokens regresan en verde al escritorio de quien preguntó;
  - el servidor 4U sacado del rack sobre sus rieles y sin tapa: las 3 L40S con la barra del prefill encima (naranja si es tu prompt), la fila como cubos delante de cada una, los ventiladores del chasis que giran con la carga y un panel por GPU con fila, lectura, conversaciones que escriben, tokens/s del paso en curso y la memoria (pesos, programa, KV cache en uso y la reserva de KV, todo de la herramienta de sizing);
  - tres vistas fijas (Todo, Oficina, Servidor) con una cámara que encuadra una caja por vista para el tamaño del lienzo; sin órbita libre, `touch-action: pan-y` para no robar el scroll; se dibuja solo cuando algo cambia o se mueve y nunca fuera de pantalla;
  - cada proceso (personas, tu escritorio, red, balanceador, fila, prefill, tokens, memoria, GPU) tiene una explicación de una o dos líneas que abre al tocar la pieza o su botón: un globito con un marcador que late sobre la pieza; la lista completa está plegada en «Qué pasa aquí».
- **Debajo de la escena**, pocos controles grandes (conversaciones con − y +, reparto, «Preguntar», reloj), 4 lecturas y tu monitor; lo largo (qué estoy viendo, piezas en texto, cuentas, p95) se pliega al final.
- **Respaldo 2D**: sin WebGL o con movimiento reducido, se queda el SVG de `diagram.js` con sus fichas, como en la fase 1.
- **Sin conexión**: el service worker guarda three.js en su propia caché (`arma-three-0.170.0`) al instalar si no lo tiene; no se vuelve a bajar en cada deploy.
- **Pruebas**: las 33 de `tools/prueba.mjs` siguen pasando sin cambiar el motor. `tools/check.mjs` corre ahora con WebGL por software (`--webgl` nuevo en `browser-check.mjs` de la Ronda: SwiftShader) y revisa la escena: lienzo visible, un cuadro con color (lee los pixeles), las tres vistas, el globito, el mismo TTFT de 2.38 s, sin errores en la consola; el 2D de respaldo se prueba en Chrome sin WebGL; y sin conexión, el simulador abre y dibuja en 3D.

**Ajustes que pidió el usuario al verlo** (el mismo día, misma sesión):

- **Mouse:** arrastrar gira alrededor de lo que se mira, botón derecho o Shift desplaza, la rueda acerca y el doble clic vuelve a la vista. En el celular sigue sin órbita.
- **Cámara lenta ×0.1** en el reloj (`motor/reloj.mjs`: `VELOCIDADES` suma 0.1; la prueba del reloj lo cubre) y un botón «Una pregunta en cámara lenta»: 1 conversación, ×0.1, la vista de todo y pregunta. En cámara lenta sale un paquete verde por token.
- **Señales con nombre:** tu pregunta lleva una etiqueta que la sigue por el cable («Tu pregunta · 6,000 tokens», y «→ GPU n» desde que pasa el balanceador); tus tokens regresan con «Respuesta · n tokens»; con pocos paquetes, los de los demás también se nombran. Sobre tu GPU, una etiqueta dice si tu prompt espera, se lee (con su %) o se escribe, y aparece cuando tu paquete llega.
- **El chasis por dentro, con nombres** (se ven de cerca): discos NVMe al frente, la pared de ventiladores, las GPUs con su conector PCIe, dos CPUs con disipador y RAM, la tarjeta de red y las dos fuentes atrás, la tarjeta madre y los rieles. La pregunta ahora entra por la tarjeta de red y llega a su GPU por una pista PCIe. Cada pieza se toca y tiene su explicación corta.
- **Las GPUs en grande:** tres tarjetas HTML junto a la escena (columna a la derecha en pantallas anchas, fila deslizable en el celular) con fila, lectura, conversaciones que escriben con tokens/s, y memoria (pesos, programa, KV en uso y reserva). También en 2D.
- **La barra del prefill ya no salta:** el motor suma la lectura por pedazos de 2,048 tokens; la vista dibuja también la parte del pedazo en curso según cuánto lleva el paso (solo lee `inicio`, `fin` y el plan del motor).

**Segunda ronda de ajustes** (mismo día):

- **Tres casos** arriba de los controles, cada uno manda tu pregunta: **«Una pregunta»** (1 conversación, en cámara lenta, con una respuesta corta de 3 líneas: sus tokens salen del texto `respuesta_corta` de `es.json`); **«Operación normal»** (las conversaciones a la vez de la hora pico según la herramienta de sizing, ≈ 6); **«Saturado»** (32 conversaciones, más que los 24 lugares de las GPUs: 3 × `--max-num-seqs` 8). Medido en el motor (3 semillas, 10 min): con 6 a la menos ocupada nadie espera más de 1 s; con 32, el 88 % espera y el 100 % de las respuestas va a menos de 20 tokens/s (al azar, 77 % y 98 %). El deslizador de conversaciones llega a 32; hay 9 lugares en la oficina y las personas de más se reparten en ellos, con una etiqueta «+n personas más».
- **La cámara lenta se regula** de ×0.02 a ×0.5 (`motor/reloj.mjs` suma esas velocidades); el viaje del paquete se alarga con ella.
- **La fila sí se mueve**: con 1 a 6 conversaciones casi nunca hay fila (por eso no se veía); en «Saturado» crece en las tres GPUs.
- **Ventanita de detalle** al tocar un parámetro de las tarjetas de las GPUs (fila, lectura, las que escriben, memoria) o «Ver a detalle» en el globito de la escena: 3–4 párrafos con las cifras de la herramienta (pedazos de 2,048 tokens, `--max-num-seqs`, la VRAM, la KV por token y por conversación, la reserva).
- **El servidor del tamaño de su cuarto**: rack, chasis y paneles a escala 2.2; la parte baja del rack queda bajo el piso elevado y el servidor abierto llena el cuarto. El tronco sube por un lado del rack al balanceador.

**Tercera ronda** (mismo día): **el simulador a pantalla completa**. En pantallas anchas la escena llena la pantalla (sin ventana) y encima flotan, como paneles de vidrio, la cabecera y los controles con las lecturas a la izquierda, las GPUs con tu monitor a la derecha y la frase con los procesos abajo; cada panel lateral se pliega. La cámara encuadra la escena en el hueco libre entre los paneles (`setViewOffset`) y se vuelve a encuadrar al plegarlos. Al bajar aparece lo demás (retos, cuentas, el p95). En el celular todo va en columna debajo de la escena. El rack ya no atraviesa el suelo: es un rack bajo, con el servidor al ras del piso elevado y el balanceador encima.

**Lo que no se hizo:** el simulador de la Jetson queda «próximamente», primero en la galería, y es la fase siguiente (1c), en una sesión nueva: esta ya llevaba el contexto grande y la regla es que cada fase quepa en una ventana de 5 horas.

### La torre: lo que quedó (2026-12-02)

El usuario pidió, antes de seguir con la Jetson, «un simulador de un servidor donde venga el gabinete y todas las partes que necesita, incluyendo dos GPUs, en 3D a detalle, con conexiones realistas», primero la torre y luego el rack. Quedó como el **simulador 3** de la galería (`/simuladores/la-torre/`):

- **Las piezas**, todas reales y con fuente (revisadas en la web el 2026-12-02, en `content/equipos/torre.json`): 2 RTX PRO 6000 Blackwell Max-Q (96 GB, 300 W, turbina, un 12V-2x6 en la punta según la guía de NVIDIA), Threadripper PRO 9975WX, ASUS Pro WS WRX90E-SAGE SE (EEB), 8 × 64 GB RDIMM DDR5-6400, Samsung 9100 PRO, Noctua NH-U14S TR5-SP6, Fractal Define 7 XL y Seasonic PRIME TX-1600 (ATX 3.1, entrada C19). Las GPUs van en las ranuras 1 y 5 (dos ranuras de aire entre ellas); es razonamiento propio sobre la tabla de ASUS y lo dice la ficha.
- **Las conexiones**: 16 cables hilo por hilo con su pinout (ATX de 24, 2 EPS, los 2 PCIE_8P_PWR que el manual exige con 2 GPUs, 2 × 12V-2x6, ventiladores de 4 pines, panel frontal, USB, audio, corriente C19 y las dos redes). Los de energía salen de la fuente, pasan por detrás de la bandeja y salen por los ojales; los de la GPU bajan por el recorte de la cubierta.
- **La escena**: vistas (abierta, frente, atrás, tarjeta madre, GPUs, por detrás), tapas, cables, despiece (cada pieza sale por donde se instala), elegir tocando o desde la lista (lo demás se vuelve transparente; los hilos del cable elegido toman el color de su función), y el presupuesto de energía. Sin WebGL queda la ilustración con las listas; sin JavaScript, las tablas.
- three.js se reempaquetó (`three-0.170.0-2.min.js`, con `cache` propio en `version.json` para que el service worker no sirva el paquete viejo).
- **Aproximado y dicho:** la posición de cada conector en la tarjeta madre (sobre la foto de ASUS; el manual no da cotas) y los watts de RAM, tarjeta, disco y ventiladores.

**Fase B, «Ármala» (2026-12-02):** junto a «Recorrerla», un modo para armarla y encenderla.

- **25 pasos en el orden real** (`armado` en `torre.json`): CPU al socket, pasta, disipador, RAM, M.2 (el disipador grande se levanta) con la tarjeta madre «sobre la mesa», luego la tarjeta a sus postes, la fuente, las GPUs en las ranuras 1 y 5 y los 16 cables. Cada paso tiene su explicación desde cero y sus fuentes. Se hace con un botón o tocando la pieza que brilla (un marco azul marca dónde va); nada de arrastrar. En pantallas anchas la tarjeta del paso va en el panel izquierdo; en el celular, abajo, con los botones arriba del texto.
- **Fallas que se provocan**, cada una con su fuente (revisadas en la web el 2026-12-02): el EPS en un PCIE_8P y un PCIe en el CPU_12V (no entran: la clavija rebota con un marco rojo); un 12V-2x6 a medio entrar (sus pines de aviso abiertos = 0 W: arranca, esa GPU no recibe energía y su turbina no gira); la RAM con 4 módulos en las ranuras del manual (A1, B1, E1, F1) o juntos de un lado (la mitad del ancho de banda: 204.8 contra 409.6 GB/s; fuera de la tabla del manual, sin cifra publicada de cuánto más pierde); los PCIE_8P_PWR sin conectar (el aviso del BIOS que «se queda hasta que los conectes» y la luz PLUG_8PIN_PCIE; el texto exacto del aviso no está en el manual y se dice aproximado); sin CPU_FAN («CPU Fan Error!», FAQ 1006064 de ASUS); y una fuente de 850 W (enciende, pero a toda carga pide el 131 %, dentro del 115–135 % en que la OPP apaga una fuente según Corsair).
- **Encenderla**: 5 V de espera y el BMC, el botón por F_PANEL, PS_ON a tierra (los ventiladores arrancan), PWR_OK (no antes de 100 ms) y el POST con los códigos Q de la tabla del manual (10, 2B, 31, 60, 92, 97, AD y AA, en una etiqueta sobre la pantallita de la tarjeta). Solo giran los ventiladores que tienen energía. Lo que falló se marca en rojo y tiene «Arréglalo». En qué código se queda con un aviso es aproximado y lo dice.
- **Datos nuevos:** el manual de ASUS (E22564) se leyó completo (texto extraído del PDF); de ahí salen las ranuras de RAM, el aviso y las luces de 8 pines, las luces y los códigos Q, el botón START, los nombres de F_PANEL y CPU_FAN, el minuto del BMC y la advertencia de la fuente (900–1,200 W para dos tarjetas de gama alta). Las letras de las ranuras de RAM en la escena son aproximadas y lo dice la página.
- **Código:** `site/armado.js` (el estado y el encendido, sin DOM; lo usan la página y `tools/prueba.mjs`, 13 pruebas nuevas), `torre.js` (cada módulo de RAM es su propia raíz para poner solo 4; pasta, luces de 8 pines, marcos, intentos y código Q; el despiece suma un desplazamiento de armado animado), `equipo.js` (la tarjeta del paso, la lista de pasos, el encendido y lo guardado en el navegador) y `check.mjs` (armarla tocando y con botones, el intento equivocado, sin CPU_FAN, arreglarlo y encender hasta AA, a 375 y 1440 px). Llamadas de dibujo con todo armado y encendido: ≈ 165–170 (meta ≤ 250).

**Ajustes que pidió el usuario (2026-12-02):** el despiece llega al doble de distancia, el gabinete se vuelve transparente mientras está despiezada y, al soltar el control, la cámara encuadra todo desde el frente y un lado. Al elegir una pieza o un cable aparece una ventanita con su nombre real y «Ver fotos», que abre una búsqueda de imágenes con ese nombre (`real` y `busca` en `torre.json`). El usuario prefirió eso a guardar fotos: las de los fabricantes tienen derechos de autor.

**Sigue:** afinarla con lo que diga el usuario; el servidor de rack ya está (fase A, ver abajo).

### El rack: lo que quedó (2026-12-03)

El usuario pidió «vamos con el servidor de rack… que revise como se hizo el anterior». Quedó como el **simulador 4** de la galería (`/simuladores/servidor-de-rack/`), fase A (verlo):

- **Primero se generalizó la torre** en vez de copiarla: `site/motor3d.js` es el motor común (luz, materiales, `juntar()`, `haz()`/`cordon()`, despiece, elegir, vistas, mouse y los ganchos de «Ármala»), `site/wrx90.js` es la tarjeta ASUS con lo que lleva encima y las dos GPUs (la misma en los dos equipos) y `torre.js`/`rack.js` solo construyen lo suyo. La torre pasó todas sus pruebas igual que antes (165 llamadas de dibujo armada).
- **El chasis real**: Supermicro SC747BTQ-R2K04B (torre o 4U con kit de rieles MCP-290-00059-0B), 2 fuentes PWS-2K04A-1R hot-swap con su PDB (PDB-PT747-4648), 4 ventiladores hot-swap de 92 mm en la pared y 2 de 80 mm atrás, 8 bahías hot-swap SAS/SATA con su backplane (BPN-SAS-747TQ), panel con luces. Disipador Noctua NH-D9 TR5-SP6 4U (el de la torre no cabe en 4U). Rack de 19 pulgadas (U, ancho, hueco y agujeros de Wikipedia), switch de 1U y dos PDU (como la APC AP8841) a dos circuitos. Todo con fuente, revisado el 2026-12-03 en `content/equipos/rack.json`.
- **Lo que no cuadra, y la página lo dice** («Lo que no cuadra»): cada fuente da 1,000 W a 100–127 V y 2,000 W a 200–240 V; el servidor pide ≈ 1,194 W con todo a fondo, así que a 127 V no hay redundancia (una sola fuente no aguanta). La PDB es de 2014: no trae 12V-2x6 y sus 4 salidas de 8 pines para GPU se van en los dos adaptadores, así que los PCIE_8P_PWR de la tarjeta se quedan sin cable.
- **La escena**: vistas (por dentro, el rack, frente, tarjeta, atrás, las PDU), la tapa, los cables, el despiece (cada pieza sale por donde se cambia) y **sacarlo sobre sus rieles** (los cables de adentro van con el servidor; los de afuera se sueltan). 24 piezas y 16 cables (113 hilos); ≈ 230 llamadas de dibujo.
- **Aproximado y dicho:** dónde va cada pieza dentro del chasis (su manual pesa más de 10 MB y no se pudo leer), la orientación del disipador, la PDU recortada, el fondo del rack, los 2 conectores de ventilador que la torre no usa y que los agujeros de la ASUS coincidan con el chasis.

**Publicada el 2026-12-03** (main e99d809, BUILD `ef4187559330` verificado en vivo). En el mismo deploy, `tema.js` recarga una vez cuando el service worker nuevo toma el control: la primera visita después de un deploy traía la página nueva con los scripts viejos de la caché.

**Fase B, «Ármalo» (2026-12-03):** junto a «Recorrerlo», el mismo modo de la torre, ahora para el rack.

- **32 pasos en el orden real** (`armado` en `rack.json`): los rieles de afuera a los postes y los de adentro al chasis; el servidor se arma **sobre una mesa**, delante del rack (la tarjeta, encima del chasis, con CPU, pasta, disipador de 4U, RAM y disco; luego a sus postes); las GPUs; las dos fuentes, que entran por atrás hasta la PDB; los cables de adentro; la pared de ventiladores y los de atrás; la tapa; el servidor sobre sus rieles al rack; los circuitos A y B, la corriente A y B, la red y el BMC.
- **Fallas, cada una con su fuente** (revisadas en la web el 2026-12-03) y su «Arréglalo»: una sola fuente conectada (sin redundancia; el BMC avisa «PSU2 AC Lost», de la guía ASMB11-iKVM de ASUS; aproximado, porque que el BMC de ASUS lea la PDB de Supermicro por PMBus no está probado); las dos fuentes a la misma PDU (el BMC no ve nada raro, pero al caerse el circuito A se apaga todo); 127 V (cada fuente da 1,000 W: con las dos van bien, pero al caerse una, la otra no aguanta); un ventilador de la pared fuera (el BMC lo anota); GPUs pasivas (la RTX PRO 6000 Server Edition, del product brief de NVIDIA) sin los ventiladores de atrás: se frenan (reloj a la mitad) y luego se apagan; con los de atrás funcionan, pero piden 600 W cada una y un adaptador de dos de 8 pines solo da 300 W (con eso, según NVIDIA, no arranca). Sin la red del BMC, alguien tiene que ir a oprimir el botón. **Los rieles mal puestos no entraron:** no se encontró una fuente (el manual del chasis no se pudo leer y Supermicro no publica la guía del riel aparte).
- **Encenderlo desde el BMC:** 5 V de espera, el BMC arranca solo, «Power On» desde su página, PS_ON, los sensores y, con las dos fuentes, **la prueba de la redundancia**: con todo a fondo se cae el circuito A. En la consola, el BIOS avisa de los PCIE_8P_PWR sin cable (lo de «Lo que no cuadra»).
- **Corrección de la fase A:** la PWS-2K04A-1R da 2,000 W solo de 230 a 240 V; a 220 V (México) da 1,980 W, y 1,800 de 200 a 220 V. `fuente_w` ahora es 1,980 W a 220–230 V (una fuente sola queda al 60 %).
- **Código:** `armado.js` ganó los pasos con `si` (el cable de los ventiladores de atrás se brinca si no se pusieron) y `encenderRack`; `equipo.js` toma las fallas de cada JSON y el encendido por equipo; `motor3d.js` ganó `metaActual` y `dirDe` (desde atrás el rack estorba mientras el servidor está en la mesa) y pinta los cables antes del gancho `visibles`; `rack.js` tiene la mesa, la tapa en su grupo, el cuarto ventilador aparte y el cable de la fuente 2 a la PDU A. 19 pruebas nuevas en `prueba.mjs` y una «Ármalo» en `check.mjs` a 375 y 1440. Llamadas de dibujo armado y encendido: ≈ 226 (meta ≤ 250).

**Publicada el 2026-12-03** (main 5ac0741, BUILD `96dd9daf89b0` verificado en vivo, con «Ármalo» probado en armaservidor.trueml.app).

**Sigue:** afinarlo con lo que diga el usuario; luego la Jetson (1c).

### La Jetson: lo que quedó (2026-12-03)

El usuario pidió «¿Podemos empezar el de la Jetson?» y, además, «¿se pueden ir apilando Jetsons?». Quedó como el **simulador 1** de la galería (`/simuladores/jetson/`), fase A.

**La forma: las dos cosas.** El plan decía «la Jetson en 3D sobre la mesa» y «cargar un modelo y verlo escribir». Por eso es un equipo en 3D (como la torre) con un panel encima, **«Córrele un modelo»**, que abre primero; «Recorrerla» deja la lista de piezas y la ficha.

- **Se reutilizó** `motor3d.js` completo (vistas, despiece, elegir, mouse, juntar por material), la página de equipos del build (`paginaEquipo`: fichas, listas, tablas, la ventanita de la pieza real), `.pantalla`, `.lectura`, `.seg` y los retos plegados de «Hazle una pregunta», y las fórmulas de las calculadoras de IA Privada (pesos, KV, techo).
- **Se generalizó:** `paginaEquipo` acepta `correr` (sus paneles, la tabla, lo explicado desde cero y los retos) y un equipo sin tapas y sin `fuente_w`; `equipo.js` tiene un tercer modo; `numeroDe()` ya lee números de más de dos comas (antes «7,063,244» daba 7063); cada hecho da también `{id_v}`, su valor sin la unidad.
- **Es nuevo:** `site/jetson.js` (la escena: ≈ 52 llamadas de dibujo, ≈ 6 mil triángulos), `site/correr.js`, `motor/jetson.mjs` y `datosCorrer()` en `tools/datos.mjs`; 19 pruebas en `prueba.mjs` (84 en total) y la de Chrome en `check.mjs` (375, 1024 oscuro, 1440 y sin WebGL, más sin JS).

**Lo que hace:** cuatro Jetson (Orin Nano Super, Orin NX 16GB, AGX Orin 64 GB, AGX Thor), siete modelos (Llama 3.2 3B, Llama 3.1 8B, Qwen2.5 7B, Gemma 2 9B, Qwen3 32B, Llama 3.1 70B y, solo para apilar, Llama 3.1 405B), tres formatos, dos discos, el escritorio y el contexto. La barra de memoria dice si cabe; la carga tarda lo que tarda el disco (se puede adelantar ×10) y la pantalla escribe a la velocidad con su fuente. Debajo: la tabla de lo que corre en cada Jetson (se lee sin JavaScript), lo explicado desde cero (qué es una Jetson, memoria unificada, ancho de banda, cuantizar, el disco) y los retos: cuatro metas («Velo escribir», «8 GB no son 8 GB», «microSD contra NVMe», «Juntar memoria») y **«¿y si apilo varias?»**.

**Datos nuevos** (129 hechos en `content/equipos/jetson.json`, revisados en la web el 2026-12-03):

- **Los precios subieron en julio de 2026** (tabla de NVIDIA; CNX Software la fecha el 22 de julio): Orin Nano Super US$399 (salió a US$249), AGX Orin US$3,499, AGX Thor US$5,499. La Orin NX no tiene kit de NVIDIA: va en la tarjeta del kit de la Orin Nano o en una de un socio.
- **Mediciones de NVIDIA de una conversación** (INT4 con MLC): Orin Nano Super y Orin NX Super con Llama 3.2 3B, Llama 3.1 8B, Qwen2.5 7B y Gemma 2 9B. Ninguna pasa su techo (50–97 %). Las de la AGX Orin y la Thor que publica NVIDIA son con 8 conversaciones a la vez (vLLM, sin decir el formato): no se usan como de una sola, y para esas dos la velocidad es «estimado con las Orin».
- **«8 GB no son 8 GB»:** NVIDIA no publica lo que usa el sistema. Se usa una medición de un usuario en el foro de NVIDIA con JetPack 7.2 sin escritorio («available» 7,063,244 KiB) y los ≈ 800 MB del escritorio de Jetson AI Lab; se supone igual en las cuatro.
- **Discos:** la microSD a lo más 104 MB/s (techo del bus UHS-I SDR104, que la ranura del kit soporta) y un NVMe Gen3 típico 3,500 MB/s.
- **INT4 = 4.5 bits por peso** (como Q4_0 de llama.cpp): supuesto, porque NVIDIA no publica el tamaño del archivo de MLC. La tabla de entrada no se cuenta al leer si el modelo no la comparte con la de salida (su config.json lo dice); Gemma 2 9B no lo dice, así que se cuenta.

**Una corrección al pedido de «apilar»:** el pedido decía que no se gana velocidad «porque el cable es mucho más lento que la memoria». Con el reparto por capas (pipeline, lo que hace llama.cpp RPC por omisión) por el cable cruza poco en cada token; no se gana velocidad porque las capas van en fila (cada Jetson espera a la anterior), y el techo es el de una sola con toda esa memoria. La comparación del cable contra la memoria (816 veces en la Orin Nano) es la razón de que no se pueda repartir cada capa entre varias (tensor parallel), y así lo dice la página. exo solo declara acelerar con tensor parallel sobre RDMA en Mac. Lo medido: cinco Orin Nano por Gigabit, 6.69 tokens/s con Llama 2 7B en FP16 (FlowSpec); dos DGX Spark con llama.cpp RPC, «más lentas por token que una». NVIDIA sí ofrece unir dos DGX Spark (ConnectX-7 de 200 Gb/s, hasta 405B parámetros).

**Aproximado y dicho:** el lugar de cada puerto en la orilla, el disipador, el disco y la tarjeta Wi-Fi (sobre la foto de NVIDIA); la mesa, la fuente, el monitor, el teclado y el router son de utilería.

**Fase B, «Ármala» (2026-12-03):** junto a «Córrele un modelo» y «Recorrerla», el modo de la torre y el rack, ahora con el primer día del kit.

- **Lo que cambió al revisar la guía:** la guía actual de NVIDIA (JetPack 7.2.1, actualizada el 13 de agosto de 2026) ya **no graba una microSD**: desde JetPack 7.2 el sistema se instala desde una memoria USB («Jetson ISO», grabada con Etcher) en la microSD o en el NVMe, que se ponen antes. Por eso el armado no es «la microSD con JetPack», sino el disco donde va y la memoria USB con el instalador. El hecho `kit_microsd` dejó de decir «el disco por omisión».
- **Los 10 pasos, en el orden de la guía:** el módulo en su zócalo SODIMM (aquí se elige el kit: firmware nuevo o el viejo de fábrica), el disipador, el cable del ventilador, el NVMe (por abajo; la mesa, el monitor, el teclado, el router y la fuente se esconden para verlo), la microSD (puede quedar a medias), el monitor por DisplayPort, el teclado y el mouse, la memoria USB (grabada o copiada), la red (opcional: trae Wi-Fi) y la corriente al final (se prende sola; el USB-C solo es de datos).
- **Al arrancarla** (`encenderJetson` en `site/armado.js`): la luz verde, el logo, el instalador, la actualización del firmware (pregunta «Y» con 30 segundos de espera, dos pasadas), la instalación en el NVMe (o en la microSD si no hay), la primera configuración y el escritorio en 25 W (MAXN SUPER desde el menú). La cámara va a la vista `arranque` y el monitor se prende.
- **Fallas con fuente:** las que detienen (con su tarjeta y «Arréglalo»): un cargador por el USB-C, sin monitor (la guía solo da el cable serial), sin memoria USB, el ISO copiado, el firmware de fábrica viejo (pantalla negra; el camino por JetPack 5.1.3), sin teclado (nadie dice «Y» y la instalación falla más adelante) y sin un disco que el instalador vea (la microSD a medias). Las que avisan: sin ventilador (la primera defensa; a 99 °C baja relojes y a 104.5 °C se apaga, de la guía de Jetson Linux r36.4.3), sin NVMe (todo desde la microSD) y sin cable de red (Wi-Fi).
- **Lo que no tiene fuente y no se dijo:** los watts de la fuente de 19 V, qué muestra la pantalla sin ningún disco con sistema, dónde está exactamente el conector del ventilador (la página pública no lo dice; el lugar en la escena es aproximado) y si los kits Super ya traen el firmware nuevo.
- **Reutilizado:** `armado.js` (estado, `hacer`, `arreglar`, `vistaDe`), el motor de «Ármala» en `motor3d.js` y la tarjeta de pasos de `equipo.js`. **Generalizado:** `ponerModo` maneja los tres modos; el motor acepta `alEncender` (luces y pantalla), `vistaEncender`, `verCable: false` y expone `vistaInicial` (al salir de armar el rack ya no pedía una vista que no existe). **Nuevo:** la memoria USB, el cable del ventilador, la luz y el cargador USB-C de la falla en `jetson.js`; 13 pruebas en `prueba.mjs` (97 en total) y «Ármala» en Chrome (375 y 1440 oscuro).

**Sigue:** afinarla con lo que diga el usuario.

### Enchúfalo: lo que quedó (2026-12-03)

La sesión que coordina el resto de las fases (el usuario: «dale hasta que acabes con todos») arrancó la fase 2. Quedó como el **simulador 5** de la galería (`/simuladores/enchufalo/`), fase A: el banco eléctrico y la escena para recorrer.

**La decisión del servidor.** El encargo pedía el mismo servidor de rack del simulador 4 y los números de la lección «El cuarto» (46 / 91 / 138 % del breaker). Esos números son de **otro** servidor: el de la lección, con 4 L40S y 2,500 W. El del simulador 4 pide 1,194 W con sus Max-Q, y así no se bota ni en la pared. Se resolvió sin mezclar los dos:

- La escena y el banco usan **el servidor del simulador 4**, con sus fuentes 1+1, y dejan escoger las tarjetas: las Max-Q (como se armó) o las **Server Edition**, que es lo que eligió el despacho. Con estas, el pico da 1,794 W.
- El contacto de pared lleva también **lo que ya estaba en el cuarto** (≈ 500 W, supuesto de la lección). Así, en horas de oficina el circuito queda al 91 %: no se bota, pero rompe la regla del 80 %. El día que todos preguntan sube al 127 %, y según la curva del QO115 se bota en 53 s a 12 min (el simulador usa ≈ 3.3 min).
- Los 46 / 91 / 138 % de la lección salen como la **pregunta de transferencia**, con su servidor de 4 L40S y sus 4 fuentes 3+1. Las pruebas los revisan contra `esperados.json`.

**Datos nuevos**, revisados en la web el 2026-12-03 (73 hechos en `content/equipos/enchufalo.json`):

- **NOM-001-SEDE-2012:** leída en el DOF.
  - Sigue vigente: la de 2018 nunca pasó de proyecto, y su modificación está en el Programa Nacional de Infraestructura de la Calidad 2026.
  - 110-4 da las tensiones. No menciona los 60 Hz.
  - El artículo 100 define la carga continua (tres horas o más) y el circuito derivado individual.
  - 210-19(a)(1) y 210-20(a) piden el 125 %.
  - 240-4(d) liga el calibre al breaker: 14 AWG a 15 A, 12 AWG a 20 A, 10 AWG a 30 A.
  - La tabla 210-21(b)(2) limita la carga: 12 A en un contacto de 15 A.
- **Las curvas de Square D QO:** las hojas de Schneider 730-02 (QO115), 730-03 (QO120) y 730-04 (QO220).
  - No traen tabla: se leyeron de la gráfica, con ±10 % en el tiempo. Son a 40 °C y en frío.
  - A 135 % un QO115 se bota en 37 s a 3 min, muy por dentro de UL 489 (menos de una hora).
  - La banda magnética de los de dos polos es mucho más alta que la de los de uno.
  - El QO se vende en México.
- **UL 489:** al 135 %, en menos de una hora; al 200 %, en menos de 2 minutos. Las fuentes son secundarias, porque la norma es de pago, y un resumen dice 3 minutos para los de 30 A. La **regla del 80 %** es otra cosa: es del NEC y de la NOM, y la guía de UL la dice como regla de uso con cargas de tres horas o más.
- **La fuente PWS-2K04A-1R**, según su hoja:
  - 1,000 W a 100–127 V con 12.5–9.5 A de entrada, y 1,980 W a 220–230 V con 10–9.8 A;
  - factor de potencia de 0.98 a plena carga;
  - 96.30 % de eficiencia a media carga en su prueba 80 PLUS a 230 V.

  Por qué da menos a voltaje bajo lo explica Dell: la capacidad la limitan las normas de los conectores de entrada.
- **La PDU:** la AP8841 del simulador 4 trae clavija **L6-30P** y pide un circuito de 30 A. Con los circuitos de 20 A del plan va la **AP8858NA3**, con clavija L6-20P, 16 A continuos y 208 V. La página lo dice: la clavija dice qué circuito pide.
- **El reparto 1+1:** el White Paper 206 de APC dice que cada fuente carga 50 % ± 10 % y que, si se cae un lado, la otra toma el 100 % al instante. También da su regla: vigilar contra el 40 % y no pasar del 50 % por circuito.

**Lo que hace:** tres instalaciones (el contacto de pared, A y B a 127 V, A y B a 220 V), dos juegos de tarjetas y tres cargas (reposo, oficina y pico, con las fracciones de la lección). Un reloj de ⏸ a ×600 y el botón «Se cae el circuito A».

- **Las lecturas:** los amperes y el % de cada circuito, la carga de cada fuente y lo que pide el servidor.
- El **calor de cada breaker**: una barra hacia el disparo, con la banda de su curva.
- La **bitácora del tablero**: la hora simulada de cada disparo y de cada apagón, y por qué pasó.
- Una frase de estado.
- **La escena:** los cables se pintan según su circuito (verde, ámbar arriba del 80 %, rojo arriba del 100 %, gris sin luz) y corren chispitas con la corriente. La palanca del breaker se va al centro con su banderita roja, y las luces de las fuentes cambian. Las etiquetas vivas dan los amperes en cada contacto.
- Debajo: la tabla de cada caso y la de las tres curvas, que se leen sin JavaScript; lo explicado desde cero (volt y amper con la manguera, el circuito, el breaker como termostato e imán, la regla del 80 % que no es cuándo se bota, por qué 220 V, y que la instalación la hace un electricista certificado); «Lo que no es exacto»; y los retos:
  - 4 metas: «Bótalo», «Ni se bota ni cumple» (3 h simuladas entre el 80 y el 100 %), «La redundancia de mentira» y «Que aguante»;
  - la apuesta del contacto de pared en oficina;
  - la pregunta del servidor de la lección.

**Simplificaciones, dichas en la página:**

- La curva es para una corriente fija. Si la corriente cambia, el motor suma la fracción del tiempo con la regla de Miner, y si baja de lo nominal el conteo vuelve a cero: no hay dato de cuánto tarda en enfriarse.
- Usa el medio de la banda. Donde la curva no promete botarse (110 %), no se bota.
- El factor de potencia es 0.95, el de la lección, y no se suma la pérdida de la fuente.
- Reposo y oficina aplican los supuestos de la lección a este servidor.
- El lugar de cada cosa en el cuarto es aproximado.

**Código:**

- `motor/electrico.mjs` y `datosEnchufar()` en `tools/datos.mjs`.
- `site/enchufar.js`, el panel. `equipo.js` carga el módulo de `correr.modulo` y le pasa la escena con `conEscena`.
- `site/enchufalo.js`, la escena, sobre `motor3d.js`, que ganó las **etiquetas vivas** (`vivas`) y se las pasa a `cfg.api`.
- `htmlEnchufar()` y `enchufarDe()` en el build.
- 28 pruebas en `prueba.mjs` (125 en total) y la de Chrome en `check.mjs`: 375, 1024 oscuro, 1440, sin WebGL y sin JS.
- Llamadas de dibujo: ≈ 52.

**Lo que no se hizo (fase B, en otra sesión):** «Conéctalo», el modo de armar al estilo de la torre y el rack. El electricista pone el circuito y su breaker, el cable del calibre correcto, los contactos y las PDU, y luego se conectan las fuentes. Las fallas, con su fuente:

- el contacto de pared en vez de un circuito dedicado;
- 127 V en vez de 220 V;
- un cable 14 AWG en un breaker de 20 A (240-4(d));
- sin circuito B;
- las dos PDU al mismo circuito;
- una clavija de 127 V que no entra en un L6-20R.

Cada una con su «Arréglalo» y la prueba final de tumbar el circuito A.

### Conéctalo: lo que quedó (2026-12-03)

La fase B de «Enchúfalo», en la misma página: un tercer botón, **«Conéctalo»**, junto a «Enchúfalo» y «Recorrerlo». Es el modo de armar de la torre y el rack, ahora con el banco eléctrico.

**El orden.** El encargo decía «cada fuente a su PDU, cada PDU a su contacto y cada contacto a su circuito y su breaker»: esa es la cadena, del servidor a la pared. Se armó al revés, del tablero al servidor, porque así se hace (el plan ya lo decía: «el electricista pone el circuito y su breaker, el cable del calibre correcto, los contactos y las PDU, y luego se conectan las fuentes»). Al encenderlo se suben los breakers.

- **El primer paso escoge el camino:** el breaker A de dos polos (220 V, el bueno), el de un polo (127 V) o **sin electricista: el contacto de pared**. Cada camino tiene sus pasos: 12 a 220 V (breaker, cable y contacto de A y de B, las dos PDU, cada PDU a su contacto y cada fuente a su PDU), 8 a 127 V (sin PDU: la AP8858NA3 es de 208 V, así que cada fuente va directo a su 5-20R, como en el banco) y 3 en la pared. Los pasos de los otros caminos no se listan, y «Paso n de total» cuenta solo los del camino.
- **Las fallas, cada una con su fuente** (revisadas en la web el 2026-12-03) y su «Arréglalo»:
  - el contacto de pared: en el pico se bota según la curva del QO115 (el mismo número que el banco: 127 %, 53 s a 12 min) y apaga todo el cuarto; el texto cita 210-21(b)(2), la regla del 80 % y lo que ya estaba;
  - un **multicontacto de ferretería** (el Volteck MUL-660 de Truper: 15 A, 1,875 W, de su ficha técnica): le pasan 14.9 A en el pico, el 99 %, y no cambia nada porque todo sigue en el mismo breaker; la NOM permite el cordón para un equipo que se cambia seguido (400-7) pero no como sustituto de la instalación fija (400-8, en la tercera sección de la NOM en el DOF);
  - 127 V: con las dos fuentes va bien, pero al caerse el circuito A la fuente 2 sola tendría que dar el 179 % y se apaga (la redundancia de mentira de la lección);
  - un cable 14 AWG en un breaker de 20 A (240-4(d)): funciona y el aviso explica por qué un inspector no lo deja;
  - el contacto B colgado del circuito A (un solo breaker para los dos) y las dos fuentes en la PDU A: todo funciona hasta la prueba del circuito A, y entonces se apaga todo;
  - una sola fuente: a 220 V aguanta sin redundancia; a 127 V o en la pared, en el pico su protección la corta;
  - **dos clavijas que no entran** (los intentos, que rebotan en el contacto A y la cámara va a verlo): la L6-30P de la AP8841 del simulador 4 y un cable 5-15P. La fuente es la regla general de NEMA en Wikipedia («cada combinación de voltaje y corriente tiene sus hojas»; las de seguro, curvas): ninguna fuente nombra esos dos pares, y la página lo dice en «Lo que no es exacto».
- **Al encenderlo** (`encenderEnchufalo` en `site/armado.js`): lo conectado se vuelve una instalación de `motor/electrico.mjs` y se cuenta con los mismos números del banco: reposo, oficina y pico con las Server Edition (los amperes y el % de cada circuito), el breaker que se bota en el medio de la banda de su curva, la fuente que se corta si una sola no da, y la prueba de tumbar el circuito A. La escena pinta cada fase igual que el banco: el color de cada cable, la palanca con su banderita, las luces de las fuentes y las PDU, las etiquetas con los amperes y las chispitas.
- **Lo que se descartó del encargo:** «un servidor de 220 V en un contacto de 127 V» no aplica a este servidor: su fuente acepta de 100 a 240 V, así que a 127 V funciona con la mitad de capacidad (la falla de 127 V). «Una extensión» quedó junto con el multicontacto, porque la fuente (400-8) dice lo mismo de las dos y el producto con ficha es el multicontacto.
- **Código:** `armado.js` acepta `si` con una lista de valores y `vistaDe` ya no muestra lo de un camino que dejó de hacer falta; `equipo.js` cuenta los pasos del camino, oculta los de otros caminos, carga el motor de `armado.motor`, pasa las cifras de cada fase (`r.cifras`, `r.porFase`) a los textos y a la escena; `motor3d.js` ganó `mirar` en los intentos; el build revisa `si` con listas, acepta `ya_estan` y lista sin JavaScript solo el camino bueno. `enchufalo.js` juntó los dos cuerpos de cada breaker en una pieza y comparte con el banco los colores, las etiquetas y las chispitas. 20 pruebas nuevas en `prueba.mjs` (145) y «Conéctalo» en `check.mjs` a 375 y 1440. Llamadas de dibujo, conectado y encendido: ≈ 90.

**Publicada el 2026-12-03** (main ac9619d, BUILD `3a3b584ded4d` verificado en vivo; «Conéctalo» probado en armaservidor.trueml.app a 375 y en escritorio; `check.mjs` completo: 83 de 83).

### El despacho: lo que quedó (2026-12-03)

La sesión que coordina las fases arrancó la fase 3. Quedó como el **simulador 6** de la galería (`/simuladores/servidor-despacho/`), en una sola parte.

**La forma: uno solo, sobre el rack.** El plan pedía «el servidor del despacho completo» y «Hazle una pregunta» ya cubría la pregunta que viaja, los 2.38 s, de 1 a 8 conversaciones y el reparto, con 3 L40S fijas. Para complementar sin repetir, este simulador **elige el servidor y lo rompe**:

- **El equipo es el rack del simulador 4** (las mismas piezas, fichas y vistas para «Recorrerlo»), con las GPUs de cada opción de la ficha del caso: la L40S sola del piloto, A 3 L40S, B 4 L40S, C 1 Server Edition y D 2 Server Edition. Las dos tarjetas que faltaban son copias en las ranuras 3 y 7; sin turbina, porque las dos son pasivas. Cada GPU brilla según lo que hace y lleva una etiqueta viva.
- **«Sírvelo»**:
  - la carga: la hora pico (llegadas al azar a la λ de la herramienta) o 8 a la vez como la prueba cerrada del Dojo, y una más;
  - el balanceador: al azar, por turno o viendo la fila;
  - cada GPU con quién escribe, quién lee, la fila y la memoria en tres barras (pesos, reserva del KV cache y lo que está en uso), como pidió §3;
  - el TTFT p95 de la tanda (nunca de la animación) y lo que aguanta por hora por la ley de Little;
  - una bitácora de lo que pasa.
- **Las fallas de §3, todas:**
  - el balanceador al azar (A: 4.24 contra 2.38 s);
  - «caben, pero no van rápido» (8 a la vez en una sola GPU: 0 % a ≥ 20 tokens/s);
  - la caída de la GPU 1 en la hora pico (A: 533 < 750 preguntas por hora; B y D: 800);
  - el expediente completo (rechazado con 8,192 de contexto; con 40,960 entra, ≈ 10.5 GB de KV y ≈ 24 s de lectura en una L40S, y lo de atrás espera);
  - la novena que espera con memoria libre;
  - la preemption con la memoria recortada del Dojo (0.55);
  - y una que salió al revisar: con la memoria recortada y el contexto de 40,960, **vLLM no arranca** (lo revisa al arrancar, como `vllm_dojo.py`).
- **Retos**:
  - 6 metas: «La promesa», «20 para cada quien», «Que aguante la caída», «La novena espera», «Una preemption» y «El expediente»;
  - la apuesta: ¿B por turno cumple? No, su piso es de 2.38 s;
  - la pregunta para otra prueba: por qué el Dojo mide una sola L40S a un tercio de la llegada, y por qué su p95 sale peor que el de las 3 por turno.

**El motor (`motor/servidor.mjs`), extendido sin cambiar «Hazle una pregunta»** (sus 33 pruebas pasan igual). Lo nuevo, todo opcional:

- el reparto por turno;
- las llegadas abiertas (Poisson);
- `tumbar`, una réplica que cae y pierde lo que tenía a medias;
- el KV cache en bloques de 16 con `kvTokens`, portado de `vllm_dojo.py`: entra si hay bloques, y si se acaban a media respuesta sale la última que entró y vuelve a leer su prompt;
- `maxModelLen`, que rechaza con un 400;
- un prompt de otro largo.

`datosServir()` en `tools/datos.mjs` lo saca todo de la herramienta de sizing, la ficha del despacho y los hechos del simulador. La tabla del p95 reproduce la del caso del despacho; la C al azar da 4.064 contra 4.07, porque el caso usa el prefill redondeado a 1.724 s.

**Datos nuevos**, revisados en la web el 2026-12-03 (`hechos` en `content/simuladores/servidor-despacho.json`):

- **Qwen3 32B**: `max_position_embeddings` 40,960 (en Qwen3-32B y en el AWQ), con 32,768 de contexto nativo y YaRN hasta 131,072, que puede empeorar los textos cortos.
- **Las tarjetas**: la L40S (48 GB, 350 W, pasiva, dos ranuras de 4.4 × 10.5 pulgadas) y la Server Edition (96 GB, hasta 600 W, pasiva, el mismo tamaño).
- **La tarjeta madre**: la WRX90E tiene 6 ranuras x16 y una que trabaja a x8; ASUS no dice cuántas tarjetas de dos ranuras caben. El chasis sí: 11 ranuras «pensadas para 4 GPUs de dos ranuras».
- **vLLM 0.34**: `gpu_memory_utilization` vale **1.0** por omisión con el KV cache extensible (0.92 sin él; era 0.9 hasta la 0.20), y la preemption es por recompute.
- **LiteLLM**: `simple-shuffle` es su reparto por omisión.

**Lo que no cuadra, y la página lo dice** («Lo que es aproximado»):

- No es el servidor que cotizó el despacho (un Exxact TensorEX con dos EPYC). Para la fila y la memoria solo cuentan las GPUs.
- Las tarjetas copiadas no llevan cable de corriente en la escena.
- La reserva de KV es la de la herramienta, con 10 % de margen; con vLLM 0.34 real sale un poco más grande.
- El paso del motor deja ir un poco más rápido que la herramienta de sizing, que cuenta 2 rápidas por L40S. Con 8 a la vez por turno, el motor deja pasar la meta de velocidad hasta con A (3 por GPU). Por eso esa meta no separa A de B: lo que las separa son el piso de 2.38 s y la caída.
- El expediente: la ficha dice 33,000–40,000 tokens, así que su KV da 8.65–10.49 GB; el 8.7–10.6 de §3 salía de 33,250–40,250, la nota de la ficha.
- Una GPU caída pierde lo que tenía a medias, porque aquí el balanceador no reintenta.

**Código:**

- `site/servir.js` (el panel) y `site/despacho.js` (la escena). `rack.js` exporta `construir`.
- El build acepta simuladores sobre el equipo de otro, con `escena`, `sin_armado`, `textos_de` y `hechos` propios, y agrega `servirDe()` y `htmlServir()`; sin JavaScript se leen la tabla del p95 y la de memoria y lugares.
- 28 pruebas nuevas en `prueba.mjs` (173 en total) y «Sírvelo» en `check.mjs` a 375, 1024 oscuro, 1440, sin WebGL y sin JS.
- Llamadas de dibujo: ≈ 190–230 (meta ≤ 250).

**Costo medido** (`get_usage` al empezar el código y al cerrarlo, una sesión de Claude Code con Opus): límite de 5 horas de **31 → 38 %** antes de publicar, y semanal de todos los modelos **9 → 10 %**. Son lecturas de la cuenta entera.

**Publicada el 2026-12-03** (main c6e395a, BUILD `5cf211668197` verificado en vivo en `/sw.js`). En armaservidor.trueml.app se corrió «Sírvelo» completo (las 6 metas, sin errores, a 375 y a 1440 en oscuro), y los otros cinco simuladores y la portada cargan sin errores a 375 y a 1440. `check.mjs` completo, 96 de 96.

**Sigue:** la fase 4 (el cuarto y los simuladores de los 6 casos), en otra sesión.

### El cuarto: lo que quedó (2026-12-03)

La sesión que coordina las fases arrancó la fase 4A. Quedó como el **simulador 7** de la galería (`/simuladores/el-cuarto/`), en una sola parte.

**La forma: el fin de semana, no otro banco eléctrico.** «Enchúfalo» ya cubre los circuitos, el tablero, las PDU y la redundancia. Para complementar sin repetir, «El cuarto» parte de ahí resuelto (los dos circuitos de 20 A a 220 V se citan y se ven conectados) y pone a prueba lo que falta, con el tiempo de un fin de semana:

- **El equipo es el cuarto de «Enchúfalo»** (las mismas piezas y fichas para «Recorrerlo»), más lo nuevo: el UPS (en el piso, entre el contacto A y la PDU A), su cable de señal al servidor, dos minisplits, la rejilla del aire del edificio, el sensor al frente del rack y el cable de la BMC al switch. Sale el aire en puntitos de lo que está prendido y lleva etiquetas vivas (la banda en el sensor, la batería, cada aparato, la red de la BMC, el servidor).
- **«Pásale el fin de semana»**: de viernes a las 18:00 a lunes a las 9:00, con el reloj hasta ×3600. Se elige el aire (el del edificio, el minisplit de 1 t o dos de 2 t, con o sin arranque automático), el UPS (ninguno, sin señal o con señal), la red de la BMC (la de la oficina, IP pública o VLAN de gestión), el servidor (el del simulador, con los watts del banco de «Enchúfalo», o el de 4 L40S de la lección) con su carga (reposo, lote de noche o pico) y el sensor con alerta. Se rompe con un apagón, un minisplit descompuesto y alguien de internet que busca BMCs.
- **Las fallas de §3:**
  - el viernes a las 19:00 se apaga el aire del edificio y el throttling es silencioso (sin sensor, la bitácora dice que nadie se entera);
  - el UPS sin cable de señal: sigue lo que dice la tabla y se apaga de golpe;
  - la BMC expuesta a internet: quien busca BMCs la encuentra;
  - y las que respalda la lección: sin UPS, de golpe al instante; el minisplit de 1 t no alcanza con el servidor de la lección en el pico; sin arranque automático, al volver la luz los minisplits se quedan apagados; uno descompuesto con N+1 y el cuarto sigue.
- **Retos**: 6 metas («El fin de semana», «N+1», «Apágalo bien», «De golpe», «Nadie se enteró» y «La BMC en su VLAN»), la apuesta (¿cuánto aguanta el UPS con 2,500 W? minutos) y la pregunta del minisplit de 1 t con los dos servidores.

**El calor, como banda** (lo que pedía §4). La orilla de arriba es la cota de la lección: solo el aire del cuarto absorbe el calor (reproduce los 5.5 y 6.6 °C por minuto). La de abajo supone paredes, piso y techo que nunca se calientan y le quitan calor al aire según su resistencia superficial de ISO 6946 (0.13, 0.10 y 0.17 m²·°C/W): con el cuarto de la lección son ≈ 374 W por °C. Lo real queda en medio y, con las horas, se acerca a la de arriba. Arriba de lo que aguanta la tarjeta la banda ya no sigue («más de»). Sin aire, con el servidor de la lección en el pico, el aire pasa de 27 °C entre 27 y 34 s, y la orilla lenta se queda en 32 °C.

**El throttling no tiene temperatura publicada**: NVIDIA no da la de la L40S y la de la Server Edition es relativa. Así que el simulador dice «puede haber throttling» cuando la orilla rápida pasa lo que promete el chasis (35 °C) y «hay throttling» cuando hasta la lenta pasa lo que aguanta la tarjeta (45 °C la Server Edition, 50 °C la L40S). Lo que sí se sabe: el reloj baja a la mitad o menos (nvidia-smi).

**Datos nuevos**, revisados en la web el 2026-12-03 (`hechos` en `content/simuladores/el-cuarto.json`):

- **El UPS:** el Eaton 9PX6K (6,000 VA / 5,400 W, doble conversión, tarjeta de red, RS-232 y USB). Su tabla de autonomía: 57 min a 540 W, 22 a 1,350, 9 a 2,700, 5 a 4,050 y 3 a 5,400; la hoja de datos dice 8 min a 2,700 W, y la página lo cuenta. Se escogió porque APC publica para el SRT6KXLI solo dos puntos en papel (8.7 min a 3,000 W y 2.5 a 6,000), que van de comparación.
- **El apagado:** apcupsd apaga cuando quedan 3 minutos (MINUTES) o 5 % (BATTERYLEVEL), por omisión; NUT, con «en batería y batería baja» (OB LB) o FSD, y sin comunicación solo da por crítico un UPS que ya sabía en batería: sin cable, nunca apaga.
- **ASHRAE** (4.ª ed., tabla 2.1 de la fe de erratas de 2016): recomendado de 18 a 27 °C; A1 hasta 32 y A2 hasta 35.
- **El chasis 747** (Supermicro, SYS-7047GR-TPRF): de 10 a 35 °C.
- **Las tarjetas:** la Server Edition, de 0 a 45 °C de ambiente, con su tabla de aire (43 pies cúbicos por minuto a 25 °C, 65 a 35, 125 a 45); la L40S, de 0 a 50 °C.
- **nvidia-smi:** el HW Thermal Slowdown baja el reloj «por un factor de 2 o más».
- **El White Paper 179 de Schneider:** sin aire, «5 °C por minuto o más».
- **ISO 6946:** la resistencia superficial interior, de una fuente secundaria (la norma es de pago).
- **La BMC:** la alerta de CISA de 2013 (la VLAN de gestión), la guía de CISA y la NSA de 2023, CVE-2024-54085 en el catálogo de CISA desde el 25 de junio de 2025, y el escaneo de Lava del 6 de mayo de 2026 (36,872 BMCs expuestos y 24,650 que entregan el hash).
- **Los minisplits:** el arranque automático depende del modelo (Pioneer lo trae).

**Lo que no cuadra, y la página lo dice** («Lo que es aproximado»):

- El aire del edificio trabaja en el horario de la oficina y, mientras está prendido, alcanza. Los minisplits sostienen 24 °C, y no se cuentan personas ni paredes que meten calor.
- El apagado ordenado usa los 3 minutos de apcupsd y supone que el sistema alcanza a apagarse en ese rato; el nivel del Eaton se configura y su valor de fábrica no se encontró.
- En un apagón solo el servidor va al UPS (la lección pone también el switch). Al volver la luz el servidor no se prende solo (en la vida real lo decide el BIOS).
- La batería es nueva y se gasta según la tabla a la carga de ese momento. Con el servidor del simulador en reposo (537 W), la carga queda 3 W abajo del primer punto de la tabla y lo dice.
- El lugar de cada cosa en el cuarto y el tamaño del UPS y de los minisplits son aproximados.

**Código:**

- `motor/cuarto.mjs` y `datosCuarto()` en `tools/datos.mjs`.
- `site/finde.js` (el panel) y `site/cuarto.js` (la escena). `enchufalo.js` exporta `construir`, devuelve `interno` y acepta `sinRed`.
- El build ahora junta, en un simulador sobre el equipo de otro, las piezas, los cables y los grupos de los textos, y suma `extra` (piezas, cables y medidas) al equipo. Agrega `cuartoDe()` y `htmlCuarto()`; sin JavaScript se leen la tabla del UPS y la del calor. Las fichas que toma de «Enchúfalo» siguen con sus marcadores.
- 27 pruebas nuevas en `prueba.mjs` (200 en total) y «El cuarto» en `check.mjs` a 375, 1024 oscuro, 1440, sin WebGL y sin JS.
- Llamadas de dibujo: ≈ 102.

**Costo medido** (`get_usage`, una sesión de Claude Code con Opus; lecturas de la cuenta entera): límite de 5 horas de **40 → 48 %** y semanal de todos los modelos **10 → 11 %**, de la primera lectura a la publicación.

**Publicada el 2026-12-03** (main 8aa62b3, BUILD `aacc1868ce08` verificado en vivo en `/sw.js`). En armaservidor.trueml.app: la galería lo enlaza, el panel y la escena cargan sin errores a 375 y en escritorio, y un apagón con el cable de señal apaga bien. `check.mjs` completo, 109 de 109.

**Lo que no se hizo (una parte B posible, en otra sesión):** «Prepáralo», el modo de armar: el UPS al circuito A y a la PDU A, su cable de señal con NUT, los dos minisplits en sus circuitos con arranque automático, el sensor y la BMC a su VLAN, con «Arréglalo» para cada falla y la prueba final de un apagón y un minisplit descompuesto. El motor y la escena ya tienen todo lo que necesita; faltan los pasos (`armado`) y su texto.

### Los 6 casos: lo que quedó (2026-12-03)

La sesión que coordina las fases arrancó la fase 4B. Quedó como **la tarjeta 8 de la galería, «Los 6 casos»**, con su índice en `/casos/`; con ella se cierra el primer corte.

**La forma: una tarjeta con su índice, no seis tarjetas.** Seis tarjetas más en la galería la llenarían de servidores iguales. Una sola tarjeta (seis racks iguales en la ilustración) lleva a `/casos/`, que lista los seis con quién es, qué aprende y «lo que lo rompe». **El despacho es el simulador 6**, que ya existía: en vez de repetirlo, ganó las tres preguntas. Los otros cinco son `/simuladores/caso-<id>/`.

**Cada caso es datos, no código.** Todos van sobre el mismo equipo (el rack del simulador 4, con la escena `despacho.js` del 6) y el mismo panel (`site/servir.js`) y motor (`motor/servidor.mjs`). Cada caso es un JSON (`content/simuladores/caso-<id>.json`) que solo nombra hechos de su ficha, más sus textos en `es.json`. Las opciones toman las entradas de la herramienta de sizing **tal cual el enlace de la lección del caso** (`U=60&r=20&Np=12000…`), así que el motor reproduce los números de cada ficha sin escribir ninguno: la clínica lee 12,000 tokens en 1.39 s (Server Edition) y 3.84 s (L40S en INT4), con 7 y 2 lugares; la fábrica, 0.54 y 0.56 s con 7 y 4 lugares; gobierno, λ 0.071/s, 0.93 y 0.68 s, 0 y 13 lugares; la startup, 13 lugares y 9.0 a la vez. Un número dentro de un hecho largo se nombra `{ hecho, tras: "texto" }` (el primero después de ese texto).

**El costo frente al primer simulador** (lo que pedía §7, «el segundo cuesta menos de la cuarta parte»): el código nuevo fue una generalización de lo que ya había (≈ 120 líneas en `servir.js`, `datosServir()` y el build, más el `vecino` y `horasNoche` en el motor) y luego cinco JSON de datos y sus textos. Lo que más costó fue escribir los textos; ningún caso necesitó código propio.

**Cada caso, con su falla propia** (todas de su ficha):

- **La clínica**: A/B con L40S en INT4 y C/D con Server Edition en FP8. El p95 sale de **la simulación del propio caso** (sus prompts van de 12,000 a 30,000 tokens): A 10.3 s y B 10.2 s no cumplen 8 s; C 4.3 y D 3.7 sí. «Manda un expediente del p95» (30,000 tokens) y la caída de madrugada (N+1). Con una GPU caída, la ficha solo simuló D; en las demás la lectura dice «la ficha no lo calculó» (el valor -1 en los datos).
- **La fábrica**: A (dos L4 con el 9B) y B (dos L40S con el 27B), y **T, la Jetson AGX Thor, descartada**: al elegirla no arranca nada y la página cita la FAQ de NVIDIA («Jetson developer kits are not intended for production use») y su techo con el 27B, ≈ 9 tokens/s (273 GB/s entre los pesos), abajo de los 15 que pide la planta. **«Al gabinete de la línea»**: el reloj de los núcleos a la mitad (nvidia-smi) dobla el prefill; la memoria no se frena, así que escribir casi no cambia, y la frase lo dice.
- **La financiera**: trabajo por lote. **«El lote de la noche»**: 32 llamadas a la vez por GPU (cerrado, sin pausa); las horas de la noche = audio ÷ RTFx (la banda de la ficha) + llamadas ÷ las que el motor resume por hora, por el día (normal o pico) entre las GPUs (`horasNoche`). Contra la tabla de la ficha: A 5.70 h (5.75), B 2.85 (2.87), C 6.30 (6.02), D 3.15 (3.01); el motor resume el día en 1.98 h de una L40S (la ficha, 2.08). El día pico no cabe con A y sí con B.
- **La dependencia de gobierno**: la L40S llega rápido (0.93 s) pero escribe a 19.7 tokens/s, abajo de 20 ni sola: 0 lugares; la Server Edition, 13. Con 4 a la vez, el motor da 0 % de respuestas rápidas con A y 100 % con B.
- **La startup SaaS**: C, D y E (una, dos y tres Server Edition). **El vecino**: un despacho sube documentos de 4,000 tokens; nadie, 5,000 de golpe, tope de 13 o tope de 4. En el motor (10 minutos): sin vecino el TTFT p95 de los demás es 0.71 s, con tope de 4 0.80 s, y con los 5,000 de golpe pasa de 9 minutos. La lectura usa la espera p95 de la simulación del caso (`vecino.py`, hecha con D); con C o E dice que no la hay.

**Las tres preguntas** (`cuentasDe()` en el build, una tabla y tres respuestas al final de cada caso y del simulador 6): **a cuántas personas atiende** (los lugares rápidos entre lo que pide cada persona en el pico, por Little; en la financiera, las llamadas que caben en la ventana), **cuánto cuesta por persona al mes** (el costo propio de la ficha, de la herramienta de TCO, entre sus usuarios; «—» donde la ficha no lo calculó) y **qué pasa si lo rentas** (las tarjetas 24 × 7 de la nube más barata confirmada a AWS) **o lo mandas a colocation** (los kW del servidor con todo a fondo, sus GPUs más el resto del chasis del rack, por US$250–270 por kW de Querétaro). La conclusión, en cada caso: la API sale más barata (la fábrica US$2.27 al mes por todo, la startup US$68.88, gobierno US$12) y el servidor propio se compra por la privacidad (la red de planta, la red aislada, la promesa a los clientes, los datos de salud); **la excepción es la financiera**, donde la API cuesta US$8,730 al mes contra US$3,121 del propio: con volumen, comprar gana también en precio.

**Datos nuevos**, revisados en la web el 2026-12-03 (`hechos` en `content/casos.json`):

- **La renta por hora**, en la lista de precios de EC2 publicada ese día (us-east-1, bajo demanda): L40S US$1.861 (g6e.xlarge), Server Edition US$3.36312 (g7e.2xlarge; Google Cloud cobra US$4.49993), L4 US$0.8048 (g6.xlarge). Lo más barato que se confirmó: L40S US$0.79 y L4 US$0.44 (RunPod Community Cloud), Server Edition US$1.80 (Nebius). La región de México de AWS no tiene GPUs.
- **Colocation**: Querétaro US$250–270 por kW al mes (CBRE, Global Data Center Trends 2026, 250–500 kW, primer trimestre; antes se citaba como «CBRE, 1T 2026»); EE. UU. US$195.94 (CBRE, North America H2 2025; en H1 2026 subió 4.3 % sin cifra publicada). Son mayoristas; un cliente de 2–3 kW paga más y no hay tarifa pública.
- **La Jetson AGX Thor**: la FAQ de NVIDIA (los kits no son para producción; kit US$5,499; módulo T5000 US$4,999 por 1,000) y la hoja de los módulos (el T5000 aguanta 80 °C en su placa térmica). NVIDIA no publica la temperatura de operación del kit.
- **La L4**: 72 W, una ranura y perfil bajo (página de NVIDIA).

**Lo que no cuadra, y la página lo dice** («Lo que es aproximado» de cada caso): las L4 se dibujan como las L40S; el calor es un solo escalón; la opción E de la clínica (pares con tensor parallel) y la C de gobierno (dos servidores) no se arman; la animación del vecino no termina; la financiera transcribe primero y resume después, sin diarización.

**Código:**

- `tools/datos.mjs`: `numeroRef()`, `idsDe()`, `datosServir()` general (cualquier ficha, `sizing` e `ids` por opción, `p95` de la ficha, opciones descartadas, `calor`, `vecino`, `lote` con una hora de motor por tipo de GPU) y `cargar()` lee `casos.json` y las seis fichas.
- `motor/estatico.mjs`: `estado.ids` (las entradas tal cual el enlace). `motor/servidor.mjs`: `vecino` y `horasNoche()`. «Hazle una pregunta» y el simulador 6 dan exactamente lo mismo que antes.
- `site/servir.js`: los controles salen según `D.controles`; el calor, el vecino, el lote (el día y la cota), la opción descartada, las metas nuevas y la fila elegida en las tres preguntas. `site/despacho.js`: cero tarjetas.
- `tools/build.mjs`: los textos de un caso se juntan con `casos.comun` (`mezclar`); cada hecho de la ficha es `{f_<id>}`; `cuentasDe()`, la tabla de la noche, el índice `/casos/`, la tarjeta con `ruta` en la galería y `[texto](url)` en el texto en línea (antes salía crudo, por ejemplo en «Lo que sigue» del simulador 6). `apps/trueml/sync.mjs` copia las seis fichas.
- 27 pruebas nuevas en `prueba.mjs` (227) contra las fichas, y «casos» en `check.mjs`: el índice y los cinco casos a 375 y 1440 oscuro, cada caso con su falla y sus metas a 375 y 1440 (WebGL) y sin WebGL, y el HTML sin JavaScript.

**Costo medido** (`get_usage`, una sesión de Claude Code con Opus; lecturas de la cuenta entera): la primera lectura (49 %) era de la ventana de 5 horas anterior, a 8 minutos de reiniciarse; en la ventana nueva, **6 %** al publicar. Semanal de todos los modelos **12 → 13 %**. La verificación de precios la hizo un subagente en paralelo.

**Publicada el 2026-12-03** (main c1e4c1c, BUILD `e1eeec01c3aa` verificado en vivo en `/sw.js`). En armaservidor.trueml.app: la galería enlaza `/casos/`, el índice lleva a los seis, y la fábrica (la Thor y el calor), la startup (el vecino de golpe y con tope) y la financiera (el día pico) cumplen sus metas a 375 y en escritorio. `check.mjs` completo, 142 de 142.

**Lo que no se hizo:** ninguna parte quedó pendiente. Lo que se podría sumar después: un modo de armar por caso (por ejemplo, el gabinete de la fábrica) y la opción E de la clínica con el costo del cable entre tarjetas.

### Tu compu y la memoria unificada: lo que quedó (2026-12-03)

La sesión que coordina las fases arrancó la fase 6. Quedaron como **los simuladores 2 y 3** de la galería, en una sola parte: `/simuladores/tu-compu/` y `/simuladores/memoria-unificada/`.

**La galería, de lo chico a lo grande.** La Jetson sigue primero (decisión del usuario del 2026-12-02); luego **Tu compu** (2), **La caja de memoria unificada** (3) y lo demás se recorre dos lugares: «Hazle una pregunta» 4, la torre 5, el rack 6, «Enchúfalo» 7, el despacho 8, el cuarto 9 y «Los 6 casos» 10. Los textos que decían «el simulador 4» (el rack) ahora dicen 6, y así cada uno; la Jetson termina con «Lo que sigue: Tu compu».

**La forma: dos equipos en 3D con un solo motor.** Como la Jetson: un equipo para recorrer y, encima, «Córrele un modelo». Los dos usan el mismo motor (`motor/caja.mjs`), el mismo panel (`site/caja.js`) y la misma página del build (`cajaDe()` y `htmlCaja()`); cambia la sección `caja` de su JSON y la escena.

- **Tu compu** (`content/equipos/tu-compu.json`, `site/tu-compu.js`): una torre abierta sobre la mesa con UNA tarjeta (RTX 2060, RTX 3060 12 GB, RTX 4090 o RTX 5090), la RAM, la fuente y el monitor. Frente al vidrio, **las capas del modelo** como placas: verdes las que viven en la VRAM, azules las de la RAM, ámbar las derramadas; un token las recorre y tarda en cada pila la parte del tiempo de su memoria. La tarjeta va en la ranura de arriba (x16) o la de abajo (x4). ≈ 45 llamadas de dibujo.
- **La caja de memoria unificada** (`content/equipos/memoria-unificada.json`, `site/memoria-unificada.js`): una Mac mini (M5 Pro), una Mac Studio (M4 Max, M5 Max o M5 Ultra) y una DGX Spark; sobre la elegida, una **columna de memoria** (lo que macOS no deja a la GPU, los pesos, el KV; lo que se pasa, rojo) y en su frente la barra de lo que lleva leído del prompt. ≈ 20 llamadas de dibujo.

**El motor (`motor/caja.mjs`).** Sin cifras propias:

- escribir: t_token = lo que vive en la VRAM ÷ (η_GPU × B_VRAM) + lo que vive en la RAM ÷ (η_CPU × B_RAM) + lo derramado ÷ B_PCIe (cota);
- leer: la velocidad de pp512 medida, escalada por los parámetros (≈ 2P operaciones por token); con capas en la RAM y bloques de ≥ 32 tokens, llama.cpp hace las cuentas en la GPU (`--op-offload`), así que se suma copiar por la ranura los pesos de la RAM en cada bloque de 512 (razonamiento propio, dicho en la página);
- cargar: del disco al paso del más lento (disco o ranura) y, ya en la caché, solo la ranura;
- `-np` fijo: el contexto ÷ np por lugar; un prompt más largo, HTTP 400;
- la fuente: contra la potencia de sistema que publica NVIDIA (el simulador no apaga nada: no hay cifra pública de lo que pide el resto de una computadora cualquiera).

**La regla de los números, cumplida con mediciones publicadas** (lo que pedía §3: el 0.7 fijo no aguanta fuera del centro de datos). La eficiencia de cada máquina sale de la tabla de llama.cpp con Llama 2 7B Q4_0 (llama-bench, tg128 y pp512): la de CUDA (#15013) y la de Apple (#4167). Quedó de 51 % (la 2060, estimada) a 83 % (la M5 Pro). El procesador, de un barrido publicado de InventiveHQ (i7-8700 con DDR4-2400 en dos canales, sin GPU: 2.89 tokens/s con un 14B en Q4_K_M) → 69 %. Cada formato escribe a su paso: el factor sale de la tabla del README de llama-quantize con un 8B (Q8_0 aprovecha 1.23× lo de Q4_K_M; Q2_K, 0.72×).

**Lo que da, recalculado con fuentes** (las pruebas lo revisan):

- **El offload del plan, 47 → 12.5 → 7, ahora es ≈ 32 → 11 → 6.5 tokens/s** (el 8B en Q4_K_M en la RTX 2060 con DDR4-3200: todo en la tarjeta, la mitad, todo en el procesador). La diferencia: no hay medición de la 2060 sin SUPER, y la 2060 SUPER aprovecha solo el 51 % de su memoria. **Con 9 de 32 capas en la RAM ya va a la mitad.**
- El 8B completo cabe en los 6 GB con 4,096 de contexto y no con 8,192 (KV y búfer).
- **El derrame de Windows:** el 8B en Q8_0 derrama 3.3 GB y escribe a ≈ 4 tokens/s; en Linux no arranca; con 20 capas en la tarjeta escribiría a ≈ 9.5.
- **`-np 4`** con `-c 8192`: 2,048 por lugar y HTTP 400 con el prompt del despacho (lo del Dojo). Corrección al encargo: desde el PR #16736 (2025-11-02), sin `-np` llama-server abre 4 lugares con el KV unificado y no pasa; el 400 sale con `-np` fijo, y así lo dice la página.
- **La ranura x4:** escribir no cambia; cargar desde la caché pasa de 0.16 a 0.62 s (la 3060) y, con la mitad de las capas en la RAM, leer el prompt del despacho de 7.5 a 13.1 s. Es un mito a medias.
- **La caja:** Qwen3 32B en Q4_K_M lee el prompt del despacho en **5.9 s en la M5 Ultra y 32.9 s en la M4 Max** (el plan decía ≈ 6 y ≈ 30), 9.1 en la M5 Max, 9.5 en la DGX Spark y 18 en la Mac mini; escribe a 31, 14, 21, 10 y 11 tokens/s. «Cabe y escribe bien, pero tarda en leer.»
- **Q2_K:** pesa 35 % menos que Q4_K_M y escribe apenas más rápido (11 % en la tabla de llama-quantize con un 8B; ≈ 5 % en el simulador con el 32B, que además lee su KV); en el Dojo, 0/12 en el examen y la misma velocidad. La pantalla lo dice al terminar.

**Datos nuevos**, revisados en la web el 2026-12-03 (`hechos` de los dos JSON, con fuente y nota):

- RTX 2060 (6 GB, 336 GB/s, 160 W, 500 W de sistema, PCIe 3.0, 1,920 núcleos a 1,680 MHz), la de 12 GB, la de laptop (80–90 W; la Max-Q 264 GB/s y 65 W, de Wikipedia: NVIDIA solo publica los 6 GB) y la 2060 SUPER (448 GB/s, 2,176 núcleos a 1,650 MHz; llama-bench 60.04 y 1,420); RTX 3060 (12 GB, 360 GB/s de TechPowerUp porque NVIDIA no lo publica, 170 W, 550 W, PCIe 4.0; 75.57 y 2,137.5); RTX 4090 (850 W; 186.21 y 11,993) y RTX 5090 (1,000 W; 290.02 y 14,073).
- DDR4-3200 y DDR5-5600 en dos canales (51.2 y 89.6 GB/s), PCIe 3.0/4.0/5.0 por carril (0.985, 1.969 y 3.938 GB/s).
- Bits por peso reales de GGUF (README de llama-quantize, Llama 3.1 8B): Q4_K_M 4.8944, Q8_0 8.5008 y **Q2_K 3.1593** (no 3.35 como decía «Datos que faltan»).
- Apple (#4167, Q4_0): M5 Pro 66.33 y 1,620.64; M4 Max 83.06 y 885.68 (con una versión de 2023, dicho en la página); M5 Max 119.92 y 3,219.99; M5 Ultra 179.10 y 4,944.66. DGX Spark en la tabla de CUDA: 57.21 y 3,062. La M4 Max: 546 GB/s y hasta 128 GB (página de soporte de Apple).
- macOS deja a la GPU el 75 % de la memoria con más de 32 GB (2/3 con menos), la regla que da ggerganov en #4167; Apple no lo documenta.
- El búfer de cálculo (258.5 MiB, issue #10664), `--op-offload` (PR #13386) y su umbral de 32 (PR #18535), el «Sysmem Fallback» (driver 536.40; «Prefer No Sysmem Fallback» desde el 546.01, artículo 5490 de NVIDIA) y `-np` automático (PR #16736).

**Lo que no se encontró y la página lo dice:** ninguna medición de la RTX 2060 sin SUPER (ni de escritorio ni de laptop), ninguna de un 32B denso en Apple o en la DGX Spark con llama.cpp (se escala desde el 7B), el texto completo del artículo de Puget sobre PCIe y una fuente de Apple para el límite de la GPU.

**Tu RTX 2060: por medir.** La página trae «Tu máquina: por medir» (plegado) y `content/banco/mi-compu.json`, con `tg` y `pp` en null. Cuando el usuario corra los comandos, escribe ahí sus números y el build usa su medición («medido en tu máquina»). Los comandos (Windows, llama.cpp para CUDA):

```
nvidia-smi --query-gpu=name,memory.total,power.limit,pcie.link.gen.max,pcie.link.width.max --format=csv
llama-bench -m llama-2-7b.Q4_0.gguf -ngl 99 -p 512 -n 128
llama-bench -m Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf -ngl 33,24,16,8,0 -p 512 -n 128
```

El primero contesta la decisión 11.6 (escritorio o laptop, cuánta VRAM); el segundo es la prueba de la tabla de llama.cpp (tg128 → `tg`, pp512 → `pp`); el tercero es el offload de verdad, para comparar con la tabla de la página (va en `offload`).

**Retos:** en Tu compu, 6 metas («Todo en la VRAM», «La mitad con poquitas», «No truena, se arrastra», «El 400», «La ranura x4», «Fuera de lo probado») y la pregunta del amigo con la 3060 y 64 GB de RAM; en la caja, 4 metas («El 32B del despacho en una caja», «Cabe, pero tarda en leer», «Q2 no es la salida», «El 70B en la Mac mini») y la pregunta de las 18 personas del despacho. La Jetson no se repite: la caja la enlaza para «8 GB no son 8 GB» y la microSD.

**Código:** `motor/caja.mjs`, `datosCaja()` en `tools/datos.mjs`, `site/caja.js`, `site/tu-compu.js`, `site/memoria-unificada.js`, `cajaDe()` y `htmlCaja()` en el build, las dos ilustraciones, 30 pruebas nuevas en `prueba.mjs` (257) y `--solo compu` en `check.mjs` (las dos páginas a 375, 1024 oscuro, 1440 y sin WebGL, cada falla y cada meta, y sin JavaScript sin marcadores sueltos).

**Costo medido** (`get_usage`, una sesión de Claude Code con Opus; lecturas de la cuenta entera): límite de 5 horas **9 → 19 %** y semanal de todos los modelos **13 → 14 %**. La verificación de datos la hizo un subagente en paralelo.

**Publicada el 2026-12-03** (main 517674a, BUILD `7182d3e95c44` verificado en vivo en `/sw.js`). En armaservidor.trueml.app la galería enlaza los dos en los lugares 2 y 3, y los dos corren completos (cargar, leer, escribir) sin errores a 375 y a 1440 en oscuro. `check.mjs` completo, 168 de 168.

**Lo que no se hizo:** «Ármala» de la computadora (poner la tarjeta, la RAM y la fuente, con la ranura y la fuente equivocadas como fallas) y la sesión de medición en la máquina del usuario, que espera a que él corra los comandos.

### La workstation y la escala: lo que quedó (2026-12-03)

La sesión que coordina las fases arrancó la fase 7. Quedaron **dos simuladores** y con ellos la escalera completa: **«La workstation»** (`/simuladores/workstation/`, el 6 de la galería, justo después de la torre) y **«La escala»** (`/simuladores/la-escala/`, el 12, al final). La galería va de lo chico a lo grande: la Jetson 1, Tu compu 2, la caja 3, «Hazle una pregunta» 4, la torre 5, **la workstation 6**, el rack 7, «Enchúfalo» 8, el despacho 9, el cuarto 10, «Los 6 casos» 11 y **la escala 12**. Los textos que decían «simulador 6» (el rack) dicen ahora 7, y así cada uno; la torre termina con «Lo que sigue: La workstation» y el cuarto enlaza la escala.

**La forma: datos sobre lo que ya existía.**

- **La workstation** es la torre del simulador 5 (`equipo: "torre"`, sus piezas, fichas y vistas para «Recorrerla»), sin rehacer el 3D, con el panel «Sírvele». La escena (`site/workstation.js`) llama a `construir` de `torre.js` (ahora exportado) y le suma: una tercera tarjeta (copia en la ranura 3), el enfriamiento de cada tipo (la turbina de la Max-Q, dos ventiladores abajo para la RTX 5090, nada para la pasiva), un brillo por tarjeta (verde bien, ámbar frena, rojo se apaga), el aire caliente en puntitos (por atrás con turbina, hacia la de arriba con ventiladores), el camino de los datos de ranura a CPU a ranura con tensor parallel (se prende al leer un prompt) y un microondas en una mesita, con su cable al mismo contacto de la pared. ≈ 110 llamadas de dibujo.
- **La escala** es el cuarto de «El cuarto» (`equipo: "enchufalo"` más `extra_de: "el-cuarto"`, que trae el UPS, los minisplits y sus hechos), con un HGX B200 en el piso (abierto, las 8 GPUs SXM sobre su placa y los NVSwitch) y un rack NVL72 junto al cuarto, a la misma escala (con sus bandejas y las tuberías del líquido). El panel «Visítala» tiene tres paradas: **el HGX en el cuarto**, **el radio de la falla** y **el rack de cientos de kW**. La escena (`site/escala.js`) llama a `construir` de `cuarto.js` (ahora exportado). ≈ 127 llamadas de dibujo.

**El motor, sin fórmulas propias:**

- `motor/paralelo.mjs` evalúa con `evaluar()` las dos calculadoras de la lección «Varias GPUs» de IA Privada (`varias-gpus-memoria` y `varias-gpus-comunicacion`, que el sync ya copiaba): memoria por GPU, conversaciones que caben, si n divide las cabezas, el paso de decode y el prefill con sus all-reduce por el enlace. Reproduce la lección: Qwen3 32B en una L40S, 10 conversaciones; en dos con TP, 29; Llama 3.3 70B en dos, 15; TP=2 por PCIe 4.0 x16 mueve 7.86 GB en 0.25 s y el prefill baja a 1.34 s.
- `motor/workstation.mjs`: réplicas o TP, el calor como tabla (no física), la luz (la torre con todo a fondo + el microondas, I = P ÷ (V × f_p), la regla del 80 % y `tiempoDisparo` de `motor/electrico.mjs` con la curva del QO115/QO120). `datosTaller()` en `tools/datos.mjs`.
- `motor/escala.mjs`: `hgx()` (los amperes a 220 V, lo que pide el breaker, los dos circuitos con la curva del QO220, las toneladas, los minisplits y la banda del calor de `motor/cuarto.mjs`), `falla()` (el reparto de 8 B200 con NVLink o PCIe y la copia que se cae) y `rack()` (el aire con lo que NVIDIA pide por kW). `datosEscala()` en `tools/datos.mjs`; el 405B se arma con su config.json (los hechos de la Jetson) y su KV por conversación se escala desde el 70B con la misma cuenta de la calculadora.
- Lo nuevo del build y de los datos: `hechos_de` (un simulador nombra hechos de otros equipos, simuladores o de `casos.json` sin copiarlos), `extra_de`, `textos_de` como lista, `tallerDe()`/`htmlTaller()` y `escalaDe()`/`htmlEscala()`; `site/taller.js` y `site/visita.js`, los paneles.

**Lo que da** (las pruebas lo revisan):

- **Réplicas contra TP=2** con las dos Max-Q y el despacho: el prompt se lee en 1.78 contra 1.02 s (de eso, 0.13 s de cable por PCIe 5.0 x16); caben 60 contra 69 conversaciones. El 70B no cabe en una RTX 5090 y en dos con TP sí.
- **El cable**: 0.13 s en Gen5 x16, 0.25 en Gen4 x16, 1.00 en Gen4 x4 y 2.00 en Gen3 x4 (lo del plan). Es un costo, no una falla.
- **TP=3 no arranca**: 64 cabezas, con el texto exacto del error de vLLM (rama principal); tres réplicas sí.
- **El calor**: turbinas pegadas, bien (Puget, cuatro RTX 3090 de 73 a 80 °C); ventiladores pegados, frena cada una que tiene otra abajo (Puget, cuatro RTX 2080, tres frenaron) y pierde el 30 % que midió Puget en el cálculo: con TP frena toda la copia (2.81 s contra 2.00), con réplicas solo la de arriba (5.36 contra 3.75 s); escribir no cambia. La Server Edition en la torre se apaga (necesita 43 pies cúbicos por minuto de un chasis de servidor).
- **La luz**: una tarjeta se enchufa; dos Max-Q (1,110 W, el presupuesto de la torre) también; dos RTX 5090 (1,660 W) dan 13.8 A, el 92 % de 15 A: no se bota, pero pasa de 12 A y hay que llamar al electricista (en un circuito de 20 A, en regla). Con dos Max-Q y el microondas (1,400 W de su placa), 20.8 A, el 139 %: se bota entre 33 s y 2.6 min. Con una sola Max-Q y el microondas (122 %) la curva no promete botarse, y el simulador lo dice.
- **El HGX en el cuarto**: 14.3 kW → 68 A a 220 V, 86 A con la regla del 80 %; repartido en los dos circuitos de 20 A, 34 A cada uno (171 %): se botan entre 15 y 70 s. 4.1 t de calor contra 8,440 W de los dos minisplits: harían falta 4 (5 con N+1); el cuarto pasa de 27 °C en ≈ 14 s con los minisplits y en ≈ 6 s sin aire.
- **El radio de la falla**: con el 70B, TP=8 pierde todo si falla una GPU; ocho réplicas, 1/8 (308 de 352 conversaciones siguen). El 405B en FP8 (410 GB) no baja de TP=4: si falla una, la mitad. El cable de TP=8 por NVLink es 0.03 s contra 0.44 s por PCIe 5.0 x16.
- **El rack**: GB200 NVL72 120 kW (NVIDIA), GB300 135 kW y Vera Rubin 227 kW (Lenovo). Con lo que NVIDIA pide por kW (157 pies cúbicos por minuto), el GB200 necesitaría 8.9 m³/s: cambiar todo el aire del cuarto cada 2.5 s, o 29 minisplits.

**Datos nuevos**, revisados en la web el 2026-12-03 (los `hechos` de los dos JSON; un subagente hizo la verificación en paralelo):

- **Puget Systems**: #1239 (2018, cuatro RTX 2080 de ventiladores, «three of the four cards… throttling down dramatically»), #1258 (−30 % en Octane; con turbinas, nada), #1935 (2020, cuatro RTX 3090 de turbina, 73–80 °C; el límite fue la energía, ≈ 1,717 W en una fuente de 1,600). **Corrección al plan**: el «74 contra 66 °C» era el promedio de Tom's Hardware de esa prueba de turbinas, no la de ventiladores. Puget no dice con esas palabras que la de arriba respire el escape de la de abajo: es razonamiento propio y la página lo dice.
- **Las tarjetas**: la Max-Q («Scale up to four»; NVIDIA dice «Active», «turbina» lo dice Puget; NVIDIA no publica sus TFLOPS densos: se estiman con la Workstation Edition por la razón de sus FP4 TOPS, 3,511 ÷ 4,000); la RTX 5090 (575 W, «Required System Power 1000», sin NVLink, Double Flow Through); la Server Edition y la L40S, pasivas.
- **El microondas**: el diagrama del IO16MDI (servicio técnico de Mabe): 1,400 W de entrada y 1,100 de cocinado a 127 V. No se encontró una cifra general de un organismo.
- **El error de vLLM** (`vllm/config/model.py`) y el config.json de Qwen3-32B (64 cabezas, 8 juegos de K y V).
- **Las tarjetas madre**: la WRX90E (todas sus ranuras del CPU) contra la ASUS TUF B650-PLUS (su segundo slot largo es PCIe 4.0 x4 por el chipset).
- **El DGX B200**: 14.3 kW, seis fuentes de 3.3 kW en 5+1, 10U, 142.4 kg, 1,550 pies cúbicos por minuto; 1,440 GB (180 por GPU, no 192); NVLink de quinta generación, 1.8 TB/s por GPU sumando los dos sentidos.
- **NVL72**: GB200 ≈ 120 kW (guía del DGX GB200; los ocho estantes de 33 kW son N+N, no lo que jala); GB300, NVIDIA no la publica, Lenovo LP2357 135 kW TDP (155 de pico); Vera Rubin (antes NVL144, contaba los dos chips de cada GPU), NVIDIA no la publica, Lenovo LP2527 hasta 227 kW en MaxP y 187 en MaxQ, ≈ 96 % al líquido. Las páginas de NVIDIA de Vera Rubin se contradicen en el ancho de NVLink (260 contra 216 TB/s): no se usa.
- **El aire**: la guía del DGX SuperPOD (H100) pide 157 pies cúbicos por minuto (4.445 m³/min) por kW; Schneider pone el límite del aire en ≈ 20 kW por rack.
- **El radio de la falla**: NCCL (todas las GPUs del comunicador abortan juntas), una bitácora real de vLLM 0.19.1 con TP=2 («Worker proc VllmWorker-1 died unexpectedly») y el Xid 79 («Restart bare metal»). Meta (Llama 3): 419 interrupciones inesperadas en 54 días con hasta 16 mil H100, 58.7 % por las GPUs (entrenando).

**Lo que es aproximado, y la página lo dice** («Lo que es aproximado» de cada simulador): los TFLOPS de la Max-Q; el calor como tabla de pruebas de otras tarjetas (no hay una de dos 5090 pegadas); el 30 % aplicado solo al cálculo; cuánto tarda la pasiva en apagarse; la luz con todo a fondo; el medio de la banda del breaker; la calculadora de la lección (α = 10 µs, sin solaparse); dónde quedan el HGX y el NVL72 y el orden de sus bandejas; las potencias del GB300 y de Vera Rubin, de Lenovo.

**Retos:** la workstation, 7 metas («Réplicas contra tensor parallel», «De se enchufa a llama al electricista», «Alguien prende el microondas», «Tensor parallel de 3», «La ranura x4», «Una pasiva en una torre», «Pegadas»), la apuesta (¿dos 5090 en la pared se botan? No, pero hay que llamar al electricista) y la pregunta del amigo con cuatro 5090; la escala, 7 metas («Enchúfalo», «Sin aire», «Una tumba a las ocho», «Una de ocho», «El radio más chico del 405B», «Sin NVLink», «Las tres NVL72»), la apuesta (¿aguantan los dos circuitos?) y la pregunta de la startup SaaS que quiere un HGX.

**Pruebas:** 23 nuevas en `prueba.mjs` (280 en total) y `--solo workstation` / `--solo escala` en `check.mjs` (las dos páginas a 375, 1024 oscuro, 1440 y sin WebGL, cada meta de punta a punta, y sin JavaScript sin marcadores sueltos).

**Costo medido** (`get_usage`, una sesión de Claude Code con Opus; lecturas de la cuenta entera): límite de 5 horas **22 → 35 %** y semanal de todos los modelos **15 → 17 %**, de la primera lectura a la publicación. La verificación de datos la hizo un subagente en paralelo.

**Publicada el 2026-12-03** (main 3734ac3, BUILD `6034ba205656` verificado en vivo en `/sw.js`). En armaservidor.trueml.app la galería enlaza los dos en los lugares 6 y 12; la workstation corre con TP por la ranura x4 (1.89 s, 1.00 s de cable) y la escala tumba una GPU con TP=8 y cambia de generación, sin errores, a 375 y en escritorio. `check.mjs` completo, 194 de 194.

**Lo que no se hizo:** nada de la fase. Ideas para después: «Ármala» de la workstation (la tercera tarjeta, el circuito dedicado) y una prueba publicada de dos RTX 5090 pegadas si aparece. Sigue la fase 8 (inglés y revisión final de hechos).

### Revisión final de hechos: lo que quedó (2026-12-03)

Publicada en main 8d122bc, BUILD `31d884b75801` verificado en vivo. `prueba.mjs` 280 de 280; `check.mjs` completo: todo bien salvo cuatro fallas de una sola prueba («El cuarto» buscaba «la BMC»; ahora el texto dice «el»), que se corrigió y pasó con `--solo cuarto`.

Fase 8A: la revisión final de toda la app, antes del inglés (8B). Nueve revisores en paralelo: cinco compararon cada hecho con lo que dice hoy su fuente (≈ 700 hechos, por archivo o tema) y cuatro leyeron todos los textos de `es.json` contra sus páginas ya construidas. Cada hecho corregido lleva `"revisado": "2026-12-03"` y una frase «Revisión final (2026-12-03)» en su nota; cada archivo con hechos dice en `revisado` cuándo se revisó.

**Hechos con el valor corregido**

| Hecho | Antes | Ahora | Fuente |
|---|---|---|---|
| `spark_n` (jetson) | 2 DGX Spark con un cable | 2 o 3 sin switch; 4 con un switch | Página de la DGX Spark: «cluster two or three systems with a single QSFP cable» |
| `rtx2060_laptop` (tu-compu) | 80–90 W | 80–90 W, y 115 W la de 2020 | Wikipedia, RTX 20 |
| `cpu_equipo` (tu-compu) | «sin GPU» | «sin capas en la GPU (-ngl 0)»: la tarjeta seguía instalada | InventiveHQ |
| `cpu_fan_error` (torre) y la pantalla | «CPU Fan Error!», pide F1 | «CPU FAN Error» (la FAQ no menciona F1) | ASUS FAQ 1006064 (2026-09-14) |
| `fuente_protege` (rack) | 3 protecciones | 5: OCP, OVP, cortocircuito, sobretemperatura, voltaje de entrada bajo (como ya decía enchufalo.json) | Hoja de datos de la PWS-2K04A-1R |
| `chasis_edad` (rack) | «un diseño de 2014» | «de la época de los Xeon E5 v3/v4»: Supermicro no da el año | Supermicro |
| `redfish` (rack) | desde 2014 | publicada en 2015 (la 1.0, agosto) | Wikipedia |
| `gpu_server_aire` (rack) | «(125 a 45 °C)» | «(y 125 con el aire a 45 °C)» | Product brief de la Server Edition |
| `nut_sin_senal` (el-cuarto) | «solo» uno en batería | uno en batería o, por omisión, con una alarma activa | upsmon (ALARMCRITICAL) |
| `slowdown` (el-cuarto y casos) | dos redacciones del mismo hecho | una sola: «divide el reloj de los núcleos entre 2 o más» | nvidia-smi |
| `exo_rapido`, `flowspec`, `ul489_135`, `gpu_server_apaga` | redacción | el mismo dato, mejor dicho (FlowSpec: 6.69 tokens/s es su línea base por pipeline) | sus fuentes |

**Notas corregidas** (el valor no cambia): `server_ambiente_max` (de 10 a 45 °C, no de 0), `slowdown` (los «Clock Event Reasons» son del driver 530, no del 525), `servidor_pico_w` en `esperados.json` (el resto del presupuesto son 244 W, no 594), `m4max_tg` (la versión nueva era con flash attention), `sysmem` (custhelp da 403; la cita queda de la fase 6), y los «simulador 6» que eran el rack (ahora el 7) en `pdu_8841`, `gpus_n` y `chasis_max`.

**URLs cambiadas** (redirigían o la cifra estaba en otra página): `spark_guia`, `kit_dp` y `agx_disco` (la tabla de la familia Orin), `rtx2060_pcie` (la página de comparar de NVIDIA), `rtx3060_bw` (Wikipedia; TechPowerUp pide prueba contra bots), `rtx4090_bw`, `fuente_opp` (tu-compu y torre), los cinco `gabinete_*`, `ab` (rack y enchufalo), `fuente_200` (la hoja de datos), `riel_fondo` (PB Tech da el rango), `disipador_orientacion` (Noctua) y la nota de `conector_eps_pcie` (la guía ATX 3.0 de Intel).

**Hechos nuevos** (para quitar números a mano): `circuito_a`, `disipador_tubos` y `ranura_w` (torre), `disipador_torre` (rack: Noctua da el de la torre para 5U), `kit_v` y `flowspec_n` (jetson), `llama70_cabezas` (workstation) y `renta_mx_gcp` (casos: Google Cloud no tiene GPUs en Querétaro).

**Sin revisar: la fuente no se pudo abrir.** Un revisor solo pudo buscar (WebFetch pedía un permiso que nadie podía dar). Los hechos llevan `sin_revisar` con esa frase; los revisó la fase que los agregó: `dgx_b200_tam`, `dgx_b200_aire`, `rubin_kw` (el 187 kW de MaxQ), `xid79` (la acción), `puget_apiladas`, `puget_porque`, `microondas_w`, `contexto_largo`, `renta_mx` y `thor_t5000_ttp`.

**`content/datos/gpus.json` y `equipos.json`** son de Sensei (el sync los copia) y no se editan aquí. Las especificaciones de las 11 GPUs que usa la app cuadran. Hay indicios sin fecha de que bajaron o subieron algunos precios (RTX 5090 US$7,350, Server Edition en CDW, L4, RTX 4090 usada, RunPod de la 4090 y la PRO 6000, los servidores de Exxact y Supermicro) y de que RunPod Secure Cloud cobra US$0.86 por la L40S (la nota de `renta_l40s_min` dice 1.09): quedan para una revisión de precios en Sensei, con las páginas abiertas.

**Textos: ≈ 375 ediciones** en `es.json`. Lo que era falso o exagerado y se corrigió:
- el disipador de la torre «medía más que un servidor de 4U» (mide 165 mm; 4U son 177.8, pero Noctua lo da para 5U);
- la swap de la Jetson «en el disco» (por omisión es ZRAM, en la misma RAM);
- «la red es lo que limita al juntar Jetsons» (el plan ya lo había corregido: las capas van en fila);
- «cada GPU necesita 16 carriles» (contradecía la ranura x4 de «Tu compu»);
- «24 carriles, cada una con 8», escrito a mano;
- «las dos fuentes trabajan siempre» (existe la redundancia en frío);
- la PDU de 208 V contada con los watts de 220–230 V;
- en Enchúfalo:
  - una sola fuente a 127 V «aguanta en oficina» (corta al 115 %);
  - la manguera que «revienta con mucha agua sin importar la presión»;
  - la tierra que manda la corriente «al piso» (es el camino de regreso que bota el breaker);
  - «un servicio de oficina trae los dos voltajes»;
- el mensaje de vLLM con el contexto lleno, que no era el texto de hoy;
- «NUT o apcupsd» con un Eaton (apcupsd es solo para APC);
- en «Hazle una pregunta»:
  - LiteLLM «viendo la fila» (ninguna de sus estrategias ve la fila);
  - el despacho «con 3 L40S» (eligió la Server Edition);
- en la clínica, el p95 «por la fila» (el piso es la lectura del expediente);
- en la caja:
  - el 32B «no cabe en ninguna de 24 GB» (cabe en la 4090 con 8,192 de contexto);
  - «un foco y medio»;
  - el despacho «de 18 personas» (son 200);
- en la SaaS, «por API, el mismo modelo» (era Qwen3 32B);
- el aire de un rack «con techo» (NVIDIA enfría racks de 40 kW con aire).

Además:
- unos 60 números a mano pasaron a marcadores o se quitaron;
- globos nuevos (pesos, VRAM, PCIe, INT4, NVLink, pasillo caliente, redundancia, vLLM, decode, prefill, throttling, NCCL, colocation, TDP…);
- siglas explicadas la primera vez (EEB, BIOS, OPP, IPMI, NVMe, RDMA, MLC, CMA, SAS/SATA, breaker);
- frases rotas por un marcador (el CMA, el conector DC, el «(1 Gb/s (…))»);
- el BMC en masculino en toda la app;
- el rack ya enlaza a «Enchúfalo» y no a la Jetson.

**Validaciones nuevas** (`tools/revisar.mjs`, las corre el build y falla si algo no pasa):
- cada hecho trae una fuente https, o dice en su `dato` o su `nota` que es un estimado, un supuesto o una cuenta;
- ningún id se repite en un archivo;
- cada archivo con hechos tiene `revisado`;
- el mismo hecho (mismo id y misma fuente) no dice dos valores en dos archivos;
- **ningún número escrito a mano** en `es.json`: una cantidad con unidad fuera de un `{marcador}` falla el build. Las etiquetas permitidas (127 y 220 V, los rieles de 12/5/3.3 V, la «regla del 80 %», los nombres como «RTX 3060 12 GB») están en `ETIQUETAS`, cada una con su porqué. La respuesta inventada del modelo en la pantalla y los nombres de los breakers están exentos.

**Código que cambió:**
- `tools/build.mjs`:
  - corre `tools/revisar.mjs`;
  - `pico_a_la_vez_c` (la clínica comparaba con la cifra de la L40S);
  - la tabla de memoria de la financiera sin las columnas de hora pico (salían en cero);
  - el tiempo de disparo de Enchúfalo con su unidad («53 s a 12 min»);
  - los umbrales de «Hazle una pregunta» desde su JSON (`espera_s`, `conv_reparto`, `lenta_min`);
  - en la escala, «12.5 %» y «39.8 GB» con decimal, y «CFM» y «nunca» desde `es.json`, para el inglés.
- `tools/check.mjs`: la pantalla del ventilador sin distinguir mayúsculas.
- `tools/prueba.mjs`: la descripción de la fuente sola a 127 V.

**Pendiente, anotado y sin hacer:**
- En el despacho y en los casos, el bloque «Cuánta energía pide» y «Todas las piezas» son los del rack del simulador 7 (Max-Q, 1,194 W, la PDU AP8841). En los casos, el aviso del integrador ya lo dice; en el despacho no. Lo correcto es un bloque de energía por opción.
- En la tabla de piezas que heredan los casos, las filas de la PDU B, la fuente 2 y la GPU 2 muestran textos cruzados.
- Si la PDU AP8858NA3 (208 V) acepta 220 V: falta verlo en su hoja de datos. El texto ya no dice «208 V».
- `site/armado.js`: `%w_pico` no se llena cuando corta una fuente sola. El texto ya no lo usa.
- Notas internas y comentarios del motor con la numeración vieja de los simuladores.
- `gpus.json` en Sensei: la revisión de precios de arriba.

### El inglés: lo que quedó (2026-12-04)

Fase 8B, la última de la escalera. Toda la app está en inglés en `/en/…` (18 páginas más). Las rutas en español no cambiaron. El detalle está en el README de la app, sección «El inglés: lo que quedó». Aquí, lo que importa para el plan:

- **Español e inglés desde los datos** (§5), como se decidió en la fase 1:
  - `content/textos/en.json` tiene las mismas llaves que `es.json`;
  - `en-datos.json` trae el inglés de lo que vive en los datos: hechos que se ven, glosario, cajas del flujo y filas de la tanda;
  - el motor sigue leyendo los datos en español, y los números son los mismos.
- **«120 V y 15 A en EE. UU. es el mismo problema.»** La historia sigue en México: 127/220 V, la NOM, Square D QO. «Plug It In» y «Wire It Up» suman seis hechos de EE. UU. con fuente: 120 V, NEMA 5-15R y 5-20R, 208 V de oficina, 240 V de casa y NEC 210.20(A), que es la regla del 80 %.
- **La marca (§6, punto 5):** el inglés es educativo, sin precios ni compras. El producto es «Build Your Server» y TrueML, el sello. Antes de vender en inglés, abogado de marcas.
- **El glosario:** las definiciones de IA Privada siguen en español. El globo da el término y una definición corta en inglés, y enlaza a la completa en español.
- **Validaciones nuevas:** si el inglés no cuadra con el español, el build falla. Revisa llaves, marcadores, glosario, enlaces, números a mano con sus etiquetas de EE. UU., hechos y restos de español en cada página `/en/`. `check.mjs --solo ingles` revisa las páginas en Chrome.
- **Costo y proceso:** diez traductores en paralelo, uno por simulador. El costo está en la nota de la sesión (`fase-8b-ingles.md`).
- **Pendiente:**
  - los porcentajes que el JavaScript del cliente escribe en vivo llevan espacio («58 %»);
  - el `manifest.webmanifest` es uno solo, en español;
  - si IA Privada tiene inglés algún día, el glosario puede enlazar a él.

### La fila de racks: lo que quedó (2026-12-04)

Simulador 13, pedido por el usuario el 2026-12-04 («metele otro tipo de servidor… gabinetes grandes y de a varios… todas las partes como los demás»). En `/simuladores/fila-de-racks/`, después de «La escala» en la galería y enlazado desde ella.

**Qué es:** un pod de **8 DGX B200 (64 GPUs)** en una fila de cinco gabinetes, como la arquitectura de referencia del DGX SuperPOD B200: 2 DGX por gabinete en cuatro gabinetes de cómputo y uno de red al centro con la red completa de una SU (8 hojas, una por riel, y 4 spines QM9700) y los dos switches de entrada; un switch de administración arriba de cada gabinete; piso falso con losetas perforadas, contención del pasillo caliente, dos busways con cajas de derivación, PDU trifásicas A y B (Raritan PX3 de 34.5 kW a 415 V), la charola amarilla de la fibra y cada manojo de cables. Para comparar, un gabinete con las mismas 64 GPUs con líquido (8 servidores Supermicro de 4U, su CDU de 250 kW y los colectores).

**Las tres partes, como los demás:**
- **Recorrerla:** 15 piezas y 8 manojos de cables con su ficha, despiece, siete vistas (la fila, pasillo frío, pasillo caliente, el gabinete de red, desde arriba, un DGX, con líquido). La fibra de cada riel va en su color. ≈ 49 llamadas de dibujo y ≈ 129 mil triángulos (cada manojo es un solo objeto).
- **Ármala:** 20 pasos en el orden real (gabinetes, contención, busways, PDU, corriente, hojas, spines, administración, entrada, los 8 DGX, cordones A y B, charola, fibra, cobre, BMC, entrada). Fallas: sin contención, sin busway B, las PDU del simulador 7 (5 kW: al 286 %, se botan), todas las fuentes a la A, una fibra en el riel de al lado, un servidor con la mitad de sus fibras (NCCL a la mitad) y sin la red del BMC. Se enciende de afuera hacia adentro: breakers, PDU, BMC, arranque, la red que se descubre, la revisión del cableado, NCCL, la carga completa, el calor y la prueba de tumbar el busway A (sigue, con las GPUs topadas al 80 %: la tabla de NVIDIA de cordones perdidos).
- **Hazla trabajar** (`site/pod.js`): tres paradas. *Servir*: el motor de turnos de siempre (`motor/servidor.mjs`) con 64 réplicas de Llama 3.3 70B, una por GPU (los coeficientes de la herramienta de sizing con la B200), los casos una pregunta (cámara lenta regulable), normal (25,000 personas, 672 a la vez) y saturado (60,000, 1,612 contra 1,344 que caben: fila); las fallas tumban 8 (un servidor), 16 (un gabinete, o una PDU con todo en la A) o nada (una hoja, un spine, una PDU con A y B). *Entrenar*: 6·N·D a un MFU supuesto (43 % de Meta con H100) contra el all-reduce de nccl-tests por los rieles: 27.3 s de cálculo y 0.62 s de juntar 141 GB a 400 GB/s; un servidor a medias, 1.23 s; una hoja o un servidor detienen todo; una interrupción cada 33 días a la tasa de Meta. *La luz y el calor*: 28.6 kW por gabinete, cada PDU al 41 %; sin el busway A, GPUs al 80 %; 4 DGX por gabinete con aire (57.2 kW: la PDU B se bota si cae la A); con agua, un gabinete de 114.4 kW, la CDU al 45 %.

**Motor y datos:** `motor/fila.mjs` (dominio, entrenar, interrupciones, energía), `datosFila()` en `tools/datos.mjs`, `podDe/htmlPod` en `tools/build.mjs`, `encenderFila` en `site/armado.js`, escena `site/fila.js`. `content/equipos/fila.json` trae 153 hechos con fuente (revisados el 2026-12-04 por un subagente que leyó cada página: la guía del DGX B200, el RA del SuperPOD B200, la guía de centro de datos del DGX H100, las fichas del QM9700 y de los transceptores, el blog de PXN, nccl-tests, el paper de Llama 3, Kaplan, el código de vLLM, Raritan, Starline/Legrand, Supermicro, Vertiv y CoolIT) y toma 18 de «La escala», «Enchúfalo», «El cuarto» y el rack. `motor3d.js`: el plano lejano de la cámara sube a 16 m y expone `grupoCable` (para los manojos).

**Decisiones (el usuario no estaba):**
1. **2 DGX por gabinete, no 4.** El RA del B200 pone dos (más de 25 kW por gabinete); NVIDIA no recomendaba más de 4 DGX H100. Por eso el pod es de 8 DGX en 4 gabinetes, y «4 por gabinete» queda como la falla «Más apretado».
2. **La red completa de una SU** (8 hojas y 4 spines) aunque haya 8 servidores: el RA lo pide así.
3. **El gabinete de red al centro:** NVIDIA no lo dice en su texto (solo en una figura); el clúster líquido de Supermicro sí («networking in a centralized rack»). Se dice en «Lo que es aproximado».
4. **A y B con dos PDU**, aunque la guía de NVIDIA pide hasta tres caminos con N+1: se dice.
5. **Sin puertas en los gabinetes** («front and rear doors are not recommended»): no hay control de tapas.
6. **El líquido como comparación** (un gabinete aparte que se prende desde el panel), no como otra fila.
7. **`--max-num-seqs` = las que van a 20 tok/s** (como el despacho), para que saturado haga fila; el presupuesto de prefill es el de vLLM para GPUs de 160 GiB o más (16,384).
8. **El servidor con un busway caído** jala lo de un DGX menos 200 W por GPU topada: estimado y dicho.

**Publicado:** main c7b8983 (con el merge de la fase 8B, 543a5a4: «The Rack Row» en inglés). BUILD `59c91859f3b1` verificado en vivo en /sw.js; en vivo, la escena carga sin errores, el panel sirve las 64 réplicas, la galería la enlaza y `/en/simuladores/fila-de-racks/` responde. Pruebas: `prueba.mjs` 295 de 295; `check.mjs` completo 302 bien y una falla intermitente de la fila (corregida; `--solo fila` todo bien).

**Pendiente / ideas:** que el motor de servir vaya más lento en las réplicas topadas por una PDU caída (hoy solo lo dice el texto); un SU completo de 32 (16 gabinetes); la prueba de NCCL con valores medidos si se publican para B200.

### El DGX por dentro: lo que quedó (2026-12-05)

Simulador 13, pedido por el usuario el 2026-12-05 («ármalo por dentro como los demás… pieza por pieza super detallado»; luego «Dale full que quede super detallado»). En `/simuladores/dgx-por-dentro/` («The DGX Inside» en `/en/`), entre «La escala» y «La fila de racks» en la galería; la fila pasó a ser el 14. Enlazado desde «La escala», «La fila de racks» y «El servidor de rack».

**Qué es:** el NVIDIA DGX B200 de 10U en su rack (repisa fija, PDU A y B, switch de administración y charola), abierto: la bandeja de GPUs (la HGX B200 con 8 B200 SXM6 en dos filas, sus disipadores y los 2 NVSwitch en medio), la bandeja de la tarjeta madre (2 Xeon Platinum 8570, 32 DIMMs en 8 canales por CPU, los deflectores, los 2 switches PCIe PEX89072, los 2 módulos de red con 4 ConnectX-7 cada uno y sus 4 DensiLink a la placa de los OSFP, el TPM, la pila, las 2 BlueField-3 con su corriente y sus IPEX, la tarjeta de 100 GbE, el riser de las M.2, el BMC y los puertos), el midplane, los 8 U.2, la consola, los 20 módulos de ventilador (dos ventiladores en fila), el bisel y las 6 fuentes PSU0–5 con sus cordones C19 (tres a cada PDU). Las pistas NVLink (9 enlaces de cada GPU a cada NVSwitch), PCIe (de cada CPU a sus cuatro GPUs) y de cada GPU a su ConnectX-7 se dibujan sobre las placas.

**Las partes:**
- **Recorrerlo:** 34 piezas, 12 cables y pistas, 7 vistas, despiece, tapas y «Las bandejas» (salen por atrás: la tarjeta madre va debajo de las GPUs). ≈ 210 llamadas de dibujo.
- **Ármalo:** 33 pasos en el orden del manual de servicio, con las bandejas armadas en una mesa detrás del rack. Fallas con fuente: 4 o 2 fuentes (la tabla «System Effects of Disconnecting AC Power Cables»), un DIMM flojo o de otro número de parte (la regla del canal), una GPU sin asentar (Xid 79 ya trabajando), un módulo de ventilador fuera y sin el cable del BMC. Encendido: espera (luz a 1 Hz), BMC o botón, POST (4 Hz, los GB que cuenta), DGX OS, `nvsm show health`, `nvidia-smi -L` y `topo -m` (NV18), la carga y la prueba de quitar la PDU A (con 3 fuentes, 800 W por GPU; con 4 puestas, se apaga).
- **Hazlo trabajar («Mueve los datos», parte B, 2026-12-05):** cuatro viajes por los caminos de adentro, sin repetir «La escala» (radio de la falla, TP contra réplicas) ni «La fila de racks» (servir, entrenar por los rieles, la luz): **cargar el modelo** (Llama 3.1 70B en BF16 o 405B en FP8) a las 8 GPUs desde los U.2 (RAID 0), la red (por las BlueField-3) o la RAM (page cache), con o sin GDS; **juntar entre las GPUs** (el all-reduce de TP al leer el prompt de la herramienta de sizing) por NVLink o por PCIe y los CPUs; **hablar con otro DGX** (mandarle los pesos), cada GPU por su ConnectX-7 (PXB) o solo con las 4 tarjetas del CPU 1 (SYS); **guardar un checkpoint** (los pesos o con Adam) a los U.2 o a la red. Cada viaje dice su tramo más angosto y lo que tarda; la escena lo ilumina a rayos X (lo más angosto en ámbar, lo caído en rojo) con puntos que corren en el sentido del viaje. Fallas: un U.2 muerto, una BlueField-3 caída, la GPU 3 fuera del bus. 8 metas, la apuesta (¿de dónde carga más rápido?) y la pregunta (un almacenamiento el doble de rápido mueve el cuello de botella a las BlueField-3). Es el modo con el que abre la página.

**Decisiones (el usuario no estaba):**
1. **Lo que no es del cliente también se arma** (la bandeja de GPUs, las GPUs, los CPUs, los módulos de red), para verlo; cada paso dice que lo hace la fábrica o soporte de NVIDIA.
2. **Las bandejas salen por atrás.** La de la tarjeta madre, según el manual; la de GPUs no tiene procedimiento público (se dice).
3. **La GPU sin asentar arranca y se cae trabajando:** es una de las causas posibles del Xid 79 (falla del enlace PCIe), no la única; se dice.
4. **NV18** sale de una salida real de un DGX B200 en un reporte de Open MPI, no de la guía de NVIDIA (que no trae una).
5. **Lo demás del presupuesto de energía** (NVSwitch, RAM, red, discos y ventiladores) es la cuenta del máximo del sistema menos las GPUs a su tope y los CPUs a su TDP.

**Decisiones de la parte B (el usuario no estaba):**
6. **El tiempo es el del tramo más angosto, el mejor caso** (bytes ÷ GB/s): sin latencia, sin lo que pierde el software, sin que dos tramos se estorben. Se dice en «Lo que es aproximado».
7. **GDS no cambia el tiempo en estas cuentas:** el disco o la red siguen siendo lo más angosto; lo que cambia es lo que hace la RAM (escribir y volver a leer todo) y el camino que se ilumina. Es la lección («GDS no hace más rápido un disco lento») y lo dice NVIDIA: alivia cuellos y le quita carga al CPU.
8. **El UPI no tiene número:** Intel publica 20 GT/s por enlace pero no los GB/s, y no se encontró una fuente; el tramo se dibuja y se «cruza» sin cifra. Al juntar por PCIe, lo más angosto es el PCIe de cada GPU (63.02 GB/s por sentido, la tabla de PCI-SIG en el folleto de KIOXIA).
9. **«Hablar» por el otro CPU** se modela como un trabajo que solo ve las 4 tarjetas del CPU 1: las GPUs 0–3 cruzan el UPI (SYS, sin GPUDirect RDMA confiable según NVIDIA) y cada tarjeta lleva a dos GPUs (25 GB/s): tarda el doble. Con una tarjeta del otro CPU para cada GPU (1:1) no habría cifra con fuente que mostrara la diferencia.
10. **La red de almacenamiento da 40 GB/s** (lo que pide NVIDIA a cada DGX B200) y **un puerto de 400 Gb/s de cada BlueField-3 va al almacenamiento** (supuesto, el RA no dice cuál): con una caída quedan 50 GB/s, que aún le ganan a los 40; el tiempo no cambia. La pregunta de los retos muestra que con un almacenamiento del doble el cuello pasa a las tarjetas.
11. **Los U.2:** KIOXIA CM6-R de 3.84 TB (el KCM6DRUL3T84 del manual), 6,900 MB/s al leer y 4,200 al escribir; la página de KIOXIA ya no está y se cita la copia del Internet Archive. Los 8 juntos, 8 veces (RAID 0: «hasta n veces»).
12. **La RAM:** 16 canales de DDR5-5600 (PC5-44800), la velocidad de Intel con un módulo por canal; el DGX lleva dos por canal y puede ir más lento, pero aun así el PCIe de las 8 GPUs (504 GB/s) es lo más angosto.
13. **Los caminos dibujados** (del U.2 y de las BlueField-3 a los CPUs, el UPI) son aproximados; los que siguen pistas ya dibujadas (PCIe, NVLink, DensiLink, la fibra) usan sus mismas curvas.

**Datos:** 115 hechos nuevos en `content/equipos/dgx.json` (revisados el 2026-12-05 por tres subagentes que leyeron cada página) y 36 tomados con `hechos_de` de «La escala» y de la fila. Código: `site/dgx.js`, `encenderDgx` en `site/armado.js`, `numDgx` en `tools/build.mjs`, pruebas en `prueba.mjs` y `check.mjs --solo dgx`. Parte B: 12 hechos más (revisados el 2026-12-05 leyendo cada página: KIOXIA CM6-R, la tabla de PCI-SIG, DDR5, RAID 0, la guía de GDS, la de GPUDirect RDMA, las variables de NCCL, la arquitectura de referencia del SuperPOD B200, Megatron-LM, ZeRO y el manual del U.2) y los modelos de la Jetson con `hechos_de`; código: `motor/caminos.mjs`, `datosCaminos()`, `caminosDe()`/`htmlCaminos()`, `site/caminos.js`, `caminos()` en `site/dgx.js`; pruebas: 13 en `prueba.mjs` y CAMINOS en `check.mjs --solo dgx`.

**Publicado:** parte A en main 80959c9 (BUILD `ad6451327a88`) y parte B en main adcb488 (BUILD `653d42d917c3`), los dos verificados en vivo en /sw.js; en vivo, la página en español y en `/en/` cargan la escena sin errores y abren en «Hazlo trabajar». Pruebas: `prueba.mjs` 319 de 319; `check.mjs` completo 324 bien y una falla de tiempo de la escena en «Ármalo» (WebGL por software), corregida subiendo la espera a 20 s; `--solo dgx` todo bien.

### Visión en tiempo real: lo que quedó (2026-12-08)

El simulador 15 (`/simuladores/vision/`) salió de la calculadora: es la fase 4 de `docs/plan-calculadora-servidor.md`, y lo que hay, las decisiones y la parte B están allá («Fase 4: lo que quedó»). Código: `motor/camaras.mjs`, `site/vision.js` (la escena), `site/camaras.js` (el panel), `datosVisionSim()` en `tools/datos.mjs`, `visionDe()`/`htmlVision()` en `tools/build.mjs`; pruebas en `prueba.mjs` y `check.mjs --solo vision`.

### «Ármalo a mano»: lo que quedó (2026-12-10)

Los seis simuladores de la sección «Ármalo a mano» (la torre, el rack, la Jetson, Enchúfalo, Visión y Tu compu) ya son una guía para armarlos de verdad: «Antes de empezar» (herramientas, cuidados, tiempo, manuales), un manual citado en cada paso, quién hace cada paso, la lista de piezas sin precios y una hoja para imprimir, en español y en inglés. Las 9 fases, las decisiones y lo que queda por verificar están en `docs/plan-armalo-a-mano.md`; el código, en `tools/mano.mjs`, y la lista, en `content/compras/piezas.json`. La fase 9 (revisión final) volvió a abrir las fuentes de los seis equipos: lo corregido, lo estimado y lo pendiente, en «Fase 9: lo que quedó».

## 8. Ronda de Diseño: diagrama vivo, no isométrico

El pizarrón de una entrevista es plano y la isometría no agrega nada a cajas y flechas. Además, los diagramas anchos ya se salen a 375 px **[repo, pendiente anotado]**. Lo que se comparte con el simulador es el **motor de colas y el diagrama vivo** sobre `diagram.js`, no el 3D.

Lo que la haría útil para entrevistas:

- **Las preguntas de seguimiento que C01 ya tiene** («El tráfico crece 10×», «El p99 pasó de 80 a 400 ms»). Primero te comprometes con una respuesta, luego ves qué se rompe, y al final aparecen la respuesta junior contra la senior y la frase en inglés.
- **Simulacro de incidente:** una causa escondida entre los modos de falla del caso. Solo ves las métricas por tramo y la buscas contra reloj. Da la experiencia de guardia que sin trabajo en producción no se tiene.
- **El cuello de botella tiene que moverse.** Hace falta la capacidad por tramo, sacada de los bloques `calc` del caso: la CPU del gateway, el tensor de 602 KB en la red, el batch en la GPU.
- **Fenómenos dinámicos que el texto explica mal:** la espera del batching contra el p99, el retraso del autoscaler y el arranque en frío, los reintentos que amplifican la carga, el canary con rollback.

**Cuándo (decidido el 2026-12-02):** al terminar el simulador, después de la fase 8. El prototipo es el C01, calibrado con las mediciones del tronco C01 del Dojo. Si funciona, un plan aparte para los 15 casos, y el motor se mueve a `apps/trueml/` para que las dos apps lo compartan.

## 9. Riesgos

- **La legibilidad a 375 px**: un rack con UPS, PDU, switch y NAS no cabe en 375 × 260. Cámara por simulador y una sola capa a la vez.
- **Modelos que enseñan algo falso**: los nuevos (calor, breaker, UPS, carga de pesos) se dicen como simplificación, con banda, y se calibran contra datos publicados.
- **Datos que envejecen**: precios y generaciones de GPU cambian cada pocos meses. Todo dato lleva fecha y se nombra la generación.
- **Que se vuelva un juguete**: cada simulador termina en una cuenta y en una conclusión que sirve para decidir hardware.
- **Seguridad**: cada simulador eléctrico avisa que la instalación la hace un electricista certificado.
- **Experiencia cero en 3D interactivo**: por eso el 3D llega en la fase 2 y con criterios para pararlo.

## 10. Qué se reutiliza

- Las calculadoras de IA Privada (como specs, evaluadas por el motor), `gpus.json`, `equipos.json` y las fichas de los 6 casos.
- `vllm_dojo.py`, la simulación de `requisitos-hardware.md` y los `romper.py` del Dojo.
- `diagram.js` de la Ronda para el flujo vivo.
- El diseño de la Dojo (`apps/trueml/`: tokens, logo, barra, botones).
- El glosario compartido: cada término enlaza el de IA Privada o Sensei, sin repetir definiciones.
- El build, el `check.mjs` y el `browser-check.mjs --shot`.

## 11. Decisiones

### Tomadas por el usuario (2026-12-02)

- Se aplica completa la crítica de Fable 5.2.
- **Nombre:** «Arma tu servidor».
- **Dónde vive:** el usuario quiere cobrar como How Its Wired y dejó la elección a lo que más convenga. Se eligió una app aparte (sección 1).
- **Inglés:** sí, al final (fase 8). Los textos van separados en datos desde la fase 1.
- **La Ronda:** al terminar el simulador.

### Abiertas

1. ~~**Subdominio**~~ **Decidido (2026-12-02): armaservidor.trueml.app.**
2. **Precio y qué es gratis:** US$5 como How Its Wired, un precio en pesos para México, o los dos. No bloquea hasta la fase 5.
3. **Procesador de pago:** Stripe México o un merchant of record (sección 6). No bloquea hasta la fase 5.
4. **Curso de la universidad:** ¿se usa en el curso, los alumnos entran con códigos gratis y pueden ser los probadores de la fase 2?
5. **Alcance:** la escalera completa o parar en el primer corte (fase 4, más el cobro de la fase 5).
6. **Tu RTX 2060:** ¿es la de laptop o la de escritorio, cuánta VRAM tiene, y harás la sesión de medición en la fase 6? Sirve también para las estaciones 3, 7 y 8 del Dojo que siguen pendientes.

# Plan: «Ármalo a mano», de simulador a guía para armarlo de verdad

Versión 1, del 2026-12-10. **Completado el 2026-12-10** (fases 1 a 9; la 9 es la revisión final). Vive en `apps/arma-tu-servidor` (armaservidor.trueml.app), en español y en inglés. Va de la mano con `docs/plan-afiliados.md`: este plan deja hecha la lista de piezas y el lugar de los links; aquel pone los links cuando existan las altas.

Lo pidió el usuario el 2026-12-10: que quien entre a la sección **«Ármalo a mano»** de la portada sepa que esos equipos **se arman a mano de verdad**, y que quien vaya en serio tenga lo que le falta para hacerlo: qué herramientas, cuánto tarda, qué comprar, qué pasos no le tocan a él y una hoja para tener junto a la mesa.

Marcas en este documento: **[código]** visto en el repo el 2026-12-10 · **[por verificar]** hay que confirmarlo con su fuente en la fase que lo usa; no se escribe en la página sin ella.

## 1. Qué hay hoy

La sección «Ármalo a mano» (`content/galeria.json`, `grupo: "mano"`) tiene seis simuladores **[código]**:

| Simulador | `id` → equipo | Pasos de armado hoy | Piezas en su `equipos/<equipo>.json` | Última revisión de hechos |
|---|---|---|---|---|
| 01 Tu primera IA en una Jetson | `jetson` → `jetson` | 10 | 13 | 2026-12-03 |
| 02 Tu compu | `tu-compu` → `tu-compu` | **ninguno** (`sin_armado: true`) | 10 | 2026-12-03 |
| 05 La torre de dos GPUs | `la-torre` → `torre` | 25 | 14 | 2026-12-02, contra el manual de ASUS (E22564) |
| 07 El servidor de rack | `servidor-de-rack` → `rack` | 32 | 24 | 2026-12-03 |
| 08 Enchúfalo | `enchufalo` → `enchufalo` | 16 | 15 | 2026-12-03 |
| 15 Visión en tiempo real | `vision` → `vision` | 11 | 11 | 2026-12-08 |

Lo que ya sirve y se reutiliza:

- **Los pasos**: `armado.pasos` en cada equipo (cada paso con sus `hechos`), los textos en `simuladores.<id>.armado.pasos` (`titulo`, `que`, a veces `ojo`), la lógica en `site/armado.js` y el HTML en `tools/build.mjs` (el bloque de `eq.armado`).
- **Las piezas con nombre real**: cada pieza trae `real` (el modelo, como marcador de un hecho con fuente) y `busca` (lo que abre «Ver fotos»). Es la base de la lista de piezas: no hay que inventarla.
- **Los hechos con fuente**: `hechos` (`id`, `valor`, `fuente`, `nota`) y los marcadores `{id}` en los textos. Lo eléctrico de Enchúfalo ya cita la NOM-001-SEDE-2012 en el DOF (`nom_125`, `nom_240_4d`, `nom_210_21`…).
- **La impresión**: `@media print` en `site/arma.css` y el botón «imprimir» de la memoria de cálculo y de la guía (`data-calc="imprimir"`).
- **Lo que ya se dice de otras personas**: el paso `al_rack` dice «entre dos personas (el chasis solo pesa {chasis_peso})» y la introducción de Enchúfalo dice «primero el electricista». Está en el texto corrido; no es un aviso que se vea ni un dato que la hoja pueda leer.

Lo que falta, en los seis:

1. Un **«Antes de empezar»**: herramientas, tiempo, dificultad y cuidados.
2. La **lista de piezas** para comprar (el lugar de los links).
3. **Avisos** en los pasos que hace otra persona (electricista, dos personas).
4. Una **hoja imprimible** con los pasos.
5. Una revisión paso por paso contra **el manual del fabricante** de cada pieza. La torre ya la tiene de una pieza (la tarjeta madre); las demás, no como tal.
6. Y **Tu compu no tiene armado**.

## 2. La meta

Al terminar, cada simulador de «Ármalo a mano» tiene, en este orden en su página:

1. **Antes de empezar** (arriba de «Ármala», abierto): cuánto tarda, qué tan difícil es, cuántas personas, las herramientas y los cuidados. Cada cosa explicada desde cero («una **pulsera antiestática** es…»).
2. **Ármala**: los pasos de hoy, y en los que no hace el dueño del equipo, un aviso que se ve: «Este paso lo hace un electricista» o «Este paso es de dos personas».
3. **Lo que necesitas para armarla**: la lista de piezas, con el modelo real o la especificación, para qué sirve y un lugar para «Búscala en Mercado Libre» que hoy queda vacío sin dejar hueco.
4. **La hoja para imprimir**: los tres bloques anteriores en papel, con casillas para palomear.

Y la portada lo dice: cada tarjeta de «Ármalo a mano» lleva el tiempo y la dificultad, y la línea de la sección explica que son equipos reales, con piezas que se compran.

No cambia lo que la app es: sigue siendo un simulador. La página dice, en «Antes de empezar», que **el manual de cada pieza manda** si difiere de la página, y enlaza cada manual.

## 3. Decisiones

Se propusieron aquí; las que solo podía tomar el dueño las contestó el 2026-12-10 (sección 9).

1. **Un bloque `mano` por equipo, datos y no prosa.** En `content/equipos/<equipo>.json`:
   - `mano.personas`, `mano.dificultad` (`baja`, `media`, `alta`) y `mano.tiempo` (un hecho con fuente, o la etiqueta **estimado**, como el «supuesto» de la calculadora, cuando ningún fabricante publica el tiempo).
   - `mano.herramientas`: lista de `{ id, hechos, pasos }` (en qué pasos se usa cada una).
   - `mano.cuidados`: lista de `{ id, hechos }` (descarga estática, equipo desconectado, no forzar el CPU, peso…).
   - En cada paso de `armado.pasos`, dos campos nuevos y opcionales: `quien` (`electricista`, `dos_personas`) y `manual` (`{ doc, pagina, hecho }`).
   - Los textos van en `simuladores.<id>.mano` y los rótulos comunes en `sitio.mano`, en `es.json` y `en.json`.
2. **La lista de piezas sale de las piezas que ya existen**, no de una lista paralela. `content/compras/piezas.json` (el archivo que ya define `plan-afiliados.md` §4) guarda una fila por pieza comprable: a qué `equipo`/`pieza`/opción se pega, `tipo` (`modelo` o `especificacion`), `cuantas`, `link` (vacío), `revisado` y `nota`. El nombre y el modelo se leen del equipo.
3. **La fila sale aunque no tenga link.** Esto cambia una línea de `plan-afiliados.md` §4 («sin link, la fila no sale»): aquí la lista es útil por sí sola. Lo que no sale sin link es **el botón**. Se corrige ese plan en la fase de la lista.
4. **Las reglas de afiliados se cumplen desde ahora y el build las valida**: ningún precio de Mercado Libre; ningún link en piezas de centro de datos (dicen «se cotiza con un integrador»); ningún link en `/en/`; lo eléctrico dice «lo instala un electricista»; la línea de la comisión solo aparece cuando hay al menos un link.
5. **La hoja es una página propia para imprimir**, `/simuladores/<id>/hoja/`, hecha en el build, sin JavaScript, con el botón «imprimir» y el `@media print` que ya existen. No un PDF: un PDF habría que regenerarlo y guardarlo en cada cambio, y la página ya se imprime o se guarda como PDF desde el navegador.
6. **Lo eléctrico no se enseña a instalar.** Los pasos del electricista dicen **qué pedirle** (dos circuitos dedicados, de cuántos amperes, con qué contacto) y citan el artículo de la NOM-001-SEDE; nunca cómo se conecta un breaker o un cable al tablero. La hoja imprime esos pasos como «para tu electricista», aparte de los tuyos.
7. **Sin diseño nuevo.** Todo se arma con las piezas de `site/arma.css` (`.seccion`, `.nota`, `.chip`, `.tabla`, `.btn`); si hace falta una clase, sigue los tokens `--tm-*`.
8. **El código nuevo vive en archivos propios**: un `tools/mano.mjs` que `build.mjs` importa, y un `site/hoja.js` solo si hace falta. En `build.mjs` entran pocas líneas. Es por la otra rama (sección 4).
9. **Cada fase deja su «Fase N: lo que quedó»** al final de este documento, como los otros planes.

## 4. La otra rama y el orden

Otra sesión trabaja en `claude/herramientas-piezas-aaa-c54582` mejorando los gráficos 3D. Cambia `site/motor3d.js`, `site/escena.js`, el three.js de `vendor/` y algo de `tools/build.mjs`. El 2026-12-10 esa rama todavía no tenía commits propios sobre `main`, pero su carpeta tenía cambios sin commit justo en esos archivos **[código]**.

Por eso:

- **Las fases 1 a 7 no tocan** `site/motor3d.js`, `site/escena.js`, `vendor/` ni las piezas 3D de ningún equipo. Pueden ir ya.
- **La fase 8 (el armado de Tu compu) va después** de que esa rama llegue a `main`: agrega pasos que mueven piezas y cables en la escena.
- Toda fase empieza con `git fetch` y su rama sale del `main` de ese momento; antes del merge se vuelve a traer `main`. Si las dos tocaron `tools/build.mjs`, el conflicto se resuelve a mano y se corren todas las pruebas otra vez.

## 5. Fases

Cada fase cabe en una ventana de 5 horas de una sesión de Claude Code y termina igual: `node tools/build.mjs`, `node tools/prueba.mjs` y `node tools/check.mjs` en verde, merge a `main`, push, y verificación en vivo en armaservidor.trueml.app (español y `/en/`) a 375 px, 1024 px en oscuro y 1440 px, y sin JavaScript.

| Fase | Qué entrega | Depende de |
|---|---|---|
| 1. «Antes de empezar» y los avisos: la torre y la Jetson | El mecanismo y los dos primeros simuladores | — |
| 2. «Antes de empezar» y los avisos: el rack, Enchúfalo y Visión; la portada | Los avisos de electricista y de dos personas; las tarjetas con tiempo y dificultad | 1 |
| 3. La lista de piezas | «Lo que necesitas para armarla» en los seis, sin links | 1 |
| 4. La hoja para imprimir | `/simuladores/<id>/hoja/` en los cinco que tienen armado | 2 y 3 |
| 5. Fieles al manual: la torre y la Jetson | Cada paso con su manual y su página | 1 |
| 6. Fieles al manual: el servidor de rack | Lo mismo, 32 pasos | 2 |
| 7. Fieles al manual: Enchúfalo y Visión | Lo mismo, con la NOM-001-SEDE | 2 |
| 8. Tu compu se arma | El armado que falta, con todo lo anterior | La rama de los gráficos 3D en `main`; 3 y 4 |
| 9. Revisión final | Hechos, inglés, reglas de afiliados, documentos | Todas |

Las fases 3, 5, 6 y 7 no dependen entre sí: pueden ir en cualquier orden después de la 2. La 8 puede ir en cuanto la rama de los gráficos esté en `main`, aunque falten la 5, la 6 o la 7.

### Fase 1. «Antes de empezar» y los avisos: la torre y la Jetson

**Entrega**

- El bloque `mano` y los campos `quien` y `manual` de la decisión 1, con sus validaciones en el build: toda herramienta y todo cuidado tiene texto en los dos idiomas; todo número sale de un hecho con fuente o lleva la etiqueta «estimado»; todo `pasos` de una herramienta existe en `armado.pasos`.
- La sección «Antes de empezar» en la página, arriba de «Ármala»: tiempo, dificultad, personas, herramientas (cada una con una línea de qué es y en qué pasos se usa) y cuidados. Y la frase fija: el manual de cada pieza manda.
- El aviso de paso (`quien`) en `site/armado.js` y en la lista de pasos sin JavaScript. En esta fase ningún paso de la torre ni de la Jetson lo usa; se prueba con un equipo de mentira en `prueba.mjs`.
- El contenido de **la torre** (25 pasos) y de **la Jetson** (10).

**Lo que hay que averiguar, con fuente**

- La torre: qué desarmador piden el gabinete, la tarjeta madre y el disipador; si el socket pide un torque y una herramienta propia (el manual de la tarjeta y la guía de instalación del CPU) **[por verificar]**; lo que dicen los manuales sobre la descarga estática y sobre desconectar la fuente antes de tocar.
- La Jetson: la guía de inicio de NVIDIA para el kit (herramientas para el NVMe y el disipador, si las pide) **[por verificar]**.
- El tiempo: si ningún fabricante lo publica, sale como «estimado» y la nota dice de dónde viene la estimación.

**Archivos**: `content/equipos/torre.json`, `content/equipos/jetson.json`, `content/textos/es.json`, `content/textos/en.json`, `tools/mano.mjs` (nuevo), `tools/build.mjs` (el enganche), `site/armado.js`, `site/arma.css`, `tools/prueba.mjs`, `tools/check.mjs` (un `--solo mano`).

**Listo cuando**: las tres pruebas pasan; en vivo, `/simuladores/la-torre/` y `/simuladores/jetson/` muestran «Antes de empezar» en español y en inglés, también sin JavaScript; los otros simuladores se ven igual que antes.

### Fase 2. «Antes de empezar» y los avisos: el rack, Enchúfalo y Visión; la portada

**Entrega**

- El contenido `mano` de **el servidor de rack**, **Enchúfalo** y **Visión**.
- Los avisos en sus pasos:

| Simulador | Pasos con aviso | Aviso |
|---|---|---|
| El servidor de rack | `al_rack` (subirlo a los rieles) | Dos personas. El chasis vacío pesa 27.22 kg (`chasis_peso`, ya con fuente); el peso ya armado se calcula de las piezas o se marca estimado |
| El servidor de rack | `entrada_a`, `entrada_b`, `corriente_a`, `corriente_b` | No llevan aviso de electricista (es enchufar una clavija), pero sí una línea: los circuitos y los contactos donde se enchufa la PDU los puso un electricista; enlaza a Enchúfalo |
| Enchúfalo | `breaker_a`, `circuito_a`, `contacto_a`, `breaker_b`, `circuito_b`, `contacto_b` (6 de 16) | Electricista. El paso dice qué pedirle, no cómo hacerlo |
| Visión | el circuito y el contacto del switch PoE o del servidor, si el paso supone uno nuevo | Electricista |
| Visión | `camaras` (se montan en alto) y `servidor` (el 4U al rack) | Trabajo en altura y dos personas; el servidor, además, «se cotiza con un integrador» |

- La portada: en cada tarjeta de «Ármalo a mano», el tiempo y la dificultad (los mismos datos de `mano`), y la línea de la sección ajustada para decir que son equipos reales que se compran por pieza.

**Lo que hay que averiguar, con fuente**

- Quién puede hacer una instalación eléctrica en México: lo que dice la NOM-001-SEDE-2012 sobre la persona calificada y cuándo se pide una unidad de verificación **[por verificar: artículo y texto en el DOF]**. Si la norma no dice «certificado», la página usa la palabra de la norma y la explica.
- El peso que una persona puede cargar sola: la norma mexicana de manejo manual de cargas (NOM-036-1-STPS-2018) **[por verificar: el límite y su tabla]** y lo que diga el manual del chasis o de los rieles sobre cuántas personas.
- El trabajo en altura de las cámaras: la guía de instalación de la cámara y la norma mexicana que aplique **[por verificar]**.

**Archivos**: `content/equipos/rack.json`, `enchufalo.json`, `vision.json`, los dos archivos de textos, `tools/build.mjs` (la tarjeta de la portada), `tools/prueba.mjs`, `tools/check.mjs`.

**Listo cuando**: las pruebas pasan, con una nueva: **todo paso de Enchúfalo que toca el tablero, el cable del circuito o un contacto nuevo lleva `quien: electricista`**, y ningún texto de esos pasos tiene verbos de instalación (lista corta de palabras vetadas en el build). En vivo, los avisos se ven en los tres simuladores y cinco de las seis tarjetas de la portada muestran tiempo y dificultad (Tu compu todavía no).

### Fase 3. La lista de piezas

**Entrega**

- `content/compras/piezas.json` con una fila por pieza comprable de los seis simuladores (Tu compu incluido: su lista no necesita el armado), sin links.
- La sección «Lo que necesitas para armarla», plegada, después de «Ármala» y antes de los retos: pieza, cuántas, para qué sirve en una línea, y el modelo real o la especificación. Hecha en el build; se lee sin JavaScript y sin conexión.
- Las piezas que dependen de lo elegido (la tarjeta de Tu compu, las opciones de Visión) muestran las opciones.
- Las piezas sin link de compra por regla: una línea que lo dice («se cotiza con un integrador», «lo instala un electricista»).
- `content/compras/pendientes.md`, generado por el build: lo que el dueño tendrá que buscar en Mercado Libre cuando tenga su alta (marca, modelo, capacidad).
- El lugar del link: si la fila tiene `link`, sale el botón «Búscala en Mercado Libre» con `rel="sponsored noopener"` y la línea de la comisión; si no, nada. En `/en/`, nunca.
- Las validaciones de la decisión 4, y `plan-afiliados.md` al día (la decisión 3 y lo que su fase 1 ya no tiene que hacer).

**Archivos**: `content/compras/piezas.json` (nuevo), `content/compras/pendientes.md` (generado), `tools/mano.mjs`, `tools/build.mjs`, los dos archivos de textos, `site/arma.css`, `tools/prueba.mjs`, `tools/check.mjs` (un `--solo compras`), `docs/plan-afiliados.md`.

**Listo cuando**: las pruebas pasan, con estas nuevas: una fila de mentira con link en una pieza de centro de datos hace fallar el build; `dist/en/` no contiene ningún link de compra; ninguna lista tiene un precio. En vivo, las seis listas se ven en español y en inglés, sin botones.

### Fase 4. La hoja para imprimir

**Entrega**

- `/simuladores/<id>/hoja/` (y `/en/…`) para la torre, el rack, la Jetson, Enchúfalo y Visión: el título, «Antes de empezar», la lista de piezas con casillas, los pasos numerados con casilla (`titulo`, `que`, `ojo` y el aviso de quién lo hace), el orden real, y al final las fuentes y la fecha de revisión.
- En Enchúfalo, dos partes: «para tu electricista» (lo que hay que pedirle, con el artículo de la norma) y «lo que haces tú».
- Un botón «Imprimir la hoja» en la página del simulador y otro dentro de la hoja; reglas de `@media print` para que cada paso no se parta entre dos páginas.
- La hoja en el sitemap, en el service worker (se abre sin conexión) y con `noindex` si repite el contenido del simulador (se decide en la fase, con el criterio de las otras páginas).

**Archivos**: `tools/mano.mjs`, `tools/build.mjs`, `site/arma.css`, `site/sw.js` si la lista de archivos no se genera sola, los dos archivos de textos, `tools/check.mjs` (un `--solo hoja`).

**Listo cuando**: las pruebas pasan, con una nueva: la hoja tiene tantos pasos como `armado.pasos` y en el mismo orden. En vivo, las cinco hojas se abren, y la vista de impresión en carta sale completa, en claro, sin barra ni pie y sin pasos cortados.

### Fase 5. Fieles al manual: la torre y la Jetson

**Entrega**

- Cada uno de los 35 pasos con su campo `manual`: qué documento del fabricante lo respalda y en qué página o sección (el manual de la tarjeta madre de ASUS, el del gabinete, el de la fuente, la guía del disipador, la guía de instalación del CPU, la guía rápida de la tarjeta gráfica; la guía de inicio de NVIDIA para la Jetson).
- Las correcciones que salgan: orden, textos, avisos `ojo`, herramientas. Si un cambio de orden rompe una prueba de «el orden real», la prueba se actualiza con la fuente en el mensaje.
- En la página, cada paso enlaza su manual (los enlaces de fuente del paso ya existen; se suma el del manual).
- Una tabla en «lo que quedó»: paso, manual, página, y si cambió algo.
- Lo que no se pudo leer (un manual que no está en la web del fabricante) queda dicho en la nota del hecho, como ya hace la app, y el paso se marca «sin manual a la vista».

**Archivos**: `content/equipos/torre.json`, `jetson.json`, los dos archivos de textos, `tools/prueba.mjs`.

**Listo cuando**: las pruebas pasan, con una nueva: todo paso tiene `manual` o la marca explícita de que no hay; las fechas `revisado` y `armado_revisado` están al día. En vivo, los enlaces a los manuales abren.

### Fase 6. Fieles al manual: el servidor de rack

Lo mismo que la fase 5 para los 32 pasos del rack: el manual del chasis de Supermicro y la guía de instalación de sus rieles, el del backplane, el de las fuentes, la guía del BMC de ASUS y el product brief de la tarjeta. Ojo con un hueco que el propio archivo ya confiesa: el manual del chasis no se pudo leer el 2026-12-03 y que la tarjeta ASUS atornille en ese chasis no está publicado. La fase lo vuelve a intentar y, si sigue sin fuente, «Antes de empezar» lo dice con todas sus letras antes de que alguien compre.

**Archivos**: `content/equipos/rack.json`, los dos archivos de textos, `tools/prueba.mjs`.

**Listo cuando**: igual que la fase 5, para el rack.

### Fase 7. Fieles al manual: Enchúfalo y Visión

Lo mismo para los 27 pasos de los dos. En Enchúfalo, las fuentes son la NOM-001-SEDE-2012 (artículo por paso), el catálogo de los breakers, la hoja de la PDU y la de las fuentes del servidor. En Visión, las guías de instalación del switch PoE, de la cámara y del NVR, y la guía de la Jetson. Se revisa otra vez que ningún texto dé instrucciones de instalación eléctrica.

**Archivos**: `content/equipos/enchufalo.json`, `vision.json`, los dos archivos de textos, `tools/prueba.mjs`.

**Listo cuando**: igual que la fase 5; además, cada paso con `quien: electricista` cita su artículo de la norma.

### Fase 8. Tu compu se arma

**Va después de que la rama de los gráficos 3D esté en `main`.**

**Entrega**

- `armado` en `content/equipos/tu-compu.json` y se quita `sin_armado` de `content/simuladores/tu-compu.json`. Los pasos, en el orden real de una computadora de escritorio con una tarjeta (CPU, pasta, disipador, RAM, NVMe, tarjeta madre al gabinete, fuente, tarjeta gráfica, sus cables de corriente, ventiladores, panel frontal, corriente), con sus fallas y su encendido en `site/armado.js`, como la torre.
- El paso de la tarjeta cambia con la que elegiste (RTX 2060, 3060 12 GB, 4090, 5090): qué conector de corriente pide y de cuántos watts tiene que ser la fuente, según el fabricante.
- Los cables y las piezas que falten en la escena 3D, sobre el motor nuevo.
- «Antes de empezar», los avisos (ninguno de otra persona), la hoja y el campo `manual` de cada paso: esta fase nace con todo.
- La tarjeta de la portada con tiempo y dificultad, y el chip «+ ponlo a trabajar» que ya sale solo cuando hay armado.

Si no cabe en una ventana, se parte en dos y cada parte se publica: primero los pasos, el encendido y la hoja; después las fallas a propósito y los cables en 3D.

**Archivos**: `content/equipos/tu-compu.json`, `content/simuladores/tu-compu.json`, los dos archivos de textos, `site/armado.js`, `site/tu-compu.js`, `tools/build.mjs`, `tools/prueba.mjs`, `tools/check.mjs` (`--solo compu`).

**Listo cuando**: las pruebas pasan, con las de armado de Tu compu (el orden real, el encendido sano, una falla por conector); en vivo se arma de principio a fin en teléfono y en escritorio, y «Córrele un modelo» sigue funcionando igual.

### Fase 9. Revisión final

**Entrega**

- Revisión de hechos de todo lo nuevo: cada herramienta, tiempo, peso, artículo de norma y página de manual contra su fuente, abierta ese día; lo que no se sostenga se quita o se marca estimado.
- Revisión de claridad: que «Antes de empezar» y los avisos se entiendan sin saber nada (cada término definido antes de usarse y en el glosario).
- El inglés, entero: `tools/idiomas.mjs` en verde y lectura de las páginas `/en/`.
- Las reglas de afiliados, otra vez: sin precios, sin links en centro de datos ni en `/en/`.
- `README.md` de la app, `docs/plan-simulador-servidores.md` y `docs/plan-afiliados.md` al día: qué le toca ahora a la fase de links (solo llenar `link` en `piezas.json`).

**Listo cuando**: las tres pruebas pasan completas y la verificación en vivo recorre los seis simuladores, sus hojas y la portada.

## 6. Pruebas

| Dónde | Qué se agrega |
|---|---|
| `tools/build.mjs` (falla el build) | Texto de `mano`, de la lista o de la hoja que falte en `en.json`; número sin hecho ni etiqueta «estimado»; herramienta que apunta a un paso que no existe; link en pieza de centro de datos; link de compra en `/en/`; precio en un texto de compra; verbo de instalación en un paso de electricista |
| `tools/prueba.mjs` | El aviso de paso con un equipo de mentira; los pasos de electricista de Enchúfalo; la hoja con los mismos pasos y orden que el armado; todo paso con `manual` o su marca; el armado de Tu compu |
| `tools/check.mjs` | `--solo mano`, `--solo compras` y `--solo hoja`: las secciones existen, se ven sin JavaScript, y la hoja en vista de impresión |
| En vivo, cada fase | Español y `/en/`, a 375 px, 1024 px oscuro y 1440 px, sin JavaScript, y el `BUILD` nuevo en la página |

## 7. Riesgos

- **Conflictos con la rama de los gráficos** en `tools/build.mjs`: por eso el código nuevo va en `tools/mano.mjs` y cada fase vuelve a traer `main` antes del merge.
- **Datos que no existen**: casi ningún fabricante publica cuánto tarda armar su pieza. Se resuelve con la etiqueta «estimado», no con un número inventado.
- **Que la página parezca una guía de instalación eléctrica**: la decisión 6 y la lista de palabras vetadas.
- **Una compatibilidad sin fuente** (la tarjeta ASUS en el chasis de Supermicro): si alguien compra con la lista y no atornilla, el daño es real. La fase 6 lo resuelve o lo avisa arriba de la lista.

## 8. Lo que queda fuera

- **Los links de Mercado Libre y los referidos**: son de `plan-afiliados.md`. Este plan deja la lista, el campo `link` vacío y `pendientes.md`.
- **Precios**: ni de Mercado Libre ni un total de la lista. Los precios de la app siguen siendo los de sus datos con fecha y fuente.
- **Cómo hacer una instalación eléctrica**: nunca.
- **Los simuladores de «Ponlo a trabajar» y «El centro de datos»**: no llevan nada de esto. La workstation y el servidor del despacho comparten piezas con la torre y el rack; si el dueño quiere su lista ahí, es otra fase.
- **Fotos o video de un armado real**: la app usa 3D y «Ver fotos». Queda para cuando alguien arme uno.
- **Mejoras a los gráficos 3D**: son de la otra rama.

## 9. Lo que decidió el dueño (2026-12-10)

Las nueve preguntas se contestaron una por una; en todas se eligió la propuesta. Lo que queda dicho arriba como «propuesta» ya es decisión.

1. **Marcas o especificaciones: mixto.** Modelo exacto donde los pasos dependen de él (tarjeta madre, chasis, rieles, PDU, breakers) y especificación donde la marca da igual (RAM, NVMe, cables de red, microSD).
2. **El rack: mixto.** Link en lo que una persona compra suelto (rieles, PDU, RAM, discos, la tarjeta Max-Q) y «se cotiza con un integrador» en el chasis y en la tarjeta Server Edition.
3. **La hoja: una página para imprimir** (`/simuladores/<id>/hoja/`), no un PDF (decisión 5).
4. **La lista sale aunque no tenga links**; solo el botón depende del link. La fase 3 corrige la línea de `plan-afiliados.md` §4 (decisión 3).
5. **El orden: el de la sección 5**, empezando por la torre y la Jetson: «Antes de empezar» y avisos, lista, hoja y al final la revisión contra manuales.
6. **Tu compu: un equipo concreto.** Se fijan una tarjeta madre, un gabinete y una fuente reales, de precio de casa y que se vendan en México, para citar sus manuales; la página dice que con otro equipo cambian los detalles. Se eligen en la fase 8 (o en la 3, para su lista), con fuente.
7. **La palabra: la de la norma.** Se usa el término de la NOM-001-SEDE para quien hace la instalación y se explica en una línea cómo se comprueba; los seis textos que hoy dicen «electricista certificado» se ajustan en la fase 2 si la norma dice otra cosa.
8. **En inglés: la norma mexicana y una línea más**: «en tu país aplica tu código eléctrico local (en EE. UU., el NEC)».
9. **Tiempo sin fuente: «estimado»**, un rango con la nota de cómo se estimó.

## Fase 1: lo que quedó

Hecho y publicado el 2026-12-10 (BUILD `30d3c823f94a`). La torre y la Jetson ya tienen «Antes de empezar», en español y en `/en/`, también sin JavaScript. Los demás simuladores se ven igual que antes.

**Qué hay**

- **`tools/mano.mjs`** (nuevo): `manoDe()` revisa el bloque `mano` del equipo y los campos `quien` y `manual` de los pasos, y devuelve el HTML de «Antes de empezar» y los textos del aviso. En `tools/build.mjs` entraron 5 líneas: el import, la llamada en `paginaEquipo`, la sección, el aviso en la lista sin JS y `aviso` en los textos de «Ármala».
- **El bloque `mano`** (decisión 1), con estos detalles:
  - `tiempo` es el id de un hecho. Si no tiene fuente, lleva `"estimado": true`, y el simulador tiene que traer `mano.tiempo_nota` con cómo se estimó. La página le pone la etiqueta «estimado».
  - `manuales` es `[{ id, hecho }]`: el hecho trae el nombre del documento (con su inglés en `en-datos.json`) y su URL.
  - En un paso, `manual` es `{ doc, pagina, hecho }`, y `doc` es un id de `mano.manuales`.
  - El build falla si:
    - una herramienta o un cuidado no tiene hechos, o usa uno sin fuente ni «estimado»;
    - una herramienta apunta a un paso que no existe;
    - falta un texto, o sobra uno que no es del equipo;
    - el tiempo no tiene fuente ni «estimado»;
    - la dificultad no es baja, media o alta;
    - un `quien` no es `electricista` ni `dos_personas`;
    - un paso cita un manual que no está en `mano.manuales`;
    - un simulador de la sección «Ármalo a mano» tiene `mano` en su equipo, pero no sus textos.
- **`avisoPaso()` en `site/armado.js`** (con `QUIENES`): pinta el aviso de `quien` y la línea del manual con su página. Lo usan `site/equipo.js` en «Ármala» y el build en la lista sin JS, así los dos dicen lo mismo. Ningún paso de la torre ni de la Jetson lo usa todavía.
- **Dónde va la sección**: arriba de «Cómo se arma, paso a paso» (la lista sin JS), después de las tablas de piezas y cables, con `id="antes-de-empezar"`. En «Ármala» (3D), el primer paso enlaza a la sección.
- **Los textos**: los rótulos comunes en `sitio.mano` (con los dos avisos: «Este paso lo hace un electricista» y «Este paso es de dos personas») y lo de cada simulador en `simuladores.<id>.mano`, en `es.json` y `en.json`. `tools/idiomas.mjs` cuenta como visibles el hecho del tiempo y los de los manuales, que la página muestra sin un `{marcador}`.
- **Las pruebas**:
  - `tools/prueba.mjs`: 19 pruebas nuevas. Un equipo de mentira con un paso de dos personas y su manual, y otro de electricista, en los dos idiomas; 9 maneras de romper el bloque, cada una hace fallar el build; y la torre y la Jetson, en español y en inglés, con la sección arriba de sus 25 y 10 pasos. Ningún otro simulador la trae.
  - `node tools/check.mjs --solo mano`: la sección a 375 px y a 1440 px en oscuro, en los dos idiomas. Revisa que no se salga de ancho, que la barra no la tape, que tenga sus 3 datos, herramientas, cuidados y manuales, que vaya arriba de los pasos y que «Ármala» lleve a ella. También revisa el HTML sin JS.

**El contenido y sus fuentes** (revisadas el 2026-12-10)

| Simulador | Dato | Dice | Fuente |
|---|---|---|---|
| La torre | Tiempo | 3 a 5 horas, **estimado** (25 pasos de unos minutos, más desempacar y revisar; sin el sistema operativo) | Ninguna: ningún fabricante lo publica |
| La torre | Dificultad, personas | media, 1 | Juicio de la página, explicado en su texto |
| La torre | Desarmador de cruz PH2 | para la fuente, los postes, la tarjeta madre y las tarjetas gráficas | Guía de usuario del Define 7 XL, p. 14, 18 y 21 |
| La torre | Desarmador de cruz | para el disipador y la ranura del M.2 | Manual de ASUS E22564, p. 2-4 |
| La torre | Llave de los postes | viene en la caja de accesorios del gabinete | Guía del Define 7 XL, p. 11 |
| La torre | Llave del disipador (NM-SMT4) | 3 vueltas por tornillo y otra ronda, máximo 0.6 N·m | Manual del Noctua NH-U14S TR5-SP6, p. 1 y 2 |
| La torre | Pulsera antiestática, las orillas, desconectar | lo que pide el manual | Manual de ASUS, p. 1-1 |
| La torre | El CPU no se fuerza; guardar la tapa del socket | lo que pide el manual | Manual de ASUS, p. 1-5 y 2-1 |
| La torre | La pasta ya viene puesta | lo que dice el manual | Manual de Noctua, p. 2 |
| La torre | Peso del gabinete vacío | 16.53 kg; para un envío, quitar el disipador | Hoja de producto del Define 7 XL, p. 6; manual de Noctua, p. 2 |
| La Jetson | Tiempo | 1 a 2 horas, **estimado** (casi todo es grabar la memoria e instalar) | Ninguna: NVIDIA no lo publica |
| La Jetson | Dificultad, personas | baja, 1 | Juicio de la página |
| La Jetson | Otra computadora (25 GB libres) y memoria USB (16 GB o más) | lo que hay que tener | Guía de NVIDIA, «What You'll Need» |
| La Jetson | Cuidados | la corriente al final; la microSD con el kit apagado; el instalador borra el disco; el firmware sin quitarle la corriente; siempre con su disipador | Guía de NVIDIA (quick start, how-to, firmware) |

**Lo que se corrigió de paso**: el paso «Pasta térmica» de la torre decía que hay que poner una capa. El manual de Noctua dice que el disipador ya la trae de fábrica, y que solo se pone si el disipador ya se usó. El texto ya lo dice y cita esa página (hecho `noctua_pasta`).

**Para la fase 5** (fieles al manual), hallazgos que no se tocaron aquí:

1. **El marco del socket sTR5**: el manual de ASUS no dice qué desarmador ni qué fuerza pide; solo dibuja el orden. La página no lo dice.
   - El manual de otra tarjeta con el mismo socket (Supermicro H13SRH, MNL-2676) lo diría, según un buscador: Torx T20 a 13.8 ± 1.3 kgf·cm.
   - No se pudo abrir desde aquí: el sitio bloquea la descarga automática. **No está verificado.**
   - La fase 5 busca la guía de AMD o de ASUS para el socket.
2. **Los ventiladores del gabinete**: la guía del Define 7 XL (p. 20) los conecta a su concentrador **Nexus+ 2**. El concentrador va a CPU_FAN o SYS_FAN y a la fuente. El paso `cha_fan` de la torre dice que cada uno va a un CHA_FAN de la tarjeta.
3. **La pasta en el 3D**: el paso sigue en la escena (se ve la pasta sobre el CPU). La fase 5 decide si queda como «quitar la tapa de la pasta» o se junta con el disipador.
4. **El tornillo del NVMe de la Jetson**: NVIDIA no dice qué desarmador pide, así que la Jetson no lista ninguna herramienta física.
5. **Los manuales que faltan en la torre**: la fuente (Seasonic), las GPUs (NVIDIA), la RAM (Kingston) y el disco (Samsung). Se suman a `mano.manuales` en la fase 5, cuando cada paso cite el suyo.

**Lo que no cambió**: `site/motor3d.js`, `site/escena.js`, `vendor/` y las piezas 3D.

## Fase 2: lo que quedó

Hecho y publicado el 2026-12-10: commit `da846ca`, merge con main `80fac3a`, BUILD `3a1a953b28ff`. El servidor de rack, Enchúfalo y Visión ya tienen «Antes de empezar» y sus avisos en los pasos, en español y en `/en/`, también sin JavaScript. La portada muestra tiempo y dificultad en las 5 tarjetas de «Ármalo a mano» que tienen bloque `mano` (la sexta, El cuarto, no tiene).

Se revisó en vivo: `node tools/check.mjs --solo mano` contra armaservidor.trueml.app (los 5 simuladores, en los dos idiomas, a 375 px, 1024 px en oscuro y 1440 px en oscuro: todo bien) y el HTML sin JS con `curl` (la sección, los avisos y las 5 tarjetas).

**Qué hay**

- **Un aviso nuevo, `altura`** («Este paso es trabajo en altura», NOM-009-STPS), junto a `electricista` y `dos_personas` en `QUIENES` (`site/armado.js`) y en `sitio.mano.quien`.
- **Los avisos en los pasos**:
  - Rack: `al_rack` es de dos personas y cita el manual del SC747, p. 25. `riel_dentro` y `riel_fuera` citan sus páginas (23 y 24).
  - Enchúfalo: los 6 pasos del breaker, el circuito y el contacto (A y B) son de electricista.
  - Visión: `camaras` y `subida` son de altura; `servidor` es de dos personas.
- **Lo eléctrico no se enseña**: cada paso de electricista termina en «**Qué pedirle:** …» («What to ask for: …»). `tools/mano.mjs` trae `VETADAS`, una lista de verbos de instalar (pelar, empalmar, apretar, atornillar, ponchar, strip, splice, tighten…): el build falla si el título, el texto o el «ojo» de un paso de electricista usa uno.
- **El término**: «persona calificada», como lo define la NOM-001-SEDE-2012 (art. 100) y lo pide en 4.4.1.1. En inglés, la norma mexicana más «your local electrical code applies; in the US, the NEC». Los 5 textos que decían «electricista certificado» o «licensed electrician» (Enchúfalo ×3, El cuarto, la workstation) y la línea de la portada ya lo dicen así.
- **La portada**: `manoTarjeta()` en `tools/mano.mjs` pinta «tiempo, estimado · dificultad» en la tarjeta (`.sim-t__mano`), con los textos de `sitio.mano.tarjeta` y `tarjeta_estimado`.
- **Las pruebas**: `tools/prueba.mjs` suma el bloque de la fase 2 (659 bien en total): los 6 pasos de electricista con «Qué pedirle» y sin verbos vetados en los dos idiomas, un equipo de mentira con «Atornilla el cable» que hace fallar el build, los avisos de cada página construida, que ya no quede «certificado» y las 5 tarjetas. `tools/check.mjs --solo mano` revisa ahora los 5 simuladores (el selector de los pasos pasó a `ol.pasos-lista`, porque Visión ya tenía otra lista con esa clase).

**El contenido y sus fuentes** (abiertas el 2026-12-10)

| Simulador | Dato | Dice | Fuente |
|---|---|---|---|
| Rack | Tiempo | 4 a 7 horas, **estimado** | Ninguna: nadie lo publica |
| Rack | Dificultad, personas | alta, 2 | Juicio de la página (32 pasos, 40+ kg, rieles) |
| Rack | Desarmador de cruz | rieles, discos, tarjeta madre, GPUs | Manual del Supermicro SC747, cap. 4.1, p. 28; manual de ASUS (M.2) |
| Rack | Pulsera antiestática aterrizada | lo que pide el manual | SC747, apéndice C.1 |
| Rack | Desconectar los cables de las fuentes | antes de abrir | SC747, cap. 4 |
| Rack | Las asas del frente no son para cargarlo | solo para sacarlo del rack | SC747, cap. 3, p. 23 |
| Rack | Estabilizador del rack puesto | antes de sacar un equipo | SC747, cap. 3, p. 25 |
| Rack, Visión | Carga máxima de una persona | 25 kg (hombres de 18 a 45); 20 kg mujeres de 18 a 45 y hombres de más de 45; 15 kg mujeres de más de 45; 7 kg menores de 18 | NOM-036-1-STPS-2018, 8.3 b) 2), tabla 1 |
| Enchúfalo | Quién hace lo eléctrico | persona calificada; la NOM no es manual para quien no lo es | NOM-001-SEDE-2012, art. 100, 4.4.1.1 y 3.1 |
| Enchúfalo | Tiempo | 1 a 2 horas, **estimado** (solo tu parte: los soportes, colgar las PDU, probar; el electricista aparte) | Ninguna |
| Enchúfalo | Dificultad, personas | baja, 1 | Juicio de la página |
| Enchúfalo | Soportes de la PDU | vienen en la caja | Página del APC AP8841 (se.com), «Packaging Includes» |
| Visión | Torx | los tornillos de las cámaras | Guía rápida de Hikvision UD40284B (series 1 a 3), dibujos T10/T20 |
| Visión | Trabajo en altura | más de 1.80 m; escaleras de más de 3.5 m piden sistema contra caídas | NOM-009-STPS-2011, 4.33 y 8.4.1 e) |
| Visión | Tiempo | 1 a 2 días de trabajo, **estimado** (cámaras en altura más el servidor) | Ninguna |
| Visión | Dificultad, personas | media, 2 | Juicio de la página |

**Decisiones tomadas sin el dueño**

1. «Persona calificada» en vez de «certificado»: la NOM-001-SEDE no certifica personas (solo productos). El aviso agrega cómo saberlo: preguntar por su capacitación, su experiencia y qué artículos de la norma va a seguir.
2. La UVIE (unidad de verificación) **no** va en la página: su base estaba en la Ley de la Industria Eléctrica, que en 2025 se sustituyó por la Ley del Sector Eléctrico. **Por verificar.**
3. El aviso nuevo `altura` (NOM-009), en vez de meter las cámaras en «dos personas».
4. El servidor de Visión es de dos personas y su texto dice que se cotiza con un integrador. Ningún paso de Visión supone un circuito nuevo, así que no tiene aviso de electricista: tiene un cuidado «contacto» (NOM 4.4.1.1) que enlaza a Enchúfalo.
5. En el rack, `entrada_a` y `entrada_b` (el contacto del cuarto) llevan una línea al electricista y enlazan a Enchúfalo; `corriente_a` y `corriente_b` no, porque se conectan a la PDU.
6. `manual` en los pasos solo en `riel_fuera`, `riel_dentro` y `al_rack`; el resto lo cita la fase 6.
7. Enchúfalo: el tiempo cuenta solo la parte de quien usa la página; el trabajo del electricista no entra.
8. El cuidado «compatible» del rack avisa que nadie publica que la tarjeta ASUS (EEB) entre en el SC747; hay que confirmarlo con el vendedor.

**Pendiente**

1. **Para la fase 6**: el manual del Noctua NH-D9 TR5-SP6 4U (el enlace dio 404) y su herramienta; los manuales de las demás piezas del rack para citar sus pasos.
2. El manual del SC747 no dice «dos personas» en el texto que se pudo extraer; el aviso de `al_rack` se apoya en el peso (manual) y en la NOM-036.
3. La guía de usuario del APC AP8841 (990-6391) se lista en los manuales, pero no se pudo leer su texto.
4. La UVIE (punto 2 de arriba).
5. El plan decía «seis» textos con «certificado»; había cinco, y la sexta era la línea de la portada, que también cambió.

**Lo que no cambió**: `site/motor3d.js`, `site/escena.js`, `vendor/` y las piezas 3D.

## Fase 3: lo que quedó

Hecho y publicado el 2026-12-10: commit `eeb5512` (con el merge de main, `14a1693`), BUILD `187f3e62922f`. Los seis simuladores de «Ármalo a mano» tienen «Lo que necesitas para armarla», en español y en `/en/`, también sin JavaScript. Todavía no hay ningún link, así que no sale ningún botón.

Antes de publicar, sobre el árbol ya mezclado con main: `build.mjs`, `prueba.mjs` (687 bien) y `check.mjs` completo (528 ok), todo en verde. Se revisó en vivo: `node tools/check.mjs --solo compras` contra armaservidor.trueml.app (los 6, en los dos idiomas, a 375 px, 1024 px en oscuro y 1440 px: todo bien) y el HTML sin JS con `curl`.

**Qué hay**

- **`content/compras/piezas.json`** (nuevo): 56 filas, una por cosa que se compra (Jetson 8, Tu compu 10, la torre 9, el rack 12, Enchúfalo 5, Visión 12). Cada fila dice a qué `equipo` y `pieza` o `cable` se pega, `tipo` (`modelo` o `especificacion`), `cuantas`, `modelo` (un hecho del equipo; sin él, el `real` de la pieza o del cable), `hechos` (sus fuentes), `opciones`, `regla` (`integrador` o `electricista`), `busca`, `link` (vacío) y `revisado`. El nombre y el modelo no se escriben ahí: salen del equipo.
- **La sección**, hecha por `comprasDe()` en `tools/mano.mjs`, con `id="lo-que-necesitas"`. Va plegada (un `<details>`) después de «Cómo se arma, paso a paso». En Tu compu, que todavía no tiene pasos, va después de la tabla de cables. Cada fila trae:
  - la pieza y cuántas;
  - el chip «Modelo exacto» o «Especificación»;
  - el modelo o la especificación y para qué sirve en una línea;
  - las opciones, si las hay;
  - la línea de la regla («Se cotiza con un integrador» o «Lo instala una persona calificada»);
  - sus fuentes.
  En `build.mjs` entraron unas 15 líneas: el import, la carga de `piezas.json`, la llamada y su lugar en la página, y la revisión global de abajo.
- **Las opciones** salen todas, porque la lista se hornea en el build:
  - Tu compu: las cuatro tarjetas, y la fuente según la tarjeta (RM650e con la 2060 o la 3060, RM850e con la 4090, RM1000e con la 5090).
  - El rack: la GPU Max-Q o la Server Edition.
  - Visión: las T4 o las L4.
- **El botón**: si la fila (o la opción) tiene `link` y la página es en español, sale «Búscala en Mercado Libre» con `rel="sponsored noopener"`, y la lista suma la línea de la comisión. Sin link, la fila sale igual, sin botón. En `/en/`, nunca.
- **Las reglas de la decisión 4, en el build** (`revisarFila` y `comprasDe` en `tools/mano.mjs`; la revisión global en `build.mjs`). El build falla si:
  - un link no es de Mercado Libre (`mercadolibre.com.mx`, `mercadolibre.com` o `meli.la`);
  - lo que lleva `regla: integrador` trae link;
  - algo de centro de datos trae link aunque nadie le haya puesto `integrador` (DGX, HGX, InfiniBand, Server Edition, SC747, T4, L4);
  - la lista trae un precio (`PRECIO`: «$», «MXN», «USD», «pesos»…);
  - una página `/en/` trae un link de compra;
  - una fila es de un equipo que no es de «Ármalo a mano», o uno de los seis no tiene lista;
  - falta el texto de una fila o de una opción, o sobra uno.
- **`content/compras/pendientes.md`** (lo genera el build): 56 casillas con lo que el dueño buscará en Mercado Libre. No trae lo que se cotiza con un integrador ni lo que no se vende en una tienda (los dos circuitos del rack, el cable de los circuitos de Enchúfalo).
- **Los textos**: `sitio.compras` (los rótulos, las dos reglas, el botón y la comisión) y `simuladores.<id>.compras` (`intro` y, por fila, `para`, a veces `nombre` y los nombres de las `opciones`), en `es.json` y `en.json`. El inglés de los modelos con palabras va en `en-datos.json`. `tools/idiomas.mjs` cuenta como visibles los hechos de `modelo` de cada fila.
- **Las pruebas**:
  - `tools/prueba.mjs`: 28 pruebas nuevas, 687 bien en total. Con filas de mentira, seis cosas hacen fallar la lista: un link en el chasis (integrador), un link en la Server Edition sin `integrador`, un link de Amazon, un precio, una fila sin texto y una pieza que no existe. Con un link, sale el botón con `sponsored` y la comisión; sin link, la fila sin botón; en inglés, nunca. Las 12 páginas traen la lista con sus filas, plegada, en su lugar, sin botones ni precios. Ninguna de las 25 páginas de `dist/en/` trae un link de compra. `pendientes.md` trae sus 56 casillas.
  - `node tools/check.mjs --solo compras`: los 6 simuladores en los dos idiomas, a 375, 1024 en oscuro y 1440. Revisa que la sección venga plegada y se abra, que no se salga de ancho, que la barra no la tape, que se vean todas las filas, que no haya botones y que vaya después de los pasos. También revisa el HTML sin JS.
- **`docs/plan-afiliados.md` al día**: §4 dice ahora que la fila sale sin link y solo el botón depende de él (decisión 3). La tabla de §3 trae lo que decidió el dueño para el rack. Su fase 1 ya no tiene que hacer `piezas.json`, `pendientes.md`, las validaciones ni la lista: le quedan `programas.json`, la página `/afiliados/` y el aviso del link de más de 90 días. Su fase 2, en estos seis, solo llena `link`.

**Tu compu, una máquina concreta** (decisión 6 del dueño; hechos `pc_*` en `tu-compu.json`, abiertos el 2026-12-10)

| Pieza | Qué | Fuente | Se vende en México |
|---|---|---|---|
| Tarjeta madre | ASUS TUF GAMING B650-PLUS WIFI. ATX, AM5, DDR5; una PCIe 4.0 x16 del CPU y otra x16 del chipset que trabaja en x4 (como dice el simulador); 3 M.2 | asus.com/mx, especificaciones | Cyberpuerta |
| CPU | AMD Ryzen 5 7600 (AM5); trae un Wraith Stealth en la caja | amd.com/es | Cyberpuerta |
| Gabinete | Corsair 4000D AIRFLOW: torre mediana ATX; GPU de hasta 360 mm, disipador de hasta 170 mm | corsair.com | Cyberpuerta |
| Fuente | Corsair RMe (2025): ATX 3.1, modular, 12V-2x6 nativo; RM650e, RM850e o RM1000e según la tarjeta (los watts de NVIDIA: 500, 550, 850 y 1,000 W) | guía de Corsair y página del RM1000e | Cyberpuerta (RM850e) |
| Disipador | **especificación**: de torre, 120 mm, AM5, de 170 mm o menos; de ejemplo el DeepCool AK400 (155 mm) | deepcool.com | no se verificó |
| RAM, disco | **especificación**: dos DDR5 iguales, un NVMe M.2 | asus.com/mx | — |

Los `real` de la tarjeta madre, el CPU, la fuente y el gabinete en la escena («Ver fotos») ahora dicen esos modelos, y la ficha del gabinete ya no dice «de utilería»: dice que es un 4000D y que con otra torre cambian los detalles.

**Decisiones tomadas sin el dueño**

1. **El lugar de la lista**: después de «Cómo se arma, paso a paso», como pide el orden de la sección 2 (Antes de empezar → Ármala → Lo que necesitas → la hoja). El plan decía también «antes de los retos», pero los retos van arriba, junto a la escena, así que no se podían cumplir las dos cosas.
2. **El CPU de Tu compu sí es un modelo exacto** (el Ryzen 5 7600), aunque el dueño solo nombró tarjeta madre, gabinete y fuente: el socket depende de él. El disipador quedó como especificación con un ejemplo. La fase 8 puede fijar un modelo si sus pasos lo piden.
3. **La fuente de Tu compu es una familia con tres modelos** (Corsair RMe 2025), uno por tarjeta. Una sola de 1,000 W no tiene sentido con una RTX 2060.
4. **Enchúfalo** no repite el servidor ni el rack: su intro enlaza a la lista del rack. El cable de los circuitos es una fila con «Lo instala una persona calificada» y sin `busca`, para no ir a `pendientes.md`. Lo mismo pasa con los dos circuitos del rack.
5. **Las PDU llevan link y no llevan la línea del electricista**: se enchufan (el paso es tuyo). La llevan los breakers, los contactos y el cable de los circuitos.
6. **Visión**: las T4 o L4 también son «integrador», porque van dentro del servidor cotizado. La cámara (Hikvision DS-2CD2043G2-I) y el switch (TP-Link TL-SG1218MPE, la buena del paso «switch») son modelos exactos, con hechos nuevos (`cam_modelo`, `sw_modelo`).
7. **La lista también sale en `/en/`**, sin botones ni comisión: la regla dice «ningún link en `/en/`», no «ninguna lista». Las líneas de integrador y de persona calificada salen en los dos idiomas.
8. **Varios cables cuentan como cosas que se compran** (DisplayPort y red de la Jetson; red de la torre y del rack; PoE, subida y cortos de Visión; C13 a C14 de Enchúfalo). Para eso les puse un `real`, con su inglés en `en-datos.json`.
9. **Los textos ya aceptan enlaces a una sección de la misma página** (`[texto](#ancla)` en `inline()` de `build.mjs`). La intro del rack manda a «Antes de empezar» y sin eso salía el markdown crudo. Una prueba revisa ahora que la lista no traiga markdown suelto.

**Pendiente**

1. Que el DeepCool AK400 (el ejemplo del disipador) se venda en México no se verificó; es solo un ejemplo de la especificación.
2. Cyberpuerta lista la RM850e; la RM650e y la RM1000e no se buscaron una por una.
3. Para la fase 4 (la hoja): la lista ya trae `@media print` (cada fila sin partir, sin el botón), y la hoja puede leer `piezas.json` con `comprasDe` o con su propia vista con casillas.

**Lo que no cambió**: `site/motor3d.js`, `site/escena.js`, `vendor/` y las piezas 3D.

## Fase 4: lo que quedó

Hecho y publicado el 2026-12-10: commit `46b1d8b`, BUILD `a092ec146faa`. Los cinco simuladores con armado (la torre, el rack, la Jetson, Enchúfalo y Visión) tienen su hoja para imprimir en `/simuladores/<id>/hoja/` y en `/en/simuladores/<id>/hoja/`. La página del simulador tiene un botón que lleva a ella.

Antes de publicar: `build.mjs` (60 páginas, 10 hojas), `prueba.mjs` (726 bien) y `check.mjs` completo (577 ok), todo en verde. Hubo una sola falla, el ancho de `/en/simuladores/tu-compu/` a 375 px, que no tiene hoja; con `--solo ingles` salió bien, así que fue pasajera. Se revisó en vivo: `check.mjs --solo hoja` contra armaservidor.trueml.app (las 10 hojas a 375 px, 1024 px en oscuro y 1440 px; las 10 impresas en carta: torre 5 páginas, rack 8, Jetson 4, Enchúfalo 6, Visión 5, sin pasos partidos), y el HTML sin JS con `curl` (`noindex`, los pasos, el botón escondido, fuera del sitemap, en `sw.js`, enlazadas desde el simulador en los dos idiomas).

**Qué hay**

- **`hojaDe()` y `hojaIr()` en `tools/mano.mjs`** (más `pasosHoja`, `articuloDe` y `ultima`). En `build.mjs` entraron unas 10 líneas: el import, la página de la hoja dentro de `paginaEquipo`, la sección del botón, `robots` en `pagina()` y el filtro del sitemap.
- **La hoja**, en este orden:
  - el título («La torre: la hoja de armado»), una bajada, la dirección de la página en línea y el botón «Imprimir la hoja», que sin JavaScript no se ve («Ctrl + P o Cmd + P, tamaño carta»);
  - «Antes de empezar»: tiempo (con su chip «estimado»), dificultad y personas, la nota del tiempo, las herramientas con casilla y en qué pasos se usan, los cuidados y los manuales que mandan, con su dirección impresa;
  - la lista de piezas de `piezas.json`, con casilla por fila, el chip de modelo o especificación, para qué sirve, las opciones y la línea de la regla;
  - los pasos numerados con casilla: `titulo`, `que`, las fuentes, `ojo` y el aviso de quién lo hace;
  - las fuentes numeradas, con su URL impresa;
  - tres fechas de revisión (los pasos, «Antes de empezar» y la lista) y la versión del sitio (el BUILD).
- **Enchúfalo** parte los pasos en «Para tu electricista» y «Lo que haces tú», cada parte en su propia página para poder dársela. Los 6 pasos del electricista citan el artículo de la NOM-001-SEDE-2012 que sale del `dato` de sus hechos del DOF. El build falla si un paso de electricista no tiene artículo.
- **El papel**: `@page hoja { size: letter }` y, en `@media print`, sin barra, sin pie, sin botón ni «volver», colores claros, ningún paso, cuidado, manual ni fuente partido entre dos páginas, y ningún título solo al final de una página.
- **El botón**: en la página del simulador, la sección `#hoja-para-imprimir` (después de la lista de piezas) con un link a la hoja. Dentro de la hoja, el botón llama a `window.print()`, con el código en `site/tema.js`.
- **Los textos**: `sitio.hoja` en `es.json` y `en.json` (29 claves). En inglés, la parte del electricista nombra el código local y el NEC.
- **Las pruebas**:
  - `tools/prueba.mjs`: 39 pruebas nuevas, 726 bien. Revisan que los pasos de la hoja sean los del camino bueno, en el mismo orden y en los dos idiomas; los 6 + 6 pasos de Enchúfalo con su artículo; `articuloDe`; el orden de las secciones y las fechas; `noindex`, sitemap y service worker; que no haya marcadores sueltos ni markdown; y que Tu compu, el despacho y el cuarto no tengan hoja.
  - `node tools/check.mjs --solo hoja`: las 10 hojas en pantalla (ancho, casillas que se palomean, botón que imprime) y en papel. Para el papel, Chrome imprime cada hoja con `--print-to-pdf` y `tools/pdf-paginas.swift` (PDFKit, nuevo) saca el texto de cada página. La prueba revisa que sean hojas carta, que ningún paso quede partido y que no salgan el pie, el botón, el nombre del sitio ni «volver». Se comprobó que la prueba sí detecta los pasos partidos al quitar la regla.

**Decisiones tomadas sin el dueño**

1. **La hoja es `noindex, follow` y no va en el sitemap**: repite lo del simulador (el plan dejaba decidirlo así, aunque también decía «en el sitemap»). Sí va en el service worker, así que se abre sin conexión.
2. **Los pasos de la hoja son los del camino bueno**, los mismos que la lista sin JavaScript, no todos los de `armado.pasos`. Los otros son las ramas de lo que sale mal en el simulador (Enchúfalo a 220 V: 12 de sus 16 pasos). La prueba de «mismos pasos y mismo orden» compara con ese camino. La numeración sigue de corrido en las dos partes de Enchúfalo.
3. **No hay `site/hoja.js`**: el botón de imprimir vive en `site/tema.js`, que ya carga en todas las páginas. Así no se tocaron las listas de archivos, del service worker y del hash de `build.mjs`, que la rama de los gráficos 3D también edita.
4. **En la página del simulador, «Imprimir la hoja» es un link a la hoja**, no un `window.print()`: imprimir el simulador sacaría la escena y los retos.
5. **En la parte del electricista no se repite el aviso de quién lo hace**: lo dice el título de la parte. En su lugar va el artículo de la NOM.
6. **`contacto_b` (Enchúfalo) gana el hecho `nom_210_21_b1`** en sus `hechos`: sin él, ese paso de electricista no tenía artículo que citar.
7. **Las fuentes se numeran de corrido en toda la hoja**, con la URL impresa al final, porque en papel no se puede hacer clic.

**Pendiente**

1. Algunos pasos hablan como simulador y en papel se leen raro: «Elige cuál: la de esta torre o una más chica», «Elige esa opción para ver qué pasa», «Aquí también eliges qué kit te llegó». Que los revise la fase 9 (o la 7, cuando revise los pasos contra los manuales).
2. La fase 7, al poner `manual` en cada paso, puede hacer que la hoja lo imprima junto a sus fuentes.
3. `check.mjs --solo hoja` en papel pide macOS (usa `swift` y PDFKit).
4. Tu compu no tiene hoja hasta que la fase 8 le dé pasos. Cuando los tenga, sale sola: la hoja se hace para todo equipo de «Ármalo a mano» con `armado` y `mano`.

**Lo que no cambió**: `site/motor3d.js`, `site/escena.js`, `vendor/` y las piezas 3D.

## Fase 5: lo que quedó

Hecho y publicado el 2026-12-10: commit `bd095b7`, BUILD `99d8398b7e73`. Los 35 pasos de la torre (25) y de la Jetson (10) citan su manual, con documento y página o sección. En la lista sin JavaScript, en «Ármala» y en la hoja, cada paso enlaza su manual. Ningún paso cambió de lugar: ningún manual contradice el orden, así que ninguna prueba de «el orden real» se tocó.

Antes de publicar, sobre el árbol ya mezclado con main: `build.mjs`, `prueba.mjs` (749 bien) y `check.mjs` completo (578 ok), todo en verde. Se revisó en vivo: `check.mjs --solo mano` y `--solo hoja` contra armaservidor.trueml.app (la torre, la Jetson y los demás de «Ármalo a mano», en los dos idiomas, a 375 px, 1024 px en oscuro y 1440 px; las 10 hojas impresas en carta: todo bien); el HTML sin JS con `curl` (los 25 y 10 pasos con su línea de manual en `/` y `/en/` y en sus hojas); los 7 enlaces a manuales abren (HTTP 200, 6 PDF y la guía de NVIDIA); y «Ármala» en el navegador muestra el manual del paso con su página.

**Qué hay**

- **`manual` en los 35 pasos** (`{ doc, pagina, hecho }`): `doc` es uno de `mano.manuales`, `pagina` es la página impresa del manual (o la del PDF cuando el documento no trae números) y `hecho` es el dato que respalda el paso.
- **Los manuales**:
  - la torre: 5 (ASUS, Noctua, Fractal, más dos nuevos: la guía rápida de NVIDIA y la guía de instalación de Seasonic);
  - la Jetson: 2 (la guía de usuario de NVIDIA, que ahora enlaza su índice, y la especificación de la tarjeta portadora).
  Los demás documentos (Kingston, Samsung, Lenovo, la lista de compatibilidad de Noctua, el manual de la Noctua Edition de Seasonic) son fuentes de los hechos del paso, no manuales de «Antes de empezar».
- **El manual de ASUS es ahora el oficial**: E27563, 4.ª edición (dic. 2025), de dlcdnets.asus.com. Los hechos viejos siguen citando la 1.ª edición (E22564, en doc.moyo.ua). Ahí dicen lo mismo en la misma página: entre las dos ediciones solo cambiaron dos nombres, U5G_E12 → U5G_89 y PWRBTN → PWR_BTN.
- **Una página que no empieza con número es una sección**: «Quick Start», «Hardware Layout», «Fig. 1-5». Sale sin el «p.» (`avisoPaso` en `site/armado.js`).
- **La marca de que no hay manual**: `sin_manual: true` en el paso, que dice «Manual: no hay uno del fabricante a la vista para este paso» (`sitio.mano.sin_manual`, en los dos idiomas). El build falla si un paso trae `manual` y `sin_manual` a la vez. **Ninguno de los 35 la necesitó**: está lista para la fase 6, donde el manual del chasis no se pudo leer.
- **Una herramienta nueva en la torre**: el desarmador Torx T20 (paso `cpu`).
- **Las fechas**: `revisado` y `armado_revisado` dicen 2026-12-10 en los dos equipos (la Jetson no tenía `armado_revisado`). Cada hecho nuevo o corregido trae su `revisado`.
- **Las pruebas**: `tools/prueba.mjs` suma 23 en el bloque «fase 5». Revisan:
  - que todo paso traiga `manual` con documento y página, o `sin_manual`;
  - que los manuales tengan dirección y fecha de hoy;
  - que el hecho de cada paso exista;
  - las fechas;
  - que los 35 pasos sin JavaScript enlacen su manual y que la hoja lo imprima, en los dos idiomas;
  - lo corregido (disipador, CPU, Nexus+ 2, adaptador, riel, USB, Jetson), para que no vuelva;
  - con un paso de mentira, la sección sin «p.», `sin_manual` y la falla de los dos juntos.

**La tabla** (paso, manual, página, si cambió algo)

| Paso | Manual | Página | Qué cambió |
|---|---|---|---|
| **La torre** | | | |
| cpu | ASUS E27563 | 2-1, 2-2 | **Sí.** El sTR5 entra con su marco por unos rieles: se quita la tapa del socket, se cierra el marco de presión y se aprietan 3 tornillos Torx T20 en orden 1-2-3. Antes: «se baja derecho y se cierra el socket», que es de otro socket. El orden y la punta salen de la guía de Lenovo (ThinkStation P8, p. 12-13); la de AMD no se encontró. |
| pasta | Noctua | 2 | **Poco.** «En este paso solo le quitas esa tapa» (la pasta ya viene puesta; la fase 1 lo había corregido). |
| disipador | Noctua | 1, 2 | **Sí.** Se le quitan los ventiladores para llegar a los tornillos, que entran en las roscas del socket: 3 vueltas y otra ronda, máx. 0.6 N·m. **En esta tarjeta solo va en horizontal, soplando hacia arriba** (lista de compatibilidad de Noctua). Antes decía «del frente hacia atrás». También cambiaron las fichas del disipador y de los ventiladores. |
| ram | ASUS | 2-3 | **Poco.** Un solo seguro, en un extremo; se toma por las orillas (Kingston). |
| disco | ASUS | 2-4–2-12 | **Sí.** El M.2_1 tiene su disipador chico; M.2_2 a M.2_4 van bajo el grande, con su cable a M.2_FAN. Q-Latch en el sentido del reloj; quitar la película de los pads. Los tornillos no vienen con el disco (Samsung, p. 5 y 14). |
| madre | ASUS | 2-13 | **Sí.** La placa de I/O ya viene puesta; 10 tornillos sin apretar de más; los postes con la llave del gabinete (Fractal, p. 18). |
| fuente | Seasonic | 3, 4 | **Sí.** El ventilador: en modo híbrido, hacia arriba; en normal da igual, pero no hacia abajo si el piso no ventila. Antes: «mirando al filtro del piso». El marco del gabinete lleva 4 tornillos (Fractal, p. 14). |
| gpu1 | NVIDIA, guía rápida | 6–10 | **Sí.** Ocupa dos ranuras: se quitan **las dos** tapas y se empuja con suavidad. |
| gpu2 | ASUS | 1-8 | **Sí.** Se nombra la ranura (PCIEX16(G5)_5). Un «ojo» dice que la separación es elección de la página: ASUS solo recomienda ranuras para 3 y 4 tarjetas. |
| atx24 | ASUS | 1-11 | No. |
| eps1 | ASUS | 1-11, 2-14 | **Un «ojo».** Al lado están PCIE_CPU_12V_1 y _2, con forma de PCIe, para dos fuentes (2-15): ahí un PCIe sí entra. |
| eps2 | ASUS | 2-14 | **Poco.** Nombra los dos (CPU_12V(1)_1 y (2)_1). El manual los dibuja conectados, pero no dice con palabras que sean obligatorios. |
| pcie8a | ASUS | 1-7, 1-11 | **Un «ojo».** Con una fuente y los dos PCIE_8P conectados, ASUS pide una fuente de un solo riel (2-14); la TX-1600 tiene 1 (Hardware Busters). |
| pcie8b | ASUS | 1-2, 1-11 | **Sí.** No está «justo debajo»: el ATX de 24 pines queda entre los dos. |
| gpu1_12v | NVIDIA, guía rápida | 10–12 | **Un «ojo».** NVIDIA pide usar solo su adaptador, con dos PCIe de 8 pines. La escena sigue con el cable 12V-2x6 de la fuente. |
| gpu2_12v | NVIDIA, guía rápida | 10–12 | **Un «ojo».** Igual que el de la GPU 1. |
| cpu_fan | ASUS | 1-10 | No. |
| cha_fan | Fractal | 20 | **Sí.** Los 3 ventiladores van al concentrador Nexus+ 2 (con corriente por SATA) y de él sale un solo cable a un CHA_FAN. Antes: cada uno a su CHA_FAN. También cambió la ficha del cable. |
| f_panel | ASUS | 1-20 | **Poco.** Los conectores del gabinete son POWER SW, POWER LED y Reset (Fractal, p. 19); el pin es PWR_BTN. |
| usb3 | ASUS | 1-13 | **Poco.** Nombra U5G_89; ya no dice «azules». Un «ojo» avisa del cable USB 2.0 que la escena no dibuja. |
| usbc | ASUS | 1-13 | **Poco.** Nombra U20G_C7. |
| audio | ASUS | 1-15 | **Poco.** Nombra F_AUDIO. |
| red10g | ASUS | 1-24 | No. |
| red_bmc | ASUS | 1-24 | **Un «ojo».** DM_IP_FIX fija el BMC en 10.10.10.10 (1-15). |
| corriente | Seasonic | 6 | **Sí.** Contacto con tierra, la fuente nunca se abre (manual de la Noctua Edition); interruptor en I. El hecho `fuente_entrada` decía «C19» de la fuente: la entrada es C20 y el cable trae C19. Lo del BMC (~1 min, 1-22) se confirmó. |
| **La Jetson** | | | |
| modulo | NVIDIA, guía | How-to Guides | **Un «ojo».** El paso 1 de NVIDIA: prenderla una vez antes de instalar y oprimir Esc para leer la versión del firmware. Que el kit ya trae el módulo puesto no está escrito, solo se entiende (queda dicho en la nota de `kit_sodimm`). |
| disipador | NVIDIA, guía | How-to Guides | No. |
| ventilador | Especificación de la tarjeta | 5 | **Poco.** El conector se llama J13, de 4 pines. |
| nvme | Especificación de la tarjeta | Fig. 1-5 | **Poco.** Que va por abajo lo dice la especificación, no la guía. Solo discos de una cara. |
| microsd | NVIDIA, guía | Quick Start | **Sí.** Ya no dice «puedes poner las dos» (la guía no lo dice). Ahora: si pones las dos, el instalador te pregunta en cuál. |
| video | NVIDIA, guía | Hardware Layout | **Poco.** El adaptador puede ser pasivo o activo; la lista de hardware de NVIDIA pone uno activo. |
| teclado_usb | NVIDIA, guía | Quick Start | No. |
| memoria | NVIDIA, guía | Quick Start | No. |
| red | NVIDIA, guía | Hardware Layout | No. La red no está en la lista para conectar de NVIDIA: que sea opcional es correcto. |
| corriente | NVIDIA, guía | Quick Start | **Poco.** `kit_auto`: «de fábrica se prende sola». Antes: «no tiene botón que oprimir»; un puente (J14) puede cambiarlo. `kit_dc` cita ahora la distribución del hardware, que es donde está la medida. |

**Decisiones tomadas sin el dueño**

1. **El cable de las GPUs**: NVIDIA pide su adaptador. La escena sigue con el cable 12V-2x6 nativo de la fuente, y un «ojo» lo dice; cambiar la escena es trabajo de la rama de los gráficos 3D. La fuente trae 6 PCIe de 8 pines, que alcanzan justo: 4 para los dos adaptadores y 2 para los PCIE_8P.
2. **El Torx T20 y el orden 1-2-3 salen de Lenovo**, de su guía del CPU de la ThinkStation P8, que lista el mismo 9975WX. No hay documento de AMD ni de ASUS que lo diga, y el texto lo explica. «Si viene en la caja del CPU no se pudo confirmar».
3. **Un solo manual por paso**: el que más dice de ese paso. Los otros documentos van como fuentes en los hechos del paso.
4. **Manuales sin número de página** (las guías de NVIDIA y de Seasonic): se cuenta la página del PDF. En la Jetson se nombra la sección de la guía web.
5. **La guía de Seasonic es una copia**: la de trovaprezzi.it, rotulada «Prime TX 1600W». seasonic.com bloquea la lectura automática y el enlace de Noctua al manual de la TX-1600 dio error. Su nota lo dice.
6. **No se agregó un paso para el cable USB 2.0 del gabinete** ni para el SATA del Nexus+ 2, porque eso es escena 3D. Los dos quedan dichos en el texto.
7. **El orden no cambió.** El capítulo 2 de ASUS (CPU → disipador → RAM → M.2 → tarjeta al gabinete) y la lista de NVIDIA (almacenamiento, monitor, teclado, memoria USB, corriente al final) no lo contradicen.

**Pendiente**

1. **Para la rama de los gráficos 3D** (`claude/herramientas-piezas-aaa-c54582`); la fase 5 no tocó la escena. Revisar:
   - que el disipador de la torre sople hacia arriba;
   - que los ventiladores del gabinete vayan a un concentrador (un solo cable a la tarjeta, más el SATA);
   - el adaptador de NVIDIA en las GPUs;
   - el cable USB 2.0;
   - la pasta que se ve sobre el CPU (pendiente de la fase 1).
2. **La guía de AMD para el socket sTR5** no se encontró: el enlace viejo de AMD redirige a la página de drivers. Tampoco se confirmó si el Torx T20 viene en la caja del CPU.
3. **El USB-C del Define 7 XL**: la página del producto dice 20 Gb/s y la guía de usuario rotula «USB 3.1 Gen2» (10 Gb/s). Se dejó 20, con la nota.
4. `fan_primero` (Jetson) cita una página archivada de JetPack 6; la guía actual no tiene una equivalente a la vista.
5. Los pasos que hablan como simulador («Elige cuál…») siguen igual: es la fase 9 (pendiente 1 de la fase 4).

**Lo que no cambió**: `site/motor3d.js`, `site/escena.js`, `vendor/` y las piezas 3D.

## Fase 8: lo que quedó

Hecho y publicado el 2026-12-10: commit `4280161` (con la mezcla de main en `4f440af`), BUILD `98cc39c981a8`. Tu compu ya se arma: 17 pasos con su página del manual, su encendido con las cuatro luces Q-LED, fallas por conector y la tarjeta de video que elegiste en «Córrele un modelo». «Antes de empezar», la lista de piezas, la hoja para imprimir (`/simuladores/tu-compu/hoja/`), la tarjeta de la portada con tiempo y dificultad y el chip «+ ponlo a trabajar» salen solos. Se hizo en una sola parte (no hizo falta partirla).

Antes de publicar, sobre el árbol ya mezclado con main (con la fase 6 adentro): `build.mjs`, `prueba.mjs` (779 bien, 0 mal) e `idiomas.mjs` en verde; `check.mjs` completo: 591 ok y 5 fallas de reloj en páginas que esta fase no toca (los rieles del rack a 375 px, las bandejas del DGX a 1440 px, el reloj de Enchúfalo a 375 px y el escalón de la calculadora), con la máquina a carga 19 por otras sesiones. Corridas solas: Enchúfalo y la calculadora, en verde; los rieles del rack (375 px) y los módulos de red del DGX (1024 px oscuro) fallan igual sobre una copia limpia de main sin esta fase, así que no son de aquí (quedan para quien vea esas escenas). En vivo, con clics de verdad: los 17 pasos y el encendido sano a 375 px en español y a 1024 px en oscuro en inglés; «Córrele un modelo» con la 4090 escribe igual que antes; las dos hojas responden 200.

**Qué hay**

- **`armado` en `content/equipos/tu-compu.json`** (y fuera `sin_armado`): 17 pasos en el orden real. La tarjeta madre se arma afuera, de pie frente al gabinete: CPU, pasta, disipador, RAM (en A2 y B2, o mal: A1 y A2), disco M.2. Luego entra al gabinete; la fuente; la tarjeta de video (en la x16, o mal: en la x4); el ATX de 24 pines, el EPS, la corriente de la tarjeta de video, CPU_FAN, CHA_FAN, el panel del frente, los USB del frente, el monitor y la corriente.
- **El encendido** (`encenderCompu` en `site/armado.js`): sin corriente no pasa nada; sin el ATX no hay 5 V de espera ni PS_ON; sin el cable del panel el botón no hace nada (la tarjeta no trae botón propio); luego PS_ON, PWR_OK y el POST con las cuatro Q-LED (CPU, DRAM, VGA, BOOT). Sin el EPS se queda la luz CPU; sin la corriente de la tarjeta, la luz VGA; sin CPU_FAN, «CPU FAN Error». Arranca con aviso: la RAM en un canal (44.8 contra 89.6 GB/s), la ranura x4 (la cuarta parte del ancho PCIe de esa tarjeta), sin los ventiladores del gabinete y la fuente chica con la 4090 o la 5090. Al arrancar, las luces se apagan (`codigoFin`, nuevo en `site/equipo.js`).
- **La tarjeta de video cambia el armado** (`armado.gpus` y `simuladores.tu-compu.armado.gpus`): el texto de la fuente y de su cable, las fuentes citadas y la fuente buena (RM650e para la 2060 y la 3060, RM850e para la 4090, RM1000e para la 5090, de la tabla de NVIDIA). Con la 2060 y la 3060 la «fuente chica» ya es la buena: no se ofrece como falla. El build manda `num.por_gpu` (los watts del sistema y el ancho PCIe de cada tarjeta, de la caja) y revisa que cada tarjeta de la caja tenga su variante.
- **La escena** (`site/tu-compu.js`): el disipador es pieza aparte con su ventilador (gira con CPU_FAN); la pasta, aparte; cuatro ranuras de RAM con los módulos que toquen; el contacto de la pared (pieza nueva); los conectores de la tarjeta madre donde los pone ASUS (p. 1-2 y 1-3) y las cuatro Q-LED con su etiqueta; los 9 cables. Los de la tarjeta de video se dibujan para cada tarjeta y cada ranura (8 de cada uno) y se ve el que toca, también en «Córrele un modelo» (antes solo había los de la 2060 en la x16). El gabinete trae ahora un ventilador al frente y uno atrás, como dice Corsair (antes eran tres).
- **«Antes de empezar»**: una persona, dificultad baja, de 2 a 3 horas (estimado), un desarmador de cruz (estimado) y una pulsera antiestática; cinco cuidados; cinco manuales.
- **Las pruebas**: `prueba.mjs` suma el bloque «Ármala: Tu compu» (14: el orden real, que cada paso cite su manual, el arranque sano, una falla por conector, los avisos con sus cifras, la fuente según la tarjeta, todas las fallas a la vez con «Arréglalo», los textos en los dos idiomas) y ajusta la portada (6 de 6 con tiempo y 4 chips) y la hoja. `check.mjs --solo compu` arma Tu compu en el navegador a 375 px y 1024 px en oscuro (tocar lo que brilla, fallas, encender, «Arréglalo», volver a recorrer y a correr, y la 4090 pide la RM850e); Tu compu entra a `--solo mano` y `--solo hoja` (17 pasos).

**Decisiones (nadie contestó; lo que recomendaba el plan)**

- **La «fuente chica» es la RM650e**, la más chica de la familia RMe que vende Cyberpuerta: alcanza para la 2060 (500 W) y la 3060 (550 W), no para la 4090 (850 W) ni la 5090 (1000 W).
- **El conector de la RTX 3060 se deja en blanco**, como NVIDIA en su tabla: el texto dice «el que diga el fabricante de tu tarjeta».
- **La pasta va con `sin_manual`**: el manual del AK400 son dibujos y no dice que la trae puesta; lo dice su página de producto (es la fuente del hecho).
- **La luz donde se detiene es aproximada**: ASUS solo dice que se queda prendida la de la pieza que falla. Que sin EPS sea la luz CPU y sin la corriente de la tarjeta la VGA es inferencia, y el texto lo dice («aproximado»).
- **El tiempo y la herramienta son estimados** (`estimado: true`, con su nota): ningún fabricante publica cuánto tarda, y ninguno de los manuales nombra el desarmador con palabras.
- **Las rutas de los cables en 3D son de utilería**: por donde no atraviesan otra pieza; los conectores sí van donde dice ASUS. La tarjeta de 4090 en la ranura x4 tapa los cables de abajo, como en una de verdad.
- **El paso del ATX de 24 pines se puede dejar sin conectar**, para la falla «no prende».

**Lo que no se verificó**

- El artículo de AMD sobre cómo instalar un Ryzen en AM5 (el paso del CPU se apoya en ASUS).
- Cuánta potencia tiene el CPU sin tarjeta de video (iGPU y TDP del Ryzen 5 7600): no se usa en ninguna cuenta.
- Los watts del cable 12V-2x6 de cada RMe: el texto dice solo que el cable trae el conector de 16 pines.
- Que la Corsair CV450 se venda en México (se descartó como «fuente chica» por eso).

**Lo que no cambió**: `site/motor3d.js`, `site/escena.js` y `vendor/`; «Córrele un modelo» y «Recorrerla» siguen con los mismos números.


## Fase 6: lo que quedó

Hecho y publicado el 2026-12-10 en dos commits: `6b3d41c` (BUILD `294cf9379357`) con los 32 pasos y `aefca88`, mezclado con main en `830d5a1` (BUILD `67a5963846cd`, que ya trae la fase 8) con lo que salió del manual del chasis al final, cuando se volvió a poder bajar. Los 32 pasos del servidor de rack citan su manual con documento y página o sección, salvo dos que dicen «sin manual a la vista» (la pasta y el disipador: el manual de Noctua existe, pero no se pudo abrir). En la lista sin JavaScript, en «Ármalo» y en la hoja, cada paso enlaza su manual. **Un manual sí cambió el orden**: APC pide enchufar la PDU a la pared al final, ya montada y con lo que alimenta conectado, así que los dos circuitos (`entrada_a`, `entrada_b`) van ahora después de las dos fuentes (`corriente_a`, `corriente_b`).

Las pruebas:
- **Primer commit**: `build.mjs`, `prueba.mjs` (763 bien) y `check.mjs` completo (578 ok), todo en verde.
- **Segundo commit**, sobre el árbol ya mezclado con la fase 8: `prueba.mjs` da 781 bien. `check.mjs` completo da 592 ok y 4 fallas, ninguna de esta fase:
  - **La calculadora** («el escalón no cambió con 4000 personas»): falla igual en main limpio. Se probó con un build de `origin/main` sin este commit, dos veces cada uno; main limpio falló más.
  - **El reloj de Enchúfalo y el ancho de `/en/simuladores/tu-compu/` a 375 px**: son pasajeros. El segundo ya lo había sido en la fase 4.
  - **Los rieles del rack y el DGX**: fallaron en otras corridas y pasaron en esta. Según la fase 8, también fallan en un main limpio, y el DGX falló igual contra el sitio en vivo.
  - **La causa probable es la carga**: la máquina estaba en 12–18 de carga, con unos 39 Chrome sin ventana de otras sesiones corriendo pruebas al mismo tiempo.

La revisión en vivo se hizo dos veces, con el BUILD `294cf9379357` y con el `67a5963846cd`:
- **`check.mjs --solo mano`, `--solo rack` y `--solo hoja`** contra armaservidor.trueml.app, con una copia temporal que apunta ahí: 93 ok cada vez. Cubre los simuladores de «Ármalo a mano» en los dos idiomas, a 375 px, 1024 px en oscuro y 1440 px, y las hojas impresas en carta.
- **El HTML sin JavaScript, con `curl`**: los 32 pasos con su línea de manual en `/` y `/en/` y en sus dos hojas, y «Antes de empezar» con la compatibilidad antes de la lista de compras, en los dos idiomas.
- **Los 8 enlaces a manuales abren**:
  - 7 dan el PDF a `curl`;
  - la hoja de la fuente en store.supermicro.com le da 403 a `curl`, pero abre con una petición normal (200, PDF).

**El hueco de la compatibilidad, otra vez: sigue sin fuente.** Se volvió a buscar el 2026-12-10:
- la página del chasis y su lista de tarjetas compatibles (M12SWA-TF, X12SPA-TF, X12DPG-QT6, X13SWA-TF y X13SRA-TF, todas de Supermicro; ninguna EEB ni de otra marca);
- el manual de ASUS (p. 2-13: 10 tornillos en los círculos del dibujo, sin nombrar chasis);
- el buscador y los foros.

Nada publicado dice que la ASUS atornille en el SC747. Por eso «Antes de empezar» lo dice ahora **como su primer cuidado**, antes de la lista de compras: «Antes de comprar: nadie confirma que la tarjeta quepa en el chasis». También dice que el panel del frente no cuadra (el cable plano de 16 hilos de Supermicro contra el F_PANEL de ASUS) y pide confirmarlo por escrito con el integrador, o elegir una tarjeta de la lista de Supermicro. La línea de la dificultad remite a él y la de la lista de compras también. El paso `madre` lo repite en su «ojo».

**Qué hay**

- **`manual` en 30 pasos y `sin_manual` en 2** (la pasta y el disipador).
- **Los manuales de «Antes de empezar»: 8.**
  1. Supermicro SC747.
  2. ASUS E27563, 4.ª edición, como en la torre. La fase 6 leyó completa la 1.ª edición (E22564), que dice lo mismo en la misma página.
  3. Guía rápida de NVIDIA.
  4. Product brief de la Server Edition.
  5. Guía del backplane SAS-747TQ.
  6. Hoja de especificaciones de la PWS-2K04A-1R.
  7. Hoja de seguridad de las PDU de APC (990-3433J, sept. 2026).
  8. Guía ASMB11-iKVM de ASUS.
- **22 hechos nuevos** con fuente y `revisado` 2026-12-10.
  - 14 son copia de los de la torre, iguales en valor porque el build compara los hechos con el mismo id: el marco del CPU, el Torx T20 de Lenovo, la RAM de Kingston, los disipadores y el Q-Latch del M.2, los 10 tornillos, la tarjeta de NVIDIA y su adaptador, las ranuras de ASUS, los PCIE_CPU_12V, los dos EPS, DM_IP_FIX, la orientación de Noctua y la guía de NVIDIA.
  - Los demás son del rack:
    - `chasis_madres`;
    - `asus_fpanel`;
    - `fuente_conector`;
    - `backplane_ventiladores`;
    - `asmb_lan` y `asmb_clave`;
    - `apc_al_final` y `apc_circuito`;
    - los 5 `manual_*` nuevos;
    - del manual del chasis, al final: `sc747_ventiladores_corriente` (p. 10 y 78) y `sc747_panel_dividido` (p. 80).
  - Todos van traducidos en `en-datos.json`.
- **Cambiaron**: `manual_asus` (a E27563), `manual_sc747` (su nota dice qué leyó la fase 2 y qué páginas confirmó la 6), `chasis_madre`, `chasis_panel_cable`, `chasis_ventiladores` y `sc747_desconectar` (sus notas). Las fechas: `revisado` 2026-12-10 y `armado_revisado` nuevo (lo de la fase B quedó dentro).
- **Las pruebas**: `tools/prueba.mjs` suma 15 en el bloque «fase 6». Revisan:
  - que los 32 pasos tengan su manual, o `sin_manual` solo en la pasta y el disipador;
  - los 8 manuales con dirección y fecha;
  - que el hecho de cada paso exista y sea de ese paso;
  - las fechas;
  - que los pasos sin JavaScript enlacen su manual y que la hoja lo imprima, en los dos idiomas;
  - que la compatibilidad sea el primer cuidado y salga antes de la lista;
  - el orden nuevo de APC;
  - lo corregido, para que no vuelva;
  - las páginas del SC747 (23, 24, 25, 30, 52) y que ningún texto diga ya que su manual no se pudo leer.

**La tabla** (paso, manual, página o sección, si cambió algo)

| # | Paso | Manual | Página | Qué cambió |
|---|---|---|---|---|
| 1 | riel_fuera | SC747 | 24 | No (la fase 2 ya lo citaba). La guía de los rieles MCP-290-00059-0B no está publicada: la página de Supermicro da 404 y no se encontró en otro lado. El rango del fondo sigue saliendo de PB Tech. |
| 2 | riel_dentro | SC747 | 23 | No. |
| 3 | cpu | ASUS | 2-1, 2-2 | **Sí**, como en la torre: el marco del sTR5 por sus rieles, la tapa, el marco de presión y 3 tornillos Torx T20 en orden 1-2-3 (Lenovo). Antes: «se baja derecho y se cierra el socket». |
| 4 | pasta | *sin manual* | — | **Poco.** Ya no dice «en el centro»; un «ojo» dice que el manual de Noctua no se pudo abrir y que, si el disipador ya trae pasta, no se pone más. |
| 5 | disipador | *sin manual* | — | **Sí.** Ya no promete que el aire vaya «del frente hacia atrás». Un «ojo» dice que el de la torre, según Noctua, en esta tarjeta solo va soplando hacia arriba de la tarjeta; si el de 4U va igual, en el chasis acostado soplaría de lado. Hay que preguntarle a Noctua. |
| 6 | ram | ASUS | 2-3 | **Poco.** Kingston: por las orillas, hasta que el seguro cierra solo. |
| 7 | disco | ASUS | 2-4–2-12 | **Sí**, como en la torre: el M.2_1 con su disipador chico, los otros bajo el grande con su cable; Q-Latch. |
| 8 | madre | ASUS | 2-13 | **Sí.** Los 10 tornillos sin apretar de más y la placa de I/O ya puesta. El «ojo» remite al primer cuidado. Ya no dice «los puertos salen por su hueco». |
| 9 | gpu1 | NVIDIA, guía rápida | 6–10 | **Poco.** Dos ranuras, las dos tapas, con suavidad. |
| 10 | gpu2 | ASUS | 1-8 | **Un «ojo»**: la separación la eligió la página; ASUS no da una recomendación para 2 tarjetas. |
| 11 | fuente1 | Hoja de la PWS-2K04A-1R | 1 | **Sí.** Ya no dice «un clic cuando la palanca verde la asegura» (sin fuente). Ahora: se conecta a la PDB con su orilla de contactos «gold finger» de 27 pares. |
| 12 | fuente2 | Hoja de la PWS-2K04A-1R | 1 | **Poco.** Se quitó una frase repetida. |
| 13 | atx24 | ASUS | 1-11 | No. |
| 14 | eps1 | ASUS | 1-11, 2-14 | **Un «ojo»**: PCIE_CPU_12V_1 y _2 no se usan aquí; las dos fuentes llegan juntas por la PDB. |
| 15 | eps2 | ASUS | 2-14 | **Poco.** Nombra CPU_12V(1)_1 y (2)_1. |
| 16 | gpu1_12v | NVIDIA, guía rápida | 5, 10–12 | **Poco.** El adaptador es el de la caja de la Max-Q (p. 5) y NVIDIA pide usar solo ese. Aquí el rack ya iba con adaptador: coincide con NVIDIA. |
| 17 | gpu2_12v | NVIDIA, guía rápida | 5, 10–12 | **Poco.** Igual. |
| 18 | bp_corriente | Guía del backplane | 2-3 | No: dos conectores de 4 pines (JP66 y JP68 en la tabla; la lista de la p. 2-1 los llama JP10 y JP13). |
| 19 | ventiladores | SC747 | 52 | No. La p. 52 («System Fans»): seis ventiladores, cuatro a la mitad y dos atrás, todos hot-swap. |
| 20 | ventiladores_atras | Product brief de la Server Edition | 12 | **Un «ojo»**: con las pasivas no son opcionales; NVIDIA pide un flujo mínimo aun en reposo. |
| 21 | cpu_fan | ASUS | 1-10 | No. |
| 22 | cha_fan | ASUS | 1-11 | **Un «ojo» nuevo**: el manual del chasis dice que los ventiladores se alimentan de la tarjeta madre con conectores de 4 pines, con extensiones en la caja (p. 10 y 78); el backplane también trae 3 conectores con alarma (p. 2-3 y 2-5). Cuál conviene con la ASUS no está publicado. |
| 23 | cha_fan_atras | ASUS | 1-11 | No. |
| 24 | f_panel | ASUS | 1-20 | **Poco.** Dice qué lleva F_PANEL (PLED, HDLED, PWRBTN, RESET). El «ojo»: el manual del chasis da un cable dividido, CBL-0068L, para tarjetas con otro conector (p. 80); nadie dice que sirva para el F_PANEL de la ASUS. |
| 25 | tapa | SC747 | 30 | No (antes citaba la sección; ahora la página). |
| 26 | al_rack | SC747 | 25 | No (ahora con su hecho, `sc747_estabilidad`). |
| 27 | corriente_a | Hoja de la PWS-2K04A-1R | 1 | **Sí, de lugar**: va antes de los circuitos. Ahora presenta las PDU y dice que todavía no van a la pared. |
| 28 | corriente_b | Hoja de la PWS-2K04A-1R | 1 | **De lugar.** |
| 29 | entrada_a | Hoja de seguridad de APC | 1 | **Sí, de lugar.** Va después de las fuentes: APC pide enchufar la PDU ya montada y con todo conectado. Un «ojo»: un circuito dedicado de un solo contacto, con un breaker del mismo amperaje que la PDU. |
| 30 | entrada_b | Hoja de seguridad de APC | 1 | **De lugar.** |
| 31 | red10g | ASUS | 1-24 | No. |
| 32 | red_bmc | Guía ASMB11-iKVM | 2-2 | **Un «ojo»**: el puerto DM_LAN1, DM_IP_FIX (10.10.10.10) y cambiar las contraseñas de fábrica (3-2). |

**Decisiones tomadas sin el dueño**

1. **El orden cambió por APC.** «Connect the Rack PDU power cord to the utility power outlet after the Rack PDU is properly mounted to the rack enclosure and all load and signal connections are made» (990-3433J, p. 1). Los pasos de los circuitos pasaron después de los de las fuentes.
   - «Signal connections» se leyó como las conexiones de la propia PDU, no la red del servidor. Por eso la red y el BMC siguen al final, y `red_bmc` sigue siendo el último paso.
   - La lógica de las fallas y del encendido no depende del orden. Las pruebas del rack siguen verdes.
   - «Conéctalo», de «Enchúfalo», tiene el mismo orden de antes (las PDU a la pared antes que las fuentes). Es de la fase 7.
2. **El manual del chasis SC747 se pudo volver a bajar al final, y se usó.** Durante la fase, la descarga automática daba «Access Denied» y no se usaron rodeos; los pasos se publicaron con las páginas que la fase 2 leyó en el navegador y la sección «System Fans» tomada del índice. Al revisar los enlaces en vivo, una descarga normal (sin cambiar nada) devolvió el PDF, así que se leyó y se hizo un segundo commit:
   - se confirmaron las páginas 23, 24 y 25, y la tapa y los ventiladores pasaron de nombre de sección a página (30 y 52);
   - salieron dos hechos nuevos: los ventiladores se alimentan de la tarjeta (p. 10) y hay un cable dividido para el panel (p. 80). Esto corrigió una nota que decía que ningún fabricante publicaba ese adaptador: Supermicro publica uno, aunque nadie dice que sirva para la ASUS;
   - los cuatro textos que decían «el manual del chasis no se pudo leer» ahora dicen lo que el manual sí dice y lo que no;
   - el manual tampoco cierra el hueco: para la tarjeta solo dice comparar los agujeros con los del chasis y poner o quitar postes (p. 45).
3. **El manual del disipador Noctua NH-D9 TR5-SP6 4U no se pudo abrir.**
   - noctua.at contesta 429 o una «Vercel Security Checkpoint» que pide JavaScript. Lo mismo su lista de compatibilidad, y cdn.noctua.at no lo tiene.
   - Por eso la pasta y el disipador dicen «sin manual a la vista» y su «ojo» explica por qué.
   - El buscador dice que el kit trae los soportes NM-AFB11 ya puestos y la herramienta NM-SMT3; no se usó porque no se leyó en el documento.
4. **La orientación del disipador se marcó como dudosa, sin cambiar la escena.** El aviso sale de la lista de Noctua para el de la torre en esta tarjeta («solo en horizontal, soplando hacia arriba de la tarjeta»). La escena es trabajo de la rama de los gráficos 3D.
5. **Los hechos copiados de la torre se dejaron idénticos**, porque `build.mjs` falla si el mismo id dice otra cosa. Por eso `nvidia_gpu_instalar` dice «se atornilla al gabinete» también en el rack.
6. **El documento de la fuente es su hoja de especificaciones.** No se encontró un manual de instalación aparte: cómo entra y sale la fuente está en el manual del chasis (cap. 4.8, p. 57). Esa hoja contesta 403 a `curl`, pero abre con una petición normal (200, PDF).
7. **La PDU cita su hoja de seguridad**, que vale para toda la serie AP8xxx. La hoja de datos de la AP8841 dice que su guía de instalación viene en la caja; esa guía no está en línea (lo que se encontró como «user guide 990-6391K» son notas de versión).
8. **Un manual por paso**, como en la fase 5. Los otros documentos van como fuentes en los hechos del paso.

**Pendiente**

1. **Que la ASUS atornille en el SC747**: sigue sin fuente. Si alguien lo confirma (el integrador, Supermicro o ASUS), se cambia el primer cuidado. Si no, la salida que propone la página es una tarjeta de la lista de Supermicro (la M12SWA-TF es Threadripper PRO), aunque eso cambiaría las piezas de la torre y del rack.
2. **El manual del SC747**: ya se leyó. Lo que sigue sin respuesta: si los ventiladores de la pared van mejor a la tarjeta (lo que dice el manual) o a los 3 conectores del backplane, y si el cable dividido CBL-0068L llega a cada pin del F_PANEL de la ASUS.
3. **El manual del NH-D9 TR5-SP6 4U y su lista de compatibilidad con la WRX90E**:
   - si trae la pasta puesta;
   - el orden y la fuerza de los tornillos;
   - y sobre todo hacia dónde sopla en esta tarjeta. Si sopla de lado, la escena y el texto tienen que decirlo, y puede que no convenga en este chasis.
4. **Para la rama de los gráficos 3D** (`claude/herramientas-piezas-aaa-c54582`):
   - la orientación del disipador del rack (pendiente 3);
   - que la escena siga mostrando las PDU conectadas a la pared antes que las fuentes, si es que lo muestra (el orden de los pasos ya cambió; la escena no se tocó).
5. **La guía de los rieles MCP-290-00059-0B**: no está publicada. El rango del fondo sigue siendo de un revendedor.
6. **«Conéctalo» (fase 7)**: la misma regla de APC aplica a su orden (PDU a la pared al final).
7. **La nota de la escena del rack** (`rack.json`, la de los milímetros) todavía dice «el manual del chasis no se pudo leer el 2026-12-03». Era cierto ese día; ahora debería decir que el manual no trae un mapa para la ASUS. No se tocó porque es de la escena.
8. **Las pruebas que fallan sin cambios**: la calculadora («el escalón no cambió con 4000 personas») falla en main limpio, y los rieles del rack y el DGX fallan a ratos. Hay que ver si es por la carga o por la fase 8.

**Lo que no cambió**: `site/motor3d.js`, `site/escena.js`, `vendor/` y las piezas 3D.

## Fase 7: lo que quedó

Hecho y publicado el 2026-12-10 en el commit `b3865ca` (BUILD `a3cd17de6f2d`). Los 27 pasos (16 de Enchúfalo y 11 de Visión) citan su manual con documento y página, sección o artículo; ninguno usa «sin manual a la vista». Los 6 pasos del electricista citan su artículo de la NOM-001-SEDE-2012 y su texto trae lo que el artículo dice. En la lista sin JavaScript, en «Conéctalo» / «Ármala» y en la hoja, cada paso enlaza su manual. **Un manual cambió el orden de Enchúfalo**: APC pide enchufar la PDU a la pared al final (990-3433J, p. 1), así que «La PDU A a su contacto» y «La PDU B a su contacto» van ahora después de las dos fuentes, como en el rack desde la fase 6.

Las pruebas:
- **`build.mjs`**: verde (62 páginas, BUILD `a3cd17de6f2d`).
- **`prueba.mjs`**: 804 bien, 0 mal (23 nuevas en el bloque «fase 7»). La de «el orden real» de Enchúfalo se actualizó con la fuente en el mensaje.
- **`idiomas.mjs`**: el inglés cuadra con el español.
- **`check.mjs` completo**: 2 fallas, las dos en la escena 3D de **La Torre** («el disipador no se ve en la vista de la tarjeta» a 375 px y «tocar la escena: El gabinete» a 1024 px en oscuro). Esta fase no toca La Torre ni la escena; la primera se repitió con `--solo torre`, la segunda no. Vienen de main (la escena de La Torre la cambió la rama de los gráficos 3D). Con `--solo enchufalo` (13 ok), `--solo vision` (6 ok), `--solo mano` (36 ok) y `--solo hoja` (60 ok), todo verde. La máquina estaba en 10–12 de carga.

La revisión en vivo, con el BUILD `a3cd17de6f2d`:
- **`check.mjs --solo enchufalo`, `--solo vision`, `--solo mano` y `--solo hoja`** contra armaservidor.trueml.app, con una copia temporal que apunta ahí: 13, 6, 36 y 60 ok, 0 mal. Cubre los dos idiomas, 375 px, 1024 px en oscuro, 1440 px y las hojas impresas.
- **El HTML sin JavaScript, con `curl`**: Enchúfalo trae 12 líneas de manual (el camino de 220 V) en `/` y `/en/` y en sus dos hojas; Visión, 11. El artículo 240-15(b) sale en Enchúfalo y «160 Mbps» en Visión.
- **En el navegador, a 375 px**: Enchúfalo sin desborde, la lista en el orden nuevo, y «Conéctalo» arranca en el breaker con «Manual: NOM-001-SEDE-2012…, Art. 100, 240-15(b)» y el aviso de APC.
- **Los 10 documentos abren**:
  - 8 contestan 200 a `curl` (DOF 5280607 y 5280611, boletín QO, APC 990-3433J, guía de TP-Link, guía rápida de Hikvision, manual del NVR, guía de NVIDIA);
  - los dos de Supermicro (hoja de la PWS-2K04A-1R y manual del SC747) contestan 403 a `curl`, pero abren en el navegador (200, PDF).

**Qué hay**

- **Enchúfalo** (`content/equipos/enchufalo.json`):
  - `manual` en los 16 pasos. `mano.manuales` = 5: la NOM (DOF 5280607), la NOM en su parte del capítulo 4 (DOF 5280611, artículos 400 y 406), el boletín del breaker QO de Square D (40269-469-02), la hoja de seguridad de las PDU de APC (990-3433J) y la hoja de la fuente PWS-2K04A-1R.
  - **Hechos nuevos**: `manual_nom_400`, `manual_qo`, `qo_personal` (el QO «solo lo instala personal eléctrico calificado»), `apc_breaker` (para la L6-20P, un breaker de 20 A de dos polos, tabla de la p. 1), `apc_vertical` (una PDU 0U va de pie, en un rack de TI). Copiados del rack, idénticos: `manual_apc`, `manual_fuente`, `apc_al_final`, `apc_circuito`.
  - `manual_apc` dejó de ser la «guía» 990-6391 (eran notas de versión) y es la hoja de seguridad, como en el rack.
- **Visión** (`content/equipos/vision.json`):
  - `manual` en los 11 pasos. `mano.manuales` = 5: guía rápida de la cámara Hikvision (UD40284B), guía de instalación de los switches de rack de TP-Link (documento 111310), manual del NVR Hikvision (UD43002B, 5.05.330), guía de NVIDIA de la Jetson Orin Nano y el manual del chasis SC747.
  - **12 hechos nuevos**: `hik_sin_corriente`, `manual_tplink`, `tplink_herramientas`, `tplink_rack`, `tplink_apagado`, `tplink_sfp`, `manual_nvr`, `nvr_fijo`, `nvr_disco`, `nvr_segmento`, `sc747_tarjetas`, `sc747_discos`. `content/simuladores/vision.json` toma `manual_jetson`, `kit_dc` y `sc747_estabilidad` de los otros equipos.
  - **Cambió un número**: el NVR de 16 canales recibe **160 Mbps**, no 192 (ficha del 2026-10-08; la de febrero decía 192). La del de 32 canales también es nueva (2026-10-12) y dice lo mismo que antes.
  - Las herramientas: el desarmador y la pulsera antiestática ahora citan también la guía de TP-Link (ninguno viene en la caja), y el desarmador sirve para el switch y las GPU.
- **Los textos**, en `es.json` y `en.json`: cada paso nuevo o corregido trae el dato de su manual entre llaves (por ejemplo `{nom_240_15}`, `{apc_al_final}`, `{tplink_apagado}`). La entrada de «Conéctalo» ahora dice el orden de APC.
- **Las fechas**: `revisado` 2026-12-10 y `armado_revisado` nuevo en los dos equipos (lo anterior quedó después de «Antes:»).
- **`tools/mano.mjs`**: `pagina` acepta paréntesis, para los artículos («Art. 240-15(b)»).
- **Las pruebas** (`tools/prueba.mjs`, bloque «fase 7», 23 nuevas) revisan:
  - que los 27 pasos tengan su manual, con documento y página, y ninguno `sin_manual`;
  - los 10 manuales con dirección https y la fecha de lectura;
  - que el hecho de cada paso exista, tenga fuente y sea de ese paso;
  - las fechas de los dos equipos;
  - que los pasos sin JavaScript enlacen su manual y que la hoja lo imprima, en los dos idiomas;
  - que los 6 pasos del electricista citen «Art. …» de la NOM en el DOF, y que su texto traiga el dato de ese artículo, en los dos idiomas;
  - que ninguno de los 16 pasos de Enchúfalo use un verbo de instalación eléctrica (la lista `VETADAS`), en los dos idiomas;
  - el orden nuevo de APC, la hoja 990-3433J en lugar de 990-6391, los 160 Mbps del NVR y los datos nuevos de Visión.

**La tabla** (paso, manual, página, sección o artículo, qué cambió)

| # | Paso | Manual | Página | Qué cambió |
|---|---|---|---|---|
| 1 | breaker_a | NOM-001-SEDE-2012 | Art. 100, 240-15(b) | **Un «ojo»**: APC pide para la L6-20P un breaker de 20 A de dos polos, y Square D dice que el QO lo instala solo personal calificado. |
| 2 | circuito_a | NOM | Art. 240-4(d), 210-19(a)(1) | **Poco**: el margen del 125 % para carga continua (210-19). |
| 3 | contacto_a | NOM | Art. 210-21(b)(1) | **Poco**: APC pide lo mismo para su PDU (circuito dedicado de un solo contacto). |
| 4 | breaker_b | NOM | Art. 100 | **Poco**: la definición de circuito derivado individual. |
| 5 | circuito_b | NOM | Art. 240-4(d) | No. |
| 6 | contacto_b | NOM | Art. 210-21(b)(1) | **Poco**: repite el artículo del A. |
| 7 | pdu_a | APC 990-3433J | 1 | **Poco**: va de pie, sin ocupar unidades. |
| 8 | pdu_b | APC 990-3433J | 1 | No. |
| 9 | corriente_1 | Hoja de la PWS-2K04A-1R | 1 | **Sí**: avisa que la PDU todavía no va a la pared. Ahora es el paso 9 (antes el 11). |
| 10 | corriente_2 | Hoja de la PWS-2K04A-1R | 1 | **Poco**: cada fuente puede sola (N+N). Ahora es el 10 (antes el 12). |
| 11 | entrada_a | APC 990-3433J | 1 | **Sí**: «al último, como pide APC». Ahora es el 11 (antes el 9). |
| 12 | entrada_b | APC 990-3433J | 1 | **Poco**: el circuito dedicado de APC. Ahora es el 12 (antes el 10). |
| 13 | directo_1 | Hoja de la PWS-2K04A-1R | 1 | **Poco**: la entrada de la fuente. |
| 14 | directo_2 | Hoja de la PWS-2K04A-1R | 1 | **Poco**: cada fuente puede sola. |
| 15 | pared_1 | NOM (cap. 4, DOF 5280611) | Art. 400-7, 400-8 | **Un «ojo»**: un cordón no sustituye al cableado fijo (400-8). |
| 16 | pared_2 | NOM | Art. 210-21(b)(2) | **Poco**: el contacto múltiple y su carga. |
| 17 | camaras | Guía rápida Hikvision UD40284B | 1–7, 10 | **Poco**: el «ojo» suma «sin corriente mientras se instala» (p. 10). |
| 18 | switch | Guía de TP-Link | Rack Installation | **Poco**: tornillos del soporte incluidos, los del rack no; 5–10 cm libres. |
| 19 | poe | Guía de TP-Link | Safety Precautions, Power On | **Sí**: el switch apagado mientras se cablea, y el cable al switch antes que a la pared. |
| 20 | nvr | Manual del NVR UD43002B | p. xi, xii, xxi | **Sí**: fijo en rack o repisa, ventilado, contacto con tierra cerca; los discos sin corriente si no son hot-swap. |
| 21 | nvr_red | Manual del NVR | 6, 23 | **Poco**: la cámara en el mismo segmento de red y activada. |
| 22 | jetson | Guía de NVIDIA | Hardware Layout | **Sí**: su propia fuente de corriente directa, que el gabinete necesita un contacto, y que la guía no dice cómo montarla en un gabinete. |
| 23 | jetson_red | Guía de NVIDIA | Hardware Layout | No. |
| 24 | servidor | SC747 | 25 | **Poco**: el rack estable antes de meterlo. |
| 25 | gpus | SC747 | 48, 49 | **Sí**: apagado y desconectado antes de las tarjetas; la T4 de perfil bajo necesita su soporte de altura completa. |
| 26 | discos | SC747 | 42 | **Poco**: 4 tornillos a la bandeja y adentro hasta que cierra la palanca. |
| 27 | subida | Guía de TP-Link | SFP Port | **Un «ojo»**: si el tramo es largo, por fibra en una de sus 2 ranuras SFP de 1000 Mbps. |

**Decisiones tomadas sin el dueño**

1. **El orden de Enchúfalo cambió por APC**, igual que el del rack en la fase 6: «Connect the Rack PDU power cord to the utility power outlet after the Rack PDU is properly mounted to the rack enclosure and all load and signal connections are made» (990-3433J, p. 1). La prueba de «el orden real» se actualizó con la fuente en el mensaje. Las fallas y el encendido no dependen del orden: las pruebas de «Conéctalo» (`--solo enchufalo`) siguen verdes, y el intento con la L6-30P sigue en su paso. Esto cierra el pendiente 6 de la fase 6.
2. **No se cita el artículo 645 de la NOM.** La hoja de APC lo menciona, pero el 645 solo aplica a cuartos de equipo de TI que cumplen sus requisitos especiales, y el cuarto del despacho no está planteado así. Citarlo haría pensar que sí aplica.
3. **La «guía» 990-6391 de APC eran notas de versión**, como dijo la fase 6. Enchúfalo cita ahora la hoja de seguridad 990-3433J, el mismo hecho que el rack.
4. **Artículos y páginas romanas en `pagina`**: los artículos se escriben «Art. 240-15(b)» y las páginas romanas «p. xi, xii, xxi», porque `avisoPaso` solo antepone «p.» a lo que empieza con número. Por eso `mano.mjs` acepta paréntesis.
5. **El NVR de 16 canales: 160 Mbps.** La ficha nueva de Hikvision (2026-10-08) dice 160 donde la de febrero decía 192. Se cambió el hecho y su `valor_en`; la nota guarda el número viejo. El simulador lee el número del hecho (`build.mjs` arma `nvr.mbps`, y el build da 160), así que la capacidad del NVR de 16 que muestran «Ármala» y las cifras de Visión bajó de 192 a 160 Mbps. Las pruebas de Visión siguen verdes.
6. **El manual del SC747 se reusó** de la descarga de la fase 6 (la descarga automática volvió a dar «Access Denied»; no se usaron rodeos). La página 41 del PDF no se pudo extraer, así que los discos citan solo la p. 42.
7. **Un manual por paso**, como en las fases 5 y 6. Los otros documentos van como fuentes en los hechos del paso (por ejemplo, el boletín QO en el breaker A).
8. **La revisión de los verbos de instalación eléctrica se limitó a Enchúfalo.** En Visión se atornillan cámaras y soportes, que no es instalación eléctrica; la lista `VETADAS` incluye «atornill*» y daría falsos positivos. En inglés, «power strip» (el multicontacto) no cuenta como el verbo «strip».
9. **La Jetson en el gabinete**: la guía de NVIDIA no dice cómo montarla. El texto lo dice así, en vez de inventar un método.

**Pendiente**

1. **La guía de instalación del TL-SG2218P** no se encontró. Visión cita la guía de los switches de rack de TP-Link (documento 111310), que es de la misma familia; si aparece la del modelo, se cambia el documento.
2. **El soporte de altura completa de la T4**: el texto aconseja pedirlo con la tarjeta; no se verificó que NVIDIA o el revendedor lo incluyan.
3. **Cómo montar la Jetson en el gabinete**: sin fuente del fabricante.
4. **La página 41 del manual del SC747** no se pudo leer (el PDF falla al extraerla).
5. **Para la rama de los gráficos 3D**: la escena de Enchúfalo, si muestra las PDU conectadas a la pared antes que las fuentes, ya no cuadra con el orden (la escena no se tocó).
6. **La escena de La Torre** falla en `check.mjs` («el disipador no se ve en la vista de la tarjeta» a 375 px, y a ratos «tocar la escena: El gabinete» a 1024 px). No es de esta fase; viene de main.

**Lo que no cambió**: `site/motor3d.js`, `site/escena.js`, `vendor/` y las piezas 3D.

## Fase 9: lo que quedó

Hecho y publicado el 2026-12-10 en el commit `7fd30a7` (BUILD `1699c8112cbc`). Es la revisión final: se volvieron a abrir las fuentes de los seis equipos (hechos, tiempos, pesos, artículos de norma y páginas de manual), se revisó la claridad y se leyó todo el inglés de `/en/`. Con esta fase el plan queda completo.

**Cómo se hizo.** Cinco agentes leyeron en paralelo, cada uno con las fuentes abiertas ese día:
- uno para la torre;
- uno para el rack;
- uno para la Jetson y Visión;
- uno para Enchúfalo y Tu compu;
- uno para el inglés de las seis páginas, sus hojas y la portada.

Ninguno esquivó un bloqueo: lo que no abrió quedó **por verificar**. Los informes no se pudieron guardar como archivo (el sistema no deja que un subagente escriba reportes). Lo que importa de ellos está aquí.

Las pruebas:
- **`build.mjs`**: verde (62 páginas).
- **`idiomas.mjs`**: el inglés cuadra con el español.
- **`prueba.mjs`**: 824 bien, 0 mal (20 nuevas en el bloque «fase 9»). Dos pruebas viejas se actualizaron con la fuente en el mensaje: las páginas del SC747 y la fecha de `multi_modelo`.
- **`check.mjs` completo**: 589 bien y 7 mal, ninguno de esta fase. Seis son escenas 3D que no se tocaron, con la máquina muy cargada (carga 13 a 15): «Hazle una pregunta» a 768 oscuro y 1024, La Torre a 375 (ya anotada en la fase 7) y «El DGX por dentro» a 375 y 1440. El séptimo es `/en/simuladores/tu-compu/` a 375 px con todo lo plegable abierto (394 px de ancho): el comando `nvidia-smi` del recuadro «Your machine» (`pre.caja__cmd`). Ya pasaba en vivo con el BUILD anterior, `a3cd17de6f2d`.

La revisión en vivo, con el BUILD `1699c8112cbc`: 
- **`check.mjs --solo mano`, `compras`, `hoja` y `compu` contra armaservidor.trueml.app**: 36 + 48 + 60 + 24 = 168 bien, 0 mal.
- **Sin JS (`curl`), en español y en `/en/`**: las seis páginas traen «Antes de empezar», su lista de compras y los mismos avisos del manual que su hoja (25, 30, 10, 12, 11 y 16). Ninguna hoja imprime frases del simulador ni «?.», y la portada enlaza las seis.
- **En el navegador**: el rack a 375 px, sin desborde y con el plano y el Torx; Tu compu en inglés a 1024 px en oscuro; la hoja de la torre en inglés a 1440 px, sin « » y sin «Paso».

### Lo que se corrigió (gravedad alta)

| Equipo | Qué decía | Qué dice la fuente | Qué quedó |
|---|---|---|---|
| torre | Paso `eps1`, «ojo»: a las PCIE_CPU_12V «un cable PCIe sí entra, y no es error» | ASUS E27563, p. 2-15: ahí va el lado PCIe del adaptador que trae la tarjeta, y a ese adaptador, el cable CPU de la fuente | Lo dice así, con «no les conectes un cable PCIe de la fuente» |
| torre | Paso `eps1`, «que»: «prueba meter uno en el lugar del otro, a ver qué pasa» (y salía en la hoja impresa) | ASUS p. 1-11: los conectores entran en una sola posición | «Se parecen, pero no se intercambian; no lo fuerces». La invitación a probar se movió a `sim` |
| rack | «Antes de empezar» no listaba el Torx T20, aunque el paso del CPU lo pide | Lenovo, guía del CPU de la P8, p. 13 | Herramienta `torx` (paso `cpu`), con el texto de la torre |
| rack y Visión | «Al rack, entre dos», con el límite de 25 kg por persona | NOM-036-1-STPS-2018, 8.3 b) 3) I: un equipo de dos carga dos tercios de la suma de sus límites (33 kg; 30 kg si uno es mujer u hombre de más de 45); el II pide equipo auxiliar | Hecho `nom036_equipo`. El cuidado del peso y el paso `al_rack` dicen: si armado pesa más, entre tres o con un elevador, o sacarle antes las fuentes y las GPUs |
| Enchúfalo | La lista ofrecía «o 5-20R a 127 V» y «QO120 o QO220» | La PDU AP8858NA3 trae clavija L6-20P (hoja de datos), que no entra en un 5-20R; a 127 V la escena ni usa PDU | La lista va por el camino de dos fases: `compra_contacto` (NEMA L6-20R) y `compra_breaker` |
| las 6 hojas | Frases del simulador impresas («Prueba dejar uno fuera», «Prueba también conectarla…», «como lo dibuja la escena») | — | A `sim` (que la hoja no imprime) o reescritas; una prueba lo revisa en las 12 hojas |

### Lo que se corrigió (gravedad media)

- **La torre**:
  - El «ojo» de la fuente dice «unos {suma_w} W». Solo lo de las GPUs y el CPU es dato del fabricante (950 W); lo demás es estimado.
  - El marco del socket (torre y rack) ya no habla de un «triángulo dorado», que no sale en ninguna fuente. Ahora dice lo de Lenovo, p. 12: sus orillas entran en unos rieles negros chiquitos y sus pestañas coinciden con las muescas.
  - La GPU ya no «hace clic». NVIDIA, p. 9, solo dice «until it is seated securely».
- **El rack**:
  - **`chasis_peso`**: los 27.22 kg ya traen las fuentes y los ventiladores. El cuidado ya no los suma dos veces, y la nota dice que Supermicro se contradice: la página del SYS-7048GR-TR da 20.9 kg.
  - **El desarmador plano**: el Phillips no es «la única herramienta». El SC747 pide un desarmador plano para las patas (p. 21; herramienta `plano`) y pinzas para el kit de atrás (p. 55; en la nota).
  - **El chasis listo para el rack**: el paso `riel_dentro` tiene un «ojo» con `sc747_a_rack`. Antes de los rieles se quitan las patas y la tapa de plástico, y se gira 90° el módulo de discos. Su tapa horizontal, MCP-210-74703-0B, se compra aparte (p. 20, 21, 32 y 33).
  - **El kit de ventiladores de atrás**: el MCP-320-00046-0N-KIT, que Supermicro pide con GPUs pasivas (p. 54), va en la opción Server Edition de la lista.
  - **Los rieles**: piden 673 a 925 mm entre postes. `riel_fondo` ahora cita el manual del SC747 (p. 17), no al revendedor.
  - **El cable en Y**: el texto dice que es idea de la página, no de un manual.
- **Visión**:
  - El PoE decía «el video sube y la corriente baja», al revés: las cámaras están arriba del gabinete. Ahora: el video va de la cámara al switch y la corriente del switch a la cámara.
  - La estabilidad del rack suma «o el rack atornillado al piso» (SC747, p. 18), y los pasos citan las p. 18 y 25.
  - Además, de esta misma fase (antes del corte):
    - el arnés de la NOM-009 con su dispositivo absorbedor de energía;
    - el uso de la escalera (12.1, 12.3 y 12.4);
    - las medidas del NVR (no es de 19 pulgadas) y su charola;
    - los discos del NVR en la lista;
    - los soportes de la T4;
    - los discos «empresariales» que recomienda Supermicro.
- **La Jetson**: la estática y conectar sin corriente, de la especificación de la tarjeta portadora (cuidado `estatica`, herramienta `pulsera`). El desarmador del NVMe va como **estimado**: NVIDIA no lo nombra.
- **Enchúfalo**:
  - **Dos personas**: la hoja de seguridad de APC pide una «Skilled Person» y «Do not work alone» (cuidado `no_solo`, `mano.personas` = 2).
  - **La caja**: `apc_caja` describía la caja de la AP8841; ahora es la de la AP8858NA3, según su hoja de datos.
  - **La entrada**: `pdu_modelo` dice «entrada de 200 a 240 V (208 V nominal)», no «208 V».
  - **El breaker**: es «especificación», el que acepte tu tablero (Square D, boletín 40269-469-02, p. 2).
- **Tu compu**:
  - **El BMC**: `atx_5vsb` hablaba de un BMC que esta tarjeta no tiene. Sus pasos usan `atx_5vsb_casa` (Wikipedia, ATX: «soft-power»).
  - **El desarmador**: ya no es estimado. ASUS lo nombra (p. 1-14, «Use a Phillips screwdriver») y sirve también en el paso del M.2.
  - **El M.2**: el disipador vuelve a su lugar con sus tornillos (p. 1-15).
  - **La cruz del manual**: es sobre la tapa del socket, que no se quita a mano (p. 1-10 y 1-11).
  - **El cable de la tarjeta**: la guía de la 5090 lo conecta antes de meterla en la ranura (p. 9); la de la 4090, después (`nvidia_cable_antes`, «ojo» del paso `gpu`).
- **Las páginas de manual**:
  - torre: RAM «1-6, 2-3», `eps1` «1-11, 2-15», `red_bmc` «1-15, 1-24»;
  - rack: lo mismo en `ram` y `eps1`, más `tapa` «28, 30» y `al_rack` «18, 25»;
  - Visión: `servidor` «18, 25»;
  - Tu compu: `gpu` «6, 7, 9, 10».
- **De gravedad baja**, en las notas o los valores:
  - `noctua_vueltas`, `ram_modelo` y `ram_gb` (ahora citan la hoja de datos de Kingston);
  - `fuente_modelo` (lo de ATX 3.1 sale de Hardware Busters);
  - `manual_asus` (los nombres que cambiaron entre ediciones);
  - `gpu_enfriado` (sin «por la placa de atrás»);
  - `madre_m2` del rack;
  - `backplane_ventiladores` (45 °C de fábrica, jumper JP25);
  - `fuente_5vsb` (el apéndice del SC747 dice otra cosa);
  - `madre_cha_fan` (o por el BMC);
  - `manual_asmb` (el manual de ASUS no nombra el modelo);
  - `asus_c_panel` (PWRSW);
  - `gab_postes` (p. 2: 18 tornillos y 3 postes);
  - `multi_modelo` (sin «Volteck»);
  - `iec_c13` (macho y hembra, sin contradicción).
- **Un hecho nuevo**: `eth_10g_cat6a` respalda el cable Cat 6A de las listas de la torre y el rack (Wikipedia, 10GBASE-T).

### El inglés (90 hallazgos del agente)

Se corrigieron los 9 de sentido y los 34 rotos. Entre ellos:
- dos restos en español: `nom_240_4d` y «Paso 2», que ahora se traduce con `sitio.mano.secciones`;
- las comillas « » en inglés;
- «Which GPUs?.»: `punto()` en `tools/mano.mjs` ya no agrega punto tras «?», «!» o «.»;
- «(steps 8)»: `sitio.hoja.se_usa_uno` para un solo paso;
- las cadenas de dos puntos en los valores de la Jetson, el rack y Enchúfalo.

De los 47 que solo sonaban raros, se corrigieron unos 15:
- «socket is the CPU's bed»;
- «Treat me to a coffee»;
- «estimate»;
- las frases de la hoja;
- «The two circuits»;
- «You buy it or ask for it»;
- los conteos de ranuras y ventiladores;
- «optional, and required».

Los demás (frases como «asks for it like this:», «counts their turns») **quedan como están**: se entienden, y cambiarlos tocaba decenas de textos sin cambiar nada de sentido.

La regla de `idiomas.mjs` de que los números del español y del inglés cuadren hizo que algunos valores quedaran con cifras («1 DisplayPort 1.2 port», «UHS-1»).

### Decisiones (el dueño dormía; se tomó la recomendación del plan)

1. **El glosario no se tocó.** Es el de IA Privada (`content/datos/glosario.json`, generado por `apps/trueml/sync.mjs`), y agregarle términos es un cambio entre apps. Los términos nuevos se definen en la misma frase donde aparecen («la punta **Torx** es una estrella de seis puntas», «el de punta recta») y se enlazan con `[[ ]]` donde el glosario ya tiene el término.
2. **Lo que no abrió se marca, no se borra.** Si el dato ya estaba respaldado por una fuente secundaria o una lectura anterior, se deja y va en la tabla de abajo.
3. **La lista de Enchúfalo va solo por el camino de dos fases** (el de la PDU). El de 127 V sigue en el simulador, pero no en la lista de compras.
4. **El breaker deja de ser «modelo exacto»**, porque depende del tablero de cada quien.
5. **El cable en Y se queda**, pero dicho como idea de la página.

### Lo que queda «estimado» (con su cuenta en la página)

- Los seis tiempos de armado.
- `suma_w` de la torre, salvo GPUs y CPU.
- El desarmador del NVMe de la Jetson (`jetson_desarmador`).
- Los de fases anteriores, que ya lo dicen.

### Lo que queda por verificar (no abrió el 2026-12-10)

| Qué | Por qué | Mientras tanto |
|---|---|---|
| `noctua_orientacion`, `disipador_modelo`, `disipador_ventiladores` (torre); `disipador_orientacion`, `disipador_modelo`, `disipador_tam` (rack); la herramienta del NH-D9 4U | noctua.at respondió 429 | El manual de cdn.noctua.at sí abrió (torre). LDLC confirma las medidas del NH-D9 4U. La orientación la leyó la fase 5 en la lista de compatibilidad |
| `cpu_modelo`, `cpu_canales`, `cpu_w` (torre y rack); `pc_cpu`, `pc_cpu_caja` (Tu compu) | amd.com no respondió | Las fuentes secundarias dicen lo mismo |
| `conector_ventilador` (los 25 kHz del PWM) | El white paper de Noctua respondió 429 | — |
| `cam_poe`, `cam_modelo` (Visión) | Hikvision respondió 403 | — |
| `qo_mexico`: el QO115 | Su ficha no se abrió (QO120 y QO220 sí) | — |
| `rme_cables`: ¿cables o conectores EPS? | Corsair no lo dice | — |
| ¿Se venden en México? (Tu compu) | El 4000D AIRFLOW no tiene existencias en Cyberpuerta desde marzo (Zegucom, agotado desde 2025) y la TUF B650-PLUS WIFI está agotada. Cyberpuerta vende también la RM1000e de 2023 (CP-9020264-NA, ATX 3.0) | La fila sigue con el modelo. **Antes de los links**, conviene cambiar el gabinete por una especificación (o por otro modelo) y poner los números de parte de 2025 de las RMe (RM650e CP-9020302-NA, RM850e CP-9020296-NA o CP-9020293-NA, RM1000e CP-9020297-NA) |
| Si la ASUS EEB atornilla en el SC747 | Nadie lo publica. El FAQ 31898 de Supermicro respalda el aviso («not all screw holes line up») | Sigue siendo el primer cuidado del rack |

### Para el dueño

- **Las altas de afiliados**: Mercado Libre Afiliados (con RFC y constancia), RunPod y Vast.ai (`docs/plan-afiliados.md`).
- **Los links**: generarlos con `content/compras/pendientes.md` (58 casillas) y pegarlos en el campo `link` de `content/compras/piezas.json`. Es lo único que le falta a la fase de links para los seis simuladores.
- **Antes de pegarlos**, decidir el gabinete y la tarjeta madre de Tu compu: están agotados en las tiendas que se revisaron.

### Para otra sesión (no es de esta fase)

- **El recuadro «Your machine» de Tu compu en inglés** se sale de ancho a 375 px con todo abierto: el `pre.caja__cmd` del comando `nvidia-smi` necesita `overflow-x: auto`, o partir el comando.
- **Las escenas 3D que fallan en `check.mjs`**: La Torre a 375, «El DGX por dentro» y «Hazle una pregunta». Conviene revisarlas con la máquina libre antes de decidir si son de la escena o de la carga.

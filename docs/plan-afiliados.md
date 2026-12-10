# Plan: afiliados de Mercado Libre y referidos de GPU en la nube en Arma tu servidor

Versión 1, del 2026-12-09. Vive en `apps/arma-tu-servidor` (armaservidor.trueml.app).

Lo decidió el usuario el 2026-12-09: **en lugar de cobrar por los simuladores** (el pago único estilo How Its Wired de `docs/plan-simulador-servidores.md` §6), los simuladores siguen **gratis** y la app gana con dos cosas:

1. **Afiliados de Mercado Libre**: links a las piezas que de verdad se pueden comprar, en una lista de compra al final de cada simulador y en el resultado de la calculadora.
2. **Referidos de GPU en la nube** (RunPod y Vast.ai): donde la app ya dice «¿y si lo rentas?».

Se descartaron Amazon México (comisión baja en electrónica, 3 ventas en 180 días o cierran la cuenta, no deja mostrar sus precios a mano), los anuncios (EthicalAds pide unas 50,000 páginas vistas al mes) y, por ahora, la consultoría (el usuario no la quiere en este plan). El pago único queda guardado, no borrado: si algún día hay tráfico, se puede volver a ver.

Marcas en las cifras: **[web]** visto en la web el 2026-12-09 · **[por verificar]** hay que confirmarlo en la cuenta del programa, porque cambia con las campañas.

## 1. Las reglas (no cambian en ninguna fase)

1. **La comisión nunca decide la recomendación.** El motor de la calculadora y los simuladores eligen igual que hoy. Si la nube más barata para una GPU es una que no tiene programa (Nebius, Lambda, AWS), se sigue nombrando esa; el link de referido va **además**, nunca en su lugar.
2. **Se dice siempre.** Cada lista de compra y cada link de referido lleva una línea visible: «Si compras con este link, TrueML gana una comisión; a ti te cuesta lo mismo». Y una página `/afiliados/` explica qué programas hay, cuánto se gana más o menos y por qué la recomendación no cambia.
3. **Sin precios de Mercado Libre en la página.** Los precios de la app siguen siendo los de `gpus.json` y los datos con fecha y fuente. El link dice «Búscala en Mercado Libre», no «a $X». Así no envejece un precio ajeno ni se rompe una regla del programa.
4. **Solo lo que una persona compra de verdad.** DGX, HGX, racks de centro de datos, switches InfiniBand y servidores de 4U no llevan link de compra. Esos se compran a un socio o integrador, y la lista lo dice («esto se cotiza con un integrador»). Lo eléctrico (breakers, contactos, PDU) lleva link, pero con la línea «lo instala un electricista», como ya dicen los simuladores.
5. **Links marcados.** `rel="sponsored noopener"`, que abren en otra pestaña. Nada de rastreo propio: las cifras de clics y ventas se ven en el panel de cada programa.
6. **Que se vean sin JavaScript y sin conexión.** La lista de compra es HTML horneado en el build, como el resto de la página. Sin conexión el link no abre, pero la lista se lee.

## 2. Los programas

| Programa | Qué paga | Cómo se cobra | Lo que pide |
|---|---|---|---|
| **Mercado Libre Afiliados (México)** | Hasta 14 % en ventas aprobadas, según la categoría **[web]**. Blogs dan 10 % en computación por venta directa y la mitad si compran otra cosa **[por verificar]**. Solo cuentan productos nuevos de vendedores con buena reputación **[web]** | A la cuenta de Mercado Pago, cuando pasa de MX$100 y termina la validación de la venta **[web]** | Aprobación del programa, **RFC y constancia de situación fiscal activa** para facturar ante el SAT **[web]**. Los links se generan uno por uno en su generador, con la sesión del usuario |
| **RunPod** | 3 % de lo que gasten en Pods y 5 % en Serverless, los primeros 6 meses, en créditos. Con 25 clientes que pagan, se puede pasar a 10 % en efectivo por 6 meses (vía PartnerStack; el cambio es para siempre) **[web]** | Créditos de RunPod (sirven para las sesiones con GPU pendientes del Dojo y de la RTX 2060) o efectivo en el nivel de afiliado | Una cuenta de RunPod; el link sale del panel |
| **Vast.ai** | 3 % de todo lo que gaste la persona, para siempre **[web]** | Créditos; hasta 75 % se puede retirar en efectivo, pero solo cuando lo ganado pasa de US$855 **[web]** | Una cuenta de Vast.ai. No se permite pagar anuncios con su marca |

Por qué estos dos de nube: la app ya cita a RunPod como la renta más barata que se confirmó (`renta_l40s_min`, `renta_l4_min`, 18 fuentes en `content/`). Vast.ai es el mercado más barato que no está en los datos; entra como «otra opción», con su precio con fecha y fuente o sin precio.

**Fuera, por ahora:** Lambda, CoreWeave y Nebius (se citan en los datos, pero no se revisó si tienen programa) **[por verificar]**. Y el inglés (sección 5).

## 3. Dónde va cada cosa

### La lista de compra («Lo que necesitas para armarla»)

Una sección plegada al final de cada simulador donde se compra algo de verdad, después de «Ármala» y antes de los retos. Cada fila: la pieza (de `content/equipos/<id>.json`, con su nombre `real`), para qué sirve en una línea, y «Búscala en Mercado Libre». Si la pieza depende de lo que eligió la persona (la tarjeta de «Tu compu», el modelo de Mac), salen solo las opciones que tiene puestas.

| Simulador | Piezas con link | Sin link (y qué dice) |
|---|---|---|
| **Tu primera IA en una Jetson** (el 1) | el kit Jetson Orin Nano Super, la microSD, el NVMe, la memoria USB, el teclado, el monitor | — |
| **Tu compu** (el 2) | la tarjeta elegida (RTX 2060, 3060 12 GB, 4090, 5090), la RAM DDR4 o DDR5, el NVMe, la fuente ATX | — |
| **La caja de memoria unificada** (el 3) | Mac mini, Mac Studio, DGX Spark, según la que elegiste **[por verificar: que se vendan nuevas en ML]** | — |
| **La torre** y **La workstation** | la tarjeta (RTX PRO 6000 Max-Q, 5090 o Server Edition), la tarjeta madre, el CPU, la RAM, el disco, la fuente, el gabinete | — |
| **Enchúfalo** y **El cuarto** | breakers Square D QO, contactos L6-20R, la PDU, el UPS, el minisplit, el sensor | todo con «lo instala un electricista» |
| **Visión en tiempo real** | cámaras PoE, switch PoE, NVR, la Jetson | el servidor de 4U: «se cotiza con un integrador» |
| **Servidor de rack**, **del despacho**, **Los 6 casos** | — (los rieles y la PDU sí, si están en ML) | el chasis y las GPUs de centro de datos: «se cotiza con un integrador» |
| **DGX**, **La fila de racks**, **La escala**, **El modelo gigante** | — | una línea: «esto se compra a un socio de NVIDIA, ya armado y probado» |

### Los referidos

- **La calculadora** (`site/calculadora-vista.js`): cuando el resultado es «renta» (`x.principal === 'renta'`), en la fila de la renta del costo (`c_renta`, `c_corrida`) y en «el piloto» (las horas para medir antes de comprar). Junto al link de la fuente que ya está (`renta_fuente`), un botón «Rentarla en RunPod» o «en Vast.ai».
- **Los 6 casos**: en «las tres preguntas», en la respuesta de «¿y si lo rentas?».
- **La guía** y la memoria imprimible: el link del piloto.
- **El modelo gigante** (parada de la renta, si la tiene): igual que la calculadora.

### La página `/afiliados/`

Qué programas hay, la regla 1 en palabras simples, qué gana TrueML más o menos, cómo apoyar sin comprar nada (el Ko-fi), y la fecha de la última revisión de links. Enlazada desde el pie de todas las páginas y desde cada aviso.

## 4. Cómo se guarda

- **`content/compras/programas.json`**: los tres programas (nombre, base del link, texto del aviso, fecha de alta). Los links de referido de RunPod y Vast van aquí.
- **`content/compras/piezas.json`**: una fila por cosa comprable: `id`, a qué `equipo`/`pieza`/opción se pega, el link de Mercado Libre que generó el usuario, `revisado` (fecha) y `nota`. Sin link, la fila no sale en la página (no hay huecos visibles).
- **`content/compras/pendientes.md`**: generado por el build. La lista de piezas sin link, con lo que hay que buscar en ML (marca, modelo, capacidad). Es la tarea del usuario para el generador de links.
- **Validaciones del build** (como las de hoy en `tools/build.mjs`): un link de ML tiene que ser del dominio del programa; ninguna pieza de la regla 4 puede tener link; ningún texto de compra lleva un número a mano; cada lista tiene su aviso; un link revisado hace más de 90 días sale en los avisos del build.
- **`tools/revisar-compras.mjs`**: abre cada link y reporta los que ya no llevan a un producto (las publicaciones de ML se acaban). Se corre a mano, una vez al mes.

## 5. Lo que queda fuera de este plan

- **El inglés (`/en/`).** Mercado Libre no vende en EE. UU., y la regla de la fase 8B dice «sin precios del producto ni compras» por la marca TRUEML en EE. UU. Las páginas en inglés se quedan **sin listas de compra y sin referidos** hasta que el usuario decida (Amazon EE. UU., otro programa o nada). El build lo valida: ningún link de afiliado en `/en/`.
- **Medir clics con analytics propio.** Se usan los paneles de cada programa.
- **El pago único.** Guardado en `plan-simulador-servidores.md` §6, sin código.

## 6. Lo que le toca al usuario

Claude no puede abrir cuentas, aceptar términos ni generar links con la sesión del usuario. Esto va antes de las fases que lo necesitan:

1. **Mercado Libre Afiliados**: solicitar el alta en mercadolibre.com.mx/l/afiliados, con la cuenta de Mercado Pago, el RFC y la constancia de situación fiscal. Leer los términos (la ventana de la cookie y si se puede enlazar a una búsqueda o solo a productos **[por verificar]**). Antes de la fase 2.
2. **RunPod y Vast.ai**: abrir cuenta en cada uno y copiar su link de referido del panel. Antes de la fase 3.
3. **Contador**: las comisiones se facturan y se declaran ante el SAT. Antes de la primera venta.
4. **Vercel Pro**: el plan Hobby es solo para uso personal no comercial, y un sitio que gana comisiones muy probablemente ya cuenta como comercial **[por verificar con la guía de uso justo de Vercel o su soporte]**. El proyecto de armaservidor tendría que pasar a Pro antes de que salgan los links (fase 4).
5. **Generar los links de Mercado Libre** con la lista de `content/compras/pendientes.md` (unas 40 piezas) y pegarlos en `piezas.json`, o pasárselos a Claude en una sesión.

## 7. Fases

Cada fase cabe en una ventana de 5 horas y termina publicada (merge a `main` y push), como las demás.

| Fase | Qué | Termina con |
|---|---|---|
| **1. Los datos y la página** | `content/compras/` con los programas y las ~40 piezas sin link; `pendientes.md`; las validaciones del build; la página `/afiliados/` y el enlace en el pie; el componente de la lista de compra (oculto mientras no haya links); pruebas en `prueba.mjs` y `check.mjs --solo compras` | La página `/afiliados/` en vivo y la lista de pendientes para el usuario. Nada que comprar todavía |
| **2. Las listas de compra** | Requiere los links de ML (§6, punto 5). Las listas en los simuladores de la tabla de §3, con las opciones elegidas; las líneas de «integrador» y «socio de NVIDIA» donde no hay link; `tools/revisar-compras.mjs` | Las listas en vivo en español, revisadas a 375, 1024 oscuro y 1440, y sin JavaScript |
| **3. Los referidos** | Requiere los links de RunPod y Vast (§6, punto 2). Los botones en la calculadora, el piloto, los 6 casos, la guía y la memoria imprimible; el precio de Vast.ai con fecha y fuente, o sin precio; prueba de que el motor elige igual con y sin referidos | Los referidos en vivo |
| **4. Revisión final** | Revisión de hechos (comisiones, reglas de cada programa, que cada pieza enlazada sea la que dice el simulador); ningún link en `/en/`; README y §6 del plan del simulador al día; verificación en vivo | El plan completo |

Las fases 2 y 3 no dependen una de otra: la que tenga sus links primero va primero.

## 8. Decisiones

### Tomadas (2026-12-09)

- Sin cobro por los simuladores: todo gratis.
- Afiliados: **Mercado Libre** (no Amazon).
- Referidos: **RunPod y Vast.ai**.
- La consultoría no entra en este plan.

### Abiertas

1. **El inglés**: ¿sin links (lo de hoy), Amazon EE. UU., o referidos de nube solamente? No bloquea.
2. **Créditos o efectivo en RunPod**: los créditos sirven para las sesiones con GPU pendientes; el efectivo pide 25 clientes. No bloquea.
3. **¿Se suman Lambda u otras nubes** si tienen programa? Se revisa en la fase 3.

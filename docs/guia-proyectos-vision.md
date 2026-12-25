# Guía: «Proyectos de visión» de Arma tu servidor

Sección `/proyectos/` de armaservidor.trueml.app. Cada proyecto es un sistema de visión **industrial** completo: la física, las piezas, el armado, el código y el camino a producción, con una escena 3D fija que cambia con cada tarjeta. Se escribe para alguien listo que no conoce el tema: cada concepto se explica antes de usarse.

## Archivos de un proyecto (`<id>`)

| Archivo | Qué es |
|---|---|
| `content/proyectos/<id>/es.json`, `en.json` | Los textos, con la misma forma en los dos idiomas (el build lo exige). |
| `content/proyectos/<id>/hechos.json` | Todos los números de los textos. |
| `content/proyectos/<id>/cableado.json` | El plano eléctrico, en los dos idiomas (abajo, «El cableado»). |
| `content/proyectos/<id>/kit/` | El código que se enseña y se baja. `kit/salida/*.txt` es lo que imprimió **de verdad**. |
| `content/proyectos/<id>/portada.webp` | Sale de la escena, con `--portada`. |
| `motor/proyectos/<id>.mjs` | `export function calcular(e, { N, T, f })`: las cuentas de «Juega con los números». Puro, sin DOM. |
| `site/proyectos/<id>.js` | `export const escala` y `export function construir(K)`: la escena. |

El orden está en `content/proyectos/indice.json`. No se toca nada más: `tools/proyectos.mjs`, `site/proyectos/motor.js`, `pagina.js` y `proyectos.css` son comunes a todos.

## `es.json`

```
{ acento: "#RRGGBB" (claro: encima va texto oscuro), titulo, linea (una oración), desc (para buscadores, 120–160 caracteres),
  intro: { parrafos: [1–2], datos: [3–4 × { que, valor }], escena: { vista, accion? } },
  idea: [3–4 × { titulo, parrafos, regla? (la fórmula o la regla en una línea), escena: { vista, accion, etiquetas? } }],
  piezas: { titulo, parrafos, escena: { vista, etiquetas }, lista: [{ id (de la escena), nombre, corto (≤ 18 letras, para la etiqueta), para (qué hace), ficha? (datos con {marcador}) }] },
  pasos: [{ id, fase: "armado" | "software" | "produccion", titulo, que: [párrafos], como?: [instrucciones], codigo?: [{ archivo, region?, salida? }], comando?, seguridad?, comprueba, escena: { vista, etiquetas?, accion?, pon: [ids de piezas y cables que llegan en este paso; solo en armado] } }],
  juega: { titulo, parrafos, escena, controles: [{ id, etiqueta, tipo: "rango", min, max, paso, valor, unidad, dec? } | { id, etiqueta, tipo: "opciones", valor, opciones: [{ v, t }] }], lecturas: [4–6 × { id, etiqueta, ayuda }], casos: [5–6 × { nombre, estado: { control: valor }, que_pasa }], textos: { … lo que calcular() usa para frases y notas } },
  fallas: [5–6 × { sintoma, causa, arreglo, escena: { vista, accion } }],
  honesto: [lo aproximado, lo que no se corrió en hardware, lo que hay que medir en planta] }
```

- Marcado: `**negritas**`, `*cursivas*`, `` `código` ``, `[texto](https://…)`, `{hecho}`.
- **Cantidades.** Ningún número con unidad se escribe a mano: va en `hechos.json` y se cita `{id}`. El build lo rechaza. Las `unidad` de los controles y los `textos` de `juega` no se revisan, pero no deben traer datos sin respaldo.
- Pasos: de 7 a 10 de armado, de 5 a 7 de software y de 4 a 6 de producción. Todas las piezas y todos los cables de la escena se ponen en algún paso de armado, en el orden real de instalación (primero la mecánica, luego la óptica, luego lo eléctrico; la corriente al final).
- `comprueba` es algo que la persona puede ver o medir.

## `hechos.json`

`[{ id, valor (texto que se ve), valor_en? (si cambia), n? (el número, para el motor), que, que_en, … }]` y uno de tres respaldos:

- `fuente`, `url` (https) y `fecha` (el día en que se abrió esa página, AAAA-MM-DD): lo dice la ficha o la norma. **Hay que abrir la página**: si no abre o no lo dice, el dato no se usa.
- `calculo` y `calculo_en`: la cuenta, con sus números.
- `supuesto: true`: una elección del ejemplo (la velocidad de la línea, el tamaño de la pieza).

## La escena

Lee `site/proyectos/motor.js` completo (≈ 300 líneas) y `site/proyectos/laser-soldadura.js`, que es el ejemplo del nivel que se espera.

- **Medidas reales en milímetros.** `escala` lleva la escena a unos 10–20 de mundo: 0.01 para una mesa de 1.5 m, 0.0016 para un patio de 10 m.
- `K.pieza(id, { desde, sale, giro })` por cada cosa de la lista de piezas: `desde` es de dónde llega volando, `sale` hacia dónde se aparta en el despiece. `K.cable(id, puntos, radio, material)` se dibuja creciendo; sus puntas tocan de verdad los dos conectores y su ruta va por estructura, no por el aire.
- `vistas`: de 5 a 7, cada una con su caja (en mm) y su dirección. Lo importante no debe quedar tapado por una columna.
- `cuadro(t, dt, S)` anima. `S.accion` dice qué física enseñar (`idea`, `fallas` y `software` la piden): **cada acción se ve distinta y se entiende sin leer**. En `S.modo === 'armar'` nada funciona hasta que está puesto.
- `S.elegida` es la pieza que se tocó en la lista (la cámara se acerca sola). Las etiquetas se ponen arriba de su pieza.
- `alJugar(j)` recibe `escena` de `calcular()`. Mover un control cambia algo que se ve.
- La luz es el espectáculo: haces, planos, partículas, pantallas con la imagen de verdad del sensor. Una lámpara se queda encendida sin quemar la imagen. Los objetos deben reconocerse: tornillos, etiquetas, conectores, disipadores, lentes.
- Menos de 450 llamadas de dibujo por cuadro (cuentan sombras y resplandor): lo repetido va en `K.copias`. Sin asignar memoria grande en cada cuadro.
- Nada de texto en español dibujado dentro de la escena: solo números, símbolos y siglas. La página también existe en inglés.

## El código (`kit/`)

- Se corre en una compu sin hardware: un módulo simula el sensor con la misma física y el resto es el código de producción. El controlador del sensor de verdad va en su archivo, con la misma interfaz, y la página dice que **no** lo corrimos en el hardware.
- Python 3.12 con `uv run` y dependencias en la cabecera PEP 723. Cada archivo de 40 a 160 líneas, legible, con comentarios que explican el porqué, en español. Las regiones que se enseñan van entre `# region nombre` y `# endregion` (en ST, `(* region nombre *)`).
- `kit/salida/*.txt` se genera corriendo el comando. Si el código cambia, se vuelve a correr. Trae una prueba que falla si la física o la decisión se rompe.
- Lo que va a planta: configuración, servicio de systemd o contenedor, el programa del PLC en texto estructurado cuando hay PLC, métricas y registro.

## Seguridad

Láser (clase, ruta del haz, IEC 60825-1), corriente (LOTO), movimiento (paro de emergencia, resguardos, ISO 12100 / ISO 10218 si hay robot). El sistema de visión **no** es una función de seguridad: el paro va por hardware certificado. Se dice donde toca.

## El cableado

Cada proyecto trae su plano eléctrico en `/proyectos/<id>/cableado/`: los diagramas, la tabla de cables, las entradas y salidas del PLC, la cuenta de la corriente y las pruebas antes de energizar. Todo sale de **un** archivo, `content/proyectos/<id>/cableado.json`, para que el dibujo no pueda contradecir a la tabla. Lo arma `tools/cableado.mjs`, con `site/proyectos/cableado.css`. El ejemplo a seguir es `laser-soldadura`.

- Un texto va como `"igual en los dos idiomas"` o como `["español", "inglés"]`. Ningún número con unidad a mano: `{hecho}`.
- Los hechos que se repiten (normas, calibres, PLC, relevadores) viven en `content/proyectos/cableado-comun.json`, con los colores de los hilos. Los demás, en el `hechos.json` del proyecto. Un id no puede estar en los dos.

```
{ bajada, desc (120–160 caracteres), resumen (la tarjeta del proyecto), escena: { vista, etiquetas, accion? },
  nave: { que ("{nave_v}, fase, neutro y tierra"), cable: "W01", general: "qs" },
  equipos: { id: { n, c? (nombre corto, ≤ 34 letras, para el dibujo), tag ("-G1"), pieza (id de la lista de piezas) | aparte (por qué no está en la escena) } },
  cables: [{ n: "W01", escena: "c_corriente" (o lista) | sin_escena (por qué no se dibuja), clase: fuerza | mando | seguridad | senal | dato | tierra,
             de: { e: equipo, b: borne }, a: { e, b }, lleva, cable (tipo), calibre: id del hecho (con n = AWG) | conector (si se compra armado), malla?, canales?: 2, corta? (en lo que sale del relé: qué se queda sin corriente), ida_y_vuelta?: true, nota?,
             hilos: [{ c: color, de: borne, a: borne, lleva }] }],
  no_electricos?: { "m_aire": "por qué" },
  ramales: [{ id: "F1", de: "nave" | id de la fuente, tipo: "fusible" | "termico", prot: hecho (n en A), cargas: [{ equipo, cable, i: hecho (n en A, a ese voltaje), por?: equipo cuyo contacto la corta, por_n?: cuántos iguales, cerrado?: true si ese contacto descansa cerrado }] }],
  cuentas: [{ fuente, barra ("+24 V", como {hecho}), capacidad, total, margen: hechos con n en A, nota? }],
  seguridad?: { rele: "rele" } (el equipo al que llegan y del que salen los cables de clase «seguridad»; si el proyecto no lleva relé, no va),
  controladores: [{ equipo: "plc", archivo: "plc/celda.st", otras?: { Nombre: "de dónde sale, si no es cable ni red" } }],
  senales: [{ var: "Fotocelda" (o una expresión del programa) | fuera (qué es, si el programa no la usa), dir: "E" | "S", borne (por su función), equipo, quien?, cable, estado, en?: otro controlador }],
  registros: [{ var, de, a, donde, que }],
  pruebas: [{ cuando: "sin" | "con", t, mide, debe, cables: ["W01"] }],
  depende: [lo que cambia si se compra otro equipo], notas_cuenta?: [] }
```

El build falla si un cable va a un equipo que no existe, si un cable de la escena no está en la tabla, si una señal no está en el programa del PLC (o si el programa pide una que nadie cablea), si la suma de consumos no cuadra con el total, si un fusible no aguanta a su ramal o no protege a su cable, y si un cable no tiene ninguna prueba.

- El borne que cambia con el modelo (casi siempre el PLC y el relé) se nombra por su función.
- La lógica de seguridad no se inventa ni se cambia aquí: se cablea la que ya dice el armado.

## Probar

```bash
cd apps/arma-tu-servidor
ARMA_PROY=<id> ARMA_DIST=/tmp/dist-<id> node tools/build.mjs                       # el build (ARMA_BORRADOR=1 mientras falta algo)
node tools/proyectos-captura.mjs <id> --dist /tmp/dist-<id> --revisar              # piezas, vistas, casos, ancho, errores
node tools/cableado-captura.mjs <id> --dist /tmp/dist-<id> [--fotos carpeta]       # el plano eléctrico en 12 vistas: anchos, letras encimadas, anclas
node tools/proyectos-captura.mjs <id> --dist /tmp/dist-<id> --tarjetas todas --dir /tmp/proy-<id>   # una foto por tarjeta: ábrelas y míralas
node tools/proyectos-captura.mjs <id> --dist /tmp/dist-<id> --portada inicio       # portada.webp
```

## Voz

Español de México, sencillo y directo, de «tú». Oraciones cortas; primero la idea, luego el término (en cursiva la primera vez, con el inglés si se usa en la industria). Sin relleno, sin frases de venta, sin «no es X, es Y». El inglés es natural, no traducido palabra por palabra.

## Cableado: lo que quedó

Hecho el 2026-12-25. Cada proyecto tiene su plano en `/proyectos/<id>/cableado/` (y en `/en/`): diagramas, tabla de cables, entradas y salidas con el nombre del programa, los datos que van por red, la cuenta de la corriente, las pruebas antes de energizar y lo que depende del equipo. Los pasos del armado llevan a él. **Nada se ha probado con equipo real.**

| Proyecto | Cables | Fuente: pide / da | Le quedan |
|---|---|---|---|
| `laser-soldadura` | 42 | 4.06 / 5 A | 0.94 A |
| `botellas` | 46 | 4.25 / 10 A | 5.75 A |
| `bin-picking` | 41 | 16.79 / 20 A | 3.21 A |
| `lamina-acero` | 57 | mando 1.548 / 5 A; campo oscuro 16.5 / 20 A, dos veces; campo claro 11.1 / 20 A | 3.452, 3.5, 3.5 y 8.9 A |
| `motor-vibra` | 30 | 4.64 / 5 A | 0.36 A |
| `patio-montacargas` | 44 | 48 V: 1.98 / 10 A; 24 V: 1.34 / 5 A | 8.02 y 3.66 A |

Los totales suman todo a su tope a la vez.

**Supuestos** (la página los lista al final): el voltaje de la nave y la protección que va antes del gabinete, en los seis; el tamaño del motor de la banda y el módulo de ajuste en el láser; el motor, el capacitor y el consumo del panel en reposo en botellas; la potencia de la compu en `bin-picking` y en el patio; el adaptador de la cámara, la caja de disparo y el tope de corriente del campo claro en lámina; y la entrada del sensor de vueltas en `motor-vibra`. Los tamaños de fusible y los calibres son elección nuestra, dentro de los límites citados.

**Depende de lo que se compre:** los bornes del PLC y del relé de seguridad, sobre todo; también si los sensores son PNP o NPN, el robot, la cámara y el control de las lámparas. Cada página lo dice en «Depende de lo que compres».

**Cambios que salieron de revisar**
- `botellas/kit/camara_basler.py` dispara al **subir**: la línea 1 va entre el positivo y la señal de la fotocelda, sin resistencia. `senales.txt` separa las redes de la cámara y del PLC.
- `bin-picking`: hay que quitar los puentes de fábrica de `SI0` y `SI1`; antes no se decía.
- `lamina-acero`: la cámara va a 12 V con su propio adaptador, y a 120 m la red y el video van por fibra.

**Por decidir (no se cambió la lógica)**
- `bin-picking`: el paro llega al robot por la misma entrada que la cortina. Quien certifique dirá si necesita su propio par a `EI0` y `EI1`.
- `lamina-acero`: a `disparo.cpp` le falta la parte que mueve los pines.

**Corregido después (2026-12-25): un hilo cortado o un PLC apagado ya se notan**
- `lamina-acero`: la salida es un permiso, `SoltarRollo`, y `-K1` usa el contacto que se cierra. Sin PLC o sin cable, la línea retiene. La región `cables` cuida `Avanza`, `RolloNuevo` y el pulso del metro entre ellos. Ya trae `LamparaVerde`.
- `motor-vibra`: el contactor manda dos contactos opuestos, `MotorAndando` y `MotorParado`. Si no cuadran, ámbar, y se sigue vigilando.
- Los dos programas compilan con STruC++ 1.0.0 y traen pruebas que cortan cada hilo (`kit/plc/prueba/` y `kit/prueba_plc/`). Cómo se corren está arriba de cada `prueba.st`. En un PLC físico no se han corrido.
- `laser-soldadura`: el contactor, los relevadores, los fusibles y los bornes ya son piezas propias de la escena; antes eran parte del gabinete y no se podían elegir.

**La escena no dibuja** todo lo de la tabla: hilos del gabinete, tierras, corriente de las pantallas y, en lámina, tres de los cinco controles de luz y tres de las cuatro fuentes. Cada cable que falta dice por qué.

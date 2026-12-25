# Guía: «Proyectos de visión» de Arma tu servidor

Sección `/proyectos/` de armaservidor.trueml.app. Cada proyecto es un sistema de visión **industrial** completo: la física, las piezas, el armado, el código y el camino a producción, con una escena 3D fija que cambia con cada tarjeta. Se escribe para alguien listo que no conoce el tema: cada concepto se explica antes de usarse.

## Archivos de un proyecto (`<id>`)

| Archivo | Qué es |
|---|---|
| `content/proyectos/<id>/es.json`, `en.json` | Los textos, con la misma forma en los dos idiomas (el build lo exige). |
| `content/proyectos/<id>/hechos.json` | Todos los números de los textos. |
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

## Probar

```bash
cd apps/arma-tu-servidor
ARMA_PROY=<id> ARMA_DIST=/tmp/dist-<id> node tools/build.mjs                       # el build (ARMA_BORRADOR=1 mientras falta algo)
node tools/proyectos-captura.mjs <id> --dist /tmp/dist-<id> --revisar              # piezas, vistas, casos, ancho, errores
node tools/proyectos-captura.mjs <id> --dist /tmp/dist-<id> --tarjetas todas --dir /tmp/proy-<id>   # una foto por tarjeta: ábrelas y míralas
node tools/proyectos-captura.mjs <id> --dist /tmp/dist-<id> --portada inicio       # portada.webp
```

## Voz

Español de México, sencillo y directo, de «tú». Oraciones cortas; primero la idea, luego el término (en cursiva la primera vez, con el inglés si se usa en la industria). Sin relleno, sin frases de venta, sin «no es X, es Y». El inglés es natural, no traducido palabra por palabra.

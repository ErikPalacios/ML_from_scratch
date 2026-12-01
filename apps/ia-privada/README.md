# IA Privada

La app de TrueML para **AI systems engineering**: llevar modelos open weight al hardware propio de una empresa. Trae lecciones, herramientas (calculadoras) y casos; su práctica es la rama `ia-privada` del Dojo. El plan completo está en [docs/plan-ia-privada.md](../../docs/plan-ia-privada.md).

«IA Privada» es el nombre de trabajo: vive solo en `content/sitio.json`.

## Cómo está hecha

Es el armazón de Sensei (`apps/sensei`), con lo mismo: el formato de lectura, el Markdown con sus bloques (`tools/md.mjs`), el glosario con globos, el motor de diagramas y el de calculadoras. Sin dependencias.

```bash
node tools/build.mjs        # arma dist/
node tools/check.mjs        # anchos (375, 768, 1024 y oscuro), tema, globos, calculadoras y modo sin conexión
```

| Carpeta | Qué hay |
|---|---|
| `content/sitio.json` | Nombre, dirección y textos de la portada |
| `content/temario.json` | Los 11 módulos y sus lecciones, con las lecciones de Sensei que cada uno da por leídas |
| `content/herramientas.json` · `content/herramientas/<id>.md` | Las herramientas; cada una es una página con su calculadora y sus conceptos |
| `content/casos.json` | Los 6 casos de dimensionamiento |
| `content/casos/<id>.md` · `content/<id>.json` | Los casos (una página por caso en `/casos/<id>/`) y la ficha de cada empresa: `despacho.json`, `clinica.json`, `fabrica.json`. Cada número de un caso sale de su ficha. El bloque `:::intenta` (pregunta, `???`, solución) es el «inténtalo antes de ver la solución»; los enlaces `/herramientas/<id>/?entrada=valor&p1=<gpu>` abren la herramienta con los valores del caso (el build revisa cada nombre) |
| `content/calculadoras/<id>.json` | Las calculadoras (formato de Sensei más listas, preajustes, cuenta paso a paso y veredicto: ver `tools/calculadora.mjs`) |
| `content/glosario/<id>.json` | Los conceptos que presenta cada página; `sensei` enlaza su lección a fondo. **Glosario compartido:** una palabra que también está en Sensei se define una sola vez, allá: el término lleva `"de_sensei": "<id en Sensei>"` y solo conserva aquí su id, su ejemplo, sus `ver` y su lección. Si es otra cosa con la misma palabra, `"distinto_de_sensei"` y un nombre que la distinga. El build rechaza un término que repita uno de Sensei sin ninguno de los dos |
| Encabezado de una lección | `sensei:` las lecciones de Sensei que da por leídas · `dojo:` las estaciones de la rama que la practican (su tarjeta al final, y la estación la lista como su teoría) · `atlas:` las páginas del Atlas con la arquitectura por dentro |
| `content/enlaces.json` | Los enlaces con las otras apps: páginas del Atlas, módulos y casos de la Ronda (sync.mjs los copia a la Ronda) y cheat sheets. Los pinta `/que-sigue/` |
| `content/datos/gpus.json` · `equipos.json` · `sensei.json` · `glosario-sensei.json` · `content/dojo.json` | **Generados** por `apps/trueml/sync.mjs`: las GPUs y servidores de Sensei (la única fuente), los títulos y el glosario de Sensei y la rama del Dojo. No se editan a mano |

Una calculadora toma las GPUs con `"opciones": "gpus"` y `"inicial": "<id de gpus.json>"`: ningún número de una GPU se escribe a mano.

## Publicación

Proyecto de Vercel `ia-privada`, conectado a Git, Root Directory `apps/ia-privada`: cada push a `main` lo publica en https://ia.trueml.app (la dirección vieja, ia-privada.vercel.app, redirige ahí con un 301).

# Contrato del piloto «Visión industrial» del Dojo

> Es el contrato del piloto, cuando las estaciones vivían en el Dojo. Hoy están en `apps/arma-tu-servidor`: `content/vision/estaciones/<id>.json` y `/vision/`. Los kits y sus herramientas siguen igual. Ver `docs/plan-vision-rediseno.md`, «Rediseño 1: lo que quedó».

Fecha: 2026-12-25. Para las seis personas (o sesiones) que escriben las estaciones del piloto **al mismo tiempo**. El plan está en `docs/plan-dojo-vision-industrial.md`; esto dice cómo se hace para que nadie contradiga a nadie.

Cuando este documento y el código no digan lo mismo, manda el código: `taller/funciones.json` de cada kit. Las tablas de funciones de la sección 5 salen de ahí con `arma_kit.py --contrato`; no se editan a mano.

## 1. Lo que tiene de distinto esta rama

1. **La persona escribe el código**, desde una función vacía. Claude Code pregunta, da pistas y revisa. Nunca escribe la solución.
2. **Cada función tiene su prueba**, y el mensaje dice qué falta con palabras: qué dio, qué debe dar y por dónde buscar.
3. **Hay tres pistas por función**: la idea, los pasos y casi el código. Se piden de una en una.
4. **La solución está a la vista, pero cerrada**, en «Compara con la de referencia». Es para después de que tu prueba pase.
5. **Quien aprende** es una persona de mecatrónica. Sabe Python y PyTorch. Nunca ha puesto nada en una planta: PLC, encoder, servicio, norma y latido se explican la primera vez que salen.

El orden de la página no cambia: hero, arranque, rondas, guiado (conceptos y cuentas a mano dentro de cada paso, cerrados), solo, romper, repaso y contexto opcional (cerrado).

## 2. Decisiones que ya están tomadas

| Tema | Decisión |
|---|---|
| De dónde sale la solución | Láser: del kit publicado en Arma tu servidor. Base: de `kits/vision-mundo/base/`. `arma_kit.py` la copia, vacía las funciones y arma los seis kits |
| Kits acumulables | Cada estación trae resuelto lo de las anteriores. `laser-ver` **no** hereda de la base: es otra cámara. `laser-conectar` sí trae el ciclo y el medidor de la base, en `mundo/` |
| Quién toca qué | `pipeline/` es de la persona. `mundo/`, `pruebas/` y `taller/`, no |
| Una falla | Cambia el mundo, la configuración o la instalación. **Nunca** lo que escribió la persona |
| El mundo físico | `mundo/estado.json`. Sin archivo, todo está sano. Los valores posibles, en `SANO` de `mundo/mundo.py` |
| Arreglar algo físico | `uv run correr.py manos <acción>`. Lo que está en la configuración se arregla editando `pipeline/config.toml` |
| Si una función usa otra | Se dice en `funciones.json` con `"usa": ["cruces"]`. `verificar.py` corre primero ésa; si no pasa, dice «espera a cruces: termina ésa primero» y no acusa a la que está bien. Las revisiones también lo llevan |
| Las pruebas de una función | Usan la configuración de fábrica: `from taller.probar import CFG`. **No** leen `config.toml` ni `estado.json`: una falla nunca debe acusar a lo que escribió la persona |
| Las revisiones | Usan `config.toml` y `estado.json` tal como están. Por eso ven las fallas |
| Lo opcional | Lo que pide Docker avisa con `raise SinEquipo("…")`. Sale con «–» y no cuenta como error |
| Python | `uv run`, siempre. No hay venv que activar. En el JSON: `mundo.python: "uv run"` |
| Lo que se instala | Lo que un programa crea (`mis_fotos/`, `datos_generados/`, `instalacion/`) no viaja en el kit. Un kit no puede traer enlaces: en el .zip se vuelven copias, y el build falla |
| Puertos | PLC de mentiras de la base: 5020. PLC del láser, simulado o en Docker: 5502. Visor: 8137. Solo `127.0.0.1` |

## 3. Los nombres, las unidades y los números

### Unidades

Milímetros en todo, y micras solo al escribir para personas. La exposición va en µs, la velocidad en mm/s, los ángulos en grados en la configuración y en radianes dentro del código. Una foto es `uint8`, `[fila, columna]`, y la fila 0 está arriba. «Lo que no se pudo medir» es `nan`, nunca 0.

### Las claves de `config.toml`

- **Base:** `optica.campo` 68.0 mm, `optica.columnas` 1440, `optica.filas` 160, `optica.exposicion` 100 µs, `banda.velocidad` 100 mm/s, `pieza.ancho` 50.0, `pieza.tolerancia_ancho` 0.20, `calidad.incertidumbre` 0.02, `calidad.error_max` 0.01, `plc.host` y `plc.puerto` 5020.
- **Láser:** las del kit de Arma, sin cambios, menos dos: `plc.host` es `127.0.0.1` y `plc.puerto` es 5502. En la planta de verdad son `192.168.10.20` y 502; la página lo dice. `lectura.muerto_us` = 20 µs entre cerrar una exposición y abrir la siguiente es un **supuesto**: no viene en la ficha de la cámara.

### Los registros del PLC (base, conectar y planta)

| Registro | Nombre | Quién escribe | Qué lleva |
|---|---|---|---|
| 0, 1, 2 | `PIDE`, `PIEZA`, `ENTERADO` | PLC | 1 = mide; el número de pieza; 1 = ya leí tu resultado |
| 10 | `LATIDO` | visión | un número que cambia siempre |
| 11 | `ESTADO` | visión | 0 no estoy lista, 1 lista, 2 midiendo, 3 hay resultado |
| 12, 13 | `RES_PIEZA`, `RESULTADO` | visión | de qué pieza hablo; 1 OK, 2 NG, 3 SIN MEDIDA |
| 14 a 17 | `ALTO`, `ANCHO`, `SOCAVADO`, `PORO` | visión | micras |
| 18 | `LARGO` | visión | décimas de milímetro |

Del 14 al 18, 65535 quiere decir «no se pudo medir». Por eso una medida de verdad nunca pasa de 65534, y una negativa viaja como 0.

El orden importa: primero los datos y al final `ESTADO`.

### Palabras

Se dice igual en las seis: **cordón** (no «weld»), **socavado** (la mordida junto al cordón), **poro**, **guarda** (lo que se le resta al límite por el error de medida), **latido**, **borrón** (motion blur), **moteado** (speckle: el grano del láser), **perfil** (una foto convertida en alturas), **nube de puntos**, **bloque patrón**, **pieza maestra**. El término en inglés va una vez, entre paréntesis.

Los tres veredictos se escriben siempre `OK`, `NG` y `SIN MEDIDA`. En el texto: pasa, no pasa, no pude medir.

Nada debe parecerse a un sistema de paros de máquina: nada de turnos con indicadores, conteo de ciclos, grabadores de video ni cámaras congeladas.

## 4. Anatomía de un kit

```
vision-industrial-<id>/
  pipeline/          lo que escribe la persona, y lo ya resuelto; config.toml
  pruebas/           prueba_<id con guion bajo>.py            ← autor
  mundo/             la celda: cámara, PLC, piezas
    acciones.py      lo que se arregla con las manos          ← autor
    fallas.py        las seis fallas                          ← autor
    esqueleto/       las funciones vacías (generado)
  taller/            funciones.json, config.toml de fábrica, probar.py, registro.py
  verificar.py  pista.py  romper.py  correr.py  CLAUDE.md  BITACORA.md
  visor/             desde laser-ver     planta/   desde laser-conectar
vision-industrial-<id>-solucion/
  pipeline/  referencia.json   (generados)
  mutantes.json      el error típico de cada función          ← autor
  prepara.json       lo que se corre una vez antes de verificar, si hace falta: [["correr.py", "calibra"]]   ← autor
  comandos.json      los comandos que la página enseña: {"vacio": […], "resuelto": […]}. Ninguno puede tronar  ← autor
```

`GUION.md` y `OBJETIVOS.md` los escribe `tools/build.mjs`. El visor y la planta viven una sola vez en `kits/vision-mundo/` y el zip los copia por `comparte.json`.

### Los comandos de la persona, iguales en las seis

```bash
uv run verificar.py                 # todo
uv run verificar.py bordes          # una función
uv run verificar.py --paso 4        # lo de un paso
uv run pista.py bordes              # la siguiente pista (1, 2, 3)
uv run correr.py                    # qué programas hay
uv run correr.py manos              # qué se puede arreglar con las manos
uv run romper.py [--mostrar]        # mete una falla; al azar salen primero las que faltan
uv run romper.py --verificar        # ¿ya quedó?     --revelar · --restaurar
uv run mundo/reiniciar.py           # respalda lo tuyo y deja pipeline/ como venía en el kit
```

### Los comandos del autor (desde `apps/arma-tu-servidor/kits/vision-mundo/`)

```bash
python3 herramientas/arma_kit.py                  # regenera los seis; no toca lo que dice «autor»
python3 herramientas/arma_kit.py --revisar        # falla si algo ya no es igual a su fuente
python3 herramientas/arma_kit.py laser-ver --carpeta /tmp/x --resuelto    # un kit listo para probar
python3 herramientas/prueba_kit.py laser-ver      # la revisión completa (sección 10)
python3 herramientas/prueba_kit.py laser-ver --solo 3    # una parte. A la vez, --solo 125, --solo 3 y --solo 4: base-2 pasó a unos 40 s
```

**Regla de las fuentes.** Un archivo de `pipeline/`, `mundo/` o `taller/` que no dice «autor» se cambia en su fuente y se regenera. Si el cambio es en el kit de Arma, se corren también sus dos pruebas (`prueba.py` y `prueba_celda.py`) y se avisa: el código está citado en `es.json` y `en.json`.

**Regla de los contratos.** El autor sí edita su `taller/funciones.json`: escribe las tres pistas de cada función y puede afinar un texto. No cambia ids, firmas ni pasos sin avisar a los demás.

### Cómo se escribe una prueba

```python
from taller.probar import CFG, casi, igual, prueba, truena

@prueba("escala")
def _():
    from imagen import escala                      # adentro: así un error de sintaxis no tumba las demás
    casi(escala(800, 40.0), 0.05, 1e-9, "un bloque de 40 mm que ocupa 800 píxeles", "mm por píxel",
         "divide mm entre píxeles, no al revés")
    truena(ValueError, lambda: escala(0, 40.0), "un bloque de 0 píxeles", "así nadie mide con una escala infinita")
```

- Las piezas son `igual`, `casi`, `cierto`, `algo`, `truena` y `rms`. El mensaje completo sale así: «un bloque de 40 mm…: te dio 20 mm por píxel y debe dar 0.05».
- Primero el caso más fácil, con números que se hacen a mano. Al final el caso difícil.
- Cada prueba atrapa el error típico de su función. Se demuestra en `mutantes.json`.
- Una prueba tarda menos de 3 s, y todo `verificar.py`, menos de 60 s. Si necesita más, `@prueba("lote", tope=40)`.
- Si una función depende de otra que viene **después**, la prueba usa datos hechos a mano, no la otra función. Si depende de una anterior, se declara en `usa`.
- `casi` ya dice el margen cuando la respuesta queda cerca: «(se acepta ± 0.02; te pasaste por 0.0025)». No lo repitas en el caso.
- `a_pixel` y `moteado` se prueban sin `Optica.__init__`: `o = Optica.__new__(Optica)` y le pones a mano `c`, `sen`, `cos`, `distancia` y `f_px`. Así su prueba no espera a `optica`.
- Un hueco a medias se queja solo: cada uno lleva su `raise NotImplementedError("falta el hueco 2 de medir(): el alto")`, y ese texto sale tal cual en `verificar.py`.

### Cómo se escribe una falla

```python
"lampara-vieja": dict(
    tipo="mundo", check="luz", toca=["mundo/estado.json"], titulo="…",
    aplicar=lambda t: t.mundo(luz=0.1),
    historia="lo que contaría alguien de la planta, sin la causa",
    explica="qué era, por qué se veía así, cómo se arregla y qué lo habría evitado"),
```

`t` sabe hacer siete cosas: `mundo(**cambios)`, `config("optica.exposicion", 600)`, `copia(destino, origen)`, `enlaza(enlace, destino)`, `cambia(archivo, viejo, nuevo)`, `dato("….json", "hora", lambda h: h - 27 * 3600)` y `version(archivo, viejo, nuevo)`, que instala una versión nueva con ese cambio y la pone a correr. La `historia` cuenta lo que se ve o lo que dice la gente. **No dice la causa**, ni nombra la pieza que falló. `tipo` es `mundo`, `config`, `infra` o `entorno`. `check` es siempre una **revisión**, no una función.

**El parche no cuenta como arreglo.** Si algo se puede poner en verde sin quitar la causa (cambiar un número de `config.toml` por un tornillo flojo), la falla lleva además `parche="por qué eso no basta"`: `romper.py --verificar` no la cierra mientras `mundo/estado.json` siga cambiado, y contesta con ese texto. Y si `config.toml` ya no está como antes de romper, y la falla no lo tocaba, tampoco cierra: pide regresarlo. En el mundo del láser, `angulo_fijo` deja la cámara en un ángulo sin importar lo que diga la configuración (`angulo_extra` se suma a la configuración). Y si la falla instaló una versión nueva, tampoco se cierra corrigiendo a mano dentro de `instalacion/`: hay que regresar a la buena.

## 5. Las seis estaciones

Cada una: ruta, meta, qué se necesita, pasos en orden, funciones, fallas, visor, reto, cuentas a mano y de dónde sale cada número. El paso 0 siempre es el arranque: bajar el kit, `uv run verificar.py mundo` y ver algo funcionando **con el kit vacío**. `prueba_kit.py` lo comprueba con los comandos de `comandos.json`.

**En las fallas**, el síntoma está medido con el kit resuelto. «Medido aquí» quiere decir en esta Mac, con el simulador, el 2026-12-25.

---

### 5.1 `base-1` · La imagen es una tabla de números

- **Ruta:** `/vision-industrial/base-1/` · etapa Datos · **ya trae** pruebas, pistas, fallas, acciones y mutantes: es el **ejemplo a seguir**. Su página ya está: `content/estaciones/vision-industrial-base-1.json`.
- **Meta:** un medidor que da el ancho de una placa en milímetros, con su error, sin OpenCV.
- **Necesita:** Python y numpy básicos. `uv` instalado. Las librerías ocupan 93 MB en el disco (numpy, scipy y pymodbus; medido aquí): se bajan una vez y las usan las seis.
- **Llega resuelto:** la cámara simulada a contraluz (`mundo/camara_base.py`), `medidor.py`, que junta todo, y dos ayudas: `uv run correr.py foto [--bloque] [--fotos 16]` toma fotos, las guarda en `mis_fotos/` (.png para verla y .pgm para tu programa) e imprime un renglón de números; `uv run mundo/convierte.py tu-foto.jpg` pasa una foto del celular a .pgm.

| Paso | Qué hace la persona | Conceptos que se explican ahí |
|---|---|---|
| 0 | Baja el kit y ve la primera foto: `uv run correr.py foto` | píxel, nivel de 0 a 255, contraluz |
| 1 | Lee un archivo de imagen y lo recorta | bytes, encabezado, `[fila, columna]`, `uint8`, vista contra copia |
| 2 | Revisa la luz y el ruido | píxel lleno (saturación), contraste, percentil, desviación típica y por qué se divide entre n − 1, promediar |
| 3 | Calcula el borrón | exposición, borrón |
| 4 | Encuentra las orillas entre dos píxeles | interpolar, orilla a media altura, por qué `uint8` da la vuelta |
| 5 | Pasa de píxeles a milímetros | bloque patrón, escala, la duda del promedio (error estándar) |
| 6 | Dice qué tan bueno es el medidor | sesgo y dispersión |

<!-- funciones:base-1 -->

**`leer_pgm`** · paso 1 · `pipeline/imagen.py`

`leer_pgm(ruta)`

- Hace: Lee un archivo .pgm y regresa la foto como tabla de filas × columnas.
- Entra: `ruta`: el archivo. Empieza con un texto (P5, columnas, filas, 255, con comentarios que empiezan con #) y sigue con un byte por píxel
- Sale: tabla `uint8` de (filas, columnas), de 0 a 255
- Prueba: abre un PGM de 3 × 5 con un comentario y uno que mandó la cámara; avisa con `ValueError` si el archivo no es P5 de 8 bits
- Error típico: voltear filas y columnas: el archivo dice primero las columnas

**`recortar`** · paso 1 · `pipeline/imagen.py`

`recortar(foto, fila0, fila1, col0, col1)`

- Hace: Regresa la parte de la foto entre esas filas y columnas; la última no entra.
- Entra: `foto` (filas, columnas); `fila0, fila1, col0, col1` en píxeles
- Sale: otra tabla, copia de esa parte
- Prueba: recorta y compara número por número; cambia el recorte y revisa que la foto original no cambie; con índices fuera de la foto avisa con `ValueError`
- Error típico: regresar una vista: al tocar el recorte cambias la foto. Y numpy no avisa si te sales, regresa menos

**`revisar_luz`** · paso 2 · `pipeline/imagen.py`

`revisar_luz(foto)`

- Hace: Dice qué parte de los píxeles está llena y cuántos niveles hay entre lo claro y lo oscuro.
- Entra: `foto` de 0 a 255. Lleno es `LLENO` = 250 o más
- Sale: (quemados de 0 a 1, contraste en niveles). Contraste = percentil 95 menos percentil 5
- Prueba: una foto hecha a mano: mitad en 20, mitad en 220, con 10 % en 255
- Error típico: usar el máximo y el mínimo: un solo píxel malo decide por todos

**`ruido`** · paso 2 · `pipeline/imagen.py`

`ruido(fotos)`

- Hace: Cuántos niveles cambia un píxel de una foto a otra sin que nada se mueva.
- Entra: `fotos`: varias × filas × columnas, de la misma escena
- Sale: niveles (desviación típica, con n − 1)
- Prueba: dos fotos de dos píxeles, [10, 50] y [10, 54], dan 2.0; 30 fotos con ruido conocido de 3 niveles sobre una escena con claros y oscuros
- Error típico: sacar la desviación de toda la foto: eso mide el dibujo, no el ruido

**`promediar`** · paso 2 · `pipeline/imagen.py`

`promediar(fotos)`

- Hace: La foto promedio de varias, con decimales.
- Entra: `fotos`: varias × filas × columnas
- Sale: tabla de (filas, columnas) con decimales
- Prueba: dos fotos de 200 y 100 dan 150, y de 201 y 100, 150.5; 16 fotos bajan el ruido a la cuarta parte
- Error típico: sumar en `uint8`: 200 + 100 da 44, porque el número da la vuelta en 256

**`borron`** · paso 3 · `pipeline/imagen.py`

`borron(velocidad, exposicion, mm_por_px)`

- Hace: Cuántos píxeles se corre la pieza mientras la cámara junta luz.
- Entra: `velocidad` en mm/s, `exposicion` en µs, `mm_por_px` en mm
- Sale: píxeles
- Prueba: 100 mm/s y 100 µs a 0.0472 mm por píxel son 0.21 píxeles; con 2,000 µs, 4.24
- Error típico: olvidar que la exposición viene en microsegundos: sale un millón de veces más

**`cruces`** · paso 4 · `pipeline/imagen.py`

`cruces(linea, nivel)`

- Hace: En qué columnas, con fracciones, una línea de números pasa por un nivel.
- Entra: `linea`: los niveles de un renglón; `nivel`
- Sale: columnas con decimales, de izquierda a derecha
- Prueba: [0, 0, 100, 100] cruza 50 en 1.5; los cruces salen de izquierda a derecha, suba o baje; una línea pareja no cruza; una línea `uint8` da lo mismo
- Error típico: restar en `uint8`: 12 − 200 da 68, y la fracción sale mal

**`bordes`** · paso 4 · `pipeline/imagen.py`

`bordes(linea)`

- Hace: La orilla izquierda y la derecha de una placa oscura sobre fondo claro, o (nan, nan).
- Entra: `linea`: un renglón de la foto
- Sale: (columna izquierda, columna derecha) con decimales
- Prueba: una placa de orillas conocidas, también con un píxel caliente y uno muerto; sin placa, con una mancha de más, con una franja clara entre dos oscuras o con menos de 30 niveles de contraste regresa (nan, nan)
- Error típico: regresar las dos primeras orillas aunque haya cuatro: la mancha se vuelve medida

**`escala`** · paso 5 · `pipeline/imagen.py`

`escala(ancho_px, ancho_mm)`

- Hace: Cuántos milímetros vale un píxel, a partir de un bloque de medida conocida.
- Entra: `ancho_px` en píxeles, `ancho_mm` en mm
- Sale: mm por píxel
- Prueba: 800 píxeles y 40 mm dan 0.05; con 0, negativo o nan avisa con `ValueError`
- Error típico: dividir al revés. O revisar `ancho_px <= 0`: con un nan eso es falso y pasa

**`medir_ancho`** · paso 5 · `pipeline/imagen.py`

`medir_ancho(foto, mm_por_px)`

- Hace: Mide el ancho renglón por renglón: el promedio, y cuánto duda ese promedio.
- Entra: `foto`; `mm_por_px`
- Sale: (ancho en mm, error en mm). Error = desviación ÷ raíz del número de renglones
- Prueba: placas de 49.7, 50.0 y 50.3 mm a ± 0.02, aunque falten unos renglones; si más de la mitad de los renglones no se deja medir, (nan, nan)
- Error típico: regresar la desviación de los renglones como si fuera la duda del promedio

**`juzgar`** · paso 6 · `pipeline/imagen.py`

`juzgar(medidas, verdadero)`

- Hace: Cuánto se corre el medidor en promedio y cuánto brinca, contra una medida conocida.
- Entra: `medidas` en mm; `verdadero` en mm
- Sale: (sesgo en mm, con su signo; dispersión en mm). La dispersión divide entre n − 1, no entre n (`ddof=1`): el promedio salió de esas mismas medidas
- Prueba: [10.1, 10.2, 10.3] contra 10 da 0.2 y 0.1
- Error típico: juntar los dos en un solo «error»: el sesgo se corrige calibrando; la dispersión, no

Revisiones del programa completo:

| id | paso | qué revisa |
|---|---|---|
| `mundo` | 0 | el kit está completo y la cámara simulada entrega una foto de 160 × 1440 |
| `luz` | 6 | en la foto del bloque, menos de 1 % de píxeles llenos y más de 100 niveles de contraste |
| `nitidez` | 6 | con la velocidad y la exposición de config.toml, el borrón no pasa de medio píxel |
| `camara` | 6 | la escala medida con el bloque se parece a la de diseño (campo ÷ columnas) a ± 0.5 % |
| `placas` | 6 | tres placas conocidas, 8 fotos de cada una: el sesgo no pasa de 0.02 mm ni la dispersión de 0.01 mm |

<!-- fin -->

**Fallas**

| Id | Tipo | Check | Qué se ve (medido aquí) | Se arregla |
|---|---|---|---|---|
| `lampara-vieja` | mundo | `luz` | `luz=0.1`: menos de 30 niveles de contraste; no hay medidas | `manos lampara` |
| `vidrio-sucio` | mundo | `placas` | `mugre=[[60, 30]]`: la luz se ve bien y ninguna foto se deja medir, ni la del bloque: también sale en rojo `camara`, con «0 de 160 renglones con dos orillas; el de en medio cruza 4 veces» | `manos limpiar` |
| `foto-quemada` | config | `luz` | exposición de 1,000 µs: 41 % de píxeles llenos, 2.12 px de borrón, la medida se corre 53 µm | `optica.exposicion` a 100 |
| `exposicion-larga` | config | `nitidez` | lámpara a 5 % y 2,000 µs: contraste normal, 4.24 px de borrón y el ancho casi igual (−1.6 µm) | `manos lampara` y 100 µs |
| `camara-movida` | mundo | `camara` | caben 70 mm en vez de 68: las placas salen bien, la escala no es la de diseño | `manos camara` |
| `otro-bloque` | mundo | `placas` | bloque de 38 mm: la escala sale 49.71 µm por píxel y todo mide 5.3 % de más | `manos bloque` |

- **Visor:** no lleva. Las fotos se ven con `uv run correr.py foto`.
- **Reto (solo):** las 11 funciones desde el esqueleto, y una medida propia con el celular. Sobre una hoja blanca, con luz pareja y **con el celular en la misma posición y a la misma distancia**, una foto por objeto, acostado (su lado largo a lo ancho de la foto): una tarjeta de banco (85.60 mm de largo, ISO/IEC 7810) y otra cosa oscura de orillas rectas. Se pasan a .pgm con `mundo/convierte.py` (en iPhone, antes: Ajustes → Cámara → Formatos → «Más compatible»), que además deja un .png y una tablita de números para saber dónde recortar. Los dos .pgm deben tener las mismas filas: con una foto parada y otra acostada, 60 mm salieron 80 (medido con imágenes dibujadas). Se recortan con `recortar` para dejar una sola pieza, que ocupe entre el 5 y el 95 % del ancho, la tarjeta da la escala y se mide la otra. Al final, la pregunta: si mides una **moneda** igual, ¿por qué sale más chica? Porque el programa promedia todos los renglones y solo el de en medio cruza el diámetro: en teoría 21 % menos (π/4), y con una moneda dibujada de 28 mm salió 22.4 (medido aquí con imágenes hechas a mano, no con un celular). No se califica; se anota.
- **Cuentas a mano:** 68 ÷ 1440 = 0.0472 mm por píxel · 160 × 1440 = 230,400 bytes por foto · borrón: 100 mm/s × 100 µs = 0.01 mm = 0.21 px · 16 fotos bajan el ruido a la cuarta parte · `[12, 200]` cruza 106 a la mitad del brinco, y en `uint8` 12 − 200 da 68.
- **Números sanos:** contraste 193, borrón 0.21 px, escala 47.219 µm, sesgo de −3 a −4 µm, dispersión de 2 a 5 µm con 8 fotos por placa (medido aquí). El campo y las columnas son los del láser de Arma, cuya cámara está en `hechos.json`. La lámpara, el ruido y las placas son **supuestos** del simulador.

---

### 5.2 `base-2` · Un programa que no se cae

- **Ruta:** `/vision-industrial/base-2/` · etapa API.
- **Meta:** un ciclo que mide, contesta y sigue vivo aunque se suelte la cámara o se corte la red.
- **Necesita:** `base-1`. **Llega resuelto:** `imagen.py`, el PLC de mentiras (`mundo/plc_sim.py` y `mundo/plc_base.py`), la cámara en vivo y todo `enlace_plc.py` menos el saludo.

| Paso | Qué hace la persona | Conceptos que se explican ahí |
|---|---|---|
| 0 | Prende el PLC de mentiras y ve que detiene la banda porque nadie late | |
| 1 | Late y lee la orden | PLC, registro, Modbus TCP, cliente y servidor; latido, por qué un número y no un «aquí estoy» |
| 2 | Entrega el resultado y espera el enterado | saludo de cuatro tiempos (handshake), por qué `ESTADO` va al final |
| 3 | Pasa las fotos con un límite de tiempo | cola, plazo (timeout), generador |
| 4 | Decide, con su «no pude medir» | tolerancia, guarda |
| 5 | Mide una pieza sin que nada la tumbe | excepción, por qué aquí sí se atrapa todo |
| 6 | Escribe el ciclo | estado, sondeo (polling), orden repetida |
| 7 | Vuelve solo cuando se corta la red | reintento, qué errores se reintentan y cuáles no |

<!-- funciones:base-2 -->

**`latir`** · paso 1 · `pipeline/enlace_plc.py`

`Enlace.latir()`

- Hace: Escribe un número que cambia siempre, para que el PLC sepa que sigues ahí.
- Entra: nada; usa `self.vueltas` y el registro `LATIDO`
- Sale: nada. `self.escribir(registro, valor)` manda un número al PLC
- Prueba: cuatro latidos seguidos dejan cuatro números distintos; después de 65,535 sigue 0; no toca otro registro
- Error típico: mandar siempre un 1: el PLC no puede saber si es nuevo o el de hace una hora

**`orden`** · paso 1 · `pipeline/enlace_plc.py`

`Enlace.orden()`

- Hace: El número de la pieza que toca medir, o None.
- Entra: nada; lee `PIDE` y `PIEZA`, que están juntos, con `self.leer(registro, cuántos)`, que regresa una lista
- Sale: número de pieza o `None`
- Prueba: con PIDE en 0 da `None`; con PIDE en 1 da el número, también cuando la pieza es la 0; con un PLC que cambia de pieza justo después de cada lectura, da la pieza de la orden que leyó
- Error típico: leer los dos registros en dos viajes: entre uno y otro el PLC pudo cambiar de pieza

**`entregar`** · paso 2 · `pipeline/enlace_plc.py`

`Enlace.entregar(pieza, resultado, m)`

- Hace: Entrega el resultado: primero los datos, y al final el aviso.
- Entra: `pieza`; `resultado`: "OK", "NG" o "SIN MEDIDA"; `m`: una Medida en mm
- Sale: nada. Deja en los registros la pieza, `CODIGO[resultado]`, alto, ancho, socavado y poro en µm, y el largo en décimas de mm. Lo que es nan va como `NO_HAY`; un negativo, como 0; lo que no cabe, como `NO_HAY` − 1. Al final, `ESTADO` = `HAY_RESULTADO`
- Prueba: los valores en su registro y en su unidad, redondeados; que el último registro que se escribe sea `ESTADO`; que un nan viaje como `NO_HAY` = 65535 y no truene; que un negativo o uno muy grande no den la vuelta
- Error típico: escribir el aviso primero: el PLC lee el resultado de la pieza anterior

**`enterado`** · paso 2 · `pipeline/enlace_plc.py`

`Enlace.enterado()`

- Hace: Si el PLC ya confirmó, borra el resultado viejo y avisa que ya puede con otra.
- Entra: nada; lee `ENTERADO`
- Sale: `True` o `False`
- Prueba: sin confirmación no toca nada y da `False`; con ella deja `RES_PIEZA` y `RESULTADO` en 0, `ESTADO` en `LISTA` y da `True`; el PLC de papel (`mundo/espia.py`) revisa el orden: `ESTADO` se escribe al último
- Error típico: quedar lista antes de borrar: por un instante el resultado viejo parece nuevo

**`pasar`** · paso 3 · `pipeline/servicio.py`

`pasar(cam, perfiles, silencio=0.5)`

- Hace: Entrega las fotos una por una y avisa si la cámara se queda callada.
- Entra: `cam`, con `cam.siguiente()` que da una foto o `None`; `perfiles`: cuántas fotos; `silencio` en segundos
- Sale: un generador de fotos. Truena con `TimeoutError` si pasa `silencio` sin una foto nueva
- Prueba: entrega cinco de cinco; con el cable suelto en la tercera entrega dos y avisa en menos de 1 segundo; el plazo vuelve a empezar con cada foto; si tú tardas 0.6 s en usar una foto, eso no es una cámara callada
- Error típico: medir el plazo desde la primera foto: una pieza larga siempre se pasa

**`decidir_ancho`** · paso 4 · `pipeline/servicio.py`

`decidir_ancho(m, cfg, perdidos=0)`

- Hace: Decide OK, NG o SIN MEDIDA. Si el sistema duda de sí mismo, no aprueba nada.
- Entra: `m.ancho` en mm; `cfg`, de donde salen `cfg["pieza"]["ancho"]`, `cfg["pieza"]["tolerancia_ancho"]` y `cfg["calidad"]["incertidumbre"]`; `perdidos`: fotos que faltaron
- Sale: (resultado, lista de causas en español). Se acepta hasta tolerancia − incertidumbre. Si pasa, la lista va vacía; si no, dice por qué
- Prueba: 50.00 pasa; 50.17 pasa y 50.19 no (tolerancia 0.20 menos guarda 0.02); nan, 0 o una foto perdida dan SIN MEDIDA; la causa del NG trae la medida con dos decimales y contra qué se comparó; con otra pieza en cfg también acierta
- Error típico: confiar en `nan > límite`: es falso, y la pieza que nadie midió sale buena

**`una`** · paso 5 · `pipeline/servicio.py`

`Medidor.una(pieza, cuadros, perdidos=lambda: 0)`

- Hace: Una pieza de principio a fin. Pase lo que pase entrega un resultado, y si algo truena no es un OK.
- Entra: `pieza`: su número; `cuadros`: las fotos, una por una; `perdidos()`: cuántas fotos se han perdido en todo el día. Tienes `self.cfg`, `self.mm_por_px` y `self.plc`
- Sale: (resultado, causas, Medida), y lo mismo entregado al PLC. El ancho es la mediana de las fotos que sí sirven, o `nan` si ninguna sirvió. Mientras mide, `ESTADO` está en `MIDIENDO`
- Prueba: buena, ancha, sin placa, y una cámara que truena a media pieza: las cuatro se entregan, y la que tronó dice qué error fue; late con cada foto; las fotos dudosas (error > `error_max`) no cuentan; solo cuentan las perdidas de esta pieza; Ctrl+C sí la detiene
- Error típico: poner `resultado = "OK"` al principio: si algo truena antes de decidir, la pieza pasa

**`ciclo`** · paso 6 · `pipeline/servicio.py`

`ciclo(ins, plc, cuadros, perdidos, seguir=lambda: True)`

- Hace: Espera una orden, la mide con `ins.una` (que ya le entrega al PLC), la anota y espera el enterado. Mientras no hay nada que hacer, sigue latiendo.
- Entra: `ins`, con `.una(pieza, fotos, perdidos)`; `plc`, un `Enlace`; `cuadros()`: da las fotos de la pieza que está pasando; `perdidos`, que solo se pasa a `.una()`; `seguir()`: mientras sea cierto
- Sale: nada. Por cada pieza deja un renglón con `logging.info`: su número, el resultado y las causas
- Prueba: contra el PLC de mentiras: tres piezas, cada una medida una sola vez y anotada con su número y su resultado; sin órdenes, y mientras espera el enterado, late al menos cada 0.5 s; si el PLC pide otra sin confirmar, no se queda atorada; termina cuando `seguir()` dice que no
- Error típico: no esperar el enterado: la misma orden sigue ahí y mides dos veces la pieza

**`no_te_caigas`** · paso 7 · `pipeline/servicio.py`

`no_te_caigas(trabajo, seguir=lambda: True, espera=2.0)`

- Hace: Corre un trabajo una y otra vez. Si se corta la red o la cámara, lo anota, espera y vuelve a empezar.
- Entra: `trabajo()`; `seguir()`; `espera` en segundos
- Sale: nada. Anota cada corte con `logging.warning`
- Prueba: un trabajo que truena con `ConnectionError`, luego con `TimeoutError`, y después sale bien; entre un intento y otro espera, y anota qué se cortó; un `TypeError` no se esconde: sí truena
- Error típico: atrapar `Exception`: escondes tus propios errores y el servicio da vueltas para siempre

Revisiones del programa completo:

| id | paso | qué revisa |
|---|---|---|
| `mundo` | 0 | el kit está completo y el PLC de mentiras contesta por Modbus TCP |
| `conexion` | 7 | el host y el puerto de config.toml llevan al PLC de mentiras |
| `turno` | 7 | tres placas (50.00, 50.40 y 49.95 mm) por el ciclo completo: pasa, se aparta, pasa |
| `sin-camara` | 7 | el cable de la cámara se suelta a media pieza: sale SIN MEDIDA, se aparta y la siguiente sí se mide |
| `sin-red` | 7 | el PLC se apaga y vuelve: el servicio reconecta solo y sigue midiendo |

<!-- fin -->

**Fallas**

| Id | Tipo | Check | Qué se ve (medido aquí) | Se arregla |
|---|---|---|---|---|
| `cable-suelto` | mundo | `turno` | `se_corta_en=2`: tres SIN MEDIDA, «llegaron 2 de 5 fotos y la cámara se quedó callada», y las tres se apartan | `manos cable` |
| `lampara` | mundo | `turno` | `luz=0.1`: ni siquiera arranca: «no hay bloque: no se puede sacar la escala» | `manos lampara` |
| `otro-bloque` | mundo | `turno` | `bloque_real=38`: las buenas salen NG con 52.64 mm; todas igual de corridas | `manos bloque` |
| `plazo-corto` | mundo | `turno` | `plazo=0.2`: tu bitácora dice OK y el PLC las aparta con «no hubo respuesta» | `manos plazo` |
| `puerto-ajeno` | config | `conexion` | `plc.puerto=5021`: «no contesta el PLC en 127.0.0.1:5021» | `plc.puerto` a 5020 |
| `tolerancia-abierta` | config | `turno` | `pieza.tolerancia_ancho=0.5`: la placa de 50.40 mm pasa. Nadie se queja: es la peor | `pieza.tolerancia_ancho` a 0.20 |

- **Visor:** no lleva. Se usan dos terminales: `uv run correr.py plc_base` y `uv run correr.py servicio`. `plc_base --segundos N` se apaga solo a los N segundos y `--piezas N` al terminar N piezas: sirve para grabar salidas.
- **Para probar el orden:** `mundo/espia.py` trae un PLC de papel que anota cada viaje y puede cambiar de pieza entre dos lecturas. `orden` hace un solo viaje, `("lee", 0, 2)`; `enterado` escribe `ESTADO` al último. Las dos versiones malas dejan los mismos registros al final: solo se ven así.
- **Reto (solo):** las 9 funciones, y luego apaga y prende el PLC tres veces mientras el servicio corre. En la bitácora: cuánto tardó en volver cada vez.
- **Cuentas a mano:** guarda: 0.20 − 0.02 = 0.18 mm · latido: 65,536 números a 5 por segundo dan la vuelta en 3.6 horas, por eso se compara «distinto» y no «mayor» (el PLC de mentiras también da la vuelta: la banda no se detiene al pasar de 65,535 a 0) · 50.17 mm viaja como 50,170 en el registro, y lo más que cabe son 65.534 mm (65,535 es «no hay») · con 1 s de tolerancia, ¿cada cuánto conviene latir?
- **Números sanos:** el turno de tres placas tarda 1.0 s y sale pasa, se aparta, pasa. Tras apagar y prender el PLC, vuelve en 2 a 3 s, porque la espera es de 2 s (medido aquí). El segundo sin latido viene del kit de Arma (`celda.st`); el plazo de 2 s es un **supuesto**.

---

### 5.3 `laser-ver` · El láser: ver

- **Ruta:** `/vision-industrial/laser-ver/` · etapa Datos.
- **Meta:** de una placa y una línea de luz, a una foto simulada; y de la foto, a la fila exacta de la línea en cada columna.
- **Necesita:** `base-1` (la foto como tabla y las fracciones de píxel). **Llega resuelto:** `Pieza`, el disparo (`CamaraSim.posiciones`), `config.toml` y el visor.

| Paso | Qué hace la persona | Conceptos que se explican ahí |
|---|---|---|
| 0 | Prende el visor y mira una pieza buena y una mala: `python3 visor/servidor.py --abrir` y, en otra terminal, `python3 visor/demos/demo.py` (es una grabación; no pide nada escrito) | triangulación: por qué una línea se dobla con la altura |
| 1 | Las cuentas del lente | aumento, distancia de trabajo; cuña (Scheimpflug), que ya viene escrita |
| 2 | Del punto real al píxel. **Primera vez en el visor:** `uv run correr.py ver` dibuja la línea donde la pone tu `a_pixel` | perspectiva |
| 3 | Lo que la cámara no alcanza a ver | sombra (oclusión) |
| 4 | Dibuja la foto | reflectancia, saturación, moteado. El ruido de disparo solo se nombra: `sensor_sim.py` no lo dibuja, porque es un 1.5 % contra el 57 % del grano |
| 5 | Dos límites que no se arreglan programando: el grano del láser y la prisa de la cámara | piso del moteado, perfiles por segundo, por qué menos filas es más rápido |
| 6 | El pico con una parábola | subpíxel |
| 7 | El pico con centro de gravedad, y cuándo decir «no sé». Primero con un `for`; luego sin él, hasta que pase `rapido` | centro de gravedad, ventana, dudoso, vectorizar (`img[k, np.arange(n)]`) |
| 8 | Lo revisa todo junto y lo ve en el visor | — |

<!-- funciones:laser-ver -->

**`optica`** · paso 1 · `pipeline/geometria.py` · a medias

`Optica.__init__(c)`

- Hace: Las cuentas de la triangulación, desde la configuración. Solo escribes los cuatro huecos.
- Entra: `c`: la sección `[optica]` de config.toml. El ángulo viene en grados; `focal`, `campo` y `pixel`, en mm
- Sale: deja en el objeto `sen`, `cos`, `aumento`, `distancia` (mm), `px` (mm) y `fila_mm` (mm). Ya vienen escritas `f_px` (la focal en píxeles: 7,776), `cuna` (5.96°) y `sigma` (1.18 filas)
- Prueba: con la configuración del proyecto, cada una por su nombre: aumento 0.0731, distancia 367 mm, `px` 47.2 µm y `fila_mm` 82.3 µm
- Error típico: pasar los grados directo a `math.sin`, que espera radianes

**`a_pixel`** · paso 2 · `pipeline/geometria.py`

`Optica.a_pixel(y, z)`

- Hace: Un punto (y, z) del plano del láser cae en esta (columna, fila).
- Entra: `y`, `z` en mm; números o listas. Usa `self.distancia`, `self.f_px`, `self.sen` y `self.cos`
- Sale: (columna, fila) en píxeles, con decimales
- Prueba: (0, 0) cae en el centro (719.5, 79.5); subir la pieza baja el número de fila; 3 mm arriba son 36.7 filas; lo más cerca de la cámara se ve más grande
- Error típico: poner el signo al revés: en una imagen la fila 0 está arriba

**`sombra`** · paso 3 · `pipeline/pieza.py`

`sombra(z, paso, angulo)`

- Hace: Dónde la cámara no ve la línea porque algo más alto le tapa el punto.
- Entra: `z` (perfil, columna) en mm; `paso` en mm entre perfiles; `angulo` en grados
- Sale: tabla de verdadero o falso, del tamaño de `z`; verdadero = tapado
- Prueba: una zanja de 2 mm de hondo tapa 1.4 mm (2 × tan 35°); a más ángulo, más sombra; una placa plana no tapa nada
- Error típico: mirar para el lado contrario: tapa lo que ya pasó, el índice menor

**`cuadro`** · paso 4 · `pipeline/sensor_sim.py` · a medias

`CamaraSim.cuadro(z, rho, tapado)`

- Hace: Dibuja la línea del láser como la ve el sensor. Solo escribes los cuatro huecos.
- Entra: `z` en mm, `rho` (reflectancia) y `tapado`, uno por columna
- Sale: foto de 160 × 1440, `uint8`
- Prueba: la línea cae donde dice `a_pixel` a ± 0.1 filas; con el doble de exposición brilla el doble hasta llenarse; las columnas tapadas quedan en el fondo; el grano hace variar el brillo de un píxel alrededor de 57 %
- Error típico: tratar `senal_ref` como niveles: es qué parte de lo que cabe en el píxel (el pozo) se llena, de 0 a 1

**`moteado`** · paso 5 · `pipeline/geometria.py`

`Optica.moteado()`

- Hace: El piso de error que pone la luz del láser, aunque la cámara sea perfecta.
- Entra: nada; usa `focal`, `numero_f`, `distancia`, `longitud_onda` y `sen`
- Sale: mm por punto
- Prueba: 21.5 µm con la configuración; al abrir el lente (número f menor) baja
- Error típico: confundir el ángulo de la cámara con el ángulo que abre el lente: son dos senos distintos

**`perfiles_max`** · paso 5 · `pipeline/geometria.py`

`perfiles_max(cfg, filas=None)`

- Hace: Cuántos perfiles por segundo da la cámara: manda lo más lento entre leer y exponer.
- Entra: `cfg`; `filas`, o las de la configuración. De `cfg["lectura"]`: `fijo_us`, `fila_us` y `muerto_us`, los µs que pasan entre cerrar una exposición y abrir la siguiente
- Sale: perfiles por segundo
- Prueba: 1,227 con 160 filas; con 400 filas, 569; con exposición de 2,000 µs manda la exposición: 495
- Error típico: sumar leer y exponer: esta cámara expone mientras lee

**`parabola`** · paso 6 · `pipeline/pico.py`

`parabola(img)`

- Hace: Pasa una parábola por el píxel más brillante y sus dos vecinos.
- Entra: `img` (filas, columnas)
- Sale: fila con decimales, una por columna
- Prueba: sin grano, el error baja de 24 µm a 2 µm; con grano se queda en 52 µm; una columna plana no divide entre cero
- Error típico: restar en `uint8`: el resultado da la vuelta en 256

**`extraer`** · paso 7 · `pipeline/pico.py`

`extraer(img)`

- Hace: La fila exacta de la línea en cada columna, y nan donde no se sabe. Primero con un `for`; en la revisión `rapido`, sin él.
- Entra: `img` (160, 1440) `uint8`
- Sale: (`fila` con decimales o nan, `brillo` de 0 a 255, `dudoso` verdadero o falso), uno por columna
- Prueba: 25 µm o menos con grano; sin línea, nan; en la primera y la última fila, nan. Con otra línea a más de `LEJOS` = 7 filas del pico, que llegue a `PARTE` = 0.25 de su brillo y pase de `UMBRAL`: dudoso y nan
- Error típico: quedarte con el pico más alto cuando hay dos: el reflejo puede brillar más que la línea

Revisiones del programa completo:

| id | paso | qué revisa |
|---|---|---|
| `mundo` | 0 | el kit está completo y el visor trae su página |
| `rapido` | 7 | `extraer` tarda menos de 1.5 ms por foto, la mejor de varias vueltas. A 1,000 fotos por segundo hay 1 ms; el resto es margen para una compu lenta |
| `luz` | 8 | una placa de prueba: brillo entre 40 y 250, menos de 5 % de columnas llenas y un fondo de menos de 8 niveles |
| `huecos` | 8 | en esa placa se pierde menos de 2 % de las columnas |
| `altura` | 8 | un escalón de 3 mm mide 3.0 ± 0.1 con tu geometría (la perspectiva deja 0.02; la estación que sigue la quita) |
| `ritmo` | 8 | la cámara da al menos los perfiles que pide la banda: velocidad ÷ pulso |

<!-- fin -->

**Fallas** (placa plana; sana: brillo 102, 1.3 % de columnas llenas, 0 % de huecos, 1,227 perfiles por segundo)

| Id | Tipo | Check | Qué se ve (medido aquí) | Se arregla |
|---|---|---|---|---|
| `laser-cansado` | mundo | `luz` | `luz=0.1`: brillo 12 y 62 % de huecos | `manos laser` |
| `linea-llena` | config | `luz` | exposición de 600 µs: 98 % de columnas llenas. El pico aguanta (22 µm): el daño es que ya no sabes cuánta luz hay | `optica.exposicion` a 100 |
| `reflejo` | mundo | `huecos` | `reflejo=[30, 600, 760]`: 10.2 % de huecos en un solo lugar, lejos de la línea | `manos reflejo` |
| `salpicadura` | mundo | `huecos` | `tapadas=[620, 740]`: 8.3 % de huecos, siempre en las mismas columnas y sin luz | `manos ventana` |
| `camara-girada` | mundo | `altura` | `angulo_extra=-5`: el escalón de 3 mm mide 2.64 | `manos camara` |
| `franja-ancha` | config | `ritmo` | 400 filas: la cámara da 569 perfiles por segundo y la banda pide 1,000 | `optica.filas` a 160 |

Bajar el ángulo **en la configuración** no sirve como falla: el simulador usa el mismo número y todo cuadra. Tiene que ser `angulo_extra`, en el mundo. Falla de repuesto: `fondo=20` (luz de afuera) deja 62.7 % de huecos y un fondo de 22 niveles.

- **Visor:** `uv run correr.py ver` después de los pasos 2, 3, 4, 6 y 7. Dibuja con lo que ya está escrito y dice qué falta: la línea limpia con `a_pixel`, los pedazos que faltan con `sombra`, la foto con grano con `cuadro`, y la línea y la nube con `parabola` o `extraer`. Al final el visor dice «Nadie contestó»: es correcto, decidir es de la estación que sigue. `ver` va a cámara lenta cuando el visor está prendido (unos 6 s por placa) y compara recetas: `--receta pixel`, `--receta parabola`, `--receta extraer`. Con moteado, el píxel más brillante se ve como una línea **nerviosa**; la **escalera** limpia solo sale con `--sin-grano`, y se dice que un láser de verdad no se deja apagar el grano. `ver --poro` pasa solo los 5 mm del poro, muy despacio, para ver la sombra.
- **El instrumento, `uv run correr.py placa`:** (`mundo/placa.py`, para las cuatro estaciones del láser) toma 20 fotos de una placa plana y una con un bloque de 3 mm, y dice brillo, columnas llenas, huecos (regados, o de qué columna a qué columna, con su brillo y su fila), lo que mide el bloque y el ritmo. Con eso se diagnostican las seis fallas. Con `reflejo`, 7 % de las columnas afectadas no salen `nan`: el grano apaga la línea y `extraer` le cree al reflejo, 4 mm arriba. En la franja oscura junto al cordón es peor, porque la línea no llega a `PARTE` del reflejo. Se dice en la página.
- **`rapido`:** la mejor de unas 30 vueltas. Aquí tardó 0.47 ms con la Mac libre y 1.4 ms de promedio con la Mac ocupada. El mensaje: «3.1 ms por foto y aquí se acepta menos de 1.5 (en la línea hay 1): quita el `for` sobre las columnas».
- **Reto (solo):** las 8 funciones, y elegir **una** exposición para una banda donde pasan placas normales y placas que regresan un tercio de la luz (0.35). Se defiende con el brillo y las columnas llenas de las dos (`uv run correr.py placa --refleja 0.35 --exposicion N`), no con la vista. Con 100 µs la opaca brilla 37 y no llega a los 40 que pide `luz`; con 130 la normal ya tiene 5.8 % de columnas llenas, y se acepta 5. La ventana es angosta: con 120 salen 44 y 3.8 %.
- **Cuentas a mano:** 68 ÷ 1440 = 47.2 µm por píxel · 47.2 ÷ sen 35° = 82.3 µm por fila · 3 mm ≈ 36 filas (con la perspectiva, 36.7) · 100 mm/s ÷ 0.1 mm = 1,000 perfiles por segundo contra 1,227 · zanja de 2 mm: 2 × tan 35° = 1.4 mm de sombra.
- **Números:** aumento, distancia, moteado y cuña, en `kit/salida/geometria.txt`. Errores del pico (24, 2 y 0.3 µm sin grano; 60, 52 y 23 con grano), en `kit/salida/pico.txt`. La cámara y su velocidad, en `hechos.json` con su ficha. Reflectancia, grano y piezas son **supuestos** del simulador.

---

### 5.4 `laser-decidir` · El láser: decidir

- **Ruta:** `/vision-industrial/laser-decidir/` · etapa Modelo.
- **Meta:** de filas a milímetros, de milímetros a medidas del cordón, y de ahí a un veredicto con la norma.
- **Necesita:** `laser-ver`. **Llega resuelto:** la óptica, el sensor y el pico; de `calibra.py`, el dibujo del peine y las barridas; `perfil_de_pie`.

| Paso | Qué hace la persona | Conceptos que se explican ahí |
|---|---|---|
| 0 | Mide con la fórmula del paso anterior y ve que no alcanza | por qué se calibra |
| 1 | Aplica una matriz | homografía, coordenadas homogéneas |
| 2 | La calcula con puntos conocidos | mínimos cuadrados, valores singulares; centrar y escalar los puntos es buena costumbre, pero aquí no cambia nada (medido con 20 puntos y 0.05 píxeles de ruido: 5.1 µm el peor caso, con y sin). No se califica |
| 3 | Encuentra las esquinas del peine | ajustar rectas y cruzarlas |
| 4 | Arma la nube | por qué un hueco no se rellena |
| 5 | Endereza la placa y encuentra las orillas del cordón | ajuste robusto, qué hace una salpicadura |
| 6 | Busca poros | región conectada, tamaño mínimo |
| 7 | Mide el cordón: junta todo lo anterior | alto, ancho, socavado |
| 8 | Decide con la norma | ISO 5817, niveles B, C y D, guarda |
| 9 | Corre el lote | — |

<!-- funciones:laser-decidir -->

**`a_mm`** · paso 1 · `pipeline/calibra.py`

`a_mm(h, col, fila)`

- Hace: Lleva columnas y filas a milímetros con la matriz de calibración.
- Entra: `h` de 3 × 3; `col`, `fila` en píxeles, números o listas
- Sale: (y, z) en mm
- Prueba: la matriz identidad no cambia nada; una matriz con perspectiva da los valores hechos a mano; un nan sigue siendo nan
- Error típico: olvidar dividir entre el tercer renglón: sin eso no hay perspectiva

**`homografia`** · paso 2 · `pipeline/calibra.py`

`homografia(px, mm)`

- Hace: La matriz de 3 × 3 que lleva píxeles a milímetros, desde pares de puntos conocidos.
- Entra: `px` (n, 2) columna y fila; `mm` (n, 2) y, z; cuatro pares o más
- Sale: matriz de 3 × 3 con `h[2, 2]` = 1
- Prueba: recupera una matriz conocida con 8 puntos y sin ruido; con 20 puntos y ruido de 0.05 píxeles se equivoca menos de 8 µm; `h[2, 2]` vale 1
- Error típico: equivocarse en un signo al armar los renglones; o, si centras los puntos, no deshacerlo al final con `inv(tb) @ h @ ta`

**`vertices`** · paso 3 · `pipeline/calibra.py` · a medias

`vertices(fila)`

- Hace: Las esquinas del peine, donde se cruzan sus flancos. Solo escribes los dos huecos.
- Entra: `fila`: la línea sobre el peine, una por columna
- Sale: lista de (columna, fila, ¿es cima?)
- Prueba: un peine dibujado, con una pizca de ruido: al menos 11 esquinas, cada una a menos de media columna de su lugar, y sin confundir cima con valle; con un flanco casi sin puntos, sus dos esquinas se pierden y las demás siguen bien
- Error típico: tomar el punto más alto: la punta casi nunca cae justo en una columna, y un lente de verdad además la redondea

**`nube`** · paso 4 · `pipeline/mide.py`

`nube(filas, h)`

- Hace: Pasa los perfiles de píxeles a alturas en una malla pareja, sin inventar lo que no se vio.
- Entra: `filas` (perfiles, columnas); `h`
- Sale: tabla (perfiles, `Y`) en mm; nan donde no hubo línea
- Prueba: una placa inclinada sale con su pendiente; un hueco de 20 columnas queda en nan y no se rellena; un perfil con menos de 200 puntos sale todo nan
- Error típico: dejar que `np.interp` rellene los huecos: te inventa una placa sana

**`enderezar`** · paso 5 · `pipeline/mide.py`

`enderezar(z)`

- Hace: Quita la inclinación de cada placa: lo que queda es la altura sobre ella.
- Entra: `z` (perfiles, `Y`) en mm
- Sale: tabla igual, en mm sobre la placa
- Prueba: dos placas dobladas 0.5° y 0.2° con un cordón de 1.5 mm: la placa queda en 0 ± 0.01 y el cordón en 1.5; una salpicadura no la mueve
- Error típico: ajustar una sola recta a las dos placas: cada una se dobló por su lado

**`orillas`** · paso 5 · `pipeline/mide.py`

`orillas(h, c)`

- Hace: Dónde empieza y dónde acaba el cordón en cada perfil.
- Entra: `h` (perfiles, `Y`) altura en mm, sin nan; `c`: el centro del cordón en mm
- Sale: [izquierda, derecha], cada una una lista en mm
- Prueba: un cordón parabólico de 10 mm de ancho: las orillas en ± 5.0 a ± 0.1; el mismo, con la placa 0.05 mm arriba y ruido de 0.01: ± 5.1 a ± 0.2
- Error típico: buscar donde la altura llega a 0: si la placa quedó una centésima arriba, no llega nunca

**`poros`** · paso 6 · `pipeline/mide.py`

`buscar_poros(h, lejos, paso)`

- Hace: El hueco más grande: un lugar que cae de golpe o que la cámara no alcanza a ver.
- Entra: `h` (perfiles, columnas del cordón) en mm; `lejos`: perfiles que sí cuentan; `paso` en mm
- Sale: dimensión mayor en mm, o 0
- Prueba: poros de 1.3, 1.8 y 2.5 mm salen a ± 0.25; un punto suelto no cuenta; un hueco sin luz del mismo tamaño cuenta igual
- Error típico: medir solo lo que se ve hondo: el borde del poro tapa el fondo y llega como nan

**`medir`** · paso 7 · `pipeline/mide.py` · a medias

`medir(filas, h, paso)`

- Hace: Junta todo y saca largo, alto, ancho y socavado. Solo escribes los cuatro huecos.
- Entra: `filas` (perfiles, columnas); `h`; `paso` en mm entre perfiles
- Sale: (`Medida`, `sobre`)
- Prueba: piezas simuladas de 30 mm: alto 1.56, ancho 10.05, socavado 0.74 donde hay 0.75; largo exacto a un perfil; sin pieza, largo 0
- Error típico: tomar el máximo de todo: un solo punto malo se vuelve el alto del cordón

**`limites`** · paso 8 · `pipeline/norma.py`

`limites(nivel, espesor, ancho)`

- Hace: Los tres límites de ISO 5817 para esta pieza.
- Entra: `nivel` "B", "C" o "D"; `espesor` y `ancho` en mm
- Sale: diccionario con `alto`, `socavado` y `poro` en mm
- Prueba: nivel C, 6 mm de placa y 10 de cordón: 2.5, 0.5 y 1.2; con placa gruesa manda el tope
- Error típico: olvidar el tope: la norma dice «esto, pero nunca más de»

**`decidir`** · paso 8 · `pipeline/norma.py`

`decidir(m, cfg, perdidos=0)`

- Hace: OK, NG o SIN MEDIDA, con sus causas. Primero se duda del sistema y luego de la pieza.
- Entra: `m`: Medida; `cfg`; `perdidos`: disparos sin foto
- Sale: (resultado, lista de causas)
- Prueba: largo de 304, 13 % de puntos perdidos, orilla sin ver, un nan o un disparo perdido: SIN MEDIDA; socavado de 0.47 con límite 0.50 y guarda 0.05: NG; una pieza con dos defectos dice los dos
- Error típico: contestar por los defectos antes de dudar: juzgas la pieza por la mitad que viste

Revisiones del programa completo:

| id | paso | qué revisa |
|---|---|---|
| `mundo` | 0 | el kit está completo y pasa lo de la estación anterior |
| `bloque` | 9 | con la calibración guardada, el bloque de 3 mm mide 3.00 ± 0.03 |
| `lote` | 9 | seis piezas de 60 mm: cada una sale con el resultado que le toca |
| `plano` | 9 | lo que dice config.toml de la pieza, la norma y la cámara es lo del plano |

<!-- fin -->

**Fallas.** El `lote` son seis piezas de **60 mm**, para que quepa en el tiempo: en la prueba se pone `cfg["pieza"]["largo"] = 60`. Con la solución salen así, y dibujarlas y medirlas tarda unos 4 s en esta Mac, y unos 45 s con el visor prendido (`tope=90`, para una compu lenta):

| Pieza (`largo=60`) | Sale |
|---|---|
| `Pieza("buena")` | OK |
| `[("socavado", 20, 40, .47, 1)]` | NG: 0.47 contra 0.45 |
| `[("socavado", 20, 40, .75, 1)]` | NG: mide 0.74 |
| `[("poro", 30, .5, 1.8, 1.4)]` | NG: mide 1.70 contra 1.15 |
| `[("falta", 25, 33)]` | NG: faltan 7.6 mm |
| `[("socavado", 20, 40, .9, 1), ("hollín", 18, 42, 4.5, 7.5)]` | SIN MEDIDA: la orilla no se ve |

La calibración es la de ayer: se guarda con `uv run correr.py calibra` y va en `prepara.json`.

| Id | Tipo | Check | Qué se ve (medido aquí) | Se arregla |
|---|---|---|---|---|
| `camara-golpeada` | mundo | `bloque` | `angulo_extra=0.5` y `ladeo=1.0` (un grado de lado): el bloque de 3 mm mide 3.037, una placa plana sale 1.83 mm más baja de un lado y la nube se ve chueca en el visor. Ningún veredicto cambia | `manos camara`, o volver a calibrar: `correr.py calibra` usa la cámara de hoy, y el bloque regresa a 3.000 |
| `calibracion-ajena` | infra | `bloque` | la calibración es de otra cámara (33°): el bloque mide 3.157 | `uv run correr.py calibra` |
| `nivel-d` | config | `plano` (y `lote`) | `calidad.nivel="D"`: pasan el 0.47, el 0.74 y el poro de 1.70 | `calidad.nivel` a C |
| `sin-guarda` | config | `lote` (y `plano`) | `calidad.incertidumbre=0`: pasa el socavado de 0.47, a 0.03 del límite | `calidad.incertidumbre` a 0.05 |
| `placa-gruesa` | config | `plano` (y `lote`) | `pieza.espesor=10`: el límite del poro sube a 2.0 y pasa el de 1.70 | `pieza.espesor` a 6 |
| `ojos-cerrados` | config | `lote` | `calidad.pie_max=1.0`: pasa la del hollín, aunque la orilla no se vio. Con 0.15 da SIN MEDIDA. Con 0.9 **no** sirve como falla: todavía la atrapa | `calidad.pie_max` a 0.15 |

No uses una pieza «alta» de 2.55 mm: el cordón tan alto se confunde con un poro de 3.8.

**Lo que agregó la construcción** (piloto 4):

- `mundo/lote.py` (`uv run correr.py lote`): las seis piezas, con `--pieza N`, `--defecto "socavado 20 40 0.6 1"` y `--chueco`, que inclina la calibración sin tocar la guardada. Usa lo que ya esté escrito y dice qué falta. Trae `LOTE`, `filas_de()` y `tu_config()`.
- `mundo/patron.py` (`uv run correr.py patron`): mide un bloque de 3 mm, un escalón de 3 mm, 40 mm a lo ancho y una placa plana, con la fórmula y con la calibración guardada, y dice con qué ángulo se calibró. La primera vez es el paso 0: la fórmula da 3.020 hacia arriba y 2.980 hacia abajo.
- `mundo/plano.toml`: el plano de la pieza, inventado. Contra él compara el check `plano`, que solo dice cuántos datos no coinciden. Trae también `optica.angulo`: la cámara simulada toma su ángulo de `config.toml`, así que con `calibracion-ajena` bastaba poner 33 en la configuración para que el bloque midiera 3.000 sin calibrar nada. Ahora ese arreglo deja `plano` en rojo. Una estación que cambie el ángulo a propósito cambia los dos archivos.
- `buscar_poros` tiene un límite heredado de `mide.py`: con un cordón sano de 2.3 mm de alto inventa un poro de 1.30 en la orilla de `cordon`, porque ahí `promedio` ya no tiene vecinos de afuera. Con 2.0 mm o menos no cambia ningún veredicto. La página lo dice.
- Un `socavado` empieza y acaba en rampa de 2 mm: con menos de 4 de largo no llega a lo hondo que se pide.
- `mundo.py`: clave nueva `ladeo` (grados que la cámara quedó de lado) y `camara(cfg, semilla, giro)`.
- La calibración se guarda en `pipeline/datos_generados/calibracion.json`; el programa la imprime relativa a `pipeline/`. `mundo/otra_celda.json` es la de 33°.
- Las tres estaciones que siguen heredan `lote`, `patron` y `plano.toml`.

- **Visor:** `v.perfil(y, z)` desde el paso 4. La nube es la prueba visual. Si olvidas el ángulo, el alto sale 0.90 en vez de 1.56. Con la calibración inclinada, la nube sale chueca pero el alto y el socavado casi no cambian, porque `enderezar` lo quita: esa es la lección.
- **Reto (solo):** las 10 funciones, y una pieza nueva: con `Pieza("mía", [...], largo=60)` fabrica un defecto que tu programa no vea, y explica por qué no lo ve.
- **Cuentas a mano:** nivel C, placa de 6 mm, cordón de 10: alto 1 + 0.15 × 10 = 2.5; socavado 0.5; poro 0.2 × 6 = 1.2 · con guarda, el socavado se rechaza desde 0.45 · placa doblada 0.5°: a 10 mm sube 0.087 mm, casi dos guardas.
- **Números:** límites en `hechos.json`, con su fuente (ISO 5817). Calibración: 33 esquinas, 0.7 y 0.8 µm de error, en `kit/salida/calibra.txt`. Pieza buena de 30 mm: alto 1.56, ancho 10.05. Poros de 1.3, 1.8 y 2.5 mm: salen 1.3, 1.7 y 2.4 (medido aquí).

---

### 5.5 `laser-conectar` · El láser: conectar

- **Ruta:** `/vision-industrial/laser-conectar/` · etapa API. **Ya está:** página y kit completos.
- **Meta:** que la foto se tome por avance y no por reloj, que el PLC reciba cada resultado a tiempo, y escribir dos partes del PLC.
- **Necesita:** `base-2` y `laser-decidir`. **Llega resuelto:** `enlace_plc.py` completo, `calibra.py`, `mide.py`, `norma.py`; el `ciclo` y `no_te_caigas` de la base (`mundo/servicio.py`). `CamaraSim.posiciones`, que en las dos anteriores venía hecha, **aquí se vacía**.

| Paso | Qué hace la persona | Conceptos que se explican ahí |
|---|---|---|
| 0 | Ve dos grabaciones (`demo.py disparo` y `silencio`) y los ocho casos: `correr.py casos`, con la columna «tu Celda» en «todavía no» | celda, fotocelda, encoder |
| 1 | Dispara por encoder o por reloj | encoder, pulso, disparo perdido |
| 2 | Ve cuánto mide la pieza con cada uno: `correr.py disparo` y `banda` | — |
| 3 | Deja números y bitácora | métrica, renglón JSON, escribir y luego renombrar |
| 4 | Late mientras calcula: `correr.py silencio` | hilo, hilo daemon |
| 5 | Junta todo en una pieza | — |
| 6 | Escribe la lógica de la celda en Python: `correr.py casos --cuenta 5` | vuelta del PLC, flanco, fila de piezas, nace mala, contador que da la vuelta |
| 7 | Escribe el latido y la decisión en el lenguaje del PLC | texto estructurado (IEC 61131-3), temporizador |
| 8 | Lo corre junto y en tiempo real: `gemelo` en una terminal y `linea` en otra; opcional, la misma `linea` contra el PLC de software | tiempo real |

<!-- funciones:laser-conectar -->

**`posiciones`** · paso 1 · `pipeline/sensor_sim.py`

`CamaraSim.posiciones(largo, velocidad=None, reloj=False)`

- Hace: En qué milímetro de la pieza cae cada disparo, por encoder o por reloj.
- Entra: `largo` en mm; `velocidad(s)`: mm/s según el lugar de la banda; `reloj`: disparar por tiempo
- Sale: arreglo de numpy con los mm. Suma en `self.perdidos` los pulsos que llegaron cuando la cámara aún leía
- Prueba: por encoder, unas 3,000 fotos aunque la banda frene; por reloj a 120 mm/s, 2,500; por encoder a 150 mm/s se pierde una de cada dos
- Error típico: suponer que la cámara guarda el pulso que llegó antes de tiempo: lo ignora

**`largo_medido`** · paso 2 · `pipeline/disparo.py`

`largo_medido(cfg, velocidad, reloj)`

- Hace: Los milímetros que tu programa CREE que mide la pieza: fotos por paso.
- Entra: `cfg`; `velocidad(s)` o None; `reloj`
- Sale: (mm, disparos perdidos)
- Prueba: reloj a 120 mm/s: 250.0; reloj con la banda que frena: 433.3; encoder: 300 en los dos
- Error típico: contar también los perdidos: el programa no sabe que existieron

**`guardar`** · paso 3 · `pipeline/metricas.py`

`Metricas.guardar(renglon)`

- Hace: Un renglón por pieza, y las métricas de golpe, nunca a medias.
- Entra: `renglon`: diccionario de la pieza
- Sale: nada. Agrega a `piezas.jsonl` el renglón con su `"hora"` (`time.time()`) y reemplaza `soldadura.prom`
- Prueba: dos piezas dan dos renglones JSON con su hora; el .prom trae HELP y TYPE una vez por métrica; mientras se escribe, quien lo lee ve el anterior completo
- Error típico: escribir directo sobre el .prom: quien lo recoge lo lee a la mitad

**`latiendo`** · paso 4 · `pipeline/inspecciona.py`

`latiendo(trabajo, latir, tope)`

- Hace: Hace la cuenta en otro hilo y late mientras espera, con un tope.
- Entra: `trabajo()`; `latir()`; `tope` en segundos
- Sale: lo que regrese `trabajo()`. Truena con `TimeoutError` si pasa de `tope`
- Prueba: una cuenta de 0.8 s: nunca pasan más de 0.3 s sin latir; si la cuenta truena, su error llega completo; si pasa del tope, avisa en ese momento y el programa puede terminar aunque la cuenta siga trabada
- Error típico: usar `with ThreadPoolExecutor()`: al salir del `with` espera a la cuenta trabada. Y sin el `with`, el aviso sí llega, pero Python no se cierra hasta que ella acabe

**`una`** · paso 5 · `pipeline/inspecciona.py` · a medias

`Inspector.una(pieza, cuadros, perdidos=lambda: 0)`

- Hace: Una pieza completa del láser. Ya escribiste su hermana en la base; aquí son tres huecos.
- Entra: `pieza`; `cuadros`; `perdidos()`
- Sale: (resultado, causas, Medida), entregado y guardado
- Prueba: pieza buena, con defecto, cámara que truena y cuenta que truena: las cuatro se entregan y dejan su renglón, y las dos que tronaron llevan `Medida()` vacía, no la mitad de una; si la red se cae al entregar, el renglón queda con `"entregada": false`; late al menos cada 0.5 s
- Error típico: contar los perdidos desde que arrancó el programa: una falla de ayer aparta todas las de hoy

**`celda`** · paso 6 · `pipeline/celda_sim.py` · a medias

`Celda.ciclo(fotocelda, pulsos, latido, estado, res_pieza, resultado, reponer=False, seguridad=True, avance=False)`

- Hace: Una vuelta del PLC: pide, escucha y empuja. Solo escribes los dos huecos.
- Entra: las señales de este ciclo: fotocelda, pulsos del encoder, latido, estado, número de pieza, resultado y botones
- Sale: nada; deja `Pide`, `Pieza`, `Enterado`, `Empuja` y `MarchaBanda`
- Prueba: los ocho casos de la celda, y 12,000 vueltas grabadas con la solución (`mundo/traza.py`): si algo no es igual, dice en qué vuelta, qué variable y qué estaba pasando
- Error típico: aceptar una respuesta sin mirar su número: una pieza mala hereda el OK de la anterior

**`st-latido`** · paso 7 · `pipeline/plc/celda.st`

`region latido`

- Hace: Lo mismo que el PLC hace con el latido y el botón, ahora en texto estructurado.
- Entra: `Latido`, `Estado`, `SeguridadOk`, `Avance`, `Reponer`, `Fotocelda`
- Sale: `Muerta`, `Vaciar`, `NgSeguidas`
- Prueba: tu región sola contra las mismas 12,000 vueltas: lo que hacen las demás regiones se toma de la grabación, así que puede pasar aunque `decidir` siga vacía
- Error típico: escribir `=` para asignar: en ST se asigna con `:=` y se compara con `=`

**`st-decidir`** · paso 7 · `pipeline/plc/celda.st`

`region decidir`

- Hace: El hueco 2 de tu Celda, en texto estructurado.
- Entra: `Pide`, `Estado`, `ResPieza`, `Resultado`, `PulsosBanda`, `Entro`
- Sale: `Buena[Turno]`, `NgSeguidas`, `Pide`, `Enterado`
- Prueba: tu región sola contra la grabación; ahí el contador del encoder da la vuelta con una pieza a medias
- Error típico: comparar `PulsosBanda > Entro + plazo`: falla cuando el contador regresa a 0; la resta sí aguanta

Revisiones del programa completo:

| id | paso | qué revisa |
|---|---|---|
| `mundo` | 0 | el kit está completo y pasa lo de las estaciones anteriores |
| `disparo` | 8 | una pieza de 300 mm sale de 300 ± 2 y sin disparos perdidos |
| `conexion` | 8 | el host y el puerto de config.toml llevan al PLC |
| `turno` | 8 | cuatro piezas por tu ciclo de la base y tu Inspector: cada una con su resultado y dentro del plazo |
| `plc` | 8 | opcional, con Docker: tu celda.st compila y pasa las cuatro pruebas en el PLC de software |

<!-- fin -->

**Texto estructurado sin Docker.** `mundo/leest.py` lee el `celda.st` de la persona y lo corre vuelta por vuelta. `mundo/traza.py` trae 12,000 vueltas grabadas con la solución: respuestas con el número de otra pieza, SIN MEDIDA, tres malas seguidas, respuestas que no llegan, un latido que se calla, botones a destiempo y el contador que da la vuelta.

```python
from traza import contra_celda, contra_region
mal = contra_celda(Celda)                      # celda:      None, o la primera diferencia con palabras
mal = contra_region(texto, "latido")           # st-latido:  esa región sola; las demás salen de la grabación
```

Cada función se prueba aparte: `st-latido` puede pasar con `decidir` vacía. Se compara contra la grabación y no contra la `Celda` de la persona, porque el mismo malentendido en las dos se daría la razón. Da igual mayúsculas o minúsculas; avisa si se guarda un número en un BOOL, y otros editores rechazan más cosas. Mientras diga `Falta;`, está vacía; si hay un error, dice el renglón. Probado con ocho versiones malas de la Celda y trece del texto estructurado: las 21 fallan. **No es un compilador**: eso lo hace el paso opcional.

**Fallas** (pieza de 300 mm; sana: 300.1 y 0 perdidos)

| Id | Tipo | Check | Qué se ve (medido aquí) | Se arregla |
|---|---|---|---|---|
| `por-reloj` | mundo | `disparo` | `reloj=True` y banda a 120 mm/s: mide 250.0 y no se perdió nada | `manos disparo` |
| `banda-rapida` | mundo | `disparo` | `velocidad=150`: mide 150.1 y faltan 1,500 | `manos banda` |
| `rueda-gastada` | mundo | `disparo` | `rueda=0.985`: mide 304.6 y no se perdió nada | `manos rueda` |
| `cable-de-red` | mundo | `disparo` | `se_pierden=0.02`: mide 294.5 y faltan 56, salteados | `manos cable` |
| `puerto-ajeno` | config | `conexion` | `plc.puerto=5503`: «no contesta el PLC» | `plc.puerto` a 5502 |
| `plazo-corto` | mundo | `turno` | `plazo=0.3`: las cuatro se apartan con «no hubo respuesta», aunque dos eran buenas | `manos plazo` |

Las cuatro primeras dan el mismo check a propósito: se distinguen por el largo **y** por los disparos perdidos. Eso es lo que se practica.

**El `turno` usa piezas de 60 mm con las fotos ya dibujadas** (`fotos = list(cam.pasar(p))` antes de pedir la pieza), y las entrega al paso de la banda: 0.6 s por pieza. Así un plazo de 0.3 s siempre queda corto, en cualquier compu. Dibujarlas tarda más que medirlas: con la Mac ocupada, cuatro piezas de 60 mm sin dibujar antes tardaron hasta 2.8 s cada una, y las de 300 mm se pasaron del plazo de 5.5 s.

**Programas nuevos de la estación** (en `vision-mundo/laser/`; `laser-planta` los hereda):

| Programa | Qué hace |
|---|---|
| `banda [--velocidad V] [--reloj] [--ver]` | Lo que verías con cinta métrica y tacómetro, y qué patrón siguen los disparos perdidos. Es la herramienta de Romper |
| `casos [--cuenta N] [--piezas "100 pasa, 700 callada"] [--reponer 0.1,20]` | Los ocho casos contra lo que debe pasar, uno contado paso a paso, o uno inventado |
| `silencio [--tarda S]` | Cuánto se calla el programa durante una cuenta, con y sin `latiendo` |
| `gemelo [--segundos N]` | La `Celda` de la persona, cada 20 ms, por Modbus TCP en el 5502. Mismos registros que el PLC de Docker |
| `linea [--piezas 0,1] [--tarda S] [--callada]` | `planta/maquina.py` más el programa de visión, en tiempo real, contra el PLC que esté prendido. Las fotos siguen al encoder del PLC. Cada dibujo se repite 10 veces: por eso ahí el poro sale de 2.00 y el socavado de 0.76 |

**El lector de texto estructurado (`laser/leest.py`)** se comparó con el compilador de la planta (STruC++). Los dos rechazan `%`, `+=` y `IF Pide THEN` con `Pide` de tipo UINT; los dos aceptan `T#1.0s`, `TIME#1s` y los comentarios con `//`. Hay una diferencia a propósito: `NOT Estado = 0` compila y pasa las cuatro pruebas de la planta, pero en la norma `NOT` va antes que la comparación, así que otro compilador puede leer `(NOT Estado) = 0`. El lector lo marca y pide `Estado <> 0`.

- **Visor:** todo, con `v.pieza` y `v.veredicto`. Con disparos perdidos, la nube mide 150 y la pieza real 300. Si no mandas veredicto, el visor dice «Nadie contestó» y la aparta.
- **Docker (opcional):** `bash planta/arranca.sh`, `bash planta/prueba_st.sh` (4 de 4, medido aquí); las dos usan `pipeline/plc/celda.st`, dicen en pantalla cuál cargaron y se niegan si todavía tiene un `Falta;`, y `cd planta && uv run prueba_plc.py`. Imagen: 959 MB. Al final, `bash planta/limpia.sh`. El check `plc` da `SinEquipo` si no hay contenedor.
- **Reto (solo):** las 8 funciones, y un caso que no está en los ocho: tres malas seguidas y una cuarta buena, con Reponer al principio y en el segundo 20. Antes de correrlo se escribe qué debe pasar. (Decía «dos piezas con 100 mm de hueco», que es el caso 5.) La vuelta: si oprimen Reponer en el segundo 15, la cuenta de malas se borra y la banda nunca se detiene.
- **Cuentas a mano:** 300 ÷ 0.1 = 3,000 fotos · por reloj a 120 mm/s: cada foto vale 0.12 mm, salen 2,500 y el programa cree 250 mm · si la banda baja a 60 a los 100 mm: 100 + 200 ÷ 0.6 = 433.3 · plazo: 550 mm ÷ 100 mm/s = 5.5 s · contador de 32 bits: por qué se resta y no se compara.
- **Números:** `kit/salida/disparo.txt`, `celda_sim.txt` y `prueba_celda.txt`. Calcular una pieza de 300 mm tomó entre 0.3 y 0.7 s aquí: depende de la compu, y se dice.

---

### 5.6 `laser-planta` · El láser: a la planta

- **Ruta:** `/vision-industrial/laser-planta/` · etapa Monitoreo.
- **Meta:** que el sistema sepa si hoy puede medir, qué tan repetible es, y que viva como servicio.
- **`prepara.json`:** `[["correr.py", "calibra"], ["correr.py", "instala"], ["correr.py", "revision", "--entrega"]]`. La página los enseña en el paso 7, no en el 0 (corregido al construirla): `revision` pide `revisar`, e instalar un `pipeline/` vacío no enseña nada. En el paso 0 se corre la línea con `gemelo` y `linea`.
- **Necesita:** `laser-conectar`. **Llega resuelto:** todo lo anterior y, de esta estación, la pieza maestra, los programas principales y `camara_real.py` (el hueco donde va la cámara de verdad).

| Paso | Qué hace la persona | Conceptos que se explican ahí |
|---|---|---|
| 0 | Corre la línea y la ve en el visor | puesta en marcha |
| 1 | Mide al medidor | repetibilidad y reproducibilidad (R&R), análisis de varianza |
| 2 | Escribe la revisión diaria | pieza maestra, certificado |
| 3 | La vuelve obligatoria | caducidad, archivo a medias |
| 4 | Sin revisión no hay medida | estado «no lista» |
| 5 | Se detiene bien | señal, `SIGTERM`, salida 143 |
| 6 | Llena el archivo del servicio | servicio, systemd, usuario sin permisos, reinicio |
| 7 | Instala, hace la revisión, corre un `dia`, lee la bitácora y regresa de versión; opcional, en Linux | versión, enlace, regreso (rollback), deriva |

<!-- funciones:laser-planta -->

**`rr`** · paso 1 · `pipeline/grr.py`

`rr(x)`

- Hace: Separa cuánto cambia la medida por el medidor y cuánto por la pieza.
- Entra: `x` (piezas, montajes, pasadas) en mm
- Sale: (repetibilidad, reproducibilidad, pieza), desviaciones en mm. La reproducibilidad ya incluye la interacción
- Prueba: una tabla de 3 × 2 × 2 hecha a mano; dos piezas a las que el montaje les hace lo contrario; datos simulados con desviaciones conocidas; nunca una raíz de un número negativo
- Error típico: sacar la desviación de todo junto: ahí la pieza se come al medidor

**`revisar`** · paso 2 · `pipeline/arranque.py`

`revisar(h, bloque, m)`

- Hace: Compara el bloque de 3 mm y la pieza maestra con lo que deben medir.
- Entra: `h`; `bloque`: la línea sobre el bloque, en píxeles; `m`: la Medida de la maestra
- Sale: lista de fallas en español, con lo que midió; vacía si todo está bien
- Prueba: ayer calibrada: vacía; con la banda 0.5 mm más arriba, también vacía: el bloque sigue midiendo 3.000; cámara movida 0.5°: el bloque mide 3.037; bloque ladeado: falla, aunque en promedio mida 3.000; ventana con 10 % de luz: el socavado da 0.27 en vez de 0.40; bloque a medio ver: lo dice y no truena; una medida en nan es falla
- Error típico: medir el bloque sin restarle su base: con la banda 0.5 mm arriba, el bloque «mide» 3.500

**`pendiente`** · paso 3 · `pipeline/arranque.py`

`pendiente(datos, vale_horas=26)`

- Hace: Por qué no se puede medir todavía, o None.
- Entra: `datos`: la carpeta; `vale_horas`
- Sale: texto con el motivo, o `None`
- Prueba: sin archivo, con el archivo a medias, con fallas y con 27 horas: dice el motivo; recién hecha: `None`
- Error típico: tronar cuando no hay archivo: el primer día siempre falta

**`ciclo`** · paso 4 · `pipeline/planta.py`

`ciclo(ins, plc, cuadros, perdidos, seguir=lambda: True, pendiente=lambda: None)`

- Hace: El ciclo de la base, y además: sin revisión vigente no está lista.
- Entra: lo mismo que en la base, y `pendiente()`: el motivo o None
- Sale: nada
- Prueba: todo lo de la base; sin revisión, `ESTADO` queda en 0 y no mide aunque le pidan; al hacer la revisión, queda lista sola en menos de 1 s; no reescribe `ESTADO` si nada cambió
- Error típico: revisar solo al arrancar: la revisión caduca con el servicio prendido

**`detener`** · paso 5 · `pipeline/planta.py`

`detener(*_)`

- Hace: Cuando Linux pide que el programa termine, sale limpio y el PLC se entera.
- Entra: la señal y el cuadro que manda Python; no se usan
- Sale: nunca regresa: sale con el código 143
- Prueba: un programa que espera, con tu `detener`: al recibir SIGTERM pasa por el `finally` y sale con 143; un segundo aviso no lo corta a la mitad
- Error típico: no hacer nada especial: con SIGTERM Python muere sin pasar por el `finally`

**`servicio`** · paso 6 · `pipeline/despliegue/vision-soldadura.service` · a medias

`archivo`

- Hace: El archivo con el que Linux arranca tu programa solo. Solo escribes los cinco huecos.
- Entra: nada
- Sale: un archivo de systemd
- Prueba: usuario, programa, reinicio, salida limpia, espera, disco de solo lectura y la carpeta de datos; que no corra como root ni pida internet
- Error típico: `Restart=on-failure`: si el programa sale «bien», nadie lo levanta

Revisiones del programa completo:

| id | paso | qué revisa |
|---|---|---|
| `mundo` | 0 | el kit está completo y pasa lo de las estaciones anteriores |
| `revision` | 7 | la revisión con la cámara de hoy: el bloque y la maestra miden lo que deben |
| `lista` | 7 | la revisión guardada en `instalacion/datos/arranque.json` está vigente y el servicio se declara listo |
| `deriva` | 7 | el brillo de hoy no bajó más de una quinta parte contra el del día de la entrega (`instalacion/datos/entrega.json`) |
| `version` | 7 | la versión a la que apunta `instalacion/actual`: su servicio dice `Restart=always`, arranca, late, mide una pieza y se detiene limpia |
| `linux` | 7 | opcional, con Docker: instala, revive, y regresa de una versión mala sin internet |

<!-- fin -->

**Fallas**

| Id | Tipo | Check | Qué se ve | Se arregla |
|---|---|---|---|---|
| `ventana-sucia` | mundo | `revision` | `vidrio=0.1`: brillo 12 y el socavado de la maestra da 0.27 en vez de 0.40 (medido aquí) | `manos ventana` |
| `camara-movida` | mundo | `revision` | `angulo_extra=0.5`: el bloque mide 3.037 (medido aquí) | `manos camara` y volver a calibrar |
| `laser-viejo` | mundo | `deriva` | `luz=0.75`: el brillo baja de 102 a 77, un 25 %. La revisión **pasa**: solo lo ve la tendencia (medido aquí) | `manos laser` |
| `revision-vencida` | infra | `lista` | `arranque.json` de hace 27 horas: `ESTADO` en 0, el PLC no manda piezas. Se mete con `t.dato(…, "hora", …)` (medido aquí: «la revisión de arranque ya caducó») | `uv run correr.py revision` |
| `version-mala` | infra | `version` | `t.version("planta.py", …)`: `actual` apunta a v3, que truena al arrancar: «v3 no arranca: KeyError» (medido aquí, 1 s) | `uv run correr.py instala --usa v2` |
| `servicio-a-medias` | infra | `version` | en la versión instalada, el servicio dice `Restart=no`: arranca y mide bien, y si muere una vez nadie lo levanta. Solo se nota leyendo el archivo: por eso `version` lo revisa (medido aquí) | regresar a la versión anterior |

`instalacion/` la crea `uv run correr.py instala` (`mundo/instala.py`); no viaja en el kit. Trae `v1/`, `v2/`, el enlace `actual` y `datos/`, que no cambia con la versión: ahí viven `arranque.json` (la revisión de hoy) y `entrega.json` (el brillo del día de la entrega). Es una **copia** de lo que escribió la persona, así que romperla no toca su código. Para la revisión `version`, `instala.prueba_version()` arranca la versión instalada contra un PLC de mentiras y regresa lo que esté mal, con palabras: con la solución tarda de 4 a 8 s (`tope=40`). Para `revision` y `deriva`: `revision.hacer()` y `revision.brillo_de_hoy()`, con la cámara de hoy. Las pruebas de función usan carpetas temporales, nunca `instalacion/`.

**`grr.py` no es igual al de Arma.** Allá cada pieza cae en tres lugares propios, y eso no es un R&R cruzado, que es lo que calcula `rr`. Aquí los tres montajes se sortean una vez y son los mismos para las diez piezas (`ajustes` en `estaciones.json`). Medido: socavado 2.0 y 0.9 µm, R&R 2.2 µm, 2.6 %; ancho 15.8 y 25.3 µm, R&R 29.8 µm, 4.5 %. El ancho baila porque `orillas` busca en una malla de 0.05 mm. Con otros tres juegos de lugares, el R&R del ancho dio 16, 25 y 28 µm.

**El motivo de `pendiente` no lleva un número que se mueva.** Con «tiene 27.4 horas», `ciclo` lo vería cambiar y llenaría la bitácora. Su prueba lo atrapa. En `servicio`, `--script` es opcional: uv lee solo las librerías que pide un `.py`. Y `dia` toma la muerte por SIGTERM como limpia, igual que systemd.

**Dos claves para la luz.** `luz` es la parte de luz que da el láser y `vidrio` la que deja pasar la ventana de la cámara (`mundo.SANO`, 1.0 las dos). A la cámara le llega el producto. Antes las dos fallas usaban `luz` y en el mundo eran la misma: ahora las separa `uv run correr.py potencia`, que mide a la salida del láser. Las estaciones anteriores no usan `vidrio`.

**Programas nuevos de la estación** (en `vision-mundo/laser/`):

| Programa | Qué hace |
|---|---|
| `dia` | Hace de Linux y de máquina. Arranca la versión instalada con la cámara de hoy, obedece `Restart` y `RestartSec`, pide dos piezas buenas, mata el programa, espera y pide otras dos. Deja `bitacora.txt` (con renglones como los de systemd), `piezas.jsonl` y `soldadura.prom` en `instalacion/datos/`. Tarda 13 s |
| `potencia` | Qué parte de su luz da el láser |
| `revision --entrega` | Además guarda el brillo de referencia. Se niega a bajarlo más de 10 %: sería tapar la deriva |
| `examen` | El examen de planta |

- **Examen de planta:** `uv run correr.py examen`, dos veces, después de las seis fallas. No usa `romper.py`: ese enseña al cerrar qué era, y su `--verificar` diría en qué check está. Revisa que todo esté sano, guarda las métricas como `ayer.prom`, mete una de diez sorpresas (`SORPRESAS` en `mundo/fallas.py`) de ocho causas (`CAUSAS`) y corre otro `dia`. Se contesta con `--respuesta <causa>` **antes** de arreglar; luego `--entregar` corre otro día, lo compara con el de ayer (brillo ± 10 %, largo ± 0.5 %) y pide `verificar.py` en verde. `--rendirse` la dice y restaura. No repite causa hasta que ya salieron seis. Mientras está abierto, `romper.py` no deja meter otra falla. Se entrega un **reporte de falla** de cinco renglones. Las diez se probaron completas: respuesta equivocada, entregar sin contestar, entregar sin arreglar, arreglar y entregar.
- Lo que delata a cada causa: **ventana**, brillo bajo y `potencia` en 100 % · **láser**, brillo bajo y `potencia` baja · **cámara**, ninguna métrica: solo el bloque de la revisión · **banda**, largo de 150 y 1,500 disparos perdidos por pieza · **cable**, largo de 293 y unos 80 perdidos · **revisión**, «no lista» en la bitácora · **versión**, muere y vuelve sin parar · **servicio**, después de morir no hay «Scheduled restart job». La rueda del encoder gastada no puede salir: `planta.py` pide un número fijo de fotos, el largo se corta en 300 y la pieza pasa.
- **Visor:** igual que en conectar.
- **Docker (opcional):** `bash planta/prueba_linux.sh ../pipeline`: instala, reinicia la computadora, mata el programa, mete una versión mala y regresa sin internet. Pasaron las cinco en 44 s; volvió 6.8 s después de encender (medido aquí). `systemctl stop` salió limpio, con 143 y `ESTADO` en 0. Al construir la estación se repitió con el kit resuelto: 33 s, volvió a latir a los 4.8 s de matarlo y a los 2.7 s de regresar de versión.
- **`ProtectSystem` en Docker (medido el 2026-12-25):** el mismo servicio de prueba, con `ProtectSystem=strict`, escribió en `/var/tmp` cuando el contenedor no tenía `SYS_ADMIN`, y recibió «Read-only file system» cuando sí. En los dos casos `systemctl start` regresó 0 y la bitácora no dijo nada.
- **Cuentas a mano:** % de tolerancia = 6 × R&R ÷ tolerancia: 6 × 2.2 µm ÷ 0.5 mm = 2.6 % · brillo: 77 ÷ 102 = 0.75 · revisión cada 26 horas y no 24: ¿qué pasa si hoy se hace media hora más tarde?
- **Números:** `kit/salida/grr.txt` y `arranque.txt`. El R&R es del **simulador**: en una planta se repite con piezas y manos de verdad.

## 6. El visor 3D

`python3 visor/servidor.py --abrir` en una terminal y `uv run correr.py …` en otra. Si no está prendido, todo corre igual. No es parte de ninguna prueba ni de lo que se instala.

`python3 visor/demos/demo.py [calibracion | escala | pixel | escalera | disparo | silencio]` repite una grabación de la solución: no pide nada escrito ni librerías. Sirve para el paso 0 y para enseñar cada error sin cometerlo. Se vuelven a grabar con `herramientas/graba_demos.py`; pesan 2 MB en total.

| La persona se equivocó en | En el visor se ve |
|---|---|
| calibración chueca | nube inclinada, pero alto y socavado casi iguales |
| olvidó el ángulo | cordón aplastado: 0.90 en vez de 1.56, y 0.43 en vez de 0.74 |
| usó el píxel más brillante | la línea brinca; la nube sale rasposa |
| perdió disparos | 150.1 mm, SIN MEDIDA |
| no contestó | «Nadie contestó», ámbar, y se aparta |

La escena es una copia de la de Arma: `node kits/vision-mundo/visor/herramientas/sincroniza.mjs --revisar`.

## 7. Los cuatro prompts y `CLAUDE.md`

Las plantillas están en `kits/vision-mundo/prompts/`: `guiado.md`, `solo.md`, `romper-ayuda.md` y `romper-solo.md`. Se copian a `content/estaciones/vision-industrial-<id>/prompts/` y se cambian tres cosas:

- `@@TITULO@@`: el título de la estación.
- `@@QUE_CONSTRUYO@@` (guiado): dos o tres oraciones: qué programa queda, con qué archivos y qué es simulado.
- `@@RETO@@` (solo): el reto de la sección 5.

`CLAUDE.md` es común y sale de `kits/vision-mundo/comun/`. En el JSON, `prompts.claude_md` apunta a `kits/vision-industrial-<id>/CLAUDE.md`. Las reglas que no se aflojan: Claude no escribe funciones de `pipeline/`, no abre `mundo/fallas.py` ni `estado.json`, no toca las pruebas, y al romper no dice la causa.

## 8. La página: `content/estaciones/vision-industrial-<id>.json`

El mismo molde de siempre (`tools/schema.mjs`), con esto:

- `rama: "vision-industrial"`, `id`, `num` y `etapa` iguales a los de `content/ramas.json`. `mundo.python: "uv run"`.
- Cada paso del guiado dice **qué funciones van ahí**: `"funciones": ["cruces", "bordes"]`. La página pone sola el contrato, las tres pistas y la de referencia. **No los copies al JSON.**
- `codigo` es para ejemplos y salidas. Nunca la función que se pide: el build falla si la encuentra.
- Si un paso usa dos terminales, cada comando lleva `"titulo": "terminal 1 · el PLC"`: sale en la barra del bloque y en `GUION.md`.
- `figuras` (opcional, de 1 a 3 por paso) pone dibujos debajo de la explicación: `{"svg": "content/estaciones/vision-industrial-<id>/figuras/x.svg", "alt": "qué se ve", "pie": "…"}`. El SVG se mete en la página: `viewBox="0 0 360 …"` para que se lea en el celular, y las clases de `.d-fig` en `site/dojo.css` (`a` y `b` para los dos colores, `eje`, `guia`, `n`, `q`, `f`) para que cambie con el tema. Si los datos son medidos, dilo en el pie; si son inventados, también.
- Dentro de cada paso, la página pone los conceptos y las cuentas (cerrados) después de la explicación y los dibujos, y antes del código: son lo que hay que saber para escribirlo. Una palabra nueva que sale en la explicación o en el contrato de una función se explica ahí mismo, aunque también tenga su tarjeta.
- Las salidas se copian de una corrida de verdad en una copia limpia, con el paso anterior ya hecho. Si cambia un mensaje del kit, se corren otra vez.
- `explica` va en párrafos cortos, separados con `<br><br>` y un renglón en blanco: así también se lee bien en `GUION.md`.
- Los comandos que usan las funciones de la persona fuera del kit van así: `uv run --with numpy python3 - <<'EOF'`.
- El `check` de cada objetivo es un id de función o de revisión.
- Los conceptos y las cuentas van dentro de su paso, con `en_pagina`.
- El build avisa si falta una pista, si una función quedó sin paso o si el paso no coincide con `funciones.json`.
- La estación ya está anunciada: `content/ramas.json` y `content/teoria-ramas.json`. Al publicarla se corre `node apps/trueml/sync.mjs`.

**Qué dice cada página, sin excepción:** que la cámara y las piezas son simuladas; que nada se ha probado con una cámara, un PLC ni una línea de verdad; y que este programa nunca protege a una persona.

**Y las cuatro del láser, además, con estas palabras o más claras:**

- «Con un láser de verdad: no mires el haz ni su reflejo en el metal, y revisa la clase que dice la etiqueta del equipo. La clase manda qué protección lleva.»
- «Antes de meter las manos a una celda, la máquina se detiene y se bloquea, y lo hace el personal autorizado. Que la banda esté quieta no cuenta.»

## 9. Tamaño

La estación más grande del Dojo es `borde-camara`: 218,878 bytes y 9 pasos. **Ninguna de aquí la pasa**, y ninguna tiene más de 11 pasos. Meta: entre 110,000 y 160,000 bytes de JSON, porque los contratos y las pistas ya viven en el kit.

| Estación | Funciones | Pasos | Renglones que escribe la persona (referencia) |
|---|---|---|---|
| `base-1` | 11 | 6 | 68 |
| `base-2` | 9 | 7 | 81 |
| `laser-ver` | 8 | 8 | 73 (`optica` y `cuadro`, a medias) |
| `laser-decidir` | 10 | 9 | 126 (`vertices` y `medir`, a medias) |
| `laser-conectar` | 8 | 8 | 136 (`una` y `celda`, a medias) |
| `laser-planta` | 6 | 7 | 86 (`servicio`, a medias) |

«A medias» quiere decir que la función llega con parte escrita y huecos numerados (`kits/vision-mundo/huecos/`). Los renglones cuentan la función completa, con su descripción.

`laser-decidir` y `laser-conectar` son las pesadas. Si al probarlas se alargan, se agranda un hueco; no se quita una función.

## 10. Antes de entregar

1. `python3 herramientas/arma_kit.py --revisar`: todo igual a su fuente.
2. `python3 herramientas/prueba_kit.py <id>` termina en «listo». Revisa cinco cosas: vacío, cada función se queja con palabras y los comandos del paso 0 no truenan; resuelto, todo verde; cada error típico lo atrapa su prueba; cada falla pone en rojo su check, no acusa a ninguna función y se quita; reiniciar respalda y vacía.
3. `node tools/validate.mjs`, `npm run build` y `npm run check`, en ese orden.
4. Leer la página entera en el celular, como alguien que nunca ha visto un PLC.
5. Cada salida de la página se corrió en una carpeta limpia. Si un número depende de la compu, se dice.

**Archivos de cada autor.** Solo los suyos: `kits/vision-industrial-<id>/{pruebas,mundo/fallas.py,mundo/acciones.py,taller/funciones.json}`, `kits/vision-industrial-<id>-solucion/{mutantes,prepara,comandos}.json`, `content/estaciones/vision-industrial-<id>.json` y su carpeta de prompts. `funciones.json` no se comparte. Si hay que cambiar `vision-mundo/`, `tools/` o el kit de Arma, se pide: toca a los seis.

## 11. Lo que nadie ha probado

- Una cámara, un láser, un lente, un encoder o un PLC físicos. Ni cables, ni ruido eléctrico, ni la luz de una nave.
- Tiempo real: el PLC de software corre dentro de una máquina virtual que la Mac pausa.
- El editor de Siemens o de Rockwell. El programa pasó por el compilador de OpenPLC, y nada más.
- Windows: las pruebas usan `SIGALRM`, que ahí no existe. Se usa WSL2; no se corrió.
- Linux en x86: el contenedor se probó en una Mac con chip de Apple.
- El visor en Safari y en Firefox.
- El reto de la foto con un celular: se probó con imágenes dibujadas.
- La seguridad: la pone un relé aparte y la firma alguien certificado.

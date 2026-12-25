# Rediseño de «Visión industrial»: sección propia en Arma, códigos completos, animación y video

**Estado (2026-12-25): fase 1 publicada con el visto bueno del dueño: las seis estaciones viven en https://armaservidor.trueml.app/vision/ con el diseño «Línea de luz». Las fases 2 a 5 no han empezado. Al final está `## Rediseño 1: lo que quedó`.**

## Lo que pidió el dueño

1. En el Dojo, «Visión industrial» abre directo el láser y a la vez lista los demás proyectos: confunde. Quiere el dojo de visión dentro de Arma tu servidor, con un rediseño oscuro como el de las simulaciones, y más adelante separar lo de visión de TrueML.
2. Los códigos de las estaciones se sienten cortados. Los quiere completos, y con animación y video los de dificultad media y alta, como los de la sesión «Explicar código dojo con animación y video».

## Lo que se decidió

- **Una sección aparte dentro de Arma:** `/vision/` y `/vision/<proyecto>/<estación>/`. Trae su propio documento, sus estilos (`site/vision/vision.css`) y su código (`site/vision/estacion.js`), sin tokens ni piezas de TrueML. Así se puede llevar a su propio dominio sin rehacerla.
- **Primero se escoge proyecto, luego estación.** La entrada enseña los seis. El láser trae sus cuatro estaciones (Ver, Decidir, Conectar, A la planta) y los otros cinco dicen que todavía no se pueden programar. Las dos bases van aparte, «¿Nunca has programado visión?».
- **La cabina.** A un lado se lee; al otro, fijos, la escena 3D y el código. El paso que se lee mueve la escena y lleva el código a la función que toca. En el celular la escena va arriba y el código se abre encima.
- **Ningún código se corta.** Cada archivo sale entero, con sus renglones numerados e idéntico al del kit, incluidos los que la persona no escribe. Los renglones largos bajan en vez de esconderse a la derecha. Los ejemplos son programas completos que se copian, corren e imprimen; su salida es la real.
- **«Completo» y «Con huecos».** En los pasos guiados se ve el archivo completo. En «Ahora solo» cambia a la versión con huecos, que es la que se baja.
- **Siempre oscura**, con el color de cada proyecto.
- Solo en español por ahora, como hoy en el Dojo.

## El diseño: «Línea de luz»

Lo trajo el dueño el 2026-12-25; está en `docs/linea-de-luz/` de la carpeta principal, sin subir. `IMPLEMENTAR.md` trae las reglas y `referencia/` las capturas de 1440 y 375 contra las que se compara. Una línea del color del proyecto se dobla en cada estación y en cada paso, sin tarjetas: imágenes que se funden, aire y líneas finas. Una hoja a la vez (inicio, los pasos, Solo, Fallas, Repaso), cada una con su `#dirección`; sin JavaScript salen todas seguidas.

La animación conserva su original en `apps/arma-tu-servidor/content/vision/medios`. `tools/vision.mjs` le pone la piel (`site/vision/correr.css`) y el video al copiarla.

Lo que cambia respecto a la propuesta, y por qué:

- Los pasos van del 0 al 9 y no del 1 al 10: los textos dicen «la cuenta del paso 1».
- En «Míralo correr», desde el segundo paso el código queda junto al dibujo y los mandos fijos abajo. Con el dibujo arriba a todo lo ancho, el renglón que corre no se ve.
- Los huecos son los renglones de verdad del kit (`HUECO n` y su `raise`) enmarcados, no espacios en blanco: lo que se ve es lo que se baja.
- Las fotos de la entrada son las portadas de `/proyectos/`, completas.

Las tres letras (Literata, Instrument Sans, JetBrains Mono) se sirven desde el sitio, en `site/vision/letras/`; el dueño dio permiso de bajarlas.

## Qué código lleva animación y video

Los de dificultad media y alta: imagen.py (base 1), servicio.py (base 2), sensor_sim.py y pico.py (Ver), calibra.py y mide.py (Decidir), inspecciona.py y celda_sim.py (Conectar), planta.py y grr.py (A la planta). Son diez; `calibra.py` ya está, con la muestra. `celda.st` es texto estructurado y el motor de animaciones solo corre Python: lleva video, sin animación. Los demás son cortos y se entienden con el archivo completo.

El límite es la voz: ≈ 1,230 caracteres por video, de ≈ 55,000 al mes.

## Fases

Una sesión por fase, encadenadas. Cada una publica y deja aquí `## Rediseño N: lo que quedó`.

1. **La mudanza.** `git mv` de las seis estaciones y sus kits de `apps/taller-ai` a `apps/arma-tu-servidor`; las reglas que las revisan (validate, funciones, pruebas de kits) y el armado de los .zip se van con ellas. `tools/vision.mjs` deja de ser muestra y entra a `build.mjs`. Se publican la entrada y las seis estaciones con el diseño nuevo. En el Dojo, las siete direcciones de `/vision-industrial/` redirigen y queda una sola tarjeta que lleva a la sección. `/proyectos/` y sus botones apuntan a `/vision/`.
2. **Ejemplos completos** de las otras cinco estaciones, corridos y con su salida, y los textos que hablan de «la estación 3» o del Dojo.
3. **Animación y video, primera tanda:** imagen, servicio, sensor_sim, pico y mide.
4. **Animación y video, segunda tanda:** inspecciona, celda_sim, planta, grr y el video de celda.st.
5. **Revisión final** en celular, tableta y computadora, con un alumno que recorra las seis, y las pruebas completas de los kits.

**Error corregido en la fase 1, `calibra.py`:** si el ruido marca un corte en la parte plana, fuera del peine, `salen[1:-1]` quita la esquina falsa y deja pasar una de la orilla. Salen 34 esquinas en vez de 33 y un plano de 3 mm mide 3.05 en un lado y 2.96 en el otro, sin aviso. Pasa con las semillas 13, 26 y 30 de las 28 probadas; el kit usa la 7, donde no se ve. Quedarse solo con las esquinas a menos de `(DIENTES − 1.5) × PASO / 2` del centro da 33 esquinas y menos de 1 µm en las 28 semillas probadas (0 a 26 y 30). Cambia el archivo, así que la animación y los renglones que cita la estación se regeneran.

Los otros cinco proyectos (20 estaciones) siguen sin aprobarse. Si se hacen, nacen ya con este diseño.

## Cuidado con

- **`X-Frame-Options: DENY`** en `apps/arma-tu-servidor/vercel.json` bloquea también los marcos propios: «Míralo correr» no abriría en vivo. `/vision/medios/` necesita `SAMEORIGIN`. En local no se nota.
- `sw.js` no debe precargar los videos ni las animaciones.
- `conPrefijo` y `RUTAS` de `build.mjs` son para las páginas en dos idiomas; `/vision/` va solo en español y la versión inglesa enlaza ahí con `hreflang="es"`.
- El avance se guarda en el navegador por dominio. Lo que alguien haya marcado en dojo.trueml.app no se pasa solo.
- Vercel solo construye la app que cambió en el último commit: la mudanza toca las dos en el mismo.

## Verlo en tu Mac

```bash
cd apps/arma-tu-servidor && node tools/local.mjs --construir
```

Abre http://localhost:4173/vision/.

## Rediseño 1: lo que quedó

**Dónde está cada cosa**, en `apps/arma-tu-servidor/`:

| Qué | Dónde |
|---|---|
| Textos de cada estación, sus dibujos y sus prompts | `content/vision/estaciones/<id>.json` y `<id>/` |
| Qué estaciones hay, qué archivos enseña cada una y qué escena mueve cada paso | `content/vision/indice.json` |
| Ejemplos completos (hoy solo «Decidir») | `content/vision/laser-soldadura/decidir/` |
| Animaciones y videos | `content/vision/medios/` |
| Kits, soluciones, visor y herramientas | `kits/vision-industrial-*`, `kits/vision-mundo/` |
| Las páginas | `tools/vision.mjs`, llamado por `build.mjs` |
| Cargar y revisar una estación, armar su .zip | `tools/estaciones.mjs`, `estacion-molde.mjs`, `funciones.mjs`, `zip.mjs` |
| Diseño, comportamiento, letras e ícono | `site/vision/` |

**Direcciones:** `/vision/`, `/vision/base/{imagen,servicio}/` y `/vision/laser-soldadura/{ver,decidir,conectar,a-la-planta}/`. Los kits se bajan de `/kits/vision-industrial-<id>.zip`. Las siete direcciones viejas del Dojo y sus .zip redirigen.

**Lo que cambió al mudarse**

- Las dos bases no tienen escena 3D: son otra cámara. Ahí solo hay lectura y código.
- Los archivos que ya vienen, cuando son más de seis, están detrás de «Ver los N que ya vienen».
- El build truena si un archivo del kit no está en `indice.json`: así no se queda código sin enseñar.
- Mientras un paso no tenga su ejemplo completo, salen sus ejemplos cortos. Eso lo resuelve la fase 2.
- `calibra.py` ya descarta las esquinas que caen fuera del peine: 35 semillas dan 33 esquinas y menos de 1 µm. Se regeneraron los kits y la animación. El video no cambió: no enseña esos renglones y sus números son los mismos.
- El Dojo volvió a como estaba antes del piloto. Se quedaron tres arreglos que sirven a todas las ramas: la revisión de huecos sin llenar en los prompts, la de enlaces simbólicos en los kits y la lista de «Listo cuando».
- Las lecciones de Sensei ya no enlazan a estas estaciones; las estaciones sí enlazan a su lección.

**Las pruebas:** `node tools/prueba.mjs` (enlaces, archivos, que el código que se lee sea el de la solución, los .zip), `node tools/check.mjs --solo industrial` (las siete páginas en tres anchos) y `kits/vision-mundo/herramientas/prueba_kit.py <id>`.

**Sin probar:** nada corrió con una cámara, un PLC ni una línea de verdad, ni en Windows. Nadie ha escuchado el video de `calibra.py` completo.

## El mapa del proyecto: lo que quedó

El dueño sentía los códigos revueltos y pidió verlos como un flujo, con las carpetas abajo. Quedó `/vision/laser-soldadura/`:

- **El mapa.** Los 16 códigos numerados en el orden en que se escriben, en cuatro tramos (uno por estación). Lleno: lo usa la celda de verdad. Hueco: solo simula o ensaya. `sensor_sim.py` sale dos veces porque se retoma en Conectar.
- **Las carpetas** del kit y lo que queda instalado en la computadora de la línea.
- **Los equipos**: qué se programa (computadora y PLC), qué se configura y qué solo se conecta. Y el recorrido de una pieza por los tres equipos.
- **En cada estación**, el mismo número en las pestañas, en cada función y en la lista «Los códigos, en orden». Las bases llevan su propia cuenta, del 1 al 3.

El orden, los números y los pasos salen solos de `indice.json` y de las estaciones. `content/vision/mapas.json` solo lleva los textos. La construcción falla si un código no tiene texto, si «escribes» no va en el orden de los pasos o si las carpetas no son las del .zip. Para otro proyecto: agregarlo a `mapas.json` cuando ya tenga estaciones.

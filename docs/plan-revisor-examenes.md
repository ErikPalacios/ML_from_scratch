# Plan: app para revisar exámenes con AI

> Documento de planeación para pegar en el proyecto nuevo. Nombre de la app: **por definir**.
> Fecha: 2026-11-18.

---

## 1. La idea en una frase

Un maestro sube las fotos de los exámenes de sus alumnos (cualquier materia: ecuaciones, desarrollo, dibujos) y la app le propone **dónde está cada respuesta, qué dice y cuántos puntos merece**. El maestro revisa, corrige con un clic y exporta las calificaciones.

La promesa es **«revisa más rápido»**. Nunca es «califica sola» ni «detecta trampa». El maestro siempre tiene la última palabra.

Objetivos, en este orden:

1. **Aprender de verdad**: construir, conectar, monitorear y mantener modelos propios en producción.
2. **Portafolio**: una app pública con usuarios reales y un pipeline de ML operando.
3. **Posible negocio**: gratis al principio; si hay tráfico, un plan barato para quien la use mucho.

---

## 2. ¿Quién hace qué? (la regla más importante)

| Parte | Quién | Cómo |
|---|---|---|
| **El cascarón**: cuentas, exámenes, rúbricas, subida de fotos, cola de trabajos, pantalla de revisión, exportar | **Claude Code** | Lo construye completo |
| **Todo lo de AI/ML**: detector de visión, transcripción, calificador con LLM, servicio de inferencia (FastAPI, worker, Docker, CI/CD) | **Erik** | Lo escribe él, desde cero, en su propio repo |
| **Integrar, monitorear y mantener los modelos** | **Erik**, guiado por Claude Code | Claude **solo guía**: explica, propone pasos, revisa, señala riesgos. No escribe código de ML ni del servicio a menos que Erik lo pida explícitamente |

Texto sugerido para el `CLAUDE.md` del proyecto nuevo:

```markdown
## Roles (no negociable)
- Claude construye el cascarón (la app web): todo lo que está de este lado del contrato.
- Erik escribe TODO el código de AI/ML y del servicio de inferencia (detector, transcripción,
  calificador, worker, Docker, CI/CD del servicio). Claude NO escribe ese código.
- Para integrar, monitorear y mantener los modelos, Claude es guía: explica desde cero,
  propone el siguiente paso, revisa lo que Erik escribió y señala riesgos. Solo escribe
  código de ese lado si Erik lo pide explícitamente en el chat («hazlo tú»).
- El contrato (docs/contrato.md + contrato/*.schema.json) es la frontera. Cambiarlo
  requiere una nueva versión acordada entre los dos.
```

---

## 3. El contrato: la frontera entre la app y tu ML

### 3.1 La idea (analogía del enchufe)

Al contacto de la pared no le importa qué aparato conectas, solo que la clavija tenga la forma correcta.

- **La pared** = la app (el cascarón).
- **El aparato** = tu sistema de ML.
- **La forma de la clavija** = el contrato: qué datos se envían, qué datos se regresan, con nombres y formato exactos.

Mientras tu sistema respete el contrato, puedes cambiar de modelo, de proveedor o de servidor sin tocar la app.

### 3.2 Cómo viajan los trabajos: tu worker «jala» trabajos

Tu servicio va a correr, al menos al principio, en tu casa con la RTX 2060. Desde internet no se puede llamar fácilmente a una computadora doméstica, así que **la app no le manda nada a tu worker: es tu worker el que le pregunta a la app «¿hay trabajo?»**. A esto se le llama *pull*. Ventaja extra: si tu computadora se apaga, los trabajos simplemente esperan en la cola.

```
App (Vercel)                                 Tu worker (2060 o donde sea)
────────────                                 ───────────────────────────
Maestro sube fotos → crea un "job" (pendiente)
                                   ◄──────── GET  /api/worker/jobs/next
devuelve el job + URLs de fotos   ────────►
(job queda "reservado" 10 min)               descarga fotos, corre modelos
                                   ◄──────── POST /api/worker/jobs/{id}/result
guarda resultado, job = "listo"
                       (si falla)  ◄──────── POST /api/worker/jobs/{id}/fail
Si nadie responde en 10 min, el job vuelve a la cola.
```

- Autenticación del worker: un token secreto en el header `Authorization: Bearer <token>`. Se genera en la app.
- Las URLs de las fotos son privadas y **caducan** (≈ 1 h).
- Puede haber varios workers a la vez (tu 2060 + uno en la nube como respaldo). Cada uno reserva su propio job.

### 3.3 Lo que la app te entrega (job)

```json
{
  "contrato_version": "1",
  "job_id": "job_abc123",
  "examen": { "id": "ex_01", "materia": "Cálculo integral", "idioma": "es" },
  "paginas": [
    { "n": 1, "url": "https://.../p1.jpg", "ancho": 3024, "alto": 4032 }
  ],
  "rubrica": [
    {
      "pregunta": 1,
      "tipo": "desarrollo",
      "enunciado": "Calcula ∫₀¹ x² dx",
      "puntos": 10,
      "respuesta_esperada": "1/3",
      "criterios": [
        { "id": "c1", "texto": "Plantea correctamente la integral", "puntos": 4 },
        { "id": "c2", "texto": "Resultado correcto", "puntos": 6 }
      ]
    }
  ]
}
```

`tipo` puede ser `desarrollo`, `opcion_multiple`, `respuesta_corta` o `dibujo`.

### 3.4 Lo que tu sistema regresa (resultado)

**Todas las secciones son opcionales.** Llenas lo que tu sistema ya sabe hacer y la app muestra lo que haya. Lo que falte lo hace el maestro a mano.

```json
{
  "contrato_version": "1",
  "job_id": "job_abc123",
  "modelos": { "detector": "yolo-v0.3", "transcriptor": null, "calificador": null },
  "regiones": [
    {
      "id": "r1", "pagina": 1, "tipo": "respuesta", "pregunta": 1,
      "caja": [120, 340, 560, 610], "confianza": 0.93
    }
  ],
  "transcripciones": [
    { "region_id": "r1", "latex": "\\int_0^1 x^2\\,dx = \\frac{1}{3}", "texto": null, "confianza": 0.88 }
  ],
  "calificaciones": [
    {
      "pregunta": 1, "puntos": 8, "confianza": 0.74,
      "criterios": [
        { "id": "c1", "cumple": true,  "puntos": 4 },
        { "id": "c2", "cumple": false, "puntos": 4, "nota": "Error de signo en el último paso" }
      ],
      "justificacion": "Planteamiento correcto; el resultado tiene un error de signo."
    }
  ],
  "avisos": [ { "pagina": 1, "tipo": "borrosa", "mensaje": "La página 1 está borrosa" } ]
}
```

- `caja` = `[x1, y1, x2, y2]` en píxeles de la imagen original.
- `tipo` de región: `pregunta`, `respuesta`, `nombre`, `dibujo`, `otro`.
- `modelos` registra qué versión produjo cada parte. Es clave para monitorear y comparar versiones.

### 3.5 El canal de regreso: las correcciones del maestro

Cada vez que el maestro mueve una caja, corrige una transcripción o cambia una calificación, la app lo guarda. Tu worker puede descargarlas para reentrenar y evaluar:

```
GET /api/worker/feedback?desde=2026-12-01T00:00:00Z
→ [{ job_id, modelo, propuesto: {...}, corregido: {...}, fecha }]
```

Cada maestro que usa la app te arma el dataset sin darse cuenta.

### 3.6 Lo que el cascarón trae para que funcione desde el día 1

- **Evaluador falso (stub)**: un script que usa *exactamente* el mismo protocolo que tu worker (pide trabajos, responde resultados) pero con datos inventados: cajas en lugares fijos, un LaTeX de ejemplo y puntos al azar. La app funciona de punta a punta antes de que exista un solo modelo.
- **Verificador del contrato**: un script que le manda un job de prueba a tu servicio y revisa que la respuesta tenga la forma correcta (JSON Schema). Si pasa, encajas.
- **Esquemas formales**: `contrato/job.schema.json` y `contrato/resultado.schema.json` (versionados).

Para conectar tu sistema real, apagas el stub y prendes tu worker con su token. La app no cambia.

### 3.7 Cambios al contrato

Un campo nuevo (por ejemplo «revisar con cuidado») = nueva versión del contrato. Claude ajusta el cascarón, tú lo empiezas a mandar. La app acepta la versión vieja mientras migras.

---

## 4. El cascarón (lo que construye Claude)

### 4.1 Pantallas

1. **Inicio / landing**: qué es, cómo funciona, crear cuenta.
2. **Cuenta**: registro e inicio de sesión. Cada maestro ve solo lo suyo.
3. **Grupos y alumnos**: crear grupos, agregar alumnos a mano o desde CSV.
4. **Examen + rúbrica**: preguntas, tipo, puntos, criterios de crédito parcial y respuesta esperada (opcional).
5. **Subida de entregas**: arrastrar fotos o PDF, asignarlas a un alumno (o «sin asignar»), ver el estado de cada una: pendiente → procesando → listo → revisado (o error).
6. **Revisión** (el corazón del producto):
   - A la izquierda, la página con las cajas **editables** (mover, cambiar tamaño, borrar, agregar, cambiar tipo).
   - A la derecha, por pregunta: transcripción renderizada (KaTeX) y editable, criterios con palomita, puntos propuestos, justificación y avisos.
   - Aceptar todo / corregir. Atajos de teclado para pasar al siguiente alumno.
   - Indicador de confianza: lo dudoso se resalta.
7. **Resultados**: tabla de alumnos × preguntas, exportar CSV.
8. **Ajustes**: tokens de worker, elegir entre stub y worker real, ver estado de los workers (última vez que pidieron trabajo).

### 4.2 Métricas que la app registra desde el principio

Sirven para la promesa («más rápido») y para monitorear tus modelos:

- Tiempo de revisión por examen.
- Tasa de aceptación por parte (cajas, transcripción, calificación): ¿cuántas aceptó el maestro sin cambios?
- Tamaño de las correcciones (cuántas cajas movidas y cuántos puntos de diferencia).
- Latencia del job (de subido a listo) y tasa de fallos.
- Todo etiquetado con la versión del modelo (`modelos`).

### 4.3 Stack

- **Next.js (App Router)** en **Vercel**.
- **Postgres** (Neon, vía Vercel Marketplace) con Drizzle.
- **Vercel Blob privado** para imágenes, con URLs firmadas que caducan.
- **Auth**: se decide en F1 (Clerk o Better Auth).
- **Tailwind + shadcn/ui** con variables de diseño, para que el rediseño sea cambiar la piel, no reescribir pantallas.
- **KaTeX** para renderizar LaTeX.
- La cola de trabajos es una tabla en Postgres (sin servicio extra).

### 4.4 Modelo de datos (borrador)

```
usuarios (maestros)
grupos ─< alumnos
examenes ─< preguntas ─< criterios
entregas (alumno × examen) ─< paginas (imagen en Blob)
jobs (entrega, estado, reservado_por, reservado_hasta, intentos, error)
resultados (job, contrato_version, modelos, json propuesto)
revisiones (entrega, json final, tiempo_revision, revisado_en)
correcciones (resultado, parte, propuesto, corregido)   ← canal de regreso
workers (token hash, nombre, ultima_vez_visto)
```

### 4.5 Privacidad: el mínimo desde el inicio

Barato ahora, caro después:

- Cada cuenta ve únicamente sus datos (todas las consultas filtran por usuario).
- Imágenes privadas, sin URLs públicas permanentes.
- Borrar un examen borra de verdad sus imágenes.

Para después: ocultar la zona del nombre antes de mandar a modelos externos, aviso de privacidad y la ley mexicana de datos personales.

---

## 5. Fases

Cada fase cabe en una sesión de trabajo (una ventana de 5 h).

### Lado de Claude (cascarón)

| Fase | Qué queda funcionando |
|---|---|
| **F1** | Proyecto Next.js, cuentas, base de datos, deploy en Vercel, `CLAUDE.md` con los roles |
| **F2** | Grupos, alumnos (CSV), exámenes con rúbrica y criterios |
| **F3** | Subida de fotos/PDF, Blob privado, cola de jobs, API del worker, **stub**, **verificador del contrato**, esquemas JSON y `docs/contrato.md` |
| **F4** | Pantalla de revisión: cajas editables, KaTeX, criterios, aceptar/corregir, atajos |
| **F5** | Resultados, exportar CSV, canal de feedback, registro de métricas, página de estado de workers |
| **F6** | Listo para tráfico real: landing, onboarding, límites de la versión gratis, rate limiting, rastreo de errores |
| Después | Rediseño con lo que hagas en Claude Design, privacidad completa, cobro |

Al terminar F3 la app ya funciona de punta a punta con el stub. Desde ahí puedes empezar a conectar tu worker.

### Lado de Erik (ML), guiado por Claude

| Paso | Qué haces | Qué llena del contrato |
|---|---|---|
| **M1** | Worker mínimo que respeta el protocolo (pide job, responde vacío) y pasa el verificador | nada aún (`regiones: []`) |
| **M2** | Detector de visión (regiones) | `regiones` |
| **M3** | Transcripción (imagen → LaTeX/texto) | `transcripciones` |
| **M4** | Calificador con LLM + rúbrica (SymPy de apoyo en matemáticas) | `calificaciones` |
| **M5** | Operación: monitoreo (métricas de la app + las tuyas), alertas, reentrenamiento con el feedback, versión nueva en sombra / canary, rollback | `modelos` (versiones) |

La visión es solo el primer paso. En cuanto M2 funcione, sigues con M3. El cascarón ya tiene lugar para todo.

---

## 6. Mercado (notas honestas)

- **La demanda existe**: Gradescope (de Turnitin) vende esto mismo a universidades de EE. UU. desde hace años, y hay varias herramientas de calificación con LLM para ensayos. Que existan es buena señal.
- **El hueco**: el español y Latinoamérica. Maestros de prepa y universidad con 40 a 200 alumnos, fotos de celular o WhatsApp, crédito parcial en matemáticas y precios en pesos.
- **Lo difícil es cobrar**: el maestro individual paga poco; las escuelas pagan más, pero venden lento.
- **Plan**: gratis → tráfico real → plan barato para quien la use mucho. Aunque nunca cobre, una app con usuarios y un pipeline de ML operando es el mejor portafolio posible.
- **Pendiente**: investigar competidores y precios actuales antes de invertir en cobrar (esto se escribió de memoria).

---

## 7. Diseño

Por ahora un diseño funcional y limpio (shadcn por defecto). Erik puede diseñar en Claude Design y pasarlo después. Como los estilos viven en variables y componentes, el rediseño cambia la piel sin reescribir las pantallas.

---

## 8. Pendientes por decidir

- Nombre de la app (y dominio).
- Auth: Clerk o Better Auth (se decide en F1).
- Límites de la versión gratis (exámenes por mes, páginas por examen).
- Dónde corre el worker de respaldo en la nube cuando la 2060 esté apagada.

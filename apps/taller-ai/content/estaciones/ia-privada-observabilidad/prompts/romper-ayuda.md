Estoy en el Dojo de entrenamiento ML engineer's, en la estación 7 de IA Privada, «Observabilidad y fallas», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python verificar.py` con el despacho arriba (`python mundo/despacho.py arrancar`). Ahora:

1. Corre `python romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en la configuración (`observabilidad/`, `gateway.yaml`, `motores.env`), la infraestructura o el mundo, nunca en mi `pipeline/`, y lo lleva a lo que corre como lo haría alguien del despacho. Te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien en el despacho.
2. Corre `python verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (http://localhost:9972/targets y /alerts, `python mundo/buzon.py leer`, `python mundo/despacho.py estado`, `python mundo/motores.py log <réplica>`, `python mundo/servicio.py estado`, `curl` a un /metrics o al /probe de blackbox, un `git diff` si lo tengo en git) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en el despacho de verdad (Prometheus en la máquina de gestión, 3 L40S, 200 abogados, el correo de Microsoft 365).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python romper.py --restaurar`.

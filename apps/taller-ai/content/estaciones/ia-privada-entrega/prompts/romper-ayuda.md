Estoy en el Dojo de entrenamiento ML engineer's, en la estación 8 de IA Privada, «Entrega sin internet», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python verificar.py` con el servidor arriba (`python mundo/servidor.py arrancar`). Ahora:

1. Corre `python romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en el USB, las llaves, la pila o el servidor, nunca en mi `pipeline/`, como lo haría alguien del despacho o un compañero. Te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué pasó y qué notó alguien.
2. Corre `python verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`python mundo/red.py correr -- python pipeline/instalar.py revisar servidor/usb/despacho-<versión>`, `python pipeline/instalar.py estado`, `python mundo/llaves.py ver`, `python mundo/pila.py estado` o `log <servicio>`, `python mundo/servidor.py estado`, un `diff` contra el paquete de la fábrica) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en el despacho de verdad (la VLAN sin puerta de enlace, la zona puente, el registro local, un TI de dos personas).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Nunca propongas desactivar una revisión del instalador ni copiar una llave pública dentro de un paquete para que algo pase. Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python romper.py --restaurar`.

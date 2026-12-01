Estoy en el Dojo de entrenamiento ML engineer's, en la estación 5 de IA Privada, «Tu RAG, al despacho», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python verificar.py` con los motores, el gateway y la API arriba (`python mundo/motores.py arrancar`, `python mundo/gateway.py arrancar` y `python mundo/api.py arrancar`). Ahora:

1. Corre `python romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `gateway.env`, `motores.env`, `rag.env` o en la clave «rag» del gateway, nunca en mi `pipeline/` ni en `gateway.yaml`, reinicia lo que haga falta como lo haría alguien del despacho y te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué hizo o notó alguien en el despacho.
2. Corre `python verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`gateway.env`, `motores.env`, `python mundo/motores.py estado`, `python mundo/gateway.py log`, `python pipeline/claves.py --ver`, `python pipeline/inventario.py`, `python mundo/red.py salidas`, `python pipeline/preguntar.py …`, `curl` al gateway mirando las cabeceras `x-litellm-…`) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en el despacho de verdad (el gateway en la zona de servicio, 3 copias de Qwen3 32B en la zona de modelos, una VLAN sin puerta de enlace y un firewall en «negar y registrar»).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python romper.py --restaurar`. Si una falla tumbó el motor grande, espera a que el gateway le vuelva a mandar preguntas (su pausa es de 30 s) antes de verificar.

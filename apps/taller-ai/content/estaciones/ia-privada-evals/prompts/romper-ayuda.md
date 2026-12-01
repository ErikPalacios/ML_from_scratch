Estoy en el Dojo de entrenamiento ML engineer's, en la estación 6 de IA Privada, «El gate, con el modelo propio», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python verificar.py` con los motores, el gateway y la API arriba (`python mundo/motores.py arrancar`, `python mundo/gateway.py arrancar` y `python mundo/api.py arrancar`). Ahora:

1. Corre `python romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `gateway.yaml`, `juez.env`, `motores.env`, `config.yaml`, la clave «juez» del gateway o un motor, nunca en mi `pipeline/` ni en `corridas/`, reinicia lo que haga falta como lo haría alguien del despacho y te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué hizo o notó alguien en el despacho.
2. Corre `python verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`gateway.yaml`, `juez.env`, `motores.env`, `config.yaml`, `python mundo/motores.py estado`, `python pipeline/clave_juez.py --ver`, `python mundo/red.py salidas`, `python pipeline/gate.py <corrida>`, `python pipeline/preguntar.py …`, `curl` al gateway mirando las cabeceras `x-litellm-…`) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en el despacho de verdad (el juez es el mismo Qwen3 32B que contesta, de noche, con su clave de servicio; 200 preguntas de los abogados; la máquina del examen en una zona sin salida).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python romper.py --restaurar`. Si una falla tumbó el motor grande, espera a que el gateway le vuelva a mandar preguntas (su pausa es de 30 s) antes de verificar. Un examen completo tarda ≈ 3 minutos: no es un error.

Estoy en el Dojo de entrenamiento ML engineer's, en la estación 4 de IA Privada, «Gateway de modelos», ronda **Romper con ayuda**.

Lee `CLAUDE.md`. Todo pasa `python verificar.py` con los motores y el gateway arriba (`python mundo/motores.py arrancar` y `python mundo/gateway.py arrancar`). Ahora:

1. Corre `python romper.py --mostrar` (o `--mostrar --falla <id>` si te digo cuál). El script mete la falla en `config.yaml`, `cuota.env`, `webui.env` o un motor, nunca en mi `pipeline/`, reinicia lo que haga falta como lo haría alguien del despacho y te dice cuál fue. **A mí no me la digas.** Solo cuéntame la «historia»: qué notó alguien en el despacho.
2. Corre `python verificar.py` y pregúntame qué veo.
3. Guíame con preguntas en este orden: síntoma → hipótesis (pídeme al menos dos) → el comando que confirma o descarta cada una (`config.yaml`, `cuota.env`, `webui.env`, `python mundo/motores.py estado`, `python mundo/gateway.py log`, `python pipeline/claves.py --listar`, `curl` al gateway con los encabezados `x-litellm-…`) → el arreglo. Si me atoro más de dos veces en el mismo punto, dame una pista concreta y anótala.
4. Cuando lo arregle, corre `python romper.py --verificar`. Ahí sí explícame qué era, el concepto detrás y cómo se vería en el despacho de verdad (LiteLLM en la zona de servicio, 3 L40S, 200 personas por Open WebUI con SSO).
5. Anota en la bitácora la falla, cuánto tardé, cuántas pistas usé y qué aprendí.

Repetimos con otra falla hasta que te diga que paremos. Para volver al estado sano entre fallas: `python romper.py --restaurar`.

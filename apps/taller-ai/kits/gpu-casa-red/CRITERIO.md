# El criterio, escrito antes de medir

Se escribió el 2026-12-12, antes de que nada de esta estación corriera en la laptop. Sus números viven en `caso.env` (`PUERTAS`, `TTFT_P95_MS`, `SOBRECOSTO_MS`, `ERRORES_MAX`, `ARRANQUE_MAX_MIN`, `ARRANQUE_MINIMO`), y `mundo/aula.py` y `mac/apagon.sh` guardan su huella (sha256) en `carga.json` y en el simulacro del apagón. Si alguien los cambia después de medir, `pipeline/informe.py` lo nota y esa medida no cuenta: hay que volver a medir.

**Por qué antes.** Después de una tarde peleando con el firewall, «total, que el 8000 también se vea desde la red, es mi casa» suena razonable; y después de esperar 8 minutos a que la laptop vuelva de un apagón, «10 minutos está bien» también. Si la raya se escoge al final, la casa queda «lista» con lo que haya salido. Escrita antes, la medición decide.

## Qué es «lista para la casa»

La laptop está **lista** para servir a toda la casa si se cumplen las tres:

1. **Cada puerta abre a quien debe, y a nadie más** (`PUERTAS`). El sshd (2222), el gateway (4000) y las métricas (9400) se alcanzan desde la red de tu casa, cada uno con su llave; el motor (8000) solo desde la laptop misma; el Postgres del gateway (5432), desde nadie fuera de Docker. Se revisa **dos veces y las dos tienen que coincidir**: desde la laptop (quién escucha en qué dirección, y qué dejan pasar el firewall y el perfil de red de Windows) y desde tu Mac (la sonda toca cada puerto). Además: el gateway sin llave contesta 401, las métricas sin token 401, la llave del aula pregunta pero no administra (no crea claves), la maestra no está en tu Mac, la regla del firewall es solo para el perfil **Privado** y la red de Windows está en **Privada**. Internet: nada. Ningún puerto se reenvía en el router; esto no se mide con un script (la sonda está dentro de tu casa): se revisa en la página del router y con el celular en datos móviles (paso 4).
2. **El aula usa la GPU por la red igual que por el túnel** (`ERRORES_MAX=0`, `TTFT_P95_MS=3000`, `SOBRECOSTO_MS=300`). Con las personas que atiende la configuración del plan (`A_LA_VEZ`, con las muestras 8), por el gateway: cero errores y un TTFT p95 ≤ 3,000 ms (el «≤ 3 s al primer token» del caso). Y la red y el gateway le suman, en el TTFT p95, ≤ 300 ms a lo que mide la misma carga **directo por el túnel, el mismo día** (no contra la estación 6: otro día, otra temperatura). Con el doble de personas (la fila): cero errores. Las de más esperan su turno; no se rechazan. **[supuesto]**: los 300 ms son ≈ 10 % de la raya del caso; en el papel, LiteLLM y una red de casa suman decenas de milisegundos.
3. **Vuelve sola después de un corte de luz** (`ARRANQUE_MAX_MIN=5`, `ARRANQUE_MINIMO=con-boton`). Desde que la laptop prende hasta que tu Mac recibe la primera respuesta buena por el gateway: ≤ 5 minutos. Y con un nivel de arranque al menos «con-boton»:
   - **sola**: prende sola cuando vuelve la luz (una opción del BIOS) y todo lo demás arranca sin nadie;
   - **con-boton**: alguien aprieta el botón de encendido y todo lo demás arranca sin nadie (Windows, Ubuntu, Docker, el motor, el gateway);
   - **a-mano**: además alguien tuvo que iniciar sesión, abrir Ubuntu o correr algo.

   Y **Prometheus, en tu Mac, vio la caída** (`up` en 0 mientras no hubo luz): la vigilancia sirve si ve lo que pasa.

   **[supuesto]**: «con-boton» y no «sola», porque muchas laptops de consumo no traen en el BIOS la opción de prender al volver la corriente: la guía de BIOS de HP para sus equipos de empresa trae «After Power Loss» solo en las de escritorio, y en las laptops solo «Wake when AC is Detected», que despierta de la suspensión, no de apagada. De las OMEN no hay guía. Si la tuya la trae, el paso 6 la prende y el informe dice «sola». Los 5 minutos: Windows, WSL y Docker tardan alrededor de un minuto cada uno en una laptop de 2020, y el motor carga 2.5 GB del disco.

## Lo que el criterio no mide (y se dice en el informe)

- **Internet**: la sonda vive en tu casa y no puede probar que algo NO se ve desde fuera. Lo prueba la página del router (ningún reenvío de puertos, UPnP apagado o sin reglas) y el celular en datos móviles. Se anota a mano en la bitácora.
- **Otras redes**: si la laptop se conecta a una red Pública (el café, la escuela), la regla del firewall no aplica y las puertas se cierran. Es lo que se quiere, pero el criterio solo mide tu casa.
- **Muchas horas**: el calor ya lo midió la estación 7. Aquí la carga dura unos minutos.
- **Quién usa cuánto**: las cuotas por persona son de IA Privada 4. Aquí hay una llave para todo el aula, con un tope de preguntas por minuto (`AULA_RPM`).
- **El corte de luz de verdad**: el simulacro es jalar el cable. Un corte real puede traer un pico al volver; un regulador o un no-break (UPS) no es parte de la estación, y la laptop no tiene batería.

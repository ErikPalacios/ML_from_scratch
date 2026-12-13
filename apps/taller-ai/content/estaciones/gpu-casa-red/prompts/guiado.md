Estoy en el Dojo de entrenamiento ML engineer's, en la estación 8 de «Tu GPU en casa», «Tu GPU para toda la casa», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md`, `CRITERIO.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 7 de `GUION.md`, que mi laptop sea el servidor de la casa:

- cualquier equipo de mi red le pregunta al modelo con su llave, por el gateway (LiteLLM);
- el motor de la estación 7 sigue solo en `127.0.0.1`;
- la regla del firewall abre solo en la red Privada y solo desde mi subred;
- mi Mac la vigila con Prometheus;
- y todo vuelve solo después de un corte de luz.

En la Mac escribimos cuatro archivos:

- el plan (`pipeline/plan.py`);
- las puertas vistas desde la laptop y desde mi Mac (`pipeline/puertas.py`);
- la carga por el túnel contra por la red, y el veredicto (`pipeline/informe.py`);
- la línea de tiempo del apagón con dos relojes (`pipeline/arranque.py`).

En la laptop solo corren los scripts de `laptop/`, lanzados desde mi Mac por SSH, y los de `windows/`, en PowerShell como administrador. Hasta que traiga lo mío, trabajamos con las MUESTRAS que trae `entrada/`, y con el ensayo real de `mac/ensayo.sh`.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo las funciones del paso, una por una, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr, **en qué máquina** y cuánto tarda. Las máquinas son: mi Mac, mi Mac mandándole a la laptop por SSH, o PowerShell de Windows como administrador. Lo de la Mac lo puedes correr tú con `python3`; lo de la laptop no: dame el comando y espera a que te pegue la salida. Cada vez que leas un número, dime si viene de mi laptop, de mi Mac o de una muestra.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

Reglas para toda la ronda:

- **El criterio no se mueve.** Si al ver un resultado quiero cambiar `PUERTAS`, `SOBRECOSTO_MS`, `ARRANQUE_MAX_MIN` o cualquier cifra del criterio, recuérdame por qué no. Si de verdad no sirve, se reescribe `CRITERIO.md` con fecha y por qué, y se mide todo otra vez.
- **La maestra no sale de la laptop.** Nunca me imprimas una llave completa.
- **La regla, solo Private.** Si «no funciona», revisamos el perfil de la red antes de tocar la regla.
- **No escribo mi contraseña en el chat.** Autologon la pide en su propia ventana.
- **En la laptop, solo los scripts del kit.** Nada de cambios al driver ni al BIOS, salvo mirar (y prender, si existe) la opción de prender al volver la corriente.
- **Internet lo pruebo yo**, con el router y con el celular en datos. Recuérdame anotarlo.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos.

Al final, corre `python3 verificar.py` completo y dime:

- si la casa quedó lista según `informe.md`;
- cuánto suma la red al TTFT;
- en cuánto volvió después del corte y con qué nivel (sola, con-boton o a-mano).

Y cierra la ronda en `taller/progreso.json`.

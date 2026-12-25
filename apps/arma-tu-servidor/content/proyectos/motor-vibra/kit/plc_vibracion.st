(* Programa del PLC en texto estructurado, IEC 61131-3. Compila y pasa las pruebas de prueba_plc/ en una computadora; en un PLC físico no ha corrido.
   La cámara diagnostica y avisa. El disparo que protege sale del transmisor de 4 a 20 mA, cableado directo al PLC. *)
PROGRAM Vibracion
VAR_INPUT
    CamLatido    : LINT;      (* estos cinco los trae el cliente OPC UA del PLC, cada segundo *)
    CamVertical  : LREAL;     (* mm/s eficaces, en la misma dirección que mide el transmisor *)
    CamNivel     : LINT;      (* 0 normal, 1 aviso, 2 alarma *)
    CamCalidad   : BOOL;
    CamCausa     : STRING;
    Corriente_mA : REAL;      (* transmisor: 4 mA = 0 mm/s, 20 mA = 25 mm/s *)
    MotorAndando : BOOL;      (* contacto abierto en reposo del contactor: 1 con el motor andando *)
    MotorParado  : BOOL;      (* contacto cerrado en reposo del mismo contactor: 1 con el motor parado *)
    Rearme       : BOOL;      (* botón *)
END_VAR
VAR_OUTPUT
    PermisoMotor : BOOL;      (* al relevador en serie con la bobina del contactor. El paro de emergencia va aparte *)
    LuzVerde     : BOOL;
    LuzAmbar     : BOOL;
    LuzRoja      : BOOL;
    CamViva      : BOOL;
    Desacuerdo   : BOOL;
    AvisoRoto    : BOOL;      (* los dos contactos del contactor no cuadran: hay un hilo cortado o un contacto pegado *)
    Orden        : BOOL;      (* pide una orden de trabajo a mantenimiento *)
END_VAR
VAR
    LatidoAntes  : LINT;
    SinLatido    : TON;
    Arranque     : TON;
    Sostenida    : TON;
    Difieren     : TON;
    Transmisor   : REAL;
    SensorRoto   : BOOL;
    RotoMucho    : TON;
    BotonRearme  : R_TRIG;
    Andando      : BOOL;
    NoCuadran    : TON;
END_VAR
VAR RETAIN
    Disparada    : BOOL;      (* sobrevive a un apagón: si se disparó, alguien tiene que ir a rearmar *)
END_VAR

(* region latido *)
(* Si el contador deja de cambiar, la cámara está muda. Muda no es sana: se avisa, y el motor sigue con su protección. *)
SinLatido(IN := (CamLatido = LatidoAntes), PT := T#15s);
LatidoAntes := CamLatido;
CamViva := NOT SinLatido.Q;
(* endregion *)

(* region andando *)
(* Un contacto dice «anda» y el otro «está parado»: siempre hay uno en 1 y otro en 0. Si se corta un hilo, dejan de cuadrar.
   Ante la duda, el motor anda: así la vigilancia sigue. Solo se cree que está parado cuando los dos lo dicen. *)
Andando := MotorAndando OR NOT MotorParado;
NoCuadran(IN := (MotorAndando = MotorParado), PT := T#1s);     (* al moverse, los dos cambian con unos milisegundos de diferencia *)
AvisoRoto := NoCuadran.Q;
(* endregion *)

(* region proteccion *)
SensorRoto := (Corriente_mA < 3.6) OR (Corriente_mA > 21.0);
Transmisor := LIMIT(0.0, (Corriente_mA - 4.0) / 16.0 * 25.0, 25.0);

(* Al arrancar, la máquina pasa por su resonancia: la protección espera 10 s antes de juzgar. *)
Arranque(IN := Andando, PT := T#10s);
Sostenida(IN := Arranque.Q AND NOT SensorRoto AND (Transmisor > 5.6), PT := T#5s);

(* Con el cable roto no hay protección: se aguantan 10 minutos para parar con orden, y no se permite otro arranque. *)
RotoMucho(IN := SensorRoto AND Andando, PT := T#10m);

(* El rearme cuenta al apretar, no mientras se aprieta: un botón pegado no borra el siguiente disparo. *)
BotonRearme(CLK := Rearme);
IF Sostenida.Q OR RotoMucho.Q THEN
    Disparada := TRUE;
ELSIF BotonRearme.Q AND NOT Andando THEN
    Disparada := FALSE;
END_IF;
PermisoMotor := NOT Disparada AND (MotorAndando OR NOT SensorRoto);   (* sin transmisor, solo sigue el que de seguro ya andaba *)
(* endregion *)

(* region avisos *)
(* Dos medidores distintos sobre la misma tapa: si no se parecen por 5 minutos, uno de los dos miente. *)
Difieren(IN := CamViva AND CamCalidad AND NOT SensorRoto AND Andando
         AND (ABS(LREAL_TO_REAL(CamVertical) - Transmisor) > 1.0), PT := T#5m);
Desacuerdo := Difieren.Q;
Orden    := CamViva AND (CamNivel >= 1);
LuzRoja  := Disparada OR (CamViva AND CamNivel = 2);
LuzAmbar := NOT LuzRoja AND (Orden OR NOT CamViva OR NOT CamCalidad OR SensorRoto OR Desacuerdo OR AvisoRoto);
LuzVerde := NOT LuzRoja AND NOT LuzAmbar;
(* endregion *)
END_PROGRAM

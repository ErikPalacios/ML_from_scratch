(* El PLC manda la celda: da permiso, cuenta y pide ayuda. Visión y robot solo piden y contestan.
   La seguridad NO pasa por aquí: paro, cortina y puerta van al relevador de seguridad y de ahí al robot. *)
PROGRAM Celda
VAR_INPUT
    SeguridadOk     AT %IX0.0 : BOOL;   (* aviso del relevador de seguridad: todo cerrado y restablecido *)
    CajaPuesta      AT %IX0.1 : BOOL;   (* sensor en el nido de la caja *)
    CharolaPuesta   AT %IX0.2 : BOOL;
    BotonListo      AT %IX0.3 : BOOL;   (* la persona avisa que terminó de cambiar algo *)
    RobotEnCiclo    AT %IX1.0 : BOOL;   (* salida 0 del robot *)
    RobotPideAyuda  AT %IX1.1 : BOOL;   (* salida 1 *)
    RobotCharola    AT %IX1.2 : BOOL;   (* salida 2 *)
    PiezaEnGarra    AT %IX1.3 : BOOL;   (* salida 3: sube con cada pieza buena *)
    PonerCeros      : BOOL;             (* desde la pantalla, al cambiar de turno *)
END_VAR
VAR_OUTPUT
    Permiso         AT %QX0.0 : BOOL;   (* entrada 0 del robot *)
    AyudaAtendida   AT %QX0.1 : BOOL;   (* entrada 1 *)
    CharolaNueva    AT %QX0.2 : BOOL;   (* entrada 2 *)
    LuzVerde        AT %QX0.4 : BOOL;
    LuzAmbar        AT %QX0.5 : BOOL;
    LuzRoja         AT %QX0.6 : BOOL;
END_VAR
VAR
    Estado          : INT := 0;         (* 0 parada, 10 trabajando, 20 pide ayuda, 30 charola llena, 90 atorada *)
    Atendido        : BOOL;             (* la persona ya hizo su parte; falta que el robot se entere *)
    Vigila          : TON;              (* si en este tiempo no sale una pieza, algo anda mal *)
    FlancoBoton     : R_TRIG;
    FlancoPieza     : R_TRIG;
    FlancoAyuda     : R_TRIG;
    Piezas          : UDINT;            (* desde la última vez que se pusieron en cero *)
    Ayudas          : UDINT;
END_VAR

FlancoBoton(CLK := BotonListo);
FlancoPieza(CLK := PiezaEnGarra);
FlancoAyuda(CLK := RobotPideAyuda);     (* cuenta el aviso, no el estado: cruzar la cortina para atenderlo no lo cuenta dos veces *)
IF FlancoPieza.Q THEN Piezas := Piezas + 1; END_IF
IF FlancoAyuda.Q THEN Ayudas := Ayudas + 1; END_IF
IF PonerCeros THEN Piezas := 0; Ayudas := 0; END_IF

(* region estados *)
Permiso := FALSE; AyudaAtendida := FALSE; CharolaNueva := FALSE;
IF NOT SeguridadOk THEN
    Estado := 0; Atendido := FALSE;                (* el robot ya se detuvo por su propio circuito; aquí solo se anota *)
END_IF

CASE Estado OF
    0, 90:  (* parada o atorada: para arrancar hacen falta las tres cosas y que una persona lo pida *)
        IF SeguridadOk AND CajaPuesta AND CharolaPuesta AND FlancoBoton.Q THEN
            (* quien entró a cambiar algo cruzó la cortina: el robot sigue esperando respuesta y este botón también se la da *)
            IF RobotPideAyuda THEN Estado := 20; Atendido := TRUE;
            ELSIF RobotCharola THEN Estado := 30; Atendido := TRUE;
            ELSE Estado := 10; END_IF
        END_IF
    10: (* trabajando *)
        Permiso := CajaPuesta AND CharolaPuesta;
        IF RobotPideAyuda THEN Estado := 20;
        ELSIF RobotCharola THEN Estado := 30;
        ELSIF Vigila.Q THEN Estado := 90; END_IF   (* un minuto sin piezas y sin aviso: se quita el permiso y alguien revisa *)
    20: (* el robot pide ayuda: se acabó la caja, o visión dejó de contestar *)
        IF FlancoBoton.Q AND CajaPuesta THEN Atendido := TRUE; END_IF
        AyudaAtendida := Atendido;                 (* se sostiene hasta que el robot baja su aviso: un pulso se pierde *)
        IF NOT RobotPideAyuda THEN Atendido := FALSE; Estado := 10; END_IF
    30: (* charola llena *)
        IF FlancoBoton.Q AND CharolaPuesta THEN Atendido := TRUE; END_IF
        CharolaNueva := Atendido;
        IF NOT RobotCharola THEN Atendido := FALSE; Estado := 10; END_IF
END_CASE

Vigila(IN := (Estado = 10) AND NOT FlancoPieza.Q, PT := T#60S);
LuzVerde := Estado = 10;
LuzAmbar := (Estado = 20) OR (Estado = 30);
LuzRoja  := (Estado = 0) OR (Estado = 90);
(* endregion *)
END_PROGRAM

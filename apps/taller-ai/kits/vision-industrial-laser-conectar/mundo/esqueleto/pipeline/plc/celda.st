(* La celda en el PLC: pide la medida, sigue a cada pieza con el encoder y aparta la que no traiga un OK.
   Texto estructurado de IEC 61131-3. Compila y corre en un PLC de software (OpenPLC Runtime 4.4.1); en un PLC físico no
   lo corrimos. celda_sim.py repite esta misma lógica, renglón por renglón, contra una banda simulada. *)
PROGRAM Celda
VAR_INPUT
    Fotocelda    : BOOL;           (* hay pieza antes del láser *)
    PulsosBanda  : UDINT;          (* contador rápido del encoder: 10 pulsos por mm *)
    SeguridadOk  : BOOL;           (* copia del relé de seguridad; solo para avisar, no para proteger *)
    Reponer      : BOOL;           (* botón del operador *)
    Avance       : BOOL;           (* botón que mueve la banda mientras se oprime, con la celda detenida *)
END_VAR
VAR_INPUT                          (* registros 10 a 13, los escribe la visión *)
    Latido, Estado, ResPieza, Resultado : UINT;
END_VAR
VAR_OUTPUT
    Pide, Pieza, Enterado : UINT;  (* registros 0 a 2, los lee la visión *)
    MarchaBanda, Empuja, LuzVerde, LuzAmbar, LuzRoja : BOOL;
END_VAR
VAR
    Flanco, Boton : R_TRIG;
    SinLatido, Golpe : TON;
    LatidoAntes  : UINT;
    Muerta       : BOOL := TRUE;             (* al dar corriente nada se mueve hasta que alguien oprima Reponer… *)
    Vaciar       : BOOL := TRUE;             (* …y con la banda vacía: no se sabe qué quedó encima *)
    NgSeguidas   : UINT;
    Cola         : ARRAY[0..7] OF UDINT;     (* en qué pulso llega cada pieza al empujador *)
    Buena        : ARRAY[0..7] OF BOOL;
    Mete, Saca, Turno : UINT;                (* dónde se anota la que entra, cuál sigue y cuál se está midiendo *)
    Entro        : UDINT;                    (* el pulso en que se tapó la fotocelda *)
    Llego        : BOOL;
END_VAR
VAR CONSTANT
    PULSOS_MM    : UDINT := 10;
    MM_PLAZO     : UDINT := 550;             (* la respuesta debe llegar antes de este recorrido *)
    MM_AL_EMPUJE : UDINT := 660;             (* de la fotocelda a que el centro de la pieza llegue al empujador *)
    MM_TAPADA    : UDINT := 305;             (* una pieza mide 300: tapada más que esto, son dos pegadas *)
END_VAR

(* region latido *)
(* Escríbelo tú. Lo mismo que el PLC hace con el latido y el botón, ahora en texto estructurado. *)
(* Prueba: uv run verificar.py st-latido *)
Falta;
(* endregion *)

(* region pedir *)
Flanco(CLK := Fotocelda);
IF Flanco.Q THEN Entro := PulsosBanda; END_IF;
IF Flanco.Q AND NOT Vaciar THEN
    Cola[Mete] := PulsosBanda + MM_AL_EMPUJE * PULSOS_MM;
    Buena[Mete] := FALSE;                            (* toda pieza entra a la lista, y entra como mala *)
    IF Pide = 1 THEN
        Muerta := TRUE;                              (* viene muy pegada: nadie la va a medir, y se irá apartada *)
    ELSE
        Turno := Mete; Pieza := Pieza + 1; Enterado := 0; Pide := 1;
    END_IF;
    Mete := (Mete + 1) MOD 8;
END_IF;
IF Fotocelda AND NOT Vaciar AND PulsosBanda - Entro > MM_TAPADA * PULSOS_MM THEN
    Muerta := TRUE; Vaciar := TRUE;                  (* dos piezas sin hueco: la segunda no tiene flanco ni lugar en la lista *)
END_IF;
(* endregion *)

(* region decidir *)
(* Escríbelo tú. El hueco 2 de tu Celda, en texto estructurado. *)
(* Prueba: uv run verificar.py st-decidir *)
Falta;
(* endregion *)

(* region empujar *)
Llego := Saca <> Mete AND (PulsosBanda - Cola[Saca]) < 16#80000000;   (* la resta aguanta la vuelta del contador *)
IF Llego AND Buena[Saca] THEN Saca := (Saca + 1) MOD 8; Llego := FALSE; END_IF;
Golpe(IN := Llego AND NOT Muerta, PT := T#400MS);    (* si algo lo corta, el golpe empieza de nuevo al reponer *)
Empuja := Golpe.IN AND NOT Golpe.Q;
IF Golpe.Q THEN Saca := (Saca + 1) MOD 8; END_IF;    (* solo un golpe completo saca a la pieza de la lista *)
MarchaBanda := SeguridadOk AND (NOT Muerta OR Avance);
LuzVerde := NOT Muerta AND NgSeguidas = 0;
LuzAmbar := NOT Muerta AND NgSeguidas > 0;
LuzRoja  := Muerta;
(* endregion *)
END_PROGRAM

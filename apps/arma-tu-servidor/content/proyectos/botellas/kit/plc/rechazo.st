(* FB_Rechazo: el registro de corrimiento de la línea de botellas.
   IEC 61131-3, texto estructurado. Se llama desde una tarea cíclica de 2 ms, nunca desde el ciclo libre:
   a 1.25 m/s una botella avanza 2.5 mm por llamada. La cuenta viene del contador rápido (A y B del encoder), en modo
   sencillo: en modo cuádruple cada cuenta vale 0.0125 mm, y DISTANCIA y A_SALIDA quedarían mal.
   Ojo: en muchos PLC las entradas y salidas se copian una vez por ciclo libre. Asigna a ESTA tarea la imagen de proceso de
   las dos fotoceldas, el contador y la válvula, o léelas y escríbelas directo. Si no, la tarea rápida trabaja con datos viejos.
   El paro de emergencia NO pasa por aquí: corta la energía y el aire por hardware certificado. *)
FUNCTION_BLOCK FB_Rechazo
VAR_INPUT
    Cuenta        : DINT;   (* contador rápido, 0.05 mm por cuenta *)
    Sensor        : BOOL;   (* fotocelda bajo la cámara: la misma señal que dispara la foto *)
    SensorSalida  : BOOL;   (* fotocelda después del empujador *)
    Latido        : INT;    (* la computadora de visión lo cambia varias veces por segundo *)
    Reconocer     : BOOL;   (* botón: ya se corrigió Y se vació el tramo de la cámara a la salida *)
END_VAR
VAR_IN_OUT
    Buzon         : ARRAY[0..31] OF INT;   (* lo escribe la visión: número * 4 + dictamen; -1 = vacío *)
END_VAR
VAR_OUTPUT
    Valvula       : BOOL;
    PermisoBanda  : BOOL;
    Alarma        : INT;    (* 0 bien, 1 visión muda, 2 salió una rechazada, 3 falta una botella, 4 salió una que nadie contó *)
    IdActual      : INT;    (* la visión lo lee al recibir cada foto *)
    Rechazadas    : DINT;
    SinDictamen   : DINT;
END_VAR
VAR CONSTANT
    DISTANCIA     : DINT := 16000;   (* cámara a empujador: 800 mm *)
    A_SALIDA      : DINT := 2400;    (* empujador a sensor de salida: 120 mm *)
    MEDIO_FRASCO  : DINT := 606;     (* la fotocelda ve la orilla, no el centro: 30.3 mm *)
    TOLERANCIA    : DINT := 400;     (* 20 mm *)
    T_ACTUA       : REAL := 12.0;    (* ms de la orden al contacto: se mide en la puesta en marcha *)
    CICLO         : REAL := 2.0;     (* ms *)
    PULSO         : INT := 7;        (* ciclos con la válvula abierta: 14 ms *)
    PASA          : INT := 1;
END_VAR
VAR
    Id            : ARRAY[0..31] OF INT;
    Meta          : ARRAY[0..31] OF DINT;
    Dictamen      : ARRAY[0..31] OF INT;      (* 0 = nadie ha dicho nada *)
    Estado        : ARRAY[0..31] OF INT;      (* 0 libre, 1 viaja, 2 ya pasó el empujador *)
    SensorAntes, SalidaAntes, ReconocerAntes, Conocida : BOOL;
    CuentaAntes, Adelanto, Falta : DINT;
    Velocidad     : REAL;                     (* cuentas por ms *)
    i, Abierta, LatidoAntes, SinLatido, Seguidas : INT;
    Listo         : BOOL;
END_VAR

(* region velocidad *)
IF NOT Listo THEN
    CuentaAntes := Cuenta;
    Listo := TRUE;
END_IF;
Velocidad := Velocidad + 0.2 * (DINT_TO_REAL(Cuenta - CuentaAntes) / CICLO - Velocidad);
CuentaAntes := Cuenta;
(* La válvula y el vástago tardan un tiempo fijo; la banda avanza según su velocidad. Se dispara antes por esa distancia. *)
Adelanto := REAL_TO_DINT(Velocidad * T_ACTUA);
(* endregion *)

(* region alta *)
(* Llegó una botella: ficha nueva, SIN dictamen. Su casilla del buzón se vacía para no leer una carta vieja. *)
IF Sensor AND NOT SensorAntes THEN
    IdActual := (IdActual + 1) MOD 8000;
    i := IdActual MOD 32;
    Id[i] := IdActual;
    Meta[i] := Cuenta + DISTANCIA;
    Dictamen[i] := 0;
    Estado[i] := 1;
    Buzon[i] := -1;
END_IF;
SensorAntes := Sensor;
(* endregion *)

(* region disparo *)
FOR i := 0 TO 31 DO
    IF Estado[i] = 1 THEN
        IF Dictamen[i] = 0 AND Buzon[i] >= 0 AND Buzon[i] / 4 = Id[i] THEN
            Dictamen[i] := Buzon[i] MOD 4;
        END_IF;
        (* se resta, no se compara: la cuenta da la vuelta cada 215 km de banda, unos dos días de trabajo *)
        IF Cuenta - (Meta[i] - Adelanto) >= 0 THEN
            Estado[i] := 2;
            IF Dictamen[i] = 0 THEN
                SinDictamen := SinDictamen + 1;
                Seguidas := Seguidas + 1;
            ELSE
                Seguidas := 0;
            END_IF;
            IF Dictamen[i] <> PASA THEN      (* mala, o nadie contestó: las dos se van *)
                Abierta := PULSO;
                Rechazadas := Rechazadas + 1;
            END_IF;
        END_IF;
    END_IF;
END_FOR;
Valvula := Abierta > 0;
IF Abierta > 0 THEN
    Abierta := Abierta - 1;
END_IF;
(* endregion *)

(* region confirma *)
(* ¿Salió por aquí la que debía? La fotocelda de salida contesta con botellas, no con intenciones. *)
Conocida := FALSE;
FOR i := 0 TO 31 DO
    IF Estado[i] = 2 THEN
        Falta := Meta[i] + A_SALIDA - MEDIO_FRASCO - Cuenta;      (* cuentas para que su orilla corte el haz *)
        IF SensorSalida AND NOT SalidaAntes AND ABS(Falta) <= TOLERANCIA THEN
            Conocida := TRUE;
            Estado[i] := 0;
            IF Dictamen[i] <> PASA THEN
                Alarma := 2;                 (* se rechazó y aquí está: el empujador falló *)
            END_IF;
        ELSIF Falta < -TOLERANCIA THEN
            IF Dictamen[i] = PASA THEN
                Alarma := 3;                 (* debía llegar y no llegó: se cayó, o la cuenta ya no va con la botella *)
            END_IF;
            Estado[i] := 0;
        END_IF;
    END_IF;
END_FOR;
IF SensorSalida AND NOT SalidaAntes AND NOT Conocida THEN
    Alarma := 4;      (* pasó una sin ficha: la primera fotocelda o el encoder no cuentan, o el PLC se reinició con botellas adentro *)
END_IF;
SalidaAntes := SensorSalida;
(* endregion *)

(* region vigilancia *)
IF Latido = LatidoAntes THEN
    SinLatido := SinLatido + 1;
ELSE
    SinLatido := 0;
END_IF;
LatidoAntes := Latido;
IF SinLatido > 250 OR Seguidas >= 5 THEN     (* medio segundo muda, o cinco botellas seguidas sin dictamen *)
    Alarma := 1;
END_IF;
IF Reconocer AND NOT ReconocerAntes THEN     (* al oprimir, no mientras esté oprimido: un botón trabado no apaga la alarma *)
    Alarma := 0;
    Seguidas := 0;
    SinLatido := 0;
    FOR i := 0 TO 31 DO
        Estado[i] := 0;                      (* se empieza de cero; si alguien no vació el tramo, sale la alarma 4 *)
    END_FOR;
END_IF;
ReconocerAntes := Reconocer;
PermisoBanda := Alarma = 0;                  (* paro normal de la línea; el de emergencia va aparte *)
(* endregion *)
END_FUNCTION_BLOCK

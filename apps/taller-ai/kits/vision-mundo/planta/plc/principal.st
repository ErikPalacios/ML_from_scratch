(* El programa que corre el PLC de software: conecta la lógica de celda.st con los registros que se ven por la red.
   %QWn es el registro n de Modbus y %QX0.n es la bobina n. En un PLC físico, la fotocelda, los botones y el encoder
   entrarían por sus tarjetas (%IX, %ID); aquí los escribe maquina.py por la red, porque no hay cables. *)
PROGRAM Principal
VAR
    celda : Celda;
END_VAR
VAR                                     (* el trato con la visión: los mismos números que enlace_plc.py *)
    Pide      AT %QW0  : UINT;
    Pieza     AT %QW1  : UINT;
    Enterado  AT %QW2  : UINT;
    Latido    AT %QW10 : UINT;
    Estado    AT %QW11 : UINT;
    ResPieza  AT %QW12 : UINT;
    Resultado AT %QW13 : UINT;
END_VAR
VAR                                     (* lo que en la planta serían cables *)
    Fotocelda   AT %QW30 : UINT;
    PulsosAlto  AT %QW31 : UINT;        (* el contador del encoder no cabe en un registro: viaja en dos *)
    PulsosBajo  AT %QW32 : UINT;
    SeguridadOk AT %QW33 : UINT;
    Reponer     AT %QW34 : UINT;
    Avance      AT %QW35 : UINT;
    MarchaBanda AT %QX0.0 : BOOL;
    Empuja      AT %QX0.1 : BOOL;
    LuzVerde    AT %QX0.2 : BOOL;
    LuzAmbar    AT %QX0.3 : BOOL;
    LuzRoja     AT %QX0.4 : BOOL;
    Vueltas     AT %QW40 : UINT;        (* cuántas veces ha corrido el programa: sirve para medir el ciclo *)
END_VAR

celda(Fotocelda   := Fotocelda <> 0,
      PulsosBanda := UINT_TO_UDINT(PulsosAlto) * 65536 + UINT_TO_UDINT(PulsosBajo),
      SeguridadOk := SeguridadOk <> 0,
      Reponer     := Reponer <> 0,
      Avance      := Avance <> 0,
      Latido := Latido, Estado := Estado, ResPieza := ResPieza, Resultado := Resultado);

Pide := celda.Pide;
Pieza := celda.Pieza;
Enterado := celda.Enterado;
MarchaBanda := celda.MarchaBanda;
Empuja := celda.Empuja;
LuzVerde := celda.LuzVerde;
LuzAmbar := celda.LuzAmbar;
LuzRoja := celda.LuzRoja;
Vueltas := Vueltas + 1;
END_PROGRAM

(* El runtime apaga el PLC si una vuelta se atora 10 periodos. Con 10 ms, una Mac ocupada llega a pausar el contenedor
   ese décimo de segundo y el PLC se apaga solo; con 20 ms aguanta el doble. Un PLC de verdad no tiene con quién pelear. *)
CONFIGURATION Config0
    RESOURCE Res0 ON PLC
        TASK Rapida(INTERVAL := T#20ms, PRIORITY := 0);     (* cada 20 ms: lee, calcula y escribe *)
        PROGRAM Inst0 WITH Rapida : Principal;
    END_RESOURCE
END_CONFIGURATION

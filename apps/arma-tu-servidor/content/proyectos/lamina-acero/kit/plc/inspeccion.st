(* La mitad del PLC. La visión avisa; este programa decide qué hacer con el rollo.
   No detiene la línea por un defecto, y si la visión se calla, un cable se corta o el PLC se apaga, el rollo NO sale como bueno. IEC 61131-3. *)
TYPE ResultadoRollo : STRUCT
  Numero : UDINT;
  Inicio : LREAL;                   (* en qué metro de la línea empezó *)
  Graves : UINT;
  SinInspeccion : BOOL;             (* hubo metros que nadie vio *)
END_STRUCT END_TYPE

PROGRAM Inspeccion
VAR_INPUT
  Latido, Folio, RolloDef : UDINT;  (* los escribe la visión por OPC UA; RolloDef: de qué rollo es el defecto *)
  Lista : BOOL;
  Metro, Orilla : REAL;             (* contados desde el inicio de ese rollo y desde la orilla de la lámina *)
  Gravedad : UINT;                  (* 1 leve, 2 media, 3 grave *)
  Avanza, RolloNuevo : BOOL;        (* de la línea; RolloNuevo: la unión entre dos rollos pasa bajo la cámara *)
  MetroCorte : REAL;                (* metros de lámina entre la cámara y la tijera *)
  MetroFreno : REAL;                (* metros que la lámina todavía avanza después de que «Avanza» se apaga, con holgura *)
  MetroMaximo : REAL;               (* más largo que cualquier rollo de esta línea *)
  MetroLinea : LREAL;               (* lo más lejos que ha llegado el encoder, el mismo que usa la visión; no vuelve a cero *)
END_VAR
VAR_OUTPUT
  SoltarRollo : BOOL;               (* el permiso: 1, este rollo puede salir. Apagado, sin PLC o con el hilo cortado, la línea lo retiene *)
  AvisoCorte : BOOL;
  LamparaVerde, LamparaAmbar, LamparaRoja : BOOL;   (* verde: inspeccionando; ámbar: retenido por defecto; roja: hubo metros sin ver *)
END_VAR
VAR_OUTPUT RETAIN
  Recibido : UDINT;                 (* el acuse: la visión lo espera *)
  Rollo : UDINT;                    (* el que está bajo la cámara *)
  InicioRollo : LREAL;
END_VAR
VAR RETAIN                          (* RETAIN: sobrevive a un apagón. Un rollo retenido no puede salir como bueno por reiniciar *)
  R : ARRAY[0..7] OF ResultadoRollo;
  EnTijera : UDINT;                 (* el rollo que está pasando por la tijera: va atrás del de la cámara *)
  Cola : ARRAY[0..63] OF LREAL; Entra, Sale : UINT;
END_VAR
VAR
  LatidoAnterior : UDINT; Silencio : TON; Cambio : R_TRIG; k, j : UINT; YaArranco : BOOL;
  MetroAntes, MetroParada : LREAL; Atorado : TON;
END_VAR

(* region rollo *)
Cambio(CLK := RolloNuevo);          (* solo el flanco: la señal puede durar muchos ciclos *)
IF Cambio.Q THEN
  Rollo := Rollo + 1; InicioRollo := MetroLinea;
  k := UDINT_TO_UINT(Rollo MOD 8);
  R[k].Numero := Rollo; R[k].Inicio := MetroLinea; R[k].Graves := 0; R[k].SinInspeccion := FALSE;
END_IF;
k := UDINT_TO_UINT(Rollo MOD 8);
IF NOT YaArranco THEN               (* el PLC estuvo apagado: no sabe qué pasó *)
  R[k].SinInspeccion := TRUE; MetroAntes := MetroLinea; MetroParada := MetroLinea; YaArranco := TRUE;
END_IF;
j := UDINT_TO_UINT((EnTijera + 1) MOD 8);
IF (R[j].Numero = EnTijera + 1) AND (MetroLinea >= R[j].Inicio + MetroCorte) THEN EnTijera := EnTijera + 1; END_IF;
(* endregion *)

(* region latido *)
Silencio(IN := (Latido = LatidoAnterior) AND Avanza, PT := T#2S);
LatidoAnterior := Latido;
IF Avanza AND (Silencio.Q OR NOT Lista) THEN
  R[k].SinInspeccion := TRUE;       (* se queda así para siempre en ese rollo: hubo metros que nadie vio *)
END_IF;
(* endregion *)

(* region cables *)
(* Un hilo cortado se lee como un 0, igual que «no pasa nada». Estas tres señales se cuidan entre ellas para que se note. *)
Atorado(IN := Avanza AND (MetroLinea = MetroAntes), PT := T#5s);          (* la línea anda y el metro no: se perdió el pulso *)
MetroAntes := MetroLinea;
IF Avanza THEN MetroParada := MetroLinea; END_IF;
IF Atorado.Q
   OR (MetroLinea > MetroParada + MetroFreno)                             (* el metro anda y «Avanza» no: se perdió «Avanza» *)
   OR (MetroLinea > InicioRollo + MetroMaximo) THEN                       (* el rollo no se acaba nunca: se perdió «RolloNuevo» *)
  R[k].SinInspeccion := TRUE;
  j := UDINT_TO_UINT(EnTijera MOD 8); R[j].SinInspeccion := TRUE;         (* sin cuenta confiable tampoco se sabe cuál va en la tijera *)
END_IF;
(* endregion *)

(* region defecto *)
IF Folio <> Recibido THEN
  j := UDINT_TO_UINT(RolloDef MOD 8);
  IF R[j].Numero <> RolloDef THEN
    R[k].SinInspeccion := TRUE;               (* un aviso de un rollo que no conozco: algo se desfasó *)
  ELSIF Gravedad >= 3 THEN
    R[j].Graves := R[j].Graves + 1;
    IF (Entra + 1) MOD 64 <> Sale THEN
      Cola[Entra] := R[j].Inicio + Metro + MetroCorte;   (* en qué metro de la línea llega ese defecto a la tijera *)
      Entra := (Entra + 1) MOD 64;
    ELSE
      R[j].SinInspeccion := TRUE;             (* la cola se llenó: demasiados para seguirlos uno por uno *)
    END_IF;
  END_IF;
  Recibido := Folio;                          (* el acuse va al final, ya con todo guardado *)
END_IF;
(* endregion *)

(* region salida *)
AvisoCorte := (Entra <> Sale) AND (MetroLinea >= Cola[Sale] - 5.0);
IF (Entra <> Sale) AND (MetroLinea > Cola[Sale] + 1.0) THEN Sale := (Sale + 1) MOD 64; END_IF;
j := UDINT_TO_UINT(EnTijera MOD 8);
SoltarRollo := NOT R[j].SinInspeccion AND (R[j].Graves = 0);  (* el rollo que se está cortando, no el que apenas va entrando *)
LamparaRoja := R[j].SinInspeccion OR R[k].SinInspeccion;
LamparaAmbar := (NOT SoltarRollo OR (R[k].Graves > 0)) AND NOT LamparaRoja;
LamparaVerde := Avanza AND NOT LamparaAmbar AND NOT LamparaRoja;
(* endregion *)
END_PROGRAM

(* El motor y sus cables. Cada prueba corta el que quiere. *)
FUNCTION_BLOCK Banco
VAR_INPUT
  Anda, CortaAnda, CortaParado, Boton : BOOL;
  Vibra : REAL := 1.0;               (* mm/s *)
  CortaTransmisor : BOOL;
END_VAR
VAR_OUTPUT Permiso, Verde, Ambar, Roja, Roto : BOOL; END_VAR
VAR P : Vibracion; Vuelta : LINT; END_VAR
Vuelta := Vuelta + 1;
P.CamLatido := Vuelta; P.CamVertical := REAL_TO_LREAL(Vibra); P.CamCalidad := TRUE; P.CamNivel := 0;
IF CortaTransmisor THEN P.Corriente_mA := 0.0; ELSE P.Corriente_mA := 4.0 + Vibra / 25.0 * 16.0; END_IF;
P.MotorAndando := Anda AND NOT CortaAnda;
P.MotorParado := NOT Anda AND NOT CortaParado;
P.Rearme := Boton;
P();
Permiso := P.PermisoMotor; Verde := P.LuzVerde; Ambar := P.LuzAmbar; Roja := P.LuzRoja; Roto := P.AvisoRoto;
END_FUNCTION_BLOCK

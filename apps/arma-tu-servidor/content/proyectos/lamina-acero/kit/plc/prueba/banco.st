(* La línea, la visión y sus cables. Cada prueba corta el que quiere. *)
FUNCTION_BLOCK Linea
VAR_INPUT
  Paso : LREAL := 0.25;              (* metros por vuelta: a 2.5 m/s, con vueltas de 0.1 s *)
  Marcha : BOOL := TRUE;
  Union, CortaMetro, CortaAvanza, CortaUnion, VisionMuda, Defecto : BOOL;
END_VAR
VAR_OUTPUT Soltar, Aviso, Verde, Ambar, Roja : BOOL; END_VAR
VAR P : Inspeccion; Late : UDINT; END_VAR
P.MetroCorte := 40.0; P.MetroFreno := 10.0; P.MetroMaximo := 2500.0;
IF NOT CortaMetro THEN P.MetroLinea := P.MetroLinea + Paso; END_IF;
P.Avanza := Marcha AND NOT CortaAvanza;
P.RolloNuevo := Union AND NOT CortaUnion;
IF NOT VisionMuda THEN Late := Late + 1; END_IF;
P.Latido := Late; P.Lista := TRUE;
IF Defecto THEN
  P.RolloDef := P.Rollo; P.Metro := LREAL_TO_REAL(P.MetroLinea - P.InicioRollo); P.Gravedad := 3; P.Folio := P.Folio + 1; Defecto := FALSE;
END_IF;
P();
Soltar := P.SoltarRollo; Aviso := P.AvisoCorte; Verde := P.LamparaVerde; Ambar := P.LamparaAmbar; Roja := P.LamparaRoja;
END_FUNCTION_BLOCK

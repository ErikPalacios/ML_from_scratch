(* Corta los hilos de inspeccion.st y revisa qué hace el programa. No necesita un PLC: lo corre STruC++ 1.0.0, un compilador
   libre. El banco lo llama como bloque; por eso primero se copia con esa palabra cambiada, y nada más. Desde esta carpeta:
   sed s/PROGRAM/FUNCTION_BLOCK/ ../inspeccion.st > /tmp/bloque.st
   strucpp /tmp/bloque.st banco.st -o /tmp/plc.cpp --test prueba.st *)

TEST 'recién encendido no suelta nada; el rollo siguiente, bueno, sí sale'
  VAR x : Linea; i : INT; END_VAR
  FOR i := 1 TO 1 DO x(); END_FOR;
  ASSERT_FALSE(x.Soltar); ASSERT_TRUE(x.Roja);
  x.Union := TRUE;
  FOR i := 1 TO 2 DO x(); END_FOR;
  x.Union := FALSE;
  FOR i := 1 TO 200 DO x(); END_FOR;
  ASSERT_TRUE(x.Soltar); ASSERT_TRUE(x.Verde);
END_TEST

TEST 'la línea frena, para y arranca: no es una falla'
  VAR x : Linea; i : INT; END_VAR
  FOR i := 1 TO 20 DO x(); END_FOR;
  x.Union := TRUE;
  FOR i := 1 TO 2 DO x(); END_FOR;
  x.Union := FALSE;
  FOR i := 1 TO 200 DO x(); END_FOR;
  ASSERT_TRUE(x.Soltar); ASSERT_TRUE(x.Verde);
  x.Marcha := FALSE; x.Paso := 0.1;
  FOR i := 1 TO 50 DO x(); END_FOR;
  x.Paso := 0.0;
  x(); ADVANCE_TIME(T#60000ms); x();
  x.Marcha := TRUE; x.Paso := 0.25;
  FOR i := 1 TO 100 DO x(); END_FOR;
  ASSERT_TRUE(x.Soltar); ASSERT_TRUE(x.Verde);
END_TEST

TEST 'se corta el pulso del metro: retiene'
  VAR x : Linea; i : INT; END_VAR
  FOR i := 1 TO 20 DO x(); END_FOR;
  x.Union := TRUE;
  FOR i := 1 TO 2 DO x(); END_FOR;
  x.Union := FALSE;
  FOR i := 1 TO 200 DO x(); END_FOR;
  ASSERT_TRUE(x.Soltar); ASSERT_TRUE(x.Verde);
  x.CortaMetro := TRUE;
  x(); ADVANCE_TIME(T#6000ms); x();
  ASSERT_FALSE(x.Soltar); ASSERT_TRUE(x.Roja);
END_TEST

TEST 'se corta el pulso del metro con dos rollos entre la cámara y la tijera: retiene'
  VAR x : Linea; i : INT; END_VAR
  FOR i := 1 TO 20 DO x(); END_FOR;
  x.Union := TRUE;
  FOR i := 1 TO 2 DO x(); END_FOR;
  x.Union := FALSE;
  FOR i := 1 TO 200 DO x(); END_FOR;
  x.Union := TRUE;
  FOR i := 1 TO 2 DO x(); END_FOR;
  x.Union := FALSE;
  FOR i := 1 TO 20 DO x(); END_FOR;
  ASSERT_TRUE(x.Soltar);
  x.CortaMetro := TRUE;
  x(); ADVANCE_TIME(T#6000ms); x();
  ASSERT_FALSE(x.Soltar); ASSERT_TRUE(x.Roja);
END_TEST

TEST 'se corta el hilo de Avanza: retiene'
  VAR x : Linea; i : INT; END_VAR
  FOR i := 1 TO 20 DO x(); END_FOR;
  x.Union := TRUE;
  FOR i := 1 TO 2 DO x(); END_FOR;
  x.Union := FALSE;
  FOR i := 1 TO 200 DO x(); END_FOR;
  ASSERT_TRUE(x.Soltar); ASSERT_TRUE(x.Verde);
  x.CortaAvanza := TRUE;
  FOR i := 1 TO 50 DO x(); END_FOR;
  ASSERT_FALSE(x.Soltar); ASSERT_TRUE(x.Roja);
END_TEST

TEST 'se corta el hilo de RolloNuevo: retiene cuando el rollo sale más largo que cualquiera'
  VAR x : Linea; i : INT; END_VAR
  FOR i := 1 TO 20 DO x(); END_FOR;
  x.Union := TRUE;
  FOR i := 1 TO 2 DO x(); END_FOR;
  x.Union := FALSE;
  FOR i := 1 TO 200 DO x(); END_FOR;
  ASSERT_TRUE(x.Soltar); ASSERT_TRUE(x.Verde);
  x.CortaUnion := TRUE;
  FOR i := 1 TO 9000 DO x(); END_FOR;
  ASSERT_TRUE(x.Soltar);
  FOR i := 1 TO 1000 DO x(); END_FOR;
  ASSERT_FALSE(x.Soltar); ASSERT_TRUE(x.Roja);
END_TEST

TEST 'la visión se calla: retiene'
  VAR x : Linea; i : INT; END_VAR
  FOR i := 1 TO 20 DO x(); END_FOR;
  x.Union := TRUE;
  FOR i := 1 TO 2 DO x(); END_FOR;
  x.Union := FALSE;
  FOR i := 1 TO 200 DO x(); END_FOR;
  ASSERT_TRUE(x.Soltar); ASSERT_TRUE(x.Verde);
  x.VisionMuda := TRUE;
  FOR i := 1 TO 2 DO x(); END_FOR;
  x(); ADVANCE_TIME(T#3000ms); x();
  ASSERT_FALSE(x.Soltar); ASSERT_TRUE(x.Roja);
END_TEST

TEST 'un defecto grave: retiene, prende ámbar y avisa al llegar a la tijera'
  VAR x : Linea; i : INT; END_VAR
  FOR i := 1 TO 20 DO x(); END_FOR;
  x.Union := TRUE;
  FOR i := 1 TO 2 DO x(); END_FOR;
  x.Union := FALSE;
  FOR i := 1 TO 200 DO x(); END_FOR;
  ASSERT_TRUE(x.Soltar); ASSERT_TRUE(x.Verde);
  x.Defecto := TRUE;
  FOR i := 1 TO 1 DO x(); END_FOR;
  ASSERT_FALSE(x.Soltar); ASSERT_TRUE(x.Ambar); ASSERT_FALSE(x.Aviso);
  FOR i := 1 TO 150 DO x(); END_FOR;
  ASSERT_TRUE(x.Aviso);
END_TEST

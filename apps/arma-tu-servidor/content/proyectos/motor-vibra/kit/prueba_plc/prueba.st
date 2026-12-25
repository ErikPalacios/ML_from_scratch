(* Corta los hilos de plc_vibracion.st y revisa qué hace el programa. No necesita un PLC: lo corre STruC++ 1.0.0, un compilador
   libre. El banco lo llama como bloque; por eso primero se copia con esa palabra cambiada, y nada más. Desde esta carpeta:
   sed s/PROGRAM/FUNCTION_BLOCK/ ../plc_vibracion.st > /tmp/bloque.st
   strucpp /tmp/bloque.st banco.st -o /tmp/plc.cpp --test prueba.st *)

TEST 'todo conectado: verde y con permiso'
  VAR b : Banco; i : INT; END_VAR
  b.Anda := TRUE;
  b(); ADVANCE_TIME(T#12000ms); b();
  ASSERT_TRUE(b.Verde); ASSERT_TRUE(b.Permiso);
  b.Anda := FALSE;
  b(); ADVANCE_TIME(T#3000ms); b();
  b.Anda := TRUE;
  b(); ADVANCE_TIME(T#3000ms); b();
  ASSERT_FALSE(b.Roto); ASSERT_TRUE(b.Verde);
END_TEST

TEST 'se corta el hilo de MotorAndando: avisa y sigue cuidando'
  VAR b : Banco; i : INT; END_VAR
  b.Anda := TRUE;
  b(); ADVANCE_TIME(T#12000ms); b();
  b.CortaAnda := TRUE;
  b(); ADVANCE_TIME(T#2000ms); b();
  ASSERT_TRUE(b.Roto); ASSERT_TRUE(b.Ambar); ASSERT_TRUE(b.Permiso);
  b.Vibra := 12.5;
  b(); ADVANCE_TIME(T#6000ms); b();
  ASSERT_FALSE(b.Permiso); ASSERT_TRUE(b.Roja);
END_TEST

TEST 'se corta el hilo de MotorParado: avisa en cuanto el motor para'
  VAR b : Banco; i : INT; END_VAR
  b.Anda := TRUE;
  b(); ADVANCE_TIME(T#12000ms); b();
  b.CortaParado := TRUE;
  b(); ADVANCE_TIME(T#2000ms); b();
  ASSERT_FALSE(b.Roto);
  b.Anda := FALSE;
  b(); ADVANCE_TIME(T#2000ms); b();
  ASSERT_TRUE(b.Roto); ASSERT_TRUE(b.Ambar);
END_TEST

TEST 'se corta el cable completo: avisa y sigue cuidando'
  VAR b : Banco; i : INT; END_VAR
  b.Anda := TRUE;
  b(); ADVANCE_TIME(T#12000ms); b();
  b.CortaAnda := TRUE; b.CortaParado := TRUE;
  b(); ADVANCE_TIME(T#2000ms); b();
  ASSERT_TRUE(b.Ambar); ASSERT_TRUE(b.Permiso);
  b.Vibra := 12.5;
  b(); ADVANCE_TIME(T#6000ms); b();
  ASSERT_FALSE(b.Permiso);
END_TEST

TEST 'disparado y con un hilo cortado: no deja rearmar'
  VAR b : Banco; i : INT; END_VAR
  b.Anda := TRUE;
  b(); ADVANCE_TIME(T#12000ms); b();
  b.Vibra := 12.5;
  b(); ADVANCE_TIME(T#6000ms); b();
  b.Vibra := 0.0; b.Anda := FALSE; b.CortaParado := TRUE;
  b(); ADVANCE_TIME(T#2000ms); b();
  b.Boton := TRUE;
  b(); ADVANCE_TIME(T#1000ms); b();
  ASSERT_FALSE(b.Permiso);
  b.Boton := FALSE; b.CortaParado := FALSE;
  b(); ADVANCE_TIME(T#2000ms); b();
  b.Boton := TRUE;
  b(); ADVANCE_TIME(T#1000ms); b();
  ASSERT_TRUE(b.Permiso);
END_TEST

TEST 'sin transmisor: el motor sigue, y a los diez minutos se detiene'
  VAR b : Banco; i : INT; END_VAR
  b.Anda := TRUE;
  b(); ADVANCE_TIME(T#12000ms); b();
  b.CortaTransmisor := TRUE;
  b(); ADVANCE_TIME(T#590000ms); b();
  ASSERT_TRUE(b.Permiso); ASSERT_TRUE(b.Ambar);
  b(); ADVANCE_TIME(T#12000ms); b();
  ASSERT_FALSE(b.Permiso);
END_TEST

TEST 'sin transmisor y sin MotorAndando: se detiene ya'
  VAR b : Banco; i : INT; END_VAR
  b.Anda := TRUE;
  b(); ADVANCE_TIME(T#12000ms); b();
  b.CortaTransmisor := TRUE; b.CortaAnda := TRUE; b();
  ASSERT_FALSE(b.Permiso);
END_TEST

(* Pruebas de la lógica, sin red y sin esperar: aquí el reloj lo adelantas tú con ADVANCE_TIME.
   bash prueba_st.sh [tu-celda.st] *)

TEST 'al dar corriente, nada se mueve hasta que alguien oprime Reponer'
VAR c : Celda; END_VAR
    c(SeguridadOk := TRUE, Latido := 1, Estado := 1);
    ASSERT_FALSE(c.MarchaBanda);
    ASSERT_TRUE(c.LuzRoja);
    c(SeguridadOk := TRUE, Latido := 2, Estado := 1, Reponer := TRUE);
    ASSERT_TRUE(c.MarchaBanda);
END_TEST

TEST 'un segundo sin latido detiene la banda'
VAR c : Celda; END_VAR
    c(SeguridadOk := TRUE, Latido := 1, Estado := 1, Reponer := TRUE);
    c(SeguridadOk := TRUE, Latido := 1, Estado := 1);
    ADVANCE_TIME(T#900MS);
    c(SeguridadOk := TRUE, Latido := 1, Estado := 1);
    ASSERT_TRUE(c.MarchaBanda);
    ADVANCE_TIME(T#200MS);
    c(SeguridadOk := TRUE, Latido := 1, Estado := 1);
    ASSERT_FALSE(c.MarchaBanda);
END_TEST

TEST 'una respuesta con el número de otra pieza no vale'
VAR c : Celda; END_VAR
    c(SeguridadOk := TRUE, Latido := 1, Estado := 1, Reponer := TRUE);
    c(SeguridadOk := TRUE, Latido := 2, Estado := 1, Fotocelda := TRUE, PulsosBanda := 1000);
    ASSERT_EQ(c.Pide, 1);
    ASSERT_EQ(c.Pieza, 1);
    c(SeguridadOk := TRUE, Latido := 3, Estado := 3, ResPieza := 7, Resultado := 1, Fotocelda := TRUE, PulsosBanda := 1500);
    ASSERT_EQ(c.Pide, 1);
    c(SeguridadOk := TRUE, Latido := 4, Estado := 3, ResPieza := 1, Resultado := 1, Fotocelda := TRUE, PulsosBanda := 2000);
    ASSERT_EQ(c.Pide, 0);
    ASSERT_EQ(c.Enterado, 1);
END_TEST

TEST 'la pieza que nadie contestó se empuja, aunque el contador del encoder dé la vuelta'
VAR c : Celda; END_VAR
    c(SeguridadOk := TRUE, Latido := 1, Estado := 1, Reponer := TRUE, PulsosBanda := 4294966000);
    c(SeguridadOk := TRUE, Latido := 2, Estado := 1, Fotocelda := TRUE, PulsosBanda := 4294966296);
    c(SeguridadOk := TRUE, Latido := 3, Estado := 1, Fotocelda := FALSE, PulsosBanda := 4600);
    ASSERT_EQ(c.Pide, 0);
    ASSERT_FALSE(c.Empuja);
    c(SeguridadOk := TRUE, Latido := 4, Estado := 1, PulsosBanda := 5600);
    ASSERT_TRUE(c.Empuja);
END_TEST

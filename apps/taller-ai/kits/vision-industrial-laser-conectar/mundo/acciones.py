"""Lo que un técnico puede hacer con las manos en esta celda."""
ACCIONES = {
    "disparo": ("pasaste el cable del disparo del reloj interno al encoder", ["reloj"]),
    "banda": ("regresaste la velocidad de la banda a la de la orden de trabajo", ["velocidad"]),
    "rueda": ("cambiaste la rueda del encoder por una nueva de 300 mm de perímetro", ["rueda"]),
    "cable": ("cambiaste el cable de red de la cámara", ["se_pierden"]),
    "plazo": ("la persona que programa el PLC regresó su plazo a 5.5 segundos", ["plazo"]),
    "camara": ("regresaste la cámara a su marca y apretaste el soporte", ["angulo_extra", "ladeo"]),
}

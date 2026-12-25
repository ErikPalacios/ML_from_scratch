"""Lo que un técnico puede hacer con las manos en esta celda."""
ACCIONES = {
    "camara": ("regresaste la cámara a su marca y apretaste el soporte", ["angulo_extra", "ladeo"]),
    "laser": ("cambiaste el láser por uno nuevo", ["luz"]),
    "ventana": ("limpiaste la ventana que protege a la cámara", ["tapadas"]),
    "reflejo": ("tapaste con pintura mate el metal que brillaba", ["reflejo"]),
    "cortina": ("cerraste la cortina negra de la celda", ["fondo"]),
}

"""Lo que un técnico puede hacer con las manos en esta celda."""
ACCIONES = {
    "laser": ("cambiaste el láser por uno nuevo", ["luz"]),
    "ventana": ("limpiaste la ventana que protege a la cámara", ["tapadas"]),
    "reflejo": ("tapaste con pintura mate el metal que brillaba", ["reflejo"]),
    "camara": ("regresaste la cámara a su marca y apretaste el tornillo", ["angulo_extra"]),
    "cortina": ("cerraste la cortina negra de la celda", ["fondo"]),
}

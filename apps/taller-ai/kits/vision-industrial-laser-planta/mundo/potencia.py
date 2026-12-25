"""El medidor de potencia bajo el láser. Lo trae el kit.

    uv run correr.py potencia

Mide la luz que sale del láser, antes de que rebote en la pieza y cruce la ventana de la cámara. Con él se separan dos cosas que en la
foto se ven igual: un láser cansado y una ventana sucia. En una planta lo hace gente autorizada, con los lentes que pide la
clase del láser.
"""
from mundo import estado

if __name__ == "__main__":
    print(f"el láser da {100 * estado()['luz']:.0f} % de la luz que daba nuevo")

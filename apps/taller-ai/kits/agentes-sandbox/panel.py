"""El segundo cliente: el panel de soporte. Viene dado. Usa TU cliente MCP (pipeline/cliente_mcp.py) con un token de
solo lectura, contra tu servidor ya arrancado en segundo plano (python3 mundo/fondo.py arrancar).

    .venv/bin/python panel.py cli-09               # qué tools ve el panel y los pedidos del cliente
    .venv/bin/python panel.py cli-09 A-1041        # y un pedido

No escribe una sola tool: las mismas 8 que usa tu bucle, escritas una vez en tu servidor. Lo que ve depende de su
token, no de su código.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import cliente_mcp  # noqa: E402

if __name__ == "__main__":
    cliente = sys.argv[1] if len(sys.argv) > 1 else "cli-09"
    try:
        c = cliente_mcp.panel(cliente)
    except Exception as e:  # noqa: BLE001
        sys.exit(f"✗ no pude conectar con {cliente_mcp.URL} ({type(e).__name__}): ¿está arriba? python3 mundo/fondo.py arrancar")
    nombres = [t.name for t in c.listar()]
    print(f"panel de soporte · cliente {cliente} · token de solo lectura · ve {len(nombres)} tools: {', '.join(nombres)}")
    for pedido in sys.argv[2:]:
        x = c.llamar("get_order", {"order_id": pedido})
        d = json.loads(x.content[0].text)
        print(f"  {pedido}: {'error ' + d['error'] if x.is_error else d['estado'] + ' · total ' + format(d['total'], ',.2f') + ' MXN'}")
    x = c.llamar("issue_refund", {"order_id": "A-1041", "amount": 1, "reason": "damaged"})
    print(f"  si el panel intenta issue_refund: is_error={x.is_error} · {json.loads(x.content[0].text)['error']}")
    c.cerrar()

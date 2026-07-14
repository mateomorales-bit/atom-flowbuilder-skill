"""Espaciado de seguridad: elimina solapamientos SIN reorganizar.

Todos los componentes se quedan prácticamente en su misma ubicación; solo se empuja hacia abajo,
lo mínimo necesario, al que invade el rectángulo de otro (más una zona de salvaguarda alrededor).
Las conexiones no se ven afectadas (los links van por ids de puerto, no por coordenadas).

  python3 builders/spacing.py flujo.json flujo.espaciado.json [--margin 40]

También lo usa automáticamente `edit_assembler` después de insertar componentes nuevos.
"""
import argparse
import json
from pathlib import Path


LABEL_H = 44    # el nombre debajo del componente cuenta como parte de su área
PILL_HALF = 95  # las píldoras de salida (Éxito/Error/…) sobresalen del icono


def _rect(cell):
    pos = cell.get("position") or {}
    size = cell.get("size") or {}
    lo, hi = 0.0, float(size.get("width", 72))
    bottom = size.get("height", 72) + LABEL_H
    for port in (cell.get("ports") or {}).get("items") or []:
        if port.get("group") == "in":
            continue
        args = port.get("args") or {}
        if "x" in args:
            lo = min(lo, args["x"] - PILL_HALF)
            hi = max(hi, args["x"] + PILL_HALF)
        if "y" in args:
            bottom = max(bottom, args["y"] + 30)
    return (pos.get("x", 0) + lo, pos.get("y", 0), pos.get("x", 0) + hi, pos.get("y", 0) + bottom)


def spread_cells(cells, margin=40, max_passes=30):
    """Empuja hacia abajo (solo la celda, sin subárboles) hasta que ningún par de rectángulos se
    toque dentro del margen. Devuelve cuántas celdas se movieron."""
    nodes = [c for c in cells if not (c.get("source") and c.get("target")) and "position" in c]
    moved_ids = set()
    for _ in range(max_passes):
        moved = False
        nodes.sort(key=lambda c: (c["position"]["y"], c["position"]["x"]))
        for i in range(len(nodes)):
            x1, y1, x2, y2 = _rect(nodes[i])
            for j in range(i + 1, len(nodes)):
                a1, b1, a2, b2 = _rect(nodes[j])
                if b1 - margin >= y2:
                    break  # ordenados por y: nada más abajo choca con i
                if x1 - margin < a2 and a1 - margin < x2 and y1 - margin < b2 and b1 - margin < y2:
                    nodes[j]["position"]["y"] = y2 + margin
                    moved_ids.add(nodes[j].get("id"))
                    moved = True
        if not moved:
            break
    return len(moved_ids)


def main():
    parser = argparse.ArgumentParser(description="Separa componentes solapados sin reorganizar el flujo.")
    parser.add_argument("in_json")
    parser.add_argument("out_json")
    parser.add_argument("--margin", type=int, default=40, help="Zona de salvaguarda en px (default 40).")
    args = parser.parse_args()
    payload = json.loads(Path(args.in_json).read_text(encoding="utf-8"))
    cells = payload.get("cells") or payload.get("graph", {}).get("cells") or []
    moved = spread_cells(cells, margin=args.margin)
    Path(args.out_json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK -> {args.out_json} ({moved} componentes desplazados para respetar {args.margin}px de margen)")


if __name__ == "__main__":
    main()

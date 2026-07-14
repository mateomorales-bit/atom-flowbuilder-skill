"""Chequeo visual de un real.json: líneas hacia atrás y solapamientos.

  python3 builders/layout_check.py flujo.json [otro.json ...]

Reporta por archivo:
- lineas_hacia_arriba: links cuyo destino queda por ENCIMA del fondo del origen (se "devuelven").
  En flujos generados/reorganizados por la skill debe ser 0; en legacy sin reorganizar puede haber.
- solapamientos: pares de componentes cuyos rectángulos se intersectan. Debe ser 0.

Úsalo como parte de la verificación obligatoria después de crear/editar/reorganizar.
"""
import json
import sys
from pathlib import Path


def check(path):
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    cells = payload.get("cells") or payload.get("graph", {}).get("cells") or []
    nodes = {c["id"]: c for c in cells if not (c.get("source") and c.get("target"))}
    links = [c for c in cells if c.get("source") and c.get("target")]

    def label(cell):
        attrs = cell.get("attrs") or {}
        return ((attrs.get("alternativeLabel") or {}).get("text")) or ((attrs.get("label") or {}).get("text")) or cell.get("id")

    upward = []
    for link in links:
        src = nodes.get((link.get("source") or {}).get("id"))
        tgt = nodes.get((link.get("target") or {}).get("id"))
        if not src or not tgt or "position" not in src or "position" not in tgt:
            continue
        src_bottom = src["position"]["y"] + (src.get("size") or {}).get("height", 72)
        if tgt["position"]["y"] < src_bottom:
            upward.append((label(src), label(tgt), round(src_bottom - tgt["position"]["y"])))

    LABEL_H = 44    # el nombre que ATOM pinta debajo cuenta como parte del componente
    PILL_HALF = 95  # las salidas (píldoras) sobresalen del icono

    def eff_rect(c):
        pos = c["position"]
        size = c.get("size") or {}
        lo, hi = 0.0, float(size.get("width", 72))
        bottom = size.get("height", 72) + LABEL_H
        for port in (c.get("ports") or {}).get("items") or []:
            if port.get("group") == "in":
                continue
            args = port.get("args") or {}
            if "x" in args:
                lo = min(lo, args["x"] - PILL_HALF)
                hi = max(hi, args["x"] + PILL_HALF)
            if "y" in args:
                bottom = max(bottom, args["y"] + 30)
        return (pos["x"] + lo, pos["y"], pos["x"] + hi, pos["y"] + bottom)

    positioned = [c for c in nodes.values() if "position" in c]
    overlaps = []
    for i, a in enumerate(positioned):
        ax1, ay1, ax2, ay2 = eff_rect(a)
        for b in positioned[i + 1:]:
            bx1, by1, bx2, by2 = eff_rect(b)
            if ax1 < bx2 and bx1 < ax2 and ay1 < by2 and by1 < ay2:
                overlaps.append((label(a), label(b)))

    print(f"{Path(path).name}: {len(nodes)} celdas, {len(links)} links | "
          f"lineas_hacia_arriba={len(upward)} | solapamientos={len(overlaps)}")
    for s, t, d in upward[:15]:
        print(f"  ↑ {s} -> {t} (sube {d}px)")
    for a, b in overlaps[:15]:
        print(f"  ⧉ {a} <-> {b}")
    return len(upward), len(overlaps)


def main():
    if len(sys.argv) < 2:
        print("Uso: python3 builders/layout_check.py flujo.json [otro.json ...]")
        raise SystemExit(1)
    worst = 0
    for path in sys.argv[1:]:
        up, ov = check(path)
        worst = max(worst, ov)
    raise SystemExit(1 if worst else 0)


if __name__ == "__main__":
    main()

import json
import re
import sys
from pathlib import Path


NODE_TYPES_WITH_TIMEOUT = {"app.Smarton", "app.Evaluate", "app.Location"}
TERMINAL_TYPES = {"app.Typification", "app.FlowchartEnd", "app.Asignation"}
JUMPSTART_ALLOWED_NEXT = {"app.Smarton", "app.Message", "app.Experiment", "app.Calls", "app.Asignation"}
JUMP_ALLOWED_TARGET_TYPES = JUMPSTART_ALLOWED_NEXT | {"app.JumpStart"}


def _cells(payload):
    return payload.get("cells") or payload.get("graph", {}).get("cells") or []


def _label(cell):
    attrs = cell.get("attrs") or {}
    return (
        ((attrs.get("label") or {}).get("text"))
        or ((attrs.get("headerLabel") or {}).get("text"))
        or cell.get("id")
        or cell.get("cellId")
        or "<sin id>"
    )


def _is_link(cell):
    return bool(cell.get("source") and cell.get("target"))


def _port_label(port):
    attrs = port.get("attrs") or {}
    return (
        ((attrs.get("portLabel") or {}).get("text"))
        or ((attrs.get("selectedOption") or {}).get("text"))
        or ((attrs.get("data") or {}).get("label"))
        or port.get("category")
        or port.get("id")
        or ""
    )


def _port_data(port):
    attrs = port.get("attrs") or {}
    return attrs.get("data") or attrs.get("condition") or {}


def _port_category(port):
    return port.get("category") or (_port_data(port).get("category"))


def _port_by_id(node, port_id):
    for port in ((node.get("ports") or {}).get("items") or []):
        if port.get("id") == port_id:
            return port
    return {}


def _parse_label_timeout(text):
    match = re.search(r"sin\s+respuesta\s+(\d+)\s+(minutos?|horas?)", text or "", re.I)
    if not match:
        return None
    amount = int(match.group(1))
    period = "horas" if match.group(2).lower().startswith("hora") else "minutos"
    return amount, period, amount * 60 if period == "horas" else amount


def _data_timeout(data):
    period = data.get("period") or {}
    amount = period.get("time")
    label = period.get("label")
    final_time = data.get("finalTime")
    if amount in (None, "") or label not in {"minutos", "horas"} or final_time in (None, ""):
        return None
    try:
        amount = int(amount)
        final_time = int(final_time)
    except (TypeError, ValueError):
        return None
    return amount, label, final_time


def _port_timeout(port, label_timeout):
    attrs = port.get("attrs") or {}
    data = _data_timeout(attrs.get("data") or {})
    if data:
        return data

    period = attrs.get("period") or {}
    raw_time = period.get("time")
    if raw_time in (None, "") or not label_timeout:
        return None
    try:
        raw_time = int(raw_time)
    except (TypeError, ValueError):
        return None
    if raw_time in (label_timeout[0], label_timeout[2]):
        return label_timeout
    return None


def _source_port(link):
    source = link.get("source") or {}
    return source.get("port") or source.get("portId")


def _target_id(link):
    target = link.get("target") or {}
    return target.get("id") or target.get("cell")


def _source_id(link):
    source = link.get("source") or {}
    return source.get("id") or source.get("cell")


def _edge_maps(nodes, links):
    by_id = {n.get("id"): n for n in nodes if n.get("id")}
    incoming = {}
    outgoing = {}
    for link in links:
        frm = _source_id(link)
        to = _target_id(link)
        if frm:
            outgoing.setdefault(frm, []).append(link)
        if to:
            incoming.setdefault(to, []).append(link)
    return by_id, incoming, outgoing


def validate(payload):
    errs = []
    warns = []
    cells = _cells(payload)
    nodes = [c for c in cells if not _is_link(c)]
    links = [c for c in cells if _is_link(c)]
    by_id, _incoming, outgoing = _edge_maps(nodes, links)

    _validate_evaluate_timeout_consistency(nodes, errs)
    _validate_jump_targets(nodes, errs)
    _validate_jump_typification(nodes, by_id, outgoing, errs)
    _validate_call_paths(by_id, outgoing, errs)
    _validate_http_failures(by_id, outgoing, errs)
    _validate_timeout_recovery(by_id, outgoing, warns)
    _validate_stages(by_id, outgoing, errs)
    _validate_jumpstart_first_node(by_id, outgoing, errs)
    return errs, warns


def _validate_jump_targets(nodes, errs):
    for node in nodes:
        if node.get("type") != "app.Jump":
            continue
        data = (((node.get("attrs") or {}).get("jump") or {}).get("data") or {})
        target = data.get("initComponentGroup") or {}
        target_type = target.get("type")
        if not target_type:
            errs.append(f"{_label(node)}: salto sin destino configurado")
        elif target_type not in JUMP_ALLOWED_TARGET_TYPES:
            errs.append(
                f"{_label(node)}: salto solo puede apuntar a JumpStart, Smarton, Mensaje, Llamada, Experimento o Agente"
            )


def _validate_evaluate_timeout_consistency(nodes, errs):
    for node in nodes:
        if node.get("type") not in NODE_TYPES_WITH_TIMEOUT:
            continue
        node_label = _label(node)
        component_timeout = (((node.get("attrs") or {}).get("data") or {}).get("no_answer"))
        for port in ((node.get("ports") or {}).get("items") or []):
            if _port_category(port) != "no_answer":
                continue
            port_text = _port_label(port)
            label_timeout = _parse_label_timeout(port_text)
            data_timeout = _port_timeout(port, label_timeout)
            if not label_timeout:
                errs.append(f"{node_label}: salida Sin respuesta sin texto de tiempo y periodo")
                continue
            if not data_timeout:
                errs.append(f"{node_label}: salida Sin respuesta sin data.period/time/finalTime")
                continue
            if label_timeout != data_timeout:
                errs.append(
                    f"{node_label}: timeout inconsistente; puerto dice {label_timeout[0]} {label_timeout[1]} "
                    f"pero data guarda {data_timeout[0]} {data_timeout[1]}"
                )
            if component_timeout:
                component_data = _data_timeout(component_timeout)
                if component_data and component_data != data_timeout:
                    errs.append(f"{node_label}: attrs.data.no_answer no coincide con el puerto Sin respuesta")


def _validate_jump_typification(nodes, by_id, outgoing, errs):
    for node in nodes:
        if node.get("type") != "app.Jump":
            continue
        data = (((node.get("attrs") or {}).get("jump") or {}).get("data") or {})
        advanced = data.get("isJumpEnd") is False or (
            data.get("advancedSettings") is True and data.get("jumpRepetitions") not in (None, "", 0, "0", 1, "1")
        )
        if not advanced:
            continue
        outs = outgoing.get(node.get("id"), [])
        if not outs:
            errs.append(
                f"{_label(node)}: salto avanzado (límite de repeticiones) sin continuación conectada; "
                f"al superar el límite el flujo CONTINÚA por esa salida (lo común es una tipificación)"
            )
            continue
        for link in outs:
            target = by_id.get(_target_id(link), {})
            if target.get("type") in {"app.JumpStart", "app.Note"}:
                errs.append(f"{_label(node)}: la continuación del salto avanzado no puede ser {target.get('type')}")


def _validate_call_paths(by_id, outgoing, errs):
    for node_id, node in by_id.items():
        if node.get("type") != "app.Calls":
            continue
        for link in outgoing.get(node_id, []):
            port = _port_by_id(node, _source_port(link))
            category = _port_category(port)
            target = by_id.get(_target_id(link), {})
            if category in {"failure", "other", "no_answer"} and target.get("type") in {"app.Typification", "app.FlowchartEnd"}:
                errs.append(
                    f"{_label(node)}: salida {_port_label(port)} no debe cerrar directo; "
                    "debe conectar con asesor, reintento o continuidad del flujo"
                )


def _validate_http_failures(by_id, outgoing, errs):
    for node_id, node in by_id.items():
        if node.get("type") != "app.HttpV2":
            continue
        for link in outgoing.get(node_id, []):
            port = _port_by_id(node, _source_port(link))
            if _port_category(port) != "failure":
                continue
            target = by_id.get(_target_id(link), {})
            if target.get("type") not in {"app.Message", "app.Asignation"}:
                errs.append(f"{_label(node)}: rama de error HTTP debe ir primero a mensaje empático o asesor")
                continue
            # evaluar SOLO el texto que ve el cliente (el label interno puede llamarse "Error técnico N")
            info = (((target.get("attrs") or {}).get("data") or {}).get("info") or {})
            text = str(info.get("text") or ((target.get("attrs") or {}).get("description") or {}).get("text") or "").lower()
            if target.get("type") == "app.Message" and any(term in text for term in ("error de api", "error técnico", "error tecnico", "error http")):
                errs.append(f"{_label(target)}: el texto de falla HTTP debe ser empático, no técnico")


def _validate_timeout_recovery(by_id, outgoing, warns):
    for node_id, node in by_id.items():
        if node.get("type") not in NODE_TYPES_WITH_TIMEOUT:
            continue
        for link in outgoing.get(node_id, []):
            port = _port_by_id(node, _source_port(link))
            if _port_category(port) != "no_answer":
                continue
            target = by_id.get(_target_id(link), {})
            if target.get("type") in TERMINAL_TYPES:
                warns.append(
                    f"{_label(node)}: Sin respuesta va directo a {_label(target)}; "
                    "en creación nueva debe pasar por recupero antes de cerrar"
                )


def _validate_stages(by_id, outgoing, errs):
    for node_id, node in by_id.items():
        if node.get("type") != "app.Stage":
            continue
        for link in outgoing.get(node_id, []):
            target = by_id.get(_target_id(link), {})
            if target.get("type") == "app.Stage":
                errs.append(f"{_label(node)}: no conectar etapas consecutivas sin lógica de funnel entre ellas")


def _validate_jumpstart_first_node(by_id, outgoing, errs):
    for node_id, node in by_id.items():
        if node.get("type") != "app.JumpStart":
            continue
        for link in outgoing.get(node_id, []):
            target = by_id.get(_target_id(link), {})
            if target.get("type") not in JUMPSTART_ALLOWED_NEXT:
                errs.append(
                    f"{_label(node)}: después de destino de salto solo va Smarton, Mensaje, Experimento, Llamada o Agente"
                )


def main():
    if len(sys.argv) != 2:
        print("Uso: python3 builders/real_validator.py real_flow_metadata.json")
        raise SystemExit(1)
    payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    errs, warns = validate(payload)
    if errs:
        print("ERRORS:")
        for err in errs:
            print(f"  - {err}")
    if warns:
        print("WARNS:")
        for warn in warns:
            print(f"  - {warn}")
    print(f"Resumen: {len(errs)} errores, {len(warns)} warns")
    raise SystemExit(1 if errs else 0)


if __name__ == "__main__":
    main()

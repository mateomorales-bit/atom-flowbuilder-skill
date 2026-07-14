import json
import re
import sys
from collections import deque
from pathlib import Path

if __package__ in (None, ""):
    sys.path.append(str(Path(__file__).resolve().parents[1]))
    from builders.envs import validate_env
else:
    from .envs import validate_env


VALID_PORTS = {
    "out",
    "default",
    "neutral",
    "success",
    "failure",
    "other",
    "no_answer",
    "message_body",
    "button",
    "multimedia",
}

SYSTEM_FIELDS = {"full_name", "first_name", "last_name", "email", "phone"}
TERMINAL_TYPES = {"flowchart_end", "assignation", "note"}
START_TYPES = {"bot", "init", "dynamic_list", "trigger"}
JUMPSTART_ALLOWED_NEXT = {
    "smarton_generic",
    "smarton_save_fields",
    "message_text",
    "message_buttons",
    "message_dynamic_buttons",
    "message_carousel",
    "calls",
    "call_permission",
    "assignation",
}
JUMP_ALLOWED_DIRECT_TARGETS = JUMPSTART_ALLOWED_NEXT | {"bot", "message_dynamic_buttons", "message_carousel"}
GENERIC_LABEL_RE = re.compile(
    r"^(mensaje|smarton|destino de salto|inicio de salto|formatear|evaluar respuesta|condicional|"
    r"tipificaci[oó]n|asignaci[oó]n|nota)\s*#?\s*\d*$",
    re.IGNORECASE,
)


def validate(plan):
    errs = []
    warns = []
    nodes = plan.get("nodes", [])
    edges = plan.get("edges", [])
    node_ids = [n.get("id") for n in nodes]
    by_id = {n.get("id"): n for n in nodes}

    if len(node_ids) != len(set(node_ids)):
        errs.append("Hay node.id duplicados")

    starts = [n for n in nodes if n.get("type") in START_TYPES]
    if not any(n.get("type") in ("bot", "init") for n in nodes):
        errs.append("Debe existir un nodo de inicio (type=bot para inbound, o type=init para outbound)")
    if len([n for n in nodes if n.get("type") == "bot"]) > 1:
        errs.append("Debe existir máximo un nodo bot")
    if len(starts) > 1 and any(n.get("type") == "bot" for n in starts) and any(n.get("type") != "bot" for n in starts):
        errs.append("No mezclar bot inbound con disparadores outbound en el mismo flujo")

    labels = [n.get("params", {}).get("label") for n in nodes if n.get("params", {}).get("label")]
    dup_labels = sorted({label for label in labels if labels.count(label) > 1})
    if dup_labels:
        errs.append("Labels duplicados: " + ", ".join(dup_labels))

    for node in nodes:
        label = node.get("params", {}).get("label")
        node_type = node.get("type")
        if label and len(label) > 30:
            errs.append(f"Label supera 30 caracteres: {label}")
        if label and "subflujo" in label.lower():
            errs.append(f"No usar 'Subflujo' en labels visibles: {label}")
        if label and GENERIC_LABEL_RE.match(label.strip()):
            warns.append(f"Nombre poco diciente: {label}")
        if node_type == "message_buttons":
            for button in node.get("params", {}).get("buttons", []):
                if isinstance(button, str) and len(button) > 20:
                    warns.append(f"Botón supera 20 caracteres ('{button}') en: {label}")
        if node_type == "typification":
            tname = node.get("params", {}).get("name")
            if not tname:
                warns.append(f"Tipificación sin 'name' explícito (se usará el label como nombre): {label}")
            elif len(tname) > 50:
                errs.append(f"Nombre de tipificación supera 50 caracteres (límite de la plataforma): {tname}")
            elif len(tname) > 20:
                warns.append(f"Nombre de tipificación >20 caracteres; acórtalo salvo que el usuario pida uno específico: {tname}")
        if node_type == "wait":
            warns.append(f"Tiempo de espera solo si el usuario lo solicita explícitamente: {label}")
        if node_type == "message_carousel":
            cards = node.get("params", {}).get("cards", [])
            if not (2 <= len(cards) <= 10):
                warns.append(f"Carrusel debe tener 2-10 tarjetas: {label}")
            for card in cards:
                btn = card.get("button_text")
                if isinstance(btn, str) and len(btn) > 25:
                    warns.append(f"Botón de carrusel supera 25 caracteres ('{btn}') en: {label}")

    known = set(node_ids)
    incoming = set()
    outgoing = set()
    outgoing_edges = {}
    incoming_edges = {}
    for edge in edges:
        frm = edge.get("from")
        to = edge.get("to")
        port = edge.get("port", "out")
        if frm not in known:
            errs.append(f"Edge from desconocido: {frm}")
        if to not in known:
            errs.append(f"Edge to desconocido: {to}")
        incoming.add(to)
        outgoing.add(frm)
        outgoing_edges.setdefault(frm, []).append(edge)
        incoming_edges.setdefault(to, []).append(edge)
        if port not in VALID_PORTS:
            errs.append(f"Puerto desconocido: {port}")

    for node in nodes:
        node_type = node.get("type")
        node_id = node.get("id")
        if node_type not in {"bot", "jump_start", "note", "init", "dynamic_list", "trigger"} and node_id not in incoming:
            errs.append(f"Nodo sin conexión entrante: {node_id}")
        if node_type == "jump":
            advanced = _jump_needs_terminal_after(node)
            if advanced and node_id not in outgoing:
                errs.append(f"Jump avanzado sin tipificación posterior: {node_id}")
            continue
        if node_type not in TERMINAL_TYPES | {"jump_start", "typification"} and node_id not in outgoing:
            errs.append(f"Nodo sin conexión saliente: {node_id}")

    _validate_required_outputs(nodes, outgoing_edges, errs)
    _validate_single_destination_per_output(nodes, outgoing_edges, by_id, errs)
    _validate_jumps(nodes, edges, by_id, outgoing_edges, warns, errs)
    _validate_orchestrator(nodes, outgoing_edges, by_id, warns)
    _validate_stages(nodes, edges, by_id, warns, errs)
    _validate_business_components(nodes, warns)
    _validate_timeouts_and_recovery(nodes, edges, by_id, warns, errs)
    _validate_error_and_call_paths(nodes, edges, by_id, warns, errs)
    _validate_smarton_prompts(nodes, errs)
    _validate_notes(nodes, warns)
    _validate_variables(plan, warns)
    _validate_reachable_terminals(nodes, edges, warns)
    _validate_cross_destination_edges(nodes, edges, by_id, warns)
    _validate_call_permission_pattern(nodes, edges, by_id, errs, warns)
    _validate_advanced_jump_typification(nodes, edges, by_id, warns)
    _validate_http_headers(nodes, errs)
    env_errs, env_warns = validate_env(plan)
    errs.extend(env_errs)
    warns.extend(env_warns)

    return errs, warns


def _validate_http_headers(nodes, errs):
    for node in nodes:
        if node.get("type") != "http_v2":
            continue
        label = node.get("params", {}).get("label", node.get("id"))
        for header in node.get("params", {}).get("headers", []):
            if not isinstance(header, dict) or not header.get("key"):
                errs.append(f"Header HTTP sin 'key' en: {label}")
            elif "value" not in header and "bearer" not in header and "replaced" not in header:
                errs.append(f"Header '{header.get('key')}' necesita 'value' o 'bearer' en: {label}")
            elif "value" in header and "bearer" in header:
                errs.append(f"Header '{header.get('key')}' no puede tener 'value' Y 'bearer' a la vez en: {label}")


def _sig(edge):
    return (edge.get("port", "out"), edge.get("port_index", 0))


def _validate_single_destination_per_output(nodes, outgoing_edges, by_id, errs):
    """Una salida solo puede conectar a UN destino (si no, el flujo no sabría a dónde ir).
    Caso típico: dos ramas convergen en una etapa y la etapa 'sale' a dos asignaciones —
    lo correcto es que CADA rama tenga su propia etapa y su propia asignación."""
    for node in nodes:
        node_id = node.get("id")
        seen = {}
        for edge in outgoing_edges.get(node_id, []):
            sig = _sig(edge)
            seen.setdefault(sig, []).append(edge.get("to"))
        for (port, idx), targets in seen.items():
            if len(targets) > 1:
                label = node.get("params", {}).get("label", node_id)
                target_labels = [by_id.get(t, {}).get("params", {}).get("label", t) for t in targets]
                suffix = f"[{idx}]" if idx else ""
                errs.append(
                    f"La salida {port}{suffix} de '{label}' conecta a {len(targets)} destinos "
                    f"({', '.join(map(str, target_labels))}); una salida va a UN solo lugar — "
                    f"duplica el componente por rama (ej. cada rama con SU etapa y SU asignación)"
                )


def _required_outputs(node):
    t = node.get("type")
    p = node.get("params", {})
    if t in {"bot", "init", "webhook", "message_template", "dynamic_list", "trigger"}:
        return [("out", 0)]
    if t in {"message_text", "message_buttons", "message_dynamic_buttons", "message_carousel"}:
        return [("out", 0)]
    if t in {"save_field", "formatter_text", "formatter_image", "stage", "hubspot_create_contact", "wait"}:
        return [("out", 0)]
    if t == "http_v2":
        return [("success", 0), ("failure", 0)]
    if t == "evaluate_message_body":
        return [("message_body", i) for i, _ in enumerate(p.get("branches", []))] + [("other", 0), ("no_answer", 0)]
    if t == "evaluate_buttons":
        return [("button", i) for i, _ in enumerate(p.get("values", []))] + [("other", 0), ("no_answer", 0)]
    if t == "evaluate_multimedia":
        return [("multimedia", 0), ("other", 0), ("no_answer", 0)]
    if t == "evaluate_permissions":
        return [("out", 0), ("out", 1), ("other", 0), ("no_answer", 0)]
    if t == "conditional":
        return [("out", i) for i, _ in enumerate(p.get("branches", []))] + [("other", 0)]
    if t == "smarton_generic":
        return [("message_body", i) for i, _ in enumerate(p.get("intents", []))] + [("other", 0), ("no_answer", 0)]
    if t == "smarton_save_fields":
        return [("success", 0), ("failure", 0), ("no_answer", 0)]
    if t == "calls":
        return [("success", 0), ("failure", 0), ("other", 0)]
    if t == "location":
        return [("success", 0), ("failure", 0), ("no_answer", 0)]
    if t in {"client_recognition", "hubspot_client_recognition"}:
        return [("success", 0), ("failure", 0)]
    if t == "call_permission":
        return [("out", 0), ("out", 1), ("out", 2), ("other", 0)]
    if t == "jump_start":
        return [("out", 0)]
    if t == "jump" and _jump_needs_terminal_after(node):
        return [("out", 0)]
    if t == "typification":
        return [] if p.get("terminal", True) else [("out", 0)]
    return []


def _validate_required_outputs(nodes, outgoing_edges, errs):
    for node in nodes:
        node_id = node.get("id")
        connected = {_sig(e) for e in outgoing_edges.get(node_id, [])}
        for port, idx in _required_outputs(node):
            if (port, idx) not in connected:
                label = node.get("params", {}).get("label", node_id)
                suffix = f"[{idx}]" if idx else ""
                errs.append(f"Salida obligatoria sin conectar en {label}: {port}{suffix}")


def _validate_jumps(nodes, edges, by_id, outgoing_edges, warns, errs):
    jumpstarts_by_label = {
        n.get("params", {}).get("label"): n.get("id")
        for n in nodes
        if n.get("type") == "jump_start" and n.get("params", {}).get("label")
    }
    labels_by_name = {
        n.get("params", {}).get("label"): n
        for n in nodes
        if n.get("params", {}).get("label")
    }
    normal_incoming = {edge.get("to") for edge in edges if by_id.get(edge.get("from"), {}).get("type") != "jump"}
    for node in nodes:
        node_id = node.get("id")
        node_type = node.get("type")
        if node_type == "jump":
            target = node.get("params", {}).get("target")
            label = node.get("params", {}).get("label", node_id)
            advanced = _jump_needs_terminal_after(node)
            if not target:
                errs.append(f"Jump sin target: {label}")
            elif target not in jumpstarts_by_label:
                target_node = labels_by_name.get(target) or by_id.get(target)  # label o id de nodo
                target_type = target_node.get("type") if target_node else None
                if target_node is None:
                    errs.append(f"Jump con target inexistente (usa el label o el id de un nodo del plan): {label} -> {target}")
                elif target_type not in JUMP_ALLOWED_DIRECT_TARGETS | {"jump_start"}:
                    errs.append(
                        f"Jump solo puede apuntar a JumpStart, Smarton, Mensaje, Llamada, Experimento o Agente: "
                        f"{label} -> {target}"
                    )
                elif target_node.get("type") != "jump_start" and target_node.get("id") not in normal_incoming:
                    errs.append(
                        f"Jump directo a {target} dejaría el componente en el aire; usa JumpStart para iniciar destino"
                    )
            for edge in outgoing_edges.get(node_id, []):
                to_type = by_id.get(edge.get("to"), {}).get("type")
                if to_type == "jump_start":
                    warns.append(f"No hace falta dibujar edge físico Jump→JumpStart en: {label}; usa params.target")
                elif advanced and to_type in {"note"}:
                    errs.append(f"Jump avanzado no puede continuar hacia una nota: {label} -> {edge.get('to')}")
                elif advanced:
                    pass  # al superar el límite de repeticiones CONTINÚA el flujo: tipificación o cualquier componente
                else:
                    errs.append(
                        f"Jump simple (is_jump_end:true) no lleva salida física: {label} -> {edge.get('to')}. "
                        f"Si quieres límite de saltos usa is_jump_end:false + jump_repetitions y conecta la continuación"
                    )

        if node_type == "jump_start":
            first_edges = outgoing_edges.get(node_id, [])
            for edge in first_edges:
                to = by_id.get(edge.get("to"), {})
                if to.get("type") not in JUMPSTART_ALLOWED_NEXT:
                    label = node.get("params", {}).get("label", node_id)
                    target_label = to.get("params", {}).get("label", edge.get("to"))
                    errs.append(
                        f"Después de JumpStart solo va Smarton, Mensaje, Experimento, Llamada o Agente: "
                        f"{label} -> {target_label}"
                    )


def _validate_orchestrator(nodes, outgoing_edges, by_id, warns):
    branching_nodes = [
        n for n in nodes
        if n.get("type") in {"smarton_generic", "evaluate_buttons", "evaluate_message_body", "conditional"}
    ]
    jumpstarts = [n for n in nodes if n.get("type") == "jump_start"]
    orchestrators = [
        n for n in nodes
        if n.get("type") == "smarton_generic"
        and "orquestador" in (n.get("params", {}).get("label", "") + " " + n.get("id", "")).lower()
    ]
    if (len(branching_nodes) > 1 or len(jumpstarts) > 1) and not orchestrators:
        warns.append("Flujo con varias rutas sin Smarton orquestador explícito")
    for node in orchestrators:
        label = node.get("params", {}).get("label", node.get("id"))
        for edge in outgoing_edges.get(node.get("id"), []):
            if edge.get("port") == "message_body":
                target = by_id.get(edge.get("to"), {})
                if target.get("type") != "jump":
                    warns.append(f"Rama principal del orquestador debería salir a Jump: {label} -> {edge.get('to')}")


def _jump_needs_terminal_after(node):
    params = node.get("params", {})
    return params.get("is_jump_end") is False or params.get("jump_repetitions") not in (None, "", 0, "0", 1, "1")


SERVICE_BRANCH_RE = re.compile(
    r"taller|servicio|soporte|informaci|ayuda|faq|pqr|reclamo|queja|posventa|post-?venta|garant",
    re.IGNORECASE,
)


def _validate_stages(nodes, edges, by_id, warns, errs):
    stages = [n for n in nodes if n.get("type") == "stage"]
    if not stages:
        warns.append(
            "Flujo sin etapas del prospecto; SOLO si hay ruta de venta usar Awareness → Lead → MQL → SQL "
            "(las ramas de servicio/información no llevan etapas)"
        )
        return
    got = [n.get("params", {}).get("keyword", "awareness") for n in stages]
    required = ["awareness", "lead", "mql", "sql"]
    missing = [s for s in required if s not in got]
    if missing:
        warns.append("Faltan etapas del funnel en la ruta de VENTA (si existe): " + ", ".join(missing))
    extra = [s for s in got if s in {"opportunity", "customer"}]
    if extra:
        warns.append("Opportunity/Customer solo se colocan si se piden explícitamente: " + ", ".join(extra))
    for edge in edges:
        if by_id.get(edge.get("from"), {}).get("type") == "stage" and by_id.get(edge.get("to"), {}).get("type") == "stage":
            errs.append("No poner etapas seguidas sin lógica conversacional o validación entre ellas")
    # Etapas en ramas de servicio/información: el cliente NO está comprando; no hay funnel comercial ahí.
    node_dest = _destination_of_nodes(nodes, edges, by_id)
    for node in stages:
        dest = node_dest.get(node.get("id"), "")
        if dest and SERVICE_BRANCH_RE.search(dest):
            label = node.get("params", {}).get("label", node.get("id"))
            warns.append(
                f"Etapa '{label}' está en la rama de servicio/información '{dest}': quitarla; "
                f"las etapas solo van donde hay interés de compra"
            )


def _validate_business_components(nodes, warns):
    for node in nodes:
        t = node.get("type")
        label = node.get("params", {}).get("label", node.get("id"))
        if t == "tag":
            warns.append(f"Etiqueta no recomendada salvo petición explícita o actualización de flujo existente: {label}")
        if t == "flowchart_end":
            warns.append(f"FlowchartEnd solo legacy o petición explícita; preferir typification: {label}")
        if label and "conversión api" in label.lower():
            warns.append(f"Conversión API está deprecado si ya hay etapa: {label}")


def _validate_timeouts_and_recovery(nodes, edges, by_id, warns, errs):
    for node in nodes:
        t = node.get("type")
        if t not in {"smarton_generic", "smarton_save_fields", "evaluate_message_body", "evaluate_buttons", "evaluate_multimedia", "evaluate_permissions"}:
            continue
        p = node.get("params", {})
        label = p.get("label", node.get("id"))
        minutes = p.get("no_answer_minutes")
        period = p.get("no_answer_period")
        if minutes is None:
            errs.append(f"Timeout debe declarar tiempo no_answer_minutes: {label}")
        else:
            try:
                if int(minutes) <= 0:
                    errs.append(f"Timeout debe tener tiempo mayor a cero: {label}")
            except (TypeError, ValueError):
                errs.append(f"Timeout debe ser numérico: {label}")
        if period not in {"minutos", "horas"}:
            errs.append(f"Timeout debe tener periodo válido (minutos/horas): {label}")

    for edge in edges:
        if edge.get("port") != "no_answer":
            continue
        src = by_id.get(edge.get("from"), {})
        target = by_id.get(edge.get("to"), {})
        src_label = src.get("params", {}).get("label", edge.get("from"))
        target_label = target.get("params", {}).get("label", edge.get("to"))
        if target.get("type") in {"typification", "flowchart_end", "assignation"} and not src.get("params", {}).get("allow_direct_timeout_close"):
            errs.append(
                f"Timeout directo a cierre/asignación; intenta recupero según funnel antes de cerrar: "
                f"{src_label} -> {target_label}"
            )


def _validate_error_and_call_paths(nodes, edges, by_id, warns, errs):
    for edge in edges:
        src = by_id.get(edge.get("from"), {})
        target = by_id.get(edge.get("to"), {})
        src_label = src.get("params", {}).get("label", edge.get("from"))
        target_label = target.get("params", {}).get("label", edge.get("to"))
        if src.get("type") == "http_v2" and edge.get("port") == "failure":
            if target.get("type") not in {"message_text", "message_buttons", "assignation"}:
                errs.append(
                    f"HTTP failure debe ir a mensaje empático o asignación, no directo a {target.get('type')}: "
                    f"{src_label} -> {target_label}"
                )
            if target.get("type") in {"message_text", "message_buttons"}:
                text = str(target.get("params", {}).get("text", "")).lower()  # solo el texto que ve el cliente
                if any(term in text for term in ("error de api", "api fall", "error técnico", "error tecnico", "error http")):
                    errs.append(f"El texto de falla HTTP debe ser empático, no técnico: {target_label}")
        if src.get("type") == "calls" and edge.get("port") in {"failure", "other", "no_answer"}:
            if target.get("type") in {"typification", "flowchart_end"}:
                errs.append(
                    f"Llamada {edge.get('port')} no debería cerrar seco; conectar con asesor o continuar flujo: "
                    f"{src_label} -> {target_label}"
                )


def _validate_smarton_prompts(nodes, errs):
    required_sections = ["## 1.", "## 2.", "## 3.", "## 5.", "## 6."]
    for node in nodes:
        if node.get("type") != "smarton_generic":
            continue
        p = node.get("params", {})
        label = p.get("label", node.get("id"))
        prompt = p.get("prompt", "")
        missing = [s for s in required_sections if s not in prompt]
        if missing:
            errs.append(f"Prompt de Smarton genérico no sigue estructura obligatoria 1-6: {label}")
        if "una sola pregunta" not in prompt.lower():
            errs.append(f"Prompt de Smarton debe exigir una sola pregunta a la vez: {label}")
        if "whatsapp" not in prompt.lower():
            errs.append(f"Prompt de Smarton debe especificar formato WhatsApp: {label}")


def _validate_notes(nodes, warns):
    note_anchors = {n.get("params", {}).get("anchor") for n in nodes if n.get("type") == "note"}
    for node in nodes:
        if node.get("type") == "jump_start" and node.get("id") not in note_anchors:
            label = node.get("params", {}).get("label", node.get("id"))
            warns.append(f"JumpStart sin nota explicativa anclada: {label}")


def _validate_variables(plan, warns):
    used = _used_flow_fields(plan)
    registered = _registered_flow_fields(plan)
    missing = sorted(used - registered)
    if missing:
        warns.append("flow_field usadas antes/no registradas en plan: " + ", ".join(missing))

    for node in plan.get("nodes", []):
        p = node.get("params", {})
        t = node.get("type")
        label = p.get("label", node.get("id"))
        fields = []
        if t == "save_field" and p.get("field"):
            fields.append(("field", p["field"]))
        if t == "formatter_text" and p.get("output_field"):
            fields.append(("output_field", p["output_field"]))
        if t == "formatter_image":
            if p.get("image_field"):
                fields.append(("image_field", p["image_field"]))
            if p.get("output_field"):
                fields.append(("output_field", p["output_field"]))
        if t == "evaluate_message_body" and p.get("save_to"):
            fields.append(("save_to", p["save_to"]))
        if t == "evaluate_multimedia" and p.get("media_field"):
            fields.append(("media_field", p["media_field"]))
        if t == "http_v2":
            for item in p.get("fields_to_save", []):
                if item.get("field"):
                    fields.append(("fields_to_save.field", item["field"]))
        for key, field in fields:
            if _looks_like_flow_field(field) and not field.startswith("var_"):
                warns.append(f"Variable de flujo debe iniciar con var_ ({key}='{field}') en: {label}")


def _looks_like_flow_field(keyword):
    if not isinstance(keyword, str):
        return False
    if keyword.startswith("var_") or keyword.startswith("custom_") or keyword in SYSTEM_FIELDS:
        return keyword.startswith("var_")
    return True


def _registered_flow_fields(plan):
    out = set()
    for node in plan.get("nodes", []):
        p = node.get("params", {})
        t = node.get("type")
        if t == "save_field" and p.get("field") and p["field"].startswith("var_"):
            out.add(p["field"])
        if t in ("formatter_text", "formatter_image") and p.get("output_field") and p["output_field"].startswith("var_"):
            out.add(p["output_field"])
        if t == "evaluate_message_body" and p.get("save_to"):
            out.add(p["save_to"])
        if t == "evaluate_multimedia" and p.get("media_field"):
            out.add(p["media_field"])
        if t == "http_v2":
            for item in p.get("fields_to_save", []):
                if item.get("field"):
                    out.add(item["field"])
        if t == "location":
            out.update({"var_latitud", "var_longitud", "var_sede_cercana"})
    return out


def _used_flow_fields(plan):
    return set(re.findall(r"\{\{\s*flow_field\.([A-Za-z0-9_áéíóúÁÉÍÓÚñÑ-]+)\s*\}\}", json.dumps(plan, ensure_ascii=False)))


def _build_adjacency(edges):
    adj = {}
    for e in edges:
        adj.setdefault(e.get("from"), []).append(e.get("to"))
    return adj


def _reachable_from(start, adj):
    visited = set()
    q = deque([start])
    while q:
        cur = q.popleft()
        if cur in visited:
            continue
        visited.add(cur)
        for nxt in adj.get(cur, []):
            if nxt not in visited:
                q.append(nxt)
    return visited


def _validate_reachable_terminals(nodes, edges, warns):
    """PROBLEMA 1: verifica que assignation/typification sean alcanzables desde bot.

    Un nodo puede tener conexión entrante y aun así quedar huérfano en el canvas si su rama
    no cuelga de bot (p.ej. `Asesor taller chat` solo alcanzado por edges que la LLM olvidó
    integrar). Los saltos NO son edges: se resuelven por params.target, así que este BFS solo
    recorre el árbol físico y detecta terminales que el layout dejaría flotando."""
    bot_id = next((n.get("id") for n in nodes if n.get("type") == "bot"), None)
    if not bot_id:
        return
    visited = _reachable_from(bot_id, _build_adjacency(edges))
    jump_targets = {
        n.get("params", {}).get("target")
        for n in nodes if n.get("type") == "jump"
    }
    jumpstart_ids_by_label = {
        n.get("params", {}).get("label"): n.get("id")
        for n in nodes if n.get("type") == "jump_start"
    }
    # Marcar como alcanzables los destinos de salto (JumpStart) y todo lo que cuelga de ellos.
    adj = _build_adjacency(edges)
    for label in jump_targets:
        js_id = jumpstart_ids_by_label.get(label)
        if js_id:
            visited |= _reachable_from(js_id, adj)
    for n in nodes:
        if n.get("type") in {"assignation", "typification"} and n.get("id") not in visited:
            label = n.get("params", {}).get("label", n.get("id"))
            warns.append(f"Terminal posiblemente inalcanzable desde bot (huérfano en canvas): {label}")


def _destination_of_nodes(nodes, edges, by_id):
    """Mapa node_id -> label del JumpStart al que pertenece (nodos que cuelgan de un JumpStart
    sin pasar por otro). Los nodos del flujo principal (desde bot) no se mapean."""
    adj = _build_adjacency(edges)
    node_dest = {}
    for n in nodes:
        if n.get("type") != "jump_start":
            continue
        js_id = n.get("id")
        js_label = n.get("params", {}).get("label", js_id)
        q = deque([js_id])
        visited = set()
        while q:
            cur = q.popleft()
            if cur in visited:
                continue
            visited.add(cur)
            for nxt in adj.get(cur, []):
                if by_id.get(nxt, {}).get("type") == "jump_start":
                    continue
                if nxt not in visited:
                    q.append(nxt)
        for nid in visited:
            if nid != js_id:
                node_dest.setdefault(nid, js_label)
    return node_dest


def _validate_cross_destination_edges(nodes, edges, by_id, warns):
    """PROBLEMAS 3 y 4: advierte sobre edges físicos que cruzan de un destino de salto a otro.

    Conectar la salida de un componente de un JumpStart directo a un componente de OTRO JumpStart
    genera una línea larga que cruza el canvas; lo correcto es usar un Jump (params.target)."""
    node_dest = _destination_of_nodes(nodes, edges, by_id)
    # Las terminales compartidas (typification/assignation/flowchart_end) las DUPLICA el assembler por
    # destino, así que conectar a ellas desde cualquier rama no cruza líneas: no se advierten.
    duplicated_terminals = {"typification", "assignation", "flowchart_end"}
    reported = set()
    for edge in edges:
        frm = edge.get("from")
        to = edge.get("to")
        # Los Jump no dibujan edge físico al destino; se ignoran como origen de cruce.
        if by_id.get(frm, {}).get("type") == "jump" or by_id.get(to, {}).get("type") == "jump_start":
            continue
        if by_id.get(to, {}).get("type") in duplicated_terminals:
            continue
        frm_dest = node_dest.get(frm)
        to_dest = node_dest.get(to)
        if frm_dest and to_dest and frm_dest != to_dest and (frm, to) not in reported:
            reported.add((frm, to))
            frm_label = by_id.get(frm, {}).get("params", {}).get("label", frm)
            to_label = by_id.get(to, {}).get("params", {}).get("label", to)
            warns.append(
                f"Conexión cruza destinos de salto ({frm_dest} → {to_dest}: {frm_label} → {to_label}); "
                f"el assembler la convertirá en Jump automáticamente si el destino lo permite; "
                f"si no, apunta a un Mensaje/Smarton del destino o usa un Jump explícito"
            )


def _validate_call_permission_pattern(nodes, edges, by_id, errs, warns):
    """PROBLEMA 7: valida el patrón de llamada call_permission → (calls / mensaje / cierre)."""
    outgoing = {}
    for e in edges:
        outgoing.setdefault(e.get("from"), []).append(e)
    for node in nodes:
        if node.get("type") != "call_permission":
            continue
        label = node.get("params", {}).get("label", node.get("id"))
        for edge in outgoing.get(node.get("id"), []):
            if edge.get("port") != "out":
                continue
            idx = edge.get("port_index", 0)
            target = by_id.get(edge.get("to"), {})
            target_type = target.get("type")
            target_label = target.get("params", {}).get("label", edge.get("to"))
            if idx == 0:  # Tiene permiso -> llamada (directa o vía salto)
                if target_type not in {"calls", "jump"}:
                    errs.append(
                        f"call_permission '{label}' salida 'Tiene permiso' debe ir a Llamada "
                        f"(o un salto a Llamada), no a {target_type} ({target_label})"
                    )
            elif idx == 1:  # No tiene permiso -> mensaje que pide autorización
                if target_type not in {"message_text", "message_buttons"}:
                    errs.append(
                        f"call_permission '{label}' salida 'No tiene permiso' debe ir a un mensaje "
                        f"que pida autorización, no a {target_type} ({target_label})"
                    )
            elif idx == 2:  # Límite excedido -> cierre / asesor
                if target_type not in {"typification", "assignation"}:
                    warns.append(
                        f"call_permission '{label}' salida 'Límite excedido' debería ir a tipificación "
                        f"o asignación a asesor, va a {target_type} ({target_label})"
                    )


def _validate_advanced_jump_typification(nodes, edges, by_id, warns):
    """PROBLEMA 6: un Jump avanzado (find_flow desactivado / repeticiones) conecta su salida física
    a una tipificación; esa tipificación debe tener descripción propia y no ser genérica."""
    generic = {"", "abandono bot", "no se entendió la solicitud del cliente", "fin autogestión"}
    outgoing = {}
    for e in edges:
        outgoing.setdefault(e.get("from"), []).append(e)
    for node in nodes:
        if node.get("type") != "jump" or not _jump_needs_terminal_after(node):
            continue
        label = node.get("params", {}).get("label", node.get("id"))
        for edge in outgoing.get(node.get("id"), []):
            target = by_id.get(edge.get("to"), {})
            if target.get("type") != "typification":
                continue
            tp = target.get("params", {})
            desc = (tp.get("description") or "").strip()
            target_label = tp.get("label", edge.get("to"))
            if not desc or desc.lower() in generic or GENERIC_LABEL_RE.match((target_label or "").strip()):
                warns.append(
                    f"Tipificación del salto avanzado '{label}' es genérica o sin descripción: {target_label}; "
                    f"dale un nombre y una descripción que expliquen el cierre"
                )


def main():
    if len(sys.argv) != 2:
        print("Uso: python3 builders/plan_validator.py flow_plan.json")
        raise SystemExit(1)
    plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    errs, warns = validate(plan)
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

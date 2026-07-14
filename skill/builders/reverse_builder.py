"""Convierte un real.json (flow_metadata) en un plan lógico compacto + snapshot técnico.

El plan resultante NO contiene posiciones ni IDs físicos: solo lógica (nodos, params, edges),
ordenado como se lee el flujo (Flujo principal primero, luego cada destino de salto en el orden
en que se invoca). Todo lo físico (celdas originales, puertos de cada edge) vive en el snapshot.

Uso:
  python3 builders/reverse_builder.py real.json plan.json [--snapshot snap.json] [--outline outline.md]
"""
import argparse
import json
import math
import re
import sys
from collections import deque
from pathlib import Path

if __package__ in (None, ""):
    sys.path.append(str(Path(__file__).resolve().parents[1]))
    from builders.real_validator import _parse_label_timeout
else:
    from .real_validator import _parse_label_timeout


TYPE_MAP = {
    "app.Bot": "bot",
    "app.SaveField": "save_field",
    "app.Formatter": "formatter_text",
    "app.HttpV2": "http_v2",
    "app.Typification": "typification",
    "app.FlowchartEnd": "flowchart_end",
    "app.Smarton": "smarton_generic",
    "app.Stage": "stage",
    "app.Calls": "calls",
    "app.Tag": "tag",
    "app.ClientRecognition": "client_recognition",
    "app.HubspotCreateContact": "hubspot_create_contact",
    "app.HubspotClientRecognition": "hubspot_client_recognition",
    "app.Location": "location",
    "app.Jump": "jump",
    "app.JumpStart": "jump_start",
    "app.Asignation": "assignation",
    "app.Wait": "wait",
    "app.Note": "note",
    "app.Init": "init",
    "app.Webhook": "webhook",
    "app.MessageTemplate": "message_template",
    "app.DynamicList": "dynamic_list",
    "app.Trigger": "trigger",
}

MAIN_SECTION = "Flujo principal"


def _is_link(cell):
    return bool(cell.get("source") and cell.get("target"))


def _label(cell):
    attrs = cell.get("attrs") or {}
    return (
        ((attrs.get("alternativeLabel") or {}).get("text"))
        or ((attrs.get("label") or {}).get("text"))
        or ((attrs.get("headerLabel") or {}).get("text"))
        or cell.get("id")
        or "Componente"
    )


def _slug(text, used):
    base = re.sub(r"[^A-Za-z0-9áéíóúÁÉÍÓÚñÑ]+", "_", (text or "nodo").strip().lower())
    base = re.sub(r"_+", "_", base).strip("_")[:42] or "nodo"
    candidate = base
    idx = 2
    while candidate in used:
        candidate = f"{base[:38]}_{idx}"
        idx += 1
    used.add(candidate)
    return candidate


def _port_label(port):
    attrs = port.get("attrs") or {}
    return (
        ((attrs.get("portLabel") or {}).get("text"))
        or ((attrs.get("selectedOption") or {}).get("text"))
        or ((attrs.get("data") or {}).get("label"))
        or port.get("category")
        or port.get("group")
        or ""
    )


def _alias_for_port(port):
    category = port.get("category")
    group = port.get("group")
    text = _port_label(port).lower()
    attrs = port.get("attrs") or {}
    if (attrs.get("selectedOption") or {}).get("selectedResult") == "permission":
        return "out"
    if category == "permissions":
        return "out"
    if category in {"success", "failure", "other", "no_answer", "message_body", "button", "multimedia"}:
        return category
    if group in {"default", "neutral"}:
        return category or group
    if "sin respuesta" in text:
        return "no_answer"
    if "error" in text or "fallida" in text or "no recibida" in text:
        return "failure"
    if "otro" in text or "perdida" in text:
        return "other"
    if "atendida" in text or "éxito" in text or "exito" in text or "guardado" in text:
        return "success"
    return "out"


def _port_alias_and_index(source, port_id):
    aliases = []
    for port in (source.get("ports") or {}).get("items") or []:
        if port.get("group") == "in":
            continue
        alias = _alias_for_port(port)
        aliases.append(alias)
        if port.get("id") == port_id:
            return alias, max(0, aliases.count(alias) - 1)
    return "out", 0


def _timeout_from_ports(cell, default_minutes=30, default_period="minutos"):
    for port in (cell.get("ports") or {}).get("items") or []:
        if _alias_for_port(port) != "no_answer":
            continue
        data = ((port.get("attrs") or {}).get("data") or {})
        period = data.get("period") or {}
        if period.get("time"):
            return {"no_answer_minutes": period["time"], "no_answer_period": period.get("label", default_period)}
        parsed = _parse_label_timeout(_port_label(port))
        if parsed:
            return {"no_answer_minutes": parsed[0], "no_answer_period": parsed[1]}
    data = (cell.get("attrs") or {}).get("data") or {}
    period = (data.get("no_answer") or {}).get("period") or data.get("period") or {}
    if period.get("time"):
        return {"no_answer_minutes": period.get("time"), "no_answer_period": period.get("label", default_period)}
    return {"no_answer_minutes": default_minutes, "no_answer_period": default_period}


def _out_ports(cell):
    return [p for p in (cell.get("ports") or {}).get("items") or [] if p.get("group") != "in"]


# ---------------------------------------------------------------- mensajes

def _message_params(cell, label):
    attrs = cell.get("attrs") or {}
    info = ((attrs.get("data") or {}).get("info")) or {}
    if isinstance(((attrs.get("data") or {}).get("info")), dict):
        # info presente: su text es la verdad (un mensaje solo-multimedia tiene text vacío legítimo)
        text = info.get("text") or ""
    else:
        text = ((attrs.get("description") or {}).get("text")) or _legacy_message_text(attrs) or ""
    selected_kw = ((((attrs.get("selectedOption") or {}).get("selected")) or {}).get("keyword")) or ""
    if selected_kw == "carousel" or info.get("carouselCards"):
        cards = []
        for card in info.get("carouselCards") or []:
            cards.append({
                "description": ((card.get("description") or {}).get("text")) or "",
                "image_url": ((card.get("media") or {}).get("url")) or "",
                "buttons": [
                    {"text": b.get("text", ""), "value": b.get("value", "")}
                    for b in card.get("buttons") or []
                ],
            })
        header = ((info.get("carouselHeader") or {}).get("text")) or ""
        return "message_carousel", {"label": label, "header": header, "cards": cards}
    if info.get("selectedField"):
        return "message_dynamic_buttons", {
            "label": label,
            "text": text,
            "field": (info.get("selectedField") or {}).get("keyword", ""),
        }
    params = {"label": label, "text": text}
    file_info = info.get("file")
    if info.get("imgCheck") and isinstance(file_info, dict):
        url = file_info.get("mediaUrl") or file_info.get("url")
        if url:
            params["image_url"] = url
    buttons = [b for b in (info.get("buttons") or []) if b] if info.get("buttonsCheck") else []
    if buttons:
        return "message_buttons", {**params, "buttons": buttons}
    return "message_text", params


def _legacy_message_text(attrs):
    content = (
        (((attrs.get("message") or {}).get("content") or {}).get("body"))
        or ((attrs.get("message") or {}).get("content"))
        or ((attrs.get("text") or {}).get("text"))
        or ""
    )
    return content.get("content") if isinstance(content, dict) else content


# ---------------------------------------------------------------- evaluate

def _evaluate_params(cell, label):
    attrs = cell.get("attrs") or {}
    data = attrs.get("data") or {}
    timeout = _timeout_from_ports(cell)
    buttons = []
    branches = []
    multimedia = None
    permissions = False
    for port in _out_ports(cell):
        alias = _alias_for_port(port)
        pattrs = port.get("attrs") or {}
        selected = pattrs.get("selectedOption") or {}
        if alias == "multimedia" or pattrs.get("multimediaCast"):
            cast = pattrs.get("multimediaCast") or {}
            multimedia = {
                "media_field": cast.get("keyword") or cast.get("fieldName") or "var_multimedia",
                "encoding": cast.get("encoding", "base64"),
            }
        elif alias == "button":
            value = selected.get("value") or selected.get("title") or _port_label(port)
            buttons.append(re.sub(r"^(es igual que|contiene)\s+", "", str(value), flags=re.I).strip())
        elif alias == "message_body":
            value = selected.get("value") or selected.get("title") or _port_label(port)
            branch = {"value": str(value)}
            if selected.get("category") and selected["category"] != "contains":
                branch["operator"] = selected["category"]
                branch["text"] = selected.get("text", "")
            branches.append(branch)
        if selected.get("valueType") == "Permiso de llamada" or port.get("category") == "permissions":
            permissions = True
    if multimedia:
        return "evaluate_multimedia", {"label": label, **multimedia, **timeout}
    if permissions:
        return "evaluate_permissions", {"label": label, **timeout}
    if buttons:
        return "evaluate_buttons", {"label": label, "values": buttons, **timeout}
    params = {"label": label, "branches": branches, **timeout}
    current = data.get("currentVariableName")
    if data.get("isVariableChecked") and isinstance(current, dict) and current.get("keyword"):
        params["save_to"] = current["keyword"]
    return "evaluate_message_body", params


# ---------------------------------------------------------------- conditional

def _conditional_params(cell, label):
    ports = _out_ports(cell)
    if any(
        (((p.get("attrs") or {}).get("selectedOption") or {}).get("selectedResult")) == "permission"
        for p in ports
    ):
        return "call_permission", {"label": label}
    branches = []
    field = None
    for port in ports:
        if port.get("group") != "out":
            continue  # 'Otro' (default) es implícito
        selected = ((port.get("attrs") or {}).get("selectedOption")) or {}
        result = selected.get("selectedResult")
        plabel = (_port_label(port) or "Condición")[:40]
        if result == "contactStage":
            stage_values = [v.get("keyword") for v in (selected.get("valueType") or []) if isinstance(v, dict)]
            branches.append({"label": plabel, "stage_values": stage_values})
            continue
        if result == "schedule":
            schedule = [
                {"days": s.get("days", []), "start": s.get("start", ""), "final": s.get("final", "")}
                for s in ((selected.get("currentSchedule") or {}).get("available") or [])
            ]
            branches.append({"label": plabel, "schedule": schedule})
            continue
        conditions = selected.get("conditions") or []
        if conditions:
            conds = []
            for c in conditions:
                conds.append({
                    "field": ((c.get("valueType") or {}).get("keyword")) or "",
                    "operator": ((c.get("operator") or {}).get("category")) or "contains",
                    "value": str(((c.get("value") or {}).get("body")) or ""),
                    **({"join": c.get("condition")} if c.get("condition") else {}),
                })
            field = field or conds[0]["field"]
            same_field = all(c["field"] == conds[0]["field"] for c in conds)
            same_op = all(c["operator"] == conds[0]["operator"] for c in conds)
            all_or = all(c.get("join") in (None, "OR") for c in conds)
            if same_field and same_op and all_or:
                branch = {"label": plabel, "operator": conds[0]["operator"], "values": [c["value"] for c in conds]}
                if conds[0]["field"] != field:
                    branch["field"] = conds[0]["field"]
            else:
                branch = {"label": plabel, "conditions": conds}
            branches.append(branch)
        else:
            branches.append({"label": plabel, "value": _port_label(port) or "Condición"})
    return "conditional", {"label": label, "field": field or "var_condicion", "branches": branches}


# ---------------------------------------------------------------- smarton

def _smarton_params(cell, label):
    data = (cell.get("attrs") or {}).get("data") or {}
    mode = data.get("type")
    timeout = _timeout_from_ports(cell)
    common = data.get("commonCfg") or {}
    fields = []
    for item in common.get("fieldOptions") or []:
        if not isinstance(item, dict):
            continue
        optional = item.get("optionalField") or {}
        fields.append({
            "keyword": optional.get("keyword") or optional.get("name") or "campo",
            "name": optional.get("name") or optional.get("keyword") or "Campo",
            "prompt": optional.get("description", ""),
            "required": item.get("required", True),
            "type": optional.get("type", "Texto"),
            "id": optional.get("id"),
        })
    interactive = {}
    for item in common.get("interactiveMessages") or []:
        if isinstance(item, dict) and item.get("enabled"):
            interactive[item.get("type")] = item.get("instructions", "")
    if mode == "saveFields":
        response = common.get("responseConfig") or {}
        return "smarton_save_fields", {
            "label": label,
            "fields": fields,
            "structure": ((response.get("structure") or {}).get("body")),
            "tone": ((response.get("tone") or {}).get("body")),
            **timeout,
        }
    generic = data.get("genericModeCfg") or {}
    intents = [
        {"name": item.get("intentValue", "Intención"), "description": item.get("intentPrompt", "")}
        for item in generic.get("intents") or []
    ]
    params = {
        "label": label,
        "description": generic.get("description") or label,
        "prompt": (((generic.get("promptValue") or {}).get("body")) or ""),
        "intents": intents,
        "fields": fields,
        **timeout,
    }
    if interactive:
        params["interactive"] = interactive
    model = (generic.get("modelAI") or {}).get("name")
    if model:
        params["model"] = model
    return "smarton_generic", params


# ---------------------------------------------------------------- resto de tipos

def _http_params(cell, label):
    attrs = cell.get("attrs") or {}
    http = attrs.get("http") or {}
    data = http.get("data") or attrs.get("data") or {}
    optional = http.get("optionalFields") or attrs.get("optionalFields") or {}
    url = data.get("url") or ((optional.get("url") or {}).get("replaced")) or ((optional.get("url") or {}).get("body")) or ""
    body = data.get("body")
    if body in (None, ""):
        body = ((optional.get("body") or {}).get("content")) or ""
    headers = []
    for h in data.get("headers") or []:
        if not isinstance(h, dict):
            continue
        item = {"key": h.get("key", ""), "value": h.get("value", "")}
        if h.get("isSensitive"):
            item["sensitive"] = True
        headers.append(item)
    fields_to_save = []
    for f in http.get("fieldsToSave") or data.get("fieldsToSave") or []:
        if not isinstance(f, dict):
            continue
        target = f.get("dynamicField") or f.get("optionalField") or {}
        fields_to_save.append({"field": target.get("keyword", ""), "response_key": f.get("responseKey", "")})
    return "http_v2", {
        "label": label,
        "method": data.get("method", "GET"),
        "url": url,
        "headers": headers,
        "body": body,
        "fields_to_save": fields_to_save,
    }


def _formatter_params(cell, label):
    data = (cell.get("attrs") or {}).get("data") or {}
    out_field = (data.get("fieldOption") or {}).get("keyword") or ""
    prompt = ((data.get("prompt") or {}).get("body")) or ""
    if data.get("contentType") == "image" and data.get("imageField"):
        image_field = (data.get("imageField") or {}).get("keyword") or ""
        return "formatter_image", {
            "label": label, "image_field": image_field, "output_field": out_field, "prompt": prompt,
        }
    return "formatter_text", {"label": label, "output_field": out_field, "prompt": prompt}


def _save_field_params(cell, label):
    data = (cell.get("attrs") or {}).get("data") or {}
    field = data.get("currentVariableName") or data.get("field") or {}
    keyword = field.get("keyword") if isinstance(field, dict) else str(field or "var_campo")
    return "save_field", {"label": label, "field": keyword or "var_campo", "value": data.get("value")}


def _assignation_params(cell, label):
    attrs = cell.get("attrs") or {}
    group = ((attrs.get("group") or {}).get("data")) or attrs.get("data", {}).get("group") or {}
    name = group.get("name") or group.get("displayName") if isinstance(group, dict) else str(group)
    params = {"label": label, "group": name or label}
    desc = attrs.get("description") or {}
    if desc.get("textMessage"):
        params["message"] = desc["textMessage"]
    agent = ((attrs.get("agent") or {}).get("data")) or {}
    if isinstance(agent, dict) and agent.get("dynamic") and (agent.get("emailField") or {}).get("keyword"):
        params["agent_email_field"] = agent["emailField"]["keyword"]
    return "assignation", params


def _location_params(cell, label):
    data = (cell.get("attrs") or {}).get("data") or {}
    establishments = []
    for est in data.get("establishments") or []:
        establishments.append({
            "name": est.get("name", ""),
            "latitude": est.get("latitude"),
            "longitude": est.get("longitude"),
            "address": est.get("address", ""),
            "message": {"content": ((est.get("message") or {}).get("content")) or "", "values": []},
        })
    return "location", {"label": label, "establishments": establishments}


def _params_for(cell):
    label = _label(cell)[:30]
    raw_type = cell.get("type")
    if raw_type == "app.Message":
        return _message_params(cell, label)
    if raw_type == "app.Evaluate":
        return _evaluate_params(cell, label)
    if raw_type == "app.Conditional":
        return _conditional_params(cell, label)
    if raw_type == "app.Smarton":
        return _smarton_params(cell, label)
    if raw_type == "app.HttpV2":
        return _http_params(cell, label)
    if raw_type == "app.Formatter":
        return _formatter_params(cell, label)
    if raw_type == "app.SaveField":
        return _save_field_params(cell, label)
    if raw_type == "app.Asignation":
        return _assignation_params(cell, label)
    if raw_type == "app.Location":
        return _location_params(cell, label)
    if raw_type == "app.Typification":
        selected = (cell.get("attrs") or {}).get("selected") or {}
        typ = selected.get("typification") or {}
        return "typification", {
            "label": label,
            "name": typ.get("name") or label,
            "group": typ.get("group") or "Fin autogestión",
            "description": typ.get("description") or label,
            "id": selected.get("id") or "",
        }
    if raw_type == "app.Jump":
        data = (((cell.get("attrs") or {}).get("jump") or {}).get("data") or {})
        target = (data.get("initComponentGroup") or {}).get("label") or data.get("_target_label") or ""
        params = {"label": label, "target": target}
        if data.get("advancedSettings"):
            params["is_jump_end"] = data.get("isJumpEnd", True)
            params["jump_repetitions"] = data.get("jumpRepetitions")
        connected = data.get("connectedFlow")
        if isinstance(connected, dict) and connected.get("title"):
            params["connected_flow"] = connected["title"]  # salta a OTRO flujo; no editable desde el plan
        return "jump", params
    if raw_type == "app.Stage":
        stage = (((cell.get("attrs") or {}).get("data") or {}).get("stage") or {})
        return "stage", {"label": label, "keyword": stage.get("keyword", "awareness")}
    if raw_type == "app.Wait":
        data = (cell.get("attrs") or {}).get("data") or {}
        period = data.get("period") or {}
        return "wait", {"label": label, "time": period.get("time", data.get("time", 1)), "unit": period.get("label", "minutos")}
    if raw_type == "app.Note":
        attrs = cell.get("attrs") or {}
        text = ((attrs.get("noteText") or {}).get("text")) or ((attrs.get("text") or {}).get("text")) or label
        return "note", {"label": label, "text": text}
    mapped = TYPE_MAP.get(raw_type)
    if mapped:
        return mapped, {"label": label}
    return "unknown", {"label": label, "raw_type": raw_type}


# ---------------------------------------------------------------- orden lógico

def _order_and_sections(nodes, edges, id_to_key, raw_nodes):
    """Ordena las claves de nodos siguiendo el flujo: bot/init → BFS; luego cada JumpStart en el
    orden en que se invoca por primera vez; al final los no alcanzados. Devuelve (orden, secciones)."""
    by_key = {n["id"]: n for n in nodes}
    adj = {}
    for e in edges:
        adj.setdefault(e["from"], []).append(e["to"])

    jump_targets = {}  # key del jump -> key del jump_start destino
    js_by_label = {n["params"].get("label"): n["id"] for n in nodes if n["type"] == "jump_start"}
    for n in nodes:
        if n["type"] == "jump" and n["params"].get("target") in js_by_label:
            jump_targets[n["id"]] = js_by_label[n["params"]["target"]]

    order = []
    section_of = {}
    visited = set()

    def bfs(root, section):
        queue = deque([root])
        while queue:
            cur = queue.popleft()
            if cur in visited:
                continue
            visited.add(cur)
            order.append(cur)
            section_of[cur] = section
            for nxt in adj.get(cur, []):
                if nxt not in visited and by_key.get(nxt, {}).get("type") != "jump_start":
                    queue.append(nxt)

    roots = [n["id"] for n in nodes if n["type"] in {"bot", "init"}]
    for root in roots:
        bfs(root, MAIN_SECTION)

    # Destinos de salto en el orden en que el flujo los invoca por primera vez.
    pending = deque(k for k in order if k in jump_targets)
    scheduled = set()
    while pending or any(n["type"] == "jump_start" and n["id"] not in visited for n in nodes):
        while pending:
            jump_key = pending.popleft()
            js_key = jump_targets.get(jump_key)
            if js_key and js_key not in visited and js_key not in scheduled:
                scheduled.add(js_key)
                label = by_key[js_key]["params"].get("label", js_key)
                before = len(order)
                bfs(js_key, label)
                pending.extend(k for k in order[before:] if k in jump_targets)
        leftover = next((n["id"] for n in nodes if n["type"] == "jump_start" and n["id"] not in visited), None)
        if leftover is None:
            break
        label = by_key[leftover]["params"].get("label", leftover)
        before = len(order)
        bfs(leftover, label)
        pending.extend(k for k in order[before:] if k in jump_targets)

    for n in nodes:
        if n["id"] not in visited and n["type"] != "note":
            before = len(order)
            bfs(n["id"], "Sueltos")
            pending = deque(k for k in order[before:] if k in jump_targets)

    return order, section_of


def _anchor_notes(nodes, raw_by_key, order, section_of):
    """Asigna a cada nota el nodo más cercano (por posición) como `anchor` y la inserta tras él."""
    positioned = [
        (key, raw_by_key[key].get("position") or {})
        for key in order
        if raw_by_key.get(key) and raw_by_key[key].get("position")
    ]
    by_key = {n["id"]: n for n in nodes}
    result = list(order)
    for note in [n for n in nodes if n["type"] == "note"]:
        pos = (raw_by_key.get(note["id"]) or {}).get("position") or {}
        best, best_d = None, float("inf")
        for key, p in positioned:
            d = math.hypot((p.get("x", 0) - pos.get("x", 0)), (p.get("y", 0) - pos.get("y", 0)))
            if d < best_d:
                best, best_d = key, d
        if best:
            note["params"]["anchor"] = best
            section_of[note["id"]] = section_of.get(best, MAIN_SECTION)
            result.insert(result.index(best) + 1, note["id"])
        else:
            section_of[note["id"]] = MAIN_SECTION
            result.append(note["id"])
    for n in nodes:
        if n["id"] not in result:
            result.append(n["id"])
            section_of.setdefault(n["id"], "Sueltos")
    return result


# ---------------------------------------------------------------- outline

def _detail_for(node):
    t = node["type"]
    p = node["params"]
    if t in {"message_text", "message_buttons", "message_dynamic_buttons"}:
        text = (p.get("text") or "").replace("\n", " ")[:90]
        extra = ""
        if t == "message_buttons":
            extra = f" [botones: {', '.join(p.get('buttons', []))}]"
        if t == "message_dynamic_buttons":
            extra = f" [botones dinámicos: {p.get('field')}]"
        if p.get("image_url"):
            extra += " [imagen]"
        return f"“{text}”{extra}"
    if t == "message_carousel":
        return f"carrusel: “{p.get('header','')[:60]}” ({len(p.get('cards', []))} tarjetas)"
    if t in {"evaluate_message_body"}:
        vals = ", ".join(b.get("value", "") for b in p.get("branches", []))[:80]
        return f"ramas: {vals} | Otro | Sin respuesta {p.get('no_answer_minutes')} {p.get('no_answer_period')}"
    if t == "evaluate_buttons":
        return f"botones: {', '.join(p.get('values', []))[:80]}"
    if t == "evaluate_multimedia":
        return f"guarda {p.get('media_field')} ({p.get('encoding')})"
    if t == "conditional":
        parts = []
        for b in p.get("branches", []):
            if b.get("stage_values"):
                parts.append(f"etapa ∈ {'/'.join(b['stage_values'])}")
            elif b.get("schedule"):
                slots = ", ".join(f"días {s.get('days')} {s.get('start')}-{s.get('final')}" for s in b["schedule"])
                parts.append(f"horario: {slots}")
            elif b.get("conditions"):
                parts.append(" ".join(
                    f"{c.get('join', '')} {c.get('field')} {c.get('operator')} {c.get('value')}".strip()
                    for c in b["conditions"]
                ))
            else:
                vals = b.get("values") or [b.get("value", "")]
                parts.append(f"{b.get('field') or p.get('field')} {b.get('operator', 'contiene')} {'/'.join(map(str, vals))}")
        return "; ".join(parts)[:110]
    if t == "http_v2":
        return f"{p.get('method')} {p.get('url', '')[:80]}"
    if t in {"formatter_text", "formatter_image"}:
        src = f"{p.get('image_field')} → " if t == "formatter_image" else ""
        return f"{src}{p.get('output_field')}: “{(p.get('prompt') or '')[:70]}…”"
    if t == "save_field":
        val = p.get("value")
        return f"{p.get('field')}" + (f" = {str(val)[:40]}" if val is not None else " (guarda respuesta)")
    if t in {"smarton_generic"}:
        ints = ", ".join(i.get("name", "") for i in p.get("intents", []))
        return f"intenciones: {ints or '—'}"
    if t == "smarton_save_fields":
        return f"campos: {', '.join(f.get('keyword','') for f in p.get('fields', []))}"
    if t == "jump":
        return f"→ {p.get('target')}"
    if t == "typification":
        return f"{p.get('name')} ({p.get('group')})"
    if t == "assignation":
        return f"grupo: {p.get('group')}"
    if t == "stage":
        return p.get("keyword", "")
    if t == "note":
        return f"“{(p.get('text') or '')[:100]}”"
    return ""


def build_outline(plan):
    lines = [f"# {plan.get('name', 'Flujo')}", ""]
    current = None
    for node in plan["nodes"]:
        section = node.get("section", MAIN_SECTION)
        if section != current:
            current = section
            lines.append(f"\n## {section}\n")
        detail = _detail_for(node)
        lines.append(f"- `{node['id']}` [{node['type']}] {node['params'].get('label','')}" + (f" — {detail}" if detail else ""))
    lines.append("\n## Conexiones\n")
    for e in plan["edges"]:
        port = e.get("port", "out")
        idx = f"[{e['port_index']}]" if e.get("port_index") else ""
        lines.append(f"- {e['from']} —{port}{idx}→ {e['to']}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- reverse

def reverse(real_path):
    payload = json.loads(Path(real_path).read_text(encoding="utf-8"))
    cells = payload.get("cells") or payload.get("graph", {}).get("cells") or []
    raw_nodes = [c for c in cells if not _is_link(c)]
    raw_links = [c for c in cells if _is_link(c)]
    raw_by_id = {c.get("id"): c for c in raw_nodes}
    used = set()
    id_to_key = {}
    nodes = []
    snapshot_nodes = {}
    unmapped = []

    for cell in raw_nodes:
        node_type, params = _params_for(cell)
        key = _slug(params.get("label") or cell.get("id"), used)
        id_to_key[cell.get("id")] = key
        nodes.append({"id": key, "type": node_type, "params": params})
        snapshot_nodes[key] = cell
        if node_type == "unknown":
            unmapped.append({"id": key, "label": params.get("label"), "raw_type": cell.get("type")})

    edges = []
    snapshot_links = []
    edge_ports = {}
    for link in raw_links:
        source_id = (link.get("source") or {}).get("id")
        target_id = (link.get("target") or {}).get("id")
        snapshot_links.append(link)
        if source_id not in id_to_key or target_id not in id_to_key:
            continue
        source = raw_by_id.get(source_id, {})
        source_port = (link.get("source") or {}).get("port")
        alias, index = _port_alias_and_index(source, source_port)
        edge = {"from": id_to_key[source_id], "to": id_to_key[target_id], "port": alias}
        if index:
            edge["port_index"] = index
        edges.append(edge)
        edge_ports[f"{edge['from']}|{alias}|{index}|{edge['to']}"] = source_port

    # Desambiguar saltos cuando hay JumpStarts con labels duplicados (legacy): anotar target_id.
    js_labels = {}
    for n in nodes:
        if n["type"] == "jump_start":
            js_labels.setdefault(n["params"].get("label"), []).append(n["id"])
    for n in nodes:
        if n["type"] != "jump":
            continue
        if len(js_labels.get(n["params"].get("target"), [])) > 1:
            cell = snapshot_nodes.get(n["id"]) or {}
            icg = (((cell.get("attrs") or {}).get("jump") or {}).get("data") or {}).get("initComponentGroup") or {}
            target_key = id_to_key.get(icg.get("id"))
            if target_key:
                n["params"]["target_id"] = target_key

    raw_by_key = {key: raw_by_id.get(cell_id) for cell_id, key in id_to_key.items()}
    order, section_of = _order_and_sections(nodes, edges, id_to_key, raw_nodes)
    order = _anchor_notes(nodes, raw_by_key, order, section_of)
    by_key = {n["id"]: n for n in nodes}
    ordered_nodes = []
    for key in order:
        node = by_key[key]
        node["section"] = section_of.get(key, MAIN_SECTION)
        ordered_nodes.append(node)

    rank = {key: i for i, key in enumerate(order)}
    edges.sort(key=lambda e: (rank.get(e["from"], 9999), rank.get(e["to"], 9999)))

    plan = {
        "name": Path(real_path).stem,
        "platform": "whatsapp",
        "mode": "analysis",
        "nodes": ordered_nodes,
        "edges": edges,
        "unmapped_components": unmapped,
        "summary": {
            "components": len(raw_nodes),
            "links": len(raw_links),
            "unmapped": len(unmapped),
            "sections": [MAIN_SECTION] + sorted({s for s in section_of.values() if s not in (MAIN_SECTION, "Sueltos")}),
        },
    }
    snapshot = {
        "source": str(real_path),
        "nodes": snapshot_nodes,
        "links": snapshot_links,
        "edge_ports": edge_ports,
    }
    return plan, snapshot


def main():
    parser = argparse.ArgumentParser(description="Convierte un flow_metadata real en un plan compacto editable.")
    parser.add_argument("real_json")
    parser.add_argument("plan_json")
    parser.add_argument("--snapshot", help="Archivo técnico con celdas originales para edición sin mover.")
    parser.add_argument("--outline", help="Además escribe un resumen legible en markdown (para análisis).")
    args = parser.parse_args()
    plan, snapshot = reverse(args.real_json)
    Path(args.plan_json).write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    snapshot_path = args.snapshot or str(Path(args.plan_json).with_suffix(".snapshot.json"))
    Path(snapshot_path).write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK -> {args.plan_json}")
    print(f"Snapshot -> {snapshot_path}")
    if args.outline:
        Path(args.outline).write_text(build_outline(plan), encoding="utf-8")
        print(f"Outline -> {args.outline}")
    if plan["unmapped_components"]:
        print("Componentes no mapeados (no tocar, avisar al usuario):")
        for item in plan["unmapped_components"]:
            print(f"  - {item['id']}: {item['raw_type']} ({item['label']})")


if __name__ == "__main__":
    main()

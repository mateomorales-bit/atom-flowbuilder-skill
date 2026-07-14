"""Reconstruye un real.json desde un plan analizado + snapshot, preservando posiciones.

- Componentes existentes: se clonan del snapshot y se les APLICAN los params del plan
  (textos, prompts, HTTP, headers, valores...). Editar el plan SÍ cambia la configuración.
- Componentes nuevos: se crean con las factories y se ubican cerca de su padre.
- Componentes eliminados del plan: desaparecen (sus edges deben re-cablearse en el plan).
- `--reorganize`: recalcula todo el layout como si fuera un flujo nuevo.
- Cambios ESTRUCTURALES dentro de un nodo (agregar/quitar botones, intenciones o ramas):
  cambia el `id` del nodo en el plan (p.ej. `menu` -> `menu_v2`) para que se regenere con
  la factory en vez de clonar los puertos viejos del snapshot.
"""
import argparse
import copy
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.append(str(Path(__file__).resolve().parents[1]))
    from builders import components
    from builders.assembler import FACTORIES, JUMP_ALLOWED_DIRECT_TARGETS, _auto_jump_far_edges, resolve_source_port
    from builders.envs import apply_env
    from builders.layout import layout, nudge_note_free
    from builders.links import make_link
    from builders.spacing import spread_cells
else:
    from . import components
    from .assembler import FACTORIES, JUMP_ALLOWED_DIRECT_TARGETS, _auto_jump_far_edges, resolve_source_port
    from .envs import apply_env
    from .layout import layout, nudge_note_free
    from .links import make_link
    from .spacing import spread_cells


def _label(cell):
    attrs = cell.setdefault("attrs", {})
    return ((attrs.get("alternativeLabel") or {}).get("text")) or ((attrs.get("label") or {}).get("text")) or cell.get("id")


def _set_label(cell, label):
    if not label:
        return
    label = label[:30]
    if label == _label(cell)[:30]:
        return  # nombre sin cambios: no tocar attrs (parity byte a byte con el original)
    attrs = cell.setdefault("attrs", {})
    attrs.setdefault("label", {})["text"] = label
    attrs["alternativeLabel"] = {"text": label}


def _is_known_factory(node):
    return node.get("type") in FACTORIES


def _clone_or_create(node, snapshot_nodes, z):
    original = snapshot_nodes.get(node["id"])
    if original:
        cell = copy.deepcopy(original)
        _apply_known_param_updates(cell, node)
        return cell
    if not _is_known_factory(node):
        raise RuntimeError(f"No se puede crear componente no mapeado: {node.get('id')} ({node.get('type')})")
    return FACTORIES[node["type"]](node.get("params", {}), z)


def _apply_known_param_updates(cell, node):
    """Aplica al clon del snapshot los params editables del plan. Textos y configuración se
    actualizan; los PUERTOS del clon no se tocan (para cambios de puertos, renombrar el id)."""
    params = node.get("params") or {}
    _set_label(cell, params.get("label"))
    node_type = node.get("type")
    attrs = cell.setdefault("attrs", {})

    if node_type in {"message_text", "message_buttons", "message_dynamic_buttons"}:
        _apply_message(attrs, params)

    if node_type == "message_carousel":
        info = attrs.setdefault("data", {}).setdefault("info", {})
        if params.get("header") is not None and params["header"] != (info.get("carouselHeader") or {}).get("text"):
            info["carouselHeader"] = {"text": params["header"], "replacedText": params["header"], "params": []}
            attrs.setdefault("description", {})["text"] = params["header"]
        if params.get("cards"):
            cards = info.get("carouselCards") or []
            for i, card in enumerate(params["cards"]):
                if i >= len(cards):
                    break
                if card.get("description") is not None:
                    cards[i].setdefault("description", {})["text"] = card["description"][:160]
                if card.get("image_url"):
                    cards[i].setdefault("media", {})["url"] = card["image_url"]

    if node_type == "note" and params.get("text"):
        attrs.setdefault("noteText", {})["text"] = params["text"]

    if node_type in {"formatter_text", "formatter_image"}:
        data = attrs.get("data")
        if not isinstance(data, dict):
            return  # formatter sin data en el snapshot: no inventar estructura
        if params.get("prompt"):
            body = params["prompt"] if isinstance(params["prompt"], str) else params["prompt"].get("body", "")
            if body != (data.get("prompt") or {}).get("body"):
                data["prompt"] = {"body": body, "values": components._placeholder_values(body)}
        if params.get("output_field"):
            current = data.get("fieldOption") or {}
            if current.get("keyword") != params["output_field"]:
                data["fieldOption"] = components._field_ref(params["output_field"], "formatter")
        if node_type == "formatter_image" and params.get("image_field"):
            current = data.get("imageField") or {}
            if current.get("keyword") != params["image_field"]:
                data["imageField"] = {
                    "category": "flow_field", "displayModules": ["http", "formatter"], "id": components.uid(),
                    "isFlowField": True, "originComponent": "evaluate", "type": "multimedia",
                    "keyword": params["image_field"], "name": params["image_field"],
                }

    if node_type == "http_v2":
        _apply_http(attrs, params)

    if node_type == "save_field":
        data = attrs.setdefault("data", {})
        if "value" in params and params["value"] != data.get("value"):
            data["value"] = params["value"]
            data["setField"] = params["value"] is not None
            attrs.setdefault("description", {})["text"] = "Declarar variable" if params["value"] is None else str(params["value"])
        if params.get("field"):
            current = data.get("currentVariableName") or {}
            if not isinstance(current, dict) or current.get("keyword") != params["field"]:
                data["currentVariableName"] = components._field_ref(params["field"], "save_field")

    if node_type in {"smarton_generic", "smarton_save_fields"}:
        _apply_smarton(attrs, params, node_type)

    if node_type == "assignation":
        current_group = ((attrs.get("group") or {}).get("data") or {}).get("name")
        if params.get("group_id"):
            attrs["group"] = {"data": {"id": params["group_id"], "name": params.get("group", ""), "displayName": params.get("group", ""), "active": True, "transferGroups": []}}
            attrs.setdefault("description", {})["text"] = params.get("group", "")
        elif current_group and params.get("group") and params["group"] != current_group:
            # solo renombrar grupos YA configurados; una asignación sin configurar se queda así
            attrs.setdefault("group", {}).setdefault("data", {})["name"] = params["group"]
            attrs["group"]["data"]["displayName"] = params["group"]
            attrs.setdefault("description", {})["text"] = params["group"]
        if params.get("message") is not None and params["message"] != (attrs.get("description") or {}).get("textMessage"):
            attrs.setdefault("description", {})["textMessage"] = params["message"]

    if node_type == "wait":
        if params.get("time"):
            unit = params.get("unit", "minutos")
            attrs.setdefault("data", {})["period"] = {"label": unit, "variable": unit, "time": params["time"]}
            attrs["data"]["finalTime"] = f"{params['time']} {unit}"
            attrs.setdefault("description", {})["text"] = f"{params['time']} {unit}"

    if node_type == "typification":
        selected = attrs.setdefault("selected", {})
        typ = selected.setdefault("typification", {})
        new_name = params.get("name") or params.get("label") or typ.get("name", "")
        new_group = params.get("group") or typ.get("group", "Fin autogestión")
        new_desc = params.get("description") or typ.get("description", "")
        # si la tipificación original no tenía name, el label es su nombre efectivo (no es un cambio)
        current_name = typ.get("name") or params.get("label") or ""
        if (new_name, new_group, new_desc) != (current_name, typ.get("group"), typ.get("description")):
            typ["name"] = new_name
            typ["group"] = new_group
            typ["description"] = new_desc
            selected["isEnd"] = True
        if "id" in params and (params.get("id") or "") != selected.get("id", ""):
            selected["id"] = params.get("id") or ""

    if node_type == "jump":
        data = attrs.setdefault("jump", {}).setdefault("data", {})
        target = params.get("target", "")
        current_target = (data.get("initComponentGroup") or {}).get("label") or data.get("_target_label", "")
        if target and target != current_target:
            data["_target_label"] = target
            data.pop("initComponentGroup", None)  # se re-resuelve por label en _resolve_jump_targets
        advanced = params.get("is_jump_end") is False or params.get("jump_repetitions") not in (None, "", 0, "0", 1, "1")
        # comparar COMPORTAMIENTO, no el flag: un jump con panel avanzado abierto pero valores default
        # (isJumpEnd true, repetitions 1) equivale a no-avanzado y no debe reescribirse.
        current_behavior = (data.get("isJumpEnd", True) is False) or str(data.get("jumpRepetitions", 1)) not in ("", "0", "1")
        if advanced != current_behavior:
            data["advancedSettings"] = advanced
            data["isJumpEnd"] = bool(params.get("is_jump_end", True))
            data["jumpRepetitions"] = str(params.get("jump_repetitions") or 1) if advanced else 1

    if node_type == "stage":
        keyword = params.get("keyword")
        current = ((attrs.get("data") or {}).get("stage") or {}).get("keyword")
        if keyword and keyword != current:
            name, order = components.STAGE_META.get(keyword, (keyword.title(), 1))
            data = attrs.setdefault("data", {})
            data["stage"] = {"id": f"{keyword}_id", "keyword": keyword, "name": name, "order": order, "active": True, "isSystem": True}


def _apply_message(attrs, params):
    info = attrs.setdefault("data", {}).setdefault("info", {})
    if params.get("text") is not None and params["text"] != info.get("text") and components._wa_bold(params["text"]) != info.get("text"):
        text = components._wa_bold(params["text"])
        info["text"] = text
        attrs["description"] = {"text": text, "replacedText": text, "values": components._placeholder_values(text)}
        # compat con estructuras legacy
        message = attrs.get("message")
        if isinstance(message, dict):
            content = message.get("content")
            if isinstance(content, dict):
                content["body"] = text
                content["content"] = text
            else:
                message["content"] = text
    if params.get("image_url") and params["image_url"] != (info.get("file") or {} if isinstance(info.get("file"), dict) else {}).get("mediaUrl"):
        file_info = info.get("file") if isinstance(info.get("file"), dict) else {}
        file_info.setdefault("type", "image")
        file_info.setdefault("mediaType", "image/png")
        file_info.setdefault("fileName", params["image_url"].rsplit("/", 1)[-1].split("?")[0][:60] or "imagen.png")
        file_info["mediaUrl"] = params["image_url"]
        info["file"] = file_info
        info["imgCheck"] = True
    if params.get("buttons"):
        old = info.get("buttons") or []
        if len(old) == len(params["buttons"]):
            info["buttons"] = list(params["buttons"])  # mismo número: solo renombra (los puertos conservan valor)


def _apply_http(attrs, params):
    http = attrs.setdefault("http", {})
    data = http.setdefault("data", {})
    if params.get("method"):
        data["method"] = params["method"]
    if params.get("url") and params["url"] != data.get("url"):
        data["url"] = params["url"]
        optional = http.setdefault("optionalFields", {})
        optional["url"] = {"replaced": params["url"], "values": components._placeholder_values(params["url"])}
    if "body" in params and params["body"] not in (None, ""):
        body = components._normalize_body(params["body"])
        current_body = data.get("body")
        current_content = ((http.get("optionalFields") or {}).get("body") or {}).get("content")
        unchanged = (
            current_body == body
            or (isinstance(params["body"], str) and params["body"] == current_content)
            or json.dumps(body, sort_keys=True) == json.dumps(current_body, sort_keys=True)
        )
        if not unchanged:
            data["body"] = body
            optional = http.setdefault("optionalFields", {})
            body_str = json.dumps(body, ensure_ascii=False) if isinstance(body, (dict, list)) else str(body)
            existing = optional.get("body") or {}
            optional["body"] = {**existing, "content": body_str, "values": components._placeholder_values(body_str)}
    if params.get("headers"):
        new_headers = [components.normalize_header(h) for h in params["headers"]]
        current = data.get("headers") or []
        # No-op si key/value no cambian: se conservan los headers originales (ids, flags) intactos.
        if [(h.get("key"), h.get("value")) for h in new_headers] != [(h.get("key"), h.get("value")) for h in current]:
            data["headers"] = new_headers
    if params.get("fields_to_save"):
        current = http.get("fieldsToSave") or []
        current_pairs = [(((f.get("dynamicField") or f.get("optionalField") or {}).get("keyword")), f.get("responseKey")) for f in current]
        new_pairs = [(f.get("field"), f.get("response_key")) for f in params["fields_to_save"]]
        if new_pairs != current_pairs:
            by_key = {((f.get("dynamicField") or f.get("optionalField") or {}).get("keyword")): f for f in current}
            rebuilt = []
            for f in params["fields_to_save"]:
                existing = by_key.get(f.get("field"))
                if existing:
                    existing["responseKey"] = f.get("response_key", existing.get("responseKey", ""))
                    rebuilt.append(existing)
                else:
                    rebuilt.append({"id": components.uid(), "fieldType": "dynamic", "isFocus": False,
                                    "responseKey": f.get("response_key", ""),
                                    "dynamicField": components.flow_field(f.get("field", "var_campo"), "http")})
            http["fieldsToSave"] = rebuilt


def _apply_smarton(attrs, params, node_type):
    data = attrs.get("data")
    if not isinstance(data, dict):
        return  # smarton sin data en el snapshot: no inventar estructura
    common = data.get("commonCfg") or {}
    if node_type == "smarton_generic":
        generic = data.get("genericModeCfg") or {}
        if params.get("prompt"):
            current = (generic.get("promptValue") or {}).get("body")
            body = components._wa_bold(params["prompt"])
            if params["prompt"] != current and body != current:
                generic["promptValue"] = {"body": body, "values": components._placeholder_values(body)}
                data["genericModeCfg"] = generic
        if params.get("description"):
            current_desc = generic.get("description")
            # el reverse usa el label como fallback de description: eso no es un cambio real
            if params["description"] != current_desc and not (not current_desc and params["description"] == params.get("label")):
                generic["description"] = params["description"]
                data["genericModeCfg"] = generic
        if params.get("intents"):
            existing = {i.get("intentValue"): i for i in generic.get("intents") or []}
            if len(existing) == len(params["intents"]):
                for intent in params["intents"]:
                    target = existing.get(intent.get("name"))
                    if target and intent.get("description") and target.get("intentPrompt") != intent["description"]:
                        target["intentPrompt"] = components._wa_bold(intent["description"])
    else:
        response = common.get("responseConfig") or {}
        if params.get("structure") and params["structure"] != (response.get("structure") or {}).get("body"):
            response["structure"] = {"body": params["structure"], "values": components._placeholder_values(params["structure"])}
            common["responseConfig"] = response
        if params.get("tone") and params["tone"] != (response.get("tone") or {}).get("body"):
            response["tone"] = {"body": params["tone"], "values": components._placeholder_values(params["tone"])}
            common["responseConfig"] = response
    if params.get("fields"):
        existing = {(i.get("optionalField") or {}).get("keyword"): i for i in common.get("fieldOptions") or []}
        for f in params["fields"]:
            target = existing.get(f.get("keyword"))
            if target:
                if f.get("prompt"):
                    target.setdefault("optionalField", {})["description"] = f["prompt"]
                if "required" in f:
                    target["required"] = f["required"]


def _ensure_http_branch_ports(cell):
    """HTTPs LEGACY traen puertos viejos (`in` + `out` plano, sin categorías). Si el plan cablea
    `success`/`failure`, se actualizan los puertos al formato moderno: el `out` existente se convierte
    en la salida 'Éxito' (conserva su id → los links viejos siguen válidos) y se agrega el puerto
    'Error'. Devuelve True si hizo el upgrade."""
    items = (cell.get("ports") or {}).get("items") or []
    if any(p.get("category") in ("success", "failure") for p in items):
        return False
    plain_out = next((p for p in items if p.get("group") == "out"), None)
    if plain_out is None:
        return False

    def pill(text, x):
        return {
            "portLabel": {"x": 0, "textAnchor": "middle", "fill": "#52525C", "fontWeight": 500, "text": text},
            "portBody": {"rx": 14, "ry": 14, "fill": "#F4F7FA", "stroke": "#D8E1EB", "strokeWidth": 1},
            "centerHalfLinePort": {"stroke": "#52525C", "strokeWidth": 1.25},
            "portRemoveButton": {"display": "none"},
        }

    plain_out["group"] = "default"
    plain_out["category"] = "success"
    plain_out["args"] = {"x": -95, "y": 180}
    plain_out["attrs"] = pill("Éxito", -95)
    items.append({"id": components.uid(), "group": "default", "category": "failure",
                  "args": {"x": 175, "y": 180}, "attrs": pill("Error", 175)})
    return True


def _source_port_id(source, edge, edge_ports):
    key = f"{edge.get('from')}|{edge.get('port', 'out')}|{edge.get('port_index', 0) or 0}|{edge.get('to')}"
    port_ids = {p.get("id") for p in (source.get("ports") or {}).get("items", [])}
    snapshot_port = (edge_ports or {}).get(key)
    if snapshot_port in port_ids:
        return snapshot_port
    meta_port = (edge.get("_meta") or {}).get("source_port_id")  # compat con planes antiguos
    if meta_port in port_ids:
        return meta_port
    return resolve_source_port(source, edge.get("port", "out"), edge.get("port_index"))


def _resolve_jump_targets(plan, nodes_by_key):
    logical_by_label = {
        (n.get("params") or {}).get("label"): n
        for n in plan.get("nodes", [])
        if (n.get("params") or {}).get("label")
    }
    labels = {label: node["id"] for label, node in logical_by_label.items()}
    jumpstarts = {
        (n.get("params") or {}).get("label"): n["id"]
        for n in plan.get("nodes", [])
        if n.get("type") == "jump_start" and (n.get("params") or {}).get("label")
    }
    plan_by_id = {n["id"]: n for n in plan.get("nodes", [])}
    cells_by_id = {c.get("id"): c for c in nodes_by_key.values()}
    for node in plan.get("nodes", []):
        if node.get("type") != "jump":
            continue
        target_label = (node.get("params") or {}).get("target")
        # Si el salto ya apunta a una celda viva cuyo label coincide con el target, respetarlo tal cual
        # (los labels pueden estar duplicados en flujos legacy; el id original es la verdad).
        jump_data = ((nodes_by_key[node["id"]].get("attrs") or {}).get("jump") or {}).get("data") or {}
        current_icg = jump_data.get("initComponentGroup") or {}
        current_cell = cells_by_id.get(current_icg.get("id"))
        if current_cell is not None and current_icg.get("label") == target_label and not (node.get("params") or {}).get("target_id"):
            continue
        target_key = (node.get("params") or {}).get("target_id") or jumpstarts.get(target_label)
        if not target_key:
            # por label del destino, o (red de seguridad) por ID de nodo del plan
            target_node = logical_by_label.get(target_label) or plan_by_id.get(target_label)
            if target_node and target_node.get("type") in JUMP_ALLOWED_DIRECT_TARGETS | {"jump_start"}:
                target_key = target_node["id"]
        if not target_key or target_key not in nodes_by_key:
            if not current_icg.get("id"):
                print(f"  AVISO: salto '{(node.get('params') or {}).get('label', node['id'])}' sin destino resoluble (target='{target_label}'); quedará sin configurar")
            continue
        target = nodes_by_key[target_key]
        visible = ((target.get("attrs") or {}).get("alternativeLabel") or {}).get("text") or target_label
        data = nodes_by_key[node["id"]].setdefault("attrs", {}).setdefault("jump", {}).setdefault("data", {})
        current = data.get("initComponentGroup") or {}
        if current.get("id") == target["id"]:
            continue  # ya apunta al destino correcto: no tocar (conserva color/estructura original)
        data["initComponentGroup"] = {"id": target["id"], "type": target["type"], "label": visible, "color": current.get("color") or "rgb(6, 24, 190)"}


def _place_anchored_notes(plan, nodes_by_key, note_keys):
    """Tras reorganizar, cada nota se coloca junto a su `anchor` (el nodo que comenta)."""
    fallback_x = min((c["position"]["x"] for k, c in nodes_by_key.items() if k not in note_keys and "position" in c), default=0) - 320
    fallback_y = min((c["position"]["y"] for k, c in nodes_by_key.items() if k not in note_keys and "position" in c), default=0)
    for node in plan.get("nodes", []):
        if node.get("type") != "note" or node["id"] not in nodes_by_key:
            continue
        note = nodes_by_key[node["id"]]
        anchor = nodes_by_key.get((node.get("params") or {}).get("anchor"))
        if anchor and "position" in anchor:
            aw = anchor.get("size", {}).get("width", 72)
            note["position"] = {"x": anchor["position"]["x"] + aw + 80, "y": anchor["position"]["y"] - 44}
        else:
            note["position"] = {"x": fallback_x, "y": fallback_y}
            fallback_y += 200
        nudge_note_free(note, list(nodes_by_key.values()))


def _place_new_nodes(nodes_by_key, plan, new_keys):
    if not new_keys:
        return
    incoming = {}
    for edge in plan.get("edges", []):
        incoming.setdefault(edge["to"], []).append(edge)
    # Colocación simple: cada componente nuevo cerca de la salida de su padre, SIN preocuparse por
    # solapamientos — el pase final de espacio de salva (spread_cells) recoloca lo necesario.
    for key in new_keys:
        cell = nodes_by_key[key]
        parents = [edge["from"] for edge in incoming.get(key, []) if edge.get("from") in nodes_by_key]
        parent = nodes_by_key.get(parents[0]) if parents else None
        if parent and "position" in parent:
            px = parent["position"]["x"]
            py = parent["position"]["y"]
            ph = parent.get("size", {}).get("height", 72)
            cell["position"] = {"x": px, "y": py + ph + 280}
        else:
            positioned = [c for c in nodes_by_key.values() if "position" in c and c is not cell]
            min_x = min((c["position"]["x"] for c in positioned), default=-5744)
            max_y = max((c["position"]["y"] for c in positioned), default=-168)
            cell["position"] = {"x": min_x, "y": max_y + 280}



def _expand_shared_for_reorganize(plan, snapshot_nodes):
    """Al reorganizar, las terminales compartidas (tipificación/asignación/fin) — y las etapas cuya
    continuación es terminal — se DUPLICAN por rama para que ninguna conexión viaje lejos. Cada
    duplicado clona la celda original del snapshot con id físico nuevo (misma tipificación de
    negocio) y recibe un nombre numerado ("X 2", "X 3")."""
    terminals = {"typification", "flowchart_end", "assignation"}
    nodes = [dict(n) for n in plan.get("nodes", [])]
    edges = [dict(e) for e in plan.get("edges", [])]
    by_id = {n["id"]: n for n in nodes}
    labels_in_use = {(n.get("params") or {}).get("label") for n in nodes}

    def numbered_label(base):
        base = (base or "Componente").strip()
        n = 1
        candidate = base
        while candidate in labels_in_use:
            n += 1
            suffix = f" {n}"
            candidate = base[:30 - len(suffix)] + suffix
        labels_in_use.add(candidate)
        return candidate

    def clone(nid, suffix):
        new_id = f"{nid}_{suffix}"
        new_node = json.loads(json.dumps(by_id[nid], ensure_ascii=False))
        new_node["id"] = new_id
        new_label = numbered_label((new_node.get("params") or {}).get("label"))
        new_node.setdefault("params", {})["label"] = new_label
        nodes.append(new_node)
        by_id[new_id] = new_node
        original = snapshot_nodes.get(nid)
        if original:
            cell = copy.deepcopy(original)
            cell["id"] = components.uid()
            cell["cellId"] = components.cid()
            cell.setdefault("attrs", {}).setdefault("label", {})["text"] = new_label
            cell["attrs"]["alternativeLabel"] = {"text": new_label}
            snapshot_nodes[new_id] = cell
        return new_id

    from collections import defaultdict
    incoming = defaultdict(list)
    outgoing = defaultdict(list)
    for e in edges:
        incoming[e["to"]].append(e)
        outgoing[e["from"]].append(e)

    # 1) etapas compartidas cuya continuación es terminal → duplicar la etapa por rama extra
    for nid in [n["id"] for n in nodes if n.get("type") == "stage"]:
        ins = incoming[nid]
        outs = outgoing[nid]
        if len(ins) <= 1 or not outs:
            continue
        if not all(by_id.get(e["to"], {}).get("type") in terminals for e in outs):
            continue
        for i, e in enumerate(ins[1:], start=2):
            new_id = clone(nid, f"dup{i}")
            e["to"] = new_id
            for oe in outs:
                extra = {"from": new_id, "port": oe.get("port", "out"), "to": oe["to"]}
                if oe.get("port_index"):
                    extra["port_index"] = oe["port_index"]
                edges.append(extra)

    # 2) terminales compartidas → UNA copia por COMPONENTE de origen (varias salidas del mismo
    #    evaluate/condicional hacia la misma terminal comparten una sola copia)
    incoming = defaultdict(list)
    for e in edges:
        incoming[e["to"]].append(e)
    for nid in [n["id"] for n in nodes if n.get("type") in terminals]:
        target_edges = incoming[nid]
        if len(target_edges) <= 1:
            continue
        copy_of_source = {target_edges[0]["from"]: nid}
        i = 1
        for e in target_edges[1:]:
            src = e["from"]
            if src not in copy_of_source:
                i += 1
                copy_of_source[src] = clone(nid, f"dup{i}")
            e["to"] = copy_of_source[src]

    return {**plan, "nodes": nodes, "edges": edges}


def assemble(plan, snapshot, reorganize=False):
    snapshot_nodes = snapshot.get("nodes", {})
    edge_ports = snapshot.get("edge_ports", {})
    if reorganize:
        plan = _expand_shared_for_reorganize(plan, snapshot_nodes)
        plan, conversions = _auto_jump_far_edges(plan)
        for line in conversions:
            print(f"  auto-jump: {line}")
    nodes_by_key = {}
    new_keys = []
    unmapped = []

    for idx, node in enumerate(plan.get("nodes", []), start=1):
        if node.get("type") == "unknown":
            original = snapshot_nodes.get(node["id"])
            if not original:
                unmapped.append(node["id"])
                continue
            nodes_by_key[node["id"]] = copy.deepcopy(original)
            unmapped.append(node["id"])
            continue
        cell = _clone_or_create(node, snapshot_nodes, idx)
        nodes_by_key[node["id"]] = cell
        if not snapshot_nodes.get(node["id"]):
            new_keys.append(node["id"])

    _resolve_jump_targets(plan, nodes_by_key)

    resolved_edges = []
    for edge in plan.get("edges", []):
        if edge.get("from") not in nodes_by_key or edge.get("to") not in nodes_by_key:
            print(f"  AVISO: edge con nodo inexistente descartado: {edge.get('from')} -> {edge.get('to')}")
            continue
        source = nodes_by_key[edge["from"]]
        if source.get("type") == "app.HttpV2" and edge.get("port") in ("success", "failure"):
            if _ensure_http_branch_ports(source):
                print(f"  puertos Éxito/Error agregados al HTTP legacy: {_label(source)}")
        try:
            source_port_id = _source_port_id(source, edge, edge_ports)
        except Exception:
            source_port_id = None
        if not source_port_id:
            print(f"  AVISO: no se pudo resolver el puerto '{edge.get('port')}' de {_label(source)}; edge {edge.get('from')} -> {edge.get('to')} DESCARTADO")
            continue
        resolved = dict(edge)
        resolved["source_port_id"] = source_port_id
        resolved_edges.append(resolved)

    if reorganize:
        note_keys = {n["id"] for n in plan.get("nodes", []) if n.get("type") == "note"}
        layout({k: v for k, v in nodes_by_key.items() if k not in note_keys}, resolved_edges, plan=plan)
        _place_anchored_notes(plan, nodes_by_key, note_keys)
    else:
        _place_new_nodes(nodes_by_key, plan, new_keys)
        if new_keys:
            # PASE FINAL de espacio de salva: recalcula lo mínimo para que TODOS los componentes
            # (existentes y nuevos) respeten su zona de seguridad, contando labels y salidas
            spread_cells(list(nodes_by_key.values()))

    cells = []
    emitted = set()
    for node in plan.get("nodes", []):
        key = node["id"]
        if key not in nodes_by_key or key in emitted:
            continue
        cells.append(nodes_by_key[key])
        emitted.add(key)

    for key, cell in nodes_by_key.items():
        if key not in emitted:
            cells.append(cell)

    for edge in resolved_edges:
        if edge["from"] not in nodes_by_key or edge["to"] not in nodes_by_key:
            continue
        if nodes_by_key[edge["to"]].get("type") == "app.JumpStart":
            continue
        cells.append(make_link(nodes_by_key[edge["from"]], nodes_by_key[edge["to"]], edge["source_port_id"]))

    payload = {"cells": cells}
    if plan.get("env"):
        payload = apply_env(payload, plan["env"])
    return payload, unmapped


def main():
    parser = argparse.ArgumentParser(description="Reconstruye un real.json desde un plan analizado, preservando posiciones por defecto.")
    parser.add_argument("plan_json")
    parser.add_argument("snapshot_json")
    parser.add_argument("out_json")
    parser.add_argument("--reorganize", action="store_true", help="Recalcula layout para componentes mapeados y preserva componentes desconocidos.")
    args = parser.parse_args()
    plan = json.loads(Path(args.plan_json).read_text(encoding="utf-8"))
    snapshot = json.loads(Path(args.snapshot_json).read_text(encoding="utf-8"))
    payload, unmapped = assemble(plan, snapshot, reorganize=args.reorganize)
    Path(args.out_json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK -> {args.out_json} ({len(payload['cells'])} cells)")
    if unmapped:
        print("Componentes no mapeados preservados sin tocar:")
        for item in sorted(set(unmapped)):
            print(f"  - {item}")


if __name__ == "__main__":
    main()

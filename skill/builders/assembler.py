import json
import sys
from collections import defaultdict, deque
from pathlib import Path

if __package__ in (None, ""):
    sys.path.append(str(Path(__file__).resolve().parents[1]))
    from builders import components
    from builders.envs import apply_env
    # layout: árbol ordenado en dos niveles (componentes + subflujos). Ver builders/layout.py.
    from builders.layout import layout, nudge_note_free
    from builders.links import make_link
    from builders.templates import cid, first_source_port, source_port_by_category, source_port_by_group
else:
    from . import components
    from .envs import apply_env
    # layout: árbol ordenado en dos niveles (componentes + subflujos). Ver builders/layout.py.
    from .layout import layout, nudge_note_free
    from .links import make_link
    from .templates import cid, first_source_port, source_port_by_category, source_port_by_group


FACTORIES = {
    "bot": lambda p, z: components.bot(p.get("label", "Bot"), z),
    "message_text": lambda p, z: components.message_text(p["label"], p["text"], p.get("image_url"), z),
    "message_buttons": lambda p, z: components.message_buttons(p["label"], p["text"], p["buttons"], p.get("image_url"), z),
    "message_dynamic_buttons": lambda p, z: components.message_dynamic_buttons(p["label"], p["text"], p["field"], z),
    "message_carousel": lambda p, z: components.message_carousel(p["label"], p["header"], p["cards"], z),
    "save_field": lambda p, z: components.save_field(p["label"], p["field"], p.get("value"), p.get("description"), p.get("field_id"), z),
    "formatter_text": lambda p, z: components.formatter_text(p["label"], p["output_field"], p["prompt"], p.get("values"), p.get("output_description"), p.get("output_id"), z),
    "formatter_image": lambda p, z: components.formatter_image(p["label"], p["image_field"], p["output_field"], p["prompt"], p.get("output_description"), p.get("output_id"), z),
    "http_v2": lambda p, z: components.http_v2(p["label"], p["method"], p["url"], p.get("headers", []), p.get("body", ""), p.get("fields_to_save", []), z),
    "evaluate_message_body": lambda p, z: components.evaluate_message_body(p["label"], p["branches"], p.get("save_to"), p.get("no_answer_minutes", 30), p.get("no_answer_period", "minutos"), z),
    "evaluate_buttons": lambda p, z: components.evaluate_buttons(p["label"], p["values"], p.get("no_answer_minutes", 30), p.get("no_answer_period", "minutos"), z),
    "evaluate_multimedia": lambda p, z: components.evaluate_multimedia(p["label"], p["media_field"], p.get("encoding", "base64"), p.get("no_answer_minutes", 30), p.get("no_answer_period", "minutos"), z),
    "evaluate_permissions": lambda p, z: components.evaluate_permissions(p["label"], p.get("no_answer_minutes", 30), p.get("no_answer_period", "minutos"), z),
    "conditional": lambda p, z: components.conditional(p["label"], p["field"], p["branches"], z),
    "typification": lambda p, z: components.typification(p["label"], p["description"], p.get("name"), p.get("group", "Fin autogestión"), p.get("id"), z),
    "flowchart_end": lambda p, z: components.flowchart_end(p["label"], z),
    "smarton_generic": lambda p, z: components.smarton_generic(p["label"], p["prompt"], p["intents"], p.get("description"), p.get("fields"), p.get("interactive"), p.get("no_answer_minutes", 30), p.get("no_answer_period", "minutos"), z),
    "smarton_save_fields": lambda p, z: components.smarton_save_fields(p["label"], p["fields"], p.get("structure"), p.get("tone"), p.get("validate_previous", True), p.get("retries", 3), p.get("no_answer_minutes", 20), p.get("no_answer_period", "minutos"), z),
    "stage": lambda p, z: components.stage(p["label"], p.get("keyword", "awareness"), z),
    "calls": lambda p, z: components.calls(p["label"], z),
    "call_permission": lambda p, z: components.call_permission(p["label"], z),
    "tag": lambda p, z: components.tag(p["label"], p.get("name", "Demo"), z),
    "client_recognition": lambda p, z: components.client_recognition(p["label"], z),
    "hubspot_create_contact": lambda p, z: components.hubspot_create_contact(p["label"], z),
    "hubspot_client_recognition": lambda p, z: components.hubspot_client_recognition(p["label"], z),
    "location": lambda p, z: components.location(p["label"], p.get("establishments", []), z),
    "jump": lambda p, z: components.jump(p["label"], p["target"], p.get("is_jump_end", True), p.get("jump_repetitions"), z),
    "jump_start": lambda p, z: components.jump_start(p["label"], z),
    "assignation": lambda p, z: components.assignation(p["label"], p["group"], p.get("message"), p.get("agent_email_field"), p.get("group_id"), z),
    "wait": lambda p, z: components.wait(p["label"], p["time"], p.get("unit", "minutos"), z),
    "note": lambda p, z: components.note(p["text"], p.get("anchor"), p.get("label", "Nota"), z),
    # --- outbound ---
    "init": lambda p, z: components.init_outbound(p.get("label", "Inicio"), z),
    "webhook": lambda p, z: components.webhook(p["label"], z),
    "message_template": lambda p, z: components.message_template(p["label"], z),
    "dynamic_list": lambda p, z: components.dynamic_list(p["label"], z),
    "trigger": lambda p, z: components.trigger(p["label"], z),
}

JUMP_ALLOWED_DIRECT_TARGETS = {
    "bot",
    "smarton_generic",
    "smarton_save_fields",
    "message_text",
    "message_buttons",
    "message_dynamic_buttons",
    "message_carousel",
    "calls",
    "assignation",
    "experiment",
}

# Tipos que NO se auto-convierten a Jump aunque el edge sea lejano: las terminales compartidas se
# duplican (no cruzan líneas) y jump/note no son destinos válidos de un salto.
AUTO_JUMP_SKIP_TARGETS = {"typification", "flowchart_end", "assignation", "jump", "note"}


def build(plan, verbose=True):
    plan = _expand_shared_terminal_nodes(plan)
    plan, conversions = _auto_jump_far_edges(plan)
    if verbose:
        for line in conversions:
            print(f"  auto-jump: {line}")
    nodes_by_key = {}
    for idx, node in enumerate(plan["nodes"], start=1):
        factory = FACTORIES[node["type"]]
        nodes_by_key[node["id"]] = factory(node.get("params", {}), idx)

    _ensure_unique_component_labels(nodes_by_key)

    _resolve_jumps(plan, nodes_by_key)

    resolved_edges = []
    for edge in plan["edges"]:
        source = nodes_by_key[edge["from"]]
        source_port_id = resolve_source_port(source, edge.get("port", "out"), edge.get("port_index"))
        resolved = dict(edge)
        resolved["source_port_id"] = source_port_id
        resolved_edges.append(resolved)

    # Las notas no se conectan: se excluyen del layout y se posicionan junto a su ancla al final.
    note_keys = [n["id"] for n in plan["nodes"] if n.get("type") == "note"]
    layout_nodes = {k: v for k, v in nodes_by_key.items() if k not in note_keys}
    layout(layout_nodes, resolved_edges, plan=plan)
    _place_notes(nodes_by_key, note_keys, layout_nodes)

    cells = []
    emitted = set()
    for node in plan["nodes"]:
        key = node["id"]
        if key not in emitted:
            cells.append(nodes_by_key[key])
            emitted.add(key)
    for edge in resolved_edges:
        if nodes_by_key[edge["to"]].get("type") == "app.JumpStart":
            continue
        cells.append(make_link(nodes_by_key[edge["from"]], nodes_by_key[edge["to"]], edge["source_port_id"]))
    payload = {"cells": cells}
    if plan.get("env"):
        payload = apply_env(payload, plan["env"])
    return payload


def _auto_jump_far_edges(plan, retarget=True):
    """Convierte automáticamente en `Jump` los edges que dibujarían líneas feas en el canvas:
    hacia atrás (a un ancestro), hacia arriba (≥2 niveles menos profundo), entre islas de salto
    distintas, o fusiones muy lejanas entre ramas. La IA solo declara la lógica; Python decide
    cuándo un retorno necesita salto. Devuelve (plan, [descripciones]).

    `retarget=False` (modo reorganización de flujos existentes): si el destino no admite salto,
    NO se reenvía al mensaje anterior (eso re-enviaría el mensaje y cambiaría el comportamiento);
    la línea se mantiene y el layout la resuelve bajando el subárbol."""
    nodes = list(plan["nodes"])
    edges = [dict(e) for e in plan["edges"]]
    by_id = {n["id"]: n for n in nodes}
    out_edges = defaultdict(list)
    for e in edges:
        out_edges[e["from"]].append(e)

    parent, depth, root_of = {}, {}, {}
    visited = set()

    def expand(queue):
        q = deque(queue)
        while q:
            u = q.popleft()
            for e in out_edges[u]:
                v = e["to"]
                if v not in by_id or by_id[v].get("type") == "jump_start" or v in visited:
                    continue
                visited.add(v)
                e["_tree"] = True
                parent[v] = u
                depth[v] = depth[u] + 1
                root_of[v] = root_of[u]
                q.append(v)

    starts = [n["id"] for n in nodes if n["type"] in ("bot", "init")]
    islands = [n["id"] for n in nodes if n["type"] == "jump_start"]
    # Fase 0: cada JumpStart reclama a sus hijos DIRECTOS (la entrada de cada isla es intocable).
    island_entries = []
    for js in islands:
        visited.add(js)
        depth[js] = 0
        root_of[js] = js
    for js in islands:
        for e in out_edges[js]:
            v = e["to"]
            if v in by_id and v not in visited and by_id[v].get("type") != "jump_start":
                visited.add(v)
                e["_tree"] = True
                parent[v] = js
                depth[v] = 1
                root_of[v] = js
                island_entries.append(v)
    # Fase 1: el flujo principal (bot/init) reclama todo lo suyo.
    for s in starts:
        visited.add(s)
        depth[s] = 0
        root_of[s] = s
    expand(starts)
    # Fase 2: cada isla se expande desde su entrada.
    expand(island_entries)
    # Fase 3: componentes no alcanzados (ciclos sin entrada).
    leftovers = [n["id"] for n in nodes if n["id"] not in visited]
    for k in leftovers:
        visited.add(k)
        depth[k] = 0
        root_of[k] = k
    expand(leftovers)

    def ancestors(k):
        seen = []
        cur = k
        while cur in parent:
            cur = parent[cur]
            seen.append(cur)
        return seen

    def path_distance(a, b):
        anc_a = [a] + ancestors(a)
        anc_b = [b] + ancestors(b)
        set_b = {k: i for i, k in enumerate(anc_b)}
        for i, k in enumerate(anc_a):
            if k in set_b:
                return i + set_b[k]
        return 99

    labels_in_use = {n.get("params", {}).get("label") for n in nodes}
    conversions = []
    counter = 0
    jump_by_pair = {}

    def jumpable(node_id):
        t = by_id[node_id]["type"]
        return t == "jump_start" or t in JUMP_ALLOWED_DIRECT_TARGETS

    def retarget_to_ancestor(to):
        """Si el destino no admite salto (ej. un evaluate), volver al Mensaje/Smarton ANTERIOR más
        cercano: reenviar el salto a un ancestro saltable (máx 3 niveles arriba)."""
        cur = to
        for _ in range(3):
            cur = parent.get(cur)
            if cur is None:
                return None
            if jumpable(cur):
                return cur
        return None

    for e in edges:
        if e.pop("_tree", False):
            continue
        frm, to = e["from"], e["to"]
        if frm not in by_id or to not in by_id:
            continue
        to_node = by_id[to]
        to_type = to_node["type"]
        if to_type in AUTO_JUMP_SKIP_TARGETS or by_id[frm]["type"] in {"jump", "jump_start"}:
            continue
        if by_id[frm]["type"] == "http_v2" and e.get("port") == "failure":
            continue  # la rama de error del HTTP debe ir PRIMERO a un mensaje empático, nunca a un salto
        cross_island = root_of.get(frm) != root_of.get(to)
        back_edge = to in ancestors(frm)
        upward = depth.get(to, 0) < depth.get(frm, 0) - 1
        far_merge = path_distance(frm, to) >= 6
        if not (cross_island or back_edge or upward or far_merge):
            continue
        if not jumpable(to):
            if not retarget:
                continue  # reorganización: no cambiar semántica; el layout baja el subárbol
            alt = retarget_to_ancestor(to)
            if alt is None:
                conversions.append(f"AVISO: edge lejano {frm} -> {to} se deja como línea (tipo {to_type} no admite salto y no hay Mensaje/Smarton anterior cercano)")
                continue
            conversions.append(f"nota: {to} ({to_type}) no admite salto; el retorno va al anterior {alt} ({by_id[alt]['type']})")
            to = alt
            to_node = by_id[to]
        # un solo salto por (isla de origen, destino): varias ramas comparten el mismo componente
        pair = (root_of.get(frm), to)
        if pair in jump_by_pair:
            e["to"] = jump_by_pair[pair]
            continue
        target_label = to_node.get("params", {}).get("label")
        if not target_label:
            conversions.append(f"AVISO: edge lejano {frm} -> {to} se deja como línea (sin label)")
            continue
        counter += 1
        label = f"Ir a {target_label}"[:30]
        n = 1
        while label in labels_in_use:
            n += 1
            suffix = f" {n}"
            label = (f"Ir a {target_label}")[:30 - len(suffix)] + suffix
        labels_in_use.add(label)
        jump_id = f"salto_auto_{counter}"
        while jump_id in by_id:
            counter += 1
            jump_id = f"salto_auto_{counter}"
        jump_node = {"id": jump_id, "type": "jump", "params": {"label": label, "target": target_label, "target_id": to}}
        nodes.append(jump_node)
        by_id[jump_id] = jump_node
        jump_by_pair[pair] = jump_id
        motive = "cruza islas" if cross_island else "vuelve atrás" if (back_edge or upward) else "fusión lejana"
        conversions.append(f"{frm} -> {to} ({motive}) reemplazado por Jump '{label}'")
        e["to"] = jump_id
    return {**plan, "nodes": nodes, "edges": edges}, conversions


def _expand_shared_terminal_nodes(plan):
    nodes = [dict(n) for n in plan["nodes"]]
    edges = [dict(e) for e in plan["edges"]]
    by_id = {n["id"]: n for n in nodes}
    incoming = {}
    for edge in edges:
        incoming.setdefault(edge["to"], []).append(edge)
    for target_id, target_edges in list(incoming.items()):
        target = by_id.get(target_id)
        if not target or target.get("type") not in {"typification", "flowchart_end", "assignation"}:
            continue
        if len(target_edges) <= 1:
            continue
        # Las copias de una tipificación son LA MISMA tipificación de negocio: comparten id y name
        # (solo el label visible se numera).
        if target.get("type") == "typification":
            params = target.setdefault("params", {})
            if not params.get("id"):
                params["id"] = cid()
            if not params.get("name"):
                params["name"] = params.get("label", target_id)
        # UNA copia por COMPONENTE de origen: si varias salidas del MISMO evaluate/condicional apuntan
        # a la misma terminal, comparten una sola copia (están al mismo nivel y convergen bien).
        copy_of_source = {target_edges[0]["from"]: target_id}
        idx = 1
        for edge in target_edges[1:]:
            src = edge["from"]
            if src not in copy_of_source:
                idx += 1
                new_id = f"{target_id}_{idx}"
                new_node = json.loads(json.dumps(target, ensure_ascii=False))
                new_node["id"] = new_id
                label = new_node.setdefault("params", {}).get("label", target_id)
                new_node["params"]["label"] = _dedupe_label(label, idx)
                nodes.append(new_node)
                copy_of_source[src] = new_id
            edge["to"] = copy_of_source[src]
    return {**plan, "nodes": nodes, "edges": edges}


def _dedupe_label(label, idx):
    suffix = f" {idx}"
    return (label[:30 - len(suffix)] + suffix) if len(label + suffix) > 30 else label + suffix


def _ensure_unique_component_labels(nodes_by_key):
    seen = {}
    for key, cell in nodes_by_key.items():
        attrs = cell.setdefault("attrs", {})
        label_obj = attrs.setdefault("label", {})
        base = label_obj.get("text") or key
        base = base[:30]
        count = seen.get(base, 0) + 1
        seen[base] = count
        if count == 1:
            name = base
        else:
            suffix = f" {count}"
            name = base[:30 - len(suffix)] + suffix
        # Nombre visible = label del plan, único (numerado). Se aplica a label y alternativeLabel.
        label_obj["text"] = name
        attrs.setdefault("alternativeLabel", {})["text"] = name


def _resolve_jumps(plan, nodes_by_key):
    logical_by_label = {node.get("params", {}).get("label"): node for node in plan["nodes"]}
    label_to_key = {node.get("params", {}).get("label"): node["id"] for node in plan["nodes"]}
    by_node_id = {node["id"]: node for node in plan["nodes"]}
    jumpstart_label_to_key = {node.get("params", {}).get("label"): node["id"] for node in plan["nodes"] if node.get("type") == "jump_start"}
    for node in plan["nodes"]:
        if node["type"] != "jump":
            continue
        jump_cell = nodes_by_key[node["id"]]
        target_label = node["params"]["target"]
        target_key = node["params"].get("target_id") or jumpstart_label_to_key.get(target_label)
        if not target_key:
            # por label del destino, o (red de seguridad) por ID de nodo del plan
            target_node = logical_by_label.get(target_label) or by_node_id.get(target_label)
            if target_node and target_node.get("type") in JUMP_ALLOWED_DIRECT_TARGETS | {"jump_start"}:
                target_key = target_node["id"]
        if not target_key or target_key not in nodes_by_key:
            print(f"  AVISO: salto '{node['params'].get('label', node['id'])}' sin destino resoluble (target='{target_label}'); quedará sin configurar")
            continue
        target = nodes_by_key[target_key]
        visible_label = ((target.get("attrs") or {}).get("alternativeLabel") or {}).get("text") or target_label
        jump_cell["attrs"].setdefault("jump", {}).setdefault("data", {})["initComponentGroup"] = {"id": target["id"], "type": target["type"], "label": visible_label, "color": "rgb(6, 24, 190)"}


def _place_notes(nodes_by_key, note_keys, layout_nodes):
    if not note_keys:
        return
    positioned = [c for c in layout_nodes.values() if "position" in c]
    fallback_x = min((c["position"]["x"] for c in positioned), default=0) - 320
    fallback_y = min((c["position"]["y"] for c in positioned), default=0)
    for key in note_keys:
        note = nodes_by_key[key]
        anchor_id = note.pop("_note_anchor", None)
        anchor = nodes_by_key.get(anchor_id) if anchor_id else None
        if anchor and "position" in anchor:
            ax = anchor["position"]["x"]
            ay = anchor["position"]["y"]
            aw = anchor.get("size", {}).get("width", 72)
            note["position"] = {"x": ax + aw + 80, "y": ay - 44}
        else:
            note["position"] = {"x": fallback_x, "y": fallback_y}
            fallback_y += 200
        nudge_note_free(note, list(layout_nodes.values()) + [nodes_by_key[k] for k in note_keys if k != key])


def resolve_source_port(source, port, index=None):
    if port == "out":
        if index is not None:
            try:
                return source_port_by_group(source, "out", index)
            except (IndexError, StopIteration):
                pass
        return first_source_port(source)
    if port in ("default", "neutral"):
        return source_port_by_group_safe(source, port, index or 0)
    if port == "success":
        return source_port_by_category(source, "success", index or 0)
    if port == "failure":
        return source_port_by_category(source, "failure", index or 0)
    if port == "other":
        return source_port_by_category(source, "other", index or 0)
    if port == "no_answer":
        return source_port_by_category(source, "no_answer", index or 0)
    if port == "message_body":
        return source_port_by_category(source, "message_body", index or 0)
    if port == "button":
        return source_port_by_category(source, "button", index or 0)
    if port == "multimedia":
        return source_port_by_category(source, "multimedia", index or 0)
    raise ValueError(f"Unknown port alias: {port}")


def source_port_by_group_safe(source, group, index=0):
    return source_port_by_group(source, group, index)


def main():
    if len(sys.argv) != 3:
        print("Uso: python3 builders/assembler.py flow_plan.json real.json")
        raise SystemExit(1)
    plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    real = build(plan)
    Path(sys.argv[2]).write_text(json.dumps(real, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK -> {sys.argv[2]} ({len(real['cells'])} cells)")


if __name__ == "__main__":
    main()

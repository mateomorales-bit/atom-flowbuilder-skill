"""Layout V3 — tidy tree en DOS niveles.

Nivel 1 (interno): cada flujo/subflujo se maqueta como árbol ordenado con contornos (igual que V2).
Nivel 2 (meta): los flujos son cajas (bounding box) y se maquetan TAMBIÉN como árbol ordenado, donde
un subflujo cuelga debajo del flujo que lo llama por Salto; los subflujos hermanos se reparten
horizontalmente. Así los subflujos ya no se apilan en una columna, sino en un árbol de cajas.

Firma compatible: layout(nodes_by_key, edges, plan=None). Las notas se posicionan fuera de aquí.
No reemplaza a V2: es un archivo aparte que el assembler puede activar.
"""
from collections import defaultdict, deque

from .templates import port_by_id


ROOT_X = -5744
ROOT_Y = -168
# --- separación interna (dentro de un flujo) ---
SUBTREE_HGAP = 200
ROW_VGAP = 210
BRANCH_CLEAR = 300
# --- separación meta (entre cajas de flujos) ---
META_HGAP = 320         # gap horizontal entre bounding boxes de subflujos hermanos
META_VGAP = 420         # gap vertical entre un flujo y sus subflujos hijos
PILL_HALF = 95          # media anchura de una píldora de salida (Éxito / Error / "es igual que ...")


def port_span(cell):
    """Extensión horizontal REAL del componente: su cuerpo MÁS sus salidas (las píldoras sobresalen
    del icono de 72px; ignorarlas hacía que dos HTTP vecinos cruzaran sus filas de Éxito/Error)."""
    size = cell.get("size") or {}
    lo, hi = 0.0, float(size.get("width", 72))
    for port in (cell.get("ports") or {}).get("items") or []:
        if port.get("group") == "in":
            continue
        args = port.get("args") or {}
        if "x" not in args:
            continue
        lo = min(lo, args["x"] - PILL_HALF)
        hi = max(hi, args["x"] + PILL_HALF)
    return lo, hi


def ports_bottom(cell):
    """Y máxima ocupada por las salidas (relativa al origen del componente)."""
    bottom = 0.0
    for port in (cell.get("ports") or {}).get("items") or []:
        if port.get("group") == "in":
            continue
        args = port.get("args") or {}
        if "y" in args:
            bottom = max(bottom, args["y"] + 30)
    return bottom


def layout(nodes_by_key, edges, plan=None):
    out_edges = defaultdict(list)
    meta_jump_edges = []      # (nodo_origen, jumpstart_destino)
    indeg = defaultdict(int)
    keys = list(nodes_by_key)
    for e in edges:
        if nodes_by_key[e["to"]].get("type") == "app.JumpStart":
            meta_jump_edges.append((e["from"], e["to"]))
            continue
        out_edges[e["from"]].append(e)
        indeg[e["to"]] += 1

    jumpstarts = [k for k in keys if nodes_by_key[k].get("type") == "app.JumpStart"]
    main_roots = [k for k in keys if indeg[k] == 0 and nodes_by_key[k].get("type") != "app.JumpStart"]

    def wof(k):
        lo, hi = port_span(nodes_by_key[k])
        return hi - lo

    def span_mid(k):
        lo, hi = port_span(nodes_by_key[k])
        return (lo + hi) / 2

    def hof(k):
        return nodes_by_key[k].get("size", {}).get("height", 72)

    def is_branched(k):
        outs = [p for p in nodes_by_key[k].get("ports", {}).get("items", []) if p.get("group") in ("out", "default")]
        return len(outs) >= 2

    def port_x(cell, pid):
        if not pid:
            return cell.get("size", {}).get("width", 72) / 2
        try:
            p = port_by_id(cell, pid)
        except StopIteration:
            return cell.get("size", {}).get("width", 72) / 2
        return (p.get("args") or {}).get("x", cell.get("size", {}).get("width", 72) / 2)

    # ---- árbol de expansión por flujo ----
    tree_children = defaultdict(list)
    visited = set()

    def bfs(root):
        visited.add(root)
        q = deque([root])
        while q:
            u = q.popleft()
            kids = sorted(out_edges[u], key=lambda e: port_x(nodes_by_key[u], e.get("source_port_id")))
            for e in kids:
                v = e["to"]
                if v in visited:
                    continue
                visited.add(v)
                tree_children[u].append(v)
                q.append(v)

    for r in main_roots:
        bfs(r)
    for js in jumpstarts:
        if js not in visited:
            bfs(js)
    for k in keys:
        if k not in visited:
            bfs(k)

    # ---- empaque por contornos genérico (nivel interno o meta) ----
    def contour_pack(root, children_of, width_of, hgap, cx):
        def shift(node, dx):
            st = [node]
            while st:
                n = st.pop()
                cx[n] += dx
                for c in children_of[n]:
                    st.append(c)

        def place(node, depth):
            kids = children_of[node]
            nw = width_of(node)
            if not kids:
                cx[node] = 0.0
                return {depth: (-nw / 2, nw / 2)}
            block = {}
            for i, k in enumerate(kids):
                cc = place(k, depth + 1)
                if i > 0:
                    dx = 0.0
                    for d, (lo, hi) in cc.items():
                        if d in block:
                            dx = max(dx, block[d][1] + hgap - lo)
                    if dx:
                        shift(k, dx)
                        cc = {d: (lo + dx, hi + dx) for d, (lo, hi) in cc.items()}
                for d, (lo, hi) in cc.items():
                    block[d] = (min(block[d][0], lo), max(block[d][1], hi)) if d in block else (lo, hi)
            c = (cx[kids[0]] + cx[kids[-1]]) / 2
            cx[node] = c
            pc = (c - nw / 2, c + nw / 2)
            cont = dict(block)
            cont[depth] = (min(cont.get(depth, pc)[0], pc[0]), max(cont.get(depth, pc)[1], pc[1]))
            return cont

        place(root, 0)

    def collect(root, children_of):
        acc = []
        q = deque([root])
        while q:
            u = q.popleft()
            acc.append(u)
            for c in children_of[u]:
                q.append(c)
        return acc

    # ---- Nivel 1: layout interno relativo (origen 0) por flujo ----
    flow_roots = list(main_roots) + list(jumpstarts)
    flow_nodes = {r: collect(r, tree_children) for r in flow_roots}
    flow_of = {}
    for r in flow_roots:
        for k in flow_nodes[r]:
            flow_of[k] = r

    rx = {}
    iy = {}          # y interno (base 0) por nodo
    flow_bbox = {}   # root -> (minx, miny, maxx, maxy)
    for r in flow_roots:
        contour_pack(r, tree_children, wof, SUBTREE_HGAP, rx)
        # y interno por altura real
        ymap = {r: 0.0}
        q = deque([r])
        while q:
            u = q.popleft()
            drop = max(hof(u) + ROW_VGAP, BRANCH_CLEAR if is_branched(u) else 0)
            for c in tree_children[u]:
                ymap[c] = ymap[u] + drop
                q.append(c)
        iy.update(ymap)
        nl = flow_nodes[r]
        minx = min(rx[k] - wof(k) / 2 for k in nl)
        maxx = max(rx[k] + wof(k) / 2 for k in nl)
        miny = min(iy[k] for k in nl)
        maxy = max(iy[k] + hof(k) for k in nl)
        flow_bbox[r] = (minx, miny, maxx, maxy)

    # ---- Nivel 2: meta-árbol de flujos ----
    # La relación "flujo -> subflujo" se deriva del TARGET de cada Jump (initComponentGroup), NO de que
    # exista un edge jump->jumpstart en el plan. Así funciona aunque el plan solo defina el target del salto.
    meta_adj = defaultdict(list)
    seen_pair = set()

    def _add_meta(cf, js):
        if cf is None or js is None or js == cf or (cf, js) in seen_pair:
            return
        seen_pair.add((cf, js))
        meta_adj[cf].append(js)

    # índices para resolver el destino del salto (por id de celda o por label del JumpStart)
    cellid_to_key = {}
    label_to_js = {}
    for k in keys:
        c = nodes_by_key[k]
        if c.get("id"):
            cellid_to_key[c["id"]] = k
        if c.get("type") == "app.JumpStart":
            lbl = (c.get("attrs", {}).get("label") or {}).get("text")
            if lbl:
                label_to_js.setdefault(lbl, k)

    # (a) por target de cada Jump, ordenados por su x -> subflujos de izquierda a derecha como sus ramas
    jump_keys = sorted((k for k in keys if nodes_by_key[k].get("type") == "app.Jump"), key=lambda k: rx.get(k, 0))
    for k in jump_keys:
        icg = (((nodes_by_key[k].get("attrs") or {}).get("jump") or {}).get("data") or {}).get("initComponentGroup") or {}
        tk = cellid_to_key.get(icg.get("id")) or label_to_js.get(icg.get("label"))
        if tk and nodes_by_key[tk].get("type") == "app.JumpStart":
            _add_meta(flow_of.get(k), tk)

    # (b) fallback: edges jump->jumpstart explícitos en el plan (si los hay y no se resolvieron por target)
    for frm, js in meta_jump_edges:
        _add_meta(flow_of.get(frm), js)

    meta_children = defaultdict(list)
    meta_seen = set()

    def meta_bfs(root):
        meta_seen.add(root)
        q = deque([root])
        while q:
            u = q.popleft()
            for v in meta_adj[u]:
                if v in meta_seen:
                    continue
                meta_seen.add(v)
                meta_children[u].append(v)
                q.append(v)

    for r in main_roots:
        meta_bfs(r)
    for js in jumpstarts:
        if js not in meta_seen:
            meta_bfs(js)

    child_set = {c for lst in meta_children.values() for c in lst}
    meta_roots = [r for r in flow_roots if r not in child_set]

    def fw(r):
        return flow_bbox[r][2] - flow_bbox[r][0]

    def fh(r):
        return flow_bbox[r][3] - flow_bbox[r][1]

    mrx = {}
    meta_topleft = {}
    running_y = ROOT_Y
    for mroot in meta_roots:
        contour_pack(mroot, meta_children, fw, META_HGAP, mrx)
        my = {mroot: running_y}
        q = deque([mroot])
        bottom = running_y
        while q:
            u = q.popleft()
            for c in meta_children[u]:
                my[c] = my[u] + fh(u) + META_VGAP
                q.append(c)
        metatree = collect(mroot, meta_children)
        min_left = min(mrx[r] - fw(r) / 2 for r in metatree)
        base = ROOT_X - min_left
        for r in metatree:
            meta_topleft[r] = (base + mrx[r] - fw(r) / 2, my[r])
            bottom = max(bottom, my[r] + fh(r))
        running_y = bottom + META_VGAP

    # ---- traducir posiciones internas a absolutas ----
    for r in flow_roots:
        if r not in meta_topleft:
            meta_topleft[r] = (ROOT_X, running_y)
            running_y += fh(r) + META_VGAP
        mx, my = meta_topleft[r]
        minx, miny, _, _ = flow_bbox[r]
        for k in flow_nodes[r]:
            nodes_by_key[k]["position"] = {"x": mx + (rx[k] - span_mid(k) - minx), "y": my + (iy[k] - miny)}

    _improve_call_blocks(nodes_by_key, edges, tree_children)
    _reposition_call_permission_chain(nodes_by_key, edges, tree_children)
    _lower_shared_jumps(nodes_by_key, edges, tree_children)
    _push_down_backward_edges(nodes_by_key, edges, tree_children)
    _resolve_overlaps(nodes_by_key, tree_children)


def nudge_note_free(note, cells, margin=30):
    """Mueve una nota (sin conexiones) a un hueco libre cerca de su posición inicial: prueba a la
    derecha, más a la derecha, a la izquierda y por debajo hasta no solapar ningún componente."""
    def rect(c):
        pos, size = c.get("position") or {}, c.get("size") or {}
        lo, hi = port_span(c)
        bottom = max(size.get("height", 160) + LABEL_H, ports_bottom(c))
        return (pos.get("x", 0) + lo, pos.get("y", 0), pos.get("x", 0) + hi, pos.get("y", 0) + bottom)

    def collides(x, y):
        w = note.get("size", {}).get("width", 200)
        h = note.get("size", {}).get("height", 160)
        for cell in cells:
            if cell is note or "position" not in cell:
                continue
            a1, b1, a2, b2 = rect(cell)
            if x - margin < a2 and a1 - margin < x + w and y - margin < b2 and b1 - margin < y + h:
                return True
        return False

    base = note.get("position") or {"x": 0, "y": 0}
    bx, by = base.get("x", 0), base.get("y", 0)
    candidates = [(0, 0)]
    for dy in (0, 220, 440, 660):
        for dx in (240, 480, 720, -480, -720, 0):
            candidates.append((dx, dy))
    for dx, dy in candidates:
        if not collides(bx + dx, by + dy):
            note["position"] = {"x": bx + dx, "y": by + dy}
            return
    # fallback garantizado: avanzar a la derecha hasta encontrar hueco
    x = bx + 960
    for _ in range(40):
        if not collides(x, by):
            note["position"] = {"x": x, "y": by}
            return
        x += 260


def _subtree_nodes(root, tree_children, nodes_by_key):
    acc = []
    stack = [root]
    seen = set()
    while stack:
        key = stack.pop()
        if key in seen or key not in nodes_by_key:
            continue
        seen.add(key)
        acc.append(key)
        stack.extend(tree_children.get(key, []))
    return acc


def _shift_keys(keys, nodes_by_key, dx, dy):
    for key in keys:
        pos = nodes_by_key[key].setdefault("position", {"x": 0, "y": 0})
        pos["x"] += dx
        pos["y"] += dy


def _push_down_backward_edges(nodes_by_key, edges, tree_children):
    """Si una conexión física queda apuntando HACIA ARRIBA (el destino termina por encima del fondo del
    origen), se BAJA el subárbol del destino hasta quedar debajo — 'bajar todo el flujo' en vez de dejar
    la línea devolviéndose. Los retornos largos ya se convirtieron en Jump antes del layout; aquí quedan
    los destinos no saltables y las fusiones cercanas. Si empujar crearía un ciclo (el origen cuelga del
    destino), la línea se queda como está (única forma de mantener la lógica)."""
    for _ in range(12):
        changed = False
        for edge in edges:
            src = nodes_by_key.get(edge.get("from"))
            tgt = nodes_by_key.get(edge.get("to"))
            if not src or not tgt or "position" not in src or "position" not in tgt:
                continue
            if tgt.get("type") in ("app.JumpStart", "app.Note"):
                continue  # a JumpStart no se dibuja link; las notas no se conectan
            required_top = src["position"]["y"] + src.get("size", {}).get("height", 72) + 60
            if tgt["position"]["y"] >= required_top - 1:
                continue
            subtree = _subtree_nodes(edge["to"], tree_children, nodes_by_key)
            if edge["from"] in subtree:
                continue  # ciclo real: el origen desciende del destino; la línea se mantiene
            _shift_keys(subtree, nodes_by_key, 0, required_top - tgt["position"]["y"])
            changed = True
        if not changed:
            return


LABEL_H = 44  # alto del nombre que ATOM pinta DEBAJO del componente; cuenta como parte de su área


def _resolve_overlaps(nodes_by_key, tree_children, margin=36):
    """Pase final anti-solapamientos: si dos componentes se intersectan (conocemos ancho/alto de cada
    uno, MÁS el nombre que se pinta debajo), el que esté más abajo se empuja (con su subárbol) hasta
    liberar el espacio. Iterativo con tope para no ciclar."""
    def rect(cell):
        pos = cell["position"]
        size = cell.get("size") or {}
        lo, hi = port_span(cell)
        bottom = max(size.get("height", 72) + LABEL_H, ports_bottom(cell))
        return (pos["x"] + lo, pos["y"], pos["x"] + hi, pos["y"] + bottom)

    keys = [k for k, c in nodes_by_key.items() if "position" in c]
    for _ in range(20):
        moved = False
        keys.sort(key=lambda k: (nodes_by_key[k]["position"]["y"], nodes_by_key[k]["position"]["x"]))
        for i in range(len(keys)):
            x1, y1, x2, y2 = rect(nodes_by_key[keys[i]])
            for j in range(i + 1, len(keys)):
                cell_j = nodes_by_key[keys[j]]
                a1, b1, a2, b2 = rect(cell_j)
                if b1 - margin >= y2:  # ordenados por y: nada más abajo puede chocar con i
                    break
                if x1 - margin < a2 and a1 - margin < x2 and y1 - margin < b2 and b1 - margin < y2:
                    dy = (y2 + margin) - b1
                    subtree = _subtree_nodes(keys[j], tree_children, nodes_by_key)
                    if keys[i] in subtree:
                        subtree = [keys[j]]  # el de arriba desciende del de abajo: mover solo la celda
                    _shift_keys(subtree, nodes_by_key, 0, dy)
                    moved = True
        if not moved:
            return


def _lower_shared_jumps(nodes_by_key, edges, tree_children):
    """Un Jump que recibe VARIAS conexiones (ej. Éxito del HTTP + el mensaje de su rama Error) se baja
    debajo de su padre más bajo, alineado a su columna, para que todas las líneas entren fluyendo hacia
    abajo y no se crucen (patrón manual validado: 'bajar el salto dos posiciones, debajo del mensaje')."""
    incoming = defaultdict(list)
    for edge in edges:
        incoming[edge["to"]].append(edge["from"])

    def shift_subtree(root, dx, dy):
        stack = [root]
        seen = set()
        while stack:
            key = stack.pop()
            if key in seen or key not in nodes_by_key:
                continue
            seen.add(key)
            pos = nodes_by_key[key].setdefault("position", {"x": 0, "y": 0})
            pos["x"] += dx
            pos["y"] += dy
            stack.extend(tree_children.get(key, []))

    for key, cell in nodes_by_key.items():
        if cell.get("type") != "app.Jump" or "position" not in cell:
            continue
        parents = [p for p in set(incoming.get(key, [])) if p in nodes_by_key and "position" in nodes_by_key[p]]
        if len(parents) < 2:
            continue
        lowest = max(parents, key=lambda p: nodes_by_key[p]["position"]["y"])
        lp = nodes_by_key[lowest]["position"]
        lh = nodes_by_key[lowest].get("size", {}).get("height", 72)
        lw = nodes_by_key[lowest].get("size", {}).get("width", 72)
        desired_y = lp["y"] + lh + ROW_VGAP
        desired_x = lp["x"] + lw / 2 - cell.get("size", {}).get("width", 72) / 2
        pos = cell["position"]
        if desired_y > pos["y"] or abs(desired_x - pos["x"]) > 40:
            shift_subtree(key, desired_x - pos["x"], max(0, desired_y - pos["y"]))


def _reposition_call_permission_chain(nodes_by_key, edges, tree_children):
    """Evita la superposición entre 'Realizar Llamada' (app.Calls) y 'Pedir autorización' (app.Message).

    Un call_permission (app.Conditional con puertos de permiso) abre dos ramas que el árbol genérico y
    `_improve_call_blocks` tienden a centrar sobre el mismo eje: 'Tiene permiso' -> Llamada y
    'No tiene permiso' -> mensaje -> Evaluar permiso. Aquí se separan en dos carriles: la Llamada a la
    izquierda y la cadena de autorización a la derecha, cada una como subárbol completo, para que no se
    encimen."""
    outgoing = defaultdict(list)
    for edge in edges:
        outgoing[edge["from"]].append(edge)

    def shift_subtree(root, dx, dy):
        stack = [root]
        seen = set()
        while stack:
            key = stack.pop()
            if key in seen or key not in nodes_by_key:
                continue
            seen.add(key)
            pos = nodes_by_key[key].setdefault("position", {"x": 0, "y": 0})
            pos["x"] += dx
            pos["y"] += dy
            stack.extend(tree_children.get(key, []))

    def perm_value(cell, port_id):
        if not port_id:
            return None
        try:
            port = port_by_id(cell, port_id)
        except StopIteration:
            return None
        return (((port.get("attrs") or {}).get("selectedOption") or {}).get("value"))

    for cp_key, cp in nodes_by_key.items():
        if cp.get("type") != "app.Conditional" or "position" not in cp:
            continue
        ports = cp.get("ports", {}).get("items", [])
        is_permission = any(
            (((p.get("attrs") or {}).get("selectedOption") or {}).get("selectedResult")) == "permission"
            for p in ports
        )
        if not is_permission:
            continue
        cp_x = cp["position"]["x"]
        cp_y = cp["position"]["y"]
        approve_key = notperm_key = None
        for edge in outgoing.get(cp_key, []):
            value = perm_value(cp, edge.get("source_port_id"))
            target_key = edge.get("to")
            if target_key not in nodes_by_key or "position" not in nodes_by_key[target_key]:
                continue
            ttype = nodes_by_key[target_key].get("type")
            if value == "CALL_PERMISSION_APPROVE" and ttype == "app.Calls":
                approve_key = target_key
            elif value == "CALL_PERMISSION_NOT_PERMISSION" and ttype == "app.Message":
                notperm_key = target_key
        row_y = cp_y + 360
        # 'Tiene permiso' -> Llamada: carril izquierdo, columna recta bajo el permiso.
        if approve_key:
            cur = nodes_by_key[approve_key]["position"]
            shift_subtree(approve_key, (cp_x - 300) - cur["x"], row_y - cur["y"])
        # 'No tiene permiso' -> Pedir autorización -> Evaluar permiso: carril derecho, separado del ancho
        # del mensaje (400px) para no encimarse con la Llamada.
        if notperm_key:
            cur = nodes_by_key[notperm_key]["position"]
            shift_subtree(notperm_key, (cp_x + 320) - cur["x"], row_y - cur["y"])


def _improve_call_blocks(nodes_by_key, edges, tree_children):
    incoming = defaultdict(list)
    outgoing = defaultdict(list)
    for edge in edges:
        outgoing[edge["from"]].append(edge)
        incoming[edge["to"]].append(edge)

    def shift_subtree(root, dx, dy):
        stack = [root]
        seen = set()
        while stack:
            key = stack.pop()
            if key in seen or key not in nodes_by_key:
                continue
            seen.add(key)
            pos = nodes_by_key[key].setdefault("position", {"x": 0, "y": 0})
            pos["x"] += dx
            pos["y"] += dy
            stack.extend(tree_children.get(key, []))

    def port_category(cell, port_id):
        if not port_id:
            return "out"
        try:
            port = port_by_id(cell, port_id)
        except StopIteration:
            return "out"
        return port.get("category") or (((port.get("attrs") or {}).get("data") or {}).get("category")) or "out"

    for call_key, call in nodes_by_key.items():
        if call.get("type") != "app.Calls" or "position" not in call:
            continue

        parents = [
            edge["from"] for edge in incoming.get(call_key, [])
            if edge.get("from") in nodes_by_key and nodes_by_key[edge["from"]].get("type") != "app.JumpStart"
        ]
        preferred = [p for p in parents if nodes_by_key[p].get("type") in {"app.Evaluate", "app.Conditional"}]
        parent_key = (preferred or parents or [None])[0]
        if parent_key and "position" in nodes_by_key[parent_key]:
            parent_pos = nodes_by_key[parent_key]["position"]
            desired_x = parent_pos["x"]
            desired_y = parent_pos["y"] + 360
            current = call["position"]
            if abs(current["x"] - desired_x) > 160 or abs(current["y"] - desired_y) > 240:
                shift_subtree(call_key, desired_x - current["x"], desired_y - current["y"])

        call_pos = call["position"]
        branch_offsets = {"success": -420, "failure": 0, "other": 420, "no_answer": 420}
        used_targets = set()
        for edge in outgoing.get(call_key, []):
            target_key = edge.get("to")
            if target_key not in nodes_by_key or target_key in used_targets:
                continue
            used_targets.add(target_key)
            category = port_category(call, edge.get("source_port_id"))
            if category not in branch_offsets or "position" not in nodes_by_key[target_key]:
                continue
            target_pos = nodes_by_key[target_key]["position"]
            desired_x = call_pos["x"] + branch_offsets[category]
            desired_y = call_pos["y"] + 340
            shift_subtree(target_key, desired_x - target_pos["x"], desired_y - target_pos["y"])

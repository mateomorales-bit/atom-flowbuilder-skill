import json
import re

from .templates import TemplateRegistry, cid, ensure_simple_out, first_port, flow_field, uid


REGISTRY = TemplateRegistry()


def make(type_name, label, z=1):
    return REGISTRY.clone(type_name, label, z=z)


def _wa_bold(text):
    """WhatsApp usa negrita con UN asterisco. Normaliza **texto** -> *texto*."""
    if not isinstance(text, str):
        return text
    return re.sub(r"\*\*([^*\n]+)\*\*", r"*\1*", text)


def _no_answer_attrs(time=30, period="minutos"):
    """attrs del puerto 'Sin respuesta'. El tiempo va en attrs.data.period (time+label) y attrs.data.finalTime
    (en minutos). Antes se ponía en attrs.period y por eso salía vacío en la UI."""
    final = time if str(period).startswith("min") else time * 60
    return {
        "portLabel": {"text": f"Sin respuesta {time} {period}", "textAnchor": "middle", "x": 0, "fontWeight": 500},
        "data": {"finalTime": final, "period": {"time": time, "label": period}},
        "portRemoveButton": {"display": "none"},
    }


def _no_answer_data(time=30, period="minutos"):
    """attrs.data.no_answer del componente (Smarton)."""
    final = time if str(period).startswith("min") else time * 60
    return {"period": {"time": time, "label": period}, "label": f"Sin respuesta {time} {period}", "finalTime": final}


def _no_answer_description(time=30, period="minutos"):
    """attrs.description del Evaluate. El panel de configuración del componente (Tiempo + Periodo de
    espera) lee de aquí; la plantilla base lo trae en null y por eso los Evaluar respuesta salían con
    los campos de tiempo vacíos aunque el puerto 'Sin respuesta' sí mostrara el texto correcto."""
    final = time if str(period).startswith("min") else time * 60
    return {"period": {"time": time, "label": period, "variable": None}, "finalTime": final}


def bot(label="Bot", z=1):
    cell = make("app.Bot", label, z)
    cell["init"] = True
    data = cell.setdefault("attrs", {}).setdefault("data", {})
    data["platform"] = "whatsapp"
    data["passContextToFirstEvaluator"] = True
    data["enableTemplatesUsage"] = False
    return cell


def message_text(label, text, image_url=None, z=1):
    """Mensaje de texto. `image_url` (opcional) adjunta una imagen: URL fija o variable
    ({{flow_field.var_url}}) para imágenes generadas dinámicamente."""
    text = _wa_bold(text)
    cell = make("app.Message", label, z)
    _resize_message(cell, text)
    info = cell["attrs"].setdefault("data", {}).setdefault("info", {})
    info.update({
        "text": text, "type": "interactive_text", "platform": "whatsapp", "buttonsCheck": False,
        "buttons": [], "selectedField": None, "form": None, "file": "", "imgCheck": False,
        "isGeolocationChecked": False, "location": {"longitude": None, "name": "", "latitude": None, "address": ""},
    })
    if image_url:
        file_name = image_url.rsplit("/", 1)[-1].split("?")[0][:60] or "imagen.png"
        info["imgCheck"] = True
        info["file"] = {"mediaType": "image/png", "fileName": file_name, "type": "image", "mediaUrl": image_url}
        cell["size"]["height"] = max(cell["size"]["height"], 197.4)
    cell["attrs"]["description"] = {"text": text, "replacedText": text, "values": _placeholder_values(text)}
    cell["attrs"]["selectedOption"] = {"selected": {"keyword": "interactive_text"}}
    ensure_simple_out(cell)
    return cell


def message_buttons(label, text, buttons, image_url=None, z=1):
    cell = message_text(label, text, image_url=image_url, z=z)
    info = cell["attrs"]["data"]["info"]
    info.update({"buttonsCheck": True, "buttonsChecked": False, "buttons": buttons, "descriptions": ["" for _ in buttons]})
    in_port = first_port(cell, "in")
    cell["ports"] = {"items": [{"id": in_port, "group": "in"}, {"id": uid(), "group": "out", "args": {"x": 190, "y": cell["size"]["height"]}}]}
    for button in buttons:
        cell["ports"]["items"].append(_button_neutral_port(button, "button"))
    return cell


def message_dynamic_buttons(label, text, field_keyword, z=1):
    cell = message_text(label, text, z=z)
    info = cell["attrs"]["data"]["info"]
    info.update({
        "buttonsCheck": True,
        "buttonsChecked": False,
        "buttons": ["Respuestas dinámicas"],
        "descriptions": [""],
        "selectedField": flow_field(field_keyword, "formatter"),
    })
    in_port = first_port(cell, "in")
    cell["ports"] = {"items": [{"id": in_port, "group": "in"}, {"id": uid(), "group": "out", "args": {"x": 190, "y": cell["size"]["height"]}}, _button_neutral_port("Respuestas dinámicas", "dynamic")]}
    return cell


def message_carousel(label, header, cards, z=1):
    cell = message_text(label, "", z=z)
    info = cell["attrs"]["data"]["info"]
    info.clear()
    info.update({
        "type": "interactive_text", "platform": "whatsapp", "text": "", "buttons": [], "buttonsCheck": False,
        "buttonsChecked": False, "selectedField": None, "form": None, "file": "", "imgCheck": False,
        "isAddressChecked": True, "isGeolocationChecked": False,
        "location": {"latitude": None, "address": "", "name": "", "longitude": None},
        "carouselConfig": {"buttonsPerCard": max((len(c.get("buttons") or [1]) for c in cards), default=1), "mediaType": "image"},
        "carouselHeader": {"text": header, "replacedText": header, "params": []},
        "carouselCards": [_carousel_card(i + 1, card) for i, card in enumerate(cards)],
    })
    cell["attrs"]["description"] = {"text": header, "replacedText": header, "values": []}
    cell["attrs"]["selectedOption"] = {"selected": {"tooltip": None, "isNew": True, "keyword": "carousel", "label": "Carrusel"}}
    return cell


def _field_ref(keyword, origin, description=None, field_type="dynamic", field_id=None):
    """Devuelve el objeto de campo destino: si empieza con var_ -> variable de flujo; si es custom_/sistema
    -> campo de información (se crea al importar). `description` = prompt del campo. `field_id` = id REAL del
    campo en la cuenta (si el solicitante lo provee, se coloca para enlazar en vez de crear uno nuevo)."""
    if keyword.startswith("var_"):
        ref = flow_field(keyword, origin, field_type=field_type)
        if description:
            ref["description"] = description
        if field_id:
            ref["id"] = field_id
        return ref
    system = keyword in ("full_name", "first_name", "last_name", "email", "phone")
    return {
        "keyword": keyword,
        "name": keyword.replace("custom_", "").replace("_", " ").strip().title(),
        "description": description or "",
        "category": "variable" if system else "predefined_field",
        "type": "Texto", "required": False, "active": True, "isSystem": system, "readOnly": False,
        "id": field_id or (f"{keyword}_sys" if system else f"{keyword}_pf"), "length": 255,
        "requiredResources": ["client"] if system else [], "securityConfig": {"active": False},
    }


def save_field(label, keyword, value=None, description=None, field_id=None, z=1):
    cell = make("app.SaveField", label, z)
    field = _field_ref(keyword, "save_field", description, field_id=field_id)
    cell["attrs"]["data"] = {"fieldType": "dynamic", "setField": value is not None, "value": value, "currentVariableName": field}
    cell["attrs"]["description"] = {"text": "Declarar variable" if value is None else str(value)}
    ensure_simple_out(cell)
    return cell


def formatter_text(label, output_field, prompt, values=None, output_description=None, output_id=None, z=1):
    cell = make("app.Formatter", label, z)
    cell["attrs"]["data"] = {"contentType": "text", "fieldType": "dynamic", "fieldOption": _field_ref(output_field, "formatter", output_description, field_id=output_id), "imageField": None, "prompt": {"body": _wa_bold(prompt), "values": values or _placeholder_values(prompt)}}
    ensure_simple_out(cell)
    return cell


def formatter_image(label, image_field, output_field, prompt, output_description=None, output_id=None, z=1):
    cell = make("app.Formatter", label, z)
    # imageField coincide con la variable multimedia del evaluate_multimedia: mismo keyword Y mismo name
    # (= keyword, empieza con var_), con id UUID real, para que la UI la reconozca y no la duplique.
    image_ref = {
        "category": "flow_field", "displayModules": ["http", "formatter"], "id": uid(),
        "isFlowField": True, "originComponent": "evaluate", "type": "multimedia",
        "keyword": image_field, "name": image_field,
    }
    cell["attrs"]["data"] = {
        "contentType": "image", "fieldType": "dynamic", "fieldOption": _field_ref(output_field, "formatter", output_description, field_id=output_id),
        "imageField": image_ref,
        "prompt": {"body": prompt, "values": _placeholder_values(prompt)},
    }
    ensure_simple_out(cell)
    return cell


def normalize_header(header):
    """Expande un header compacto del plan a la estructura física de ATOM.

    Formas aceptadas:
    - {"key": "Authorization", "bearer": "@var_token"}  → value "Bearer {{flow_field.var_token}}" (sensible)
    - {"key": "token", "value": "@var_token"}           → value "{{flow_field.var_token}}" SIN prefijo Bearer
    - {"key": "X-Api-Key", "value": "abc123"}           → literal (marcado sensible si parece secreto)
    - estructura física completa (con "replaced")       → se respeta tal cual
    `@nombre` es azúcar para `{{flow_field.nombre}}`. La distinción bearer/value evita el bug
    'Bearer Bearer' al migrar tokens."""
    if "replaced" in header:  # ya es estructura física
        return header
    key = header.get("key", "")
    value = header.get("value", "")
    if "bearer" in header:
        value = f"Bearer {_expand_at_var(header['bearer'])}"
    else:
        value = _expand_at_var(value)
    values = _placeholder_values(value)
    sensitive = header.get("sensitive")
    if sensitive is None:
        sensitive = bool(values) or bool(re.search(r"auth|token|key|secret|bearer", key, re.I))
    return {
        "id": uid(), "key": key, "value": value,
        "hasVariables": bool(values), "isSensitive": bool(sensitive),
        "replaced": {"body": value, "values": values},
    }


def _expand_at_var(value):
    if isinstance(value, str) and value.startswith("@"):
        return "{{flow_field.%s}}" % value[1:]
    return value


def http_v2(label, method, url, headers=None, body="", fields_to_save=None, z=1):
    """Estructura alineada 1:1 con la que ACEPTA la plataforma al ejecutar (validada contra un HTTP
    creado a mano en ATOM): config con auth/handleResponse, responseConditions con id+hasRangeError
    (failure 400-599), fieldsToSave con optionalField:null y nameError:false."""
    cell = make("app.HttpV2", label, z)
    headers = [normalize_header(h) for h in (headers or [])]
    body_value = _normalize_body(body)
    has_body = body_value not in ("", None, {})
    body_str = json.dumps(body_value, ensure_ascii=False, indent=2) if isinstance(body_value, (dict, list)) else str(body_value or "")
    cell["attrs"]["config"] = {"auth": False, "headers": bool(headers), "body": has_body, "handleSave": bool(fields_to_save), "handleResponse": True}
    cell["attrs"]["http"] = {
        "data": {
            "method": method, "url": url, "headers": headers, "body": body_value,
            "responseConditions": [
                {"id": "success", "type": "success", "range": "200-299", "isValid": True, "hasRangeError": False},
                {"id": "failure", "type": "failure", "range": "400-599", "isValid": True, "hasRangeError": False},
            ],
        },
        "authConfig": {"type": "NONE", "enabled": False},
        "fieldsToSave": [
            {"id": uid(), "fieldType": "dynamic", "isFocus": False, "nameError": False, "optionalField": None,
             "responseKey": f["response_key"], "dynamicField": flow_field(f["field"], "http")}
            for f in (fields_to_save or [])
        ],
        "optionalFields": {
            "url": {"replaced": url, "values": _placeholder_values(url)},
            "body": {"replaced": "", "content": body_str if has_body else "", "values": []},
        },
    }
    return cell


def evaluate_message_body(label, branches, save_to=None, no_answer_minutes=30, no_answer_period="minutos", z=1):
    cell = make("app.Evaluate", label, z)
    data = {"mode": "keywords", "isVariableChecked": bool(save_to), "restrictMode": False, "selectedTab": 0, "currentVariableName": flow_field(save_to, "evaluate") if save_to else None, "fieldType": "dynamic" if save_to else None, "id": "", "no_answer": _no_answer_data(no_answer_minutes, no_answer_period), "branches": []}
    in_port = first_port(cell, "in")
    items = [{"id": in_port, "group": "in"}]
    step = 135
    total = len(branches) + 2
    start_x = -step * (total - 1) / 2
    for idx, branch in enumerate(branches):
        value = branch["value"]
        opt = {"value": value, "valueType": "Cuerpo del mensaje", "category": branch.get("operator", "contains"), "atomMagic": True, "text": branch.get("text", "contiene"), "title": value, "values": [], "multimediaType": "all"}
        data["branches"].append({"category": "message_body", "label": f"{opt['text']} {value}", "selectedOption": opt})
        items.append({"id": uid(), "group": "out", "category": "message_body", "args": {"x": start_x + idx * step, "y": 180}, "attrs": {"portLabel": {"text": f"{opt['text']} {value}"}, "selectedOption": opt}})
    items.append({"id": uid(), "group": "default", "category": "other", "args": {"x": start_x + len(branches) * step, "y": 180}, "attrs": {"portLabel": {"text": "Otro"}}})
    items.append({"id": uid(), "group": "default", "category": "no_answer", "args": {"x": start_x + (len(branches) + 1) * step, "y": 180}, "attrs": _no_answer_attrs(no_answer_minutes, no_answer_period)})
    cell["attrs"]["data"] = data
    cell["attrs"]["description"] = _no_answer_description(no_answer_minutes, no_answer_period)
    cell["ports"] = {"items": items}
    return cell


def evaluate_buttons(label, values, no_answer_minutes=30, no_answer_period="minutos", z=1):
    cell = make("app.Evaluate", label, z)
    cell["attrs"]["data"] = {"restrictMode": True, "selectedTab": 0, "isChecked": "", "id": "", "isVariableChecked": False, "currentVariableName": "", "mode": "keywords", "no_answer": _no_answer_data(no_answer_minutes, no_answer_period)}
    in_port = first_port(cell, "in")
    items = [{"id": in_port, "group": "in"}]
    step = 135
    total = len(values) + 2
    start_x = -step * (total - 1) / 2
    for idx, value in enumerate(values):
        items.append({"id": uid(), "group": "out", "flag": "inherited_button", "category": "button", "args": {"x": start_x + idx * step, "y": 180}, "attrs": {"portLabel": {"text": f"es igual que {value}", "fill": "#34B7F1"}, "selectedOption": {"value": value, "keyword": "", "title": value, "valueType": "Botón", "text": "es igual que", "atomMagic": True}, "keywords": [value], "portRemoveButton": {"display": "unset"}}})
    items.append({"id": uid(), "group": "default", "category": "other", "args": {"x": start_x + len(values) * step, "y": 180}, "attrs": {"portLabel": {"text": "Otro"}}})
    items.append({"id": uid(), "group": "default", "category": "no_answer", "args": {"x": start_x + (len(values) + 1) * step, "y": 180}, "attrs": _no_answer_attrs(no_answer_minutes, no_answer_period)})
    cell["attrs"]["description"] = _no_answer_description(no_answer_minutes, no_answer_period)
    cell["ports"] = {"items": items}
    return cell


def evaluate_multimedia(label, media_field, encoding="base64", no_answer_minutes=30, no_answer_period="minutos", z=1):
    # encoding "base64" (analizar/HTTP) o "url" (guardar la URL del archivo). fieldName = keyword (empieza con var_).
    cell = make("app.Evaluate", label, z)
    cell["attrs"]["data"] = {"isVariableChecked": False, "restrictMode": False, "isChecked": True, "currentVariableName": None, "mode": "keywords", "fieldType": None, "selectedTab": 0, "id": "", "no_answer": _no_answer_data(no_answer_minutes, no_answer_period)}
    in_port = first_port(cell, "in")
    cell["ports"] = {"items": [{"id": in_port, "group": "in"}, {"id": uid(), "group": "out", "category": "multimedia", "args": {"x": -135, "y": 180}, "attrs": {"multimediaCast": {"hasSameName": False, "encoding": encoding, "fieldName": media_field, "isActive": True, "keyword": media_field}, "selectedOption": {"title": "", "multimediaType": "all", "value": "multimedia", "text": "Multimedia", "category": "multimedia", "atomMagic": False, "valueType": "Multimedia"}, "portLabel": {"text": "multimedia"}}}, {"id": uid(), "group": "default", "category": "other", "args": {"x": 0, "y": 180}, "attrs": {"portLabel": {"text": "Otro"}}}, {"id": uid(), "group": "default", "category": "no_answer", "args": {"x": 135, "y": 180}, "attrs": _no_answer_attrs(no_answer_minutes, no_answer_period)}]}
    cell["attrs"]["description"] = _no_answer_description(no_answer_minutes, no_answer_period)
    return cell


def evaluate_permissions(label, no_answer_minutes=30, no_answer_period="minutos", z=1):
    """Evaluar aceptación de permiso de llamada. Salidas: Permitir llamadas (accept), No en este momento
    (reject), Otro, Sin respuesta. Se usa después de que 'Permiso de llamada' da 'No tiene permiso' y se
    le pregunta al usuario si autoriza."""
    cell = make("app.Evaluate", label, z)
    cell["attrs"]["data"] = {"isChecked": True, "fieldType": None, "restrictMode": False, "id": "", "currentVariableName": None, "selectedTab": 0, "mode": "keywords", "isVariableChecked": False, "no_answer": _no_answer_data(no_answer_minutes, no_answer_period)}
    in_port = first_port(cell, "in")
    step = 135
    start_x = -step * 1.5

    def perm_port(value, keyword, x):
        return {"id": uid(), "group": "out", "category": "permissions", "flag": "inherited_button", "args": {"x": x, "y": 180},
                "attrs": {"selectedOption": {"value": value, "title": value, "atomMagic": True, "text": "es igual que", "valueType": "Permiso de llamada", "keyword": keyword},
                          "portLabel": {"text": f"es igual que {value}"}, "keywords": [value], "portRemoveButton": {"display": "unset"}}}

    cell["ports"] = {"items": [
        {"id": in_port, "group": "in"},
        perm_port("Permitir llamadas", "accept", start_x),
        perm_port("No en este momento", "reject", start_x + step),
        {"id": uid(), "group": "default", "category": "other", "args": {"x": start_x + 2 * step, "y": 180}, "attrs": {"portLabel": {"text": "Otro"}}},
        {"id": uid(), "group": "default", "category": "no_answer", "args": {"x": start_x + 3 * step, "y": 180}, "attrs": _no_answer_attrs(no_answer_minutes, no_answer_period)},
    ]}
    cell["attrs"]["description"] = _no_answer_description(no_answer_minutes, no_answer_period)
    return cell


# category -> (texto UI, expression, type, atomMagic, regex)
CONDITION_OPERATORS = {
    "contains": ("contiene", "/example/", "text", True, True),
    "equal_to": ("es igual que", "===", "text", True, False),
    "not_equal_to": ("es diferente que", "!==", "text", True, False),
    "greater_than_number": ("mayor que", ">", "number", False, False),
    "lesser_than_number": ("menor que", "<", "number", False, False),
}


def _condition_operator(category):
    text, expression, ctype, magic, regex = CONDITION_OPERATORS.get(category, CONDITION_OPERATORS["contains"])
    return {"category": category, "text": text, "originalText": text, "expression": expression, "type": ctype, "atomMagic": magic, "regex": regex}


def _condition_field_ref(keyword):
    if not keyword or keyword.startswith("var_"):
        return flow_field(keyword or "var_condicion", "conditional")
    return _field_ref(keyword, "conditional")


def conditional(label, field, branches, z=1):
    """Condicional. Cada branch puede ser:
    - {"value": "x"}                              → contiene x (legacy)
    - {"operator": "equal_to", "values": [..]}    → varias opciones unidas por OR
    - {"conditions": [{field, operator, value, join?}]} → mezcla AND/OR y campos distintos
    - {"stage_values": ["awareness", "lead"]}     → etapa del cliente
    - {"schedule": [{days:[1..5], start, final}]} → fecha y hora
    `field` es el campo por defecto; cada branch/condición puede sobreescribirlo con "field"."""
    cell = make("app.Conditional", label, z)
    in_port = first_port(cell, "in")
    items = [{"id": in_port, "group": "in"}]
    step = 135
    total = len(branches) + 1
    start_x = -step * (total - 1) / 2
    for idx, branch in enumerate(branches):
        selected, port_label = _conditional_selected(branch, field)
        items.append({"id": uid(), "group": "out", "args": {"x": start_x + idx * step, "y": 180}, "attrs": {"portLabel": {"text": branch.get("label", port_label)}, "selectedOption": selected, "portRemoveButton": {"display": "unset"}}})
    items.append({"id": uid(), "group": "default", "category": "other", "args": {"x": start_x + len(branches) * step, "y": 180}, "attrs": {"portLabel": {"text": "Otro"}}})
    cell["attrs"]["data"] = {"isChecked": ""}
    cell["ports"] = {"items": items}
    return cell


def _conditional_selected(branch, default_field):
    if branch.get("stage_values"):
        stages = branch["stage_values"]
        names = [STAGE_META.get(s, (s.title(), 0))[0] for s in stages]
        selected = {
            "text": "es igual que", "category": "equal_to", "expression": "===", "httpComponent": None,
            "currentSchedule": None, "defaultValueTracked": False, "selectedResult": "contactStage",
            "value": stages, "title": ", ".join(names),
            "valueType": [{"keyword": s, "name": STAGE_META.get(s, (s.title(), 0))[0], "type": "LEAD", "id": f"{s}_id"} for s in stages],
            "conditions": [],
        }
        return selected, f"es igual que {', '.join(names)}"
    if branch.get("schedule"):
        available = [{"id": uid()[:20], "active": True, "days": s.get("days", []), "start": s.get("start", "08:00 am"), "final": s.get("final", "05:00 pm"), "time": ""} for s in branch["schedule"]]
        selected = {
            "text": "es igual que", "category": "equal_to", "showHours": True, "httpComponent": None,
            "currentSchedule": {"disabled": True, "messageActive": False, "available": available},
            "valueType": None, "conditions": [], "value": "", "title": "fecha y hora",
            "defaultValueTracked": False, "selectedResult": "schedule",
        }
        return selected, branch.get("label", "Horario")
    raw_conditions = branch.get("conditions")
    if not raw_conditions:
        values = branch.get("values") or [branch.get("value", "")]
        operator = branch.get("operator", "contains")
        raw_conditions = [
            {"field": branch.get("field", default_field), "operator": operator, "value": v, **({"join": "OR"} if i else {})}
            for i, v in enumerate(values)
        ]
    conds = []
    for i, rc in enumerate(raw_conditions):
        conds.append({
            "condition": rc.get("join") if i else None,
            "operator": _condition_operator(rc.get("operator", "contains")),
            "valueType": _condition_field_ref(rc.get("field", default_field)),
            "value": {"body": str(rc.get("value", "")), "values": []},
        })
    first = conds[0]
    op_text = first["operator"]["text"]
    title = " ".join(f"{'y ' if c['condition'] == 'AND' else 'o ' if c['condition'] == 'OR' else ''}{c['value']['body']}" for c in conds).strip()
    selected = {
        "defaultValueTracked": True, "category": first["operator"]["category"], "text": op_text,
        "httpComponent": "", "currentSchedule": "", "title": title, "conditions": conds,
        "valueType": "", "value": "", "selectedResult": "informationField",
    }
    return selected, f"{op_text} {title}"[:60]


def typification(label, description, name=None, group="Fin autogestión", typ_id=None, z=1):
    """name = nombre de la tipificación (SIEMPRE se emite; fallback = label). typ_id = id REAL de la
    cuenta si el usuario lo dio (enlaza a la existente); si no, se GENERA un id nuevo para que ATOM
    cree la tipificación al importar (con id vacío el nombre no queda registrado)."""
    tname = (name or label)[:50]  # límite duro de la plataforma; buena práctica ≤20 (valida plan_validator)
    cell = make("app.Typification", label, z)
    cell["attrs"]["selected"] = {"id": typ_id or cid(), "isEnd": True, "typification": {"group": group, "name": tname, "description": description}}
    return cell


def flowchart_end(label, z=1):
    return make("app.FlowchartEnd", label, z)


# type -> (etiqueta humana) de mensajes interactivos del Smarton.
INTERACTIVE_TYPES = ["asset", "textQuickReplies", "carousel"]  # imagen+texto, botones, carrusel


def _field_option(f):
    """Construye un fieldOption (campo de información) para Smarton (genérico o guardado).
    f = {keyword, name, prompt, required, type?, system?, reserved?}. `prompt` = descripción del campo."""
    kw = f["keyword"]
    system = f.get("system", kw in ("full_name", "first_name", "last_name", "email", "phone"))
    return {
        "required": f.get("required", True),
        "id": uid(),
        "optionalField": {
            "keyword": kw,
            "name": f.get("name", kw),
            "description": f.get("prompt", ""),
            "reservedNames": f.get("reserved", [kw]),
            "category": "variable" if system else "predefined_field",
            "type": f.get("type", "Texto"),
            "required": False,
            "active": True,
            "isSystem": system,
            "readOnly": False,
            "length": 255,
            "id": f.get("id") or (f"{kw}_sys" if system else f"{kw}_pf"),
            "requiredResources": ["client"] if system else [],
            "securityConfig": {"active": False},
        },
    }


def _interactive_messages(interactive):
    """interactive = dict {type: instructions} para habilitar cada tipo (asset/textQuickReplies/carousel)."""
    interactive = interactive or {}
    return [{"type": t, "enabled": t in interactive, "instructions": interactive.get(t, "")} for t in INTERACTIVE_TYPES]


def smarton_generic(label, prompt, intents, description=None, fields=None, interactive=None, no_answer_minutes=30, no_answer_period="minutos", z=1):
    cell = make("app.Smarton", label[:30], z)
    cell["attrs"]["alternativeLabel"] = {"text": label[:30]}
    cell["attrs"]["buttons"] = {"current": []}
    # description = temática del Smarton (compite en el scoring); NO instrucciones ni condiciones.
    smarton_desc = description or label
    cell["attrs"]["data"] = {
        "type": "generic",
        "commonCfg": {"fieldOptions": [_field_option(f) for f in (fields or [])], "retries": 3, "stages": [], "interactiveMessages": _interactive_messages(interactive)},
        "genericModeCfg": {"description": smarton_desc, "modelAI": {"id": "gemini3_1_flash_lite", "name": "Gemini 3.1 Flash-Lite Preview", "provider": "Gemini"}, "topK": 4, "topKActive": False, "useCase": {"id": "", "keyword": "generic", "label": "Prompt genérico", "description": ""}, "promptValue": {"body": _wa_bold(prompt), "values": _placeholder_values(prompt)}, "intents": [{"intentValue": i["name"], "intentPrompt": _wa_bold(i["description"])} for i in intents]},
        "no_answer": _no_answer_data(no_answer_minutes, no_answer_period),
    }
    in_port = first_port(cell, "in")
    items = [{"id": in_port, "group": "in"}]
    step = 135
    total = len(intents) + 2
    start_x = -step * (total - 1) / 2
    for idx, intent in enumerate(intents):
        items.append({"id": uid(), "group": "out", "category": "message_body", "args": {"x": start_x + idx * step, "y": 180}, "attrs": {"portLabel": {"text": f"Intención: {intent['name']}"}, "data": {"intentValue": intent["name"], "intentPrompt": intent["description"]}}})
    items.append({"id": uid(), "group": "default", "category": "other", "args": {"x": start_x + len(intents) * step, "y": 180}, "attrs": {"portLabel": {"text": "Error de contexto"}}})
    items.append({"id": uid(), "group": "default", "category": "no_answer", "args": {"x": start_x + (len(intents) + 1) * step, "y": 180}, "attrs": _no_answer_attrs(no_answer_minutes, no_answer_period)})
    cell["ports"] = {"items": items}
    return cell


# Etapas del prospecto: (nombre visible, orden). Awareness->lead->mql->sql obligatorias;
# opportunity/customer solo si se piden explícitamente.
STAGE_META = {
    "awareness": ("Awareness", 1),
    "lead": ("Lead", 2),
    "mql": ("MQL", 3),
    "sql": ("SQL", 4),
    "opportunity": ("Opportunity", 5),
    "customer": ("Customer", 6),
}


SAVE_FIELDS_STRUCTURE = (
    "Si aún no has saludado al usuario, salúdalo brevemente. Antes de pedir datos, avísale una sola vez "
    "que le pedirás un par de datos y que será rápido. Pide un dato a la vez. Si el usuario pregunta algo "
    "no relacionado, respóndele breve y redirígelo con amabilidad a completar sus datos."
)
SAVE_FIELDS_TONE = (
    "- Tono amigable y profesional; lenguaje claro, sin tecnicismos.\n"
    "- Cuando tengas el {{client.first_name}}, úsalo para personalizar (\"Gracias, Juan...\").\n"
    "- Formato WhatsApp: *negrita* para lo importante; sin tablas ni encabezados."
)


def smarton_save_fields(label, fields, structure=None, tone=None, validate_previous=True, retries=3, no_answer_minutes=20, no_answer_period="minutos", z=1):
    """Smarton de Guardado de Campos. `fields` = [{keyword, name, prompt, required, type?, system?, reserved?}].
    `prompt` es la descripción/instrucción del campo de información (qué extraer y en qué formato)."""
    cell = make("app.Smarton", label[:30], z)
    cell["attrs"]["alternativeLabel"] = {"text": label[:30]}
    cell["attrs"]["buttons"] = {"current": []}
    struct_body = structure or SAVE_FIELDS_STRUCTURE
    tone_body = tone or SAVE_FIELDS_TONE
    cell["attrs"]["data"] = {
        "type": "saveFields",
        "commonCfg": {
            "responseConfig": {
                "structure": {"body": struct_body, "values": _placeholder_values(struct_body)},
                "tone": {"body": tone_body, "values": _placeholder_values(tone_body)},
            },
            "retries": retries,
            "fieldOptions": [_field_option(f) for f in fields],
            "stages": [],
        },
        "saveFieldsModeCfg": {"validatePreviouslyStoredFields": validate_previous},
        "no_answer": _no_answer_data(no_answer_minutes, no_answer_period),
    }
    in_port = first_port(cell, "in")
    step = 135
    start_x = -step  # tres salidas centradas: -135, 0, 135
    cell["ports"] = {"items": [
        {"id": in_port, "group": "in"},
        {"id": uid(), "group": "default", "category": "success", "args": {"x": start_x, "y": 180}, "attrs": {"portLabel": {"text": "Guardado exitoso"}}},
        {"id": uid(), "group": "default", "category": "failure", "args": {"x": start_x + step, "y": 180}, "attrs": {"portLabel": {"text": "Error de contexto"}}},
        {"id": uid(), "group": "default", "category": "no_answer", "args": {"x": start_x + 2 * step, "y": 180}, "attrs": _no_answer_attrs(no_answer_minutes, no_answer_period)},
    ]}
    return cell


def stage(label, keyword="awareness", z=1):
    cell = make("app.Stage", label[:30], z)
    name, order = STAGE_META.get(keyword, (keyword.title(), 1))
    cell["attrs"].setdefault("data", {})["stage"] = {"id": f"{keyword}_id", "keyword": keyword, "name": name, "order": order, "active": True, "isSystem": True, "platformEvents": {"capiEvent": "ViewContent", "hubspotLifeCycleStage": None, "googleAdsEvent": None}}
    cell["attrs"]["data"]["type"] = {"id": "LEAD", "name": "Etapa del Prospecto"}
    ensure_simple_out(cell)
    return cell


def calls(label, z=1):
    cell = make("app.Calls", label[:30], z)
    cell["attrs"].setdefault("data", {})["platform"] = "whatsapp"
    for port in cell.get("ports", {}).get("items", []):
        text = (((port.get("attrs") or {}).get("portLabel") or {}).get("text") or "").lower()
        if "atendida" in text:
            port["category"] = "success"
        elif "fallida" in text:
            port["category"] = "failure"
        elif "perdida" in text:
            port["category"] = "other"
    return cell


def call_permission(label, z=1):
    cell = make("app.Conditional", label[:30], z)
    in_port = first_port(cell, "in")
    items = [
        {"id": in_port, "group": "in"},
        _permission_other_port("Otro", 445),
        _permission_out_port("Tiene permiso", "CALL_PERMISSION_APPROVE", -365),
        _permission_out_port("No tiene permiso", "CALL_PERMISSION_NOT_PERMISSION", -95),
        _permission_out_port("Límite excedido", "CALL_PERMISSION_LIMIT", 175),
    ]
    cell["attrs"]["data"] = {"isChecked": ""}
    cell["ports"] = {"items": items}
    return cell


def _permission_out_port(label, key, x):
    return {
        "id": uid(),
        "group": "out",
        "args": {"x": x, "y": 180},
        "attrs": {
            "selectedOption": {
                "title": label,
                "selectedResult": "permission",
                "value": key,
                "text": "es igual que",
                "currentSchedule": None,
                "category": "equal_to",
                "httpComponent": None,
                "valueType": None,
            },
            "portBody": {"ry": 14, "rx": 14, "strokeWidth": 1, "stroke": "#D8E1EB", "fill": "#F4F7FA"},
            "centerHalfLinePort": {"strokeWidth": 1.25, "stroke": "#52525C"},
            "portLabel": {"text": label, "fontWeight": 500, "fill": "#52525C"},
            "selectedOptionInternal": {"key": key},
            "portRemoveButton": {"display": "unset"},
        },
    }


def _permission_other_port(label, x):
    return {
        "id": uid(),
        "group": "default",
        "category": "other",
        "args": {"x": x, "y": 180},
        "attrs": {
            "portLabel": {"text": label, "fill": "#52525C", "fontWeight": 500},
            "centerHalfLinePort": {"strokeWidth": 1.25, "stroke": "#52525C"},
            "portBody": {"stroke": "#F1D9CC", "strokeWidth": 1, "fill": "#FFF4EE", "ry": 14, "rx": 14},
        },
    }


def tag(label, name="Demo", z=1):
    cell = make("app.Tag", label[:30], z)
    cell["attrs"].setdefault("data", {})["tag"] = {"checked": False, "name": name, "id": f"tag_{name}"}
    return cell


def client_recognition(label, z=1):
    cell = make("app.ClientRecognition", label[:30], z)
    cell["attrs"].setdefault("data", {})["clientRecognitionFields"] = [{"id": uid(), "optionalField": {"category": "variable", "isSystem": True, "type": "Texto", "keyword": "first_name", "name": "Nombre", "id": "first_name_sys", "required": False, "active": True}}]
    return cell


def hubspot_create_contact(label, z=1):
    cell = make("app.HubspotCreateContact", label[:30], z)
    cell["attrs"]["data"] = {"mappings": []}
    ensure_simple_out(cell)
    return cell


def hubspot_client_recognition(label, z=1):
    return make("app.HubspotClientRecognition", label[:30], z)


def location(label, establishments, z=1):
    cell = make("app.Location", label[:30], z)
    cell["attrs"]["data"] = {"save": {"latitudeType": "dynamic", "longitudeType": "dynamic", "saveLocationType": "dynamic", "latitude": flow_field("var_latitud", "location"), "longitude": flow_field("var_longitud", "location"), "saveLocation": flow_field("var_sede_cercana", "location")}, "finalTime": 900, "period": {"time": 15, "variable": None, "label": "minutos"}, "body": None, "saveLocationChecked": True, "isChecked": True, "suggestBranchChecked": True, "establishments": establishments}
    return cell


def jump(label, target_label, is_jump_end=True, jump_repetitions=None, z=1):
    """Salto. SOLO existen dos tipos:

    - SIMPLE (default, `is_jump_end:true`): salta siempre al destino. NO tiene salida física
      (puerto `neutral`, nada se conecta después). Ej: "Ir a información".
    - AVANZADO (`is_jump_end:false` y/o `jump_repetitions`, default 100): salta hasta N veces;
      al superar el límite CONTINÚA por su salida física, que DEBE conectarse (lo común es una
      tipificación de cierre, pero puede seguir el flujo con cualquier componente).
    """
    cell = make("app.Jump", label[:30], z)
    data = cell["attrs"].setdefault("jump", {}).setdefault("data", {})
    data["_target_label"] = target_label
    data["connectedFlow"] = None
    advanced = (is_jump_end is False) or jump_repetitions not in (None, "", 0, "0", 1, "1")
    if advanced:
        data["advancedSettings"] = True
        data["isJumpEnd"] = False
        data["jumpRepetitions"] = str(jump_repetitions if jump_repetitions not in (None, "", 0, "0") else 100)
        # mantiene su puerto `out`: la salida física es obligatoria (validador la exige)
    else:
        data["advancedSettings"] = False
        data["isJumpEnd"] = True
        data["jumpRepetitions"] = 1
        # sin salida física: el puerto out se vuelve neutral para no dejar un conector colgante
        for port in cell.get("ports", {}).get("items", []):
            if port.get("group") == "out":
                port["group"] = "neutral"
    return cell


def jump_start(label, z=1):
    return make("app.JumpStart", label[:30], z)


# ==================== COMPONENTES OUTBOUND (solo en flujos outbound) ====================
# Por defecto los flujos son INBOUND (empiezan con `bot`). Estos componentes SOLO se usan si el usuario
# pide explícitamente un flujo outbound. Inicio (init) reemplaza al Bot como disparador.

def init_outbound(label="Inicio", z=1):
    """Inicio outbound (app.Init): disparador del flujo outbound; reemplaza al Bot. Solo puerto de salida."""
    cell = make("app.Init", label[:30], z)
    cell["attrs"]["selectedShape"] = {"selectedShape": [None]}
    return cell


def webhook(label, z=1):
    """Webhook (app.Webhook): activación externa. Solo puede ir DESPUÉS de Inicio. Se deja para que el
    usuario configure la URL/campos."""
    cell = make("app.Webhook", label[:30], z)
    cell["attrs"]["data"] = {"webhookURL": "", "title": "", "webhookFields": []}
    return cell


def message_template(label, z=1):
    """Plantilla de WhatsApp aprobada por Meta (app.MessageTemplate). Puede ir en varios puntos del flujo
    outbound. Por defecto SIN plantilla seleccionada (estructura base para que el usuario elija)."""
    cell = make("app.MessageTemplate", label[:30], z)
    cell["attrs"]["currentStep"] = {"current": "type", "previous": "type"}
    cell["attrs"]["currentTemplate"] = {"options": {}}
    cell["attrs"]["creationData"] = None
    cell["attrs"].setdefault("description", {})["text"] = "[Selecciona una plantilla aprobada por Meta]"
    return cell


def dynamic_list(label, z=1):
    """Listas dinámicas (app.DynamicList): disparo cuando un contacto entra a una lista. Solo desde Inicio.
    La lista la configura el usuario."""
    cell = make("app.DynamicList", label[:30], z)
    cell["attrs"]["data"] = {"triggerFields": {"list": None, "timeForShipping": {"finalTime": None, "time": None, "period": None}, "type": "dynamic-list", "isTimeChecked": False}}
    return cell


def trigger(label, z=1):
    """Disparador por tipificación (app.Trigger). Solo desde Inicio. Se deja para que el usuario complete."""
    cell = make("app.Trigger", label[:30], z)
    cell["attrs"]["data"] = {"triggerFields": {"typificationId": None, "shippingCancellation": False, "type": "typification", "typification": {"group": None, "description": None}, "timeForShipping": {"finalTime": None, "time": None, "period": None}, "description": None}, "webhookFields": [], "webhookURL": "", "title": ""}
    return cell


def assignation(label, group, message=None, agent_email_field=None, group_id=None, z=1):
    """Asignación a grupo/agente. Terminal (solo 'in').

    Sin `group_id` REAL de la cuenta, el grupo queda SIN CONFIGURAR (`group.data: null`, igual que una
    asignación recién arrastrada): así ATOM muestra el error de configuración y el cliente elige su
    grupo real — poner solo un nombre inventado engaña al validador y falla en silencio. El nombre
    deseado vive en el label (y en el mensaje de transferencia si se define)."""
    cell = make("app.Asignation", label[:30], z)
    msg = message or ""
    if group_id:
        cell["attrs"]["group"] = {"data": {"id": group_id, "name": group, "displayName": group, "active": True, "transferGroups": []}}
        desc_text = group
    else:
        cell["attrs"]["group"] = {"data": None}
        desc_text = ""
    cell["attrs"]["description"] = {"text": desc_text, "textMessage": msg or "Ingresar mensaje...", "replacedText": msg, "values": []}
    cell["attrs"]["isAgentChecked"] = {"checked": bool(agent_email_field)}
    if agent_email_field:
        cell["attrs"]["agent"] = {"data": {"dynamic": True, "emailField": flow_field(agent_email_field, "assignation")}}
    else:
        cell["attrs"]["agent"] = {"data": None}
    cell["attrs"]["message"] = {"isMessageOn": bool(msg), "hasMessage": bool(msg)} if msg else {"hasMessage": False}
    cell["attrs"]["data"] = {"info": {"platform": "whatsapp", **({"text": msg} if msg else {})}}
    # Terminal: conservar únicamente el puerto de entrada.
    cell["ports"] = {"items": [{"id": first_port(cell, "in"), "group": "in"}]}
    return cell


def wait(label, time, unit="minutos", z=1):
    cell = make("app.Wait", label[:30], z)
    final = f"{time} {unit}"
    cell["attrs"]["data"] = {"period": {"label": unit, "variable": unit, "time": time}, "finalTime": final}
    cell["attrs"]["description"] = {"text": final}
    in_port = first_port(cell, "in")
    cell["ports"] = {"items": [{"id": in_port, "group": "in"}, {"id": uid(), "group": "out", "category": "wait_time", "attrs": {"period": {"label": unit, "time": time}}}]}
    return cell


def note(text, anchor=None, label="Nota", z=1):
    """Anotación visual (no se conecta). `anchor` = id del nodo que acompaña; se posiciona a su lado."""
    cell = make("app.Note", label[:30], z)
    cell["size"] = {"width": 200, "height": 160}
    cell["attrs"]["noteText"] = {"text": text}
    cell["attrs"].setdefault("label", {})["text"] = label[:30]
    cell["ports"] = {"items": []}
    cell["_note_anchor"] = anchor
    return cell


def _resize_message(cell, text):
    text = text or ""
    lines = max(1, text.count("\n") + 1)
    chars = len(text)
    wrapped = max(0, (chars - 80) // 45)
    height = min(265.5, max(120.5, 120.5 + (lines - 1 + wrapped) * 26))
    cell["size"] = {"width": 400, "height": height}
    for port in cell.get("ports", {}).get("items", []):
        if port.get("group") == "out" and port.get("args"):
            port["args"]["y"] = height


def _button_neutral_port(label, type_):
    return {"id": uid(), "group": "neutral", "attrs": {"portLabel": {"text": label, "display": "unset", "textAnchor": "middle", "x": -4}, "portBody": {"display": "unset"}, "keyword": label if type_ == "button" else "", "type": type_}, "size": {"height": 28, "width": 220}}


def _carousel_card(index, card):
    """Tarjeta de carrusel. `buttons` = [{text, value}] (1-2 por tarjeta, texto máx 20 caracteres) o
    legacy button_text/button_value. `description` máx 160 caracteres. Máx 10 tarjetas por carrusel."""
    buttons = card.get("buttons")
    if not buttons:
        buttons = [{"text": card.get("button_text", "Continuar"), "value": card.get("button_value", f"{index}_Continuar")}]
    norm = [{"text": (b.get("text") or "Continuar")[:20], "value": b.get("value") or f"{index}_{(b.get('text') or 'Continuar').replace(' ', '_')}"} for b in buttons]
    return {"id": f"card-{index}", "description": {"text": card["description"][:160], "params": []}, "buttons": norm, "media": {"mime": "image/jpeg", "fileName": card.get("file_name", "demo.jpg"), "url": card["image_url"], "size": card.get("size", 100000), "type": "image"}}


def _placeholder_values(text):
    if not isinstance(text, str):
        return []
    import re
    return sorted(set(re.findall(r"\{\{\s*(?:flow_field|client)\.([A-Za-z0-9_áéíóúÁÉÍÓÚñÑ-]+)\s*\}\}", text)))


def _normalize_body(body):
    if isinstance(body, (dict, list)):
        return body
    if isinstance(body, str) and body.strip():
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return body
    return body

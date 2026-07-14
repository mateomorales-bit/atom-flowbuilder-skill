import copy
import json
import random
import string
import uuid
from pathlib import Path


# Repositorio de plantillas INTERNO y liviano (una celda base por tipo), dentro de la propia skill.
# Antes se clonaba escaneando los flujos pesados de "Flujos ejemplos/" (fuera de la skill); ya no.
SKILL_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES_FILE = SKILL_ROOT / "templates" / "component_templates.json"
_COMPONENT_TEMPLATES = None


def uid():
    return str(uuid.uuid4())


def cid():
    alphabet = string.ascii_letters + string.digits
    return "".join(random.choice(alphabet) for _ in range(20))


def load_template(type_name):
    global _COMPONENT_TEMPLATES
    if _COMPONENT_TEMPLATES is None:
        _COMPONENT_TEMPLATES = json.loads(TEMPLATES_FILE.read_text(encoding="utf-8"))
    cell = _COMPONENT_TEMPLATES.get(type_name)
    if cell is None:
        raise RuntimeError(f"Template not found for {type_name}. Tipos disponibles: {sorted(_COMPONENT_TEMPLATES)}")
    return cell


class TemplateRegistry:
    def __init__(self):
        self._templates = {}

    def clone(self, type_name, label, z=1):
        if type_name not in self._templates:
            self._templates[type_name] = load_template(type_name)
        cell = copy.deepcopy(self._templates[type_name])
        cell["id"] = uid()
        cell["cellId"] = cid()
        cell["z"] = z
        cell["wasOpened"] = False
        cell.setdefault("position", {"x": 0, "y": 0})
        cell.setdefault("size", {"width": 72, "height": 72})
        attrs = cell.setdefault("attrs", {})
        attrs.setdefault("label", {})["text"] = label
        # La UI muestra alternativeLabel como nombre visible; si no se sobreescribe, hereda el de la
        # plantilla clonada (p.ej. "PRODUCTOS_TIP_NORESPONDE"). Se fija al label del plan.
        attrs["alternativeLabel"] = {"text": label}
        for port in cell.get("ports", {}).get("items", []):
            port["id"] = uid()
        return cell


def first_port(cell, group):
    return next(p["id"] for p in cell.get("ports", {}).get("items", []) if p.get("group") == group)


def first_source_port(cell):
    items = cell.get("ports", {}).get("items", [])
    for port in items:
        if port.get("group") == "out":
            return port["id"]
    # En componentes con puertos 'default' (HTTP éxito/error, etc.) el alias genérico "out" debe
    # significar el camino feliz: preferir category 'success' sobre el orden físico de los items.
    defaults = [p for p in items if p.get("group") == "default"]
    for port in defaults:
        if port.get("category") == "success":
            return port["id"]
    if defaults:
        return defaults[0]["id"]
    for port in items:
        if port.get("group") == "neutral":
            return port["id"]
    return None


def ensure_simple_out(cell):
    items = cell.setdefault("ports", {}).setdefault("items", [])
    if any(p.get("group") in ("out", "neutral", "default") for p in items):
        return
    width = cell.get("size", {}).get("width", 72)
    height = cell.get("size", {}).get("height", 72)
    items.append({"id": uid(), "group": "out", "args": {"x": width / 2, "y": height}})


def set_simple_ports(cell):
    in_id = None
    for port in cell.get("ports", {}).get("items", []):
        if port.get("group") == "in":
            in_id = port["id"]
            break
    width = cell.get("size", {}).get("width", 72)
    height = cell.get("size", {}).get("height", 72)
    cell["ports"] = {"items": [
        {"id": in_id or uid(), "group": "in"},
        {"id": uid(), "group": "out", "args": {"x": width / 2, "y": height}},
    ]}


def source_port_by_category(cell, category, index=0):
    matches = [p for p in cell.get("ports", {}).get("items", []) if p.get("category") == category]
    return matches[index]["id"]


def source_port_by_group(cell, group, index=0):
    matches = [p for p in cell.get("ports", {}).get("items", []) if p.get("group") == group]
    return matches[index]["id"]


def port_by_id(cell, port_id):
    return next(p for p in cell.get("ports", {}).get("items", []) if p.get("id") == port_id)


def flow_field(keyword, origin, field_type="dynamic", name=None, display_modules=None):
    return {
        "category": "flow_field",
        "displayModules": display_modules or [],
        "originComponent": origin,
        "isFlowField": True,
        "id": f"{keyword}_id",
        "name": name or keyword,
        "keyword": keyword,
        "type": field_type,
    }

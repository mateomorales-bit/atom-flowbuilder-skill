"""Patch de configuración para flujos EXISTENTES (real.json) sin tocar estructura ni posiciones.

Convierte una migración de entorno (pruebas ↔ producción) en un comando idempotente y auditable.
Cada regla sustituye SOLO en el contexto correcto (nunca números sueltos en texto libre):

  python3 builders/patch.py real.json real.prod.json \
    --set-var var_token=pat-na1-NUEVO \
    --bearer-header Authorization=@var_token \
    --raw-header token=@var_token \
    --map-object 2-55996319=2-27700347 \
    --map-assoc 176=297 \
    --replace-url qa.uatilumno.com=prod.ilumno.com

Reglas:
- --set-var K=V         : SaveField cuyo campo/variable sea K → value=V.
- --bearer-header K=@var: headers HTTP con key K → "Bearer {{flow_field.var}}" (sensible, dinámico).
- --raw-header K=@var   : headers HTTP con key K → "{{flow_field.var}}" SIN prefijo Bearer
                          (para downstreams tipo n8n; evita el bug 'Bearer Bearer').
- --set-header K=V      : headers HTTP con key K → valor literal V.
- --map-object A=B      : IDs de objeto en URLs de HTTP, solo en segmentos /objects/A y /associations/A.
- --map-assoc A=B       : associationTypeId==A en bodies de HTTP → B (parseando el JSON del body).
- --replace-url A=B     : sustitución solo dentro de urls de HTTP (data.url y optionalFields.url).

Imprime el conteo de reemplazos por regla y verifica que no cambió el número de celdas/links.
"""
import argparse
import json
import re
import sys
from pathlib import Path


def _pairs(values):
    out = []
    for item in values or []:
        if "=" not in item:
            raise SystemExit(f"Regla inválida (esperaba A=B): {item}")
        a, b = item.split("=", 1)
        out.append((a.strip(), b.strip()))
    return out


def _expand_at_var(value):
    if value.startswith("@"):
        return "{{flow_field.%s}}" % value[1:]
    return value


def _http_data(cell):
    attrs = cell.get("attrs") or {}
    http = attrs.get("http") or {}
    return http.get("data") or attrs.get("data") or {}


def _http_optional(cell):
    attrs = cell.get("attrs") or {}
    http = attrs.get("http") or {}
    return http.get("optionalFields") or {}


def _iter_http(cells):
    for cell in cells:
        if cell.get("type") == "app.HttpV2":
            yield cell


def patch_set_var(cells, keyword, value, counts):
    for cell in cells:
        if cell.get("type") != "app.SaveField":
            continue
        data = (cell.get("attrs") or {}).get("data") or {}
        field = data.get("currentVariableName") or data.get("field") or {}
        if isinstance(field, dict) and field.get("keyword") == keyword:
            data["value"] = value
            data["setField"] = True
            (cell["attrs"].setdefault("description", {}))["text"] = str(value)
            counts[f"set-var {keyword}"] += 1


def patch_header(cells, key, new_value, counts, rule):
    values = sorted(set(re.findall(r"\{\{\s*flow_field\.([A-Za-z0-9_áéíóúÁÉÍÓÚñÑ-]+)\s*\}\}", new_value)))
    for cell in _iter_http(cells):
        for header in _http_data(cell).get("headers") or []:
            if header.get("key") != key:
                continue
            header["value"] = new_value
            header["hasVariables"] = bool(values)
            header["isSensitive"] = True
            header["replaced"] = {"body": new_value, "values": values}
            counts[f"{rule} {key}"] += 1


def patch_map_object(cells, old, new, counts):
    pattern = re.compile(r"(/(?:objects|associations)(?:/default)?/)" + re.escape(old) + r"(?=[/?{]|$)")
    for cell in _iter_http(cells):
        data = _http_data(cell)
        optional = _http_optional(cell)
        for holder, key in ((data, "url"), (optional.get("url") or {}, "replaced"), (optional.get("url") or {}, "body")):
            if isinstance(holder.get(key), str):
                replaced, n = pattern.subn(r"\g<1>" + new, holder[key])
                if n:
                    holder[key] = replaced
                    counts[f"map-object {old}"] += n


def patch_map_assoc(cells, old, new, counts):
    def walk(node):
        n = 0
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "associationTypeId" and str(v) == str(old):
                    node[k] = type(v)(new) if isinstance(v, int) and str(new).isdigit() else new
                    n += 1
                else:
                    n += walk(v)
        elif isinstance(node, list):
            for item in node:
                n += walk(item)
        return n

    key_pattern = re.compile(r'("associationTypeId"\s*:\s*"?)' + re.escape(str(old)) + r'("?)')
    for cell in _iter_http(cells):
        data = _http_data(cell)
        body = data.get("body")
        if isinstance(body, (dict, list)):
            counts[f"map-assoc {old}"] += walk(body)
        elif isinstance(body, str) and body.strip():
            replaced, n = key_pattern.subn(r"\g<1>" + str(new) + r"\g<2>", body)
            if n:
                data["body"] = replaced
                counts[f"map-assoc {old}"] += n
        optional = _http_optional(cell)
        content = (optional.get("body") or {}).get("content")
        if isinstance(content, str) and content.strip():
            replaced, n = key_pattern.subn(r"\g<1>" + str(new) + r"\g<2>", content)
            if n:
                optional["body"]["content"] = replaced
                counts[f"map-assoc {old}"] += n


def patch_replace_url(cells, old, new, counts):
    for cell in _iter_http(cells):
        data = _http_data(cell)
        optional = _http_optional(cell)
        for holder, key in ((data, "url"), (optional.get("url") or {}, "replaced"), (optional.get("url") or {}, "body")):
            value = holder.get(key)
            if isinstance(value, str) and old in value:
                holder[key] = value.replace(old, new)
                counts[f"replace-url {old}"] += value.count(old)
        # también hosts/urls guardados en headers (p.ej. header 'url' de un webhook n8n)
        for header in data.get("headers") or []:
            value = header.get("value")
            if isinstance(value, str) and old in value:
                header["value"] = value.replace(old, new)
                replaced = header.get("replaced") or {}
                if isinstance(replaced.get("body"), str):
                    replaced["body"] = replaced["body"].replace(old, new)
                counts[f"replace-url {old}"] += value.count(old)


def main():
    parser = argparse.ArgumentParser(description="Aplica cambios de configuración a un real.json sin tocar la estructura.")
    parser.add_argument("in_json")
    parser.add_argument("out_json")
    parser.add_argument("--set-var", action="append", metavar="KEYWORD=VALOR")
    parser.add_argument("--bearer-header", action="append", metavar="KEY=@var|valor")
    parser.add_argument("--raw-header", action="append", metavar="KEY=@var|valor")
    parser.add_argument("--set-header", action="append", metavar="KEY=VALOR")
    parser.add_argument("--map-object", action="append", metavar="VIEJO=NUEVO")
    parser.add_argument("--map-assoc", action="append", metavar="VIEJO=NUEVO")
    parser.add_argument("--replace-url", action="append", metavar="VIEJO=NUEVO")
    args = parser.parse_args()

    payload = json.loads(Path(args.in_json).read_text(encoding="utf-8"))
    cells = payload.get("cells") or payload.get("graph", {}).get("cells") or []
    before_nodes = sum(1 for c in cells if not (c.get("source") and c.get("target")))
    before_links = len(cells) - before_nodes

    from collections import defaultdict
    counts = defaultdict(int)
    for k, v in _pairs(args.set_var):
        patch_set_var(cells, k, v, counts)
    for k, v in _pairs(args.bearer_header):
        patch_header(cells, k, f"Bearer {_expand_at_var(v)}", counts, "bearer-header")
    for k, v in _pairs(args.raw_header):
        patch_header(cells, k, _expand_at_var(v), counts, "raw-header")
    for k, v in _pairs(args.set_header):
        patch_header(cells, k, v, counts, "set-header")
    for old, new in _pairs(args.map_object):
        patch_map_object(cells, old, new, counts)
    for old, new in _pairs(args.map_assoc):
        patch_map_assoc(cells, old, new, counts)
    for old, new in _pairs(args.replace_url):
        patch_replace_url(cells, old, new, counts)

    after_nodes = sum(1 for c in cells if not (c.get("source") and c.get("target")))
    after_links = len(cells) - after_nodes
    if (before_nodes, before_links) != (after_nodes, after_links):
        raise SystemExit("ERROR: el patch cambió la estructura (celdas/links); abortado.")

    Path(args.out_json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK -> {args.out_json} ({after_nodes} celdas, {after_links} links, estructura intacta)")
    if not counts:
        print("ADVERTENCIA: ninguna regla hizo reemplazos.")
    for rule, n in sorted(counts.items()):
        print(f"  {rule}: {n} reemplazos")


if __name__ == "__main__":
    main()

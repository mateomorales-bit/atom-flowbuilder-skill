from .templates import cid, first_port, first_source_port, uid


def make_link(source, target, source_port=None):
    return {
        "id": uid(),
        "type": "app.Link",
        "version": "1",
        "cellId": cid(),
        "source": {"id": source["id"], "port": source_port or first_source_port(source), "magnet": "portButton"},
        "target": {"id": target["id"], "port": first_port(target, "in"), "magnet": "portBody"},
        "labels": [{"position": {"distance": 0.25}, "attrs": {"jump": {"data": {"repetitions": 0, "buttonChecked": False}}, "labelText": {"text": ""}}}],
        "z": -1,
        "attrs": {},
    }

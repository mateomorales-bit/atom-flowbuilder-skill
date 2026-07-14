"""Capa de variables de entorno del plan (`env`).

El plan puede declarar un bloque opcional:

    "env": {
      "active": "produccion",
      "profiles": {
        "pruebas":    {"var_token": "pat-na1-...", "obj_detalle": "2-5599...", "assoc_dp": 176},
        "produccion": {"var_token": "pat-na1-...", "obj_detalle": "2-2770...", "assoc_dp": 297}
      }
    }

Los nodos referencian `{{env.clave}}` en cualquier string (url, headers, body, value...).
Al compilar, se resuelven contra el perfil `active`. Migrar de entorno = cambiar UNA línea
(`"active"`) y recompilar. Si un flujo no define `env`, nada cambia (retrocompatible).
"""
import re


ENV_RE = re.compile(r"\{\{\s*env\.([A-Za-z0-9_-]+)\s*\}\}")


def env_profile(env):
    """Devuelve (nombre_perfil, dict_valores) o (None, {}) si no hay env."""
    if not env:
        return None, {}
    profiles = env.get("profiles") or {}
    active = env.get("active")
    if active not in profiles:
        raise ValueError(f"env.active='{active}' no existe en env.profiles {sorted(profiles)}")
    return active, profiles[active]


def resolve_env_strings(obj, values, missing=None):
    """Reemplaza {{env.X}} en todos los strings de una estructura JSON (in place cuando es dict/list).
    Si un string es EXACTAMENTE '{{env.X}}' y el valor no es string (p.ej. un entero), conserva el tipo."""
    missing = missing if missing is not None else set()

    def repl_string(s):
        exact = ENV_RE.fullmatch(s.strip())
        if exact:
            key = exact.group(1)
            if key in values:
                return values[key]
            missing.add(key)
            return s

        def sub(match):
            key = match.group(1)
            if key in values:
                return str(values[key])
            missing.add(key)
            return match.group(0)

        return ENV_RE.sub(sub, s)

    def walk(node):
        if isinstance(node, dict):
            for k, v in list(node.items()):
                node[k] = walk(v)
            return node
        if isinstance(node, list):
            return [walk(item) for item in node]
        if isinstance(node, str) and "{{" in node:
            return repl_string(node)
        return node

    return walk(obj), missing


def apply_env(payload, env):
    """Resuelve {{env.*}} en un real.json ya construido. Lanza error si quedan claves sin valor."""
    _, values = env_profile(env)
    if not values:
        return payload
    payload, missing = resolve_env_strings(payload, values)
    if missing:
        raise ValueError("Claves {{env.*}} sin valor en el perfil activo: " + ", ".join(sorted(missing)))
    return payload


def validate_env(plan):
    """Errores/warnings del bloque env para plan_validator."""
    errs, warns = [], []
    env = plan.get("env")
    used = set(ENV_RE.findall(__import__("json").dumps(plan, ensure_ascii=False)))
    if used and not env:
        errs.append("El plan usa {{env.*}} pero no declara bloque env: " + ", ".join(sorted(used)))
        return errs, warns
    if not env:
        return errs, warns
    profiles = env.get("profiles") or {}
    if not profiles:
        errs.append("env.profiles vacío")
        return errs, warns
    if env.get("active") not in profiles:
        errs.append(f"env.active='{env.get('active')}' no existe en profiles {sorted(profiles)}")
    all_keys = {k for p in profiles.values() for k in p}
    for name, profile in profiles.items():
        missing_keys = sorted(all_keys - set(profile))
        if missing_keys:
            warns.append(f"Perfil env '{name}' sin claves: {', '.join(missing_keys)}")
    unknown = sorted(used - all_keys)
    if unknown:
        errs.append("{{env.*}} referencia claves que no existen en ningún perfil: " + ", ".join(unknown))
    return errs, warns

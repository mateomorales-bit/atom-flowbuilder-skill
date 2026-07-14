# Entornos (pruebas ↔ producción) y migración de configuración

Todo lo que cambia entre entornos (tokens, hosts, IDs de objeto HubSpot, associationTypeIds, nombres de
propiedad) debe vivir en **UN** lugar, nunca disperso en 40 peticiones.

## Flujos NUEVOS: bloque `env` en el plan (recomendado)

```json
{
  "env": {
    "active": "pruebas",
    "profiles": {
      "pruebas":    {"var_token": "pat-na1-AAA", "url_api": "https://qa.host.com/api",  "obj_detalle": "2-5599...", "assoc_detalle_programa": 176},
      "produccion": {"var_token": "pat-na1-BBB", "url_api": "https://prod.host.com/api", "obj_detalle": "2-2770...", "assoc_detalle_programa": 297}
    }
  },
  "nodes": [...], "edges": [...]
}
```

- Los nodos referencian `{{env.clave}}` en cualquier string:
  `"url": "{{env.url_api}}/objects/{{env.obj_detalle}}/search"`,
  `"body": [{"associationTypeId": "{{env.assoc_detalle_programa}}"}]`.
- `assembler`/`edit_assembler` resuelven contra el perfil `active` al compilar. Si un string es EXACTAMENTE
  `"{{env.x}}"` y el valor del perfil es numérico, conserva el tipo (entero).
- **Migrar = cambiar `"active"` y recompilar.** El diff entre perfiles ES la lista de diferencias.
- `plan_validator` valida que toda clave `{{env.*}}` exista en los perfiles y que los perfiles tengan las
  mismas claves.
- El bloque es opcional y retrocompatible: sin `env`, nada cambia.
- Complemento: tokens también como variable de flujo (`save_field` de `var_token` con
  `"value": "{{env.var_token}}"`) + headers `{"key": "Authorization", "bearer": "@var_token"}` — así el
  token literal aparece UNA sola vez en todo el flujo.

## Flujos EXISTENTES: `builders/patch.py` (cirugía segura, sin tocar estructura)

```bash
python3 builders/patch.py real.json real.prod.json \
  --set-var var_token=pat-na1-NUEVO \
  --bearer-header Authorization=@var_token \
  --raw-header token=@var_token \
  --map-object 2-55996319=2-27700347 \
  --map-assoc 176=297 \
  --replace-url qa.uatilumno.com=prod.ilumno.com
```

- `--map-object` solo sustituye en segmentos `/objects/<id>` y `/associations[/default]/<id>` de URLs HTTP.
- `--map-assoc` solo toca claves `associationTypeId` (en bodies JSON o string).
- `--bearer-header` vs `--raw-header` = con/sin prefijo `Bearer` (evita el bug `Bearer Bearer`).
- Verifica al final que el número de celdas/links no cambió e imprime reemplazos por regla.
- Después correr `real_validator.py` y comparar contra el original (mismos errores preexistentes = OK).

## Recordatorios de migración HubSpot (aprendidos en UDI)

- Verificar que cada propiedad usada EXISTA en el portal destino (keys con espacios como `" ilu_name"` no
  guardan; propiedades inexistentes fallan silenciosamente).
- Los valores de listas desplegables pueden diferir entre portales (catálogos de pruebas vs producción).
- `associationTypeId` estándar (`3`, HUBSPOT_DEFINED) no cambia; los USER_DEFINED sí.

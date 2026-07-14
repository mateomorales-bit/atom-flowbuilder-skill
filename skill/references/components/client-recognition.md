# Reconocimiento de Cliente — `app.ClientRecognition`

Factory: `client_recognition`. Rol: **identificar si el contacto ya existe** en la plataforma. Tamaño
**72 × 72**.

## Params de la factory (flow_plan)

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |

## Salidas / puertos (para edges)

| alias `port` | etiqueta real | uso |
|---|---|---|
| `success` | "Sí" | el contacto existe/está identificado. |
| `failure` | "No" | contacto nuevo. |

Uso típico: rama "No" → crear contacto / pedir datos; rama "Sí" → continuar personalizado. La versión
HubSpot es `hubspot_client_recognition` (mismas salidas Sí/No).

## Estructura real

```
attrs.data.clientRecognitionFields = [ { optionalField:{ keyword:"first_name", name:"Nombre", ... } } ]
```

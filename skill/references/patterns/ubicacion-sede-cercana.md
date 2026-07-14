# Patrón: Ubicación → sede/sucursal más cercana

Pedir la ubicación del usuario y recomendarle automáticamente la **sede más cercana** (concesionario,
sucursal, punto de atención). Fuente: `Flujo ideal automotriz enterprise`.

## Estructura

```
[Mensaje] "Compárteme tu ubicación para encontrar la sede más cercana 📍"
        ▼
[Ubicación]  (app.Location, con lista de establishments y suggestBranchChecked:true)
   ├─ Recibida (success) ─► [Mensaje] con la sede sugerida y sus datos ({{...sucursal...}})
   ├─ No recibida (failure) ─► [Mensaje] pedir de nuevo / menú manual de sedes
   └─ Sin respuesta 15 min (no_answer) ─► recupero / tipificación
```

## Cómo configurar `establishments`

Cada sede es un objeto:
```json
{ "name": "Sede Norte",
  "latitude": 4.711, "longitude": -74.072,
  "address": "Cra 7 #100, Bogotá",
  "message": { "content": "Dirección: Cra 7 #100, Bogotá\nTeléfono: 601 123 4567\nHorario: L-V 8am-6pm", "values": [] } }
```
El componente calcula la más cercana a la ubicación del usuario y la sugiere (con su `message.content`).

## Qué guarda (real vs skill)

- **En los flujos reales** guarda en **campos de contacto** (`predefinedField`): `custom_latitud`,
  `custom_longitud` y `sucursal` (la sede elegida/sugerida). Reutilizables como `{{client.sucursal}}`.
- **La factory de la skill** guarda hoy en `flow_field`: `var_latitud`, `var_longitud`, `var_sede_cercana`.
  Ambos funcionan; si el cliente quiere persistir la sucursal en el perfil, usar campos de contacto
  (registrado como gap en `components/location.md`).

## Salidas (recordatorio)

`success`="Recibida" · `failure`="No recibida" · `no_answer`="Sin respuesta 15 minutos" (period 15 min).
Todas deben conectarse.

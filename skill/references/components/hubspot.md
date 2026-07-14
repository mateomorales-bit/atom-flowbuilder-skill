# HubSpot — `app.HubspotCreateContact` / `app.HubspotClientRecognition`

Factories: `hubspot_create_contact`, `hubspot_client_recognition`. Integración nativa con HubSpot.
Tamaño **72 × 72**.

## `hubspot_client_recognition`

Verifica si el contacto existe en HubSpot. Params: `{ label }`. Salidas `success`→"Sí", `failure`→"No"
(igual que `client_recognition`).

## `hubspot_create_contact`

Crea un contacto en HubSpot. Params: `{ label }`. Salida única (`port:"out"`).
Estructura: `attrs.data.mappings = []` (mapeo de campos → propiedades HubSpot).

## Patrón

`hubspot_client_recognition` — "No" → `hubspot_create_contact` → continuar; "Sí" → continuar directo.

## No implementados (F5)

- `HubspotCreateDeal` (crear negocio) y `HubspotLifecycleStage` (etapa ciclo de vida) están documentados en
  `flowbuilder/` pero **no** tienen factory. Registrar si se requieren.

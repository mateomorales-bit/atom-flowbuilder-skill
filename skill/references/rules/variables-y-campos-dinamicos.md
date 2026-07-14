# Variables y campos dinámicos

Cómo la skill maneja datos dinámicos. **Lo más importante:** no basta con escribir `{{...}}` en el texto;
el componente debe declarar los keywords en su array `values[]` para que la variable **se resuelva**.

## Tres espacios de nombres

| Sintaxis | Qué es | Origen |
|---|---|---|
| `{{client.KEYWORD}}` | **Campo de información del contacto** (perfil, persiste). Personalizados = `custom_*`. | perfil / CRM / SaveField sobre campo de contacto |
| `{{flow_field.KEYWORD}}` | **Variable de flujo** (vive durante la ejecución). | SaveField, Formatter, HTTP, Evaluate, Location |
| `{{sistema}}` | Campos de sistema/conversación/agente/CTWA/llamada | plataforma (ej. `{{nombre}}`, `{{primer_mensaje}}`, `{{agente_correo}}`, `{{titulo_anuncio}}`) |

Categorías de sistema disponibles (ver `flowbuilder/rules/parametros.md`): Campos de Sistema, Campos de
Información, Propiedades de CRM (HubSpot/Salesforce), Información del Agente, Propiedades de la Conversación,
Facebook CTWA, Propiedades de la Llamada.

## Sintaxis

- Doble llave, **sin espacios internos**: `{{nombre}}` ✅ · `{{ nombre }}` ❌.
- Si el campo está vacío, se renderiza como string vacío `""`.
- Variables de Agente y Llamada **solo tienen valor después** del evento (asignación / fin de llamada).

## Convención `var_` de la skill

- En los flujos reales **no** hay prefijo `var_` (las variables son keyword plano: `api_key`, `ra_id`).
- **En la skill, las variables de flujo usan prefijo `var_`** (decisión del usuario) para no confundirlas
  con campos de información. Se referencian igual: `{{flow_field.var_api_key}}`.
- Una variable se **crea una sola vez** y se reutiliza en todo el flujo.

## El array `values[]` (mecanismo clave)

Cuando un texto usa `{{flow_field.x}}` / `{{client.x}}`, el componente lista esos keywords (SIN prefijo)
en un array paralelo:

| Componente | dónde va | ¿la factory lo llena solo? |
|---|---|---|
| Message | `attrs.description.values` | **Sí** (`_placeholder_values(text)`) |
| Formatter | `attrs.data.prompt.values` | **Sí**; también puedes pasar `values` explícito |
| HTTP | `attrs.http.optionalFields.url/body.values` | Sí (sobre url y body) |

## Orígenes de una variable de flujo (`originComponent`)

| Origen | factory | dónde queda |
|---|---|---|
| Guardar campo | `save_field` | `currentVariableName` (con o sin `value` fijo) |
| Formatear | `formatter_text` / `formatter_image` | `fieldOption` (texto resultante) |
| HTTP | `http_v2` `fields_to_save` | `fieldsToSave[].dynamicField` (parte de la respuesta) |
| Evaluar | `evaluate_message_body` `save_to` | guarda el texto bruto del usuario |
| Ubicación | `location` | `var_latitud`, `var_longitud`, `var_sede_cercana` |

## Prompts de campos de información (sí, desde el flujo)

Un **campo de información** (contact field) puede llevar una **descripción/instrucción** que actúa como su
**prompt**: le dice a la IA qué extraer y en qué formato. Se define desde el flujo en:

- **`smarton_save_fields`** → cada `fields[].prompt` va a `fieldOptions[].optionalField.description`.
  Ej.: email → "Correo con formato usuario@dominio.TLD; sin espacios ni caracteres inválidos."
- **`save_field`** → param `description` (se guarda en `currentVariableName.description`).
- **`http_v2` / `formatter`** → el campo destino puede llevar su descripción.

Cómo debería ser el prompt del campo: **específico y con formato esperado** (ej. "solo dígitos, con
indicativo de país"), breve, y con un ejemplo si ayuda. Es lo que mejora la extracción y validación.

**Regla var_ vs campo de información:** la skill decide el tipo por el prefijo del keyword —
`var_...` → variable de flujo; `custom_...` (o campos de sistema como `full_name`) → **campo de información**
que se crea al importar. Aplica en `save_field` (param `description`), `formatter_text`/`formatter_image`
(param `output_description`) y en los `fields` de los Smartons. Ej.: el número de documento extraído por OCR
se guarda en `custom_numero_documento` (campo de información), mientras la imagen base64 va en `var_documento_img`
(variable).

## Identificación por `id` en el JSON (verdad de los flujos reales)

Cada objeto de campo lleva un `id`, y **el formato del `id` dice de dónde sale**:

| Tipo | `category` | `id` en el JSON | ¿De dónde sale? |
|---|---|---|---|
| **Campo de información personalizado** | `predefined_field` | **ID Firestore ~20 chars** (ej. `VkDNwMoK3rqPPaKAlDhZ`) | del **catálogo de campos de la cuenta** (existe ya) |
| **Campo de sistema** (`first_name`, `email`, `phone`, `last_name`) | `variable` (`isSystem:true`) | **`<20chars>_sys`** (ej. `a6lJWQJZ3Ein0iEkGQ8F_sys`) | campo de sistema de la plataforma |
| **Variable de flujo** (`var_`) | `flow_field` (`isFlowField:true`) | **UUID** (ej. `76aacb03-50a1-4aaf-9ef4-bc970c44743b`) | **generado al vuelo** (no viene de catálogo) |

**Conclusión:** los **campos de información persistentes** (custom y de sistema) **sí salen de un `id` real**
del catálogo de la cuenta (Firestore / `_sys`); las **variables de flujo** usan un **UUID generado**, no un
catálogo. La skill usa placeholders (`{keyword}_pf` / `{keyword}_sys` / `{keyword}_id`) por defecto → los campos
personalizados se crean nuevos al importar.

**Enlazar a un campo existente (si el solicitante da el `id`):** pasar el `id` real en el plan y se coloca:
- Smartons: dentro de cada `fields[]` → `"id": "<idReal>"`.
- `save_field` → `"field_id": "<idReal>"`.
- `formatter_text`/`formatter_image` → `"output_id": "<idReal>"`.
Ver la regla completa (preguntar nuevo vs existente) en `rules/reglas-generales.md`.

## Estandarización de credenciales (APIs)

Crea al inicio del flujo las claves/URLs como variables (`var_api_key`, `var_base_url`, `var_username`,
`var_bearer`) con `save_field`, y reutilízalas en toda petición. Permite cambiar pruebas→producción
tocando una sola variable. Ver `components/http-v2.md`.

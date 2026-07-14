# Smarton de Guardado de Campos — `app.Smarton` (type `saveFields`)

Factory: `smarton_save_fields`. Rol: **recolectar datos del usuario de forma conversacional** (con IA),
validando y con reintentos. Tamaño **72 × 72**. Es la mejor forma de pedir nombre/correo/teléfono/etc.
(mejor que encadenar mensaje→guardar campo).

Úsalo especialmente cuando hay **preguntas consecutivas de captura**: documento, ciudad, ingresos, placa,
modelo, fecha, correo, teléfono, sede, etc. Si el objetivo es guiar al usuario con información de productos,
opciones o FAQs, usa `smarton_generic` con `fields` en lugar de este modo.

## Params de la factory (flow_plan)

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `fields` | sí | [obj] | campos a capturar (ver abajo). |
| `structure` | no | str | **configuración de conversación**: saludo, aviso previo, cómo redirigir (default incluido). |
| `tone` | no | str | reglas de tono (default incluido; personaliza con `{{client.first_name}}`). |
| `validate_previous` | no | bool | **Validar campos guardados previamente** (default `true`): no re-pregunta lo que ya existe. |
| `retries` | no | int | reintentos (default 3). |
| `no_answer_minutes` | no | int | **tiempo** de la rama Sin respuesta (default 20). Siempre debe llevar tiempo. |
| `no_answer_period` | no | str | **periodo**: `"minutos"` (default) u `"horas"`. |

> **Importante (timeout):** el tiempo de espera se activa **con tiempo + periodo**, no vacío. Vive en el
> puerto `no_answer` como `attrs.data.period{time,label}` + `finalTime` (minutos), igual que el Smarton
> genérico. Ej.: `no_answer_minutes: 30, no_answer_period: "minutos"`.

Cada `field`:
```json
{ "keyword": "email", "name": "Correo", "required": true, "system": true,
  "prompt": "Correo con formato usuario@dominio.TLD (TLD válido); sin espacios ni caracteres inválidos.",
  "reserved": ["email","correo","mail"] }
```
- `prompt` = **la descripción/instrucción del campo de información** (qué extraer y en qué formato). Es el
  "prompt del campo" (ver `rules/variables-y-campos-dinamicos.md`).
- `required` = **campo obligatorio** (`true`) u **opcional** (`false`).
- `system` = campo de sistema del contacto (`full_name`, `email`, `phone`, `first_name`, `last_name`). Si es
  `false`, se crea como campo de información personalizado (`custom_...`).

## Salidas / puertos (para edges)

| alias `port` | etiqueta real | uso |
|---|---|---|
| `success` | "Guardado exitoso" | datos capturados → continuar. |
| `failure` | "Error de contexto" | no se pudo → cierre/alternativa. |
| `no_answer` | "Sin Respuesta N minutos" | inactividad → recupero. |

## Estructura real (evidencia)

```
attrs.data.type = "saveFields"
attrs.data.commonCfg = { responseConfig:{ structure:{body,values}, tone:{body,values} },
                         retries, fieldOptions:[{required, optionalField:{keyword,name,description,...}}], stages:[] }
attrs.data.saveFieldsModeCfg = { validatePreviouslyStoredFields: bool }
attrs.data.no_answer = { period, label, finalTime }
```

## Buenas prácticas

- Pide **un dato a la vez** (lo maneja el modelo con la config de conversación).
- Da instrucciones de formato claras en el `prompt` de cada campo (ej. email con TLD válido).
- Usa `validate_previous:true` para no re-preguntar datos ya conocidos.
- Marca como **opcionales** los campos no imprescindibles para no frenar la conversación.

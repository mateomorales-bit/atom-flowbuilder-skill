# Formatear — `app.Formatter`

Factories: `formatter_text`, `formatter_image`. Rol: **LLM para transformar/limpiar/generar** texto, o
extraer datos de imágenes (OCR, modelo Nano Banana). Tamaño **72 × 72**. Salida única (`port:"out"`).

## Params por factory (flow_plan)

**`formatter_text`**

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `output_field` | sí | str | keyword destino. `var_...` → variable de flujo; `custom_...`/sistema → **campo de información** (se crea al importar). |
| `prompt` | sí | str | instrucción para la IA. Puede usar `{{flow_field.x}}`. |
| `values` | no | [str] | keywords usados en el prompt (sin prefijo). Si se omite, se autoderivan del prompt. |
| `output_description` | no | str | prompt/descripción del campo destino cuando es campo de información (ej. "solo dígitos"). |

**`formatter_image`**

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `image_field` | sí | str | keyword de la variable multimedia con la imagen — **debe ser el mismo keyword** que el `media_field` del `evaluate_multimedia` que la capturó (ej. `var_diploma`). La factory lo referencia con id UUID y nombre consistente para que la UI lo reconozca (una sola entrada, no duplicada). |
| `output_field` | sí | str | keyword de la variable destino con el texto extraído. |
| `prompt` | sí | str | instrucción de extracción. |

## Buenas prácticas (críticas)

- **Siempre da un ejemplo entrada→salida en el prompt** y usa saltos de línea. Ej.:
  ```
  ---variables---
  listado: {{flow_field.var_listado_json}}
  ----
  Devuelve una lista numerada y agrega "Otro" al final. Solo el listado, sin texto extra.
  Ejemplo:
  1. Administración de Empresas
  2. Sociología
  3. Otro
  ```
- **Sé imperativo:** "Devuelve ÚNICAMENTE el número, sin saludos". Evita que la IA agregue comentarios.
- **Salida única = un solo string.** Para separar varios datos (Nombre + ID de una cédula),
  **encadena** formatters: uno extrae todo, los siguientes segmentan. Patrón real: `Formatter → Formatter`
  (54 apariciones).
- **Limpieza tras HTTP:** muy común encontrar un formatter después de guardar respuestas de una API
  (formatear montos, fechas, normalizar texto).
- **Cálculos:** el formatter es un LLM, puede calcular. Ej. edad a partir del año de nacimiento:
  ```
  Del año de nacimiento {{flow_field.var_anio_nacimiento}}, calcula la edad restando de 2026.
  Devuelve ÚNICAMENTE el número, sin texto.
  Ejemplo:  Entrada: 2004  →  Salida: 22
  ```
  La factory autoderiva los keywords usados en `values`; puedes pasarlos explícitamente si quieres fijarlos.
- **Mensajes de recupero personalizados:** genera el texto usando lo guardado en campos de información
  (nombre, programa de interés…). Ver `patterns/recupero-sin-respuesta.md`.

## Estructura real (evidencia)

```
attrs.data.contentType = "text" | "image"
attrs.data.fieldOption = flow_field(output_field, origin:"formatter")   // variable destino
attrs.data.imageField  = flow_field(image_field, ...)                   // solo image
attrs.data.prompt = { body: <prompt>, values: [keywords] }             // values = variables del prompt
```

## Gaps de la factory (F5)

- Soportar configuraciones avanzadas del Formatter que existan en flujos reales nuevos y no estén cubiertas
  por `formatter_text` / `formatter_image`.

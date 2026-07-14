# Petición HTTP — `app.HttpV2`

Factory: `http_v2`. Rol: llamar a una API externa, guardar partes de la respuesta en variables y enrutar
por éxito/error. Tamaño **72 × 72**. **Siempre debe tener conectada la salida de error.**

## Params de la factory (flow_plan)

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `method` | sí | str | `GET`/`POST`/`PUT`/`DELETE`/`PATCH`. |
| `url` | sí | str | endpoint. Soporta `{{flow_field.x}}` / `{{client.x}}`. |
| `headers` | no | [obj] | lista de headers (ver forma abajo). Auth vía header. |
| `body` | no | obj/array/str | payload. **Pasar como objeto/array JSON real**, no string escapado. |
| `fields_to_save` | no | [obj] | `{response_key, field}` — guarda parte de la respuesta en una variable. |

### Headers: forma COMPACTA (recomendada — la factory expande todo lo demás)

```json
{ "key": "Content-Type", "value": "application/json" }
{ "key": "Authorization", "bearer": "@var_token" }   // → "Bearer {{flow_field.var_token}}", sensible
{ "key": "token", "value": "@var_token" }            // → "{{flow_field.var_token}}" SIN Bearer (downstream n8n)
```

- `@nombre` = azúcar para `{{flow_field.nombre}}`.
- **`bearer:` vs `value:` codifica la diferencia** entre "auth con prefijo Bearer" y "token crudo"; usar
  siempre la correcta evita el bug `Bearer Bearer` en migraciones.
- `isSensitive`/`hasVariables`/`replaced` los calcula la factory (sensible automático si el key parece
  auth/token/secret o si el valor tiene variables). Se puede forzar con `"sensitive": true/false`.
- La forma física completa (con `replaced`) también se acepta y se respeta tal cual.

### Variables de entorno `{{env.*}}`

Si el flujo tiene URLs/IDs que cambian entre pruebas y producción, usa el bloque `env` del plan y referencia
`{{env.clave}}` en url/headers/body. Ver `rules/entornos-y-migracion.md`.

## Salidas / puertos (para edges)

| alias `port` | etiqueta real | uso |
|---|---|---|
| `success` | "Éxito" | happy path. |
| `failure` | "Error" | **obligatorio conectar.** 3 opciones: (a) mensaje de error → tipificación; (b) mensaje de error → salto de reintento; (c) asignar a asesor. |

## Reglas de negocio (fuente: flujos reales + tu guía)

- **Auth por header, nunca nativa.** En el 100% de los flujos reales `authConfig.type = "NONE"`. La
  autorización va en un header: `Authorization: Bearer {{flow_field.api_key}}` (o
  `{{client.custom_bearer_token}}`). Marca el header como `isSensitive:true`.
- **Estandariza claves API como variables desde el inicio.** Crea `var_api_key`, `var_base_url`,
  `var_username`, etc. una sola vez (con `save_field`) y reutilízalas en TODA petición. Así cambiar de
  ambiente pruebas→producción es tocar una variable. (En Finandina `api_key` se usa 87 veces.)
- **Body como objeto JSON real** cuando hay cuerpo (`config.body` se activa solo). Puede anidar objetos y
  arrays, con `{{...}}` embebidos: `"value": "{{client.custom_id_contacto}}"`.
- **Guardar respuestas** con `fields_to_save`: `response_key` es un path tipo `results.0.id`,
  `data.result.email`, `total`. Cada uno crea/actualiza una variable `flow_field`
  (`originComponent:"http"`) reutilizable después (en otra HTTP, un mensaje, un condicional).
- **Rama de error empática:** la salida `failure` debe ir primero a un mensaje humano, no a un texto técnico
  tipo "Error de API". Luego: reintento por `Jump`, cierre con tipificación si ya no se puede continuar, o
  asignación a asesor. Ejemplos de copy:
  - "Estoy teniendo problemas para validar esta información en este momento. Te conectaré con un asesor."
  - "No pude confirmar el dato ahora. Intentemos nuevamente para no dejar tu solicitud incompleta."

## Buenas prácticas

- Tras guardar respuestas suele ir un `formatter_text` para limpiar/formatear el dato (ej. montos).
- Acompaña la HTTP con una **Nota** al lado cuando el nombre no deja claro qué hace (patrón real).
- URLs base y claves repetidas → variables `var_`, no literales repetidos.

## Estructura real (evidencia)

```
attrs.config = { auth:false, body, headers, handleSave, handleResponse:true }   // TODAS las llaves
attrs.http.authConfig = { type:"NONE", enabled:false }
attrs.http.data = { method, url, body(OBJETO), headers[],
                    responseConditions:[{id:"success",range:"200-299",hasRangeError:false,...},
                                        {id:"failure",range:"400-599",...}] }
attrs.http.optionalFields = { url:{replaced,values}, body:{replaced:"",content,values:[]} }
attrs.http.fieldsToSave[] = { responseKey, dynamicField(flow_field), optionalField:null,
                              fieldType:"dynamic", nameError:false, isFocus:false }
```
⚠️ Este formato está alineado 1:1 con un HTTP creado a mano en ATOM (validado en plataforma): si falta
`config.handleResponse`/`auth` o los `id`/`hasRangeError` de responseConditions, la ejecución falla.

## Gaps de la factory (F5)

- No genera `responseConditions`/manejo de códigos configurable más allá de success 200-299 / failure.
- `fields_to_save` no soporta mapear a campos predefinidos de la plataforma (`optionalField`), solo a
  `flow_field`. Suficiente para la mayoría de casos.

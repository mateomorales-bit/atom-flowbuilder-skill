# Mensaje — `app.Message`

Factories: `message_text`, `message_buttons`, `message_dynamic_buttons`, `message_carousel`.
Rol: enviar contenido saliente. **Tamaño: 400 × altura variable** (según longitud del texto; la factory la
calcula). Única salida de flujo: puerto `out` en el **borde inferior centrado** (`x:190, y:height`).

## Params por factory (flow_plan)

**`message_text`**

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible (≤30, único). |
| `text` | sí | str | cuerpo. Soporta Markdown WhatsApp y `{{flow_field.x}}` / `{{client.x}}`. |
| `image_url` | no | str | adjunta imagen: URL fija o `{{flow_field.var_url_imagen}}` (imagen generada por formatter). |

**`message_buttons`** — igual que `message_text` (incluido `image_url`) +

| key | req | tipo | descripción |
|---|---|---|---|
| `buttons` | sí | [str] | 1–10 botones de respuesta rápida. **Texto ≤ 20 caracteres cada uno.** |

**`message_dynamic_buttons`** — igual que `message_text` +

| key | req | tipo | descripción |
|---|---|---|---|
| `field` | sí | str | keyword de la variable con las opciones **separadas por coma** (`opción 1, opción 2, …`). Cada opción → un botón. Suele generarla un `formatter_text`. |

**`message_carousel`**

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `header` | sí | str | texto común (cabecera) del carrusel. |
| `cards` | sí | [obj] | 2–10 tarjetas: `{description, image_url, buttons?: [{text, value}], file_name?, size?}`. `description` ≤160 chars; 1–2 botones por tarjeta, texto ≤20; `value` con prefijo `N_` (índice de tarjeta) para evaluar después. Legacy: `button_text`/`button_value`. |

## Salidas / puertos (para edges)

- **Salida de flujo: siempre una sola**, alias `port:"out"`. Aunque el mensaje tenga botones, los botones
  **no** son puertos de flujo — son visuales (`neutral`/`menu`).
- **Para bifurcar por botones** conecta `message → evaluate_buttons` con los mismos textos de botón.
  Patrón real dominante: `Message [out] → Evaluate` (263 apariciones).

## Reglas y límites (Meta / plataforma)

- Cuerpo texto interactivo: **≤ 1.024 caracteres**.
- Botones: 1–3 = botones estándar; 4–10 = menú de lista. **Texto de botón ≤ 20 caracteres** (regla dura;
  `plan_validator.py` avisa si se supera). El texto de botón de carrusel es ≤ 25.
- **Carrusel:** 2–10 cards. Multimedia obligatoria por card (imagen PNG/JPG ≤5MB o video MP4 ≤16MB).
  **Regla de herencia:** el tipo de media y la cantidad de botones de la **primera card** se replican en
  todas. 1–2 botones de respuesta rápida por card, texto ≤25. No admite botones URL/teléfono.
- Multimedia simple: imagen ≤5MB, video ≤16MB, PDF ≤100MB.

## Buenas prácticas

- Usa saltos de línea y formato WhatsApp (`*negrita*`, `_cursiva_`) para legibilidad.
- Ortografía y tono cuidados: es texto que ve el usuario final.
- Si el texto usa variables, verifica que existan (creadas antes en el flujo).

## Estructura real (evidencia)

- Texto en `attrs.data.info.text`; copia en `attrs.description.text`.
- **Variables:** `attrs.description.values = [keywords]` (sin prefijo) — la factory lo llena automáticamente
  con `_placeholder_values(text)`. Esto es lo que hace la variable *realmente* dinámica.
- `attrs.data.info.buttonsCheck:true` + `buttons:[...]` cuando hay botones; puertos `neutral` por botón.
- Carrusel: `info.carouselConfig{buttonsPerCard, mediaType}`, `info.carouselHeader`, `info.carouselCards[]`.
- Salida: `ports.items` con `group:"out", args:{x:190, y:height}`.

## Patrón: evaluar botones de carrusel

Los botones de todas las tarjetas emiten su `value` (ej. `1_basico`, `2_pro`). Después del carrusel conecta
un `evaluate_buttons` cuyo `values` = TODOS los values de todas las tarjetas, en orden de tarjeta.

## Gaps de la factory (F5 — registrar, no ejecutar)

- `message_carousel` usa `mime:image/jpeg` fijo; falta soporte de video.
- Límite de 1.024 chars del cuerpo no se valida (candidato a `plan_validator`).

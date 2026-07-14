# Evaluar Respuesta — `app.Evaluate`

Factories: `evaluate_message_body`, `evaluate_buttons`, `evaluate_multimedia`, `evaluate_permissions`.
Rol: **enrutar el flujo según la última respuesta del usuario**. Tamaño **72 × 72**. Es el componente que
bifurca tras un `Mensaje` (con o sin botones). Guarda siempre el **texto bruto** (no lo transforma).

## Cuándo usar cada variante

- **`evaluate_buttons`** — cuando el mensaje anterior tenía **botones** (fijos o dinámicos). Autodetecta
  y crea una rama por opción. Es el caso más común (`Message → Evaluate`).
- **`evaluate_message_body`** — cuando el usuario escribe **texto libre** y hay que clasificar por
  comparador (contiene / igual a / regex…) o por "Magia de Atom" (IA).
- **`evaluate_multimedia`** — cuando se espera que el usuario **envíe un archivo** (imagen/documento) para
  guardarlo en una variable (ej. foto de cédula → luego `formatter_image`).

## Params por factory (flow_plan)

**`evaluate_buttons`**

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `values` | sí | [str] | textos de botón EXACTOS del mensaje previo (crea 1 rama por valor). |

**`evaluate_message_body`**

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `branches` | sí | [obj] | `{value, operator?, text?}`. `operator` ej. `contains`/`equal_to`; `text` es la etiqueta ("contiene", "es igual que"). |
| `save_to` | no | str | keyword de variable donde guardar el texto bruto (`var_...`). |

**`evaluate_multimedia`**

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `media_field` | sí | str | keyword de la variable multimedia donde se guarda el archivo (**empieza con `var_`**). El `fieldName` = keyword (para que se vea como variable y no se duplique). |
| `encoding` | no | str | `"base64"` (analizar imagen / enviar por HTTP) o `"url"` (guardar solo la URL del archivo). Default `base64`. |
| `no_answer_minutes` | no | int | timeout de la rama Sin respuesta (default 30). |

**`evaluate_permissions`** — evaluar si el usuario autoriza que lo llamen (tras `call_permission` = "No tiene permiso").

| key | req | tipo | descripción |
|---|---|---|---|
| `label` | sí | str | nombre visible. |
| `no_answer_minutes` | no | int | timeout (default 30). |

Salidas: `port:"out"` idx 0 = **Permitir llamadas** (→ `calls`), idx 1 = **No en este momento** (→ asesor), `other`, `no_answer`.

## Salidas / puertos (para edges)

Cada variante genera, además de las ramas propias, **siempre `Otro` y `Sin respuesta`**:

| variante | ramas propias (alias `port`, `port_index`) | fallback |
|---|---|---|
| `evaluate_buttons` | `port:"button"`, `port_index` = i (orden de `values`) | `port:"other"` ("Otro"), `port:"no_answer"` ("Sin respuesta 30 minutos") |
| `evaluate_message_body` | `port:"message_body"`, `port_index` = i (orden de `branches`) | `port:"other"`, `port:"no_answer"` |
| `evaluate_multimedia` | `port:"multimedia"` (recibida) | `port:"other"` (no recibida), `port:"no_answer"` |

- **TODAS las salidas deben conectarse** (regla de negocio). `Otro` = fallback inmediato para input no
  reconocido; `Sin respuesta` = recupero por inactividad (NO confundir: son cosas distintas).
- Etiquetas de tiempo reales configurables: "30 minutos", "1 horas", "2 horas".
- **Timeout:** todas las variantes aceptan `no_answer_minutes` (tiempo) y `no_answer_period`
  (`minutos`/`horas`). El tiempo se emite en el puerto como `attrs.data.period{time,label}` + `finalTime`
  (en minutos) — así se ve el tiempo, no vacío.
- Si la rama `Sin respuesta` está activa, **siempre** debe existir tiempo y periodo tanto en el label como
  en la data del componente/puerto. No dejes labels como "15 horas" con data de 30 minutos; label,
  `period.time`, `period.label` y `finalTime` deben coincidir.
- La salida `no_answer` no debe ir directo a una tipificación salvo abandono final justificado. Como estándar,
  va primero a un bloque de recupero según el punto del funnel.

## Buenas prácticas / errores comunes

- No asumas que `Otro` captura la inactividad — para eso está `no_answer`.
- `values` de `evaluate_buttons` deben coincidir **carácter por carácter** con los botones del mensaje.
- La rama `no_answer` normalmente va a un **salto de recupero** (patrón `no_answer → Jump`).

## Estructura real (evidencia)

- Puertos de salida a `y:180`, distribuidos horizontalmente. `category` del puerto: `button` /
  `message_body` / `multimedia` / `other` / `no_answer`.
- `attrs.data.branches[]` describe cada rama (`selectedOption`, comparador).
- Guardar respuesta: `attrs.data.isVariableChecked:true` + `currentVariableName` (flow_field).

## Gaps de la factory

- ✅ Paso horizontal entre puertos = **135px** (F6, alineado con los flujos reales).
- Pendiente: ampliar validación física post-compilación para detectar labels de timeout que no coincidan
  con `attrs.data.period`.

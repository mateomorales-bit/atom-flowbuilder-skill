# Formato de texto en WhatsApp

WhatsApp **no** renderiza HTML ni Markdown web (`##`, tablas, `[texto](url)`). Todo texto que se envíe
(Mensaje, Formatter, Smarton) debe limitarse a la sintaxis del canal, o los símbolos salen crudos.

## Sintaxis soportada

| Estilo | Sintaxis | Uso |
|---|---|---|
| Negrita | `*texto*` (UN asterisco) | datos críticos: nombres, montos, fechas, horas |
| Cursiva | `_texto_` | tono suave/formal: despedidas, aclaraciones |
| Tachado | `~texto~` | precio anterior antes de un descuento |
| Monoespacio | ` ```texto``` ` | códigos, guías, contraseñas (fácil de copiar) |

- Listas con guion (`- item`) o numeradas (`1. item`).
- Saltos de línea reales `\n` para legibilidad (recomendado, sobre todo en Formatters).

## Negrita: UN solo asterisco

WhatsApp interpreta la negrita con **un** asterisco (`*negrita*`), **no con dos** (`**negrita**` sale con los
asteriscos crudos). Escribe siempre con un asterisco. La skill además normaliza `**x**` → `*x*` en mensajes,
prompts de Smarton y de Formatter (`_wa_bold`).

## Prohibido

- Encabezados `##`/`===`, tablas, enlaces Markdown `[t](url)` o HTML.
- Las URLs van en **texto plano y en línea propia** (así el backend las separa como multimedia; ver
  `flowbuilder/rules/separacion-urls-multimedia.md`).
- No anidar negrita+cursiva+tachado en la misma frase (renderiza mal).

## En prompts de Smarton/Formatter

Incluir una instrucción explícita de responder con formato WhatsApp y poner cada URL en su propia línea.
Cuidar ortografía y tono: es texto que ve el usuario final (en revisiones, revisar ortografía además de la
estructura).

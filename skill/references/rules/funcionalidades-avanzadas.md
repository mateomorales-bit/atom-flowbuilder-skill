# Funcionalidades avanzadas (de las Notas de "Cosas a analizar")

Detalles poco frecuentes pero activos, extraídos de las notas explicativas del flujo `Cosas a analizar`.

## Botones dinámicos en Mensaje

Para `message_dynamic_buttons`: la variable/campo referenciada debe contener las opciones **separadas por
coma**: `opción 1, opción 2, opción 3`. Cada opción separada por coma se convierte en un botón.
Típicamente esa variable la genera un `formatter_text` (ej. arma la lista desde una respuesta HTTP).

## Evaluar respuesta dinámico tras botones

Si un Mensaje (con botones fijos o dinámicos) va seguido de un `evaluate_buttons`, las opciones de
evaluación se generan **a partir de los botones del mensaje** — los textos deben coincidir. Con botones
dinámicos, las ramas se reconocen automáticamente.

## Guardar campo vs Evaluar

- Si dejas un **`save_field` después de un Mensaje**, lo que responda el cliente se guarda en ese
  campo/variable. Úsalo cuando **solo** necesitas almacenar la respuesta.
- Usa **`evaluate`** cuando necesitas **analizar/bifurcar** según la respuesta.

## Condicionales AND / OR

Un condicional puede combinar varias condiciones con **AND** (todas) u **OR** (al menos una) en una misma
rama. (La factory actual no lo soporta — gap F5.)

## Multimedia: base64 vs URL

- **Guardar en base64**: útil para **analizar la imagen** (Formatter imagen) o **enviarla por HTTP**.
- **URL de multimedia**: útil para **enviar por HTTP** (referencia liviana).
Se elige al configurar el `evaluate_multimedia` (`multimediaCast.encoding`).

## Smartons avanzados (referencia; hoy la skill solo hace `generic`)

- **Genérico (avanzado)**: modelo *Gemini 3.1 Flash-Lite*; mensajes interactivos (carrusel/botones/imagen)
  que la IA decide cuándo enviar según el prompt; base de conocimiento (hasta 10 coincidencias); guardado
  de campos por contexto; intenciones de salida; sin respuesta.
- **Guardado de campos**: personalidad; campos obligatorios y opcionales; valida si ya se guardaron antes.
- **Catálogo / tablas dinámicas**: requiere una tabla dinámica conectada; base de conocimiento + **dos
  prompts** (general de respuesta + *query* de búsqueda — **no** modificar mucho el query).

## Llamadas

Estructura estándar (ver `components/calls.md`): analizar permisos → si tiene, llamar; si no, pedir el
permiso.

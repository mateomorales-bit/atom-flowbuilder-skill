# Patrón: Análisis y creación de imágenes (Formatter imagen / Nano Banana)

Todo se hace con el componente **Formatter** en modo imagen (`formatter_image`) + Formatters de texto
encadenados. Casos reales: extraer datos de una cédula, leer un comprobante de pago, o **crear/editar** una
imagen (agregar una prenda a una foto). Fuente: flujo `Analizador de imagenes`.

## A) Leer una imagen (OCR / extracción) — cadena de 3 pasos

```
[Evaluate multimedia] → guarda la imagen en var multimedia (ej. var_foto_frente)
        ▼
1) [formatter_image]  imageField=var_foto_frente  → var_dni_crudo
     prompt: "Extrae el texto de esta imagen (documento de identidad, la calidad puede no ser perfecta).
              Transcribe todo el texto; marca lo ilegible con [ilegible]."
        ▼
2) [formatter_text]   prompt sobre {{flow_field.var_dni_crudo}} → var_dni_estructurado
     "Actúa como asistente de extracción. Organiza el texto e identifica cada etiqueta y su valor:
      Nombres, Apellidos, Número, Fecha de nacimiento, Tipo de documento."
        ▼
3) [formatter_text × N]  cada uno extrae UN campo de {{flow_field.var_dni_estructurado}}:
     → first_name  ("guarda los Nombres. Solo texto, no json")
     → last_name   ("guarda los Apellidos…")
     → custom_numero_de_documento ("guarda el Número o NUIP…")
     → var_fecha_nacimiento ("…si no hay, guarda 'No registrado'")
     → Tipo de documento ("CEDULA si dice Cédula; PASAPORTE si dice Pasaporte; …")
```

**Por qué 3 pasos** (regla): un Formatter da **un solo string**. El paso 1 lee la imagen, el paso 2
estructura, y los pasos 3 separan cada dato en su variable/campo. No pidas todo en un solo formatter.

### Frente/dorso
Pide primero el **frente**; con un mensaje/condicional decide si ya tiene todos los datos o necesita pedir
el **dorso** (algunas cédulas dividen la info; un pasaporte suele traerlo todo en el frente). El dorso pasa
por la misma cadena de 3 pasos.

### Confirmación
Tras extraer, muestra un **mensaje de confirmación** con los datos leídos → Evaluate: si están bien avanza,
si hay error pide los datos **manualmente**.

## B) Crear/editar una imagen — cadena de 2 pasos (uso menos recomendado)

```
1) [formatter_image] imageField=var_foto_persona → var_img_resultado (JSON con URL)
     prompt: "Agrega una playera naranja de algodón con cuello redondo al torso de la persona…
              con el ícono de WhatsApp centrado."
        ▼
2) [formatter_text]  "Extrae la url del siguiente json, solo la url: {{flow_field.var_img_resultado}}"
     → var_url_imagen
        ▼
[Mensaje multimedia] enviando {{flow_field.var_url_imagen}}
```
La creación de imágenes **no es tan recomendable**, pero conviene conocerla por si un cliente la pide.

## Buenas prácticas de prompt (imagen)

- En OCR: pedir transcripción total, marcar `[ilegible]`, y advertir que la calidad puede no ser perfecta.
- En extracción por campo: "Solo texto, **no formato JSON**", con ejemplo del valor esperado
  (`17/07/1995`, `$135.00`, `#SPCD455454`).
- Acompaña el bloque con **Notas** que expliquen la cadena (como en el flujo real).

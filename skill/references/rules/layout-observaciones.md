# Layout — algoritmo de ubicación (`builders/layout.py`)

Árbol ordenado (tidy tree) en **DOS niveles**: (1) los componentes dentro de cada flujo/destino y (2) los
destinos de salto entre sí (cada destino es una caja que cuelga del flujo que lo llama por Salto). El detalle
completo está en `descripción técnica.md`.

### Cómo ubica

- **Un árbol por región**: flujo principal + un árbol por cada `JumpStart` (los `Jump→JumpStart` no son
  aristas de árbol; los destinos son árboles independientes). DAG → se conserva el primer padre como padre
  de árbol; las aristas convergentes restantes se dibujan igual (pueden cruzar puntualmente).
- **Empaque por contornos (Reingold–Tilford/Walker)**: cada subárbol reserva su banda; los hermanos se
  separan por sus contornos izq/der reales (mín `SUBTREE_HGAP=200`) → sin superposición y ancho mínimo.
- **Padre centrado sobre sus hijos** → cadenas de 1 hijo quedan rectas.
- **Hijos ordenados por la x del puerto de origen** → sin cruces en el abanico de salidas (clave para
  Smarton/Evaluate/Conditional, que tienen salidas variables).
- **Y por altura real** del padre (`ROW_VGAP=210`), con `BRANCH_CLEAR=300` para que el hijo libere las
  etiquetas de las salidas ramificadas.
- **Destinos de salto como meta-árbol** debajo del principal, cada uno como caja con bounding box real
  (`META_HGAP=320`, `META_VGAP=420`) → **no se cruzan entre sí** y la distancia es sensible al tamaño.
- **Distancia visual máxima recomendada:** si una conexión quedaría a más de ~350 px horizontales de su
  origen, revisa si conviene duplicar el componente destino cerca de la rama. Esto aplica especialmente a
  cierres, asignaciones, mensajes de error y componentes reutilizados. Es mejor duplicar configuración que
  cruzar el canvas con una línea difícil de leer.
- Los destinos de salto deben quedar debajo del flujo que los llama. Los destinos anidados bajan otro nivel.

### Resultados medidos

Todos los flujos de prueba: **0 superposiciones**; 0–2 cruces (los 1–2 son convergencias legítimas de DAG,
no fallos de layout). Los destinos de salto nunca se cruzan (bandas separadas).

### Constantes ajustables (`layout.py`)

Internas: `SUBTREE_HGAP` (200), `ROW_VGAP` (210), `BRANCH_CLEAR` (300). Meta (entre destinos de salto):
`META_HGAP` (320), `META_VGAP` (420). Anclaje: `ROOT_X`, `ROOT_Y`.

### Pendiente / mejora futura

- Rectitud del abanico: los links de ramas divergentes tienen desalineación media ~100px (inherente al
  árbol ordenado). Se podría reducir con un post-paso que acerque hojas a su puerto sin generar solape.
- Contornos indexados por generación (no por Y absoluta); con alturas muy dispares podría requerir un
  chequeo final de colisión (hoy no hace falta: Message 137 < gaps verticales).
- Post-chequeo recomendado: medir conexiones horizontales largas después del layout y sugerir duplicación
  cuando superen el umbral visual (~350 px), salvo que sea una convergencia intencional.

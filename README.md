# ATOM FlowBuilder Skill

> Crea, analiza, edita, reorganiza y migra flujos conversacionales de WhatsApp para **ATOM FlowBuilder**
> con cualquier agente de IA. La IA piensa la *lógica*; Python resuelve toda la *geometría* (IDs,
> posiciones, layout, saltos automáticos, entornos) y valida el resultado.

Compatible con **Claude Code**, **Codex**, **OpenCode** y **Google Antigravity** (formato Agent Skills / `SKILL.md`).

---

## Instalación en un comando

**Global** (disponible en todas tus carpetas, para todas las herramientas):

```bash
curl -fsSL https://raw.githubusercontent.com/mateomorales-bit/atom-flowbuilder-skill/main/install.sh | bash
```

**Local** (solo en la carpeta/proyecto actual):

```bash
curl -fsSL https://raw.githubusercontent.com/mateomorales-bit/atom-flowbuilder-skill/main/install.sh | bash -s -- --scope local
```

**Una sola herramienta** (ej. Claude, global):

```bash
curl -fsSL https://raw.githubusercontent.com/mateomorales-bit/atom-flowbuilder-skill/main/install.sh | bash -s -- --tool claude --scope global
```

Reinicia tu herramienta de IA y pídele *"crea un flujo de ATOM FlowBuilder…"* para activarla.

### Opciones del instalador

| Opción | Valores | Default | Qué hace |
|---|---|---|---|
| `--tool` | `claude` · `codex` · `opencode` · `antigravity` · `all` | `all` | A qué herramienta(s) instalar |
| `--scope` | `global` · `local` | `global` | Tu usuario, o solo la carpeta actual |
| `--dir` | `<ruta>` | — | Instala en una carpeta de skills exacta (ignora `--tool`/`--scope`) |
| `--ref` | `<rama/tag>` | `main` | Versión a descargar |
| `--uninstall` | — | — | Elimina la skill de los destinos elegidos |

### Dónde queda instalada

| Herramienta | Global | Local (proyecto) |
|---|---|---|
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| Codex | `~/.codex/skills/` | `.codex/skills/` |
| OpenCode | `~/.config/opencode/skills/` | `.opencode/skills/` |
| Antigravity | `~/.gemini/config/skills/` | `.agents/skills/` |

> `.agents/skills/` es la convención universal a nivel proyecto que leen varias herramientas.

---

## Instalación manual (git clone)

```bash
git clone https://github.com/mateomorales-bit/atom-flowbuilder-skill.git
cd atom-flowbuilder-skill
./install.sh --scope local          # o --scope global, o --tool claude, etc.
```

O copia a mano la carpeta `skill/` dentro del directorio de skills de tu herramienta, renombrándola
`atom-flowbuilder-skill`.

## Desinstalar

```bash
curl -fsSL https://raw.githubusercontent.com/mateomorales-bit/atom-flowbuilder-skill/main/install.sh | bash -s -- --uninstall
```

---

## Qué hace la skill

| Modo | Para qué |
|---|---|
| **Crear** | Un flujo nuevo desde una idea de negocio, validado lógica y visualmente. |
| **Analizar** | Convierte un flujo real (export de ATOM) en un resumen legible para la IA, sin cargar el JSON gigante. |
| **Ajustar** | Cambia textos, prompts, HTTPs o agrega componentes conservando cada posición original. |
| **Reorganizar** | Recalcula el layout completo: árbol ordenado, saltos automáticos, cero solapamientos. |
| **Migrar** | Pasa un flujo de pruebas a producción (tokens, URLs, IDs de HubSpot) en un comando. |

**Principio:** la IA solo escribe un plan lógico (`flow_plan.json`); Python compila al JSON importable
de ATOM (`*_flow_metadata.json`), resuelve posiciones y saltos, y valida que no queden líneas cruzadas ni
componentes encimados. Ver la guía interactiva en [`docs/guia.html`](docs/guia.html).

### Estructura del repo

```
skill/               ← el paquete que se instala (SKILL.md + builders + referencias)
  SKILL.md           ← instrucciones y reglas para la IA
  builders/          ← compilador/validadores en Python (assembler, layout, validators…)
  references/        ← documentación de componentes, patrones y reglas de negocio
  schemas/           ← esquema JSON del plan lógico
  templates/         ← plantillas base de cada componente
  examples/          ← flujo de ejemplo
install.sh           ← instalador multi-herramienta
docs/guia.html       ← guía interactiva del proceso
```

Requiere **Python 3** (los builders no usan dependencias externas).

## Licencia

[MIT](LICENSE)

#!/usr/bin/env bash
#
# ATOM FlowBuilder Skill — instalador multi-herramienta
# Instala la skill para Claude Code, Codex, OpenCode y Antigravity, a nivel
# global (tu usuario) o local (una carpeta/proyecto).
#
# Uso rápido (una línea, sin clonar):
#   curl -fsSL https://raw.githubusercontent.com/mateomorales-bit/atom-flowbuilder-skill/main/install.sh | bash
#
# Opciones (pásalas tras `bash -s --`):
#   curl -fsSL .../install.sh | bash -s -- --tool claude --scope global
#
#   --tool   claude | codex | opencode | antigravity | all   (default: all)
#   --scope  global | local                                  (default: global)
#   --dir    <ruta>      instala en una carpeta de skills exacta (ignora --tool/--scope)
#   --ref    <rama/tag>  versión a descargar (default: main)
#   --uninstall          elimina la skill de los destinos elegidos
#   -h | --help
#
set -euo pipefail

OWNER="mateomorales-bit"
REPO="atom-flowbuilder-skill"
SKILL_NAME="atom-flowbuilder-skill"

TOOL="all"
SCOPE="global"
CUSTOM_DIR=""
REF="main"
UNINSTALL="no"

C_ORANGE='\033[38;5;208m'; C_DIM='\033[2m'; C_OK='\033[32m'; C_RED='\033[31m'; C_B='\033[1m'; C_0='\033[0m'
say()  { printf "${C_ORANGE}▸${C_0} %s\n" "$1"; }
ok()   { printf "  ${C_OK}✓${C_0} %s\n" "$1"; }
err()  { printf "${C_RED}✗ %s${C_0}\n" "$1" >&2; }

while [ $# -gt 0 ]; do
  case "$1" in
    --tool)  TOOL="${2:-}"; shift 2 ;;
    --scope) SCOPE="${2:-}"; shift 2 ;;
    --dir)   CUSTOM_DIR="${2:-}"; shift 2 ;;
    --ref)   REF="${2:-}"; shift 2 ;;
    --uninstall) UNINSTALL="yes"; shift ;;
    -h|--help)
      cat <<'HELP'
ATOM FlowBuilder Skill — instalador multi-herramienta

Instala para Claude Code, Codex, OpenCode y Antigravity, global o local.

Uso:
  curl -fsSL https://raw.githubusercontent.com/mateomorales-bit/atom-flowbuilder-skill/main/install.sh | bash
  curl -fsSL .../install.sh | bash -s -- --tool claude --scope global

Opciones:
  --tool   claude | codex | opencode | antigravity | all   (default: all)
  --scope  global | local                                  (default: global)
  --dir    <ruta>      instala en una carpeta de skills exacta (ignora --tool/--scope)
  --ref    <rama/tag>  versión a descargar (default: main)
  --uninstall          elimina la skill de los destinos elegidos
  -h | --help
HELP
      exit 0 ;;
    *) err "Opción desconocida: $1"; exit 1 ;;
  esac
done

# ---- destinos por herramienta y alcance ----------------------------------
# Rutas verificadas (jul 2026):
#   Claude Code : ~/.claude/skills            | .claude/skills
#   Codex       : ~/.codex/skills             | .codex/skills
#   OpenCode    : ~/.config/opencode/skills   | .opencode/skills
#   Antigravity : ~/.gemini/config/skills     | .agents/skills   (proyecto usa la convención universal)
# .agents/skills es la convención cross-tool a nivel proyecto (la leen varias herramientas).
targets_for() {
  local tool="$1" scope="$2"
  if [ "$scope" = "global" ]; then
    case "$tool" in
      claude)      echo "$HOME/.claude/skills" ;;
      codex)       echo "$HOME/.codex/skills" ;;
      opencode)    echo "$HOME/.config/opencode/skills" ;;
      antigravity) echo "$HOME/.gemini/config/skills" ;;
    esac
  else
    case "$tool" in
      claude)      echo ".claude/skills" ;;
      codex)       echo ".codex/skills" ;;
      opencode)    echo ".opencode/skills" ;;
      antigravity) echo ".agents/skills" ;;
    esac
  fi
}

case "$SCOPE" in global|local) ;; *) err "--scope debe ser global o local"; exit 1 ;; esac

TOOLS=()
if [ -n "$CUSTOM_DIR" ]; then
  :
elif [ "$TOOL" = "all" ]; then
  TOOLS=(claude codex opencode antigravity)
else
  case "$TOOL" in claude|codex|opencode|antigravity) TOOLS=("$TOOL") ;; *) err "--tool inválido: $TOOL"; exit 1 ;; esac
fi

# lista de carpetas-skills destino (deduplicada)
DIRS=()
if [ -n "$CUSTOM_DIR" ]; then
  DIRS+=("$CUSTOM_DIR")
else
  for t in "${TOOLS[@]}"; do
    d="$(targets_for "$t" "$SCOPE")"
    [ -n "$d" ] && DIRS+=("$d")
  done
fi
# dedup
DIRS=($(printf "%s\n" "${DIRS[@]}" | awk '!seen[$0]++'))

# ---- desinstalar ----------------------------------------------------------
if [ "$UNINSTALL" = "yes" ]; then
  say "Desinstalando '$SKILL_NAME'…"
  for d in "${DIRS[@]}"; do
    if [ -d "$d/$SKILL_NAME" ]; then rm -rf "$d/$SKILL_NAME"; ok "eliminada de $d/$SKILL_NAME"; fi
  done
  exit 0
fi

# ---- obtener el payload de la skill --------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"
SRC=""
CLEANUP=""
if [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/skill/SKILL.md" ]; then
  SRC="$SCRIPT_DIR/skill"                       # ejecutado desde un clon del repo
  say "Usando la skill local: $SRC"
else
  command -v curl >/dev/null || { err "Falta 'curl' para descargar la skill."; exit 1; }
  TMP="$(mktemp -d)"; CLEANUP="$TMP"
  say "Descargando la skill (${OWNER}/${REPO}@${REF})…"
  curl -fsSL "https://codeload.github.com/${OWNER}/${REPO}/tar.gz/refs/heads/${REF}" -o "$TMP/s.tgz" \
    || curl -fsSL "https://codeload.github.com/${OWNER}/${REPO}/tar.gz/refs/tags/${REF}" -o "$TMP/s.tgz" \
    || { err "No se pudo descargar el repositorio."; exit 1; }
  tar -xzf "$TMP/s.tgz" -C "$TMP"
  SRC="$(find "$TMP" -type d -name skill -maxdepth 2 | head -1)"
  [ -f "$SRC/SKILL.md" ] || { err "El paquete descargado no contiene skill/SKILL.md"; exit 1; }
fi

# ---- instalar -------------------------------------------------------------
say "Instalando '$SKILL_NAME' (alcance: $SCOPE)…"
for d in "${DIRS[@]}"; do
  dest="$d/$SKILL_NAME"
  mkdir -p "$dest"
  rm -rf "$dest"/*
  # copiar el contenido del payload dentro de la carpeta de la skill
  (cd "$SRC" && tar -cf - .) | (cd "$dest" && tar -xf -)
  ok "$dest"
done

[ -n "$CLEANUP" ] && rm -rf "$CLEANUP"

printf "\n${C_B}${C_OK}✓ Listo.${C_0} La skill '${C_B}%s${C_0}' quedó instalada.\n" "$SKILL_NAME"
printf "${C_DIM}Reinicia tu herramienta de IA para que la detecte. Actívala pidiéndole crear/analizar un flujo de ATOM FlowBuilder.${C_0}\n"

#!/usr/bin/env bash
# Hook PostToolUse (Edit, Write) : après une modification d'un texte du carnet (guide/textes/), régénère le livre
# en jeu (src/donnees.lua et les titres manuscrits) avec .claude/outils/livre.py. Une erreur revient à Claude (code 2).
ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
file="$(python3 -c 'import json,sys; d=json.load(sys.stdin); t=d.get("tool_input",{}); print(t.get("file_path") or "")' 2>/dev/null)"
case "$file" in */guide/textes/*.md) ;; *) exit 0 ;; esac
[ -f "$ROOT/.claude/outils/livre.py" ] || exit 0
out="$(cd "$ROOT" && python3 .claude/outils/livre.py 2>&1)" && { echo "$out" | tail -2; exit 0; }
echo "livre.py a échoué : $out" >&2
exit 2

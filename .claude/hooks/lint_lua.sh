#!/usr/bin/env bash
# Hook PostToolUse (Edit, Write) : luacheck sur le Lua du mod (src/, init.lua) et du simulateur (.claude/sim/).
# Erreur ou avertissement : code 2, le message revient à Claude pour correction.
ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
file="$(python3 -c 'import json,sys; d=json.load(sys.stdin); t=d.get("tool_input",{}); print(t.get("file_path") or "")' 2>/dev/null)"
case "$file" in *.lua) ;; *) exit 0 ;; esac
real="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$file")"
base="$(cd "$ROOT" && pwd -P)"
case "$real" in
	"$base"/.claude/sim/*) cfg="$ROOT/.claude/sim/luacheckrc" ;;             # sonde et scénarios du simulateur
	"$base"/src/donnees.lua) exit 0 ;;                                      # généré par livre.py
	"$base"/src/*|"$base"/init.lua) cfg="$ROOT/.luacheckrc" ;;               # le mod (carnet en jeu)
	*) exit 0 ;;
esac
command -v luacheck >/dev/null 2>&1 || exit 0
out="$(luacheck --config "$cfg" --no-color --codes -q "$file" 2>&1)" && exit 0
echo "luacheck : $out" >&2
exit 2

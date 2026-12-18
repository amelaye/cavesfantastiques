#!/usr/bin/env bash
# Hook PreToolUse (Edit, Write, NotebookEdit) : les mods sont en lecture seule depuis le projet du guide.
# Écrire dans ../Friandises, ../Prehistocave, ../Cavepatate ou .deps/ demande une confirmation explicite.
ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
input="$(cat)"
file="$(printf '%s' "$input" | python3 -c 'import json,sys; d=json.load(sys.stdin); t=d.get("tool_input",{}); print(t.get("file_path") or t.get("notebook_path") or "")' 2>/dev/null)"
[ -n "$file" ] || exit 0
abs="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$file")"
docs="$(cd "$ROOT/.." && pwd -P)"
for guarded in "$docs/Friandises" "$docs/Prehistocave" "$docs/Cavepatate" "$(cd "$ROOT" && pwd -P)/.deps"; do
	case "$abs" in
		"$guarded"/*)
			reason="$(basename "$guarded") est en lecture seule depuis le projet du guide (CLAUDE.md) : écrire dans $abs ?"
			python3 -c 'import json,sys; print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": sys.argv[1]}}, ensure_ascii=False))' "$reason"
			exit 0 ;;
	esac
done
exit 0

#!/usr/bin/env bash
# Hook SessionStart : état du guide des Caves friandises, des Paléocaves et des Caves patates, injecté dans le contexte.
# Compare la révision git de chaque mod étudié à celle enregistrée dans les relevés (data/*/meta.json).
ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$ROOT" || exit 0
echo "== Guide des Caves friandises, des Paléocaves et des Caves patates =="
rev() { local r; r="$(git -C "$1" rev-parse --short HEAD 2>/dev/null)" || { echo "-"; return; }
	[ -n "$(git -C "$1" status --porcelain 2>/dev/null | head -1)" ] && r="$r+"; echo "$r"; }
stale=""
for m in friandises:../Friandises paleocave:../Prehistocave cavepatate:../Cavepatate; do
	name="${m%%:*}"; dir="${m#*:}"
	now="$(rev "$dir")"
	seen="$(grep -h -A0 "\"$name\"" data/*/meta.json 2>/dev/null | sed -n 's/.*"rev": "\([^"]*\)".*/\1/p' | sort -u | tr '\n' ' ')"
	echo "Mod $name : révision $now ; relevés faits avec : ${seen:-aucun}"
	case " $seen " in *" $now "*) ;; *) stale="$stale $name" ;; esac
done
[ -n "$stale" ] && echo "ATTENTION : relevés absents ou plus anciens que le code pour :$stale (refaire l'étape 1 de CLAUDE.md)"
printf "Relevés : "; ls data 2>/dev/null | tr '\n' ' '; echo
printf "Fiches : "; ls guide/donnees 2>/dev/null | tr '\n' ' '; echo
printf "Textes : "; ls guide/textes 2>/dev/null | tr '\n' ' '; echo
printf "Photos F12 : %s\n" "$(ls guide/images/*-f12-*.png 2>/dev/null | wc -l | tr -d ' ')"
if [ -f src/donnees.lua ]; then
	echo "Livre en jeu : src/donnees.lua généré le $(date -r src/donnees.lua '+%Y-%m-%d %H:%M') ; dernier test : $(sed -n 's/.*"message" *: *"\(.*\)".*/\1/p' data/carnet/result.json 2>/dev/null | head -1)"
	for t in guide/textes/*.md; do [ "$t" -nt src/donnees.lua ] && echo "ATTENTION : $t est plus récent que le livre (python3 .claude/outils/livre.py)"; done
else
	echo "Livre en jeu : pas encore généré (python3 .claude/outils/livre.py)"
fi
exit 0

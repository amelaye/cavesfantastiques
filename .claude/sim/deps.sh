#!/usr/bin/env bash
# Copie figée des dépendances du simulateur dans .deps/mods/, depuis des dossiers LOCAUX
# (aucun téléchargement). Une copie déjà présente n'est pas écrasée, sauf avec --refresh.
# Écrit .deps/MANIFEST.txt : origine, révision git et date de chaque copie.
#
# Usage : .claude/sim/deps.sh [--refresh] [--list]
#   --list     montre d'où chaque dépendance serait copiée, sans rien faire
#   --refresh  recopie les dépendances déjà présentes (mise à jour depuis la source locale)
# Variable : DEPS_SOURCES  dossiers où chercher, séparés par ':' (sinon la liste ci-dessous)

set -euo pipefail
. "$(dirname "$0")/lib.sh"

DEST="$ROOT/.deps/mods"
MANIFEST="$ROOT/.deps/MANIFEST.txt"
SOURCES="${DEPS_SOURCES:-$HOME/Documents/Awards/.audit_src:$USER_DIR/mods}"

REFRESH=0; LIST=0
for a in "$@"; do
	case "$a" in
		--refresh) REFRESH=1 ;;
		--list) LIST=1 ;;
		*) echo "Option inconnue : $a"; exit 1 ;;
	esac
done

# Premier dossier source contenant le mod $1 (nom lu dans mod.conf, sinon nom du dossier).
find_source() {
	local base d name IFS=':'
	for base in $SOURCES; do
		d="$base/$1"
		[ -f "$d/init.lua" ] || continue
		name="$(sed -n 's/^name *= *//p' "$d/mod.conf" 2>/dev/null | tr -d '[:space:]')"
		[ -z "$name" ] || [ "$name" = "$1" ] || continue
		echo "$d"; return 0
	done
	return 1
}

mkdir -p "$DEST"
status=0
while read -r kind name path; do
	case "$kind" in etudie) continue ;; esac
	case "$path" in "$DEST"/*) ;; *) continue ;; esac   # seulement les dépendances de .deps/mods
	src="$(find_source "$name")" || src=""
	if [ "$LIST" = 1 ]; then
		printf "%-10s %-8s %s\n" "$name" "$kind" "${src:-INTROUVABLE}"; continue
	fi
	if [ -d "$path" ] && [ "$REFRESH" = 0 ]; then
		echo "déjà là   : $name"; continue
	fi
	if [ -z "$src" ]; then
		if [ "$kind" = option ]; then echo "absent    : $name (facultatif)"; else
			echo "INTROUVABLE : $name ($kind). Le placer dans l'un de : $SOURCES"; status=1; fi
		continue
	fi
	rm -rf "$path"
	rsync -a --exclude .git "$src/" "$path/"
	rev="$(git -C "$src" log -1 --format='%h %cs' 2>/dev/null || echo '-')"
	grep -v "^$name " "$MANIFEST" 2>/dev/null > "$MANIFEST.tmp" || true
	printf "%s  %s  (rev %s, copié le %s)\n" "$name" "$src" "$rev" "$(date +%F)" >> "$MANIFEST.tmp"
	sort "$MANIFEST.tmp" > "$MANIFEST"; rm -f "$MANIFEST.tmp"
	echo "copié     : $name  <-  $src  ($rev)"
done < <(SIM_CONF="$CONF_FILE" ONLY="" conf_entries)
exit $status

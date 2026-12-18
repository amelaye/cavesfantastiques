#!/usr/bin/env bash
# Simulateur headless des Caves fantastiques : vrai moteur Luanti (--server), monde TEMPORAIRE
# hors du projet, mods de sim.conf liés en direct, sonde « cfsim » qui exécute un scénario Lua,
# écrit ses résultats puis arrête le serveur. Les résultats sont copiés dans data/<scénario>/.
#
# Usage : .claude/sim/sim.sh <commande> [arguments]
#   status                    environnement : binaire, jeu, mods (révision git), dépendances
#   list                      scénarios intégrés (cfsim/scenarios/*.lua) et leur description
#   check [secondes]          test de chargement : démarrage, quelques secondes, arrêt, analyse du log
#   dump                      inventaire du contenu (= run inventaire)
#   run <scénario|fichier.lua> [clé=valeur ...]
#                             exécute un scénario intégré ou un fichier Lua (voir le skill luanti-headless) ;
#                             l'argument sortie=<nom> choisit le dossier data/<nom>
#   world [--new] [--launch]  monde de dev « cavesfantastiques_dev » pour jouer (fenêtre : --launch)
#   clean                     supprime les mondes temporaires gardés après un échec
#
# Variables : SEED (42), TIMEOUT (secondes, défaut selon le scénario), ONLY (mods étudiés à charger),
#             MG_NAME (v7), MAPGEN_LIMIT (10000), KEEP=1 (garder le monde temporaire), OUT (nom du
#             dossier de résultats, défaut : nom du scénario), LUANTI_BIN, DATA_DIR, GAMEID.
# Codes : 0 = OK, 1 = échec (erreur, scénario en échec, délai dépassé), 2 = impossible de lancer.

set -uo pipefail
. "$(dirname "$0")/lib.sh"

SEED="${SEED:-42}"
MG_NAME="${MG_NAME:-v7}"
MAPGEN_LIMIT="${MAPGEN_LIMIT:-10000}"
SCEN_DIR="$SIM_DIR/cfsim/scenarios"

usage() { sed -n '2,23p' "$0" | sed 's/^# \{0,1\}//'; }

# Description d'un scénario : ses lignes « -- » de tête.
scenario_doc() {
	sed -n '1,/^[^-]/p' "$1" | grep '^--' | sed 's/^-- \{0,1\}//'
}

cmd_status() {
	local bin kind name path rev
	if bin="$(find_luanti)"; then echo "Luanti   : $("$bin" --version 2>/dev/null | head -1)  ($bin)"
	else echo "Luanti   : INTROUVABLE (définir LUANTI_BIN)"; fi
	if game_dir >/dev/null; then echo "Jeu      : $GAMEID  ($(game_dir))"; else echo "Jeu      : $GAMEID INTROUVABLE dans $USER_DIR/games"; fi
	echo "Mods     :"
	while read -r kind name path; do
		if is_mod_dir "$path"; then rev="$(git_rev "$path")"; else rev="ABSENT"; fi
		printf "  %-8s %-11s %-9s %s\n" "$kind" "$name" "$rev" "$path"
	done < <(conf_entries)
	if [ -d "$DATA_DIR" ]; then
		echo "Résultats: $DATA_DIR"
		for d in "$DATA_DIR"/*/; do
			[ -f "$d/meta.json" ] || continue
			printf "  %-22s %s\n" "$(basename "$d")" "$(sed -n 's/.*"date": *"\([^"]*\)".*/\1/p' "$d/meta.json" | head -1)"
		done
	fi
}

cmd_list() {
	local f
	for f in "$SCEN_DIR"/*.lua; do
		echo "== $(basename "$f" .lua)"
		scenario_doc "$f" | sed 's/^/   /'
	done
}

cmd_clean() {
	[ -d "$WORK_BASE" ] || { echo "Rien à nettoyer."; return 0; }
	du -sh "$WORK_BASE" 2>/dev/null
	rm -rf "$WORK_BASE"
	echo "Supprimé : $WORK_BASE"
}

# Exécute le scénario $1 (nom intégré ou fichier .lua), arguments clé=valeur ensuite.
cmd_run() {
	local scen="${1:-}"; shift || true
	[ -n "$scen" ] || { echo "Usage : sim.sh run <scénario|fichier.lua> [clé=valeur ...]"; exit 2; }
	local file name
	if [ -f "$scen" ]; then file="$(cd "$(dirname "$scen")" && pwd)/$(basename "$scen")"; name="$(basename "$scen" .lua)"
	elif [ -f "$SCEN_DIR/$scen.lua" ]; then file="$SCEN_DIR/$scen.lua"; name="$scen"
	else echo "ERREUR : scénario inconnu « $scen » (sim.sh list)"; exit 2; fi

	LUANTI="$(find_luanti)" || { echo "ERREUR : binaire Luanti introuvable (définir LUANTI_BIN)."; exit 2; }
	game_dir >/dev/null || { echo "ERREUR : jeu « $GAMEID » introuvable dans $USER_DIR/games."; exit 2; }
	require_mods

	# arguments du scénario : clé=valeur ; (pas de « ; » ni de retour à la ligne dans les valeurs)
	local args="" a
	for a in "$@"; do
		case "$a" in *";"*) echo "ERREUR : « ; » interdit dans un argument : $a"; exit 2 ;; esac
		case "$a" in sortie=*) OUT="${a#sortie=}" ;; esac   # dossier de résultats : data/<sortie>
		args="${args:+$args;}$a"
	done
	# délai par défaut : ligne « -- timeout: N » du scénario, sinon 300 s
	local timeout="${TIMEOUT:-$(sed -n 's/^-- *timeout: *\([0-9]*\).*/\1/p' "$file" | head -1)}"
	timeout="${timeout:-300}"

	mkdir -p "$WORK_BASE"
	local work world log conf
	work="$(mktemp -d "$WORK_BASE/$name.XXXX")"
	world="$work/world"; log="$work/debug.txt"; conf="$work/sim.conf"
	make_world "$world"
	cp "$file" "$world/worldmods/cfsim/scenario.lua"

	cat > "$conf" <<CONF
mg_name = $MG_NAME
fixed_map_seed = $SEED
mapgen_limit = $MAPGEN_LIMIT
bind_address = 127.0.0.1
server_announce = false
enable_rollback_recording = false
deprecated_lua_api_handling = log
debug_log_level = action
max_forceloaded_blocks = 4096
cfsim_scenario = $name
cfsim_args = $args
cfsim_timeout = $timeout
cfsim_studied = $(mods_of_kind 'etudie|projet')
cfsim_content = $(mods_of_kind 'etudie|contenu|projet')
CONF

	echo "Luanti : $("$LUANTI" --version 2>/dev/null | head -1)  |  jeu : $GAMEID  |  graine : $SEED  |  mapgen : $MG_NAME"
	echo "Scénario : $name${args:+  ($args)}  |  délai : ${timeout}s"
	echo "Mods : $(available_entries | awk '{printf "%s ", $2}')"

	local t0=$SECONDS pid
	pid="$(start_server "$world" "$conf" "$log" "$work/console.txt")"
	# la sonde arrête le serveur ; filet de sécurité : délai + 60 s
	local limit=$((timeout + 60)) shown=0
	# progression : nouvelles lignes [cfsim] du log, au fil de l'eau
	show_progress() {
		[ -f "$log" ] || return 0
		local lines count
		lines="$(grep -F "[cfsim]" "$log" | sed -E 's/^[A-Z]+\[[A-Za-z]+\]: //')"
		count="$(printf "%s" "$lines" | grep -c .)"
		[ "$count" -gt "$shown" ] && printf "%s\n" "$lines" | tail -n +$((shown + 1)) | sed 's/^/  /'
		shown="$count"
	}
	while kill -0 "$pid" 2>/dev/null; do
		[ $((SECONDS - t0)) -ge "$limit" ] && { echo "Délai dépassé (${limit}s) : arrêt forcé."; break; }
		show_progress
		sleep 1
	done
	stop_server "$pid"
	show_progress

	echo "------------------------------------------------------------------"
	local status=0 result="$world/cfsim_out/result.json"
	analyse_log "$log" || status=1
	if [ ! -f "$result" ]; then
		echo "ÉCHEC : la sonde n'a pas conclu (crash, délai dépassé ou serveur arrêté avant)."
		status=1
	elif ! grep -q '"ok" *: *true' "$result"; then
		echo "ÉCHEC du scénario : $(sed -n 's/.*"message" *: *"\(.*\)".*/\1/p' "$result" | head -1)"
		status=1
	fi

	# résultats -> data/<OUT>/
	local dest="$DATA_DIR/${OUT:-$name}"
	if [ -d "$world/cfsim_out" ]; then
		rm -rf "$dest"; mkdir -p "$dest"
		cp -R "$world/cfsim_out/." "$dest/"
		{ grep -E "\[cfsim\]|ERROR\[|WARNING\[" "$log" || true; } > "$dest/journal.txt"
		write_meta "$dest/meta.json" "$name" "$args" "$status" $((SECONDS - t0))
		echo "Résultats : $dest  ($(ls "$dest" | tr '\n' ' '))"
	fi
	if [ "$status" = 0 ] && [ "${KEEP:-0}" != 1 ]; then rm -rf "$work"
	else echo "Monde et log gardés : $work  (log : $log)"; fi
	[ "$status" = 0 ] && echo "OK : scénario « $name » terminé en $((SECONDS - t0)) s."
	return $status
}

# Provenance des résultats : date, moteur, graine, mods et révisions.
write_meta() {
	local file="$1" kind name path first=1
	{
		printf '{\n  "scenario": "%s",\n  "args": "%s",\n  "ok": %s,\n' "$2" "$3" "$([ "$4" = 0 ] && echo true || echo false)"
		printf '  "date": "%s",\n  "duree_s": %s,\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$5"
		printf '  "luanti": "%s",\n  "seed": "%s",\n  "mapgen": "%s",\n  "mapgen_limit": %s,\n' \
			"$("$LUANTI" --version 2>/dev/null | head -1)" "$SEED" "$MG_NAME" "$MAPGEN_LIMIT"
		printf '  "mods": {\n'
		while read -r kind name path; do
			[ "$first" = 1 ] || printf ',\n'; first=0
			printf '    "%s": {"role": "%s", "rev": "%s", "path": "%s"}' "$name" "$kind" "$(git_rev "$path")" "$path"
		done < <(available_entries)
		printf '\n  }\n}\n'
	} > "$file"
}

cmd_check() {
	cmd_run check "attente=${1:-5}"
}

cmd_world() {
	local new=0 launch=0 a
	for a in "$@"; do
		case "$a" in --new) new=1 ;; --launch) launch=1 ;; *) echo "Option inconnue : $a"; exit 2 ;; esac
	done
	require_mods
	local world="$USER_DIR/worlds/cavesfantastiques_dev"
	if [ "$new" = 1 ] && [ -d "$world" ]; then
		case "$world" in */worlds/cavesfantastiques_dev) rm -rf "$world"; echo "Monde supprimé : $world" ;; esac
	fi
	if [ ! -f "$world/world.mt" ]; then
		make_world "$world"
		rm -rf "$world/worldmods/cfsim"          # pas de sonde dans le monde de jeu
		sed -i '' 's/^creative_mode = .*/creative_mode = true/; s/^enable_damage = .*/enable_damage = false/' "$world/world.mt"
		echo "Monde créé : $world"
	else
		local kind name path
		while read -r kind name path; do ln -sfn "$path" "$world/worldmods/$name"; done < <(available_entries)
		echo "Monde OK (liens des mods mis à jour) : $world"
	fi
	echo "Mods : $(ls "$world/worldmods" | tr '\n' ' ')"
	echo "Commandes en jeu : /grantme all, /candycave, /paleocave, /cavepatate, puis /teleport x y z"
	if [ "$launch" = 1 ]; then
		LUANTI="$(find_luanti)" || { echo "ERREUR : binaire Luanti introuvable."; exit 2; }
		nohup "$LUANTI" --go --world "$world" --name dev >/dev/null 2>&1 &
		echo "Luanti lancé (log : $USER_DIR/debug.txt)"
	fi
}

case "${1:-}" in
	status) cmd_status ;;
	list) cmd_list ;;
	check) shift; cmd_check "$@" ;;
	dump) shift; cmd_run inventaire "$@" ;;
	run) shift; cmd_run "$@" ;;
	world) shift; cmd_world "$@" ;;
	clean) cmd_clean ;;
	-h|--help|help|"") usage ;;
	*) echo "Commande inconnue : $1"; usage; exit 2 ;;
esac

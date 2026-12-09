# Fonctions communes du simulateur headless des Caves fantastiques (vrai moteur Luanti).
# À sourcer, pas à exécuter :   . "$(dirname "$0")/lib.sh"
#
# Variables reconnues :
#   LUANTI_BIN       binaire Luanti (sinon : PATH, /Applications, ~/Downloads)
#   LUANTI_USER_DIR  données utilisateur (sinon ~/Library/Application Support/luanti ou minetest)
#   GAMEID           jeu (défaut : minetest = Minetest Game)
#   SIM_CONF         liste des mods (défaut : .claude/sim/sim.conf)
#   ONLY             noms de mods étudiés à charger, séparés par des virgules (défaut : tous)
#   DATA_DIR         dossier des résultats (défaut : data/ à la racine du projet)

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SIM_DIR="$ROOT/.claude/sim"
CONF_FILE="${SIM_CONF:-$SIM_DIR/sim.conf}"
DATA_DIR="${DATA_DIR:-$ROOT/data}"
GAMEID="${GAMEID:-minetest}"
WORK_BASE="${TMPDIR:-/tmp}"
WORK_BASE="${WORK_BASE%/}/cavesfantastiques_sim"

if [ -n "${LUANTI_USER_DIR:-}" ]; then USER_DIR="$LUANTI_USER_DIR"
elif [ -d "$HOME/Library/Application Support/luanti" ]; then USER_DIR="$HOME/Library/Application Support/luanti"
else USER_DIR="$HOME/Library/Application Support/minetest"; fi

# Chemin du binaire Luanti, ou échec.
find_luanti() {
	local c
	for c in "${LUANTI_BIN:-}" "$(command -v luanti 2>/dev/null)" \
		"/Applications/Luanti.app/Contents/MacOS/luanti" \
		"/Applications/luanti.app/Contents/MacOS/luanti" \
		"$HOME/Downloads/luanti.app/Contents/MacOS/luanti"; do
		if [ -n "$c" ] && [ -x "$c" ]; then echo "$c"; return 0; fi
	done
	return 1
}

# Dossier du jeu (l'id "minetest" correspond au dossier minetest_game).
game_dir() {
	local d
	for d in "$USER_DIR/games/$GAMEID" "$USER_DIR/games/${GAMEID}_game"; do
		[ -d "$d" ] && { echo "$d"; return 0; }
	done
	return 1
}

# Lignes de sim.conf, chemins résolus : "rôle nom chemin_absolu".
# Avec ONLY, les mods étudiés absents de la liste sont omis.
conf_entries() {
	local kind name path
	sed -e 's/#.*//' "$CONF_FILE" | while read -r kind name path; do
		[ -n "$kind" ] && [ -n "$name" ] || continue
		path="${path%"${path##*[![:space:]]}"}"
		case "$path" in
			/*) ;;
			"~"*) path="$HOME${path#\~}" ;;
			*) path="$ROOT/$path" ;;
		esac
		[ -d "$path" ] && path="$(cd "$path" && pwd)"
		if [ "$kind" = etudie ] && [ -n "${ONLY:-}" ]; then
			case ",$ONLY," in *",$name,"*) ;; *) continue ;; esac
		fi
		echo "$kind $name $path"
	done
	return 0
}

# Un dossier de mod valide : init.lua (mod) ou modpack.conf (modpack).
is_mod_dir() {
	[ -f "$1/init.lua" ] || [ -f "$1/modpack.conf" ]
}

# Noms des mods par rôle, séparés par des virgules. $1 : rôles acceptés ("etudie" ou "etudie|contenu").
mods_of_kind() {
	conf_entries | awk -v k="^($1)\$" '$1 ~ k {print $2}' | paste -sd, -
}

# Entrées utilisables (le dossier existe), une par ligne : "rôle nom chemin".
available_entries() {
	local kind name path
	while read -r kind name path; do
		is_mod_dir "$path" && echo "$kind $name $path"
	done < <(conf_entries)
	return 0
}

# Arrête le script (code 2) si un mod obligatoire (etudie, contenu, dep) manque.
require_mods() {
	local kind name path missing=""
	while read -r kind name path; do
		[ "$kind" = option ] && continue
		is_mod_dir "$path" || missing="$missing\n  $name ($kind) : $path"
	done < <(conf_entries)
	[ -z "$missing" ] && return 0
	echo "ERREUR : mods introuvables :"
	printf "%b\n" "$missing"
	echo "  Dépendances : lancer .claude/sim/deps.sh (copie locale, sans téléchargement)."
	echo "  Mods étudiés : corriger le chemin dans $CONF_FILE."
	exit 2
}

# Révision git courte d'un dossier ("abc1234", "abc1234+" si modifié), ou "-".
git_rev() {
	local rev
	rev="$(git -C "$1" rev-parse --short HEAD 2>/dev/null)" || { echo "-"; return 0; }
	[ -n "$(git -C "$1" status --porcelain 2>/dev/null | head -1)" ] && rev="$rev+"
	echo "$rev"
}

# Crée un monde de test dans $1 : mods liés dans worldmods/ (code lu en direct),
# sonde cfsim COPIÉE (on peut y ajouter un scénario sans toucher au projet).
make_world() {
	local world="$1" kind name path
	mkdir -p "$world/worldmods"
	while read -r kind name path; do
		ln -sfn "$path" "$world/worldmods/$name"
	done < <(available_entries)
	cp -R "$SIM_DIR/cfsim" "$world/worldmods/cfsim"
	# la sonde se charge après tous les mods de sim.conf
	{
		echo "name = cfsim"
		echo "description = Sonde du simulateur headless des Caves fantastiques (monde temporaire uniquement)"
		echo "depends = default"
		echo "optional_depends = $(available_entries | awk '{print $2}' | paste -sd, - | sed 's/,/, /g')"
	} > "$world/worldmods/cfsim/mod.conf"
	{
		echo "gameid = $GAMEID"
		echo "world_name = $(basename "$world")"
		echo "backend = sqlite3"
		echo "auth_backend = sqlite3"
		echo "player_backend = sqlite3"
		echo "mod_storage_backend = sqlite3"
		echo "creative_mode = false"
		echo "enable_damage = true"
	} > "$world/world.mt"
}

# Démarre un serveur headless en arrière-plan. $1 monde, $2 config, $3 log, $4 sortie console.
# Affiche le PID.
start_server() {
	local port=$((30100 + RANDOM % 800))
	"$LUANTI" --server --world "$1" --gameid "$GAMEID" --config "$2" \
		--port "$port" --logfile "$3" --log-timestamp none >"$4" 2>&1 &
	echo $!
}

# Arrête le serveur $1 (proprement, puis de force).
stop_server() {
	kill "$1" 2>/dev/null
	for _ in 1 2 3 4 5; do kill -0 "$1" 2>/dev/null || break; sleep 1; done
	kill -9 "$1" 2>/dev/null
	wait "$1" 2>/dev/null
	return 0
}

# Classe le log $1 : messages de la sonde, erreurs, avertissements. Code 1 si erreur ou si un
# avertissement cite un mod étudié. Ceux des dépendances sont seulement résumés.
analyse_log() {
	local log="$1" errors warnings mine others status=0 studied pattern
	studied="$(mods_of_kind 'etudie|projet' | tr ',' '|')"
	pattern="${studied:-cfsim}|cfsim"
	errors="$(grep -E "ERROR\[|ModError|Runtime error|stack traceback" "$log" 2>/dev/null)"
	warnings="$(grep -E "WARNING\[" "$log" 2>/dev/null \
		| grep -v -E "Mod name conflict detected|Will not load: |Overridden by: ")"
	mine="$(echo "$warnings" | grep -E "$pattern")"
	others="$(echo "$warnings" | grep -v -E "$pattern" | grep -i -E "deprecated|unknown|undeclared|global")"
	if [ -n "$errors" ]; then
		echo "ERREURS :"; grep -E -A 12 "ERROR\[|ModError|Runtime error" "$log" | sed 's/^/  /' | head -60
		status=1
	fi
	if [ -n "$mine" ]; then
		echo "AVERTISSEMENTS (mods étudiés ou sonde) :"
		echo "$mine" | sort | uniq -c | sort -rn | sed 's/^/  /' | head -30
		status=1
	fi
	if [ -n "$others" ]; then
		echo "Avertissements des dépendances (non bloquants, $(echo "$others" | wc -l | tr -d ' ') lignes) :"
		echo "$others" | sed -E 's/\(Property .* in entity .*\)/(…)/' | sort | uniq -c | sort -rn \
			| sed 's/^/  /' | head -8
	fi
	return $status
}

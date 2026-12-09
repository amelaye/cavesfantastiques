-- cfsim : sonde du simulateur headless des Caves fantastiques.
-- Copiée dans le monde TEMPORAIRE par sim.sh (jamais installée ailleurs). Elle charge le
-- scénario (scenario.lua, copié à côté), l'exécute une fois le serveur démarré, écrit ses
-- résultats dans <monde>/cfsim_out/ puis arrête le serveur.
-- API des scénarios : table globale `cfsim` (voir le skill luanti-headless, reference/api.md).

local modpath = core.get_modpath("cfsim")
local OUT = core.get_worldpath() .. "/cfsim_out"
core.mkdir(OUT)

local sim = {out = OUT, t0 = core.get_us_time(), added = {}}
cfsim = sim

-- Réglages transmis par sim.sh ------------------------------------------------------------

local function split(s)
	local t = {}
	for w in (s or ""):gmatch("[^,%s]+") do
		t[#t + 1] = w
	end
	return t
end
sim.split = split

sim.name = core.settings:get("cfsim_scenario") or "?"
sim.studied = split(core.settings:get("cfsim_studied"))
sim.content = split(core.settings:get("cfsim_content"))
sim.timeout = tonumber(core.settings:get("cfsim_timeout")) or 300

sim.args = {}
for pair in (core.settings:get("cfsim_args") or ""):gmatch("[^;]+") do
	local k, v = pair:match("^%s*([^=]-)%s*=%s*(.-)%s*$")
	if k and k ~= "" then
		sim.args[k] = v
	else
		sim.args[pair:match("^%s*(.-)%s*$")] = "1"
	end
end

function sim.arg(k, default)
	local v = sim.args[k]
	if v == nil or v == "" then
		return default
	end
	return v
end

function sim.num(k, default)
	return tonumber(sim.args[k]) or default
end

function sim.bool(k, default)
	local v = sim.args[k]
	if v == nil then
		return default
	end
	return v == "1" or v == "true" or v == "oui"
end

function sim.list(k, default)
	local v = sim.args[k]
	if not v or v == "" then
		return default or {}
	end
	return split(v)
end

-- Journal ----------------------------------------------------------------------------------

local TAG = "[cfsim] "

function sim.log(fmt, ...)
	core.log("action", TAG .. (select("#", ...) > 0 and fmt:format(...) or tostring(fmt)))
end

function sim.warn(fmt, ...)
	core.log("warning", TAG .. (select("#", ...) > 0 and fmt:format(...) or tostring(fmt)))
end

-- Sérialisation : toute valeur Lua devient du JSON valide ----------------------------------

local function clean(v, depth, seen)
	local t = type(v)
	if t == "number" then
		if v ~= v or v == math.huge or v == -math.huge then
			return tostring(v)
		end
		return v
	elseif t == "string" or t == "boolean" or t == "nil" then
		return v
	elseif t == "function" then
		return "<fonction>"
	elseif t == "userdata" then
		local ok, s = pcall(function() return v:to_string() end)
		return ok and s or tostring(v)
	elseif t == "table" then
		if seen[v] then
			return "<cycle>"
		end
		if depth <= 0 then
			return "<...>"
		end
		seen[v] = true
		local count, max, string_keys = 0, 0, false
		for k in pairs(v) do
			count = count + 1
			if type(k) == "number" and k >= 1 and k == math.floor(k) then
				max = math.max(max, k)
			else
				string_keys = true
			end
		end
		local out = {}
		if count > 0 and not string_keys and max == count then
			for i = 1, max do
				out[i] = clean(v[i], depth - 1, seen)
			end
		else
			for k, val in pairs(v) do
				local c = clean(val, depth - 1, seen)
				if c ~= nil then
					out[tostring(k)] = c
				end
			end
		end
		seen[v] = nil
		return out
	end
	return tostring(v)
end

function sim.clean(v, depth)
	return clean(v, depth or 12, {})
end

-- Écrit <out>/<name>.json. styled = false pour les grosses grilles (coupes, cartes).
function sim.write_json(name, value, styled)
	local json, err = core.write_json(clean(value, 12, {}), styled ~= false)
	if not json then
		error("write_json(" .. name .. ") : " .. tostring(err))
	end
	local f = assert(io.open(OUT .. "/" .. name .. ".json", "w"))
	f:write(json)
	f:close()
	sim.log("écrit %s.json (%d Ko)", name, math.ceil(#json / 1024))
end

function sim.write_text(name, text)
	local f = assert(io.open(OUT .. "/" .. name, "w"))
	f:write(text)
	f:close()
	sim.log("écrit %s (%d Ko)", name, math.ceil(#text / 1024))
end

-- Fin du scénario --------------------------------------------------------------------------

local finished = false

function sim.done(ok, message, extra)
	if finished then
		return
	end
	finished = true
	local res = {
		ok = ok and true or false,
		message = message or (ok and "terminé" or "échec"),
		scenario = sim.name,
		args = sim.args,
		duree_s = math.floor((core.get_us_time() - sim.t0) / 1e5) / 10,
	}
	for k, v in pairs(extra or {}) do
		res[k] = v
	end
	local written, err = pcall(sim.write_json, "result", res)
	if not written then
		core.log("error", TAG .. "result.json : " .. tostring(err))
	end
	sim.log("FIN %s : %s", res.ok and "OK" or "ÉCHEC", res.message)
	core.request_shutdown("cfsim : " .. res.message, false, 0)
end

function sim.fail(message)
	core.log("error", TAG .. message)
	sim.done(false, message)
end

-- Enveloppe une fonction : une erreur Lua termine le scénario en échec, avec la pile.
function sim.protect(fn)
	return function(...)
		local n, args = select("#", ...), {...}
		local ok, err = xpcall(function() return fn(unpack(args, 1, n)) end, debug.traceback)
		if not ok then
			sim.fail("erreur Lua dans le scénario : " .. tostring(err))
		end
	end
end

function sim.wait(seconds, fn, ...)
	core.after(seconds, sim.protect(fn), ...)
end

local start_fn
-- Le scénario appelle sim.start(fonction) : elle s'exécute une fois le serveur démarré.
function sim.start(fn)
	start_fn = fn
end

-- Outils ------------------------------------------------------------------------------------

-- Le mod `mod` est-il chargé ? Sinon termine le scénario en échec et renvoie false.
function sim.need(mod)
	if core.get_modpath(mod) then
		return true
	end
	sim.fail("le mod « " .. mod .. " » n'est pas chargé (sim.conf, ONLY ?)")
	return false
end

-- Le nom enregistré appartient-il aux mods inventoriés (etudie + contenu, ou la liste donnée) ?
function sim.is_content(name, mods)
	local mod = name:match("^:?([^:]+):")
	if not mod then
		return false
	end
	for _, m in ipairs(mods or sim.content) do
		if m == mod then
			return true
		end
	end
	return false
end

-- Texte d'une description dans une langue (balises de traduction et couleurs retirées).
function sim.text(s, lang)
	if type(s) ~= "string" or s == "" then
		return nil
	end
	return core.strip_colors(core.get_translated_string(lang or "fr", s))
end

-- Toutes les créatures ajoutées par core.add_entity (générateurs, LBM, scénario) sont comptées.
local add_entity = core.add_entity
core.add_entity = function(pos, name, staticdata)
	local obj = add_entity(pos, name, staticdata)
	local e = sim.added[name]
	if not e then
		e = {demandes = 0, ajoutees = 0, positions = {}}
		sim.added[name] = e
	end
	e.demandes = e.demandes + 1
	if obj then
		e.ajoutees = e.ajoutees + 1
		if #e.positions < 400 then
			e.positions[#e.positions + 1] = vector.round(pos)
		end
	end
	return obj
end

dofile(modpath .. "/regions.lua")
dofile(modpath .. "/player.lua")
dofile(modpath .. "/registry.lua")

-- Chargement du scénario -------------------------------------------------------------------

local scenario_file = modpath .. "/scenario.lua"
local load_error
local f = io.open(scenario_file, "r")
if not f then
	load_error = "aucun scénario (scenario.lua absent de la sonde)"
else
	f:close()
	local ok, err = xpcall(function() dofile(scenario_file) end, debug.traceback)
	if not ok then
		load_error = "erreur au chargement du scénario : " .. tostring(err)
	end
end

core.register_on_mods_loaded(function()
	core.after(1, function()
		if load_error then
			return sim.fail(load_error)
		end
		if not start_fn then
			return sim.fail("le scénario n'appelle pas cfsim.start(fonction)")
		end
		sim.log("scénario « %s » : départ", sim.name)
		sim.protect(start_fn)()
	end)
	core.after(sim.timeout, function()
		if not finished then
			sim.fail(("délai dépassé (%d s) : scénario inachevé"):format(sim.timeout))
		end
	end)
end)

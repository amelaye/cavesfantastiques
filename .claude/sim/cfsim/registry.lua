-- cfsim : inventaire de tout ce que les mods enregistrent (objets, nœuds, recettes, créatures...).
local sim = cfsim

-- Copie d'une définition sans ses fonctions, plus la liste des fonctions présentes.
local function describe(def, depth)
	local out, callbacks = {}, {}
	for k, v in pairs(def) do
		if type(v) == "function" then
			callbacks[#callbacks + 1] = k
		elseif k ~= "sounds" then
			out[k] = sim.clean(v, depth or 5)
		end
	end
	table.sort(callbacks)
	out.fonctions = callbacks
	return out
end

local function texts(def, out)
	for _, field in ipairs({"description", "short_description"}) do
		if type(def[field]) == "string" then
			out[field] = nil
			out[field .. "_en"] = sim.text(def[field], "en")
			out[field .. "_fr"] = sim.text(def[field], "fr")
		end
	end
end

local function sorted_keys(t, filter)
	local keys = {}
	for k, v in pairs(t) do
		if not filter or filter(k, v) then
			keys[#keys + 1] = k
		end
	end
	table.sort(keys)
	return keys
end

local function mod_of(name)
	return name:match("^:?([^:]+):") or "?"
end

-- Inventaire complet des noms appartenant aux mods `mods` (défaut : etudie + contenu).
function sim.registry(mods)
	mods = mods or sim.content
	local function mine(name)
		return type(name) == "string" and sim.is_content(name, mods)
	end
	local reg = {mods = mods, objets = {}, recettes = {}, cuisson = {}, combustibles = {},
		entites = {}, abm = {}, lbm = {}, commandes = {}, alias = {}, biomes = {},
		minerais = {}, decorations = {}}

	-- Objets et nœuds
	for _, name in ipairs(sorted_keys(core.registered_items, mine)) do
		local def = core.registered_items[name]
		local d = describe(def)
		texts(def, d)
		d.name = name
		d.mod = mod_of(name)
		reg.objets[#reg.objets + 1] = d
	end

	-- Recettes : celles qui produisent un objet des mods, puis celles qui en consomment un
	local seen = {}
	local function add_recipe(r)
		local key = core.write_json(sim.clean(r, 4)) or tostring(r)
		if not seen[key] then
			seen[key] = true
			reg.recettes[#reg.recettes + 1] = sim.clean(r, 4)
		end
	end
	for _, name in ipairs(sorted_keys(core.registered_items)) do
		for _, r in ipairs(core.get_all_craft_recipes(name) or {}) do
			local uses = mine(name)
			for _, ing in pairs(r.items or {}) do
				if mine(ing) then
					uses = true
				end
			end
			if uses then
				add_recipe(r)
			end
		end
	end

	-- Cuisson et combustibles des objets des mods
	for _, d in ipairs(reg.objets) do
		local stack = ItemStack(d.name)
		local out = core.get_craft_result({method = "cooking", width = 1, items = {stack}})
		if out and out.item and not out.item:is_empty() then
			reg.cuisson[#reg.cuisson + 1] = {entree = d.name, sortie = out.item:to_string(), temps = out.time}
		end
		local fuel = core.get_craft_result({method = "fuel", width = 1, items = {stack}})
		if fuel and fuel.time and fuel.time > 0 then
			reg.combustibles[#reg.combustibles + 1] = {objet = d.name, temps = fuel.time}
		end
	end

	-- Entités (créatures Mobs Redo, mobkit / PaleoTest, entités techniques)
	for _, name in ipairs(sorted_keys(core.registered_entities, mine)) do
		local def = core.registered_entities[name]
		local d = describe(def, 4)
		texts(def, d)
		d.name = name
		d.mod = mod_of(name)
		d.mobs_redo = def._cmi_is_mob or def.type ~= nil and def.hp_max ~= nil or nil
		d.mobkit = def.logic ~= nil or def.brainfunc ~= nil or nil
		reg.entites[#reg.entites + 1] = d
	end

	-- ABM et LBM (croissance, apparitions, transformations)
	local function owned(def)
		return def.mod_origin and sim.is_content(def.mod_origin .. ":", mods)
	end
	for _, def in ipairs(core.registered_abms) do
		if owned(def) then
			reg.abm[#reg.abm + 1] = describe(def, 3)
		end
	end
	for _, def in ipairs(core.registered_lbms) do
		if owned(def) then
			reg.lbm[#reg.lbm + 1] = describe(def, 3)
		end
	end

	-- Commandes de chat
	for _, name in ipairs(sorted_keys(core.registered_chatcommands)) do
		local def = core.registered_chatcommands[name]
		if owned(def) then
			reg.commandes[#reg.commandes + 1] = {
				name = name, mod = def.mod_origin, params = sim.text(def.params, "fr"),
				description_en = sim.text(def.description, "en"), description_fr = sim.text(def.description, "fr"),
				privs = def.privs,
			}
		end
	end

	-- Alias, biomes, minerais, décorations qui citent un nom des mods
	for _, name in ipairs(sorted_keys(core.registered_aliases)) do
		local target = core.registered_aliases[name]
		if mine(name) or mine(target) then
			reg.alias[#reg.alias + 1] = {alias = name, cible = target}
		end
	end
	local function cites(def)
		local found = false
		local function walk(v, depth)
			if found or depth > 4 then
				return
			end
			if type(v) == "string" then
				found = mine(v)
			elseif type(v) == "table" then
				for _, x in pairs(v) do
					walk(x, depth + 1)
				end
			end
		end
		walk(def, 0)
		return found
	end
	for _, def in pairs(core.registered_biomes) do
		if cites(def) then reg.biomes[#reg.biomes + 1] = describe(def, 3) end
	end
	for _, def in pairs(core.registered_ores) do
		if cites(def) then reg.minerais[#reg.minerais + 1] = describe(def, 3) end
	end
	for _, def in pairs(core.registered_decorations) do
		if cites(def) then reg.decorations[#reg.decorations + 1] = describe(def, 3) end
	end
	return reg
end

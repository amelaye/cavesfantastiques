-- Ce que contiennent les coffres des caves : on remplit `n` coffres de chaque sorte avec les vraies
-- fonctions des mods, puis on compte, pour chaque objet, la part des coffres qui en contiennent et
-- les quantités trouvées.
--   Caves friandises : friandises.stock_chest(inv, "loot" | "treasure") — maisons et tours / château.
--   Paléocaves : paleocave.structures.fill_chests(positions) — coffres des ruines, posés en plein ciel.
--   Caves patates : cavepatate.fill_loot(pos) — marqueurs cavepatate:loot (silos, galeries, chaumières) et
--   cavepatate:loot_rich (arène, église), posés en plein ciel puis changés en coffres garnis par le mod.
-- Arguments : n=500 (coffres par sorte)
-- Résultat : butins.json  { cave = { sorte = { coffres, piles_moyennes, objets = [ {name, nom_fr,
--            presence (% des coffres), min, max, moyenne (quand présent)} ] } } }
-- timeout: 300
local sim = cfsim

local function tally(results, inv)
	results.coffres = results.coffres + 1
	local seen = {}
	for _, stack in ipairs(inv:get_list("main")) do
		if not stack:is_empty() then
			local name, count = stack:get_name(), stack:get_count()
			results.piles = results.piles + 1
			local e = results.par_objet[name]
			if not e then
				e = {name = name, coffres = 0, total = 0, min = count, max = count}
				results.par_objet[name] = e
			end
			e.total = e.total + count
			e.min, e.max = math.min(e.min, count), math.max(e.max, count)
			if not seen[name] then
				seen[name] = true
				e.coffres = e.coffres + 1
			end
		end
	end
end

local function new_results()
	return {coffres = 0, piles = 0, par_objet = {}}
end

local function finish(r)
	local list = {}
	for _, e in pairs(r.par_objet) do
		list[#list + 1] = {
			name = e.name,
			nom_fr = sim.text((core.registered_items[e.name] or {}).description, "fr"),
			presence = math.floor(1000 * e.coffres / r.coffres + 0.5) / 10,
			min = e.min, max = e.max,
			moyenne = math.floor(10 * e.total / e.coffres + 0.5) / 10,
		}
	end
	table.sort(list, function(a, b) return a.presence > b.presence end)
	return {coffres = r.coffres, piles_moyennes = math.floor(10 * r.piles / r.coffres + 0.5) / 10, objets = list}
end

sim.start(function()
	local n = sim.num("n", 500)
	local out = {}
	if friandises and friandises.stock_chest then
		local inv = core.create_detached_inventory("cfsim_butins", {})
		inv:set_size("main", 32)
		out.caves_friandises = {}
		for _, kind in ipairs({"loot", "treasure"}) do
			local r = new_results()
			for _ = 1, n do
				inv:set_list("main", {})
				inv:set_size("main", 32)
				friandises.stock_chest(inv, kind)
				tally(r, inv)
			end
			out.caves_friandises[kind] = finish(r)
			sim.log("Caves friandises, coffres « %s » : %d piles en moyenne, %d objets différents", kind,
				out.caves_friandises[kind].piles_moyennes, #out.caves_friandises[kind].objets)
		end
	end
	local function report()
		sim.write_json("butins", out)
		sim.done(true, ("%d coffres par sorte"):format(n))
	end
	-- coffres posés sur une grille en plein ciel (la graine du butin dépend de la position)
	local side = math.ceil(math.sqrt(n))
	local function grid(y)
		local list = {}
		for i = 0, n - 1 do
			list[#list + 1] = {x = 2 * (i % side), y = y, z = 2 * math.floor(i / side)}
		end
		return list
	end
	-- Caves patates : le marqueur de chaque sorte, remplacé par un coffre garni par le mod
	local function potato_chests()
		if not (rawget(_G, "cavepatate") and cavepatate.fill_loot) then
			return report()
		end
		local p1, p2 = {x = 0, y = 1210, z = 0}, {x = 2 * side, y = 1220, z = 2 * side}
		sim.emerge(p1, p2, function()
			out.caves_patates = {}
			for _, kind in ipairs({{"commun", "cavepatate:loot", 1210}, {"riche", "cavepatate:loot_rich", 1220}}) do
				local r = new_results()
				for _, pos in ipairs(grid(kind[3])) do
					core.set_node(pos, {name = kind[2]})
					cavepatate.fill_loot(pos)
					tally(r, core.get_meta(pos):get_inventory())
				end
				out.caves_patates[kind[1]] = finish(r)
				sim.log("Caves patates, coffres « %s » : %d piles en moyenne, %d objets différents", kind[1],
					out.caves_patates[kind[1]].piles_moyennes, #out.caves_patates[kind[1]].objets)
			end
			report()
		end)
	end
	if not (paleocave and paleocave.structures and paleocave.structures.fill_chests) then
		return potato_chests()
	end
	-- coffres des ruines des Paléocaves
	local p1, p2 = {x = 0, y = 1200, z = 0}, {x = 2 * side, y = 1200, z = 2 * side}
	sim.emerge(p1, p2, function()
		local list = grid(1200)
		for _, pos in ipairs(list) do
			core.set_node(pos, {name = "default:chest"})
		end
		paleocave.structures.fill_chests(list)
		local r = new_results()
		for _, pos in ipairs(list) do
			tally(r, core.get_meta(pos):get_inventory())
		end
		out.paleocaves = {ruines = finish(r)}
		sim.log("Paléocaves, coffres des ruines : %d piles en moyenne, %d objets différents",
			out.paleocaves.ruines.piles_moyennes, #out.paleocaves.ruines.objets)
		potato_chests()
	end)
end)

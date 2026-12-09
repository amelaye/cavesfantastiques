-- Ce que contiennent les coffres des caves : on remplit `n` coffres de chaque sorte avec les vraies
-- fonctions des mods, puis on compte, pour chaque objet, la part des coffres qui en contiennent et
-- les quantités trouvées.
--   Caves friandises : friandises.stock_chest(inv, "loot" | "treasure") — maisons et tours / château.
--   Paléocaves : paleocave.structures.fill_chests(positions) — coffres des ruines, posés en plein ciel.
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
	if not (paleocave and paleocave.structures and paleocave.structures.fill_chests) then
		return report()
	end
	-- coffres des ruines : posés sur une grille en plein ciel (la graine du butin dépend de la position)
	local side = math.ceil(math.sqrt(n))
	local p1, p2 = {x = 0, y = 1200, z = 0}, {x = 2 * side, y = 1200, z = 2 * side}
	sim.emerge(p1, p2, function()
		local list = {}
		for i = 0, n - 1 do
			local pos = {x = 2 * (i % side), y = 1200, z = 2 * math.floor(i / side)}
			core.set_node(pos, {name = "default:chest"})
			list[#list + 1] = pos
		end
		paleocave.structures.fill_chests(list)
		local r = new_results()
		for _, pos in ipairs(list) do
			tally(r, core.get_meta(pos):get_inventory())
		end
		out.paleocaves = {ruines = finish(r)}
		sim.log("Paléocaves, coffres des ruines : %d piles en moyenne, %d objets différents",
			out.paleocaves.ruines.piles_moyennes, #out.paleocaves.ruines.objets)
		report()
	end)
end)

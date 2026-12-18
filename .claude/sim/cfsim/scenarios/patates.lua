-- Une cave à patates (cavepatate) générée pour de vrai : liste des caves de toute la carte
-- (cavepatate.cave.get, une par cellule), avec les sites de leurs hameaux et de leur arène
-- (cave.hamlet_sites, cave.arena_site), puis la cave choisie : coupe verticale par le centre,
-- comptage des nœuds, positions des coffres, piédestaux, foyers des créatures et machines.
-- mode=coupe (défaut) : seule une bande de 2×epaisseur+1 nœuds autour du plan de coupe est générée
-- mode=complete : toute la cave, plus la carte du sol vue de dessus (plusieurs minutes)
-- Arguments : x=0 z=0 (point de recherche), n=1 (n-ième cave la plus proche), mode=coupe|complete,
--             epaisseur=8, axe=z (plan z = centre ; x : plan x = centre ; xz : les deux), lumiere=1
-- Résultats : caves.json, cave.json, coupe_z.json et/ou coupe_x.json, noeuds.json, reperes.json,
--             carte.json (mode complete), creatures.json (entités ajoutées)
-- timeout: 1800
local sim = cfsim

local MARKERS = {
	"default:chest", "cavepatate:loot", "cavepatate:loot_rich", "cavepatate:pedestal",
	"cavepatate:fun_fry_spawn", "cavepatate:germinator_spawn", "cavepatate:patatastrophe_spawn",
	"cavepatate:fryer", "cavepatate:potato_slicer", "cavepatate:tuber_fruit", "cavepatate:mighty_potato",
	"cavepatate:frying_oil_source", "cavepatate:blighted_head",
}

local function site(s)
	return s and {x = s.x, y = s.y, z = s.z} or nil
end

sim.start(function()
	if not sim.need("cavepatate") then return end
	local cave = cavepatate.cave
	local limit = tonumber(core.get_mapgen_setting("mapgen_limit")) or 31000
	local from = {x = sim.num("x", 0), y = 0, z = sim.num("z", 0)}
	local all = {}
	for cx = math.floor(-limit / cave.CELL), math.floor((limit - 1) / cave.CELL) do
		for cz = math.floor(-limit / cave.CELL), math.floor((limit - 1) / cave.CELL) do
			local cav = cave.get(cx, cz)
			if cav and math.abs(cav.x) <= limit and math.abs(cav.z) <= limit then
				local hamlets = {}
				for _, h in ipairs(cave.hamlet_sites(cav)) do
					hamlets[#hamlets + 1] = site(h)
				end
				all[#all + 1] = {x = cav.x, y = cav.y, z = cav.z, rx = cav.rx, ry = cav.ry, rz = cav.rz,
					ext = cav.ext, floor_base = cav.floor_base, water_level = cav.water_level, cellule = {cx, cz},
					hameaux = hamlets, arene = site(cave.arena_site(cav)),
					distance = math.floor(math.sqrt((cav.x - from.x) ^ 2 + (cav.z - from.z) ^ 2))}
			end
		end
	end
	table.sort(all, function(a, b) return a.distance < b.distance end)
	sim.write_json("caves", {mapgen_limit = limit, cellule = cave.CELL, ymin = cave.YMIN, ymax = cave.YMAX,
		depuis = from, caves = all})
	sim.log("%d caves à patates dans la carte (±%d)", #all, limit)
	for k, c in ipairs(all) do
		sim.log("  cave %d : (%d, %d, %d), rayons %d×%d×%d, %d hameaux, arène %s", k, c.x, c.y, c.z, c.rx, c.ry, c.rz,
			#c.hameaux, c.arene and core.pos_to_string(c.arene) or "aucune")
	end
	local cav = all[sim.num("n", 1)]
	if not cav then
		return sim.fail("pas de cave n°" .. sim.num("n", 1))
	end
	local e = cav.ext
	local center = {x = cav.x, y = cav.y, z = cav.z}
	sim.write_json("cave", cav)

	local mode, axe, t = sim.arg("mode", "coupe"), sim.arg("axe", "z"), sim.num("epaisseur", 8)
	local p1 = {x = cav.x - e.x, y = cav.y - e.y, z = cav.z - e.z}
	local p2 = {x = cav.x + e.x, y = cav.y + e.y, z = cav.z + e.z}
	local boxes = {}
	if mode == "complete" then
		boxes[1] = {p1, p2}
	else
		if axe:find("z") then
			boxes[#boxes + 1] = {{x = p1.x, y = p1.y, z = cav.z - t}, {x = p2.x, y = p2.y, z = cav.z + t}}
		end
		if axe:find("x") then
			boxes[#boxes + 1] = {{x = cav.x - t, y = p1.y, z = p1.z}, {x = cav.x + t, y = p2.y, z = p2.z}}
		end
	end
	local pending = #boxes
	local function report()
		sim.export_sections(axe, center, e.x, e.z, p1.y, p2.y, sim.bool("lumiere", true))
		local counts, markers, totals = {}, {}, {}
		for _, b in ipairs(boxes) do
			for name, n in pairs(sim.count_nodes(b[1], b[2])) do
				counts[name] = (counts[name] or 0) + n
			end
			local found, tot = sim.find_nodes(b[1], b[2], MARKERS, 100)
			for name, list in pairs(found) do
				markers[name] = markers[name] or {}
				for _, pos in ipairs(list) do markers[name][#markers[name] + 1] = pos end
				totals[name] = (totals[name] or 0) + (tot[name] or 0)
			end
		end
		sim.write_json("noeuds", {zones = boxes, comptes = sim.top(counts)})
		sim.write_json("reperes", {totaux = totals, positions = markers})
		sim.log("nœuds : %s", sim.summary(counts, 25))
		sim.log("repères : %s", sim.summary(totals))
		if mode == "complete" then
			sim.write_json("carte", sim.surface_map(p1, p2), false)
		end
		sim.write_json("creatures", sim.added)
		sim.log("entités ajoutées : %s", next(sim.added) and "" or "aucune")
		for name, a in pairs(sim.added) do
			sim.log("  %s : %d/%d", name, a.ajoutees, a.demandes)
		end
		sim.done(true, ("cave à patates %s (%s)"):format(core.pos_to_string(center), mode))
	end
	for _, b in ipairs(boxes) do
		sim.emerge(b[1], b[2], function()
			pending = pending - 1
			if pending == 0 then
				report()
			end
		end)
	end
end)

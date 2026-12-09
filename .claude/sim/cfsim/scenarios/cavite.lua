-- Une cavité de friandises générée pour de vrai : position et dimensions (friandises.get_cavity),
-- liste des cavités de toute la carte, coupe verticale par le centre, comptage des nœuds,
-- positions des coffres, sundrops et repères de bonshommes en pain d'épices.
-- mode=coupe (défaut) : seule une bande de 2×epaisseur+1 nœuds autour du plan de coupe est générée
-- mode=complete : toute la cavité, plus la carte du sol vue de dessus (plusieurs minutes)
-- Arguments : x=0 z=0 (point de recherche), n=1 (n-ième cavité la plus proche), mode=coupe|complete,
--             epaisseur=8, axe=z (plan z = centre ; x : plan x = centre ; xz : les deux), lumiere=1
-- Résultats : cavite.json, cavites.json, coupe_z.json et/ou coupe_x.json, noeuds.json,
--             reperes.json, carte.json (mode complete), creatures.json (entités ajoutées)
-- timeout: 900
local sim = cfsim

local MARKERS = {
	"friandises:gingerbread_chest_loot", "friandises:gingerbread_chest_treasure", "friandises:gingerbread_chest",
	"friandises:gingerbread_man_spawn", "friandises:sundrop", "friandises:regalisse_log",
	"friandises:bottle_cap", "friandises:lollipop_stick",
}

sim.start(function()
	if not sim.need("friandises") then return end
	local limit = tonumber(core.get_mapgen_setting("mapgen_limit")) or 31000
	local cell = tonumber(core.settings:get("friandises_cavity_cell_size")) or 5000
	local from = {x = sim.num("x", 0), y = 0, z = sim.num("z", 0)}
	local all = {}
	for cx = math.floor(-limit / cell), math.floor((limit - 1) / cell) do
		for cz = math.floor(-limit / cell), math.floor((limit - 1) / cell) do
			local cav = friandises.get_cavity(cx, cz)
			if cav then
				all[#all + 1] = {x = cav.x, y = cav.y, z = cav.z, rx = cav.rx, ry = cav.ry, rz = cav.rz,
					ext = cav.ext, soda_level = cav.soda_level, floor_base = cav.floor_base, cellule = {cx, cz},
					distance = math.floor(math.sqrt((cav.x - from.x) ^ 2 + (cav.z - from.z) ^ 2))}
			end
		end
	end
	table.sort(all, function(a, b) return a.distance < b.distance end)
	sim.write_json("cavites", {mapgen_limit = limit, cellule = cell, depuis = from, cavites = all})
	sim.log("%d cavités dans la carte (±%d)", #all, limit)
	local cav = all[sim.num("n", 1)]
	if not cav then
		return sim.fail("pas de cavité n°" .. sim.num("n", 1))
	end
	local e = cav.ext
	local center = {x = cav.x, y = cav.y, z = cav.z}
	sim.log("cavité choisie : %s, rayons %d×%d×%d, soda à %d", core.pos_to_string(center), cav.rx, cav.ry, cav.rz,
		cav.soda_level)
	sim.write_json("cavite", cav)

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
		sim.done(true, ("cavité %s (%s)"):format(core.pos_to_string(center), mode))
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

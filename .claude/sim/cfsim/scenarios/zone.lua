-- Zone quelconque : génère la boîte x1,y1,z1 → x2,y2,z2, puis exporte ce qui est demandé.
-- Arguments : x1= y1= z1= x2= y2= z2= (obligatoires),
--             coupe=z:<z> ou x:<x> (coupe verticale dans ce plan, sur toute la boîte),
--             carte=haut|bas (sol ou plafond vu de dessus), noeuds=1 (comptage, défaut 1),
--             cherche=mod:a,mod:b (positions de ces nœuds), lumiere=1
-- Résultats : zone.json, coupe_<axe>.json, carte.json, noeuds.json, reperes.json, creatures.json
-- timeout: 600
local sim = cfsim

sim.start(function()
	local v = {}
	for _, k in ipairs({"x1", "y1", "z1", "x2", "y2", "z2"}) do
		v[k] = sim.num(k)
		if not v[k] then
			return sim.fail("argument manquant : " .. k .. "= (x1 y1 z1 x2 y2 z2 obligatoires)")
		end
	end
	local p1 = {x = math.min(v.x1, v.x2), y = math.min(v.y1, v.y2), z = math.min(v.z1, v.z2)}
	local p2 = {x = math.max(v.x1, v.x2), y = math.max(v.y1, v.y2), z = math.max(v.z1, v.z2)}
	sim.write_json("zone", {p1 = p1, p2 = p2, args = sim.args})
	sim.emerge(p1, p2, function()
		local cut = sim.arg("coupe")
		if cut then
			local axis, at = cut:match("^([xz]):(-?%d+)$")
			if not axis then
				return sim.fail("coupe=" .. cut .. " : attendu z:<nombre> ou x:<nombre>")
			end
			at = tonumber(at)
			local s = axis == "z" and sim.section("z", at, p1.x, p2.x, p1.y, p2.y, {light = sim.bool("lumiere", true)})
				or sim.section("x", at, p1.z, p2.z, p1.y, p2.y, {light = sim.bool("lumiere", true)})
			sim.write_json("coupe_" .. axis, s, false)
		end
		local map = sim.arg("carte")
		if map then
			sim.write_json("carte", sim.surface_map(p1, p2, {from = map}), false)
		end
		if sim.bool("noeuds", true) then
			local counts = sim.count_nodes(p1, p2)
			sim.write_json("noeuds", {zone = {p1, p2}, comptes = sim.top(counts)})
			sim.log("nœuds : %s", sim.summary(counts, 25))
		end
		local wanted = sim.list("cherche")
		if #wanted > 0 then
			local found, totals = sim.find_nodes(p1, p2, wanted, 200)
			sim.write_json("reperes", {totaux = totals, positions = found})
		end
		sim.write_json("creatures", sim.added)
		sim.done(true, ("zone %s → %s"):format(core.pos_to_string(p1), core.pos_to_string(p2)))
	end)
end)

-- Export d'une zone générée pour les photos F12 (caméra headless .claude/outils/camera.mjs) : blocs (index
-- dans la palette, uint16 petit-boutiste), lumière (0-15) et param2 de chaque nœud, compressés (deflate) par
-- le moteur, plus les créatures présentes.
--   Paléocaves : les créatures sont celles que le générateur pose (comptées dans core.add_entity).
--   Caves friandises (creatures=1) : elles ne naissent qu'à l'arrivée d'un joueur ; la sonde les pose là où le
--   mod les fait naître : bonshommes sur leurs repères, poissons dans le soda, oursons près des regalisses,
--   ronds de gelée sur le glaçage.
--   Caves patates (creatures=1) : la sonde appelle les fonctions d'apparition du mod sur ses marqueurs (maisons
--   des Fun frites, terriers des Germinators, repaires des Patatastrophes), comme quand un joueur arrive.
-- Arguments : x1= y1= z1= x2= y2= z2= (boîte, obligatoire), creatures=1, sortie=vue-<nom> (dossier de data/)
-- Résultats : vue.json (boîte, palette, créatures), noeuds.bin.z, lumiere.bin.z, param2.bin.z
-- timeout: 900
local sim = cfsim

local function pick_texture(def, rng)
	local list = def.texture_list or def.male_textures or def.female_textures
	if type(list) == "table" and #list > 0 then
		local t = list[rng:next(1, #list)]
		return type(t) == "table" and t[1] or t
	end
	local props = def.initial_properties or def
	local t = props.textures and props.textures[1]
	return type(t) == "table" and t[1] or t
end

local function creature(name, pos, rng)
	local def = core.registered_entities[name]
	if not def then
		return nil
	end
	local props = def.initial_properties or def
	return {
		name = name, pos = pos, yaw = rng:next(0, 628) / 100,
		mesh = props.mesh, texture = pick_texture(def, rng),
		visual_size = props.visual_size or {x = 1, y = 1}, collisionbox = props.collisionbox,
	}
end

-- Sol libre près de p (sol solide, deux nœuds d'air au-dessus), dans un rayon r : position des pieds ou nil.
local function free_floor(p, r, rng)
	for _ = 1, 30 do
		local q = {x = p.x + rng:next(-r, r), y = p.y + 4, z = p.z + rng:next(-r, r)}
		for y = q.y, q.y - 12, -1 do
			local below = core.get_node({x = q.x, y = y - 1, z = q.z}).name
			local here = core.get_node({x = q.x, y = y, z = q.z}).name
			local above = core.get_node({x = q.x, y = y + 1, z = q.z}).name
			local bdef = core.registered_nodes[below]
			local liquid = bdef and bdef.liquidtype and bdef.liquidtype ~= "none"
			if (here == "air" or here == "friandises:cavity_light") and (above == "air"
					or above == "friandises:cavity_light") and bdef and bdef.walkable and not liquid then
				return {x = q.x, y = y - 0.5, z = q.z}
			end
		end
	end
end

-- Créatures des Caves friandises, posées là où le mod les fait naître.
local function friandises_creatures(p1, p2, rng, out)
	local found = sim.find_nodes(p1, p2, {"friandises:gingerbread_man_spawn", "friandises:purple_soda_source",
		"friandises:regalisse_log", "friandises:frosting_pink"}, 4000)
	for _, pos in ipairs(found["friandises:gingerbread_man_spawn"] or {}) do
		for _ = 1, 2 do
			local f = free_floor(pos, 3, rng)
			if f then
				out[#out + 1] = creature("friandises:gingerbread_hopper", vector.add(f, {x = 0, y = 0.01, z = 0}), rng)
			end
		end
	end
	local soda = found["friandises:purple_soda_source"] or {}
	for i = 1, math.min(14, math.floor(#soda / 40)) do
		local s = soda[rng:next(1, #soda)]
		local above = core.get_node({x = s.x, y = s.y + 1, z = s.z}).name
		if above == "friandises:purple_soda_source" then
			out[#out + 1] = creature("friandises:sweetish_fish", {x = s.x, y = s.y + 0.2, z = s.z}, rng)
		end
	end
	local logs = found["friandises:regalisse_log"] or {}
	local bears = 0
	for _ = 1, 40 do
		if bears >= 6 or #logs == 0 then break end
		local l = logs[rng:next(1, #logs)]
		local f = free_floor(l, 6, rng)
		if f then
			out[#out + 1] = creature("friandises:gummy_bear", vector.add(f, {x = 0, y = 0.01, z = 0}), rng)
			bears = bears + 1
		end
	end
	local pink = found["friandises:frosting_pink"] or {}
	for _ = 1, math.min(3, #pink) do
		local c = pink[rng:next(1, #pink)]
		for _ = 1, 3 do
			local f = free_floor(c, 3, rng)
			if f then
				out[#out + 1] = creature("friandises:jelly_ring", vector.add(f, {x = 0, y = 0.01, z = 0}), rng)
			end
		end
	end
end

-- Créatures des Caves patates : les fonctions d'apparition du mod (cavepatate.spawn_*), sur ses marqueurs.
local POTATO_SPAWNERS = {
	["cavepatate:fun_fry_spawn"] = "spawn_fun_fries",
	["cavepatate:germinator_spawn"] = "spawn_germinators",
	["cavepatate:patatastrophe_spawn"] = "spawn_patatastrophes",
}
local function potato_creatures(p1, p2)
	local cp = rawget(_G, "cavepatate")
	if not cp then
		return 0
	end
	local markers = {}
	for n in pairs(POTATO_SPAWNERS) do
		markers[#markers + 1] = n
	end
	local found = sim.find_nodes(p1, p2, markers, 400)
	local n = 0
	for marker, fname in pairs(POTATO_SPAWNERS) do
		for _, pos in ipairs(found[marker] or {}) do
			if cp[fname] then
				sim.forceload(pos, pos)
				cp[fname](pos)
				n = n + 1
			end
		end
	end
	return n
end

local finish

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
	-- les Paléocaves choisissent l'emplacement de leurs cavernes là où rien n'est encore généré : le leur
	-- demander avant de générer la zone, sur une carte vierge (comme le scénario caverne)
	local pc = rawget(_G, "paleocave")
	if pc and pc.caves and pc.caves.get_levels then
		local l = pc.caves.get_levels()[1]
		if l then
			sim.log("cavernes primordiales placées (la première en %d, %d)", l.x, l.z)
		end
	end
	local W, H, D = p2.x - p1.x + 1, p2.y - p1.y + 1, p2.z - p1.z + 1
	sim.log("zone %d × %d × %d = %.1f millions de nœuds", W, H, D, W * H * D / 1e6)
	sim.emerge(p1, p2, function()
		-- blocs, lumière, param2 : x varie le plus vite, puis y, puis z
		local index, names = {}, {}
		local nodes, lights, params = {}, {}, {}
		local vm, data, light, p2data = core.get_voxel_manip(), {}, {}, {}
		local char, floor = string.char, math.floor
		for z0 = p1.z, p2.z, 16 do
			local z1 = math.min(z0 + 15, p2.z)
			local e1, e2 = vm:read_from_map({x = p1.x, y = p1.y, z = z0}, {x = p2.x, y = p2.y, z = z1})
			local area = VoxelArea:new({MinEdge = e1, MaxEdge = e2})
			data, light, p2data = vm:get_data(data), vm:get_light_data(light), vm:get_param2_data(p2data)
			local cn, cl, cp = {}, {}, {}
			for z = z0, z1 do
				for y = p1.y, p2.y do
					local vi = area:index(p1.x, y, z)
					for _ = 1, W do
						local cid = data[vi]
						local k = index[cid]
						if not k then
							names[#names + 1] = core.get_name_from_content_id(cid)
							k = #names - 1
							index[cid] = k
						end
						cn[#cn + 1] = char(k % 256, floor(k / 256))
						cl[#cl + 1] = char(light[vi] % 16)
						cp[#cp + 1] = char(p2data[vi])
						vi = vi + 1
					end
				end
			end
			nodes[#nodes + 1] = table.concat(cn)
			lights[#lights + 1] = table.concat(cl)
			params[#params + 1] = table.concat(cp)
		end
		local function save(name, parts)
			local raw = table.concat(parts)
			local packed = core.compress(raw, "deflate")
			local f = assert(io.open(sim.out .. "/" .. name, "wb"))
			f:write(packed)
			f:close()
			sim.log("écrit %s (%d Ko, %d Ko décompressé)", name, math.ceil(#packed / 1024), math.ceil(#raw / 1024))
		end
		save("noeuds.bin.z", nodes)
		save("lumiere.bin.z", lights)
		save("param2.bin.z", params)
		-- les générateurs posent leurs créatures un peu après l'écriture de chaque morceau de carte :
		-- attendre que leur nombre ne bouge plus (3 s de suite, 20 s au plus)
		local last, stable, waited = -1, 0, 0
		local function settle()
			local n = 0
			for _, a in pairs(sim.added) do
				n = n + a.ajoutees
			end
			stable = n == last and stable + 1 or 0
			last, waited = n, waited + 1
			if stable < 3 and waited < 20 then
				return sim.wait(1, settle)
			end
			sim.log("créatures posées par les générateurs : %d (après %d s)", n, waited)
			finish()
		end
		if sim.bool("creatures", false) and rawget(_G, "cavepatate") then
			sim.log("marqueurs de créatures des Caves patates : %d", potato_creatures(p1, p2))
		end
		finish = function()
		local rng = PcgRandom(p1.x * 7 + p1.z * 13 + p1.y)
		local list = {}
		for name, a in pairs(sim.added) do
			for _, pos in ipairs(a.positions) do
				if pos.x >= p1.x and pos.x <= p2.x and pos.y >= p1.y and pos.y <= p2.y and pos.z >= p1.z
						and pos.z <= p2.z then
					-- Caves patates : apparues au milieu du nœud d'air au-dessus du sol, elles s'y posent
					local feet = name:find("^cavepatate:") and vector.offset(pos, 0, -0.49, 0) or pos
					list[#list + 1] = creature(name, feet, rng)
				end
			end
		end
		if sim.bool("creatures", false) and core.get_modpath("friandises") then
			friandises_creatures(p1, p2, rng, list)
		end
		local counts = {}
		for _, c in ipairs(list) do
			counts[c.name] = (counts[c.name] or 0) + 1
		end
		sim.log("créatures : %s", sim.summary(counts))
		sim.write_json("vue", {
			p1 = p1, p2 = p2, taille = {W, H, D}, ordre = "x puis y puis z", names = names,
			creatures = list, creatures_posees_par_la_sonde = sim.bool("creatures", false),
		})
		sim.done(true, ("zone de %d × %d × %d exportée, %d créatures"):format(W, H, D, #list))
		end
		settle()
	end)
end)

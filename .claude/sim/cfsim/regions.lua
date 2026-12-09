-- cfsim : génération et lecture de régions de la carte (coupes, cartes, comptages).
local sim = cfsim

local function area_of(e1, e2)
	return VoxelArea:new({MinEdge = e1, MaxEdge = e2})
end

-- Nœuds « vides » : air et nœuds invisibles (drawtype airlike, comme les lumières de caverne).
local void_cache
function sim.void_ids()
	if not void_cache then
		void_cache = {[core.CONTENT_AIR] = true}
		for name, def in pairs(core.registered_nodes) do
			if def.drawtype == "airlike" then
				void_cache[core.get_content_id(name)] = true
			end
		end
	end
	return void_cache
end

-- Génère la zone p1..p2 (core.emerge_area), puis appelle done(secondes, blocs) une seconde
-- plus tard (les core.after des générateurs, comme l'ajout de créatures, ont alors tourné).
function sim.emerge(p1, p2, done)
	p1, p2 = vector.round(p1), vector.round(p2)
	local t0, total, last, failed = core.get_us_time(), nil, -10, 0
	sim.log("génération de %s à %s", core.pos_to_string(p1), core.pos_to_string(p2))
	core.emerge_area(p1, p2, function(_, action, remaining)
		total = total or remaining + 1
		if action == core.EMERGE_CANCELLED or action == core.EMERGE_ERRORED then
			failed = failed + 1
		end
		local pct = math.floor(100 * (total - remaining) / total)
		if pct >= last + 20 and remaining > 0 then
			last = pct
			sim.log("génération : %d %% (%d blocs)", pct, total)
		end
		if remaining == 0 then
			local secs = (core.get_us_time() - t0) / 1e6
			sim.log("zone générée en %.1f s (%d blocs de 16³%s)", secs, total,
				failed > 0 and (", " .. failed .. " en échec") or "")
			sim.wait(1, done, secs, total)
		end
	end)
end

-- Garde actifs les blocs de p1..p2 (les entités y vivent, les ABM y tournent).
function sim.forceload(p1, p2)
	local ok, refused = 0, 0
	for x = math.floor(p1.x / 16), math.floor(p2.x / 16) do
		for y = math.floor(p1.y / 16), math.floor(p2.y / 16) do
			for z = math.floor(p1.z / 16), math.floor(p2.z / 16) do
				if core.forceload_block({x = x * 16, y = y * 16, z = z * 16}, true) then
					ok = ok + 1
				else
					refused = refused + 1
				end
			end
		end
	end
	if refused > 0 then
		sim.warn("forceload : %d blocs refusés (max_forceloaded_blocks)", refused)
	end
	return ok, refused
end

-- Table de correspondance content id -> index (base 0) dans `names`, créée au fil de la lecture.
local function palette()
	local index, names = {}, {}
	return names, function(cid)
		local k = index[cid]
		if not k then
			names[#names + 1] = core.get_name_from_content_id(cid)
			k = #names - 1
			index[cid] = k
		end
		return k
	end
end

-- Coupe verticale d'un nœud d'épaisseur.
--   axis = "z" : plan z = fixed, horizontale = x (h1..h2) ; axis = "x" : plan x = fixed, horizontale = z.
--   opts.light : ajoute la lumière (0-15) de chaque nœud.
-- rows[1] est la rangée du haut (y2) ; chaque valeur est un index (base 0) dans names.
function sim.section(axis, fixed, h1, h2, y1, y2, opts)
	opts = opts or {}
	local p1, p2
	if axis == "z" then
		p1, p2 = {x = h1, y = y1, z = fixed}, {x = h2, y = y2, z = fixed}
	else
		p1, p2 = {x = fixed, y = y1, z = h1}, {x = fixed, y = y2, z = h2}
	end
	local vm = core.get_voxel_manip()
	local area = area_of(vm:read_from_map(p1, p2))
	local data = vm:get_data()
	local light = opts.light and vm:get_light_data()
	local names, id = palette()
	local rows, lrows = {}, {}
	for y = y2, y1, -1 do
		local row, lrow = {}, {}
		for h = h1, h2 do
			local vi = axis == "z" and area:index(h, y, fixed) or area:index(fixed, y, h)
			row[#row + 1] = id(data[vi])
			if light then
				lrow[#lrow + 1] = light[vi] % 16
			end
		end
		rows[#rows + 1] = row
		lrows[#lrows + 1] = light and lrow or nil
	end
	return {
		type = "coupe", axis = axis, fixed = fixed,
		h_min = h1, h_max = h2, y_min = y1, y_max = y2,
		width = h2 - h1 + 1, height = y2 - y1 + 1,
		horizontale = axis == "z" and "x" or "z",
		names = names, rows = rows, light = light and lrows or nil,
		note = "rows[1] = y_max (haut) ; valeur = index (base 0) dans names",
	}
end

-- Carte vue de dessus : pour chaque colonne de p1..p2, en partant de p2.y (opts.from = "haut", défaut)
-- ou de p1.y (opts.from = "bas") : premier nœud non vide après le premier vide rencontré, et sa hauteur.
-- Depuis le haut, c'est le sol d'une caverne (ou la surface d'un lac) ; depuis le bas, son plafond.
-- -1 : colonne sans vide (roche pleine). rows[1] = z_max (nord en haut).
function sim.surface_map(p1, p2, opts)
	opts = opts or {}
	local down = opts.from ~= "bas"
	local void = sim.void_ids()
	local names, id = palette()
	local rows, heights = {}, {}
	local vm, buf = core.get_voxel_manip(), {}
	local zmax = p2.z
	for z1 = zmax, p1.z, -16 do
		local z0 = math.max(z1 - 15, p1.z)
		local area = area_of(vm:read_from_map({x = p1.x, y = p1.y, z = z0}, {x = p2.x, y = p2.y, z = z1}))
		local data = vm:get_data(buf)
		local step = down and -area.ystride or area.ystride
		for z = z1, z0, -1 do
			local row, hrow = {}, {}
			for x = p1.x, p2.x do
				local y = down and p2.y or p1.y
				local vi = area:index(x, y, z)
				local seen_void, k, fy = false, -1, -1
				for _ = p1.y, p2.y do
					local cid = data[vi]
					if void[cid] then
						seen_void = true
					elseif seen_void and cid ~= core.CONTENT_IGNORE then
						k, fy = id(cid), y
						break
					end
					vi = vi + step
					y = down and y - 1 or y + 1
				end
				row[#row + 1] = k
				hrow[#hrow + 1] = fy
			end
			rows[#rows + 1] = row
			heights[#heights + 1] = hrow
		end
	end
	return {
		type = "carte", depuis = down and "haut" or "bas",
		x_min = p1.x, x_max = p2.x, z_min = p1.z, z_max = p2.z, y_min = p1.y, y_max = p2.y,
		width = p2.x - p1.x + 1, height = p2.z - p1.z + 1,
		names = names, rows = rows, heights = heights,
		note = "rows[1] = z_max (nord en haut), colonne 1 = x_min ; -1 = pas de vide dans la colonne",
	}
end

-- Nombre de nœuds par nom dans p1..p2 (lecture par tranches de 16 en z).
function sim.count_nodes(p1, p2)
	local by_id, vm, buf = {}, core.get_voxel_manip(), {}
	for z0 = p1.z, p2.z, 16 do
		local z1 = math.min(z0 + 15, p2.z)
		local area = area_of(vm:read_from_map({x = p1.x, y = p1.y, z = z0}, {x = p2.x, y = p2.y, z = z1}))
		local data = vm:get_data(buf)
		for z = z0, z1 do
			for y = p1.y, p2.y do
				local vi = area:index(p1.x, y, z)
				for _ = p1.x, p2.x do
					local cid = data[vi]
					by_id[cid] = (by_id[cid] or 0) + 1
					vi = vi + 1
				end
			end
		end
	end
	local by_name = {}
	for cid, n in pairs(by_id) do
		by_name[core.get_name_from_content_id(cid)] = n
	end
	return by_name
end

-- Les n plus grands comptes, triés : { {name=, n=}, ... }
function sim.top(counts, n)
	local list = {}
	for name, c in pairs(counts) do
		list[#list + 1] = {name = name, n = c}
	end
	table.sort(list, function(a, b) return a.n > b.n end)
	if n then
		for i = #list, n + 1, -1 do
			list[i] = nil
		end
	end
	return list
end

-- Résumé « nom=n nom=n » pour le journal.
function sim.summary(counts, n)
	local out = {}
	for _, e in ipairs(sim.top(counts, n)) do
		out[#out + 1] = e.name .. "=" .. e.n
	end
	return #out > 0 and table.concat(out, " ") or "aucun"
end

-- Remplit une boîte par VoxelManip : parois (sol, murs, plafond) en `wall`, intérieur en `fill`.
-- opts.open_top : pas de plafond. La lumière est recalculée (write_to_map(true)).
function sim.build_box(p1, p2, wall, fill, opts)
	opts = opts or {}
	local vm = core.get_voxel_manip()
	local area = area_of(vm:read_from_map(p1, p2))
	local data = vm:get_data()
	local c_wall, c_fill = core.get_content_id(wall), core.get_content_id(fill or "air")
	for z = p1.z, p2.z do
		for y = p1.y, p2.y do
			for x = p1.x, p2.x do
				local edge = x == p1.x or x == p2.x or z == p1.z or z == p2.z or y == p1.y
					or (y == p2.y and not opts.open_top)
				data[area:index(x, y, z)] = edge and c_wall or c_fill
			end
		end
	end
	vm:set_data(data)
	vm:write_to_map(true)
end

-- Remplit p1..p2 d'un seul nœud.
function sim.fill(p1, p2, node)
	local vm = core.get_voxel_manip()
	local area = area_of(vm:read_from_map(p1, p2))
	local data = vm:get_data()
	local c = core.get_content_id(node)
	for i in area:iterp(p1, p2) do
		data[i] = c
	end
	vm:set_data(data)
	vm:write_to_map(true)
end

-- Positions des nœuds `names` dans p1..p2, par morceaux de 64³ (core.find_nodes_in_area refuse
-- les trop grandes zones). Renvoie { nom = {positions...} } (au plus `max` par nom, défaut 200)
-- et { nom = nombre total }.
function sim.find_nodes(p1, p2, names, max)
	max = max or 200
	local found, totals = {}, {}
	for _, n in ipairs(names) do
		found[n], totals[n] = {}, 0
	end
	for x = p1.x, p2.x, 64 do
		for y = p1.y, p2.y, 64 do
			for z = p1.z, p2.z, 64 do
				local q1 = {x = x, y = y, z = z}
				local q2 = {x = math.min(x + 63, p2.x), y = math.min(y + 63, p2.y), z = math.min(z + 63, p2.z)}
				local _, counts = core.find_nodes_in_area(q1, q2, names)
				for n, c in pairs(counts) do
					if c > 0 then
						totals[n] = (totals[n] or 0) + c
						if #found[n] < max then
							for _, pos in ipairs(core.find_nodes_in_area(q1, q2, {n})) do
								if #found[n] >= max then break end
								found[n][#found[n] + 1] = pos
							end
						end
					end
				end
			end
		end
	end
	return found, totals
end

-- Exporte les coupes demandées (axe = "z", "x" ou "xz") à travers `center`, sur h ± half et y1..y2.
function sim.export_sections(axe, center, half_x, half_z, y1, y2, light)
	if axe:find("z") then
		sim.write_json("coupe_z", sim.section("z", center.z, center.x - half_x, center.x + half_x, y1, y2,
			{light = light}), false)
	end
	if axe:find("x") then
		sim.write_json("coupe_x", sim.section("x", center.x, center.z - half_z, center.z + half_z, y1, y2,
			{light = light}), false)
	end
end

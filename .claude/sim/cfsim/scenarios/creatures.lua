-- Comportement des créatures : chacune dans sa cage de verre en plein ciel (blocs gardés actifs),
-- sol d'herbe, ou cage remplie de son liquide pour les nageurs (fly_in de Mobs Redo, animation
-- « swim » sans « walk » chez PaleoTest). On suit chaque créature (position, PV, animation)
-- pendant `duree` secondes, puis le faux joueur lui donne son aliment préféré jusqu'à ce qu'elle
-- soit apprivoisée (nourrir=0 pour sauter cette étape).
-- Arguments : mods=... (défaut : etudie + contenu), noms=mod:a,mod:b (défaut : toutes, œufs exclus),
--             duree=30, pas=1, nourrir=1, repas=20 (repas au plus), y=1000 (altitude des cages)
-- Résultat : creatures.json (fiche, bilan du suivi, apprivoisement, trace complète)
-- timeout: 400
local sim = cfsim

local SIZE, HEIGHT = 14, 12

-- Aliment qui apprivoise, quand ce n'est pas le premier de la liste follow de la créature :
-- la Patatastrophe ne suit personne ; le sachet de frites l'apprivoise (Cavepatate, src/patatastrophe.lua :
-- FRIES, liste follow posée le temps du repas seulement).
local TAME_FOOD = {["cavepatate:patatastrophe"] = "cavepatate:fries"}

local function is_creature(name, def)
	if name:find(":egg_", 1, true) or name:find("_egg", 1, true) then
		return false -- œufs de PaleoTest : entités, pas créatures
	end
	return def.logic ~= nil or def.brainfunc ~= nil or def._cmi_is_mob or (def.type ~= nil and def.hp_max ~= nil)
end

local function as_list(v)
	if type(v) == "string" then
		return {v}
	end
	return type(v) == "table" and v or {}
end

-- Liquide où vit la créature, ou nil.
local function habitat(def)
	for _, n in ipairs(as_list(def.fly_in)) do
		local nd = core.registered_nodes[n]
		if nd and nd.liquidtype == "source" then
			return n
		end
	end
	local anim = def.animation
	if type(anim) == "table" and anim.swim and not anim.walk and not anim.stand then
		return "default:water_source"
	end
end

local function flyer(def)
	local anim = type(def.animation) == "table" and def.animation or {}
	return (def.fly and not habitat(def)) or anim.fly ~= nil
end

-- Nom de l'animation qui correspond aux images frames (Mobs Redo : xxx_start/xxx_end ; mobkit : range).
local function anim_name(def, frames)
	local anim = type(def.animation) == "table" and def.animation or {}
	for k, v in pairs(anim) do
		if type(v) == "table" and v.range and v.range.x == frames[1] and v.range.y == frames[2] then
			return k
		end
		local base = type(k) == "string" and k:match("^(.-)_start$")
		if base and v == frames[1] and anim[base .. "_end"] == frames[2] then
			return base
		end
	end
	return frames[1] .. "-" .. frames[2]
end

-- Premier objet réel de la liste d'aliments (les groupes sont résolus).
local function food_item(def)
	for _, f in ipairs(as_list(def.follow)) do
		local group = f:match("^group:(.+)$")
		if group then
			for name, idef in pairs(core.registered_items) do
				if (idef.groups or {})[group] then
					return name
				end
			end
		elseif core.registered_items[f] then
			return f
		end
	end
end

local function feed_and_report(cages, duration)
	local feed, max_meals = sim.bool("nourrir", true), sim.num("repas", 20)
	local out = {}
	for _, c in ipairs(cages) do
		local def = c.def
		local props = def.initial_properties or def
		local r = {
			name = c.name,
			nom_fr = sim.text(def.description, "fr"),
			nom_en = sim.text(def.description, "en"),
			moteur = (def.logic or def.brainfunc) and "mobkit" or "mobs_redo",
			habitat = c.liquid or (c.flyer and "air" or "sol"),
			pv_def = (def.initial_properties or {}).hp_max or def.hp_max or def.max_hp,
			pv_min = def.hp_min,
			type = def.type,
			passif = def.passive,
			degats = def.damage,
			vitesse_marche = def.walk_velocity or def.max_speed,
			vitesse_course = def.run_velocity,
			aliment = def.follow and sim.clean(def.follow, 2) or nil,
			butin = def.drops and sim.clean(def.drops, 3) or nil,
			-- butin calculé par une fonction (Cavepatate) : la liste qu'elle donne pour la créature suivie
			butin_calcule = type(def.drops) == "function" and c.obj and c.obj:get_luaentity()
				and sim.clean(select(2, pcall(def.drops, c.obj:get_luaentity())), 3) or nil,
			mesh = props.mesh, textures = props.textures and sim.clean(props.textures, 3) or nil,
			visual_size = props.visual_size, collisionbox = props.collisionbox,
			depart = c.first,
		}
		-- bilan du suivi
		local dist, prev, ymax, anims, last = 0, c.first, c.first and c.first.pos.y or 0, {}, nil
		for _, s in ipairs(c.trace) do
			if prev then
				dist = dist + math.sqrt((s.pos.x - prev.pos.x) ^ 2 + (s.pos.z - prev.pos.z) ^ 2)
			end
			ymax = math.max(ymax, s.pos.y)
			if s.anim then
				local a = anim_name(def, s.anim)
				anims[a] = (anims[a] or 0) + 1
			end
			prev, last = s, s
		end
		r.suivi = {
			duree = duration, vivante = c.obj ~= nil and c.gone == nil, disparue_a = c.gone,
			distance = math.floor(dist * 10 + 0.5) / 10,
			hauteur_max = c.first and math.floor((ymax - c.first.pos.y) * 10 + 0.5) / 10 or nil,
			animations = anims, pv_fin = last and last.hp,
		}
		r.trace = c.trace
		-- apprivoisement
		local item = TAME_FOOD[c.name] or food_item(def)
		if feed and item and r.suivi.vivante then
			local player = sim.fake_player({pos = c.spawn})
			local ent = c.obj:get_luaentity()
			local tries = {aliment = item, repas = 0}
			for meal = 1, max_meals do
				local ok, err = sim.rightclick(c.obj, player, item)
				tries.repas = meal
				if not ok then
					tries.erreur = tostring(err)
					break
				end
				ent = c.obj:get_luaentity()
				if not ent then
					tries.disparue = true
					break
				end
				if ent.tamed or (ent.owner and ent.owner ~= "") then
					tries.apprivoisee = true
					tries.proprietaire = ent.owner
					break
				end
			end
			if ent then
				tries.etat = {tamed = ent.tamed, owner = ent.owner, food = ent.food, horny = ent.horny,
					hp = c.obj:get_hp()}
			end
			tries.journal_joueur = #player.journal > 0 and player.journal or nil
			r.apprivoisement = tries
		elseif feed then
			r.apprivoisement = {sans_objet = item and "créature disparue" or "aucun aliment (follow)"}
		end
		sim.log("%-34s %-5s dist=%.1f vivante=%s anims=%s%s", c.name, r.habitat, r.suivi.distance,
			tostring(r.suivi.vivante), sim.summary(anims, 4),
			r.apprivoisement and r.apprivoisement.apprivoisee and
				(" apprivoisée en " .. r.apprivoisement.repas .. " repas") or "")
		out[#out + 1] = r
	end
	sim.write_json("creatures", out)
	sim.done(true, ("%d créatures simulées %d s"):format(#out, duration))
end

sim.start(function()
	local mods = sim.list("mods", sim.content)
	local wanted = sim.list("noms")
	local names = {}
	if #wanted > 0 then
		for _, n in ipairs(wanted) do
			if core.registered_entities[n] then names[#names + 1] = n else sim.warn("entité inconnue : %s", n) end
		end
	else
		for name, def in pairs(core.registered_entities) do
			if sim.is_content(name, mods) and is_creature(name, def) then
				names[#names + 1] = name
			end
		end
		table.sort(names)
	end
	if #names == 0 then
		return sim.fail("aucune créature à simuler")
	end
	local duration, step = sim.num("duree", 30), sim.num("pas", 1)
	local base = {x = 0, y = sim.num("y", 1000), z = 0}
	local p1 = vector.subtract(base, 1)
	local p2 = vector.add(base, {x = #names * (SIZE + 3) + 1, y = 2 * HEIGHT + 3, z = SIZE + 3})
	sim.log("%d créatures : %s", #names, table.concat(names, " "))

	sim.emerge(p1, p2, function()
		sim.forceload(p1, p2)
		local cages = {}
		for i, name in ipairs(names) do
			local def = core.registered_entities[name]
			local liquid = habitat(def)
			local h = flyer(def) and 2 * HEIGHT or HEIGHT
			local c1 = vector.add(base, {x = (i - 1) * (SIZE + 3), y = 0, z = 0})
			local c2 = vector.add(c1, {x = SIZE + 1, y = h + 1, z = SIZE + 1})
			sim.build_box(c1, c2, "default:glass", liquid or "air")
			if not liquid then
				sim.fill(vector.add(c1, {x = 1, y = 0, z = 1}), vector.add(c1, {x = SIZE, y = 0, z = SIZE}),
					"default:dirt_with_grass")
			end
			-- pieds posés sur le sol : l'origine est à -collisionbox[2] au-dessus du bas de la boîte
			local props = def.initial_properties or def
			local feet = -((props.collisionbox or {})[2] or -0.5)
			local spawn = vector.add(c1, {x = SIZE / 2 + 1, y = liquid and math.floor(h / 2) or (0.55 + feet),
				z = SIZE / 2 + 1})
			cages[i] = {name = name, def = def, liquid = liquid, flyer = flyer(def), spawn = spawn, trace = {}}
		end
		sim.wait(1, function()
			for _, c in ipairs(cages) do
				c.obj = core.add_entity(c.spawn, c.name)
				c.first = sim.sample(c.obj)
				if not c.obj then
					sim.warn("%s : core.add_entity a échoué", c.name)
				end
			end
			local t = 0
			local function tick()
				t = t + step
				for _, c in ipairs(cages) do
					local s = c.obj and sim.sample(c.obj)
					if s then
						s.t = t
						c.trace[#c.trace + 1] = s
					elseif c.obj and not c.gone then
						c.gone = t
					end
				end
				if t < duration then
					return sim.wait(step, tick)
				end
				sim.wait(0, feed_and_report, cages, duration)
			end
			sim.wait(step, tick)
		end)
	end)

end)

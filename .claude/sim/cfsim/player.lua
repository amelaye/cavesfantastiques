-- cfsim : faux joueur et suivi des entités, pour simuler sans client connecté.
local sim = cfsim

-- Faux joueur : une table qui imite l'ObjectRef d'un joueur. Chaque appel de méthode est
-- journalisé dans p.journal ({methode, arguments...}) ; une méthode inconnue ne fait rien
-- (elle est seulement journalisée). Limites : core.get_player_by_name(nom) renvoie nil, et
-- certaines API du moteur exigent un vrai joueur (Mobs Redo : capture_mob, add_mob d'un petit).
local fake_count = 0
function sim.fake_player(opts)
	opts = opts or {}
	fake_count = fake_count + 1
	local name = opts.name or ("cfsim_joueur" .. fake_count)
	local inv = core.create_detached_inventory("cfsim_inv_" .. name, {})
	inv:set_size("main", 32)
	inv:set_size("craft", 9)
	local meta_store = {}
	local meta = {
		get_string = function(_, k) return meta_store[k] or "" end,
		set_string = function(_, k, v) meta_store[k] = v end,
		get_int = function(_, k) return tonumber(meta_store[k]) or 0 end,
		set_int = function(_, k, v) meta_store[k] = tostring(v) end,
		get_float = function(_, k) return tonumber(meta_store[k]) or 0 end,
		set_float = function(_, k, v) meta_store[k] = tostring(v) end,
		contains = function(_, k) return meta_store[k] ~= nil end,
		to_table = function() return {fields = meta_store} end,
	}
	local p = {
		journal = {},
		hp = opts.hp or 20,
		hp_max = opts.hp_max or 20,
		breath = 10,
		pos = vector.copy(opts.pos or vector.zero()),
		wield = ItemStack(opts.wield or ""),
		physics = {speed = 1, jump = 1, gravity = 1},
		controls = opts.controls or {},
	}
	local function note(method, ...)
		local entry = {method}
		for i = 1, select("#", ...) do
			entry[#entry + 1] = sim.clean((select(i, ...)), 3)
		end
		p.journal[#p.journal + 1] = entry
	end
	local methods = {
		get_player_name = function() return name end,
		is_player = function() return true end,
		is_valid = function() return true end,
		get_pos = function() return vector.copy(p.pos) end,
		set_pos = function(_, pos) note("set_pos", pos); p.pos = vector.copy(pos) end,
		get_hp = function() return p.hp end,
		set_hp = function(_, hp, reason)
			note("set_hp", hp, reason)
			p.hp = math.max(0, math.min(p.hp_max, hp))
		end,
		get_breath = function() return p.breath end,
		set_breath = function(_, b) note("set_breath", b); p.breath = b end,
		get_properties = function() return {hp_max = p.hp_max, breath_max = 10, eye_height = 1.625} end,
		get_wielded_item = function() return ItemStack(p.wield) end,
		set_wielded_item = function(_, stack) p.wield = ItemStack(stack); return true end,
		get_wield_index = function() return 1 end,
		get_wield_list = function() return "main" end,
		get_inventory = function() return inv end,
		get_meta = function() return meta end,
		get_player_control = function() return p.controls end,
		get_player_control_bits = function() return 0 end,
		get_look_dir = function() return vector.new(0, 0, 1) end,
		get_look_horizontal = function() return 0 end,
		get_look_vertical = function() return 0 end,
		get_velocity = function() return vector.zero() end,
		get_attach = function() return nil end,
		get_physics_override = function() return table.copy(p.physics) end,
		set_physics_override = function(_, t)
			note("set_physics_override", t)
			for k, v in pairs(t) do
				p.physics[k] = v
			end
		end,
		hud_add = function(_, def) note("hud_add", def and def.text); return #p.journal end,
	}
	return setmetatable(p, {__index = function(_, k)
		if methods[k] then
			return methods[k]
		end
		return function(_, ...) note(k, ...) end
	end})
end

-- État d'une entité : position, vitesse, PV, animation, orientation ; nil si elle a disparu.
function sim.sample(obj)
	local pos = obj and obj:get_pos()
	if not pos then
		return nil
	end
	local frames, speed = obj:get_animation()
	return {
		pos = vector.round(vector.multiply(pos, 10)) / 10,
		vel = vector.round(vector.multiply(obj:get_velocity() or vector.zero(), 10)) / 10,
		hp = obj:get_hp(),
		anim = frames and {frames.x, frames.y, math.floor((speed or 0) + 0.5)} or nil,
		yaw = math.floor((obj:get_yaw() or 0) * 100 + 0.5) / 100,
	}
end

-- Clic droit du faux joueur `player` sur l'entité `obj`, en tenant `item` (une unité).
-- Renvoie true si l'appel a eu lieu, ou false et le message d'erreur.
function sim.rightclick(obj, player, item)
	local ent = obj and obj:get_luaentity()
	if not ent or not ent.on_rightclick then
		return false, "pas de on_rightclick"
	end
	player.wield = ItemStack(item or "")
	return pcall(ent.on_rightclick, ent, player)
end

-- Frappe le joueur `player` sur l'entité `obj` (coup de poing ou outil tenu).
function sim.punch(obj, player, item)
	player.wield = ItemStack(item or "")
	local caps = player.wield:get_tool_capabilities()
	return pcall(obj.punch, obj, player, 1.0, caps, vector.new(0, 0, 1))
end

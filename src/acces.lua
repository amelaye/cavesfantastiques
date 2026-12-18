-- Ouvrir le carnet : bouton de Unified Inventory, objet « Carnet de voyage », commande /carnet.
local S = cavesfantastiques.S

if core.get_modpath("unified_inventory") and unified_inventory and unified_inventory.register_button then
	unified_inventory.register_button("cavesfantastiques", {
		type = "image",
		image = "cavesfantastiques_medaillon.png",
		tooltip = S("Travel journal of the fantastic caves"),
		action = function(player)
			cavesfantastiques.open(player)
		end,
	})
end

core.register_craftitem("cavesfantastiques:carnet", {
	description = S("Travel Journal") .. "\n"
		.. core.colorize("#9db8f2", S("Caves friandises, Paléocaves and Caves patates")),
	inventory_image = "cavesfantastiques_carnet.png",
	stack_max = 1,
	groups = {book = 1, flammable = 3},
	on_use = function(itemstack, user)
		cavesfantastiques.open(user)
		return itemstack
	end,
	on_secondary_use = function(itemstack, user)
		cavesfantastiques.open(user)
		return itemstack
	end,
})

if core.registered_items["default:book"] and core.registered_items["default:coal_lump"] then
	core.register_craft({
		type = "shapeless",
		output = "cavesfantastiques:carnet",
		recipe = {"default:book", "default:coal_lump"},
	})
end

core.register_chatcommand("carnet", {
	params = S("[fr|en]"),
	description = S("Open the travel journal of the fantastic caves (fr or en forces the language)"),
	func = function(name, param)
		local player = core.get_player_by_name(name)
		if not player then
			return false, S("You must be in game to read the journal.")
		end
		param = param:match("^%s*(%a%a)%s*$")
		if param == "fr" or param == "en" then
			player:get_meta():set_string("cavesfantastiques:langue", param)
		end
		cavesfantastiques.open(player)
		return true
	end,
})

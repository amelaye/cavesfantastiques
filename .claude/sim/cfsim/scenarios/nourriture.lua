-- Ce que chaque objet fait quand on le mange : un faux joueur (20 PV, ou pv=N) l'utilise
-- (clic gauche, on_use). On relève les PV rendus (core.do_item_eat intercepté), l'objet laissé
-- en main, les autres effets journalisés (vitesse, saut...) et les erreurs.
-- Arguments : mods=friandises (défaut : etudie + contenu), pv=10 (PV du joueur avant de manger)
-- Résultat : nourriture.json
-- timeout: 120
local sim = cfsim

-- Intercepte la nourriture avant tout autre mod : on note, on annule l'effet par défaut.
local capture
table.insert(core.registered_on_item_eats, 1, function(hp_change, replace_with_item, itemstack)
	if capture then
		capture.pv = hp_change
		capture.reste = replace_with_item and ItemStack(replace_with_item):to_string() or nil
		return itemstack
	end
end)

sim.start(function()
	local mods = sim.list("mods", sim.content)
	local hp0 = sim.num("pv", 10)
	local names = {}
	for name, def in pairs(core.registered_items) do
		if def.on_use and sim.is_content(name, mods) then
			names[#names + 1] = name
		end
	end
	table.sort(names)
	local results, eaten = {}, 0
	for _, name in ipairs(names) do
		local player = sim.fake_player({hp = hp0})
		capture = {}
		local ok, err = pcall(core.registered_items[name].on_use, ItemStack(name), player, {type = "nothing"})
		local r = {name = name, nom_fr = sim.text(core.registered_items[name].description, "fr")}
		if not ok then
			r.erreur = tostring(err)
		else
			r.mange = capture.pv ~= nil
			r.pv = capture.pv
			r.reste = capture.reste
			r.pv_apres = player.hp ~= hp0 and player.hp or nil
			local effects = {}
			for _, e in ipairs(player.journal) do
				effects[#effects + 1] = e
			end
			r.effets = #effects > 0 and effects or nil
		end
		capture = nil
		if r.mange then
			eaten = eaten + 1
		end
		results[#results + 1] = r
	end
	sim.write_json("nourriture", results)
	sim.done(true, ("%d objets avec on_use, %d se mangent"):format(#names, eaten))
end)

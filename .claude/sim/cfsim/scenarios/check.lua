-- Test de chargement : le serveur démarre avec tous les mods de sim.conf, laisse tourner
-- core.after / ABM / LBM quelques secondes, compte ce que chaque mod a enregistré, s'arrête.
-- Arguments : attente=5 (secondes après le démarrage)
-- Résultat : bilan.json (objets, nœuds, entités, recettes, ABM, LBM par mod)
-- timeout: 120
local sim = cfsim

sim.start(function()
	sim.wait(sim.num("attente", 5), function()
		local bilan = {}
		local function bump(mod, field)
			bilan[mod] = bilan[mod] or {objets = 0, noeuds = 0, entites = 0, abm = 0, lbm = 0}
			bilan[mod][field] = bilan[mod][field] + 1
		end
		for name, def in pairs(core.registered_items) do
			local mod = name:match("^([^:]+):")
			if mod then
				bump(mod, def.type == "node" and "noeuds" or "objets")
			end
		end
		for name in pairs(core.registered_entities) do
			local mod = name:match("^([^:]+):")
			if mod then bump(mod, "entites") end
		end
		for _, def in ipairs(core.registered_abms) do bump(def.mod_origin or "?", "abm") end
		for _, def in ipairs(core.registered_lbms) do bump(def.mod_origin or "?", "lbm") end
		for _, mod in ipairs(sim.content) do
			local b = bilan[mod]
			if b then
				sim.log("%s : %d nœuds, %d objets, %d entités, %d ABM, %d LBM",
					mod, b.noeuds, b.objets, b.entites, b.abm, b.lbm)
			else
				sim.warn("%s : rien d'enregistré", mod)
			end
		end
		sim.write_json("bilan", bilan)
		sim.done(true, "chargement OK")
	end)
end)

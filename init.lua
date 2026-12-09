-- Caves fantastiques : le carnet de voyage des Caves friandises et des Paléocaves, livre en jeu.
cavesfantastiques = {
	S = core.get_translator("cavesfantastiques"),
}

local modpath = core.get_modpath("cavesfantastiques")
cavesfantastiques.donnees = dofile(modpath .. "/src/donnees.lua")
dofile(modpath .. "/src/livre.lua")
dofile(modpath .. "/src/acces.lua")

-- luacheck du mod cavesfantastiques (le carnet en jeu)
std = "luajit"
max_line_length = 120
unused_args = false
exclude_files = {".claude/**", ".deps/**", "data/**", "guide/**", "src/donnees.lua"}
globals = {"cavesfantastiques"}
read_globals = {"core", "minetest", "vector", "ItemStack", "unified_inventory",
	table = {fields = {"copy"}}}

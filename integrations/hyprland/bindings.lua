-- Omikomorebi — optional keybinding.
--
-- Add this to ~/.config/hypr/bindings.lua (this machine's Omarchy reads the
-- Lua bindings, not the old `keybind =` lines). It runs the same CLI as the
-- menu and the bar widget, so there is nothing else to configure.
--
-- SUPER + CTRL + K is free in stock Omarchy as of this writing. To check on
-- your machine, run `omarchy menu keybindings --print`, and swap in a free
-- combination if it is taken.
o.bind("SUPER + CTRL + K", "Omikomorebi", "omikomorebi-ctl toggle")

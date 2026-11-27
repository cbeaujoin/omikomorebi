"""The desktop layer: the windows, monitors and pointer Omi moves in.

`hyprland` reads it, `position` is the position_modes layer (where Omi sits),
`motion` is the motion_profile layer (when he moves on his own, and what
follows), and `activity` is the idle_activity layer (which face he shows on
his own). `avatars` is the installed pack registry those layers read. The
motion_style transit itself lives in `Overlay.qml`. `media` watches MPRIS and
fullscreen separately.
"""

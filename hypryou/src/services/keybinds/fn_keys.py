from src.services.keybinds.common import KeyBind

# KDE has the ones for volume and brightness. Its media keys come with the
# media player widget, and that's not here.
key_binds = (
    KeyBind(("XF86AudioPlay",), "plasmayouctl player play-pause"),
    KeyBind(("XF86AudioPause",), "plasmayouctl player pause"),
    KeyBind(("XF86AudioNext",), "plasmayouctl player next"),
    KeyBind(("XF86AudioPrev",), "plasmayouctl player previous"),
    KeyBind(("XF86Tools",), "plasmayouctl settings")
)

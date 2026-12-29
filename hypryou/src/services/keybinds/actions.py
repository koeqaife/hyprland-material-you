from src.services.keybinds.common import KeyBind, main_mod, Category

key_binds = (
    KeyBind(
        (main_mod, "SHIFT", "S"),
        "plasmayouctl screenshot region",
        "Screenshot",
        Category.ACTIONS
    ),
    KeyBind(
        (main_mod, "CTRL", "S"),
        "plasmayouctl screenshot window",
        "Screenshot of window",
        Category.ACTIONS
    ),
    KeyBind(
        (main_mod, "ALT", "S"),
        "plasmayouctl screenshot active",
        "Screenshot of active screen",
        Category.ACTIONS
    ),
    KeyBind(
        (main_mod, "SHIFT", "A"),
        "plasmayouctl toggle_animations",
        "Toggle all animations",
        Category.ACTIONS
    ),
    KeyBind(
        (main_mod, "SHIFT", "W"),
        "plasmayouctl wallpaper random",
        "Change wallpaper to random one",
        Category.ACTIONS
    ),
    KeyBind(
        (main_mod, "SHIFT", "R"),
        "plasmayouctl reload",
        "Restart PlasmaYou",
        Category.ACTIONS
    ),
    KeyBind(
        (main_mod, "L"),
        "ksmserver:Lock Session",
        "Lock screen",
        Category.ACTIONS
    )
)

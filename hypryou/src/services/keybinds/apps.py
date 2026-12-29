from src.services.keybinds.common import KeyBind, main_mod, Category

key_binds = (
    KeyBind(
        (main_mod, "RETURN"),
        "plasmayouctl apps terminal",
        "Terminal",
        Category.APPS
    ),
    KeyBind(
        (main_mod, "B"),
        "plasmayouctl apps browser",
        "Browser",
        Category.APPS
    ),
    KeyBind(
        (main_mod, "SHIFT", "M"),
        "plasma-systemmonitor",
        "System monitor",
        Category.APPS
    ),
    KeyBind(
        (main_mod, "E"),
        "plasmayouctl apps files",
        "File Manager",
        Category.APPS
    )
)

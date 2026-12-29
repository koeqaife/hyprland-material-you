from src.services.keybinds.common import KeyBind, main_mod, Category

key_binds = (
    KeyBind(
        (main_mod, "Z"),
        "plasmayouctl toggle_window players",
        "Players",
        Category.TOOLS
    ),
    KeyBind(
        (main_mod, "period"),
        "plasmayouctl open_window emojis",
        "Emoji picker",
        Category.TOOLS
    ),
    KeyBind(
        (main_mod, "CTRL", "C"),
        "plasmayouctl toggle_window cliphist",
    ),
    KeyBind(
        (main_mod, "V"),
        "plasmayouctl toggle_window cliphist",
        "Clipboard history",
        Category.TOOLS
    ),
    KeyBind(
        (main_mod, "F1"),
        "plasmayouctl toggle_window keybindings",
        "List of keybindings",
        Category.TOOLS
    ),
    KeyBind(
        (main_mod, "CTRL", "W"),
        "plasmayouctl settings wallpaper",
        "Open wallpaper settings",
        Category.TOOLS
    ),
    KeyBind(
        (main_mod,),
        "plasmayouctl toggle_window apps_menu",
        "App Launcher",
        Category.TOOLS
    ),
    KeyBind(
        (main_mod, "SPACE"),
        "plasmayouctl toggle_window apps_menu",
        "App Launcher",
        Category.TOOLS
    ),
    KeyBind(
        (main_mod, "W"),
        "plasmayouctl toggle_window sidebar",
        "Sidebar",
        Category.TOOLS
    ),
    KeyBind(
        (main_mod, "A"),
        "plasmayouctl toggle_window clients",
        "Opened windows",
        Category.TOOLS
    ),
    KeyBind(
        (main_mod, "D"),
        "plasmayouctl settings",
        "Open settings",
        Category.TOOLS
    )
)

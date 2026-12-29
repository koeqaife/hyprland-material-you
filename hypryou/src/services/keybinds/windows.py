from src.services.keybinds.common import KeyBind, main_mod, Category

key_binds = (
    KeyBind(
        (main_mod, "%N%"),
        "kwin:Switch to Desktop %N%",
        "Switch workspace",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "SHIFT", "%N%"),
        "plasmayouctl move_window %N%",
        "Move window to workspace",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "CTRL", "%N%"),
        "kwin:Window to Desktop %N%",
        "Move window to workspace silently",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "CTRL", "down"),
        "plasmayouctl change_workspace empty",
        "Switch to empty workspace",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "Q"),
        "kwin:Window Close",
        "Close window",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "F"),
        "kwin:Window Fullscreen",
        "Open window in fullscreen mode",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "T"),
        "kwin:KrohnkiteToggleFloat",
        "Toggle floating mode",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "J"),
        "kwin:KrohnkiteRotatePart",
        "Toggle split mode",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "G"),
        "kwin:KrohnkiteMonocleLayout",
        "Toggle stacking all windows",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "left"),
        "kwin:Switch Window Left",
        "Focus the window on the left",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "right"),
        "kwin:Switch Window Right",
        "Focus the window on the right",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "up"),
        "kwin:Switch Window Up",
        "Focus the window above",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "down"),
        "kwin:Switch Window Down",
        "Focus the window below",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "SHIFT", "right"),
        "kwin:KrohnkitegrowWidth",
        "Make window wider",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "SHIFT", "left"),
        "kwin:KrohnkiteShrinkWidth",
        "Make window narrower",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "SHIFT", "up"),
        "kwin:KrohnkiteShrinkHeight",
        "Make window shorter",
        Category.WINDOWS
    ),
    KeyBind(
        (main_mod, "SHIFT", "down"),
        "kwin:KrohnkiteGrowHeight",
        "Make window taller",
        Category.WINDOWS
    )
)

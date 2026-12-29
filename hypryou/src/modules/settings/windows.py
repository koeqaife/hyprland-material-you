from repository import gtk
from src.modules.settings.base import int_kwargs
from src.modules.settings.base import SettingsTextRow
from src.modules.settings.base import SettingsBoolRow
from src.modules.settings.base import SettingsDropdownRow, DropdownItem
from src.modules.settings.base import Category
from src.modules.settings.base import Hint


class WindowsPage(gtk.ScrolledWindow):
    __gtype_name__ = "SettingsWindowsPage"

    def __init__(self) -> None:
        self.box = gtk.Box(
            css_classes=("page-box",),
            orientation=gtk.Orientation.VERTICAL
        )
        super().__init__(
            css_classes=("windows-page", "settings-page",),
            child=self.box,
            hscrollbar_policy=gtk.PolicyType.NEVER
        )
        self.box_children = (
            Category("Tiling"),
            SettingsBoolRow(
                "Enabled",
                "Windows share the screen. Turn it off for normal ones that "
                "you can move around, with titlebars",
                "windows.tiling"
            ),
            SettingsDropdownRow(
                "Layout",
                "Which layout a workspace starts with",
                "windows.layout",
                items=[
                    DropdownItem("binaryTree", "Dwindle"),
                    DropdownItem("spiral", "Spiral"),
                    DropdownItem("tile", "Master"),
                    DropdownItem("columns", "Columns"),
                    DropdownItem("monocle", "One at a time"),
                    DropdownItem("floating", "Floating")
                ],
                depends_on={"windows.tiling"}
            ),
            SettingsTextRow(
                "Gaps In",
                "Gaps between windows",
                "windows.gaps_in",
                depends_on={"windows.tiling"},
                max_width_chars=3,
                **int_kwargs
            ),
            SettingsTextRow(
                "Gaps Out",
                "Gaps between window and monitor edge",
                "windows.gaps_out",
                depends_on={"windows.tiling"},
                max_width_chars=3,
                **int_kwargs
            ),
            SettingsTextRow(
                "Window border size",
                "Size of the border around windows",
                "windows.border_size",
                max_width_chars=3,
                **int_kwargs
            ),

            Category("Focus"),
            SettingsDropdownRow(
                "Focus",
                "How a window gets the keyboard",
                "windows.focus",
                items=[
                    # KWin has more, but with those popups don't get it
                    DropdownItem("ClickToFocus", "Click it"),
                    DropdownItem("FocusFollowsMouse", "Move the mouse to it")
                ]
            ),
            SettingsBoolRow(
                "Mouse picks the next one",
                "When a window closes, focus the one under the mouse",
                "windows.focus_under_mouse"
            ),

            Category("Snap"),
            SettingsBoolRow(
                "Enabled",
                "Enable snapping for floating windows",
                "windows.snap.enabled",
            ),
            SettingsTextRow(
                "Window Gap",
                "Minimum gap between windows before snapping",
                "windows.snap.window_gap",
                depends_on={"windows.snap.enabled"},
                max_width_chars=3,
                **int_kwargs
            ),
            SettingsTextRow(
                "Monitor Gap",
                "Minimum gap between window and monitor edges before snapping",
                "windows.snap.monitor_gap",
                depends_on={"windows.snap.enabled"},
                max_width_chars=3,
                **int_kwargs
            ),

            Category("Misc"),
            SettingsBoolRow(
                "Middle click paste",
                "It pastes the selected text. Changes at the next login",
                "windows.middle_click_paste"
            ),

            Category("Cursor"),
            SettingsTextRow(
                "Cursor name",
                "Folder name of the theme, empty for the one KDE has",
                "cursor.name"
            ),
            SettingsTextRow(
                "Cursor size",
                "Size of cursor in pixels",
                "cursor.size",
                max_width_chars=3,
                depends_on={"cursor.name"},
                **int_kwargs
            ),
            Hint("Some apps only notice a new cursor after a restart"),

            Category("Night light"),
            SettingsBoolRow(
                "Keep Night Light On",
                "Restore night light between sessions",
                "night_light.remember"
            ),
            SettingsTextRow(
                "Night light temperature",
                "Screen temperature for night light (in K)",
                "night_light.temperature",
                max_width_chars=5,
                **int_kwargs
            )
        )
        for child in self.box_children:
            self.box.append(child)

    def destroy(self) -> None:
        for child in self.box_children:
            child.destroy()

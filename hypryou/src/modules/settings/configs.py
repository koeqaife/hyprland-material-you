from repository import gtk
from config import info
from src.services.apps import open_uri

from src.modules.settings.base import SettingsBoolRow
from src.modules.settings.base import Row
from src.modules.settings.base import Category
from src.modules.settings.base import Hint


class WikiButton(gtk.Button):
    def __init__(self, url: str) -> None:
        super().__init__(
            css_classes=("outlined", "wiki-button"),
            label="Guide",
            valign=gtk.Align.CENTER
        )
        self.connect("clicked", lambda *_: open_uri(url))


class ConfigsPage(gtk.ScrolledWindow):
    __gtype_name__ = "SettingsConfigsPage"

    def __init__(self) -> None:
        self.box = gtk.Box(
            css_classes=("page-box",),
            orientation=gtk.Orientation.VERTICAL
        )
        super().__init__(
            css_classes=("configs-page", "settings-page",),
            child=self.box,
            hscrollbar_policy=gtk.PolicyType.NEVER
        )
        docs = f"{info["github"]}/blob/HEAD/docs/themes.md"
        self.children_with_wiki = (
            (
                SettingsBoolRow(
                    "Telegram",
                    "Generate theme for Telegram",
                    "themes.telegram"
                ),
                f"{docs}#telegram"
            ),
            (
                Row(
                    "Discord",
                    "Theme for Discord",
                ),
                f"{docs}#discord"
            ),
            (
                Row(
                    "Custom Templates",
                    "Make your own theme templates!",
                ),
                f"{docs}#templates"
            ),
            (
                Row(
                    "Custom Color Schemes",
                    "Use your own beautiful color schemes",
                ),
                f"{docs}#colors"
            )
        )
        self.box_children = (
            Category("Themes"),
            SettingsBoolRow(
                "KDE",
                "Color scheme for KDE and Qt apps",
                "themes.kde"
            ),
            SettingsBoolRow(
                "GTK4",
                "Theme for GTK4",
                "themes.gtk4"
            ),
            SettingsBoolRow(
                "GTK3",
                "Theme for GTK3",
                "themes.gtk3"
            ),
            SettingsBoolRow(
                "Alacritty",
                "Replaces ~/.config/alacritty/alacritty.toml",
                "themes.alacritty"
            ),
            SettingsBoolRow(
                "Kitty",
                "Replaces ~/.config/kitty/kitty.conf",
                "themes.kitty"
            ),
            SettingsBoolRow(
                "Wezterm",
                "Replaces ~/.config/wezterm/wezterm.lua",
                "themes.wezterm"
            ),
            Hint(
                "The terminals use this whole config then, in normal Plasma "
                "too. Your own one comes back when you turn it off"
            ),
            self.children_with_wiki[0][0],
            self.children_with_wiki[1][0],
            self.children_with_wiki[2][0],
            self.children_with_wiki[3][0],
        )

        for child, url in self.children_with_wiki:
            child.insert_child_after(WikiButton(url), child.info_box)

        for _child in self.box_children:
            self.box.append(_child)

    def destroy(self) -> None:
        for child in self.box_children:
            child.destroy()

from repository import gtk
from src.modules.settings.base import SettingsDropdownRow, DropdownItem
from src.modules.settings.base import SettingsTextRow
from src.modules.settings.base import SettingsBoolRow
from src.modules.settings.base import Hint
from src.modules.settings.base import Category
from src.modules.settings.base import int_kwargs, float_kwargs

FROM_NORMAL = "The one from normal Plasma, at the next login"


class InputPage(gtk.ScrolledWindow):
    __gtype_name__ = "SettingsInputPage"

    def __init__(self) -> None:
        self.box = gtk.Box(
            css_classes=("page-box",),
            orientation=gtk.Orientation.VERTICAL
        )
        super().__init__(
            css_classes=("input-page", "settings-page",),
            child=self.box,
            hscrollbar_policy=gtk.PolicyType.NEVER
        )
        self.box_children = (
            SettingsBoolRow(
                "Own input settings",
                "Otherwise it's the ones from normal Plasma (at next login)",
                "input.enabled",
            ),

            Category("Keyboard"),
            SettingsTextRow(
                "Keyboard model",
                "Specifies the physical model of the keyboard",
                "input.kb_model",
                depends_on={"input.enabled"},
                max_width_chars=12
            ),
            SettingsTextRow(
                "Keyboard layouts",
                "List of active keyboard layouts (e.g., us, ru)",
                "input.kb_layout",
                depends_on={"input.enabled"},
                max_width_chars=12
            ),
            SettingsTextRow(
                "Keyboard variant",
                "Optional layout variant for the selected layout",
                "input.kb_variant",
                depends_on={"input.enabled"},
                max_width_chars=12
            ),
            SettingsTextRow(
                "Keyboard options",
                "XKB options like key behavior and modifier tweaks",
                "input.kb_options",
                depends_on={"input.enabled"},
                max_width_chars=12
            ),
            SettingsDropdownRow(
                "Change layout keybind",
                "Combination used to switch between layouts",
                "input.change_layout",
                depends_on={"input.enabled"},
                items=[
                    DropdownItem("", "None"),
                    DropdownItem("grp:shift_caps_toggle", "Shift+Caps Lock"),
                    DropdownItem("grp:alt_caps_toggle", "Alt+Caps Lock"),
                    DropdownItem("grp:ctrl_shift_toggle", "Ctrl+Shift"),
                    DropdownItem("grp:ctrl_alt_toggle", "Alt+Ctrl"),
                    DropdownItem("grp:alt_shift_toggle", "Alt+Shift"),
                    DropdownItem("grp:alt_space_toggle", "Alt+Space"),
                    DropdownItem("grp:win_space_toggle", "Win+Space"),
                    DropdownItem("grp:ctrl_space_toggle", "Ctrl+Space")
                ]
            ),
            SettingsBoolRow(
                "Numlock by default",
                "Enable Num Lock on startup",
                "input.numlock_by_default",
                depends_on={"input.enabled"},
            ),
            SettingsTextRow(
                "Key repeat rate",
                "Repeats per second for held keys",
                "input.repeat_rate",
                depends_on={"input.enabled"},
                max_width_chars=6,
                **int_kwargs
            ),
            SettingsTextRow(
                "Key repeat delay",
                "Delay before key repeats, in ms",
                "input.repeat_delay",
                depends_on={"input.enabled"},
                max_width_chars=6,
                **int_kwargs
            ),

            Category("Mouse & Pointer"),
            SettingsTextRow(
                "Mouse sensitivity",
                "Cursor speed adjustment, from -1 to 1",
                "input.sensitivity",
                depends_on={"input.enabled"},
                max_width_chars=6,
                **float_kwargs
            ),
            SettingsDropdownRow(
                "Pointer acceleration profile",
                "How your cursor accelerates with movement",
                "input.accel_profile",
                depends_on={"input.enabled"},
                items=[
                    DropdownItem("", "Default", FROM_NORMAL),
                    DropdownItem(
                        "adaptive", "Adaptive",
                        "Acceleration based on speed"
                    ),
                    DropdownItem(
                        "flat", "Flat",
                        "Constant acceleration"
                    )
                ]
            ),
            SettingsBoolRow(
                "Left handed",
                "Swap mouse buttons for left-handed use",
                "input.left_handed",
                depends_on={"input.enabled"},
            ),
            SettingsDropdownRow(
                "Scroll method",
                "Choose how scrolling is performed",
                "input.scroll_method",
                depends_on={"input.enabled"},
                items=[
                    DropdownItem("", "Default", FROM_NORMAL),
                    DropdownItem(
                        "2fg", "Two-fingers",
                        "Two-finger scroll"
                    ),
                    DropdownItem(
                        "edge", "Edge",
                        "Edge scroll"
                    ),
                    DropdownItem(
                        "on_button_down", "On button",
                        "Scroll while button held"
                    )
                ]
            ),
            SettingsBoolRow(
                "Natural scrolling",
                "Invert scroll direction for intuitive movement",
                "input.natural_scroll",
                depends_on={"input.enabled"},
            ),

            Category("Touchpad"),
            SettingsBoolRow(
                "Touchpad settings enabled",
                "Otherwise it's the ones from normal Plasma (at next login)",
                "input.touchpad.enabled",
                depends_on={"input.enabled"},
            ),
            SettingsBoolRow(
                "Disable while typing",
                "Touchpad won't work when you're typing",
                "input.touchpad.disable_while_typing",
                depends_on={"input.touchpad.enabled"},
            ),
            SettingsBoolRow(
                "Natural scrolling",
                "Invert touchpad scroll direction for intuitive movement",
                "input.touchpad.natural_scroll",
                depends_on={"input.touchpad.enabled"},
            ),
            SettingsBoolRow(
                "Middle button emulation",
                "Left and right click would be interpreted as a middle click",
                "input.touchpad.middle_button_emulation",
                depends_on={"input.touchpad.enabled"},
            ),
            SettingsBoolRow(
                "Clickfinger behavior",
                "Press with 1-3 fingers for left, right, and middle click",
                "input.touchpad.clickfinger_behavior",
                depends_on={"input.touchpad.enabled"},
            ),
            SettingsBoolRow(
                "Tap-to-click",
                "Tap with 1-3 fingers to click left, right, or middle button",
                "input.touchpad.tap_to_click",
                depends_on={"input.touchpad.enabled"},
            ),
            SettingsBoolRow(
                "Tap-to-drag",
                "Enable dragging by tapping and holding",
                "input.touchpad.tap_and_drag",
                depends_on={"input.touchpad.enabled"},
            ),
            SettingsTextRow(
                "Scroll factor",
                "Multiplier applied to the amount of scroll movement",
                "input.touchpad.scroll_factor",
                depends_on={"input.touchpad.enabled"},
                **float_kwargs,
                max_width_chars=4
            ),
            SettingsDropdownRow(
                "Tap button map",
                "Assign buttons to fingers taps",
                "input.touchpad.tap_button_map",
                depends_on={"input.touchpad.enabled"},
                items=[
                    DropdownItem(
                        "lrm", "LRM",
                        "Left, Right, Middle (default)"
                    ),
                    DropdownItem(
                        "lmr", "LMR",
                        "Left, Middle, Right"
                    )
                ]
            ),
            Hint(
                "Check /usr/share/X11/xkb/rules/base.lst " +
                "for model, variant and options"
            )
        )
        for child in self.box_children:
            self.box.append(child)

    def destroy(self) -> None:
        for child in self.box_children:
            child.destroy()

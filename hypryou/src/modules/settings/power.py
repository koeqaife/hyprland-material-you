import typing as t
from repository import gtk
from src.modules.settings.base import SettingsDropdownRow, DropdownItem
from src.modules.settings.base import SettingsTextRow
from src.modules.settings.base import Category
from src.modules.settings.base import Hint

# With just a few seconds nobody could get back here to change it
seconds_kwargs: t.Any = {
    "test_text": lambda v: v == "0" or v.isdecimal() and int(v) >= 10,
    "transform2_fn": lambda v: int(v),
    "max_length": 4
}


class PowerPage(gtk.ScrolledWindow):
    __gtype_name__ = "SettingsPowerPage"

    def __init__(self) -> None:
        self.box = gtk.Box(
            css_classes=("page-box",),
            orientation=gtk.Orientation.VERTICAL
        )
        super().__init__(
            css_classes=("power-page", "settings-page",),
            child=self.box,
            hscrollbar_policy=gtk.PolicyType.NEVER
        )
        self.box_children = (
            Category("Laptop lid"),
            SettingsDropdownRow(
                "Laptop lid action",
                "What to do when it closes, unless there's another monitor",
                "lid_action",
                items=[
                    DropdownItem("", "Nothing"),
                    DropdownItem("dpms", "Screen off + Lock"),
                    DropdownItem("sleep", "Sleep"),
                    DropdownItem("lock", "Lock screen"),
                ]
            ),

            Category("Charging"),
            SettingsTextRow(
                "Lock",
                "Lock screen after inactivity (sec)",
                "idle.ac.lock",
                **seconds_kwargs
            ),
            SettingsTextRow(
                "Turn off screen",
                "Turn off display after inactivity (sec)",
                "idle.ac.dpms",
                **seconds_kwargs
            ),
            SettingsTextRow(
                "Sleep",
                "Sleep after inactivity (sec)",
                "idle.ac.sleep",
                **seconds_kwargs
            ),

            Category("Battery"),
            SettingsTextRow(
                "Lock",
                "Lock screen on battery after inactivity (sec)",
                "idle.battery.lock",
                **seconds_kwargs
            ),
            SettingsTextRow(
                "Turn off screen",
                "Turn off display on battery after inactivity (sec)",
                "idle.battery.dpms",
                **seconds_kwargs
            ),
            SettingsTextRow(
                "Sleep",
                "Sleep on battery after inactivity (sec)",
                "idle.battery.sleep",
                **seconds_kwargs
            ),
            Hint(
                "Timers are cumulative.\n" +
                "Example: Sleep = Lock + Screen off + Sleep\n" +
                "0 turns one off, otherwise it's at least 10"
            )
        )
        for child in self.box_children:
            self.box.append(child)

    def destroy(self) -> None:
        for child in self.box_children:
            child.destroy()

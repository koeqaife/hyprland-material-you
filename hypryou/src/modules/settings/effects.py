import re
from src.modules.settings.base import SettingsBoolRow, SettingsTextRow
from src.modules.settings.base import Category
from src.modules.settings.base import int_kwargs, int_between
from repository import gtk


percent_min_85_kwargs = {
    "transform_fn": lambda v: str(round(float(v) * 100)),
    "transform2_fn": lambda v: min(max(float(v) / 100, 0.85), 1.0),
    "test_text": lambda v: v.isdigit()
}

percent_kwargs = {
    "transform_fn": lambda v: str(round(float(v) * 100)),
    "transform2_fn": lambda v: min(max(float(v) / 100, 0.0), 1.0),
    "test_text": lambda v: v.isdigit()
}


class EffectsPage(gtk.ScrolledWindow):
    __gtype_name__ = "SettingsEffectsPage"

    def __init__(self) -> None:
        self.box = gtk.Box(
            css_classes=("page-box",),
            orientation=gtk.Orientation.VERTICAL
        )
        super().__init__(
            css_classes=("effects-page", "settings-page",),
            child=self.box,
            hscrollbar_policy=gtk.PolicyType.NEVER
        )
        self.children = (
            Category("Blur"),
            SettingsBoolRow(
                "Enabled",
                "Behind PlasmaYou, and behind apps that ask for it",
                "blur.enabled"
            ),
            SettingsTextRow(
                "Strength",
                "From 1 to 15",
                "blur.strength",
                depends_on={"blur.enabled"},
                max_width_chars=3,
                **int_between(1, 15)
            ),
            SettingsTextRow(
                "Noise",
                "Grain on top of the blur, from 0 to 14",
                "blur.noise",
                depends_on={"blur.enabled"},
                max_width_chars=3,
                **int_between(0, 14)
            ),
            SettingsTextRow(
                "Saturation",
                "How colorful the blur is, 100 leaves the colors alone",
                "blur.saturation",
                right_icon="percent",
                depends_on={"blur.enabled"},
                max_width_chars=3,
                **int_kwargs
            ),

            Category("Opacity"),
            SettingsTextRow(
                "UI",
                "Opacity of UI (minimum: 85%)",
                "opacity",
                right_icon="percent",
                max_length=3,
                **percent_min_85_kwargs
            ),
            SettingsTextRow(
                "Active windows",
                "Opacity of active windows",
                "opacity.active",
                right_icon="percent",
                max_length=3,
                **percent_kwargs
            ),
            SettingsTextRow(
                "Inactive windows",
                "Opacity of inactive windows",
                "opacity.inactive",
                right_icon="percent",
                max_length=3,
                **percent_kwargs
            ),

            Category("Rounded corners"),
            SettingsTextRow(
                "Rounding",
                "Rounded corners' radius (in layout px)",
                "windows.rounding",
                max_width_chars=3,
                **int_kwargs
            ),
            SettingsBoolRow(
                "Squircle",
                "Softer curve, like on phones",
                "windows.squircle"
            ),

            Category("Shadow"),
            SettingsBoolRow(
                "Enabled",
                "Enable drop shadows on windows",
                "shadow.enabled"
            ),
            SettingsTextRow(
                "Range",
                "Shadow range (“size”) in layout px",
                "shadow.range",
                depends_on={"shadow.enabled"},
                max_width_chars=3,
                **int_kwargs
            ),
            SettingsTextRow(
                "Color",
                "Shadow's color (aarrggbb in hex)",
                "shadow.color",
                depends_on={"shadow.enabled"},
                max_width_chars=9,
                test_text=lambda v: bool(
                    re.fullmatch("#?([0-9a-fA-F]{2})?[0-9a-fA-F]{6}", v)
                )
            ),
        )
        for child in self.children:
            self.box.append(child)

    def destroy(self) -> None:
        for child in self.children:
            child.destroy()

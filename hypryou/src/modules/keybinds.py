from repository import layer_shell, gdk, gtk, pango
import weakref
from utils.logger import logger
from src.services.keybinds.common import Category
from src.services.shortcuts import Shortcut, get_saved_binds, resolve
from src.services.shortcuts import to_name
import src.widget as widget


ICONS = {
    "super": "keyboard_command_key",
    "shift": "shift",
    "up": "arrow_upward",
    "down": "arrow_downward",
    "right": "arrow_right",
    "left": "arrow_left",
    "space": "space_bar"
}

REPLACE = {
    "slash": "/",
    "minus": "-",
    "plus": "+",
    "period": ".",
    "comma": ",",
    "semicolon": ";",
    "grave": "`",
    "equal": "=",
    "bracketleft": "[",
    "bracketright": "]",
    "backslash": "\\",
    "apostrophe": "'",
    "%n%": "0-9"
}

CATEGORIES = {
    Category.ACTIONS: "action_key",
    Category.TOOLS: "build",
    Category.WINDOWS: "overview_key",
    Category.APPS: "apps",
    Category.CUSTOM: "person",
}


class KeybindWidget(gtk.Box):
    def __init__(self, keybind: Shortcut) -> None:
        super().__init__(
            css_classes=("keybind",)
        )
        self.keybind = keybind
        for i in range(0, len(keybind.parts)):
            key = keybind.parts[i].lower()
            is_end = i >= len(keybind.parts) - 1
            if key in ICONS:
                self.append(
                    widget.Icon(
                        ICONS[key],
                        css_classes=("bind-key",)
                    )
                )
            else:
                if key in REPLACE:
                    key = REPLACE[key]
                self.append(
                    gtk.Label(
                        label=to_name(key) if len(key) == 1
                        else key.capitalize(),
                        css_classes=("bind-key",)
                    )
                )
            if not is_end:
                self.append(gtk.Label(label="+", css_classes=("plus",)))
        self.append(
            gtk.Label(
                label=f" - {keybind.description}",
                css_classes=("description",),
                # The user's own can be whole commands
                ellipsize=pango.EllipsizeMode.END,
                max_width_chars=40
            )
        )


class KeybindsBox(gtk.FlowBox):
    __gtype_name__ = "KeybindsBox"

    def __init__(self) -> None:
        super().__init__(
            css_classes=("keybinds-box",),
            selection_mode=gtk.SelectionMode.NONE,
            hexpand=True,
            max_children_per_line=3,
            row_spacing=2,
            column_spacing=2
        )
        binds = get_saved_binds()
        working = {
            bind.name for bind, shortcut, key, owner in resolve(binds)
            if key is not None and owner is shortcut
        }
        for category, icon in CATEGORIES.items():
            shown = [
                bind for bind in binds
                if bind.category == category and bind.name in working
            ]
            if not shown:
                continue
            box = gtk.Box(
                css_classes=("category-box",),
                orientation=gtk.Orientation.VERTICAL
            )
            label_box = gtk.Box(
                css_classes=("label-box",)
            )
            _icon = widget.Icon(icon)
            label = gtk.Label(
                label=category,
                css_classes=("category",),
                halign=gtk.Align.START
            )
            label_box.append(_icon)
            label_box.append(label)

            box.append(label_box)
            box.append(gtk.Separator())
            for bind in shown:
                box.append(KeybindWidget(bind))
            self.append(box)

    def destroy(self) -> None:
        ...


class KeybindsWindow(widget.LayerWindow):
    __gtype_name__ = "KeybindsWindow"

    def __init__(self, app: gtk.Application) -> None:
        self.scrollable = gtk.ScrolledWindow(
            hscrollbar_policy=gtk.PolicyType.NEVER
        )
        super().__init__(
            app,
            css_classes=("keybinds",),
            keymode=layer_shell.KeyboardMode.ON_DEMAND,
            layer=layer_shell.Layer.OVERLAY,
            hide_on_esc=True,
            name="keybindings",
            height=1,
            width=1,
            setup_popup=True,
            child=self.scrollable
        )
        self._child: KeybindsBox | None = None

        if __debug__:
            weakref.finalize(
                self, lambda: logger.debug("InfoWindow finalized")
            )

    def on_show(self) -> None:
        self._child = KeybindsBox()
        self.scrollable.set_child(self._child)
        # The window gets its smallest size, so that's the whole list, or what
        # fits on the smallest monitor next to the bar and the gaps
        space = min(
            monitor.get_geometry().height
            for monitor in gdk.Display.get_default().get_monitors()
        ) - 128
        width = self._child.measure(gtk.Orientation.HORIZONTAL, -1)[0]
        height = self._child.measure(gtk.Orientation.VERTICAL, width)[1]
        self.scrollable.set_min_content_height(min(height, space))

    def on_hide(self) -> None:
        if self._child:
            self._child.destroy()
            self.scrollable.set_child(None)
        self._child = None

    def destroy(self) -> None:
        super().destroy()

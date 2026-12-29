import asyncio
import json
import math
import subprocess
import typing as t
import weakref
from repository import gtk, glib
from src.variables import Globals
from utils.layout import Box, arrange, to_corner
from utils.logger import logger
from utils.styles import toggle_css_class
import src.widget as widget

from src.modules.settings.base import Category
from src.modules.settings.base import DropdownRow, DropdownItem
from src.modules.settings.base import RowTemplate
from src.modules.settings.base import TextRow
from src.modules.settings.base import SwitchRow

# KScreen's numbers
ROTATIONS = {
    1: "none", 2: "left", 4: "inverted", 8: "right",
    16: "flipped", 32: "flipped90", 64: "flipped180", 128: "flipped270"
}
VRR = {0: "never", 1: "always", 2: "automatic"}
SIDEWAYS = ("left", "right", "flipped90", "flipped270")

type State = dict[str, str]
type Output = dict[str, t.Any]


def on_off(value: bool) -> str:
    return "enable" if value else "disable"


def get_state(output: Output, names: dict[int, str]) -> State:
    """The output like kscreen-doctor wants to hear it"""
    state = {
        "mode": output["currentModeId"],
        "position": f"{output["pos"]["x"]},{output["pos"]["y"]}",
        "scale": f"{output["scale"]:g}",
        "rotation": ROTATIONS.get(output["rotation"], "none"),
        "priority": str(output["priority"]),
        "mirror": names.get(output["replicationSource"], "none")
    }
    # These only show up when the monitor can do it
    if "enabled" in output:
        state = {"enabled": on_off(output["enabled"])} | state
    if "vrrPolicy" in output:
        state["vrrpolicy"] = VRR[output["vrrPolicy"]]
    if "hdr" in output:
        state["hdr"] = on_off(output["hdr"])
        state["wcg"] = on_off(output.get("wcg", output["hdr"]))
    if "sdr-brightness" in output:
        state["sdr-brightness"] = str(output["sdr-brightness"])
    return state


def get_arguments(changes: dict[str, State]) -> list[str]:
    return [
        f"output.{name}.{value}" if key == "enabled"
        else f"output.{name}.{key}.{value}"
        for name, state in changes.items()
        for key, value in state.items()
    ]


def is_on(state: State) -> bool:
    return state.get("enabled") != "disable"


def has_place(state: State, states: dict[str, State]) -> bool:
    """KWin only lets it mirror a monitor that's on"""
    source = states.get(state["mirror"])
    return is_on(state) and (source is None or not is_on(source))


def get_box(output: Output, state: State) -> Box:
    size = next(
        mode["size"] for mode in output["modes"] if mode["id"] == state["mode"]
    )
    # KWin only knows 120ths, and rounds up
    steps = round(float(state["scale"]) * 120)
    sides = [
        math.ceil(size[side] * 120 / steps) for side in ("width", "height")
    ]
    if state["rotation"] in SIDEWAYS:
        sides.reverse()
    x, y = state["position"].split(",")
    return Box(int(x), int(y), *sides)


def make_room(
    changes: dict[str, State],
    states: dict[str, State],
    outputs: dict[str, Output]
) -> dict[str, State]:
    """The other monitors have to move too, so they get changes as well"""
    changed = {
        name: state | changes.get(name, {}) for name, state in states.items()
    }
    before, after = (
        {
            name: get_box(outputs[name], state)
            for name, state in side.items() if has_place(state, side)
        }
        for side in (states, changed)
    )
    if before == after:
        return changes
    moved = [
        name for name in after
        if name not in before or "position" in changes.get(name, {})
    ]
    boxes = arrange(before, after, moved)
    # KWin remembers where the others were, and that has to fit when they're
    # back. Their size doesn't matter until then
    for name in changed.keys() - boxes.keys():
        x, y = changed[name]["position"].split(",")
        boxes[name] = Box(int(x), int(y), 0, 0)
    changes = {name: dict(change) for name, change in changes.items()}
    for name, box in to_corner(boxes).items():
        changes.setdefault(name, {})["position"] = f"{box.x},{box.y}"
    return changes


async def run_doctor(*args: str) -> str:
    process = await asyncio.create_subprocess_exec(
        "kscreen-doctor", *args, stdout=subprocess.PIPE
    )
    output, _ = await process.communicate()
    return output.decode()


def is_position(text: str) -> bool:
    parts = text.split(",")
    return len(parts) == 2 and all(p.strip().isdigit() for p in parts)


def is_scale(text: str) -> bool:
    return text.isdigit() and 50 <= int(text) <= 300


def is_nits(text: str) -> bool:
    return text.isdigit() and 100 <= int(text) <= 1000


class YesNoDialog(gtk.ApplicationWindow):
    __gtype_name__ = "SettingsMonitorsYesNo"

    def __init__(
        self,
        callback: t.Callable[[bool], None]
    ) -> None:
        self.callback_ref = weakref.WeakMethod(callback)
        self.box = gtk.Box(
            orientation=gtk.Orientation.VERTICAL
        )
        super().__init__(
            application=Globals.app,
            name="monitors-dialog",
            css_classes=("settings-monitors-dialog", "misc--dialog"),
            title="Monitor Settings Confirmation",
            child=self.box
        )
        self.title = gtk.Label(
            css_classes=("title",),
            xalign=0
        )
        self.description = gtk.Label(
            css_classes=("description",),
            use_markup=True,
            xalign=0
        )

        self.title.set_text("Save Settings?")
        self._description = (
            "Settings will be automatically canceled in <b>{}</b>"
        )
        self.left = 10
        self.description.set_markup(self._description.format("10"))

        self.box.append(self.title)
        self.box.append(self.description)

        self.actions_box = gtk.Box(
            css_classes=("actions-box",),
            hexpand=True,
            halign=gtk.Align.END
        )
        self.no_button = gtk.Button(
            css_classes=("no", "text"),
            label="No"
        )
        self.yes_button = gtk.Button(
            css_classes=("yes", "filled"),
            label="Yes"
        )
        self.actions_box.append(self.no_button)
        self.actions_box.append(self.yes_button)

        self.button_handlers = {
            self.no_button: self.no_button.connect(
                "clicked", self.on_cancel
            ),
            self.yes_button: self.yes_button.connect(
                "clicked", self.on_yes
            )
        }
        self.box.append(self.actions_box)

        self.close_handler = self.connect(
            "close-request", self.on_close_request
        )

        self.source = glib.timeout_add(1000, self.on_timeout)

    def on_timeout(self) -> bool:
        self.left -= 1
        if self.left <= 0:
            self.on_cancel()
            self.source = -1
            return False
        self.description.set_markup(self._description.format(str(self.left)))
        return True

    def on_close_request(self, *args: t.Any) -> None:
        self.on_cancel()

    def on_cancel(self, *args: t.Any) -> None:
        self.return_value(False)

    def on_yes(self, *args: t.Any) -> None:
        self.return_value(True)

    def destroy(self) -> None:
        if hasattr(self, "button_handlers"):
            for button, handler in self.button_handlers.items():
                button.disconnect(handler)
        if self.source > 0:
            glib.source_remove(self.source)
        self.disconnect(self.close_handler)
        super().destroy()

    def return_value(self, value: bool) -> None:
        method = self.callback_ref()
        if method is not None:
            method(value)


class MonitorsPage(gtk.Box):
    __gtype_name__ = "SettingsMonitorsPage"

    def __init__(self) -> None:
        self.box = gtk.Box(
            css_classes=("page-box",),
            orientation=gtk.Orientation.VERTICAL
        )
        self.scrollable = gtk.ScrolledWindow(
            child=self.box,
            hscrollbar_policy=gtk.PolicyType.NEVER,
            vexpand=True
        )
        super().__init__(
            css_classes=("monitors-page", "settings-page",),
            orientation=gtk.Orientation.VERTICAL
        )

        self._dialog: YesNoDialog | None = None
        self.current = ""
        self.outputs: dict[str, dict[str, t.Any]] = {}
        self.states: dict[str, State] = {}
        self.changes: dict[str, State] = {}
        self.updating = False

        self.selector = DropdownRow(
            "Monitor",
            "Select monitor to configure",
            items=[], on_selected=self.on_select_monitor
        )
        self.refresh_button = gtk.Button(
            child=widget.Icon("refresh"),
            css_classes=("icon-tonal", "refresh-button"),
            valign=gtk.Align.CENTER,
            halign=gtk.Align.CENTER
        )
        self.selector.append(self.refresh_button)

        self.enabled = SwitchRow(
            "Enabled",
            "Enable or disable monitor",
            on_changed=self.on_switch
        )
        self.primary = SwitchRow(
            "Primary",
            "The one that comes first",
            on_changed=self.on_switch
        )
        self.hdr = SwitchRow(
            "HDR",
            "High dynamic range and wide colors",
            on_changed=self.on_switch
        )
        self.position = TextRow(
            "Position",
            "Where its top left corner is, like 1920,0. The others make room",
            on_text_changed=self.on_text,
            max_width_chars=10
        )
        self.scale = TextRow(
            "Scale",
            "Monitor scale, from 50 to 300",
            on_text_changed=self.on_text,
            max_length=3,
            max_width_chars=3,
            right_icon="percent"
        )
        self.sdr_brightness = TextRow(
            "SDR brightness",
            "How bright normal content is in HDR mode (100-1000 nits)",
            on_text_changed=self.on_text,
            max_length=4,
            max_width_chars=4
        )
        self.mode = DropdownRow(
            "Mode",
            "Screen resolution and hertz",
            items=[],
            on_selected=self.on_dropdown
        )
        self.rotation = DropdownRow(
            "Rotation",
            "Rotate or flip your screen however you need",
            items=[
                DropdownItem("none", "None"),
                DropdownItem("left", "90° left"),
                DropdownItem("right", "90° right"),
                DropdownItem("inverted", "Upside down"),
                DropdownItem("flipped", "Flipped"),
                DropdownItem("flipped90", "Flipped + 90°"),
                DropdownItem("flipped180", "Flipped + 180°"),
                DropdownItem("flipped270", "Flipped + 270°")
            ],
            on_selected=self.on_dropdown
        )
        self.vrr = DropdownRow(
            "VRR",
            "Adaptive Sync",
            items=[
                DropdownItem("never", "Off"),
                DropdownItem("always", "On"),
                DropdownItem("automatic", "Automatic")
            ],
            on_selected=self.on_dropdown
        )
        self.mirror = DropdownRow(
            "Mirror",
            "Copy screen from another monitor",
            items=[],
            on_selected=self.on_dropdown
        )

        # Which row is which setting, and what may be typed in
        self.keys: dict[RowTemplate, str] = {
            self.enabled: "enabled",
            self.primary: "priority",
            self.mode: "mode",
            self.position: "position",
            self.scale: "scale",
            self.rotation: "rotation",
            self.mirror: "mirror",
            self.vrr: "vrrpolicy",
            self.hdr: "hdr",
            self.sdr_brightness: "sdr-brightness"
        }
        self.checks: dict[RowTemplate, t.Callable[[str], bool]] = {
            self.position: is_position,
            self.scale: is_scale,
            self.sdr_brightness: is_nits
        }

        self.children = (
            self.selector, Category("Monitor"), *self.keys
        )
        for child in self.children:
            self.box.append(child)

        self.actions_box = gtk.Box(
            css_classes=("actions-box",),
            halign=gtk.Align.END
        )
        self.save_button = gtk.Button(
            css_classes=("filled",),
            label="Save",
            sensitive=False
        )
        self.cancel_button = gtk.Button(
            css_classes=("text",),
            label="Cancel"
        )
        self.actions_box.append(self.cancel_button)
        self.actions_box.append(self.save_button)

        self.button_handlers = {
            self.cancel_button: self.cancel_button.connect(
                "clicked", self.sync
            ),
            self.save_button: self.save_button.connect(
                "clicked", self.save
            ),
            self.refresh_button: self.refresh_button.connect(
                "clicked", self.sync
            )
        }
        self.append(self.scrollable)
        self.append(self.actions_box)
        self.sync()

    def sync(self, *args: t.Any) -> None:
        asyncio.create_task(self.sync_async())

    async def sync_async(self) -> None:
        text = await run_doctor("-j")
        try:
            outputs = json.loads(text[text.index("{"):])["outputs"]
        except (ValueError, KeyError) as e:
            logger.error("KScreen didn't answer", exc_info=e)
            return
        names = {output["id"]: output["name"] for output in outputs}
        self.outputs = {
            output["name"]: output for output in outputs
            if output["connected"]
        }
        self.states = {
            name: get_state(output, names)
            for name, output in self.outputs.items()
        }
        self.changes = {}
        self.save_button.set_sensitive(False)

        self.updating = True
        self.selector.set_items([
            DropdownItem(name, name) for name in self.outputs
        ])
        if self.current not in self.outputs:
            self.current = next(iter(self.outputs), "")
        self.selector.set_current(self.current)
        self.updating = False
        self.update_rows()

    def update_rows(self) -> None:
        output = self.outputs.get(self.current)
        if output is None:
            return
        state = self.states[self.current] | self.changes.get(self.current, {})

        self.updating = True
        self.mode.set_items([
            DropdownItem(
                mode["id"],
                f"{mode["size"]["width"]}x{mode["size"]["height"]}"
                f" @ {round(mode["refreshRate"], 2):g} Hz"
            )
            for mode in sorted(
                output["modes"], reverse=True, key=lambda mode: (
                    mode["size"]["width"], mode["size"]["height"],
                    mode["refreshRate"]
                )
            )
        ])
        self.mirror.set_items([
            DropdownItem("none", "None"),
            *(
                DropdownItem(name, name)
                for name in self.outputs if name != self.current
            )
        ])
        for row, key in self.keys.items():
            value = state.get(key)
            row.set_visible(value is not None)
            if value is None:
                continue
            if isinstance(row, SwitchRow):
                row.switch_set_active(value in ("enable", "1"))
            elif isinstance(row, DropdownRow):
                row.set_current(value)
            elif isinstance(row, TextRow):
                if key == "scale":
                    value = str(round(float(value) * 100))
                row.entry_update_text(value)
                toggle_css_class(row.entry_box, "incorrect", False)
        self.updating = False

    def change(self, key: str, value: str) -> None:
        if self.updating:
            return
        changes = self.changes.setdefault(self.current, {})
        if self.states[self.current].get(key) == value:
            changes.pop(key, None)
        else:
            changes[key] = value
        self.save_button.set_sensitive(any(self.changes.values()))

    def on_select_monitor(self, row: DropdownRow, item: DropdownItem) -> None:
        if not self.updating and item is not None:
            self.current = item.value
            self.update_rows()

    def on_switch(self, row: SwitchRow, value: bool) -> None:
        if row is self.primary:
            # KScreen moves the others down by itself
            self.change("priority", "1" if value else "2")
            return
        self.change(self.keys[row], on_off(value))
        if row is self.hdr:
            self.change("wcg", on_off(value))

    def on_dropdown(self, row: DropdownRow, item: DropdownItem) -> None:
        if item is not None:
            self.change(self.keys[row], item.value)

    def on_text(self, row: TextRow, text: str) -> None:
        correct = self.checks[row](text)
        toggle_css_class(row.entry_box, "incorrect", not correct)
        if not correct:
            return
        if row is self.scale:
            # 133% would become 132.5% on its way to KWin, see get_box()
            text = f"{round(int(text) * 1.2) / 120:g}"
        self.change(self.keys[row], text.replace(" ", ""))

    def save(self, *args: t.Any) -> None:
        if self._dialog:
            return
        self.changes = make_room(self.changes, self.states, self.outputs)
        asyncio.create_task(run_doctor(*get_arguments(self.changes)))
        self._dialog = YesNoDialog(self.on_dialog)
        self._dialog.present()
        self.set_sensitive(False)

    def on_dialog(self, save: bool) -> None:
        if self._dialog is None:
            return
        self._dialog.destroy()
        self._dialog = None
        self.set_sensitive(True)
        asyncio.create_task(self.finish(save))

    async def finish(self, save: bool) -> None:
        if not save:
            # Turning one off moves the others up, so they all need their old
            # number again. In order, because each one pushes the next
            priorities = sorted(
                (int(state["priority"]), name)
                for name, state in self.states.items() if is_on(state)
            )
            await run_doctor(
                *get_arguments({
                    name: {key: self.states[name][key] for key in changes}
                    for name, changes in self.changes.items()
                }),
                *(
                    f"output.{name}.priority.{priority}"
                    for priority, name in priorities
                )
            )
        await self.sync_async()

    def destroy(self) -> None:
        if self._dialog:
            self.on_dialog(False)
        for child in self.children:
            child.destroy()
        for button, handler in self.button_handlers.items():
            button.disconnect(handler)

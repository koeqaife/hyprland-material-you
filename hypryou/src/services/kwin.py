import asyncio
import json
import os
import typing as t
from utils.ref import Ref
from utils.logger import logger
from utils.service import Signals, AsyncService
from repository import gio, glib, gtk, gdk
from config import Settings, ASSETS_DIR, TEMP_DIR
from src.services.dbus import session_bus, call, send, on_signal, export

KWIN = "org.kde.KWin"
SCRIPTING = (KWIN, "/Scripting", "org.kde.kwin.Scripting")
KEYBOARD = ("org.kde.keyboard", "/Layouts", "org.kde.KeyboardLayouts")

# Everything with a monitor in it is keyed by connector name, like "eDP-1"

clients = Ref[dict[str, "Client"]]({}, name="clients")
# The main monitor comes first. Not a list, that would be new every time
monitor_order = Ref[tuple[str, ...]]((), name="monitor_order")
# The desktop each monitor shows
active_workspaces = Ref[dict[str, int]]({}, name="active_workspaces")
# The desktops that have windows on them, plus the one on screen
used_workspaces = Ref[dict[str, set[int]]]({}, name="used_workspaces")
# Monitors that show at least one window right now
occupied_monitors = Ref[set[str]](set(), name="occupied_monitors")
# Monitors where a window hides the wallpaper
covered_monitors = Ref[set[str]](set(), name="covered_monitors")
# Monitors with a fullscreen window on top
fullscreen_monitors = Ref[set[str]](set(), name="fullscreen_monitors")

# The layout's name, and the short one for the bar
active_layout = Ref("", name="active_layout")
layout_tag = Ref("", name="layout_tag")
layout_index = Ref(0, name="layout_index")
show_layout = Ref(False, name="show_layout")
night_light = Ref(False, name="night_light")


class ClientDict(t.TypedDict):
    id: str
    title: str
    app: str
    pid: int
    x: int
    y: int
    desktops: list[int]
    screen: str
    fullscreen: bool
    maximized: bool
    minimized: bool


class Client(Signals):
    def __init__(self, data: ClientDict) -> None:
        super().__init__()
        self._data = data

    def update(self, data: ClientDict) -> None:
        if data != self._data:
            self._data = data
            self.notify("changed")

    def get_icon(self) -> gtk.IconPaintable | None:
        app = self._data["app"]
        icon: gio.Icon | None = None
        for candidate in (app, app.lower(), app.replace(" ", "-").lower()):
            try:
                icon = gio.DesktopAppInfo.new(f"{candidate}.desktop").get_icon()
                break
            except TypeError:
                continue
        theme = gtk.IconTheme.get_for_display(gdk.Display.get_default())
        if icon is None:
            if not app or not theme.has_icon(app.lower()):
                return None
            icon = gio.ThemedIcon.new(app.lower())
        return theme.lookup_by_gicon(
            icon, 48, 1, gtk.TextDirection.NONE, gtk.IconLookupFlags(0)
        )

    @property
    def id(self) -> str:
        return self._data["id"]

    @property
    def title(self) -> str:
        return self._data["title"]

    @property
    def pid(self) -> int:
        return self._data["pid"]

    @property
    def at(self) -> tuple[int, int]:
        return (self._data["x"], self._data["y"])

    @property
    def workspace_id(self) -> int:
        """0 for a window that's on all of them."""
        desktops = self._data["desktops"]
        return desktops[0] if len(desktops) == 1 else 0


def update(state: dict[str, t.Any]) -> None:
    # Windows come bottom to top
    windows: list[ClientDict] = state["windows"]
    screens: dict[str, int] = {
        screen["name"]: screen["desktop"] for screen in state["screens"]
    }

    # When all of them are off, KWin has a stand-in that Plasma doesn't know
    if "Placeholder-1" not in screens:
        monitor_order.value = tuple(screens)

    known: dict[str, Client] = {}
    for window in windows:
        client = clients.value.get(window["id"])
        if client is None:
            client = Client(window)
        else:
            client.update(window)
        known[window["id"]] = client
    clients.value = known

    separated = Settings().get("separated_workspaces")
    active_workspaces.value = screens
    used_workspaces.value = {
        screen: {current} | {
            desktop
            for window in windows
            if window["screen"] == screen or not separated
            for desktop in window["desktops"]
        }
        for screen, current in screens.items()
    }

    top: dict[str, ClientDict] = {}
    covered: set[str] = set()
    for window in windows:
        current = screens.get(window["screen"])
        if (
            current is not None
            and not window["minimized"]
            and current in (window["desktops"] or [current])
        ):
            top[window["screen"]] = window
            if window["fullscreen"] or window["maximized"]:
                covered.add(window["screen"])
    occupied_monitors.value = set(top)
    covered_monitors.value = covered
    fullscreen_monitors.value = {
        screen for screen, window in top.items() if window["fullscreen"]
    }


_script_lock = asyncio.Lock()


async def run_script(code: str, name: str = "plasmayou-once") -> None:
    """KWin has no "do this" over dbus, but it runs any script it's given."""
    path = os.path.join(TEMP_DIR, f"{name}.js")
    async with _script_lock:
        with open(path, "w") as f:
            f.write(code)
        await call(*SCRIPTING, "unloadScript", "(s)", name)
        await call(*SCRIPTING, "loadScript", "(ss)", path, name)
        # Runs all the new ones. The number that loadScript returns can belong
        # to another script already, so don't run it by that
        await call(*SCRIPTING, "start")


def dispatch(code: str) -> None:
    asyncio.create_task(run_script(code))


def switch_workspace(target: int | str, monitor: str | None = None) -> None:
    """Takes a number, "+1", "-1" or "empty"."""
    if target == "empty":
        separated = Settings().get("separated_workspaces")
        find = (
            "workspace.desktops.find(d => !workspace.windowList().some("
            "w => !w.skipTaskbar && w.desktops.includes(d)"
            f"{" && w.output === screen" if separated else ""}))"
        )
    elif isinstance(target, str):
        find = (
            "workspace.desktops[workspace.desktops.indexOf("
            f"workspace.currentDesktopForScreen(screen)) + {int(target)}]"
        )
    else:
        find = f"workspace.desktops[{target - 1}]"
    dispatch(
        "const screen = workspace.screens.find("
        f"s => s.name === {json.dumps(monitor)}) || workspace.activeScreen;"
        f"const desktop = {find};"
        "if (desktop) workspace.setCurrentDesktopForScreen(desktop, screen);"
    )


def move_window(target: int, follow: bool) -> None:
    """The active window, to a workspace on the monitor it's on."""
    dispatch(
        "const w = workspace.activeWindow;"
        f"const d = workspace.desktops[{target - 1}];"
        "if (w && d && !w.specialWindow) { w.desktops = [d];" + (
            "workspace.setCurrentDesktopForScreen(d, w.output);"
            "workspace.activeWindow = w;"
            if follow else ""
        ) + "}"
    )


def focus_window(client: Client) -> None:
    dispatch(
        "const w = workspace.windowList().find("
        f"w => w.internalId.toString() === {json.dumps(client.id)});"
        "if (w) workspace.activeWindow = w;"
    )


def bring_window(title: str) -> None:
    """One of our own windows, to wherever the user is."""
    dispatch(
        "const s = workspace.activeScreen, w = workspace.windowList().find("
        f"w => w.pid === {os.getpid()} && w.caption === {json.dumps(title)});"
        "if (w) { workspace.sendClientToScreen(w, s);"
        "w.desktops = [workspace.currentDesktopForScreen(s)];"
        "workspace.activeWindow = w; }"
    )


async def sync_layout() -> None:
    try:
        layouts = await call(*KEYBOARD, "getLayoutsList")
        current = await call(*KEYBOARD, "getLayout")
    except glib.Error:
        # KWin only has this object while there's more than one layout
        show_layout.value = False
        layout_index.value = 0
        return
    show_layout.value = len(layouts) > 1
    short, own_label, active_layout.value = layouts[current]
    layout_tag.value = own_label or short
    layout_index.value = current


async def load_bridge() -> None:
    if __debug__:
        logger.debug("Loading the KWin script")
    with open(f"{ASSETS_DIR}/kwin/bridge.js") as f:
        code = f.read()
    await run_script(
        code.replace("@SHELL@", session_bus.get_unique_name() or ""),
        "plasmayou"
    )


class KWinService(AsyncService):
    async def app_init(self) -> None:
        settings = Settings()
        if settings.get("night_light.remember"):
            night_light.value = settings.get("night_light.value")
        else:
            settings.set("night_light.value", False)
        night_light.watch(lambda on: settings.set("night_light.value", on))

        export(
            "/KWin", "io.github.speenotpee.PlasmaYou.KWin",
            '<method name="Update"><arg type="s" direction="in"/></method>',
            {"Update": lambda state: update(json.loads(state))}
        )

    async def start(self) -> None:
        def layout_changed(*args: t.Any) -> None:
            asyncio.create_task(sync_layout())

        def kwin_appeared(*args: t.Any) -> None:
            # Also after KWin crashed, it comes back without any scripts
            asyncio.create_task(load_bridge())

        for signal in ("layoutChanged", "layoutListChanged"):
            on_signal(*KEYBOARD, signal, layout_changed)
        gio.bus_watch_name_on_connection(
            session_bus, KEYBOARD[0], gio.BusNameWatcherFlags.NONE,
            layout_changed, layout_changed
        )
        gio.bus_watch_name_on_connection(
            session_bus, KWIN, gio.BusNameWatcherFlags.NONE,
            kwin_appeared, None
        )

    def on_close(self) -> None:
        send(*SCRIPTING, "unloadScript", "(s)", "plasmayou")
        session_bus.flush_sync()

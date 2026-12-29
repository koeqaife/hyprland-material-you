"""Turns the settings into KDE's own config files."""
import asyncio
import os
import re
import typing as t
from config import CONFIG_DIR, Settings, default_settings
from repository import gio, glib
from utils.colors.cache import load_scheme
from utils.colors.generation import colors_signals
from utils.debounce import sync_debounce
from utils.logger import logger
from utils.service import Service
from src.services.dbus import call, notify_config, send, session_bus
from src.services.kwin import KWIN
from src.services.upower import on_battery

type Entry = tuple[str, str, str]  # file, group, key
type Value = str | int | float | bool

DEVICES = "/org/kde/KWin/InputDevice"
DEVICE = "org.kde.KWin.InputDevice"

# Krohnkite's names. The settings have the ones that make sense as a default
LAYOUTS = (
    "binaryTree", "tile", "monocle", "threeColumn", "spiral", "quarter",
    "stacked", "columns", "spread", "floating", "stair", "cascade"
)
# PowerDevil's numbers
LID_ACTIONS = {"": 0, "sleep": 1, "lock": 32, "dpms": 64}

written: dict[Entry, Value] = {}
write_lock = asyncio.Lock()


def get_shadow_color() -> str:
    """aarrggbb, and the default if that's not what's in the settings"""
    color = str(Settings().get("shadow.color")).removeprefix("#")
    if not re.fullmatch(r"([0-9a-fA-F]{2})?[0-9a-fA-F]{6}", color):
        color = default_settings["shadow.color"]
    return color.rjust(8, "f")


def kwin_entries() -> dict[Entry, Value]:
    settings = Settings()
    windows = settings.get_view_for("windows")
    tiling = windows.get("tiling")
    snap = windows.get("snap.enabled")
    gaps_out = windows.get("gaps_out")
    rounding = windows.get("rounding")
    border = windows.get("border_size")
    layout = windows.get("layout")
    shadow = settings.get_view_for("shadow")
    shadow_color = get_shadow_color()
    shadow_alpha = int(shadow_color[:2], 16) if shadow.get("enabled") else 0
    colors = load_scheme().current_colors

    groups: dict[str, dict[str, Value]] = {
        "Windows": {
            "PerOutputVirtualDesktops": settings.get("separated_workspaces"),
            "FocusPolicy": windows.get("focus"),
            "NextFocusPrefersMouse": windows.get("focus_under_mouse"),
            "WindowSnapZone": windows.get("snap.window_gap") if snap else 0,
            "BorderSnapZone": windows.get("snap.monitor_gap") if snap else 0,
            # Dragging a window to the edge, the tiler does that itself
            "ElectricBorderMaximize": not tiling,
            "ElectricBorderTiling": not tiling
        },
        "Wayland": {
            "EnablePrimarySelection": windows.get("middle_click_paste")
        },
        "Plugins": {
            "krohnkiteEnabled": tiling,
            "blurEnabled": settings.get("blur.enabled"),
            "kwin4_effect_shapecornersEnabled": bool(
                rounding or border or shadow_alpha
            )
        },
        "Effect-blur": {
            # KWin doesn't check these, and the strength is an index in a list
            "BlurStrength": min(max(settings.get("blur.strength"), 1), 15),
            "NoiseStrength": min(max(settings.get("blur.noise"), 0), 14),
            "Saturation": settings.get("blur.saturation")
        },
        "Script-krohnkite": {
            # Krohnkite starts with the lowest one, and 12 is the limit
            **{
                f"{name}LayoutOrder": 1 if name == layout else 12
                for name in LAYOUTS
            },
            "screenGapBetween": windows.get("gaps_in"),
            **{
                f"screenGap{side}": gaps_out
                for side in ("Left", "Right", "Top", "Bottom")
            }
        },
        "Round-Corners": {
            "UseSquircleShape": windows.get("squircle"),
            "OutlineColor": colors.get("primary", "#000000"),
            "InactiveOutlineColor": colors.get("outlineVariant", "#000000"),
            **{
                f"{prefix}ShadowColor": f"#{shadow_color[2:]}"
                for prefix in ("", "Inactive")
            },
            **{
                f"{state}ShadowAlpha": shadow_alpha
                for state in ("Active", "Inactive")
            },
            "Size": rounding,
            "InactiveCornerRadius": rounding,
            "ShadowSize": shadow.get("range"),
            "InactiveShadowSize": shadow.get("range"),
            "OutlineThickness": border,
            "InactiveOutlineThickness": border
        },
        "NightColor": {
            "Active": settings.get("night_light.value"),
            "NightTemperature": settings.get("night_light.temperature")
        }
    }
    entries: dict[Entry, Value] = {
        ("kwinrc", group, key): value
        for group, values in groups.items()
        for key, value in values.items()
    }
    # The rule itself is in xdg/kwinrulesrc
    for state in ("active", "inactive"):
        entries["kwinrulesrc", "plasmayou", f"opacity{state}"] = round(
            settings.get(f"opacity.{state}") * 100
        )
    # Without a rule the open windows would stay the way they are.
    # shortcut: it's forced, so the titlebar of a single window can't be
    # turned off, make KWin forget the rule when somebody wants that
    entries["kwinrulesrc", "plasmayou", "decorationpolicy"] = (
        "none" if tiling else "client-preference"
    )
    return entries


def idle_entries() -> dict[Entry, Value]:
    idle = Settings().get_view_for("idle")
    entries: dict[Entry, Value] = {}

    # KDE has one timer for locking, so it gets swapped when the charger is
    # plugged in or out. It's in minutes
    lock = idle.get(f"{"battery" if on_battery.value else "ac"}.lock")
    entries["kscreenlockerrc", "Daemon", "Autolock"] = lock > 0
    if lock:
        entries["kscreenlockerrc", "Daemon", "Timeout"] = round(lock / 60, 3)

    lid_action = Settings().get("lid_action")
    for profile, source in (
        ("AC", "ac"), ("Battery", "battery"), ("LowBattery", "battery")
    ):
        dpms = idle.get(f"{source}.dpms")
        sleep = idle.get(f"{source}.sleep")
        # Ours count from the one before, KDE's from the last input
        dpms_after = idle.get(f"{source}.lock") + dpms
        sleep_after = dpms_after + sleep
        display = f"{profile}/Display"
        suspend = f"{profile}/SuspendAndShutdown"
        entries["powerdevilrc", display, "DimDisplayWhenIdle"] = False
        entries["powerdevilrc", display, "TurnOffDisplayWhenIdle"] = dpms > 0
        entries["powerdevilrc", suspend, "AutoSuspendAction"] = int(sleep > 0)
        entries["powerdevilrc", suspend, "LidAction"] = LID_ACTIONS.get(
            lid_action, 0
        )
        # This is only about the lid, not about the timers
        entries["powerdevilrc", display, "LockBeforeTurnOffDisplay"] = (
            lid_action == "dpms"
        )
        if dpms:
            entries[
                "powerdevilrc", display, "TurnOffDisplayIdleTimeoutSec"
            ] = dpms_after
            # Locking starts another timer
            entries[
                "powerdevilrc", display,
                "TurnOffDisplayIdleTimeoutWhenLockedSec"
            ] = dpms
        if sleep:
            entries[
                "powerdevilrc", suspend, "AutoSuspendIdleTimeoutSec"
            ] = sleep_after
    return entries


def keyboard_entries() -> dict[Entry, Value]:
    settings = Settings().get_view_for("input")
    if not settings.get("enabled"):
        return {}
    options = ",".join(
        option.strip()
        for key in ("kb_options", "change_layout")
        for option in str(settings.get(key)).split(",")
        if option.strip()
    )
    return {
        ("kxkbrc", "Layout", "Use"): True,
        ("kxkbrc", "Layout", "ResetOldOptions"): True,
        ("kxkbrc", "Layout", "Model"): settings.get("kb_model"),
        ("kxkbrc", "Layout", "LayoutList"): settings.get("kb_layout"),
        ("kxkbrc", "Layout", "VariantList"): settings.get("kb_variant"),
        # Those are for the layouts in System Settings
        ("kxkbrc", "Layout", "DisplayNames"): "",
        ("kxkbrc", "Layout", "Options"): options,
        ("kcminputrc", "Keyboard", "RepeatRate"): settings.get("repeat_rate"),
        ("kcminputrc", "Keyboard", "RepeatDelay"): settings.get(
            "repeat_delay"
        ),
        ("kcminputrc", "Keyboard", "NumLock"): (
            0 if settings.get("numlock_by_default") else 1
        )
    }


def device_properties(touchpad: bool) -> dict[str, tuple[str, Value]]:
    """What KWin calls them on the bus, with the signature"""
    settings = Settings().get_view_for("input")
    pad = settings.get_view_for("touchpad")
    if not settings.get("enabled") or touchpad and not pad.get("enabled"):
        return {}
    properties: dict[str, tuple[str, Value]] = {
        "pointerAcceleration": ("d", float(settings.get("sensitivity"))),
        "leftHanded": ("b", settings.get("left_handed"))
    }
    if profile := settings.get("accel_profile"):
        name = f"pointerAccelerationProfile{profile.capitalize()}"
        properties[name] = ("b", True)
    if method := {
        "2fg": "scrollTwoFinger",
        "edge": "scrollEdge",
        "on_button_down": "scrollOnButtonDown"
    }.get(settings.get("scroll_method")):
        properties[method] = ("b", True)
    if not touchpad:
        properties["naturalScroll"] = ("b", settings.get("natural_scroll"))
        return properties

    click = "Clickfinger" if pad.get("clickfinger_behavior") else "Areas"
    return properties | {
        "disableWhileTyping": ("b", pad.get("disable_while_typing")),
        "naturalScroll": ("b", pad.get("natural_scroll")),
        "scrollFactor": ("d", float(pad.get("scroll_factor"))),
        "middleEmulation": ("b", pad.get("middle_button_emulation")),
        "lmrTapButtonMap": ("b", pad.get("tap_button_map") == "lmr"),
        "tapToClick": ("b", pad.get("tap_to_click")),
        "tapAndDrag": ("b", pad.get("tap_and_drag")),
        f"clickMethod{click}": ("b", True)
    }


async def apply_devices(*names: str) -> None:
    """KWin remembers these per device, so it's done for each one"""
    if not Settings().get("input.enabled"):
        return
    properties = "org.freedesktop.DBus.Properties"
    if not names:
        try:
            names = await call(
                KWIN, DEVICES, properties, "Get", "(ss)",
                "org.kde.KWin.InputDeviceManager", "devicesSysNames"
            )
        except glib.Error:
            return  # KWin runs in a window and has none
    for name in names:
        device = (KWIN, f"{DEVICES}/{name}", properties)
        try:
            info = await call(*device, "GetAll", "(s)", DEVICE)
            if not info.get("pointer"):
                continue
            for key, (kind, value) in device_properties(
                info["touchpad"]
            ).items():
                if info.get(key) != value:
                    await call(
                        *device, "Set", "(ssv)", DEVICE, key,
                        glib.Variant(kind, value)
                    )
        except glib.Error as e:
            # Unplugged, or KWin doesn't have this one for this device
            logger.warning("Couldn't set up %s: %s", name, e.message)


def to_text(value: Value) -> str:
    return str(value).lower() if isinstance(value, bool) else str(value)


def read_files(names: t.Iterable[str]) -> dict[str, bytes]:
    files = {}
    for name in names:
        try:
            with open(os.path.join(CONFIG_DIR, name), "rb") as f:
                files[name] = f.read()
        except FileNotFoundError:
            files[name] = b""
    return files


async def write(entries: dict[Entry, Value]) -> set[str]:
    """Returns the files that aren't the same anymore"""
    async with write_lock:
        changes = {
            entry: value for entry, value in entries.items()
            if written.get(entry) != value
        }
        before = read_files({file for file, _, _ in changes})
        for (file, group, key), value in changes.items():
            process = await asyncio.create_subprocess_exec(
                "kwriteconfig6", "--file", file,
                *(part for name in group.split("/")
                  for part in ("--group", name)),
                "--key", key, "--", to_text(value)
            )
            if await process.wait() == 0:
                written[file, group, key] = value
        after = read_files(before)
    changed = {name for name in before if before[name] != after[name]}
    # Only now, or KWin would try the new layout with the old variant
    for name in changed:
        notify_config(name, [
            (group, key) for file, group, key in changes if file == name
        ])
    return changed


async def apply() -> None:
    changed = await write(
        kwin_entries() | idle_entries() | keyboard_entries()
    )
    if __debug__:
        logger.debug("Changed KDE configs: %s", changed or "none")
    if changed & {"kwinrc", "kwinrulesrc"}:
        send(KWIN, "/KWin", KWIN, "reconfigure")
    if "kwinrc" in changed:
        # KWin leaves out its effects when it's told to reconfigure
        for effect in ("blur", "kwin4_effect_shapecorners"):
            send(
                KWIN, "/Effects", "org.kde.kwin.Effects", "reconfigureEffect",
                "(s)", effect
            )
    if "powerdevilrc" in changed:
        power = "org.kde.Solid.PowerManagement"
        send(
            power, "/org/kde/Solid/PowerManagement", power,
            "reparseConfiguration"
        )
        send(
            power, "/org/kde/Solid/PowerManagement", power, "refreshStatus"
        )
    if "kscreenlockerrc" in changed:
        send(
            "org.kde.screensaver", "/ScreenSaver", "org.kde.screensaver",
            "configure"
        )


@sync_debounce(100)
def on_changed(*args: t.Any) -> None:
    asyncio.create_task(apply())


@sync_debounce(100)
def on_input_changed() -> None:
    asyncio.create_task(apply_devices())


def on_settings_changed(key: str, value: t.Any) -> None:
    on_changed()
    if key.startswith("input."):
        on_input_changed()


class KWinConfigService(Service):
    def start(self) -> None:
        Settings()._signals.watch("changed", on_settings_changed)
        colors_signals.watch("changed", on_changed)
        on_battery.watch(on_changed)
        on_changed()
        on_input_changed()
        session_bus.signal_subscribe(
            KWIN, "org.kde.KWin.InputDeviceManager", "deviceAdded", DEVICES,
            None, gio.DBusSignalFlags.NONE,
            lambda *args: asyncio.create_task(
                apply_devices(args[5].unpack()[0])
            )
        )

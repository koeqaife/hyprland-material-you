import os
from os.path import join as pjoin
import filecmp
import itertools
import json
import shutil
import typing as t
from utils.logger import logger
from utils.service import Signals
from utils.ref import Ref

T = t.TypeVar('T')

HOME = os.environ["HOME"]

CACHE_DIR = os.getenv("XDG_CACHE_HOME", f"{HOME}/.cache")
CONFIG_DIR = os.getenv("XDG_CONFIG_HOME", f"{HOME}/.config")
PICTURES_DIR = os.getenv("XDG_PICTURES_DIR", f"{HOME}/Pictures")
APP_CACHE_DIR = pjoin(CACHE_DIR, "plasmayou")
ORIGINAL_DIR = "/usr/lib/plasmayou"
# one per session, client.c builds the same path
TEMP_DIR = pjoin(
    os.getenv("XDG_RUNTIME_DIR", "/tmp"),
    "plasmayou-" + os.path.basename(os.getenv("WAYLAND_DISPLAY", "none"))
)
ASSETS_DIR = "/usr/share/plasmayou"

SETTINGS_VERSION = 1

color_templates = pjoin(APP_CACHE_DIR, "colors")
styles_output = pjoin(APP_CACHE_DIR, "style.css")
scss_variables = pjoin(TEMP_DIR, "_variables.scss")
# Colors, options and the wallpaper for the lock screen
look_dir = pjoin(APP_CACHE_DIR, "greeter")
main_scss = pjoin(ASSETS_DIR, "scss", "main.scss")
config_dir = pjoin(CONFIG_DIR, "plasmayou")
settings_path = pjoin(config_dir, "settings.json")
socket_path = pjoin(TEMP_DIR, "socket")
# NOTE: ~/wallpaper is for backward compatibility with v1
# Someone asked me to add ~/Pictures/Wallpapers :P
wallpaper_dirs = [
    pjoin(PICTURES_DIR, "wallpapers"),
    pjoin(HOME, "wallpaper"),
    pjoin(PICTURES_DIR, "Wallpapers")
]

info = {
    "name": "PlasmaYou",
    "author": "koeqaife, ported to KDE by SpeeNotPee",
    "github": "https://github.com/SpeeNotPee/PlasmaYou",
    "upstream": "https://github.com/koeqaife/hyprland-material-you",
    "ko-fi": "https://ko-fi.com/koeqaife"
}

default_settings: dict[str, t.Any] = {
    "is_24hr_clock": True,
    "show_network_speed": False,
    "always_show_battery": False,
    "corners": True,
    "separated_workspaces": True,
    "one_popup_at_time": True,
    "power_menu_cancel_button": True,
    "secure_cliphist": False,
    "floating_sidebar": False,
    "floating_bar": False,
    "bar_background": "solid",
    "hide_empty_workspaces": False,

    "appearance.color": "",
    "appearance.dark_mode": True,
    # An image, or the project.json of a Wallpaper Engine wallpaper
    "appearance.wallpaper": f"{ASSETS_DIR}/default_wallpaper.jpg",
    # For monitors that show another one: {"HDMI-A-1": "/a/path"}
    "appearance.monitor_wallpapers": {},
    "appearance.scheme": "tonal_spot",

    "themes.kde": True,
    "themes.gtk3": True,
    "themes.gtk4": True,
    "themes.kitty": False,
    "themes.wezterm": False,
    "themes.alacritty": False,
    "themes.telegram": False,

    # Empty keeps the icons and the cursor picked in System Settings
    "icons.dark": "",
    "icons.light": "",
    "cursor.name": "",
    "cursor.size": 24,

    "blur.enabled": True,
    "blur.strength": 8,
    "blur.noise": 5,
    "blur.saturation": 150,

    "shadow.enabled": True,
    "shadow.range": 10,
    "shadow.color": "3f000000",

    "opacity": 1.0,
    "opacity.active": 1.0,
    "opacity.inactive": 1.0,

    # Shell commands
    "apps.browser": "gtk-launch $(xdg-settings get default-web-browser)",
    "apps.editor": "kate",
    "apps.files": "dolphin",
    "apps.terminal": (
        "$(kreadconfig6 --group General --key TerminalApplication"
        " --default konsole)"
    ),

    # Seconds, each one counts from the one before it
    "idle.ac.lock": 300,
    "idle.ac.dpms": 60,
    "idle.ac.sleep": 0,
    "idle.battery.lock": 60,
    "idle.battery.dpms": 60,
    "idle.battery.sleep": 60,
    "lid_action": "dpms",

    # Off: whatever System Settings has for normal Plasma
    "input.enabled": False,
    "input.kb_model": "",
    "input.kb_layout": "us",
    "input.kb_variant": "",
    "input.kb_options": "",
    "input.change_layout": "",
    "input.numlock_by_default": False,
    "input.repeat_rate": 25,
    "input.repeat_delay": 600,
    "input.sensitivity": 0.0,
    "input.accel_profile": "",
    "input.left_handed": False,
    "input.scroll_method": "",
    "input.natural_scroll": False,

    "input.touchpad.enabled": False,
    "input.touchpad.disable_while_typing": True,
    "input.touchpad.natural_scroll": False,
    "input.touchpad.scroll_factor": 1.0,
    "input.touchpad.middle_button_emulation": False,
    "input.touchpad.tap_button_map": "lrm",
    "input.touchpad.clickfinger_behavior": False,
    "input.touchpad.tap_to_click": True,
    "input.touchpad.tap_and_drag": True,

    "windows.tiling": True,
    "windows.layout": "binaryTree",
    "windows.gaps_in": 10,
    "windows.gaps_out": 12,
    "windows.border_size": 0,
    "windows.rounding": 16,
    "windows.squircle": False,
    "windows.focus": "FocusFollowsMouse",
    "windows.focus_under_mouse": False,
    "windows.middle_click_paste": True,
    "windows.snap.enabled": False,
    "windows.snap.window_gap": 10,
    "windows.snap.monitor_gap": 10,

    "night_light.temperature": 3500,
    "night_light.value": False,
    "night_light.remember": True,

    "keybinds_overrides": [],
    "disabled_keybinds": [],
    "custom_keybinds": [],

    "old_fullscreen_behavior": False,

    # 0 -> Show all
    # 1 -> Hide sensitive content
    # 2 -> Hide all content
    # 3 -> Disable
    "lockscreen.notifications": 1,
    # Mpris player in lockscreen
    "lockscreen.media": True,
    # If use "Unlock" button
    "lockscreen.always_reveal_input": False,
    # New notifications counter
    "lockscreen.notifications_counter": False,

    # Mpris player on bar
    # 0 -> Default
    # 1 -> Private
    # 2 -> Collapse
    "bar_media_style": 0
}

# What has to be in these lists, and in the pairs of dicts
ENTRIES: dict[str, t.Callable[[t.Any], bool]] = {
    "appearance.monitor_wallpapers": lambda pair: isinstance(pair[1], str),
    "disabled_keybinds": lambda entry: isinstance(entry, str),
    "custom_keybinds": lambda entry: (
        isinstance(entry, dict)
        and all(isinstance(text, str) for text in entry.values())
    ),
    "keybinds_overrides": lambda entry: (
        isinstance(entry, dict)
        and isinstance(entry.get("id"), str)
        and isinstance(entry.get("action", ""), str)
        and isinstance(bind := entry.get("bind", []), list)
        and all(isinstance(part, str) for part in bind)
    )
}


def makedirs() -> None:
    os.makedirs(config_dir, exist_ok=True)
    os.makedirs(color_templates, exist_ok=True)
    os.makedirs(APP_CACHE_DIR, exist_ok=True)
    os.makedirs(look_dir, exist_ok=True)
    os.makedirs(TEMP_DIR, exist_ok=True)
    os.makedirs(wallpaper_dirs[0], exist_ok=True)


def get_version() -> str:
    if ver := getattr(get_version, "_version", None):
        return str(ver)
    with open(pjoin(ORIGINAL_DIR, "version.txt")) as f:
        version = f.read()
    setattr(get_version, "_version", version)
    return version


def keep_copy(path: str) -> str:
    """The older ones can have settings in them that aren't anywhere else"""
    for number in itertools.count():
        copy = f"{path}.broken{number or ""}"
        if not os.path.exists(copy):
            return shutil.copyfile(path, copy)
        if filecmp.cmp(path, copy, shallow=False):
            return copy
    raise AssertionError


def read_settings() -> dict[str, t.Any]:
    """People edit this file, so what can't be right is left out. When it can't
    be read at all that's a ValueError"""
    with open(settings_path, 'r') as f:
        values = json.load(f)
    if not isinstance(values, dict):
        raise ValueError("it has to start with a {")
    for key in values.keys() & default_settings.keys():
        value, default = values[key], default_settings[key]
        if isinstance(default, float) and type(value) is int:
            values[key] = float(value)
        elif type(value) is not type(default):
            logger.warning("Ignoring the setting %s: %r", key, value)
            del values[key]
        elif is_right := ENTRIES.get(key):
            entries = value.items() if isinstance(value, dict) else value
            values[key] = type(value)(filter(is_right, entries))
            if values[key] != value:
                logger.warning("Ignoring some of %s: %r", key, value)
    return values


class Settings:
    __slots__ = (
        "_signals", "_initialized",
        "_values", "_allow_saving",
        "_file_dict", "_views",
        "mutable", "broken"
    )
    _instance: t.Optional['Settings'] = None

    def __new__(cls) -> 'Settings':
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        if not hasattr(self, '_initialized'):
            self._signals = Signals()
            self._initialized = True
            self._values: dict[str, Ref[t.Any]] = {}
            self._allow_saving = False
            self._file_dict: dict[str, t.Any] = {}
            self._views: dict[str, SettingsView] = {}
            self.mutable = True
            self.broken = False
            try:
                self.sync()
            except ValueError as e:
                self.broken = True
                # The next change saves over it
                logger.error(
                    "Using the default settings, because settings.json is "
                    "broken: %s. There's a copy in %s",
                    e, keep_copy(settings_path)
                )
            self._allow_saving = True

    def _ensure_ref(self, key: str) -> None:
        if key not in self._values:
            if key not in default_settings:
                raise KeyError(f"{key} doesn't exist in settings")
            self._create_ref(
                key,
                self._file_dict.get(key, default_settings.get(key))
            )

    def _create_ref(self, key: str, value: t.Any) -> None:
        if key in self._values.keys():
            return

        def wrapper(new_value: str) -> None:
            self.save()
            self.notify_changed(key, new_value)

        ref = Ref(value, name=f"settings.{key}", deep=True)
        ref.watch(wrapper)
        ref.create_ref(wrapper)
        self._values[key] = ref

    def _update_values(self, new: dict[str, t.Any]) -> None:
        new.pop("__version__", None)

        for key, value in new.items():
            if key not in default_settings.keys():
                continue
            if key in self._values.keys():
                ref = self._values[key]
                ref.value = value

        for key, ref in self._values.items():
            if key not in new.keys():
                self._values[key].value = default_settings[key]

    def save(self) -> None:
        if not self.mutable:
            return

        if not self._allow_saving:
            return
        new_dict = self.unpack()
        new_dict["__version__"] = SETTINGS_VERSION
        if new_dict != self._file_dict:
            self._file_dict = new_dict
            # Half a file would keep the shell from ever starting again. And
            # it can be a link into somebody's dotfiles
            path = os.path.realpath(settings_path)
            with open(f"{path}.new", 'w') as f:
                json.dump(self._file_dict, f, indent=4)
            os.replace(f"{path}.new", path)

    def sync(self) -> None:
        old = {key: self.get(key) for key in default_settings}
        try:
            self._file_dict = read_settings()
            self._update_values(self._file_dict)
            # Without a ref nothing else tells that these changed
            for key in default_settings.keys() - self._values.keys():
                if (value := self.get(key)) != old[key]:
                    self.notify_changed(key, value)
        except FileNotFoundError:
            if os.path.exists(os.path.dirname(settings_path)):
                with open(settings_path, 'w') as f:
                    f.write("{}")

    def notify_changed(self, key: str, value: t.Any) -> None:
        self._signals.notify(f"changed::{key}", value)
        self._signals.notify("changed", key, value)

    def unpack(self) -> dict[str, t.Any]:
        _dict = {}
        for key, value in self._file_dict.items():
            _dict[key] = value

        for key, ref in self._values.items():
            if (
                not (value := ref.unpack()) == default_settings[key]
                or key in self._file_dict
            ):
                _dict[key] = value
        return _dict

    def reset(self, key: str) -> None:
        self._ensure_ref(key)
        self.set(key, default_settings[key])

    def set(self, key: str, value: t.Any) -> None:
        self._ensure_ref(key)
        self._values[key].value = value

    def get(self, key: str) -> t.Any:
        if key in self._values.keys():
            return self._values[key].value
        else:
            return self._file_dict.get(key, default_settings[key])

    def get_ref(self, key: str) -> Ref[t.Any]:
        self._ensure_ref(key)
        return self._values[key]

    def toggle(self, key: str) -> None:
        self._ensure_ref(key)
        value = self.get(key)
        if isinstance(value, bool):
            self.set(key, not value)
        else:
            raise ValueError(f"{key} is not bool!")

    def toggle_between(self, key: str, first: T, second: T) -> None:
        self._ensure_ref(key)
        value = self.get(key)
        if value == first:
            self.set(key, second)
        elif value == second:
            self.set(key, first)

    def watch(
        self, key: str,
        callback: t.Callable[[t.Any], None],
        init_call: bool = True,
        **kwargs: t.Any
    ) -> int:
        self._ensure_ref(key)
        if init_call:
            callback(self.get(key))
        return self._signals.watch(f"changed::{key}", callback, **kwargs)

    def unwatch(self, handler_id: int) -> None:
        self._signals.unwatch(handler_id)

    def get_view_for(self, key: str) -> "SettingsView":
        if key in self._views.keys():
            return self._views[key]
        else:
            view = SettingsView(key, self)
            self._views[key] = view
            return view


class SettingsView:
    __slots__ = ("_prefix", "_instance")

    def __init__(
        self,
        prefix: str,
        instance: Settings
    ) -> None:
        self._prefix = prefix
        self._instance = instance

    def save(self) -> None:
        self._instance.save()

    def sync(self) -> None:
        self._instance.sync()

    def notify_changed(self, key: str, value: str) -> None:
        key = f"{self._prefix}.{key}"
        self._instance.notify_changed(key, value)

    def unpack(self) -> dict[str, t.Any]:
        return self._instance.unpack()

    def reset(self, key: str) -> None:
        key = f"{self._prefix}.{key}"
        self._instance.reset(key)

    def set(self, key: str, value: t.Any) -> None:
        key = f"{self._prefix}.{key}"
        self._instance.set(key, value)

    def get(self, key: str) -> t.Any:
        key = f"{self._prefix}.{key}"
        return self._instance.get(key)

    def get_ref(self, key: str) -> Ref[t.Any]:
        key = f"{self._prefix}.{key}"
        return self._instance.get_ref(key)

    def toggle(self, key: str) -> None:
        key = f"{self._prefix}.{key}"
        self._instance.toggle(key)

    def toggle_between(self, key: str, first: T, second: T) -> None:
        key = f"{self._prefix}.{key}"
        self._instance.toggle_between(key, first, second)

    def watch(
        self,
        key: str,
        callback: t.Callable[[t.Any], None],
        init_call: bool = True,
        **kwargs: t.Any
    ) -> int:
        key = f"{self._prefix}.{key}"
        return self._instance.watch(
            key,
            callback,
            init_call,
            **kwargs
        )

    def unwatch(self, handler_id: int) -> None:
        self._instance.unwatch(handler_id)

    def get_view_for(self, key: str) -> "SettingsView":
        key = f"{self._prefix}.{key}"
        return self._instance.get_view_for(key)

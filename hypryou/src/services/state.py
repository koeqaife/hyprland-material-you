import time
from config import Settings
from config import color_templates, CONFIG_DIR
from utils.ref import Ref
from utils.styles import reload_css
from utils.service import Service
from utils.colors import generate_by_settings, update_kde
import typing as t
from types import NoneType
from utils.service import Signals
from os.path import join, exists
from config import TEMP_DIR
import os
from src.services.dbus import on_signal, send

STATE_FILE_VERSION = 2

_opened_windows = Ref[list[str]]([], name="opened_windows")
# KDE does the locking, this only follows it
is_locked = Ref(False, name="is_locked")
settings_page = Ref[str | None](
    None,
    name="settings_page",
    types=(str, NoneType)
)
restored_on = -1.0


class OpenedWindowsWatcher(Signals):
    def __init__(self) -> None:
        super().__init__()
        self.old_set: set[str] = set()

    def init(self) -> None:
        _opened_windows.watch(self.on_changed)

    def is_visible(self, window_name: str) -> bool:
        return window_name in _opened_windows.value

    def on_changed(self, new_value: list[str]) -> None:
        new_set = set(new_value)
        added = list(new_set - self.old_set)

        for window_name in added:
            self.notify(f"opened::{window_name}")
            self.notify(f"changed::{window_name}", True)

        removed = list(self.old_set - new_set)
        for window_name in removed:
            self.notify(f"closed::{window_name}")
            self.notify(f"changed::{window_name}", False)

        if added and Settings().get("one_popup_at_time"):
            for window_name in _opened_windows.value:
                if window_name not in added and window_name not in removed:
                    _opened_windows.value.remove(window_name)
                    self.notify(f"changed::{window_name}", False)

        self.old_set = new_set


opened_windows = OpenedWindowsWatcher()


def open_settings(page: str = "default") -> None:
    settings_page.value = page
    settings_page.notify_signal("open")


def open_window(window_name: str) -> None:
    if window_name not in _opened_windows.value:
        _opened_windows.value.append(window_name)


def close_window(window_name: str) -> None:
    if window_name in _opened_windows.value:
        _opened_windows.value.remove(window_name)


def toggle_window(window_name: str) -> None:
    if window_name in _opened_windows.value:
        _opened_windows.value.remove(window_name)
    else:
        _opened_windows.value.append(window_name)


def lock() -> None:
    send(
        "org.freedesktop.ScreenSaver", "/ScreenSaver",
        "org.freedesktop.ScreenSaver", "Lock"
    )


def save_state() -> None:
    if time.time() - restored_on < 60:
        return

    data = bytearray()
    data.extend(b"HY")
    data.append(STATE_FILE_VERSION)

    # Current settings page
    page_bytes = (settings_page.value or "").encode("utf-8")
    data.append(len(page_bytes))
    data.extend(page_bytes)

    # popups
    popups = _opened_windows.value
    data.append(len(popups))  # number of popups
    for popup in popups:
        pb = popup.encode("utf-8")
        if len(pb) > 255:
            raise ValueError(f"Popup name too long: {popup}")
        data.append(len(pb))
        data.extend(pb)

    with open(join(TEMP_DIR, "last-state"), "wb") as f:
        f.write(data)


def restore_state() -> None:
    path = join(TEMP_DIR, "last-state")
    if not exists(path):
        return

    with open(path, "rb") as f:
        data = f.read()
    os.remove(path)

    pos = 0
    if data[:2] != b'HY':
        return
    pos += 2

    version = data[pos]
    if version != STATE_FILE_VERSION:
        return
    pos += 1

    global restored_on
    restored_on = time.time()

    page_len = data[pos]
    pos += 1
    page = data[pos:pos + page_len].decode("utf-8")
    settings_page.value = page if page else None
    pos += page_len

    num_popups = data[pos]
    pos += 1

    for _ in range(num_popups):
        plen = data[pos]
        pos += 1
        popup = data[pos:pos + plen].decode("utf-8")
        pos += plen
        open_window(popup)


THEMES_CONFIGS = {
    "alacritty": (
        f"{color_templates}/alacritty.toml",
        f"{CONFIG_DIR}/alacritty/alacritty.toml"
    ),
    "kitty": (
        f"{color_templates}/kitty.conf",
        f"{CONFIG_DIR}/kitty/kitty.conf"
    ),
    "wezterm": (
        f"{color_templates}/wezterm.lua",
        f"{CONFIG_DIR}/wezterm/wezterm.lua"
    )
}


def is_linked(key: str) -> bool:
    path, dest = THEMES_CONFIGS[key]
    return os.path.islink(dest) and os.readlink(dest) == path


def update_theme_link(enabled: bool, key: str) -> None:
    path, dest = THEMES_CONFIGS[key]
    backup = f"{dest}.plasmayou-bak"
    is_ours = is_linked(key)
    if enabled and not is_ours:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if os.path.lexists(dest):
            if os.path.lexists(backup):
                # An older config of theirs, that one isn't ours to delete
                n = 1
                while os.path.lexists(f"{backup}{n}"):
                    n += 1
                os.rename(backup, f"{backup}{n}")
            os.replace(dest, backup)
        os.symlink(path, dest)
    elif not enabled and (is_ours or not os.path.lexists(dest)):
        # Otherwise somebody put their own there since then
        if os.path.lexists(backup):
            os.replace(backup, dest)
        elif is_ours:
            os.unlink(dest)


def on_settings_changed(key: str, value: t.Any) -> None:
    if key.startswith("themes."):
        key = key.removeprefix("themes.")
        if key in THEMES_CONFIGS.keys():
            update_theme_link(value, key)
        generate_by_settings(force=True)
    elif key in ("windows.rounding", "opacity", "blur.enabled"):
        reload_css()
    elif key.startswith("appearance."):
        generate_by_settings()
    elif key.startswith(("icons.", "cursor.")):
        update_kde(colors=False, emptied="" if value else key)


class StateService(Service):
    def app_init(self) -> None:
        settings = Settings()
        for key in THEMES_CONFIGS:
            if not is_linked(key) or settings.get(f"themes.{key}"):
                continue
            if settings.broken:
                # The link still knows that it's on, and it has to stay on
                # when the next change saves over the typo
                settings._file_dict[f"themes.{key}"] = True
            else:
                # Somebody deleted the settings
                update_theme_link(False, key)

    def start(self) -> None:
        opened_windows.init()
        Settings()._signals.watch("changed", on_settings_changed)

        def on_lock(active: bool) -> None:
            is_locked.value = active
            if active:
                # KWin wouldn't give them the keyboard back afterwards
                _opened_windows.value.clear()

        on_signal(
            "org.freedesktop.ScreenSaver", "/ScreenSaver",
            "org.freedesktop.ScreenSaver", "ActiveChanged", on_lock
        )

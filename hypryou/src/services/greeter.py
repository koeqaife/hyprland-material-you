"""What the lock screen and the login screen have to know. Those are QML, in
assets/greeter, and KDE and SDDM run them."""
import asyncio
import html
import json
import os
import re
from os.path import join
from config import Settings, look_dir
from repository import glib
from src.modules.notifications.item import get_messengers
from src.services.cliphist import copy_newest
from src.services.dbus import emit, export
from src.services.notifications import Notification, notifications
from src.services.state import is_locked
from src.services.wallpaper import send_look
from utils.colors.cache import load_scheme
from utils.colors.generation import colors_signals
from utils.debounce import sync_debounce
from utils.service import Service

PATH = "/Greeter"
INTERFACE = "io.github.speenotpee.PlasmaYou.Greeter"
SHOW_ALL, HIDE_SENSITIVE, HIDE_ALL, DISABLED = range(4)
COLORS = (
    "primary", "onPrimary", "background", "surfaceContainer",
    "surfaceContainerHigh", "onSurface", "onSurfaceVariant", "error"
)

seen: set[int] = set()


@sync_debounce(200)
def save_style(*args: object) -> None:
    colors = load_scheme().current_colors
    if not colors:
        return
    settings = Settings()
    style = {name: colors[name] for name in COLORS} | {
        "clock24": int(settings.get("is_24hr_clock")),
        "alwaysReveal": int(settings.get("lockscreen.always_reveal_input")),
        "media": int(settings.get("lockscreen.media"))
    }
    text = "[General]\n" + "".join(
        f"{key}={value}\n" for key, value in style.items()
    )
    path = join(look_dir, "style.ini")
    # Every setting that changes gets here
    if os.path.exists(path):
        with open(path) as f:
            if f.read() == text:
                return
    with open(f"{path}.new", "w") as f:
        f.write(text)
    os.replace(f"{path}.new", path)
    send_look()


def to_dict(item: Notification, mode: int) -> dict[str, str]:
    hidden = mode == HIDE_ALL or mode == HIDE_SENSITIVE and any(
        name in item.app_name.lower() for name in get_messengers()
    )
    body = html.unescape(re.sub(r"<[^>]*>", "", item.body))
    return {
        "app": item.app_name,
        "summary": "New notification" if hidden else item.summary,
        "body": "" if hidden else body
    }


def get_notifications() -> glib.Variant:
    settings = Settings().get_view_for("lockscreen")
    mode = settings.get("notifications")
    items = [] if mode == DISABLED else [
        to_dict(item, mode)
        for item in reversed(list(notifications.value.values()))
    ]
    count = (
        len(notifications.value.keys() - seen)
        if settings.get("notifications_counter") else 0
    )
    return glib.Variant("(s)", (json.dumps({"items": items, "new": count}),))


def on_locked(locked: bool) -> None:
    if locked:
        seen.clear()
        seen.update(notifications.value.keys())
    else:
        asyncio.create_task(asyncio.to_thread(copy_newest))


class GreeterService(Service):
    def start(self) -> None:
        colors_signals.watch("changed", save_style)
        Settings()._signals.watch("changed", save_style)
        save_style()

        export(
            PATH, INTERFACE,
            '<method name="Notifications"><arg type="s" direction="out"/>'
            '</method><signal name="Changed"/>',
            {"Notifications": get_notifications}
        )
        is_locked.watch(on_locked)
        notifications.watch(lambda _: emit(PATH, INTERFACE, "Changed", "()"))

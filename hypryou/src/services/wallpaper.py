"""Plasma draws the wallpaper, so whatever plugin it has can be used."""
import asyncio
import glob
import json
import os
import random
import re
import shutil
import socket
import typing as t
from os.path import join
from config import ASSETS_DIR, HOME, Settings, look_dir, wallpaper_dirs
from repository import gdk, gio, glib
from src.services import kwin
from src.services.dbus import call, session_bus
from utils.debounce import sync_debounce
from utils.logger import logger
from utils.service import Service

PLASMA = ("org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell")
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
IMAGE_PLUGIN = "org.kde.image"

# The first one that's installed. With the older one, big wallpapers can hang
# the graphics card
ENGINE_PLUGINS = (
    "com.github.captsilver.wallpaperEngineKde",
    "com.github.catsout.wallpaperEngineKde"
)
ENGINE_TYPES = {"scene", "video", "web"}
ENGINE_FILE = "project.json"
STEAM_DIR = join(HOME, ".steam", "steam")

LOGIN_SOCKET = "/run/plasmayou-login"


def copy_look() -> None:
    try:
        with open(join(look_dir, "style.ini"), "rb") as f:
            style = f.read()
        with open(join(look_dir, "wallpaper"), "rb") as f:
            image = f.read()
        with socket.socket(socket.AF_UNIX) as login:
            login.settimeout(20)
            login.connect(LOGIN_SOCKET)
            login.sendall(b"%ssize=%d\n\0%s" % (style, len(image), image))
    except (FileNotFoundError, ConnectionRefusedError):
        pass  # Not turned on, or one of the files isn't there yet
    except OSError as e:
        logger.warning("Nothing for the login screen: %s", e)


@sync_debounce(1000)
def send_look() -> None:
    """The login screen can't look into our home, session/login-look takes it
    there"""
    asyncio.create_task(asyncio.to_thread(copy_look))


def get_engine() -> str | None:
    folders = (glib.get_user_data_dir(), *glib.get_system_data_dirs())
    for plugin in ENGINE_PLUGINS:
        for folder in folders:
            if os.path.isdir(join(folder, "plasma", "wallpapers", plugin)):
                return plugin
    return None


def get_engine_wallpapers() -> list[str]:
    if get_engine() is None:
        return []
    libraries = {os.path.realpath(STEAM_DIR)}
    try:
        with open(join(STEAM_DIR, "steamapps", "libraryfolders.vdf")) as f:
            libraries |= {
                os.path.realpath(path)
                for path in re.findall(r'"path"\s+"([^"]+)"', f.read())
            }
    except OSError:
        pass
    return [
        path
        for library in sorted(libraries)
        for folder in (
            "workshop/content/431960",
            "common/wallpaper_engine/projects/myprojects"
        )
        for path in sorted(
            glob.glob(join(library, "steamapps", folder, "*", ENGINE_FILE))
        )
        if load_project(path).get("type", "").lower() in ENGINE_TYPES
    ]


def load_project(path: str) -> dict[str, t.Any]:
    try:
        with open(path, encoding="utf-8-sig") as f:
            project = json.load(f)
        return project if isinstance(project, dict) else {}
    except (OSError, ValueError) as e:
        logger.warning("Couldn't read %s: %s", path, e)
        return {}


def is_engine(path: str) -> bool:
    return os.path.basename(path) == ENGINE_FILE


def is_image(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in IMAGE_EXTENSIONS


def get_title(path: str) -> str:
    if is_engine(path):
        return load_project(path).get("title") or path.split("/")[-2]
    return os.path.basename(path)


def get_image(path: str) -> str:
    """A picture of the wallpaper, for thumbnails and colors"""
    if is_engine(path):
        preview = load_project(path).get("preview") or "preview.jpg"
        return join(os.path.dirname(path), preview)
    return path


def get_all_wallpapers() -> list[str]:
    return [
        f"{ASSETS_DIR}/default_wallpaper.jpg",
        *(
            entry.path
            for folder in wallpaper_dirs if os.path.isdir(folder)
            for entry in sorted(os.scandir(folder), key=lambda e: e.name)
            if entry.is_file() and is_image(entry.name)
        ),
        *get_engine_wallpapers()
    ]


def has_own(monitor: str) -> bool:
    own = Settings().get("appearance.monitor_wallpapers")
    return os.path.isfile(own.get(monitor, ""))


def get_wallpaper(monitor: str) -> str:
    settings = Settings()
    if has_own(monitor):
        return settings.get("appearance.monitor_wallpapers")[monitor]
    return settings.get("appearance.wallpaper")


def set_wallpaper(path: str, monitor: str = "") -> None:
    """Without a monitor it's the default, for all that have none of their
    own"""
    settings = Settings()
    if monitor:
        own = settings.get("appearance.monitor_wallpapers")
        settings.set("appearance.monitor_wallpapers", {**own, monitor: path})
    else:
        settings.set("appearance.wallpaper", path)


def use_default(monitor: str) -> None:
    settings = Settings()
    own = dict(settings.get("appearance.monitor_wallpapers"))
    own.pop(monitor, None)
    settings.set("appearance.monitor_wallpapers", own)


def set_random_wallpaper(monitor: str = "") -> None:
    set_wallpaper(random.choice(get_all_wallpapers()), monitor)


def get_plugin(path: str) -> tuple[str, dict[str, str]]:
    engine = get_engine() if is_engine(path) else None
    if engine is None:
        image = get_image(path)
        return IMAGE_PLUGIN, {"Image": glib.filename_to_uri(image, None)}
    project = load_project(path)
    folder = os.path.dirname(path)
    # The plugin wants scene.json here, even though it's inside scene.pkg
    file = join(folder, project.get("file") or "scene.json")
    kind = str(project.get("type") or "scene").lower()
    # The plugin makes a URL out of this one, and there these would end the
    # path
    library = path.split("/steamapps/")[0].translate(
        {ord(char): f"%{ord(char):02X}" for char in "%#?"}
    )
    return engine, {
        "SteamLibraryPath": library,
        "WallpaperWorkShopId": os.path.basename(folder),
        "WallpaperSource": f"{glib.filename_to_uri(file, None)}+{kind}"
    }


def is_same(ours: str, saved: str) -> bool:
    """KDE has its own way to write a URL into its files, and not noticing
    that would load every wallpaper twice at login"""
    first, second = (
        gio.File.new_for_commandline_arg(text) for text in (ours, saved)
    )
    return first.equal(second)


async def put(path: str, screen: int) -> bool:
    plugin, options = get_plugin(path)
    for _ in range(20):
        # It's empty until Plasma has made a desktop for a new monitor
        current = await call(*PLASMA, "wallpaper", "(u)", screen)
        if current:
            break
        await asyncio.sleep(1)
    else:
        return False
    if current.get("wallpaperPlugin") != plugin or not all(
        is_same(value, current.get(key, "")) for key, value in options.items()
    ):
        await call(
            *PLASMA, "setWallpaper", "(sa{sv}u)", plugin,
            {k: glib.Variant("s", v) for k, v in options.items()}, screen
        )
    return True


async def apply() -> None:
    default = Settings().get("appearance.wallpaper")
    shown_on = ""
    try:
        # Plasma numbers them in the same order
        for number, monitor in enumerate(kwin.monitor_order.value):
            path = get_wallpaper(monitor)
            if not os.path.isfile(path):
                logger.warning("The wallpaper is gone: %s", path)
                continue
            if not await put(path, number):
                logger.warning("Plasma has no desktop for %s", monitor)
            elif path == default:
                shown_on = shown_on or monitor
    except glib.Error as e:
        logger.warning("Plasma didn't take the wallpaper: %s", e.message)
    await save_for_lock(default, shown_on)


# Which wallpaper the picture for the lock screen shows
pictured = ""


async def save_for_lock(path: str, monitor: str) -> None:
    global pictured
    new = join(look_dir, "new.png")
    try:
        if not is_engine(path):
            await asyncio.to_thread(shutil.copyfile, path, new)
        elif not await take_picture(monitor, new):
            if pictured == path:
                return  # Better than the tiny preview
            # Most are GIFs, and the login screen doesn't take those
            gdk.Texture.new_from_filename(get_image(path)).save_to_png(new)
        os.replace(new, join(look_dir, "wallpaper"))
    except (glib.Error, OSError) as e:
        logger.warning("No wallpaper for the lock screen: %s", e)
    else:
        pictured = path
        send_look()


async def take_picture(name: str, file: str) -> bool:
    """Of an animated wallpaper, if a monitor shows it"""
    # That one needs the colors, and they need this file
    from src.services.state import is_locked

    monitor = next((
        monitor for monitor in gdk.Display.get_default().get_monitors()
        if monitor.get_connector() == name
    ), None)
    if monitor is None:
        return False
    # The first time a big one needs 6 seconds, and some have an intro. They
    # only move while nothing hides them
    seconds = 0
    while seconds < 15:
        await asyncio.sleep(1)
        seconds += not (
            is_locked.value or name in kwin.covered_monitors.value
        )
    size, scale = monitor.get_geometry(), monitor.get_scale()
    try:
        await call(
            *PLASMA, "grabContainmentImage", "(siis)", name,
            round(size.width * scale), round(size.height * scale), file
        )
    except glib.Error as e:
        logger.warning("Plasma took no picture: %s", e.message)
        return False
    return True


class WallpaperService(Service):
    task: asyncio.Task[None] | None = None

    def update(self, *args: t.Any) -> None:
        if self.task:
            self.task.cancel()
        self.task = asyncio.create_task(apply())

    def update_later(self, *args: t.Any) -> None:
        # Plasma needs a moment to give a new monitor its desktop, and to swap
        # them when another one is the main monitor
        glib.timeout_add_seconds(3, self.update)

    def start(self) -> None:
        global pictured
        pictured = Settings().get("appearance.wallpaper")  # At the last login
        for key in ("wallpaper", "monitor_wallpapers"):
            Settings().watch(f"appearance.{key}", self.update, False)
        gio.bus_watch_name_on_connection(
            session_bus, PLASMA[0], gio.BusNameWatcherFlags.NONE,
            self.update, None
        )
        kwin.monitor_order.watch(self.update_later)

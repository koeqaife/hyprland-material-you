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


def set_random_wallpaper() -> None:
    Settings().set(
        "appearance.wallpaper", random.choice(get_all_wallpapers())
    )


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


async def apply() -> None:
    path = Settings().get("appearance.wallpaper")
    if not os.path.isfile(path):
        logger.warning("The wallpaper is gone: %s", path)
        return
    plugin, options = get_plugin(path)
    monitors = gdk.Display.get_default().get_monitors()
    for screen in range(monitors.get_n_items()):
        try:
            current = await call(*PLASMA, "wallpaper", "(u)", screen)
            if all(
                current.get(key) == value for key, value in options.items()
            ) and current.get("wallpaperPlugin") == plugin:
                continue
            await call(
                *PLASMA, "setWallpaper", "(sa{sv}u)", plugin,
                {k: glib.Variant("s", v) for k, v in options.items()}, screen
            )
        except glib.Error as e:
            # Plasma hasn't made a desktop for this monitor yet
            logger.warning(
                "No wallpaper on screen %s: %s", screen, e.message
            )
    await save_for_lock(path)


async def save_for_lock(path: str) -> None:
    new = join(look_dir, "new.png")
    try:
        if is_engine(path):
            # Those are alive and the preview is tiny, so give Plasma some
            # time to draw it and take a picture
            await asyncio.sleep(5)
            if Settings().get("appearance.wallpaper") != path:
                return
            monitor = gdk.Display.get_default().get_monitors().get_item(0)
            size, scale = monitor.get_geometry(), monitor.get_scale()
            await call(
                *PLASMA, "grabContainmentImage", "(siis)",
                monitor.get_connector(), round(size.width * scale),
                round(size.height * scale), new
            )
        else:
            await asyncio.to_thread(shutil.copyfile, path, new)
        os.replace(new, join(look_dir, "wallpaper"))
    except (glib.Error, OSError) as e:
        logger.warning("No wallpaper for the lock screen: %s", e)
    else:
        send_look()


class WallpaperService(Service):
    def start(self) -> None:
        def update(*args: t.Any) -> None:
            asyncio.create_task(apply())

        Settings().watch("appearance.wallpaper", update, False)
        gio.bus_watch_name_on_connection(
            session_bus, PLASMA[0], gio.BusNameWatcherFlags.NONE,
            update, None
        )
        gdk.Display.get_default().get_monitors().connect(
            "items-changed", lambda *_: glib.timeout_add_seconds(3, update)
        )

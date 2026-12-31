"""Which wallpaper does each monitor get, and when does the lock screen get
its picture?"""
import asyncio
import json
import os
import shutil
import sys
import tempfile
import types
from unittest.mock import MagicMock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "hypryou"))
OWN = "appearance.monitor_wallpapers"
DEFAULT = "appearance.wallpaper"
settings = {}


class PlasmaError(Exception):
    message = ""


class Settings:
    def get(self, key):
        return settings[key]

    def set(self, key, value):
        settings[key] = value


# Everything it needs from the shell, so this runs without GTK
gdk = MagicMock()
kwin = types.SimpleNamespace(
    covered_monitors=types.SimpleNamespace(value=set()),
    monitor_order=types.SimpleNamespace(value=("DP-9", "eDP-1", "HDMI-A-1"))
)
locked = types.SimpleNamespace(value=False)
for name, content in {
    "config": {"ASSETS_DIR": "", "HOME": "", "Settings": Settings,
               "look_dir": "", "wallpaper_dirs": []},
    "repository": {"gdk": gdk, "gio": MagicMock(), "glib": MagicMock(
        Error=PlasmaError, Variant=lambda kind, value: value,
        filename_to_uri=lambda path, _: path)},
    "src.services": {"__path__": [os.path.join(HERE, "..", "hypryou", "src",
                                               "services")], "kwin": kwin},
    "src.services.dbus": {"call": None, "session_bus": None},
    "src.services.state": {"is_locked": locked},
    "utils": {"__path__": []},
    "utils.debounce": {"sync_debounce": lambda ms: lambda function: function},
    "utils.logger": {"logger": MagicMock()},
    "utils.service": {"Service": object},
}.items():
    sys.modules[name] = types.ModuleType(name)
    vars(sys.modules[name]).update(content)

from src.services import wallpaper  # noqa: E402

# Plasma knows no DP-9, and HDMI-A-1 only after two seconds. Then the picture:
# seconds when eDP-1 is covered or locked don't count
desktops = {1: {"wallpaperPlugin": "org.kde.image"}}
hidden = {}
now = 0
puts = []
pictures = []
broken = False


async def sleep(seconds):
    global now
    now += seconds
    if now == 22:
        desktops[2] = {"wallpaperPlugin": "org.kde.image"}
    what = hidden.get(now)
    kwin.covered_monitors.value = {"eDP-1"} if what == "covered" else {"DP-9"}
    locked.value = what == "locked"


async def to_thread(function, *args):
    function(*args)


async def call(name, path, interface, method, signature, *args):
    if method == "wallpaper":
        return desktops.get(args[0], {})
    if method == "setWallpaper":
        plugin, options, number = args
        desktops[number] = {"wallpaperPlugin": plugin, **options}
        puts.append(number)
    elif broken:
        raise PlasmaError
    else:
        pictures.append((now, args[:3]))
        with open(args[3], "w") as f:
            f.write("picture")


def shown():
    return {
        number: os.path.basename(os.path.dirname(
            options.get("WallpaperSource", "")
        )) or os.path.basename(options.get("Image", ""))
        for number, options in desktops.items()
    }


def get_lock():
    asyncio.run(wallpaper.apply())
    with open(os.path.join(folder, "wallpaper")) as f:
        return f.read()


wallpaper.asyncio = types.SimpleNamespace(sleep=sleep, to_thread=to_thread)
wallpaper.call = call
wallpaper.is_same = str.__eq__
wallpaper.get_engine = lambda: "engine"
wallpaper.send_look = lambda: None
gdk.Display.get_default.return_value.get_monitors.return_value = [MagicMock(**{
    "get_connector.return_value": name, "get_scale.return_value": 1.25,
    "get_geometry.return_value": types.SimpleNamespace(width=1536, height=864)
}) for name in ("DP-9", "eDP-1", "HDMI-A-1")]
gdk.Texture.new_from_filename = lambda path: types.SimpleNamespace(
    save_to_png=lambda new: shutil.copyfile(path, new)
)

with tempfile.TemporaryDirectory() as folder:
    wallpaper.look_dir = folder
    a, b, c = (os.path.join(folder, name) for name in "abc")
    for path in (a, b, c):
        with open(path, "w") as f:
            f.write(os.path.basename(path))
    scene, video = (
        os.path.join(folder, name, "project.json") for name in ("s", "v")
    )
    for path in (scene, video):
        os.mkdir(os.path.dirname(path))
        with open(path, "w") as f:
            json.dump({"preview": "small.gif"}, f)
        with open(wallpaper.get_image(path), "w") as f:
            f.write(f"small {os.path.basename(os.path.dirname(path))}")

    settings.update({DEFAULT: a, OWN: {}})
    before = settings[OWN]
    wallpaper.set_wallpaper(b, "HDMI-A-1")
    assert before == {}, "the default settings stay as they are"
    assert get_lock() == "a" and shown() == {1: "a", 2: "b"}, shown()
    wallpaper.set_wallpaper(c)
    assert get_lock() == "c" and shown() == {1: "c", 2: "b"}, "a new default"
    assert puts == [1, 2, 1], "only what changed"

    wallpaper.use_default("HDMI-A-1")
    wallpaper.use_default("HDMI-A-1")
    get_lock()
    assert shown() == {1: "c", 2: "c"} and settings[OWN] == {}, shown()
    settings[OWN] = {"HDMI-A-1": "/gone"}
    get_lock()
    assert shown() == {1: "c", 2: "c"}, "its file is gone"

    # Both show it, and the picture is of the first one that has a desktop
    now = 100
    hidden = {123: "covered", 124: "covered", 125: "locked", 129: "covered"}
    wallpaper.set_wallpaper(scene)
    assert get_lock() == "picture" and shown() == {1: "s", 2: "s"}, shown()
    assert pictures == [(139, ("eDP-1", 1920, 1080))], pictures

    # Nobody shows the default
    settings[OWN] = {"DP-9": c, "eDP-1": a, "HDMI-A-1": b}
    assert get_lock() == "picture", "it's still the right one"
    wallpaper.set_wallpaper(video)
    assert get_lock() == "small v" and shown() == {1: "a", 2: "b"}, shown()
    settings[OWN] = {}
    assert get_lock() == "picture", "a good one as soon as there is one"
    broken = True
    wallpaper.set_wallpaper(scene)
    assert get_lock() == "small s", "when Plasma can't take one"

print("wallpaper: each monitor gets its own, and the lock screen a good one")

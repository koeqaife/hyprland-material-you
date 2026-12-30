#!/usr/bin/env python3

import os
from __start__ import START
import atexit
import threading
from repository import gtk, gdk, gio, glib
import time
import typing as t
import logging
import signal
import traceback
import sys
import types

import utils.colors
from utils.styles import apply_css
from utils.logger import logger, setup_logger
from src.variables import Globals
from config import Settings, ASSETS_DIR, makedirs, APP_CACHE_DIR, styles_output

from gi.events import GLibEventLoop  # type: ignore[import-untyped]
import asyncio
from utils.handler import set_fatal_handler, ExitSignals
from utils.handler import exit_error, exit_hung

# Services
from utils.service import AsyncService, Service

from src.services.dbus import DBusService
from src.services.kwin import KWinService
from src.services.mpris import MprisService
from src.services.system_tray import TrayService
from src.services.cli import CliService, is_socket_exists
from src.services.notifications import NotificationsService
from src.services.idle_inhibitor import IdleInhibitorService
from src.services.apps import AppsService
from src.services.kwin_config import KWinConfigService
from src.services.shortcuts import ShortcutsService
from src.services.state import StateService
from src.services.state import save_state, restore_state
from src.services.upower import UPowerService
from src.services.greeter import GreeterService
from src.services.wallpaper import WallpaperService
from src.services.backlight import BacklightService
from src.services.audio import AudioService
from src.services.clock import ClockService
from src.services.network import NetworkService
from src.services.bluetooth_agent import BluetoothAgentService

import src.services.cliphist as cliphist

# Modules
from src.modules.bar import Bar, Corners
from src.modules.tray import TrayWindow
from src.modules.notifications.popups import Notifications
from src.modules.sidebar.window import SidebarWindow
from src.modules.apps_menu import AppsWindow
from src.modules.players import PlayersWindow
from src.modules.cliphist import ClipHistoryWindow
from src.modules.power import PowerMenuWindow
from src.modules.brightness import BrightnessWindow
from src.modules.popups import PopupsWindow
from src.modules.audio import AudioWindow
from src.modules.audio import MicsWindow
from src.modules.info import InfoWindow
from src.modules.clients import ClientsWindow
from src.modules.settings.window import SettingsWatcher
from src.modules.wifi_secrets import SecretsDialog
from src.modules.bluetooth_pin import PinDialog
from src.modules.emojis import EmojisWindow
from src.modules.keybinds import KeybindsWindow
from src.modules.calendar import CalendarWindow

from src.modules.settings.wallpapers import executor as wallpaper_executor

loop = GLibEventLoop()

APP_START = time.perf_counter()

services: tuple[AsyncService | Service, ...] = (
    StateService(),
    DBusService(),
    NetworkService(),
    KWinService(),
    KWinConfigService(),
    ShortcutsService(),
    NotificationsService(),
    TrayService(),
    MprisService(),
    CliService(),
    AppsService(),
    UPowerService(),
    WallpaperService(),
    GreeterService(),
    IdleInhibitorService(),
    BacklightService(),
    AudioService(),
    ClockService(),
    BluetoothAgentService()
)

popups_types = (
    TrayWindow,
    SidebarWindow,
    AppsWindow,
    PlayersWindow,
    ClipHistoryWindow,
    PowerMenuWindow,
    BrightnessWindow,
    AudioWindow,
    MicsWindow,
    InfoWindow,
    ClientsWindow,
    EmojisWindow,
    KeybindsWindow,
    CalendarWindow
)

windows_types = (
    Bar,
    Notifications,
    PopupsWindow,
)

type RegisterType = t.Callable[["PlasmaYou"], type[t.Any] | object]
module_register_types: dict[str, RegisterType] = {
    "wifi_secrets": SecretsDialog.register,
    "settings_watcher": SettingsWatcher.register,
    "bluetooth_pin": PinDialog.register
}


# kde-gtk-config keeps these up to date
GTK_SETTINGS = {
    "gtk-theme-name": "gtk-theme",
    "gtk-icon-theme-name": "icon-theme",
    "gtk-font-name": "font-name",
    "gtk-cursor-theme-name": "cursor-theme",
    "gtk-cursor-theme-size": "cursor-size",
    "gtk-enable-animations": "enable-animations",
    "gtk-enable-primary-paste": "gtk-enable-primary-paste"
}


def follow_gsettings() -> None:
    interface = gio.Settings.new("org.gnome.desktop.interface")
    settings = gtk.Settings.get_default()
    for name, key in GTK_SETTINGS.items():
        interface.bind(key, settings, name, gio.SettingsBindFlags.GET)

    # Not the size from settings.ini, that one is for X11 apps and has the
    # scale of the monitor in it
    def convert(*args: t.Any) -> None:
        settings.set_property("gtk-xft-dpi", round(
            96 * 1024 * interface.get_double("text-scaling-factor")
        ))
        settings.set_property(
            "gtk-interface-color-scheme",
            gtk.InterfaceColorScheme(interface.get_enum("color-scheme") + 1)
        )

    interface.connect("changed::text-scaling-factor", convert)
    interface.connect("changed::color-scheme", convert)
    convert()


class PlasmaYou(gtk.Application):
    __gtype_name__ = "PlasmaYou"

    def do_activate(self) -> None:
        self.windows: dict[gdk.Monitor, list[gtk.ApplicationWindow]] = {}
        self.corners: dict[gdk.Monitor, Corners] = {}
        self.registered: dict[str, t.Any] = {}

        self.hold()
        asyncio.create_task(self.start_app())
        Globals.app = self

    async def init_services(self) -> None:
        for service in services:
            try:
                if __debug__:
                    logger.debug(
                        "Starting service %s",
                        type(service).__name__
                    )
                if isinstance(service, AsyncService):
                    await service.app_init()
                elif isinstance(service, Service):
                    service.app_init()
                else:
                    logger.error(
                        "Unknown type of service: %s; Couldn't init.",
                        service
                    )
            except Exception as e:
                logger.critical(
                    "Couldn't initialize service %s.",
                    type(service).__name__, exc_info=e
                )
                exit_error()

    async def async_service_wrapper(self, service: AsyncService) -> None:
        try:
            await service.start()
        except Exception as e:
            logger.critical(
                "Service crashed on task: %s",
                type(service).__name__,
                exc_info=e
            )
            exit_error()

    def sync_service_wrapper(self, service: Service) -> None:
        try:
            service.start()
        except Exception as e:
            logger.critical(
                "Service crashed on task: %s",
                type(service).__name__,
                exc_info=e
            )
            exit_error()

    async def start_services(self) -> None:
        for service in services:
            if isinstance(service, AsyncService):
                self.tasks.append(
                    asyncio.create_task(self.async_service_wrapper(service))
                )
            elif isinstance(service, Service):
                glib.idle_add(self.sync_service_wrapper, service)
            else:
                logger.warning(
                    "Unknown type of service: %s; Couldn't start.",
                    service
                )

    async def start_app(self) -> None:
        await self.init_services()

        cache_ok = utils.colors.generate_by_settings()
        # An old one is better than none until the new colors are there
        if cache_ok or os.path.isfile(styles_output):
            apply_css()
        if cache_ok:
            # The colors are still there, but session/swap-configs brings
            # the normal cursor and GTK theme at every login
            utils.colors.update_kde(colors=False)

        self.tasks: list[asyncio.Task[t.Any]] = []
        await self.start_services()

        self.display = gdk.Display.get_default()
        follow_gsettings()
        icon_theme = gtk.IconTheme.get_for_display(self.display)
        icon_theme.add_search_path(f"{ASSETS_DIR}/icons")

        self.monitors = self.display.get_monitors()
        self.monitors.connect("items-changed", self.update_monitors)

        self.update_monitors()
        for window_type in popups_types:
            try:
                if __debug__:
                    logger.debug(
                        "Creating window %s",
                        window_type.__name__
                    )
                self.add_window(window_type(self))
            except Exception as e:
                logger.error(
                    "Couldn't add window %s.",
                    window_type.__name__, exc_info=e
                )

        for key, register_method in module_register_types.items():
            returned = register_method(self)
            self.registered[key] = returned

        logger.info(
            "Started in " +
            f"{int((APP_START - START) * 1000)}ms + " +
            f"{int((time.perf_counter() - APP_START) * 1000)}ms"
        )
        self.release()
        glib.timeout_add(100, restore_state)
        await asyncio.gather(*self.tasks)

    def get_monitors(self) -> gio.ListModel:
        monitors = self.display.get_monitors()
        return monitors

    def update_monitors(self, *_: t.Any) -> None:
        monitors = self.get_monitors()

        for monitor in list(self.windows.keys()):
            if monitor not in monitors:
                if __debug__:
                    logger.debug(
                        "Removing windows for monitor: %s",
                        monitor.get_model()
                    )
                for window in self.windows[monitor]:
                    if __debug__:
                        logger.debug(
                            "Removing window: %s",
                            type(window).__name__
                        )
                    window.destroy()
                self.windows[monitor].clear()
                del self.windows[monitor]

        for monitor in list(self.corners.keys()):
            if monitor not in monitors:
                if __debug__:
                    logger.debug(
                        "Removing corners for monitor: %s",
                        monitor.get_model()
                    )
                self.corners[monitor].destroy()
                del self.corners[monitor]

        for i, monitor in enumerate(list(monitors)):  # type: ignore[assignment]  # noqa
            if monitor not in self.windows:
                if __debug__:
                    logger.debug(
                        "Adding windows for monitor: %s",
                        monitor.get_model()
                    )
                windows: list[gtk.ApplicationWindow] = []
                for window_type in windows_types:
                    try:
                        windows.append(window_type(self, monitor, i))
                    except Exception as e:
                        logger.error(
                            "Couldn't add window %s.",
                            window_type.__name__, exc_info=e
                        )
                self.windows[monitor] = windows
                self.corners[monitor] = Corners(self, monitor)


def get_dir_size(path: str) -> int:
    total = 0
    with os.scandir(path) as it:
        for entry in it:
            if entry.is_file():
                total += entry.stat().st_size
            elif entry.is_dir():
                total += get_dir_size(entry.path)
    return total


def clear_cache() -> None:
    dirs = (
        os.path.join(APP_CACHE_DIR, "arts"),
    )
    for dir in dirs:
        if not os.path.isdir(dir):
            continue
        cache_size = get_dir_size(dir) / 1024 / 1024
        if cache_size > 100:
            import shutil
            shutil.rmtree(dir, True)


def init() -> None:
    setup_logger(logging.DEBUG if __debug__ else logging.INFO)
    if is_socket_exists():
        logger.critical(
            "PlasmaYou is already running in this session!"
        )
        exit(1)

    set_fatal_handler(handle_fatal_signal)

    clear_cache()
    makedirs()
    settings = Settings()

    if settings.get("secure_cliphist"):
        cliphist.secure_clear()

    if __debug__:
        logger.debug("Initialized")


def main() -> None:
    if __debug__:
        logger.debug("Starting app")
    start_watchdog(7.5)

    app = PlasmaYou(application_id="io.github.speenotpee.PlasmaYou")
    app.run(None)


def watchdog(timeout: float) -> None:
    event = threading.Event()

    def ping() -> bool:
        event.set()
        return False

    while True:
        event.clear()
        glib.idle_add(ping, priority=glib.PRIORITY_HIGH)
        if not event.wait(timeout):
            logger.setLevel(logging.DEBUG)
            logger.critical(
                "Watchdog error: Loop did not response in time."
            )

            frames = sys._current_frames()
            for thread_id, frame in frames.items():
                logger.debug(
                    "Thread %s:\n%s",
                    thread_id,
                    "".join(traceback.format_stack(frame))
                )

            exit_hung()
            exit(1)
        time.sleep(timeout)


def start_watchdog(timeout: float = 5.0) -> threading.Thread:
    thread = threading.Thread(
        target=watchdog, args=(timeout,)
    )
    thread.daemon = True
    thread.start()
    return thread


def handle_fatal_signal(signum: int, frame: types.FrameType | None) -> None:
    logger.setLevel(logging.DEBUG)

    sigmap = {
        ExitSignals.SIGERROR: "SIGERROR",
        ExitSignals.SIGRELOAD: "SIGRELOAD",
        ExitSignals.SIGHUNG: "SIGHUNG",
    }
    if signum in sigmap:
        signame = sigmap[signum]
    else:
        signame = signal.Signals(signum).name
    logger.critical(
        f"Received fatal signal {signame} ({signum}), cleaning up..."
    )

    if signum == ExitSignals.SIGERROR or signum == ExitSignals.SIGHUNG:
        save_state()
    if signum != ExitSignals.SIGRELOAD and frame is not None:
        stack_str = ''.join(traceback.format_stack(frame))
        logger.debug("Stack at signal:\n%s", stack_str)

    cleanup()

    signal.signal(signum, signal.SIG_DFL)
    signal.raise_signal(signum)

    # To exit if SIG_DFL didn't kill the process
    time.sleep(0.1)
    exit(1)


def cleanup() -> None:
    for executor in (utils.colors.executor, wallpaper_executor):
        try:
            if executor:
                if hasattr(executor, "_processes") and executor._processes:
                    for p in executor._processes.values():
                        p.kill()

                executor.shutdown(wait=False, cancel_futures=True)
        except Exception as e:
            logger.exception("Error while stopping executor", exc_info=e)
    if Settings().get("secure_cliphist"):
        cliphist.secure_clear()
    for service in services:
        try:
            service.on_close()
        except Exception as e:
            logger.exception(
                "Error while stopping service %s",
                type(service).__name__, exc_info=e
            )
    logger.warning("Bye!")


atexit.register(cleanup)


if __name__ == "__main__":
    with loop:
        init()
        main()

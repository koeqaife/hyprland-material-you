from __future__ import annotations

import asyncio
import signal
import os
from repository import gdk, gio, glib, gtk, gdk_pixbuf
from utils.logger import logger
from src.services.dbus import dbus_proxy, cache_proxy_properties
from src.services.dbus import name_owner_changed
from src.services.dbus import call, on_signal, session_bus
import typing as t
from utils.ref import Ref
from utils.service import Signals, Service
from utils_cy.helpers import argb_to_rgba


BUS_WATCHER = "org.kde.StatusNotifierWatcher"
PATH_WATCHER = "/StatusNotifierWatcher"

BUS_ITEM = "org.kde.StatusNotifierItem"
PATH_ITEM = "/StatusNotifierItem"


items = Ref[dict[str, "StatusNotifierItem"]]({}, name="tray_items")


type Status = t.Literal["Passive", "Active", "NeedsAttention"]
type Category = t.Literal[
    "ApplicationStatus", "Communications",
    "SystemServices", "Hardware"
]
type Pixmaps = list[tuple[int, int, bytearray]]


def get_process_title(pid: int) -> str | None:
    try:
        with open(f"/proc/{pid}/comm", "r") as f:
            return f.read().strip()
    except FileNotFoundError:
        return None


def get_pid(bus_name: str) -> int:
    result = dbus_proxy.call_sync(
        "GetConnectionUnixProcessID",
        glib.Variant("(s)", (bus_name,)),
        gio.DBusCallFlags.NONE,
        -1,
        None
    )

    pid: int = result.unpack()[0]
    return pid


class StatusNotifierItem(Signals):
    def __init__(
        self,
        proxy: gio.DBusProxy
    ) -> None:
        super().__init__()
        self._proxy = proxy
        self._conn = proxy.get_connection()
        self._bus_name = self.get_bus_name()
        self._bus_path = proxy.get_object_path()
        self.identifier = self._bus_name + self._bus_path
        self._icon_theme: gtk.IconTheme | None = None
        self._cached_name: str | None = None
        self._pixbufs: dict[tuple[int, int], gdk_pixbuf.Pixbuf] = {}

        self.conns = [
            self._proxy.connect(
                "g-signal", self.on_dbus_signal
            ),
            self._proxy.connect(
                "g-properties-changed", self.properties_changed
            )
        ]

        self._cache_proxy_properties()

    def get_bus_name(self) -> str:
        bus_name = self._proxy.get_name()
        if bus_name is None:
            raise RuntimeError("Proxy bus name is None.")
        else:
            self._bus_name = bus_name
        return bus_name

    def finalize(self) -> None:
        # Removes all links so item will be removed by GC
        # Tested with weakref.finalize
        if self._proxy is None:
            return
        for conn in self.conns:
            self._proxy.disconnect(conn)
        self._proxy = None  # type: ignore

    def properties_changed(
        self,
        proxy: gio.DBusProxy,
        changed_properties_variant: glib.Variant,
        invalid_properties: list[str]
    ) -> None:
        changed_properties = t.cast(
            dict[str, str],
            changed_properties_variant.unpack()
        )
        if (
            "ToolTip" in changed_properties
            or "Title" in changed_properties
        ):
            self._cached_name = None
        if "Icon" in changed_properties:
            self._pixbufs.clear()
        self._cache_proxy_properties()

        self.notify("changed")

    def on_dbus_signal(
        self,
        proxy: gio.DBusProxy,
        bus_name: str,
        signal_name: str,
        signal_args: tuple[str, ...]
    ) -> None:
        if not signal_name.startswith("New"):
            return
        prop = signal_name.lstrip("New")

        if prop == "Icon":
            self._pixbufs.clear()
            self._cache_proxy_properties()
        elif prop == "Title" or prop == "ToolTip":
            self._cached_name = None
            self._cache_proxy_properties()
        else:
            self._cache_proxy_properties()
        self.notify(
            "changed",
            {
                "signal": signal_name,
                "prop": prop.lower()
            }
        )

    def prop(self, property_name: str) -> t.Any:
        if self._proxy is None:
            self.finalize()
            return
        value = self._proxy.get_cached_property(property_name)
        if value is None:
            return None
        return value.unpack()

    @property
    def menu(self) -> str:
        return t.cast(str, self.prop("Menu"))

    @property
    def id(self) -> int:
        return t.cast(int, self.prop("Id"))

    @property
    def window_id(self) -> int:
        return t.cast(int, self.prop("WindowId"))

    @property
    def tooltip(self) -> str:
        return t.cast(str, self.prop("ToolTip"))

    @property
    def title(self) -> str:
        return t.cast(str, self.prop("Title"))

    def get_name(self) -> str | None:
        if self.status is None:
            return None
        name: str | None = self._cached_name or self.title
        try:
            if not name:
                tooltip = self.tooltip
                name = tooltip[2] if tooltip else None
            if not name:
                pid = get_pid(self.get_bus_name())
                name = get_process_title(pid)
        except Exception as e:
            if __debug__:
                logger.debug(
                    "Couldn't get name for '%s': %s",
                    self.identifier, e, exc_info=e
                )
        self._cached_name = name
        return name

    @property
    def status(self) -> Status:
        return t.cast(Status, self.prop("Status"))

    @property
    def category(self) -> Category:
        return t.cast(Category, self.prop("Category"))

    @property
    def icon_theme_path(self) -> str:
        return t.cast(str, self.prop("IconThemePath"))

    @property
    def icon_name(self) -> str:
        return t.cast(str, self.prop("IconName"))

    @property
    def icon_theme(self) -> gtk.IconTheme:
        search_path = self.icon_theme_path
        if not search_path:
            # KDE's own programs only send a name
            return gtk.IconTheme.get_for_display(gdk.Display.get_default())
        if not self._icon_theme:
            self._icon_theme = gtk.IconTheme()
            self._icon_theme.set_search_path(
                [search_path]
            )
        return self._icon_theme

    def get_pixbuf(
        self,
        width: int,
        height: int,
        resize_method: gdk_pixbuf.InterpType = gdk_pixbuf.InterpType.NEAREST,
    ) -> gdk_pixbuf.Pixbuf | None:
        if (pixbuf := self._pixbufs.get((width, height))):
            return pixbuf

        if not self._proxy:
            return None
        variant = self._proxy.get_cached_property("IconPixmap")
        if variant is None or variant.n_children() == 0:
            return None

        nearest = None
        nearest_score = float("inf")

        for i in range(variant.n_children()):
            item = variant.get_child_value(i)
            w = item.get_child_value(0).get_int32()
            h = item.get_child_value(1).get_int32()
            score = (w - width) ** 2 + (h - height) ** 2
            if score < nearest_score:
                nearest = item
                nearest_score = score

        if nearest is None:
            return None

        w = nearest.get_child_value(0).get_int32()
        h = nearest.get_child_value(1).get_int32()
        data_variant = nearest.get_child_value(2)
        try:
            glib_bytes = data_variant.get_data_as_bytes()
            data_bytes = bytearray(glib_bytes.get_data() or b"")
        except MemoryError:
            return None

        data_bytes = argb_to_rgba(data_bytes)

        pixbuf = gdk_pixbuf.Pixbuf.new_from_bytes(
            glib.Bytes.new(data_bytes),
            gdk_pixbuf.Colorspace.RGB,
            True,
            8,
            w,
            h,
            w * 4,
        )

        if not pixbuf:
            return None

        if width != w or height != h:
            pixbuf = pixbuf.scale_simple(width, height, resize_method)

        self._pixbufs[(width, height)] = pixbuf
        return pixbuf

    def quit(self) -> None:
        name_owner = self._proxy.get_name_owner()
        if not name_owner:
            logger.error("Name owner of item %s is None", self.identifier)
            return
        pid = get_pid(name_owner)
        os.kill(pid, signal.SIGTERM)

    def activate(self, x: int, y: int) -> None:
        self.call_method("Activate", glib.Variant("(ii)", (x, y)))

    def secondary_activate(self, x: int, y: int) -> None:
        self.call_method("SecondaryActivate", glib.Variant("(ii)", (x, y)))

    def context_menu(self, x: int, y: int) -> None:
        self.call_method("ContextMenu", glib.Variant("(ii)", (x, y)))

    def call_method(
        self,
        method_name: str,
        params: glib.Variant
    ) -> None:
        self._proxy.call(
            method_name,
            params,
            gio.DBusCallFlags.NONE,
            -1,
            None,
            None,
            None
        )

    def _cache_proxy_properties(
        self
    ) -> None:
        cache_proxy_properties(self._conn, self._proxy)


class TrayHost:
    """KDE keeps the list of the items, we're one of those who show them."""

    def register(self) -> None:
        self.host = f"org.kde.StatusNotifierHost-{os.getpid()}-1"
        gio.bus_own_name_on_connection(
            session_bus, self.host, gio.BusNameOwnerFlags.NONE, None, None
        )
        name_owner_changed.watch("notify", self.on_name_owner_changed)
        on_signal(
            BUS_WATCHER, PATH_WATCHER, BUS_WATCHER,
            "StatusNotifierItemRegistered", self.create_item
        )
        on_signal(
            BUS_WATCHER, PATH_WATCHER, BUS_WATCHER,
            "StatusNotifierItemUnregistered", self.on_unregistered
        )
        gio.bus_watch_name_on_connection(
            session_bus, BUS_WATCHER, gio.BusNameWatcherFlags.NONE,
            lambda *_: asyncio.create_task(self.sync()), None
        )

    async def sync(self) -> None:
        await call(
            BUS_WATCHER, PATH_WATCHER, BUS_WATCHER,
            "RegisterStatusNotifierHost", "(s)", self.host
        )
        for identifier in await call(
            BUS_WATCHER, PATH_WATCHER, "org.freedesktop.DBus.Properties",
            "Get", "(ss)", BUS_WATCHER, "RegisteredStatusNotifierItems"
        ):
            self.create_item(identifier)

    def on_name_owner_changed(
        self,
        name: str,
        old_owner: str,
        new_owner: str
    ) -> None:
        if new_owner:
            return
        # A program can have more than one, they only differ in the path
        for item in list(items.value.values()):
            if item._bus_name in (name, old_owner):
                if __debug__:
                    logger.debug("Tray item '%s' left the bus.", name)
                self.remove_item(item)

    def on_unregistered(self, identifier: str) -> None:
        for item in list(items.value.values()):
            if item.identifier == identifier:
                self.remove_item(item)

    def remove_item(self, item: StatusNotifierItem) -> None:
        try:
            item.finalize()
            items.value.pop(item.identifier, None)
        except Exception as e:
            logger.warning(
                "Can't remove tray item with identifier '%s': %s",
                item.identifier, e
            )

    def create_item(self, identifier: str) -> None:
        bus_name, slash, path = identifier.partition("/")
        bus_path = slash + path or PATH_ITEM
        if bus_name + bus_path in items.value:
            return

        if __debug__:
            logger.debug(
                "Registering tray item: '%s' (%s)",
                bus_path, bus_name
            )
        gio.DBusProxy.new_for_bus(
            gio.BusType.SESSION,
            gio.DBusProxyFlags.NONE,
            None,
            bus_name,
            bus_path,
            BUS_ITEM,
            None,
            lambda *args: self.create_item_finish(
                bus_name + bus_path, *args
            ),
            None,
        )

    def create_item_finish(
        self,
        identifier: str,
        proxy: gio.DBusProxy,
        result: gio.AsyncResult,
        *args: t.Any
    ) -> None:
        proxy = proxy.new_for_bus_finish(result)
        if not proxy:
            return logger.warning(
                "Can't acquire proxy object for tray item with identifier %s",
                identifier
            )

        item = StatusNotifierItem(proxy)
        items.value[item.identifier] = item


class TrayService(Service):
    def start(self) -> None:
        if __debug__:
            logger.debug("Starting system_tray dbus")
        TrayHost().register()

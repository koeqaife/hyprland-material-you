"""Every display KDE can dim: the laptop's own, and monitors over DDC."""
import asyncio
from math import ceil
from repository import gio
from src.services.dbus import call, on_signal, send, session_bus
from utils.logger import logger
from utils.ref import Ref
from utils.service import Service, Signals
import os

BUS = "org.kde.ScreenBrightness"
PATH = "/org/kde/ScreenBrightness"
DISPLAY = "org.kde.ScreenBrightness.Display"
NO_OSD = 1


class BacklightDevice(Signals):
    def __init__(self, device: str, info: dict[str, str | int]) -> None:
        super().__init__()
        self.device = device
        self.label = str(info["Label"])
        self.brightness = int(info["Brightness"])
        self.max_brightness = int(info["MaxBrightness"])
        self.icon = Ref("brightness_7", name=f"{device}.icon")
        self.update_icon()

    def update_icon(self) -> None:
        normalized = self.brightness / self.max_brightness
        level = ceil((normalized ** 0.5) * 7)
        self.icon.value = f"brightness_{max(level, 1)}"

    def set_brightness(self, value: int, view_id: int = -1) -> None:
        value = max(min(value, self.max_brightness), 0)
        if value == self.brightness:
            return
        self.update(value, view_id)
        send(
            BUS, f"{PATH}/{self.device}", DISPLAY,
            "SetBrightness", "(iu)", value, NO_OSD
        )

    def update(self, value: int, view_id: int = -1) -> None:
        self.brightness = value
        self.notify("changed", value)
        self.notify("changed-external", value, view_id)
        self.update_icon()


devices = Ref[list[BacklightDevice]]([], name="backlight_devices")


class BacklightDeviceView(Signals):
    def __init__(self, device: BacklightDevice) -> None:
        super().__init__()
        self._device = device

        self.view_id = int.from_bytes(os.urandom(8), byteorder="big")
        self.device_handlers = (
            device.watch("changed", self._on_changed),
            device.watch("changed-external", self._on_changed_external)
        )
        self._destroyed = False

    def __del__(self) -> None:
        self.destroy()

    def destroy(self) -> None:
        if self._destroyed:
            return
        for handler_id in self.device_handlers:
            self._device.unwatch(handler_id)
        self._destroyed = True

    @property
    def device(self) -> str:
        return self._device.device

    @property
    def label(self) -> str:
        return self._device.label

    @property
    def icon(self) -> Ref[str]:
        return self._device.icon

    @property
    def brightness(self) -> int:
        return self._device.brightness

    @property
    def max_brightness(self) -> int:
        return self._device.max_brightness

    def set_brightness(self, value: int) -> None:
        self._device.set_brightness(value, self.view_id)

    def _on_changed(self, value: int) -> None:
        self.notify("changed", value)

    def _on_changed_external(
        self,
        value: int,
        view_id: int
    ) -> None:
        if view_id != self.view_id:
            self.notify("changed-external", value)


async def scan() -> None:
    properties = "org.freedesktop.DBus.Properties"
    names = await call(
        BUS, PATH, properties, "Get", "(ss)", BUS, "DisplaysDBusNames"
    )
    infos = {
        name: await call(
            BUS, f"{PATH}/{name}", properties, "GetAll", "(s)", DISPLAY
        )
        for name in names
    }
    # The built-in one goes first, the bar and the popup are about that one
    devices.value = [
        BacklightDevice(name, info)
        for name, info in sorted(
            infos.items(), key=lambda item: not item[1]["IsInternal"]
        )
        if info["MaxBrightness"] > 0
    ]


class BacklightService(Service):
    def start(self) -> None:
        def rescan(*args: object) -> None:
            asyncio.create_task(self.scan())

        def changed(
            display: str, value: int, client: str, context: str
        ) -> None:
            if client == session_bus.get_unique_name():
                return
            for device in devices.value:
                if device.device == display and device.brightness != value:
                    device.update(value)

        for signal in ("DisplayAdded", "DisplayRemoved"):
            on_signal(BUS, PATH, BUS, signal, rescan)
        on_signal(BUS, PATH, BUS, "BrightnessChanged", changed)
        gio.bus_watch_name_on_connection(
            session_bus, BUS, gio.BusNameWatcherFlags.NONE, rescan, None
        )

    async def scan(self) -> None:
        try:
            await scan()
        except Exception as e:
            logger.warning("Couldn't get the displays to dim", exc_info=e)

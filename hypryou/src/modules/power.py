from repository import gio, glib, gtk, layer_shell
from utils.logger import logger
from src.services.dbus import name_owner_changed, send, system_bus
from src.services.state import close_window, lock
from src.services.mpris import players
from config import Settings
from src import widget
import weakref
import typing as t

SHUTDOWN = "org.kde.Shutdown"


def leave(method: str) -> None:
    """Lets the apps save their things first."""
    logger.info("Asking KDE for %s", method)
    send(SHUTDOWN, "/Shutdown", SHUTDOWN, method)


class ActionButton(gtk.Button):
    __gtype_name__ = "PowerActionButton"

    def __init__(
        self,
        icon: str,
        label: str,
        on_click: t.Callable[[], None],
        ask: bool = False
    ) -> None:
        self.text = label
        self.callback = on_click
        self.ask = ask
        self.timeout_id: int | None = None
        self.box = gtk.Box(
            css_classes=("power-button-box",)
        )
        super().__init__(
            css_classes=("power-button",),
            child=self.box
        )
        self.icon = widget.Icon(icon)
        self.label = gtk.Label(
            label=label,
            css_classes=("label",)
        )
        self.box.append(self.icon)
        self.box.append(self.label)

        self.handler_id = self.connect("clicked", self.on_click)

    def on_click(self, *args: t.Any) -> None:
        if self.ask and self.timeout_id is None:
            logger.info("%s? Waiting for a second click", self.text)
            self.label.set_label("Sure?")
            self.timeout_id = glib.timeout_add_seconds(3, self.forget)
            return
        if self.ask:
            # KDE waits for them, and shows nothing meanwhile
            self.stop_timeout()
            self.label.set_label("Closing your apps…")
            self.get_parent().set_sensitive(False)
            self.timeout_id = glib.timeout_add(9000, self.make_room)
        self.callback()

    def make_room(self) -> bool:
        """After 10 seconds KDE asks what to do with the apps that are still
        there. That's a notification, and it would open below the menu."""
        self.timeout_id = None
        close_window("power_menu")
        return False

    def forget(self) -> bool:
        self.timeout_id = None
        self.label.set_label(self.text)
        return False

    def stop_timeout(self) -> None:
        if self.timeout_id is not None:
            glib.source_remove(self.timeout_id)
            self.timeout_id = None

    def destroy(self) -> None:
        self.stop_timeout()
        self.disconnect(self.handler_id)
        del self.callback


class PowerMenu(gtk.Box):
    __gtype_name__ = "PowerMenu"

    def __init__(self) -> None:
        super().__init__(
            orientation=gtk.Orientation.VERTICAL
        )
        self.children = (
            ActionButton("lock", "Lock", self.on_lock),
            ActionButton("bedtime", "Sleep", self.on_sleep),
            ActionButton("logout", "Logout", self.on_logout, True),
            ActionButton("restart_alt", "Restart", self.on_restart, True),
            ActionButton("mode_off_on", "Shutdown", self.on_shutdown, True),
        )
        for child in self.children:
            self.append(child)

        self.cancel_button: ActionButton | None = None
        if Settings().get("power_menu_cancel_button"):
            self.cancel_button = ActionButton(
                "close", "Cancel", self.on_cancel
            )
            self.append(self.cancel_button)
        self.watcher_id = name_owner_changed.watch(
            "notify", self.on_name_owner_changed
        )
        if __debug__:
            weakref.finalize(
                self, lambda: logger.debug("PowerMenu finalized")
            )

    def on_name_owner_changed(
        self, name: str, old_owner: str, new_owner: str
    ) -> None:
        # Gone while we're still here: somebody canceled it, or an app did
        if name == SHUTDOWN and not new_owner:
            for button in self.children:
                button.stop_timeout()
                button.forget()
            self.set_sensitive(True)

    def on_lock(self, *args: t.Any) -> None:
        lock()

    def on_sleep(self, *args: t.Any) -> None:
        lock()
        for player in players.value.values():
            player.pause()
        system_bus.call(
            "org.freedesktop.login1", "/org/freedesktop/login1",
            "org.freedesktop.login1.Manager", "Suspend",
            glib.Variant("(b)", (True,)), None,
            gio.DBusCallFlags.NONE, -1, None, None
        )

    def on_logout(self, *args: t.Any) -> None:
        leave("logout")

    def on_restart(self, *args: t.Any) -> None:
        leave("logoutAndReboot")

    def on_shutdown(self, *args: t.Any) -> None:
        leave("logoutAndShutdown")

    def on_cancel(self, *args: t.Any) -> None:
        close_window("power_menu")

    def destroy(self) -> None:
        name_owner_changed.unwatch(self.watcher_id)
        for child in self.children:
            child.destroy()
            self.remove(child)
        if self.cancel_button:
            self.cancel_button.destroy()
            self.remove(self.cancel_button)


class PowerMenuWindow(widget.LayerWindow):
    __gtype_name__ = "PowerMenuWindow"

    def __init__(self, app: gtk.Application) -> None:
        super().__init__(
            app,
            anchors={
                "top": True,
                "right": True
            },
            css_classes=("power-menu",),
            keymode=layer_shell.KeyboardMode.ON_DEMAND,
            layer=layer_shell.Layer.OVERLAY,
            hide_on_esc=True,
            name="power_menu",
            height=1,
            width=1,
            setup_popup=True
        )
        self._child: PowerMenu | None = None

        if __debug__:
            weakref.finalize(
                self, lambda: logger.debug("PowerMenuWindow finalized")
            )

    def on_show(self) -> None:
        self._child = PowerMenu()
        self.set_child(self._child)

    def on_hide(self) -> None:
        if self._child:
            self._child.destroy()
        self.set_child(None)
        self._child = None

    def destroy(self) -> None:
        super().destroy()

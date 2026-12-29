from repository import gio, glib
from utils.logger import logger
import typing as t
from utils.service import Service, Signals


session_bus = gio.bus_get_sync(gio.BusType.SESSION, None)
system_bus = gio.bus_get_sync(gio.BusType.SYSTEM, None)
dbus_proxy = gio.DBusProxy.new_sync(
    session_bus,
    gio.DBusProxyFlags.NONE,
    None,
    "org.freedesktop.DBus",
    "/org/freedesktop/DBus",
    "org.freedesktop.DBus",
    None
)
name_owner_changed = Signals()


async def call(
    name: str, path: str, interface: str, method: str,
    signature: str = "()", *args: t.Any,
    bus: gio.DBusConnection = session_bus, timeout: int = -1
) -> t.Any:
    reply = await bus.call(
        name, path, interface, method, glib.Variant(signature, args),
        None, gio.DBusCallFlags.NONE, timeout
    )
    values = reply.unpack()
    return values[0] if len(values) == 1 else values


def send(
    name: str, path: str, interface: str, method: str,
    signature: str = "()", *args: t.Any
) -> None:
    """call() for when nobody waits for the answer."""
    session_bus.call(
        name, path, interface, method, glib.Variant(signature, args),
        None, gio.DBusCallFlags.NONE, -1, None, None
    )


def emit(
    path: str, interface: str, signal: str, signature: str, *args: t.Any
) -> None:
    session_bus.emit_signal(
        None, path, interface, signal, glib.Variant(signature, args)
    )


def notify_config(file: str, entries: t.Iterable[tuple[str, str]]) -> None:
    """Tells KDE which groups and keys of a config are new. kwriteconfig6 has
    a --notify for that, but on a busy CPU it's gone before that is sent"""
    changes: dict[str, list[bytes]] = {}
    for group, key in entries:
        # KConfig puts this between the names of nested groups
        changes.setdefault(
            group.replace("/", "\x1d"), []
        ).append(key.encode())
    emit(
        f"/{file}", "org.kde.kconfig.notify", "ConfigChanged", "(a{saay})",
        changes
    )


def on_signal(
    name: str, path: str, interface: str, signal: str,
    callback: t.Callable[..., None]
) -> int:
    return session_bus.signal_subscribe(
        name, interface, signal, path, None, gio.DBusSignalFlags.NONE,
        lambda *args: callback(*args[5].unpack())
    )


def export(
    path: str, interface: str, members: str,
    methods: dict[str, t.Callable[..., glib.Variant | None]]
) -> None:
    node = gio.DBusNodeInfo.new_for_xml(
        f'<node><interface name="{interface}">{members}</interface></node>'
    )

    def on_call(
        _conn: gio.DBusConnection, _sender: str, _path: str, _interface: str,
        method: str, params: glib.Variant,
        invocation: gio.DBusMethodInvocation
    ) -> None:
        try:
            invocation.return_value(methods[method](*params.unpack()))
        except Exception as e:
            logger.error("Error in dbus method %s", method, exc_info=e)
            invocation.return_dbus_error(f"{interface}.Error", str(e))

    session_bus.register_object(path, node.interfaces[0], on_call, None, None)


def on_name_owner_changed(
    connection: gio.DBusConnection,
    sender_name: str,
    object_path: str,
    interface_name: str,
    signal_name: str,
    parameters: glib.Variant
) -> None:
    name, old_owner, new_owner = parameters.unpack()
    if __debug__:
        logger.debug(
            "NameOwnerChanged: %s, '%s' -> '%s'",
            name, old_owner, new_owner
        )
    name_owner_changed.notify(
        "notify",
        name, old_owner, new_owner
    )


def subscribe_signals(connection: gio.DBusConnection) -> int:
    return connection.signal_subscribe(
        "org.freedesktop.DBus",
        "org.freedesktop.DBus",
        "NameOwnerChanged",
        None,
        None,
        gio.DBusSignalFlags.NONE,
        on_name_owner_changed
    )


def cache_proxy_properties(
    conn: gio.DBusConnection,
    proxy: gio.DBusProxy,
    callback: t.Callable[[], None] | None = None
) -> None:
    return conn.call(
        proxy.get_name(),
        proxy.get_object_path(),
        "org.freedesktop.DBus.Properties",
        "GetAll",
        glib.Variant("(s)", [proxy.get_interface_name()]),
        glib.VariantType("(a{sv})"),
        gio.DBusCallFlags.NONE,
        -1,
        None,
        lambda _, result: cache_proxy_properties_finish(
            conn, proxy, result, callback
        ),
    )


def cache_proxy_properties_finish(
    conn: gio.DBusConnection,
    proxy: gio.DBusProxy,
    result: gio.AsyncResult,
    callback: t.Callable[..., None] | None = None
) -> None:
    try:
        props_var: glib.Variant = conn.call_finish(result)
        if not props_var:
            raise RuntimeError("Can't get the properties variant")
    except Exception as e:
        if __debug__:
            logger.debug("Can't update properties for player: %s", e)
        return

    def unpack_properties(
        variant: glib.Variant
    ) -> dict[str, glib.Variant]:
        res: dict[str, glib.Variant] = {}
        variant = variant.get_child_value(0)
        if variant.get_type_string().startswith("a{"):
            for i in range(variant.n_children()):
                v = variant.get_child_value(i)
                res[v.get_child_value(0).unpack()] = v.get_child_value(1)
        return res

    props = unpack_properties(props_var)

    for prop_name, prop_value in props.items():
        proxy.set_cached_property(
            prop_name, prop_value.get_variant()
        )

    if callback:
        callback()


class DBusService(Service):
    def start(self) -> None:
        subscribe_signals(session_bus)

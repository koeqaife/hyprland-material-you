"""The keys, through KDE's global shortcuts."""
import asyncio
import json
import re
import typing as t
from os.path import join
from config import APP_CACHE_DIR, Settings
from repository import gdk, gio
from src.services.apps import launch
from src.services.dbus import call, on_signal, session_bus
from src.services.keybinds import key_binds
from src.services.keybinds.common import Category, KDE_COMPONENTS
from src.services.keybinds.common import KeyBindOverride
from src.services.kwin import layout_index
from utils.debounce import sync_debounce
from utils.logger import logger
from utils.ref import Ref, unpack_reactive
from utils.service import Service

ACCEL = ("org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel")
OURS = "plasmayou"
SET_PRESENT, NO_AUTOLOADING = 2, 4
# The keys we gave to KDE's shortcuts, to take them back later
GIVEN_FILE = join(APP_CACHE_DIR, "given_keys.json")
# These don't need the client, everything else can have a ~ or a && in it
OWN_COMMAND = re.compile(r"plasmayouctl ([\w -]+)")
# These do nothing while tiling is off
TILER = "kwin:Krohnkite"

type Action = tuple[str, str]  # component, name
type KeybindOverridesRaw = list[dict[str, list[str] | str]]

keybind_overrides = Ref[dict[str, KeyBindOverride]](
    {}, name="keybind_overrides", delayed_init=True
)

# Qt's numbers
MODIFIERS = {
    "SHIFT": 0x02000000,
    "CTRL": 0x04000000, "CONTROL": 0x04000000,
    "ALT": 0x08000000, "MOD1": 0x08000000,
    "SUPER": 0x10000000, "META": 0x10000000, "WIN": 0x10000000,
    "MOD4": 0x10000000
}
SHIFT = MODIFIERS["SHIFT"]
# On its own it's a key, and KDE runs it when it's let go
LONE_SUPER = 0x01000022
KEYS = {
    "ESCAPE": 0x01000000, "TAB": 0x01000001, "BACKSPACE": 0x01000003,
    # The one on the keypad has a modifier of its own
    "RETURN": 0x01000004, "ENTER": 0x01000004, "KP_ENTER": 0x21000005,
    "INSERT": 0x01000006, "DELETE": 0x01000007, "PAUSE": 0x01000008,
    "PRINT": 0x01000009, "HOME": 0x01000010, "END": 0x01000011,
    "LEFT": 0x01000012, "UP": 0x01000013, "RIGHT": 0x01000014,
    "DOWN": 0x01000015, "PRIOR": 0x01000016, "PAGE_UP": 0x01000016,
    "NEXT": 0x01000017, "PAGE_DOWN": 0x01000017, "CAPS_LOCK": 0x01000024,
    "MENU": 0x01000055,
    **{f"F{n}": 0x0100002f + n for n in range(1, 36)},
    "XF86BACK": 0x01000061, "XF86FORWARD": 0x01000062,
    "XF86RELOAD": 0x010000e6, "XF86AUDIOLOWERVOLUME": 0x01000070,
    "XF86AUDIOMUTE": 0x01000071, "XF86AUDIORAISEVOLUME": 0x01000072,
    "XF86AUDIOPLAY": 0x01000080, "XF86AUDIOSTOP": 0x01000081,
    "XF86AUDIOPREV": 0x01000082, "XF86AUDIONEXT": 0x01000083,
    "XF86AUDIOPAUSE": 0x01000085, "XF86HOMEPAGE": 0x01000090,
    "XF86FAVORITES": 0x01000091, "XF86SEARCH": 0x01000092,
    "XF86MAIL": 0x010000a0, "XF86MONBRIGHTNESSUP": 0x010000b2,
    "XF86MONBRIGHTNESSDOWN": 0x010000b3, "XF86CALCULATOR": 0x010000cb,
    "XF86EXPLORER": 0x010000d5, "XF86TOOLS": 0x010000f1,
    "XF86AUDIOMICMUTE": 0x01000113
}
# What people call them
KEYS |= {
    "ESC": KEYS["ESCAPE"], "DEL": KEYS["DELETE"], "INS": KEYS["INSERT"],
    "PGUP": KEYS["PAGE_UP"], "PGDN": KEYS["PAGE_DOWN"]
}
# These type nothing, so they work without Super, Ctrl or Alt
ALONE = re.compile(r"F\d+|XF86\w+|PRINT|PAUSE|MENU")
# When no layout types a number: the way they are on the keyboard, and the
# keycode of the first one
DIGITS, FIRST_DIGIT = "1234567890", 10
# X's and Qt's are in the same order
DEAD_KEYS, FIRST_DEAD_KEY = range(0xfe50, 0xfe94), 0x01001250


def find_key(keyval: int) -> tuple[int | None, bool]:
    """The keycode, and whether that needs shift or something like it"""
    found, keys = gdk.Display.get_default().map_keyval(keyval)
    if not found:
        return None, False
    # In the layout that's on, or in the first one that has it, like in Qt.
    # And the one that needs no shift
    key = min(keys, key=lambda key: (
        key.group != layout_index.value, key.group, key.level
    ))
    return key.keycode, key.level > 0


def find_digit(digit: str) -> int:
    """The keycode of the one it's printed on. In France that one types a &,
    and in Hungary the 0 is left of the 1"""
    usual = FIRST_DIGIT + DIGITS.index(digit)
    _, found = gdk.Display.get_default().map_keyval(ord(digit))
    keys = [
        (key.level, key.keycode) for key in found or ()
        if key.group == layout_index.value
    ]
    if any(keycode == usual for _, keycode in keys):
        return usual
    # Some layouts have them on letters too, but only with AltGr
    level, keycode = min(keys, default=(0, usual))
    return keycode if level < 2 else usual


def type_key(keycode: int, shift: bool, layout: int) -> int:
    state = gdk.ModifierType.SHIFT_MASK if shift else gdk.ModifierType(0)
    return gdk.Display.get_default().translate_key(keycode, state, layout)[1]


def get_typed(keycode: int, shift: bool) -> int:
    """What KWin takes a key for. That's what it types, or what it types in
    another layout when that isn't in Latin-1, see keysymToQtKey() in Qt."""
    display = gdk.Display.get_default()
    keyboard = display.get_default_seat().get_keyboard()
    current = type_key(keycode, shift, layout_index.value)
    if 0 < current <= 0xff:
        return current
    for layout in range(len(keyboard.get_layout_names() or ())):
        keyval = type_key(keycode, shift, layout)
        if 0 < keyval <= 0xff:
            # Not when a layout before that one has it on another key
            _, keys = display.map_keyval(keyval)
            is_taken = any(
                key.level == 0 and key.group < layout for key in keys or ()
            )
            return current if is_taken else keyval
    return current


def to_name(part: str) -> str:
    """In capitals, but a ß would turn into SS"""
    part = part.strip()
    return part.upper() if len(part.upper()) == len(part) else part


def parse_key(parts: t.Iterable[str]) -> int | None:
    """What Qt calls this combination, with the keyboard layout that's on"""
    names = [to_name(part) for part in parts]
    keys = [name for name in names if name not in MODIFIERS]
    modifiers = 0
    for name in names:
        modifiers |= MODIFIERS.get(name, 0)
    if not keys and modifiers == MODIFIERS["SUPER"]:
        return LONE_SUPER
    if len(keys) != 1:
        return None
    name, = keys
    if not modifiers & ~SHIFT and not ALONE.fullmatch(name):
        return None  # Nobody could type that anymore
    if name in KEYS:
        return modifiers | KEYS[name]

    shift = bool(modifiers & SHIFT)
    keycode: int | None
    if len(name) == 1 and name in DIGITS:
        keycode = find_digit(name)
        keyval = get_typed(keycode, shift)
    else:
        keyval = gdk.keyval_from_name(name.lower())
        if keyval == gdk.KEY_VoidSymbol and len(name) == 1:
            # A small İ is two characters, the i and its dot
            keyval = gdk.unicode_to_keyval(ord(name.lower()[0]))
        if keyval == gdk.KEY_VoidSymbol:
            return None
        keycode, shifted = find_key(keyval)
        if keycode and (shift or not shifted):
            # With Hebrew on, the Q types a /
            keyval = get_typed(keycode, shift)
    char = gdk.keyval_to_unicode(gdk.keyval_to_upper(keyval))
    if chr(char).isdecimal():
        char = ord(str(int(chr(char))))  # A Persian 2 is a 2 for Qt
    elif char > 0xff:
        char = ord(chr(char).upper()[0])  # The Armenian և turns into ԵՒ
    # With shift KWin only sees what comes out, a 1 is just a !. But letters
    # keep it
    layout = layout_index.value
    if (
        shift and keycode and not chr(char).isalpha()
        and type_key(keycode, False, layout) != type_key(keycode, True, layout)
    ):
        modifiers &= ~SHIFT
    if keyval in DEAD_KEYS:
        char = FIRST_DEAD_KEY + DEAD_KEYS.index(keyval)
    return modifiers | char if char else None


class Shortcut(t.NamedTuple):
    parts: tuple[str, ...]
    action: str
    name: str
    description: str
    category: Category | None

    def expand(self) -> list["Shortcut"]:
        """With the numbers filled in, the 0 is for workspace 10"""
        if "%N%" not in map(to_name, self.parts):
            return [self]

        def fill(text: str, n: int) -> str:
            # The settings show it in small letters
            return text.replace("%N%", str(n)).replace("%n%", str(n))

        return [
            self._replace(
                parts=tuple(fill(part, n % 10) for part in self.parts),
                action=fill(self.action, n),
                # The user's own have no number in there
                name=fill(self.name, n) if "%N%" in self.name
                else f"{self.name}_{n}",
                description=fill(self.description, n)
            )
            for n in range(1, 11)
        ]


def get_binds(
    custom: list[dict[str, str]],
    overrides: dict[str, KeyBindOverride],
    disabled: list[str]
) -> list[Shortcut]:
    """In the order they get their keys, because one only works once"""
    binds = []
    # The user's own come first
    for number, own in enumerate(custom):
        parts = tuple(filter(None, own.get("bind", "").split(" + ")))
        command = own.get("command", "").strip()
        if parts and command:
            binds.append(Shortcut(
                parts, command, f"custom_{number}",
                own.get("name") or command, Category.CUSTOM
            ))
    # Then the changed ones, and then the numbers: on many keyboards / is
    # shift and a number
    changed = {id for id, override in overrides.items() if override.bind}
    for bind in sorted(key_binds, key=lambda bind: (
        bind.id not in changed, "%N%" not in bind.bind
    )):
        if bind.id in disabled:
            continue
        override = overrides.get(bind.id)
        binds.append(Shortcut(
            tuple((override and override.bind) or bind.bind),
            (override and override.action) or bind.action,
            bind.id,
            bind.description or bind.action,
            bind.category
        ))
    if not Settings().get("windows.tiling"):
        binds = [bind for bind in binds if not bind.action.startswith(TILER)]
    return binds


def get_saved_binds() -> list[Shortcut]:
    settings = Settings()
    return get_binds(
        unpack_reactive(settings.get("custom_keybinds")),
        keybind_overrides.value,
        unpack_reactive(settings.get("disabled_keybinds"))
    )


def resolve(
    binds: t.Iterable[Shortcut]
) -> t.Iterator[tuple[Shortcut, Shortcut, int | None, Shortcut]]:
    """The bind, the bind with its number, the key, and which one has that.
    With two layouts it can also be another number of the same bind"""
    owners: dict[int, Shortcut] = {}
    for bind in binds:
        for shortcut in bind.expand():
            key = parse_key(shortcut.parts)
            owner = (
                shortcut if key is None else owners.setdefault(key, shortcut)
            )
            yield bind, shortcut, key, owner


type Wanted = dict[Action, tuple[str, list[int]]]

commands: dict[str, str] = {}
applied: Wanted = {}


def get_wanted() -> Wanted:
    """KDE's action: its description and the keys"""
    wanted: Wanted = {}
    commands.clear()
    for _, shortcut, key, owner in resolve(get_saved_binds()):
        if key is None:
            logger.warning("Can't be used: %s", " + ".join(shortcut.parts))
            continue
        if owner is not shortcut:
            logger.warning("Used twice: %s", " + ".join(shortcut.parts))
            continue
        component, colon, name = shortcut.action.partition(":")
        if colon and component in KDE_COMPONENTS:
            action = (component, name)
        else:
            action = (OURS, shortcut.name)
            commands[shortcut.name] = shortcut.action
        wanted.setdefault(action, (shortcut.description, []))[1].append(key)
    return wanted


def to_sequences(keys: t.Iterable[int]) -> list[tuple[list[int]]]:
    return [([key, 0, 0, 0],) for key in keys]


async def set_keys(id: list[str], keys: t.Iterable[int]) -> None:
    await call(
        *ACCEL, "setShortcutKeys", "(asa(ai)u)",
        id, to_sequences(keys), NO_AUTOLOADING | (
            SET_PRESENT if id[0] == OURS else 0
        )
    )
    # setForeignShortcutKeys is what tells a running program about it
    if id[0] != OURS:
        await call(
            *ACCEL, "setForeignShortcutKeys", "(asa(ai))",
            id, to_sequences(keys)
        )


async def get_keys(id: list[str]) -> set[int]:
    return {
        keys[0] for (keys,) in await call(*ACCEL, "shortcutKeys", "(as)", id)
        if keys[0]
    }


def load_given() -> dict[Action, list[int]]:
    try:
        with open(GIVEN_FILE) as f:
            return {(c, name): keys for c, name, keys in json.load(f)}
    except (OSError, ValueError):
        return {}


def save_given(wanted: Wanted) -> None:
    with open(GIVEN_FILE, "w") as f:
        json.dump([[*action, keys] for action, (_, keys) in wanted.items()], f)


apply_lock = asyncio.Lock()


async def apply() -> None:
    global applied
    async with apply_lock:
        applied = wanted = get_wanted()
        given = load_given()
        for action in given.keys() - wanted.keys():
            component, name = action
            if component == OURS:
                await call(*ACCEL, "unregister", "(ss)", component, name)
            else:
                id = [component, name, "", ""]
                await set_keys(id, await get_keys(id) - set(given[action]))

        for action, (description, keys) in wanted.items():
            component, name = action
            for key in keys:
                await free_key(key, action)
            if component == OURS:
                id = [component, name, "PlasmaYou", description]
                await call(*ACCEL, "doRegister", "(as)", id)
                await set_keys(id, keys)
                continue
            # Without its name in the user's language, or this would replace it
            id = [component, name, "", ""]
            await call(*ACCEL, "doRegister", "(as)", id)
            # Keys it has from KDE or from System Settings stay
            current = await get_keys(id)
            keep = current - set(given.get(action, ()))
            if current != keep | set(keys):
                await set_keys(id, keep | set(keys))
        save_given(wanted)


async def free_key(key: int, owner: Action) -> None:
    """Takes it from everyone else, like System Settings does"""
    for info in await call(
        *ACCEL, "globalShortcutsByKey", "((ai)(i))", ([key, 0, 0, 0],), (0,)
    ):
        name, friendly, component, component_friendly = info[:4]
        if (component, name) != owner:
            id = [component, name, component_friendly, friendly]
            await set_keys(id, await get_keys(id) - {key})


def on_pressed(component: str, name: str, timestamp: int) -> None:
    from src.services.cli import run_command
    command = commands.get(name)
    if component != OURS or command is None:
        return
    if own := OWN_COMMAND.fullmatch(command):
        asyncio.create_task(run_command(own[1]))
    else:
        launch(command)


@sync_debounce(100)
def update(*args: t.Any) -> None:
    asyncio.create_task(apply())


@sync_debounce(100)
def on_layout_changed(*args: t.Any) -> None:
    # Most layouts have all of these on the same keys
    if get_wanted() != applied:
        update()


def on_overrides(raw: KeybindOverridesRaw) -> None:
    raw = unpack_reactive(raw)
    keybind_overrides.value = {
        override["id"]: KeyBindOverride(
            override["id"],
            tuple(override.get("bind") or ()) or None,
            override.get("action") or None
        )
        for override in raw
    }


class ShortcutsService(Service):
    def app_init(self) -> None:
        settings = Settings()
        settings.watch("keybinds_overrides", on_overrides, False)
        on_overrides(settings.get("keybinds_overrides"))
        keybind_overrides.ready()

    def start(self) -> None:
        settings = Settings()
        for key in (
            "keybinds_overrides", "disabled_keybinds", "custom_keybinds",
            "windows.tiling"
        ):
            settings.watch(key, update, False)
        layout_index.watch(on_layout_changed)
        keyboard = gdk.Display.get_default().get_default_seat().get_keyboard()
        keyboard.connect("notify::layout-names", on_layout_changed)
        on_signal(
            ACCEL[0], f"/component/{OURS}", "org.kde.kglobalaccel.Component",
            "globalShortcutPressed", on_pressed
        )
        gio.bus_watch_name_on_connection(
            session_bus, ACCEL[0], gio.BusNameWatcherFlags.NONE, update, None
        )

import os
import asyncio
import socket
from config import socket_path
from utils.colors import generate_by_settings
from utils.logger import logger
from utils.styles import reload_css
from utils.handler import exit_reload
from utils.service import AsyncService
from src.services.mpris import current_player
from src.services.apps import launch
from src.services.dbus import notify_config
from src.services.wallpaper import IMAGE_EXTENSIONS, set_random_wallpaper
from src.services.wallpaper import is_engine, is_image
from src.services import kwin, state
from config import Settings, keep_copy, settings_path
import traceback
import typing as t

# With False when it didn't work
type Response = str | tuple[str, bool]

SCREENSHOTS = {
    "region": "--region",
    "active": "--current",
    "window": "--activewindow",
    "all": "--fullscreen"
}
# The popups in src/modules
WINDOWS = (
    "apps_menu", "audio", "brightness", "calendar", "clients", "cliphist",
    "emojis", "info", "keybindings", "mics", "players", "power_menu",
    "sidebar", "tray"
)
WORKSPACES = tuple(map(str, range(1, 11)))
ANIMATIONS = "--file kdeglobals --group {} --key AnimationDurationFactor"

HELP = {
    "ping": "Respond with Pong",
    "reload": "Reload UI",
    "exit": "Exit UI",
    "sync_settings": "Apply settings.json changes",
    "toggle_window": f"Toggle popup: {", ".join(WINDOWS)}",
    "open_window": "Open popup, same names",
    "close_window": "Close popup, same names",
    "reload_css": "Reload CSS styles",
    "reload_colors": "Reload colors",
    "player": "Mini playerctl: play-pause, pause, next, prev, play",
    "apps": "Launch apps: files, editor, terminal, browser",
    "lock": "Lock session",
    "screenshot": "Take screenshot: region, active, window, all",
    "help": "Show this help",
    "settings": "Open settings, on a page: {}",
    "wallpaper": "Change default wallpaper: path to an image, or 'random'",
    "toggle_animations": "Toggle all animations",
    "move_window": "Moves window to workspace and follows it: number",
    "move_window_silent": "Moves window to workspace: number",
    "change_workspace": "Changes workspace: number, +1, -1, empty"
}


def get_page_names() -> list[str]:
    from src.modules.settings.window import get_pages
    return list(get_pages())


def on_window(action: t.Callable[[str], None], name: str) -> Response:
    if name not in WINDOWS:
        windows = ", ".join(WINDOWS)
        return f"Couldn't find popup {name!r}.\nAll popups: {windows}", False
    action(name)
    return "ok"


class CliRequest:
    def __init__(self) -> None:
        pass

    def do_ping(self, args: str) -> str:
        return "pong"

    def do_reload(self, args: str) -> tuple[str, bool]:
        if os.getenv("PLASMAYOU_WATCHDOG"):
            return "ok", True
        else:
            return "Not running in watchdog, skipped...", False

    def post_reload(self, args: str) -> None:
        exit_reload()

    def do_exit(self, args: str) -> str:
        return "ok"

    def post_exit(self, args: str) -> None:
        exit(0)

    def do_sync_settings(self, args: str) -> Response:
        try:
            Settings().sync()
        except ValueError as e:
            # The next change saves over it
            copy = keep_copy(settings_path)
            return (
                f"Nothing changed, settings.json is broken: {e}\n"
                f"There's a copy in {copy}", False
            )
        return "ok"

    def do_settings(self, page: str) -> Response:
        if page and page not in (names := get_page_names()):
            return (
                f"Couldn't find page {page!r}.\nAll pages: {", ".join(names)}",
                False
            )
        state.open_settings(page or "default")
        return "ok"

    def do_toggle_window(self, window_name: str) -> Response:
        return on_window(state.toggle_window, window_name)

    def do_toggle_animations(self, *args: str) -> str:
        asyncio.create_task(toggle_animations())
        return "ok"

    def do_reload_colors(self, *args: str) -> str:
        generate_by_settings(force=True)
        return "ok"

    def do_close_window(self, window_name: str) -> Response:
        return on_window(state.close_window, window_name)

    def do_open_window(self, window_name: str) -> Response:
        return on_window(state.open_window, window_name)

    def do_reload_css(self, args: str) -> str:
        reload_css()
        return "ok"

    def do_player(self, action: str) -> Response:
        if not current_player.value:
            return "no players", False
        current = current_player.value[1]
        actions = {
            "play-pause": current.play_pause,
            "play": current.play,
            "pause": current.pause,
            "next": current.next,
            "prev": current.previous,
            "previous": current.previous
        }
        if action not in actions:
            _actions = ", ".join(actions)
            return (
                f"Couldn't find action {action!r}.\nAll actions: {_actions}",
                False
            )
        actions[action]()
        return "ok"

    def do_apps(self, app: str) -> Response:
        settings = Settings()
        apps = {
            "files": settings.get("apps.files"),
            "editor": settings.get("apps.editor"),
            "terminal": settings.get("apps.terminal"),
            "browser": settings.get("apps.browser"),
        }
        exec = apps.get(app)
        if exec is not None:
            launch(exec)
        else:
            _apps = ", ".join(apps.keys())
            return f"Couldn't find app {app!r}.\nAll apps: {_apps}", False
        return "ok"

    def do_lock(self, args: str) -> str:
        state.lock()
        return "ok"

    def do_screenshot(self, mode: str) -> Response:
        mode = mode or "region"
        if mode not in SCREENSHOTS:
            modes = ", ".join(SCREENSHOTS)
            return f"Couldn't find mode {mode!r}.\nAll modes: {modes}", False
        launch(f"spectacle {SCREENSHOTS[mode]}")
        return "ok"

    def do_wallpaper(self, wallpaper: str) -> Response:
        if not wallpaper:
            return "Usage: wallpaper <path>/random", False
        elif wallpaper == "random":
            set_random_wallpaper()
        elif not os.path.isfile(wallpaper):
            return "Is not a file!", False
        elif not is_image(wallpaper) and not is_engine(wallpaper):
            types = ", ".join(sorted(IMAGE_EXTENSIONS))
            return f"It has to be one of these: {types}", False
        else:
            Settings().set("appearance.wallpaper", wallpaper)
        return "ok"

    def do_help(self, args: str) -> str:
        max_cmd_len = max((len(cmd) for cmd in HELP), default=0)
        output = ""
        for cmd, help in HELP.items():
            if cmd == "settings":
                help = help.format(", ".join(get_page_names()))
            padding = " " * (max_cmd_len - len(cmd))
            output += f"{cmd}{padding} -> {help}\n"
        return output

    def do_change_workspace(self, workspace: str) -> Response:
        if workspace in WORKSPACES:
            kwin.switch_workspace(int(workspace))
        elif workspace in ("+1", "-1", "empty"):
            kwin.switch_workspace(workspace)
        else:
            return "Wrong workspace ID", False
        return "ok"

    def do_move_window(
        self, workspace_id: str, follow: bool = True
    ) -> Response:
        if workspace_id not in WORKSPACES:
            return "Wrong workspace ID", False
        kwin.move_window(int(workspace_id), follow)
        return "ok"

    def do_move_window_silent(self, workspace_id: str) -> Response:
        return self.do_move_window(workspace_id, False)


async def handle_client(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter
) -> None:
    try:
        data = await reader.read(1024)
        message = data.decode()
        if __debug__:
            logger.debug("Received message from socket: '%s'", message)

        _response, post = await handle_request(message)
        if isinstance(_response, tuple):
            response, success = _response
        else:
            response, success = _response, True
        # plasmayouctl exits with the first byte
        writer.write(bytes([not success]) + response.encode())
        await writer.drain()
        writer.close()
        await writer.wait_closed()
        if post is not None and success:
            post()
    except (
        ConnectionResetError,
        ConnectionRefusedError,
        ConnectionError,
        ConnectionAbortedError
    ) as e:
        logger.debug("Cli command connection was closed with error: %s", e)
        if writer:
            try:
                writer.close()
                await writer.wait_closed()
            except BrokenPipeError:
                if __debug__:
                    logger.debug(
                        "BrokenPipe error while closing after exception"
                    )


toggle_lock = asyncio.Lock()


async def toggle_animations() -> None:
    speed = ANIMATIONS.format("KDE")
    # The speed from System Settings, for when they're back on
    saved = ANIMATIONS.format("PlasmaYou")
    # One after the other, or the second one saves the 0 of the first one
    async with toggle_lock:
        process = await asyncio.create_subprocess_shell(
            f"now=$(kreadconfig6 {speed} --default 1);"
            f"if [ \"$now\" = 0 ]; then"
            f" kwriteconfig6 {speed} $(kreadconfig6 {saved} --default 1);"
            f"else kwriteconfig6 {saved} $now; kwriteconfig6 {speed} 0; fi"
        )
        await process.wait()
        notify_config("kdeglobals", [("KDE", "AnimationDurationFactor")])


async def run_command(command: str) -> None:
    """For our own shortcuts, those don't need a socket."""
    response, post = await handle_request(command)
    if post is not None and not isinstance(response, tuple):
        post()
    elif post is not None and response[1]:
        post()


async def handle_request(
    data: str
) -> tuple[Response, t.Callable[[], object] | None]:
    parts = data.strip().split(" ", 1)
    command = parts[0]
    args = parts[1] if len(parts) > 1 else ""
    attr = "do_" + command
    post_attr = "post_" + command
    request = CliRequest()
    try:
        if hasattr(request, attr):
            method = getattr(request, attr)
            post_method = getattr(request, post_attr, None)
            if callable(method):
                return (
                    t.cast(Response, method(args)),
                    lambda: post_method(args)
                    if post_method and callable(post_method)
                    else None
                )
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(
            "Error while calling %s", attr,
            exc_info=e
        )
        return (tb, False), None
    return ("unknown request", False), None


def is_socket_exists() -> bool:
    if not os.path.exists(socket_path):
        return False

    try:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(1)
        sock.connect(socket_path)
        sock.close()
        return True
    except (socket.error, OSError):
        return False


def create_socket_directory() -> None:
    socket_dir = os.path.dirname(socket_path)
    if not os.path.exists(socket_dir):
        os.makedirs(socket_dir)
        if __debug__:
            logger.debug(f"Created directory for socket at {socket_dir}")


class CliService(AsyncService):
    def __init__(self) -> None:
        self.server: asyncio.Server | None = None

    async def app_init(self) -> None:
        if not __debug__:
            # Skip checks in production mode
            return
        for attr in dir(CliRequest):
            if attr.startswith("do_"):
                cmd = attr.removeprefix("do_")
                if cmd not in HELP.keys():
                    logger.warning(f"Command {attr} doesn't have description!")

        for cmd in HELP.keys():
            if not hasattr(CliRequest, "do_" + cmd):
                logger.warning(f"Command {cmd} is not implemented!")

    async def start(self) -> None:
        if os.path.exists(socket_path):
            os.remove(socket_path)

        create_socket_directory()
        self.server = await asyncio.start_unix_server(
            handle_client, path=socket_path
        )
        if __debug__:
            logger.debug("Listening socket on %s", socket_path)

        try:
            async with self.server:
                await self.server.serve_forever()
        finally:
            os.remove(socket_path)

    def on_close(self) -> None:
        if self.server:
            try:
                self.server.close()
            except Exception as e:
                logger.critical("Couldn't close unix-socket.", exc_info=e)

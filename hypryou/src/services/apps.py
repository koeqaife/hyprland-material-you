from __future__ import annotations

from repository import gio
from utils_cy.levenshtein import compute_score
from utils.service import Service
from utils.logger import logger
from utils.ref import Ref
from config import APP_CACHE_DIR, CACHE_DIR, Settings
from os.path import join as pjoin
import os.path as path
import json
import shlex

apps = Ref[list["Application"]]([], name="applications", delayed_init=True)
frequents = Ref[dict[str, int]]({}, name="app_frequents", delayed_init=True)

APP_FREQUENCY = pjoin(APP_CACHE_DIR, "apps-frequency.json")
LEGACY_APP_FREQUENCY = pjoin(CACHE_DIR, "ags", "apps", "apps_frequency.json")


def launch(command: str) -> None:
    """In a unit of its own, or it would go down together with the shell."""
    if __debug__:
        logger.debug("Running %s", command)
    gio.Subprocess.new(
        [
            "systemd-run", "--user", "--quiet", "--collect",
            "--slice=app.slice", "--property=ExitType=cgroup",
            # Like systemd does it for the apps KDE starts. They end with the
            # session, and in time for the next one
            "--property=PartOf=graphical-session.target",
            "--property=TimeoutStopSec=10",
            # sh has to see the $ itself
            "--expand-environment=no",
            "sh", "-c", command
        ],
        gio.SubprocessFlags.NONE
    )


def open_uri(uri: str) -> None:
    launch(f"xdg-open {shlex.quote(uri)}")


def launch_detached(exec: str) -> None:
    parts = exec.split(" -- ", maxsplit=1)
    exec = parts[0]

    placeholders = (
        "%u", "%U", "%f", "%F", "%i", "%c", "%k", "%%", "@@u", "@@"
    )
    for placeholder in placeholders:
        exec = exec.replace(placeholder, "")
    launch(exec)


class Application:
    def __init__(
        self,
        app: gio.DesktopAppInfo
    ) -> None:
        self.app_info = app

        self.icon = app.get_icon()
        self.exec = app.get_string("Exec")
        self.is_terminal = app.get_boolean("Terminal")
        self.description = app.get_description()
        self.name = app.get_name()
        self.entry = app.get_id()
        self.keywords = app.get_keywords()
        self.frequency = 0

        self._match: dict[str | None, float] = {
            self.entry: 1,
            self.name: 1
        }

    def launch(self) -> None:
        if self.entry is not None:
            increase_frequency(self.entry)
        if self.exec is not None:
            if self.is_terminal:
                launch_detached(
                    f"{Settings().get("apps.terminal")} -e {self.exec}"
                )
            else:
                launch_detached(self.exec)

    def match(self, pattern: str) -> int:
        scores: list[float] = []

        normalized_pattern = pattern.strip().lower()

        for property, multiplier in self._match.items():
            if property is None:
                continue

            normalized_property = property.lower()

            score = compute_score(normalized_property, normalized_pattern)
            score *= multiplier

            scores.append(score)

        if self.keywords:
            for keyword in self.keywords:
                if keyword is None:
                    continue

                normalized_keyword = keyword.lower()
                scores.append(
                    compute_score(
                        normalized_keyword, normalized_pattern
                    ) - 1.5
                )

        return max(scores) if scores else 0.0


def increase_frequency(entry: str) -> None:
    if entry in frequents.value.keys():
        frequents.value[entry] += 1
    else:
        frequents.value[entry] = 1

    with open(APP_FREQUENCY, "w") as f:
        json.dump(frequents.value, f)


def get_apps_frequency() -> dict[str, int]:
    frequencies: dict[str, int] = {}
    for file_path in (APP_FREQUENCY, LEGACY_APP_FREQUENCY):
        if not path.exists(file_path):
            continue
        try:
            with open(file_path, "r") as f:
                parsed: dict[str, int] = json.load(f)
        except json.JSONDecodeError as e:
            logger.error("Couldn't read JSON file", exc_info=e)
            continue

        for key, frequency in parsed.items():
            if key in frequencies:
                frequencies[key] += frequency
            else:
                frequencies[key] = frequency

    return frequencies


def get_apps_list() -> list[Application]:
    apps = gio.AppInfo.get_all()
    new_list: list[Application] = []

    for app in apps:
        if not isinstance(app, gio.DesktopAppInfo):
            continue

        if app.get_nodisplay() or app.get_is_hidden() or not app.should_show():
            continue

        _app = Application(app)
        if _app.entry is not None:
            _app.frequency = frequents.value.get(_app.entry, 0)
        new_list.append(_app)

    return new_list


def reload() -> None:
    apps.value = get_apps_list()


class AppsService(Service):
    def app_init(self) -> None:
        frequents.value = get_apps_frequency()
        frequents.ready()

        reload()
        apps.ready()

    def start(self) -> None:
        ...

    def on_close(self) -> None:
        ...

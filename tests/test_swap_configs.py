"""swap-configs moves the user's own KDE configs around, so it gets killed at
every single step here and has to come out of it without losing any."""
import itertools
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "session" / "swap-configs"
FILES = (
    "kwinrc", "kwinrulesrc", "kglobalshortcutsrc", "kdeglobals",
    "kscreenlockerrc", "powerdevilrc", "kcminputrc", "kxkbrc",
    *(
        f"gtk-{version}/{name}" for version in ("3.0", "4.0") for name in (
            "gtk.css", "settings.ini", "colors.css", "window_decorations.css"
        )
    ),
    "breezerc", "xsettingsd/xsettingsd.conf",
    "state/kglobalshortcutsstaterc", "kconf_updaterc"
)
MISSING = {"kwinrulesrc", "gtk-3.0/settings.ini"}
SYNCED = {"kcminputrc", "kxkbrc"}
# Counts the moves, and kills the script before or after the one it's told to
FAKE_MV = """#!/bin/sh
n=$(($(cat "$COUNT") + 1)); echo $n > "$COUNT"
[ "$n$WHEN" = "${KILL_AT}before" ] && kill -9 $PPID && exit
/usr/bin/mv "$@"
[ "$n$WHEN" = "${KILL_AT}after" ] && kill -9 $PPID
exit 0
"""


class Home:
    def __init__(self, folder: str) -> None:
        self.root = Path(folder)
        self.config = self.root / ".config"
        (self.root / "bin").mkdir()
        for name, text in (
            ("mv", FAKE_MV),
            ("gsettings", "#!/bin/sh\n[ $1 = set ] || echo \"'theme'\"\n")
        ):
            tool = self.root / "bin" / name
            tool.write_text(text)
            tool.chmod(0o755)
        for name in FILES:
            if name not in MISSING:
                self.path(name).parent.mkdir(parents=True, exist_ok=True)
                self.path(name).write_text(f"normal {name}")
        # Dotfile managers link things, and the target can be relative
        (self.config / "dotfile").write_text("normal gtk-4.0/gtk.css")
        self.path("gtk-4.0/gtk.css").unlink()
        self.path("gtk-4.0/gtk.css").symlink_to("../dotfile")

    def path(self, name: str) -> Path:
        if name.startswith("state/"):
            return self.root / ".local/state" / name.removeprefix("state/")
        return self.config / name

    def run(self, way: str, kill_at: int = 0, when: str = "") -> bool:
        """False when it got killed"""
        (self.root / "count").write_text("0")
        result = subprocess.run(["sh", SCRIPT, way], env={
            "HOME": str(self.root), "COUNT": str(self.root / "count"),
            "PATH": f"{self.root}/bin:{os.environ["PATH"]}",
            "KILL_AT": str(kill_at), "WHEN": when
        })
        assert result.returncode in (0, -9), result
        return result.returncode == 0

    def check_normal(self) -> None:
        for name in FILES:
            if name in MISSING:
                assert not self.path(name).exists(), name
            else:
                assert self.path(name).read_text() == f"normal {name}", name
        assert self.path("gtk-4.0/gtk.css").is_symlink()
        assert not (self.config / "plasmayou/normal").exists()

    def check_ours(self) -> None:
        for name in FILES:
            want = "normal" if name in SYNCED else "ours"
            assert self.path(name).read_text() == f"{want} {name}", name


def try_it(kill_at: int, when: str, way: str, recovery: str) -> bool:
    with tempfile.TemporaryDirectory() as folder:
        home = Home(folder)
        home.run("out")
        home.check_normal()

        home.run("in")
        assert home.path("kdeglobals").read_text() == "normal kdeglobals"
        assert home.path("kwinrc").read_text() == ""
        for name in FILES:
            home.path(name).write_text(f"ours {name}")
        if way == "in":
            home.run("out")
            home.check_normal()

        finished = home.run(way, kill_at, when)
        home.run(recovery)
        if recovery == "out":
            home.check_normal()
            home.run("in")
            home.check_ours()
        elif way == "in":
            home.check_ours()
        home.run("out")
        home.check_normal()
        return finished


def kill_everywhere(when: str, way: str, recovery: str) -> None:
    kill_at = 1
    while not try_it(kill_at, when, way, recovery):
        kill_at += 1
    assert kill_at > len(FILES)
    print(f"{way}, killed {when} each of {kill_at - 1} moves, "
          f"then {recovery}: fine")


def test_survives_everything() -> None:
    ways = "in", "out"
    with ThreadPoolExecutor() as pool:
        list(pool.map(
            kill_everywhere,
            *zip(*itertools.product(("before", "after"), ways, ways))
        ))


if __name__ == "__main__":
    test_survives_everything()

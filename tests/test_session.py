"""Runs plasmayou-session with stand-ins for Plasma. It has to pass a stop on,
and the configs may only be swapped while nobody could save something."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "session" / "plasmayou-session"
TOOLS = {
    # Tells whether it still has the terminal and ctrl+c, and KWin takes a bit
    # longer than it
    "startplasma": """#!PYTHON
import os, signal, sys, time

def end(*_):
    with open("ROOT/kwin", "w") as f:
        f.write(str(time.time() + 1))
    sys.exit(3)

signal.signal(signal.SIGTERM, end)
ctrl_c = signal.getsignal(signal.SIGINT) != signal.SIG_IGN
with open("ROOT/log", "a") as f:
    print("plasma", sys.stdin.readline().strip(), ctrl_c, file=f)
if os.environ["LOGOUT"]:
    end()
signal.pause()
""",
    "pgrep": """#!PYTHON
import os, sys, time
there = os.path.exists("ROOT/kwin")
sys.exit(not (there and time.time() < float(open("ROOT/kwin").read())))
""",
    "swap": """#!/bin/sh
pgrep && kwin=there || kwin=gone
echo "$1, kwin $kwin" >> ROOT/log
""",
    "env.sh": "echo waited >> ROOT/log\n",
    "systemctl": """#!/bin/sh
[ -z "$SLOW_APP" ] || echo "12 app-slow.service stop running"
"""
}


def run(logout: bool, slow_app: bool = False) -> None:
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for name, text in TOOLS.items():
            text = text.replace("ROOT", folder)
            (root / name).write_text(text.replace("PYTHON", sys.executable))
            (root / name).chmod(0o755)
        script = SCRIPT.read_text()
        for old, new in (
            ("/usr/lib/plasma-dbus-run-session-if-needed ", ""),
            ("/usr/bin/startplasma-wayland", f"{root}/startplasma"),
            ("/usr/lib/plasmayou/swap-configs", f"{root}/swap"),
            ("/etc/xdg/plasma-workspace/env/plasmayou.sh", f"{root}/env.sh")
        ):
            assert old in script, old
            script = script.replace(old, new)

        session = subprocess.Popen(
            ["sh", "-c", script], stdin=subprocess.PIPE, text=True,
            env=os.environ | {
                "PATH": f"{root}:{os.environ["PATH"]}",
                "LOGOUT": "yes" if logout else "",
                "SLOW_APP": "yes" if slow_app else ""
            }
        )
        assert session.stdin
        session.stdin.write("hi\n")
        session.stdin.flush()
        log = root / "log"
        if not logout:
            while not log.exists() or "plasma" not in log.read_text():
                time.sleep(0.1)
            session.terminate()
        assert session.wait(10) == 3
        # With a slow app env.sh does the last step at the next login
        assert log.read_text().splitlines() == [
            "waited", "in, kwin gone", "plasma hi True", "out, kwin gone"
        ][:3 if slow_app else 4], log.read_text()


run(logout=True)
run(logout=False)
run(logout=True, slow_app=True)
print("plasmayou-session: the configs go back when kwin and the apps are gone")

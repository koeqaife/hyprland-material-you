"""Runs env.sh with stand-ins for logind and systemd. It has to wait until the
last session is gone, but must not touch the apps of another desktop."""
import os
import subprocess
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "session" / "env.sh"
TOOLS = {
    # Every session is a file, and like the real one it only tells what it's
    # asked for
    "loginctl": """#!/bin/sh
cd ROOT/sessions
[ "$1" = show-session ] || exec ls
session=$2
for word; do grep "^$word=" "$session"; done
""",
    # An app closes until this was asked three times
    "systemctl": """#!/bin/sh
echo "$2" >> ROOT/log
[ "$2" != list-jobs ] || [ $(grep -c list-jobs ROOT/log) -gt 3 ] ||
    echo "12 app-slow.service stop running"
""",
    "sleep": "#!/bin/sh\n"
}


def run(others: tuple[str, ...], display: str = "") -> list[str]:
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        (root / "log").touch()
        (root / "sessions").mkdir()
        for i, session in enumerate((*others, "seat0 wayland active")):
            seat, kind, state = session.split(" ")
            (root / "sessions" / str(i)).write_text(
                f"Seat={seat}\nType={kind}\nState={state}\n"
            )
        for name, text in TOOLS.items():
            (root / name).write_text(text.replace("ROOT", folder))
            (root / name).chmod(0o755)
        subprocess.run(
            ["sh", "-c", f". {SCRIPT}"], check=True, env=os.environ | {
                "PATH": f"{root}:{os.environ["PATH"]}",
                "XDG_SESSION_ID": str(len(others)), "PLASMAYOU_SESSION": "1",
                "WAYLAND_DISPLAY": display, "DISPLAY": ""
            }
        )
        return (root / "log").read_text().split()


waited = ["list-jobs"] * 4
cleaned = ["stop"] + waited
last = "seat0 wayland closing"
ssh = " tty active"
for others, display, expected in (
    ((), "", cleaned),
    ((last,), "", cleaned),
    ((ssh, last, " unspecified active"), "", cleaned),
    # On a console, on another screen, and from far away
    ((ssh, "seat0 tty online", last), "", waited),
    (("seat1 wayland active",), "", waited),
    ((" x11 active",), "", waited),
    ((" wayland active",), "", waited),
    ((), "wayland-1", [])
):
    assert run(others, display) == expected, (others, display)
print("env.sh: waits for the last session, and leaves other desktops alone")

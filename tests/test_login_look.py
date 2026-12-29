"""Gives session/login-look good and bad looks, the way systemd does."""
import os
import pathlib
import pwd
import socket
import subprocess
import sys
import tempfile

TOOL = pathlib.Path(__file__).parents[1] / "session" / "login-look"
STYLE = b"[General]\nprimary=#bec2ff\nclock24=1\n"
PNG = b"\x89PNG\r\n\x1a\n"
IMAGE = PNG + bytes(range(256)) * 9  # with a \0 in it, like real ones
GOOD = b"%ssize=%d\n\0%s" % (STYLE, len(IMAGE), IMAGE)
BAD = {
    "nothing": b"",
    "garbage": b"\0\xff" * 5000,
    "no size": STYLE + b"\0" + PNG,
    "an svg": STYLE + b"size=6\n\0<svg/>",
    "half of the picture": GOOD[:-9],
    "a path": STYLE + b"wallpaper=/etc/passwd\nsize=8\n\0" + PNG,
    "another section": STYLE + b"[Other]\nsize=8\n\0" + PNG,
    "long value": STYLE + b"media=111111111111\nsize=8\n\0" + PNG,
    "too many lines": STYLE + b"a=1\n" * 40 + b"size=8\n\0" + PNG,
    "too big": STYLE + b"size=70000008\n\0" + PNG + bytes(70000000)
}


def send(folder: str, data: bytes) -> bool:
    ours, theirs = socket.socketpair()
    with ours, theirs:
        tool = subprocess.Popen(
            [sys.executable, "-I", TOOL], stdin=theirs,
            stderr=subprocess.DEVNULL,
            env=os.environ | {"STATE_DIRECTORY": folder}
        )
        theirs.close()
        try:
            ours.sendall(data)
            ours.shutdown(socket.SHUT_WR)
        except OSError:
            pass  # It has seen enough
        return tool.wait(20) == 0


with tempfile.TemporaryDirectory() as folder:
    look = pathlib.Path(folder) / pwd.getpwuid(os.getuid()).pw_name
    style = GOOD.partition(b"\0")[0]

    assert send(folder, GOOD), "it didn't take a good one"
    for name, data in BAD.items():
        assert not send(folder, data), f"it took {name}"
        assert os.listdir(folder) == [look.name], name
        assert (look / "style.ini").read_bytes() == style, name
        assert (look / "wallpaper").read_bytes() == IMAGE, name
print(f"login-look: a good look got in, {len(BAD)} bad ones didn't")

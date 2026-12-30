"""Runs keep-clipboard with stand-ins for KWin's clipboard and cliphist. The
last copy has to come back when its app is gone, and only then."""
import os
import subprocess
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "session" / "keep-clipboard"
TOOLS = {
    # "type" and "content" are the clipboard. Like KWin, it takes the marked
    # one only when it's empty and "alive" isn't there
    "wl-copy": """#!/bin/sh
[ "$1" = --type ] && type=$2 || type=guessed
if [ "$type" = application/x-kde-onlyReplaceEmpty ]; then
    [ ! -e ROOT/type ] && [ ! -e ROOT/alive ] || exit 0
fi
echo "$type" > ROOT/type
cat > ROOT/content
""",
    "wl-paste": "#!/bin/sh\ncat ROOT/type\n",
    "cliphist": "#!/bin/sh\ncat >> ROOT/history\n",
    "sleep": "#!/bin/sh\n"
}


def run(
    copies: list[tuple[str, str, str]], *files: str
) -> tuple[str, str, str]:
    """Copies all of that, and then the clipboard is empty except for files"""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for name, text in TOOLS.items():
            (root / name).write_text(text.replace("ROOT", folder))
            (root / name).chmod(0o755)
        kept = root / "kept"
        kept.mkdir()

        def changed(kind: str, state: str, content: str = "") -> None:
            subprocess.run(
                ["sh", SCRIPT, kind], input=content, text=True, check=True,
                env=os.environ | {
                    "PATH": f"{root}:{os.environ["PATH"]}",
                    "RUNTIME_DIRECTORY": str(kept), "CLIPBOARD_STATE": state
                }
            )

        for n, (kind, state, content) in enumerate(copies):
            changed(kind, state, content)
            if (kept / kind).exists():
                os.utime(kept / kind, (n, n))
        for name in files:
            (root / name).write_text("new")
        changed("text", "nil")
        assert not (root / "content").exists(), "both of them put it back"
        changed("image", "nil")
        return tuple(  # type: ignore
            (root / name).read_text().strip() if (root / name).exists() else ""
            for name in ("type", "content", "history")
        )


text = ("text", "data", "hi")
image = ("image", "data", "png")
files = ("text", "data", "file:///a")
password = ("text", "sensitive", "hunter2")
for got, expected in (
    (run([text, image]), ("guessed", "png", "hipng")),
    (run([image, text]), ("text/plain", "hi", "pnghi")),
    (run([files]), ("text/uri-list", "file:///a", "file:///a")),
    (run([text, password]), ("text/plain", "hi", "hi")),
    (run([text], "alive"), ("", "", "hi")),
    (run([text], "type"), ("new", "", "hi")),
    (run([password]), ("", "", ""))
):
    assert got == expected, (got, expected)
print("keep-clipboard: the last copy outlives its app, passwords don't")

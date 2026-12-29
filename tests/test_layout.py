"""Turns monitors off and on, resizes and moves them, and looks where they end
up."""
import random
import sys
import typing as t
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "hypryou"))

from utils import layout  # noqa: E402
from utils.layout import Box, Boxes, get_side, is_fine, to_corner  # noqa: E402

HD = 1920, 1080
WIDE = 3440, 1440
PORTRAIT = 1080, 1920
LAPTOP = 1280, 800


def arrange(
    before: Boxes, after: Boxes, moved: t.Container[str] = ()
) -> Boxes:
    return to_corner(layout.arrange(before, after, moved))


def flip(boxes: Boxes) -> Boxes:
    return {
        name: Box(box.y, box.x, box.height, box.width)
        for name, box in boxes.items()
    }


def check(name: str, before: Boxes, after: Boxes, want: Boxes,
          moved: tuple[str, ...] = ()) -> None:
    """In a row, and the same thing in a column"""
    got = arrange(before, after, moved)
    assert got == want, f"{name}: {got}"
    got = arrange(flip(before), flip(after), moved)
    assert got == flip(want), f"{name}, in a column: {got}"


def check_typed(want: str, before: Boxes, name: str, place: int) -> None:
    """Somebody typed in that name goes to place, want is the order then"""
    boxes, start = {}, 0
    for other in want:
        boxes[other] = before[other].at(0, start)
        start += before[other].width
    check(
        f"{name} goes to {place}", before,
        before | {name: before[name].at(0, place)}, boxes, (name,)
    )


def without(boxes: Boxes, name: str) -> Boxes:
    return {other: box for other, box in boxes.items() if other != name}


def off_and_on(before: Boxes, name: str) -> Boxes:
    """Like make_room() for the settings: the one that's off keeps its place
    next to the others"""
    rest = layout.arrange(before, without(before, name))
    rest = to_corner(rest | {name: before[name]})
    return arrange(without(rest, name), rest, (name,))


a, b, c = Box(0, 0, *HD), Box(1920, 0, *HD), Box(3840, 0, *HD)
row = {"a": a, "b": b, "c": c}
check("nothing", row, row, row)
check(
    "the first one gets smaller", row, row | {"a": Box(0, 0, 1536, 864)},
    {"a": Box(0, 0, 1536, 864), "b": b.at(0, 1536), "c": c.at(0, 3456)}
)
check(
    "the middle one goes off", row, {"a": a, "c": c},
    {"a": a, "c": c.at(0, 1920)}
)
for size in HD, WIDE, PORTRAIT:
    back, last = Box(1920, 0, *size), Box(1920, 0, *PORTRAIT)
    check(
        f"the middle one comes back with {size}",
        {"a": a, "c": last}, {"a": a, "c": last, "b": back},
        {"a": a, "b": back, "c": last.at(0, 1920 + size[0])}, ("b",)
    )
rest = {"b": b.at(0, 0), "c": c.at(0, 1920)}
check("the first one goes off", row, {"b": b, "c": c}, rest)
check("and comes back", rest, rest | {"a": a}, row, ("a",))

# The place of another one, close to it, and far away
two = {"a": a, "b": b}
for want, name, place in (
    ("ba", "a", 1920), ("ba", "a", 1921), ("ba", "a", 3840),
    ("ab", "a", 100), ("ba", "b", 0), ("ab", "b", 1800), ("ab", "b", 9000)
):
    check_typed(want, two, name, place)
for want, name, place in (
    ("bac", "a", 1920), ("bca", "a", 3840), ("bca", "a", 5760),
    ("bac", "b", 0), ("acb", "b", 3840), ("acb", "b", 5760),
    ("acb", "c", 1920), ("cab", "c", 0), ("bac", "a", 2500)
):
    check_typed(want, row, name, place)
mixed = {"a": Box(0, 0, *LAPTOP), "b": Box(1280, 0, *WIDE)}
check_typed("ba", mixed, "a", 1280)
check_typed("ba", mixed, "b", 0)

# Below the other one, exactly and almost
below = {"a": a, "b": Box(0, 1080, *HD)}
check("below", two, below, below, ("b",))
check("almost below", two, {"a": a, "b": Box(0, 1000, *HD)}, below, ("b",))
check(
    "below the second one", two, {"a": Box(1920, 1080, *HD), "b": b},
    {"a": Box(0, 1080, *HD), "b": a}, ("a",)
)

# In two rows the ones in the other row hold on to their neighbors
square = below | {"b": b, "c": Box(0, 1080, *HD), "d": Box(1920, 1080, *HD)}
for boxes in square, without(square, "d"), without(square, "c"):
    check(
        "the first two change places", boxes, boxes | {"a": b},
        boxes | {"a": b, "b": a}, ("a",)
    )
    check(
        "and the other way round", boxes, boxes | {"b": a},
        boxes | {"a": b, "b": a}, ("b",)
    )
got = arrange(square, square | {"a": square["d"]}, ("a",))
assert got["a"] == square["d"], f"to the other corner: {got}"

# A laptop next to a big one, on the same desk
desk = {"laptop": Box(0, 1080, *HD), "big": Box(1920, 0, 3840, 2160)}
other_desk = {"laptop": Box(3840, 0, *HD), "big": Box(0, 0, 3840, 2160)}
check(
    "the laptop goes to the other side", desk,
    desk | {"laptop": Box(1920, 0, *HD)}, other_desk, ("laptop",)
)
check(
    "the big one goes to the other side",
    other_desk | {"laptop": Box(3840, 1080, *HD)},
    {"laptop": Box(3840, 1080, *HD), "big": Box(3840, 1080, 3840, 2160)},
    {"laptop": a, "big": Box(1920, 0, 3840, 2160)}, ("big",)
)
check(
    "the big one gets smaller", desk, desk | {"big": Box(1920, 0, *HD)},
    {"laptop": a, "big": b}
)
check(
    "the laptop gets smaller", desk,
    desk | {"laptop": Box(0, 1080, 1536, 864)},
    {"laptop": Box(0, 1296, 1536, 864), "big": Box(1536, 0, 3840, 2160)}
)

# And next to one that changed its scale in the meantime
big = Box(0, 0, 2560, 1440)
check(
    "the laptop would be inside the big one", {"big": big},
    {"big": big, "laptop": Box(1707, 0, *HD)},
    {"big": big, "laptop": Box(2560, 0, *HD)}, ("laptop",)
)
small = Box(0, 0, 1707, 960)
check(
    "the laptop would be too far away", {"big": small},
    {"big": small, "laptop": Box(2560, 0, *HD)},
    {"big": small, "laptop": Box(1707, 0, *HD)}, ("laptop",)
)

# Two next to each other and one below, that can't stay like it was
corner = {"a": a, "b": b, "c": Box(0, 1080, *HD)}
got = arrange(corner, corner | {"a": Box(0, 0, 1536, 864)})
assert get_side(got["a"], got["b"]) == (0, True), got
assert get_side(got["a"], got["c"]) == (1, True), got

# This one still touches the first one, so it can stay
middle = {"a": a, "b": b, "c": Box(1000, 1080, *HD)}
lower = middle | {"b": Box(1920, 0, 1920, 800)}
check("the second one gets lower", middle, lower, lower)

# These two still touch the one above them, but the mouse would get stuck
above = {
    "a": Box(0, 1440, *HD), "b": Box(1920, 1440, *HD), "c": Box(200, 0, *WIDE)
}
less = above | {"a": Box(0, 1440, 1536, 864)}
check("a gap below", above, less, less | {"b": Box(1536, 1440, *HD)})

# Off and on again changes nothing
for boxes in (
    row, square, middle, above, desk, below, two,
    {"a": Box(320, 1440, *HD), "b": big},
    {"a": Box(0, 360, *HD), "b": big.at(0, 1920)}
):
    for name in boxes:
        got = off_and_on(boxes, name)
        assert got == boxes, f"{name} off and on again: {got}"
        got = off_and_on(flip(boxes), name)
        assert got == flip(boxes), f"{name} in a column, off and on: {got}"

random.seed(1)
SIZES = HD, WIDE, PORTRAIT, LAPTOP, (1536, 864), (2560, 1440), (1440, 2560)
for _ in range(1000):
    everyone = {
        name: Box(random.randrange(6000), random.randrange(3000),
                  *random.choice(SIZES))
        for name in "abcd"[:random.randint(1, 4)]
    }
    boxes = arrange({}, everyone, tuple(everyone))
    for _ in range(5):
        assert is_fine(list(boxes.values())), boxes
        assert arrange(boxes, boxes) == boxes, "it moved without a reason"
        assert not boxes or [
            min(box[axis] for box in boxes.values()) for axis in (0, 1)
        ] == [0, 0], boxes
        if len(boxes) == 2:
            for name in boxes:
                got = off_and_on(boxes, name)
                assert got == boxes, f"{name} off and on: {boxes} {got}"
                other, = boxes.keys() - {name}
                typed = Box(*boxes[other][:2], *boxes[name][2:])
                got = arrange(boxes, boxes | {name: typed}, (name,))
                assert (
                    get_side(got[other], got[name])
                    == get_side(boxes[name], boxes[other])
                ), f"{name} goes to the other side: {boxes} {got}"
        before, after, moved = boxes, dict(boxes), ()
        name = random.choice(list(everyone))
        if name not in after or random.random() < 0.3:
            after[name], moved = everyone[name], (name,)
        elif random.random() < 0.5:
            del after[name]
        else:
            after[name] = Box(*after[name][:2], *random.choice(SIZES))
        boxes = arrange(before, after, moved)
        assert boxes.keys() == after.keys()
        assert all(boxes[name][2:] == after[name][2:] for name in boxes)
print("layout: the monitors always touch and never overlap")

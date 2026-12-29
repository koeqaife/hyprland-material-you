"""Where the monitors go when one of them changes. They have to touch, or the
mouse can't get from one to the next, and KWin doesn't want them to overlap."""
import itertools
import typing as t

# They share at least this much of an edge, so that the mouse finds it
EDGE = 100


class Box(t.NamedTuple):
    x: int
    y: int
    width: int
    height: int

    def end(self, axis: int) -> int:
        return self[axis] + self[axis + 2]

    def at(self, axis: int, start: int) -> "Box":
        return self._replace(**{self._fields[axis]: start})

    def move(self, axis: int, by: int) -> "Box":
        return self.at(axis, self[axis] + by)


type Boxes = dict[str, Box]


def shared(a: Box, b: Box, axis: int) -> int:
    """How far they're next to each other, below 0 it's the gap"""
    return min(a.end(axis), b.end(axis)) - max(a[axis], b[axis])


def overlap(a: Box, b: Box) -> bool:
    return shared(a, b, 0) > 0 and shared(a, b, 1) > 0


def get_side(a: Box, b: Box) -> tuple[int, bool] | None:
    """The axis on which they touch and whether a comes first, or None"""
    for axis in (0, 1):
        if shared(a, b, axis) == 0 and shared(a, b, 1 - axis) >= EDGE:
            return axis, a[axis] < b[axis]
    return None


def is_fine(boxes: list[Box]) -> bool:
    """The mouse gets everywhere, and none is on top of another"""
    if any(overlap(a, b) for a, b in itertools.combinations(boxes, 2)):
        return False
    reached = boxes[:1]
    for box in reached:
        reached += [
            other for other in boxes
            if other not in reached and get_side(box, other)
        ]
    return len(reached) == len(boxes)


def get_direction(boxes: t.Collection[Box]) -> int:
    """0 when they're in a row, 1 when they're in a column"""
    def span(axis: int) -> float:
        start = min(box[axis] for box in boxes)
        end = max(box.end(axis) for box in boxes)
        return (end - start) / max(box[axis + 2] for box in boxes)

    return int(span(1) > span(0))


def resize(before: Boxes, boxes: Boxes, stay: list[str]) -> None:
    """When one gets bigger or smaller the ones behind it go along"""
    sizes = {name: boxes[name][2:] for name in stay}
    for name, axis in itertools.product(stay, (0, 1)):
        old = before[name]
        grown = sizes[name][axis] - old[axis + 2]
        others = [other for other in stay if other != name and grown]
        # They often stand on the same desk, so that's the edge that stays
        at_end = any(
            (get_side(old, before[other]) or (axis,))[0] != axis
            and before[other].end(axis) == old.end(axis)
            and before[other][axis] != old[axis]
            for other in others
        )
        if at_end:
            boxes[name] = boxes[name].move(axis, -grown)
        for other in others:
            box = before[other]
            if shared(old, box, 1 - axis) <= 0:
                continue
            if at_end and box.end(axis) <= old[axis]:
                boxes[other] = boxes[other].move(axis, -grown)
            elif not at_end and box[axis] >= old.end(axis):
                boxes[other] = boxes[other].move(axis, grown)


def insert(
    name: str, old: Box | None, boxes: Boxes, stay: list[str], axis: int
) -> None:
    """The ones that stay make room for it in their row"""
    box = boxes[name]

    def in_row(other: Box) -> bool:
        size = min(box[3 - axis], other[3 - axis])
        return 2 * shared(box, other, 1 - axis) > size

    row = [other for other in stay if in_row(boxes[other])]
    # The ones it was next to and passes now move up into the gap. So in the
    # place of another one means behind that one when it comes from the front
    for other in row:
        if (
            old and old[axis] < boxes[other][axis] <= box[axis]
            and shared(old, boxes[other], 1 - axis) > 0
        ):
            boxes[other] = boxes[other].move(axis, -old[axis + 2])
    front = [other for other in row if boxes[other][axis] < box[axis]]
    behind = [other for other in row if other not in front]

    start = max([box[axis], *(boxes[other].end(axis) for other in front)])
    boxes[name] = box = box.at(axis, start)
    room = max([0, *(box.end(axis) - boxes[other][axis] for other in behind)])
    for other in behind:
        boxes[other] = boxes[other].move(axis, room)


def get_spots(box: Box, placed: t.Collection[Box]) -> t.Iterator[Box]:
    """All around the others, but not on top of any"""
    for axis, across in ((0, 1), (1, 0)):
        size = box[across + 2]
        # Where it is, or right next to one that's in the way there
        starts = [box[across]]
        for other in placed:
            starts += other[across] - size, other.end(across)
        for other in placed:
            first = other[across] - size + EDGE
            last = other.end(across) - EDGE
            for side in (other[axis] - box[axis + 2], other.end(axis)):
                for start in starts:
                    spot = box.at(axis, side).at(
                        across, min(max(start, first), last)
                    )
                    if not any(overlap(spot, taken) for taken in placed):
                        yield spot


def close_gaps(
    before: Boxes, boxes: Boxes, stay: list[str], direction: int
) -> Boxes:
    """Whatever overlaps or has a gap goes to the closest free spot"""
    placed: Boxes = {}
    left = sorted(
        boxes, key=lambda name: (boxes[name].x + boxes[name].y, name in stay)
    )

    def fits(name: str) -> bool:
        box = boxes[name]
        return (
            any(get_side(box, other) for other in placed.values())
            and not any(overlap(box, other) for other in placed.values())
        )

    def cost(name: str, spot: Box) -> tuple[int, float]:
        box, lost = boxes[name], 0
        for other in placed:
            # Left of it is still left of it, and not above
            was = before if name in stay and other in stay else boxes
            side = get_side(was[name], was[other])
            lost += side is not None and get_side(spot, placed[other]) != side
        away = [abs(spot[axis] - box[axis]) / box[axis + 2] for axis in (0, 1)]
        return lost, away[direction] + 2 * away[1 - direction]

    while left:
        # The next one may only touch one that comes later
        name = next(filter(fits, left), left[0])
        left.remove(name)
        placed[name] = min(
            get_spots(boxes[name], placed.values()),
            key=lambda spot: cost(name, spot), default=boxes[name]
        )
    return placed


def arrange(
    before: Boxes, after: Boxes, moved: t.Container[str] = ()
) -> Boxes:
    """after has the new sizes, but the old places. Except for the moved ones,
    those were off until now or somebody typed in where they go"""
    stay = [name for name in after if name in before and name not in moved]
    boxes = dict(after)
    resize(before, boxes, stay)
    if is_fine(list(after.values())):
        # They can stay, unless two would lose touch that don't have to
        parted = any(
            get_side(before[a], before[b]) and not get_side(after[a], after[b])
            for a, b in itertools.combinations(stay, 2)
        )
        follow = parted and is_fine(list(boxes.values()))
        return boxes if follow else dict(after)

    direction = get_direction((before if len(before) > 1 else boxes).values())
    for name in boxes:
        if name in stay:
            continue
        old, box = before.get(name), after[name]
        # Up and down in a column, even when most of them are in a row
        ways = {axis for axis in (0, 1) if old and old[axis] != box[axis]}
        if old and len(ways) == 2:
            # The way to the ones that are there, if it was next to them
            sides = [
                get_side(old, boxes[other]) for other in stay
                if overlap(box, boxes[other])
            ]
            ways = {side[0] for side in sides if side}
        axis = ways.pop() if len(ways) == 1 else direction
        insert(name, old, boxes, stay, axis)
    if is_fine(list(boxes.values())):
        return boxes
    return close_gaps(before, boxes, stay, direction)


def to_corner(boxes: Boxes) -> Boxes:
    """The same places, but they start at 0,0"""
    x = min((box.x for box in boxes.values()), default=0)
    y = min((box.y for box in boxes.values()), default=0)
    return {name: box.move(0, -x).move(1, -y) for name, box in boxes.items()}

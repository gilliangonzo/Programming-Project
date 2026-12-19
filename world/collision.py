from collections import defaultdict
from dataclasses import dataclass
from math import ceil, floor, hypot

from panda3d.core import BitMask32, CollisionBox, CollisionNode, Point3


@dataclass(frozen=True)
class Bounds:
    center: tuple
    size: tuple

    def overlaps_body(self, x, y, feet, height, radius):
        cx, cy, cz = self.center
        sx, sy, sz = self.size
        if feet + height <= cz - sz / 2 or feet >= cz + sz / 2:
            return False
        dx = max(0, abs(x - cx) - sx / 2)
        dy = max(0, abs(y - cy) - sy / 2)
        return dx * dx + dy * dy < radius * radius


class CollisionWorld:
    def __init__(self, parent):
        self.bounds = []
        self.leaves = set()
        self.cells = defaultdict(list)
        node = CollisionNode("graybox-solids")
        node.set_from_collide_mask(BitMask32.all_off())
        node.set_into_collide_mask(BitMask32.bit(1))
        self.node = parent.attach_new_node(node)

    def add_box(self, center, size):
        box = Bounds(center, size)
        self.bounds.append(box)
        for cell in self.covered_cells(box):
            self.cells[cell].append(box)
        self.node.node().add_solid(CollisionBox(Point3(*center), *(n / 2 for n in size)))

    @staticmethod
    def covered_cells(box):
        # Inflate static bounds by the largest supported actor radius.
        x, y, _ = box.center
        w, d, _ = box.size
        for i in range(floor((x - w / 2 - 1) / 4), floor((x + w / 2 + 1) / 4) + 1):
            for j in range(floor((y - d / 2 - 1) / 4), floor((y + d / 2 + 1) / 4) + 1):
                yield i, j

    def remove_box(self, box):
        index = self.bounds.index(box)
        self.node.node().remove_solid(index)
        self.bounds.pop(index)
        for cell in self.covered_cells(box):
            self.cells[cell].remove(box)

    def blocked(self, x, y, feet, height, radius):
        boxes = self.cells.get((floor(x / 4), floor(y / 4)), ()) if radius <= 1 else self.bounds
        return any(box.overlaps_body(x, y, feet, height, radius) for box in boxes)

    def slide(self, x, y, feet, dx, dy, height, radius):
        # Small steps keep thin panels solid during a long frame.
        steps = max(1, ceil(hypot(dx, dy) / (radius * 0.25)))
        dx, dy = dx / steps, dy / steps
        for _ in range(steps):
            if not self.blocked(x + dx, y, feet, height, radius) and not (
                    dx and self.leaves and any(d.resists(x,y,x+dx,y,radius) for d in self.leaves)):
                x += dx
            if not self.blocked(x, y + dy, feet, height, radius) and not (
                    dy and self.leaves and any(d.resists(x,y,x,y+dy,radius) for d in self.leaves)):
                y += dy
        return x, y

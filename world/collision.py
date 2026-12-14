from dataclasses import dataclass
from math import ceil, hypot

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
        node = CollisionNode("graybox-solids")
        node.set_from_collide_mask(BitMask32.all_off())
        node.set_into_collide_mask(BitMask32.bit(1))
        self.node = parent.attach_new_node(node)

    def add_box(self, center, size):
        self.bounds.append(Bounds(center, size))
        self.node.node().add_solid(CollisionBox(Point3(*center), *(n / 2 for n in size)))

    def blocked(self, x, y, feet, height, radius):
        return any(box.overlaps_body(x, y, feet, height, radius) for box in self.bounds)

    def slide(self, x, y, feet, dx, dy, height, radius):
        # Small steps keep thin panels solid during a long frame.
        steps = max(1, ceil(hypot(dx, dy) / (radius * .25)))
        dx, dy = dx / steps, dy / steps
        for _ in range(steps):
            if not self.blocked(x + dx, y, feet, height, radius):
                x += dx
            if not self.blocked(x, y + dy, feet, height, radius):
                y += dy
        return x, y

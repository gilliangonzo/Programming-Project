from collections import deque
from math import dist


def clear_view(bounds, start, end):
    for box in bounds:
        near, far = 0, 1
        for a, b, center, size in zip(start, end, box.center, box.size):
            lo, hi = center - size / 2, center + size / 2
            if abs(b - a) < 1e-7:
                if not lo <= a <= hi:
                    break
                continue
            left, right = sorted(((lo - a) / (b - a), (hi - a) / (b - a)))
            near, far = max(near, left), min(far, right)
            if near > far:
                break
        else:
            return False
    return True


class Routes:
    """Flood the reachable quarter-meter grid once per body size."""

    def __init__(self, collision, start, height, radius):
        step = self.step = getattr(collision, "route_step", .25)
        self.links = {}
        pending = deque([start])
        tested = {start: True}
        while pending:
            x, y = point = pending.popleft()
            self.links[point] = []
            for other in ((x + step, y), (x - step, y), (x, y + step), (x, y - step)):
                if other not in tested:
                    tested[other] = not collision.blocked(*other, 0, height, radius)
                    if tested[other]:
                        pending.append(other)
                if tested[other]:
                    self.links[point].append(other)

    def nearest(self, point):
        snapped = tuple(round(v / self.step) * self.step for v in point)
        if snapped in self.links:
            return snapped
        return min(self.links, key=lambda p: dist(p, point))

    def path(self, start, goal):
        first = self.nearest(start)
        last = self.nearest(goal)
        parents = {first: None}
        pending = deque([first])
        while last not in parents:
            point = pending.popleft()
            for other in self.links[point]:
                if other not in parents:
                    parents[other] = point
                    pending.append(other)
        path = deque()
        while last != first:
            path.appendleft(last)
            last = parents[last]
        return path

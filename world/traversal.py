"""Floor 1 hinged leaves. Routes retain the open layout so pursuers reach a blocked jamb."""

from math import cos, dist, sin

from graphics.geometry import box_mesh, rod, surface
from world.collision import Bounds


class Hinge:
    def __init__(self, floor, data):
        width = floor.spec["doorway_size"]["width"]
        height = floor.spec["doorway_size"]["height"]
        x, y = self.center = data["x"], data["y"]
        self.axis = int(data["orientation"] == "east-west")
        self.collision = floor.collision
        self.box = Bounds(
            (x, y, height / 2), (width, 0.09, height) if self.axis else (0.09, width, height)
        )
        self.node = floor.root.attach_new_node(data["id"] + "-hinge")
        self.base = 0 if self.axis else 90
        self.node.set_pos(x - width / 2 if self.axis else x, y if self.axis else y - width / 2, 0)
        if data["id"] == "dining_kitchen":
            self.base = -90
            self.node.set_pos(x, y + width / 2, 0)
        self.swing = -95 if data["id"] == "kitchen_pantry" else 95
        iron = surface("Forged iron", (0.09, 0.075, 0.06), 0.42, metallic=0.72)
        wood = surface("Stained oak", (0.32, 0.19, 0.11), 0.83, texture=floor.surfaces["wood"][1])
        for i in range(7):
            box_mesh(
                self.node,
                "plank",
                ((i + 0.5) * width / 7, 0, height / 2),
                (width / 7 - 0.002, 0.08, height - 0.02),
                wood,
            )
        box_mesh(self.node, "backing", (width / 2, 0, height / 2), (width, 0.04, height), wood)
        for sign in (-1, 1):
            for z in (0.34, height - 0.34):
                box_mesh(self.node, "strap", (0.23, sign * 0.046, z), (0.46, 0.015, 0.063), iron)
            box_mesh(
                self.node, "plate", (width - 0.13, sign * 0.05, 1.03), (0.09, 0.02, 0.24), iron
            )
            box_mesh(
                self.node, "grip", (width - 0.20, sign * 0.083, 1.05), (0.19, 0.06, 0.043), iron
            )
        self.node.flatten_strong()
        self.closed = False
        self.reset()

    def solid(self, value):
        if value == self.closed:
            return
        if value:
            self.collision.add_box(self.box.center, self.box.size)
        else:
            index = self.collision.bounds.index(self.box)
            self.collision.node.node().remove_solid(index)
            self.collision.bounds.pop(index)
        self.closed = value

    def reset(self):
        self.solid(False)
        self.broken = self.closing = False
        self.elapsed = self.duration = 0
        self.node.show()
        self.node.set_h(self.base + self.swing)

    def action(self, player):
        return "OPEN" if self.closed else "SLAM" if player.sprinting else "CLOSE"

    def start(self, action):
        if self.broken or self.duration:
            return
        self.closing = action != "OPEN"
        self.elapsed = 0
        self.duration = 0.18 if action == "SLAM" else 0.48

    def update(self, dt, player, enemies):
        if not self.duration:
            return
        self.elapsed += dt
        t = 1 if self.elapsed >= self.duration - 1e-8 else self.elapsed / self.duration
        if self.closing and self.box.overlaps_body(
            *player.body.get_pos(), player.eye, player.radius
        ):
            # Let the runner clear the threshold. Abort if they stop in the frame.
            if self.elapsed > self.duration + 0.35:
                self.reset()
                return
            t = min(0.48, t)
        angle = t * t * (3 - 2 * t)
        self.node.set_h(self.base + self.swing * (1 - angle if self.closing else angle))
        if t < 1:
            return
        if self.closing:
            for enemy in enemies:
                pos = enemy.node.get_pos()
                if self.box.overlaps_body(*pos, enemy.height, enemy.radius):
                    a = self.axis
                    sign = 1 if pos[a] > self.center[a] else -1
                    dest = list(self.center)
                    dest[a] += sign * (enemy.radius + 0.05)
                    if self.collision.blocked(*dest, 0, enemy.height, enemy.radius):
                        self.reset()
                        return
                    enemy.node.set_pos(*dest, 0)
                    enemy.destination = None
                    enemy.path.clear()
        self.solid(self.closing)
        self.duration = 0

    def force(self, break_leaf, audio):
        self.solid(False)
        self.duration = 0
        self.node.set_h(self.base + self.swing)
        if break_leaf:
            self.broken = True
            self.node.hide()
            audio.play("door_break", self.node)
            self.effects.splinters(self.center)
        else:
            audio.play("door_slam", self.node)


class Hazards:
    patches = ((4.72, 2.1), (10, 3.22), (14, 4.9))

    def __init__(self, floor):
        root = floor.visuals.attach_new_node("shattered baubles")
        glint = surface(
            "Silver edge", (0.76, 0.87, 0.95), 0.15, metallic=0.8, emission=(0.4, 0.54, 0.58)
        )
        for j, (x, y) in enumerate(self.patches):
            if j == 1:
                # Two uneven halves leave a dark, widening split between the boards.
                for side in (-1, 1):
                    plank = box_mesh(
                        root,
                        "split timber",
                        (x, y + side * 0.105, 0.008),
                        (0.86, 0.18, 0.025),
                        floor.surfaces["wood"],
                    )
                    plank.set_h(side * 2)
                    plank.set_p(side * 3)
                    for tip in (-1, 1):
                        rod(
                            root,
                            (x + tip * 0.36, y + side * 0.10, 0.025),
                            (x + tip * 0.36, y + side * 0.10, 0.034),
                            0.018,
                            glint,
                            n=6,
                        )
                continue
            color = ((0.8, 0.025, 0.045), (0.93, 0.5, 0.075), (0.025, 0.66, 0.57))[j]
            glass = surface(
                "Lacquer", color, 0.16, metallic=0.53, emission=tuple(c * 0.28 for c in color)
            )
            for i in range(27):
                a = i * 2.4
                r = 0.4 * (i / 27) ** 0.5
                shard = rod(
                    root,
                    (x + r * cos(a), y + r * sin(a), 0.017),
                    (
                        x + r * cos(a) + 0.085 * cos(3 * a),
                        y + r * sin(a) + 0.085 * sin(3 * a),
                        0.03 + i % 3 * 0.012,
                    ),
                    0.033,
                    glass if i % 4 else glint,
                    0,
                    3,
                )
                shard.set_sz(0.55)
        self.reset()

    def reset(self):
        self.cooldowns = [0.0] * len(self.patches)

    def update(self, dt, player, noise, audio):
        point = player.body.get_pos().xy
        for i, center in enumerate(self.patches):
            self.cooldowns[i] = max(0, self.cooldowns[i] - dt)
            if (
                not self.cooldowns[i]
                and player.distance
                and (player.step_radius or player.slide or player.landed)
                and dist(point, center) < 0.50
            ):
                audio.play("glass_crunch")
                noise.emit_noise(point, 11)
                self.cooldowns[i] = 1.2

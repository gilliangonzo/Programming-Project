from math import cos, exp, sin, tau
from random import Random

from panda3d.core import BitMask32

from graphics.geometry import box_mesh as box
from graphics.geometry import oval, rod, surface, turn
from systems.navigation import clear_view

gold = surface("Tarnished brass", (0.58, 0.29, 0.065), 0.32, metallic=0.72)
cream = surface("Sugar", (0.74, 0.57, 0.35), 0.48)
coal = surface("Char", (0.016, 0.011, 0.012), 0.94)
fir = surface("Pine", (0.024, 0.069, 0.047), 0.88)
red = surface("Wine", (0.32, 0.013, 0.023), 0.52)
fire = surface("Flame", (0.95, 0.25, 0.02), 0.45, emission=(4, 0.61, 0.075))
stop = surface("Locked", (0.4, 0.01, 0.01), 0.4, emission=(0.8, 0.012, 0.006))
go = surface("Ready", (0.05, 0.5, 0.16), 0.35, emission=(0.08, 3, 0.58))


class Dressing:
    def __init__(self, floor):
        self.floor = floor
        self.static = floor.visuals
        self.live = floor.root.attach_new_node("fixtures")
        self.iron = floor.surfaces["metal"]
        self.wood = floor.surfaces["wood"]
        self.rng = Random(43)
        self.status = []
        self.previous = None
        self.tree = []
        self.fuses = []
        self.embers = []
        self.halos = []
        self.portraits = []

    def trim(self, x, y, vertical, door):
        p = self.static.attach_new_node("molding")
        p.set_pos(x, y, 0)
        p.set_h(90 if vertical else 0)
        for offset, w in ((-1.35, 1.3), (1.35, 1.3)) if door else ((0, 4),):
            for z, d, h, mat in (
                (0.105, 0.4, 0.21, self.wood),
                (0.22, 0.43, 0.035, gold),
                (0.255, 0.38, 0.04, self.wood),
                (3.29, 0.47, 0.22, self.wood),
                (3.13, 0.38, 0.075, self.wood),
            ):
                box(p, "rail", (offset, 0, z), (w, d, h), mat)
        if not door:
            return
        for side in (-1, 1):
            box(p, "post", (side * 0.81, 0, 1.23), (0.22, 0.49, 2.46), self.wood)
            for z in (0.22, 2.25):
                box(p, "band", (0.81 * side, 0, z), (0.25, 0.51, 0.12), gold)
            box(p, "inlay", (0.77 * side, 0, 1.22), (0.027, 0.51, 1.96), gold)
        box(p, "lintel", (0, 0, 2.54), (1.98, 0.54, 0.28), self.wood)
        for i in range(23):
            oval(
                p,
                ((i - 11) * 0.082, 0, 2.64),
                (0.11, 0.308, self.rng.uniform(0.07, 0.26)),
                cream,
                8,
            )

    def exit(self, p):
        leaf = p.attach_new_node("exit-leaf-geometry")
        if not self.floor.place_model("front_exit", 0, 0, 0, 90, leaf):
            for i in range(7):
                box(leaf, "plank", (0.07, -0.6 + 0.2 * i, 1.2), (0.19, 0.194, 2.4), self.wood)
            for z in (0.32, 1.16, 1.88):
                box(leaf, "bar", (0.2, 0, z), (0.1, 1.61, 0.145), self.iron)
                for y in (-0.67, -0.48, 0.48, 0.67):
                    oval(leaf, (0.26, y, z), (0.02, 0.031, 0.031), gold)
            box(leaf, "lock", (0.25, 0, 1.15), (0.125, 0.25, 0.34), gold)
            oval(leaf, (0.32, 0, 1.15), (0.01, 0.046, 0.077), coal)
        leaf.flatten_strong()
        for i in range(3):
            y = p.get_y() - 0.32 + 0.32 * i
            oval(self.static, (p.get_x() + 0.285, y, 2.51), (0.063, 0.126, 0.126), gold)
            self.status.append(
                oval(self.live, (p.get_x() + 0.34, y, 2.51), (0.065, 0.092, 0.092), stop)
            )

    def rooms(self):
        p = self.static
        x, y, z = self.floor.spec["ornaments"][0]
        rod(p, (x, y, z + 0.104), (x, y, self.floor.spec["ceiling_height"]), 0.003, gold, n=5)
        for name, (x, y) in self.floor.spec["lights"].items():
            rod(p, (x, y, 3.5), (x, y, 2.61), 0.014, coal)
            turn(
                p, (x, y, 2.52), [(0, 0.24), (0.12, 0.065), (0.23, 0.04), (0.23, 0)], self.iron, 20
            ).set_two_sided(True)
            lamp = oval(self.live, (x, y, 2.5), (0.065, 0.065, 0.106), fire)
            if name == "pendant":
                self.lamp = lamp
        for zone in self.floor.spec["hide_zones"]:
            x, y = zone["x"], zone["y"]
            if zone["type"] == "wardrobe":
                if "wardrobe" not in self.floor.models:
                    box(p, "crown", (x, y, 2.18), (1.28, 0.98, 0.08), self.wood)
                    for i in (-1, 1):
                        box(p, "bead", (x + i * 0.57, y, 1.09), (0.037, 0.94, 2.15), gold)
                    for i in range(6):
                        rod(
                            p,
                            (x - 0.53 + i * 0.21, y, 2.12),
                            (x - 0.53 + i * 0.21, y, 1.98 - 0.07 * (i % 2)),
                            0.065,
                            red,
                            0.018,
                        )
                continue
            if "table" in self.floor.models:
                continue
            for i in (-1, 1):
                plate = turn(
                    p,
                    (x + i * 0.74, y, 1.15),
                    [(0, 0), (0, 0.14), (0.041, 0.205), (0.05, 0.19), (0.012, 0.13), (0.012, 0)],
                    cream,
                    20,
                )
                plate.set_r(i * 9)
                for j in range(3):
                    a = x + i * (0.19 + j * 0.098)
                    b = (a + 0.026 * i, y - 0.12, 1.37 + 0.073 * sin(j * 4 + i))
                    rod(p, (a, y - 0.12, 1.13), b, 0.038, cream)
                    oval(p, b, (0.014, 0.014, 0.048), fire)
        hearth = self.floor.props["hearth"]
        x, y = hearth["x"] - hearth["width"] / 2, hearth["y"]
        box(p, "firebox", (x - 0.02, y, 0.57), (0.06, 1.32, 1.09), coal)
        for i in range(9):
            oval(
                p, (x - 0.08, y + 0.12 * (i - 4), 0.28), (0.09, 0.09, 0.17 + 0.1 * sin(i * 4)), fire
            )
        self.kitchen()
        self.parlor()
        self.live.set_collide_mask(BitMask32.all_off())

    def kitchen(self):
        p = self.static
        prop = self.floor.props["oven"]
        cx, cy = prop["x"], prop["y"]
        if not self.floor.place_model("oven", cx, cy, 0, 180):
            box(p, "stove", (cx, cy, 0.52), (0.9, 0.8, 1.04), self.iron)
            rod(p, (cx, cy - 0.180, 1), (cx, cy - 0.180, 3.5), 0.135, self.iron)
            for z in (0.12, 0.95, 1.07, 1.85, 2.88):
                if z < 1.1:
                    box(p, "lip", (cx, cy, z), (0.97, 0.84, 0.062), gold)
                else:
                    rod(p, (cx, cy - 0.180, z), (cx, cy - 0.180, z + 0.07), 0.156, gold)
            box(p, "hearth", (cx, cy + 0.410, 0.48), (0.74, 0.03, 0.46), coal)
            for i in range(10):
                rod(
                    p,
                    ((cx - 0.340) + 0.075 * i, cy + 0.455, 0.25),
                    ((cx - 0.340) + 0.075 * i, cy + 0.455, 0.72),
                    0.017,
                    self.iron,
                )
        for i in range(8):
            self.embers.append(
                oval(
                    self.live,
                    ((cx - 0.270) + i * 0.078, cy + 0.435, 0.38),
                    (0.052, 0.015, 0.113),
                    fire,
                )
            )
        self.valve = self.live.attach_new_node("gas valve")
        ring = turn(
            self.valve,
            (0, 0, 0),
            [(-0.02, 0.11), (-0.02, 0.142), (0.02, 0.142), (0.02, 0.11), (-0.02, 0.11)],
            red,
            20,
        )
        ring.set_p(90)
        for a in range(3):
            rod(
                self.valve,
                (0, 0, 0),
                (0.125 * cos(a * tau / 3), 0, 0.125 * sin(a * tau / 3)),
                0.014,
                gold,
            )
        oval(self.valve, (0, 0.02, 0.12), (0.023,) * 3, cream)
        self.valve.flatten_strong()
        self.valve.set_pos(cx, cy + 0.490, 0.86)
        box(p, "shelf", (cx - 1.25, cy - 0.300, 2.32), (2.84, 0.35, 0.085), self.wood)
        for i in range(7):
            x = (cx - 2.390) + 0.29 * i
            rod(p, (x, cy - 0.210, 2.32), (x, cy - 0.210, 1.97), 0.016, gold)
            oval(p, (x, cy - 0.210, 1.9), (0.116 if i % 2 else 0.05, 0.037, 0.13), self.iron)
        for i in range(23):
            oval(
                p,
                ((cx - 0.630) + self.rng.random(), cy + 0.6 + self.rng.random() * 0.57, 0.002),
                (0.18 * self.rng.random(), 0.067, 0.003),
                coal,
                7,
            )
        prop = self.floor.props["fuse_breaker"]
        cx, cy = prop["x"], prop["y"]
        if not self.floor.place_model("fuse_breaker", cx, cy, 0.825):
            box(p, "cabinet", (cx, cy, 1.35), (0.75, 0.27, 1.05), self.iron)
            box(p, "recess", (cx, cy - 0.150, 1.35), (0.65, 0.045, 0.88), coal)
            for i in range(6):
                box(p, "vent", (cx, cy - 0.180, 1.01 + 0.033 * i), (0.46, 0.02, 0.011), gold)
        for i in range(3):
            x = (cx - 0.18) + 0.18 * i
            lever = box(self.live, "switch", (x, cy - 0.225, 1.38), (0.086, 0.124, 0.16), cream)
            self.fuses.append((lever, oval(self.live, (x, cy - 0.190, 1.61), (0.034,) * 3, stop)))

    def parlor(self):
        p = self.static
        prop = self.floor.props["christmas_tree"]
        cx, cy = prop["x"], prop["y"]
        imported = self.floor.place_model("christmas_tree", cx, cy, 0)
        for i in range(8):
            z = 0.24 + 0.32 * i
            x = cx + 0.078 * sin(i * 2)
            if not imported:
                rod(
                    p,
                    (x, cy, z - 0.29),
                    (cx + 0.078 * sin(i * 2 + 2), cy, z + 0.07),
                    0.13 - 0.012 * i,
                    self.wood,
                    0.098 - 0.012 * i,
                )
            for j in range(7):
                a = tau * j / 7 + i * 2
                length = (0.97 - 0.093 * i) * self.rng.uniform(0.74, 1.08)
                drop = 0.13 * sin(3 * a + i * 0.76)
                tip = (x + length * cos(a), cy + 0.69 * length * sin(a), z + 0.21 + drop)
                if not imported:
                    rod(p, (x, cy, z + 0.27), tip, 0.059, fir, 0.011)
                    for k in range(5):
                        w = length * (0.43 + 0.11 * k)
                        base = (
                            x + w * cos(a),
                            cy + 0.69 * w * sin(a),
                            z + 0.23 + drop * (w / length),
                        )
                        angle = a + (-1) ** k * 0.65
                        rod(
                            p,
                            base,
                            (
                                base[0] + 0.22 * cos(angle),
                                base[1] + 0.16 * sin(angle),
                                base[2] + 0.16 - 0.044 * k,
                            ),
                            0.042,
                            fir,
                            0,
                            6,
                        )
                if j % 2 == 0:
                    self.tree.append(
                        oval(
                            self.live, (tip[0], tip[1], tip[2] - 0.049), (0.038, 0.038, 0.049), stop
                        )
                    )
        for i in range(9):
            x = (cx - 1.320) + i * 0.355
            y = cy - 0.5 + 0.2 * sin(i * 7)
            h = self.rng.uniform(0.13, 0.36)
            gift = p.attach_new_node("parcel")
            gift.set_pos(x, y, h / 2)
            gift.set_h(i * 32)
            box(gift, "wrap", (0, 0, 0), (0.32, 0.29, h), red if i % 2 else fir)
            box(gift, "ribbon", (0, 0, 0), (0.044, 0.302, h + 0.01), gold)
            box(gift, "ribbon", (0, 0, 0), (0.33, 0.05, h + 0.01), gold)
        # The wall behind the tree ends at x=28. The passage beyond stays clear.
        for x,y,heading in ((24.84,12,0), (27.17,12,0), (32,10.54,-90)):
            frame = self.live.attach_new_node("portrait")
            frame.hide(BitMask32.bit(2))
            self.floor.mount_frame(frame,x,y,heading,1.89,.084,x * 17 % 10 - 5)
            art = frame.attach_new_node("painting")
            box(art, "frame", (0, 0, 0), (0.93, 0.084, 1.34), gold)
            box(art, "canvas", (0, -0.05, 0), (0.829, 0.04, 1.225), self.wood)
            oval(art, (0, -0.076, 0.15), (0.184, 0.02, 0.274), coal)
            oval(art, (0, -0.077, -0.36), (0.367, 0.02, 0.26), coal)
            eyes = []
            for side in (-1, 1):
                x = side * 0.065
                oval(art, (x, -0.1, 0.18), (0.043, 0.009, 0.03), coal)
                pupil = frame.attach_new_node("pupil")
                pupil.set_pos(x, -0.11, 0.18)
                oval(pupil, (0, 0, 0), (0.012, 0.006, 0.012), cream)
                eyes.append((pupil, pupil.get_pos()))
            art.flatten_strong()
            self.portraits.append((frame, eyes))

    def reset_portraits(self):
        for _, eyes in self.portraits:
            for pupil, center in eyes:
                pupil.set_pos(center)

    def track_portraits(self, flashlight, on, dt):
        root = self.floor.root
        origin = flashlight.get_pos(root)
        forward = flashlight.get_quat(root).get_forward()
        ease = 1 - exp(-5 * dt)
        for frame, eyes in self.portraits:
            target = frame.get_pos(root)
            delta = target - origin
            distance = delta.length()
            nearby = 0.01 < distance <= 14
            lit = (
                nearby and on and forward.dot(delta / distance) >= 0.72
                and clear_view(self.floor.collision.bounds, origin, target)
            )
            local = frame.get_relative_point(root, origin)
            scale = 1 / max(0.6, distance)
            dx = max(-0.025, min(0.025, local.x * scale * 0.037)) if nearby else 0
            dz = max(-0.015, min(0.015, local.z * scale * 0.029)) if nearby else 0
            for pupil, center in eyes:
                if lit:
                    pupil.set_pos(center)
                else:
                    goal = center + (dx, 0, dz)
                    pos = pupil.get_pos()
                    pupil.set_pos(pos + (goal - pos) * ease)

    def update(self, saved, count, t, switches=(False, False, False)):
        progress = (saved.get("T1", 0), tuple(switches), saved.get("T3", 0), count)
        steady = len(self.tree) * progress[2] / 3
        if progress != self.previous:
            self.previous = progress
            self.valve.set_r(90 * progress[0])
            for on, (lever, lamp) in zip(switches, self.fuses, strict=True):
                lever.set_p(32 if on else -32)
                lamp.set_material((go if on else stop)[0])
            for i, lamp in enumerate(self.tree):
                lamp.set_material((fire if i < steady else stop)[0])
            for i, lamp in enumerate(self.status):
                lamp.set_material((go if i < count else stop)[0])
        for i, lamp in enumerate(self.tree):
            lit = i < steady or sin(t * 5 + i * 17) + sin(t * 3 + i) > 0.12
            if lit == lamp.is_hidden():
                lamp.show() if lit else lamp.hide()
        for i, halo in enumerate(self.halos):
            halo.set_scale(.24 + .032*sin(15*t+i) + .019*sin(23*t-i))
        for i, ember in enumerate(self.embers):
            ember.set_sz(0.107 + 0.042 * sin(9 * t + i) + 0.025 * sin(17 * t + 3 * i))

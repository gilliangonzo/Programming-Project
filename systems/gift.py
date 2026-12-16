from math import dist

from graphics.geometry import box_mesh, oval, surface
from systems.navigation import clear_view


class CursedGift:
    INTERVAL = 4.5

    def __init__(self, floor, noise, audio):
        self.floor, self.noise, self.audio = floor, noise, audio
        self.home = tuple(floor.spec["cursed_gift"])
        self.foyer = next(room for room in floor.spec["rooms"] if room["id"] == "entry")
        self.root = floor.root.attach_new_node("cursed-gift")
        self.beacon = floor.root.attach_new_node("cursed-gift-beacon")
        velvet = surface("Cursed gift velvet", (0.16, 0.025, 0.12), 0.74)
        brass = surface("Cursed gift ribbon", (0.56, 0.34, 0.095), 0.36, metallic=0.62)
        wax = surface("Cursed wax seal", (0.39, 0.05, 0.19), 0.41, emission=(0.42, 0.04, 0.25))
        box_mesh(self.root, "parcel", (0, 0, 0.18), (0.41, 0.35, 0.36), velvet)
        box_mesh(self.root, "lid", (0, 0, 0.33), (0.44, 0.38, 0.08), velvet)
        box_mesh(self.root, "ribbon-x", (0, 0, 0.19), (0.45, 0.048, 0.373), brass)
        box_mesh(self.root, "ribbon-y", (0, 0, 0.19), (0.053, 0.39, 0.379), brass)
        oval(self.root, (0, -0.025, 0.38), (0.065, 0.061, 0.038), wax)
        self.root.flatten_strong()
        self.reset()

    def reset(self):
        self.carried = False
        self.timer = self.INTERVAL
        self.root.set_pos(*self.home)
        self.root.show()
        self.beacon.set_pos(*self.home[:2], 0.38)

    def nearby(self, player):
        point = player.body.get_pos()
        target = self.root.get_pos()
        return (
            not self.carried and dist(point, target) <= 1.25
            and clear_view(self.floor.collision.bounds, (*point.xy, point.z + player.eye), (*target.xy, 0.25))
        )

    def take(self, player):
        self.carried = player.carrying_gift = True
        self.root.hide()

    def drop(self, player):
        if self.carried:
            self.carried = player.carrying_gift = False
            self.root.set_pos(*player.body.get_pos().xy, 0)
            self.beacon.set_pos(*player.body.get_pos().xy, 0.38)
            self.root.show()

    def recovered(self, player):
        point = player.body.get_pos() if self.carried else self.root.get_pos()
        x, y, width, depth = (self.foyer[key] for key in ("x", "y", "width", "depth"))
        return x <= point.x < x + width and y <= point.y < y + depth

    def update(self, dt, player):
        self.timer -= dt
        if self.timer <= 0:
            self.timer += self.INTERVAL
            point = player.body.get_pos() if self.carried else self.root.get_pos()
            self.beacon.set_pos(*point.xy, 0.38)
            self.audio.play("gift_pulse", self.beacon)
            self.noise.emit_noise(point, 16, kind="gift")
        elif self.carried:
            self.beacon.set_pos(*player.body.get_pos().xy, 0.38)

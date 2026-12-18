from panda3d.core import Point3


class Hiding:
    def __init__(self, root):
        self.root = root
        self.zones = []
        self.pockets = ()

    def snow_at(self, position):
        x,y,z = position
        if abs(z)<.05:
            for cx,cy in self.pockets:
                if (x-cx)**2 + ((y-cy)*1.18)**2 <= 1:
                    return cx,cy

    def add(self, anchor, kind, size):
        inset = 0.06 if kind == "wardrobe" else 0
        self.zones.append((anchor, size["width"] / 2 - inset, size["depth"] / 2 - inset))

    def zone_at(self, position):
        point = Point3(*position)
        for index, (anchor, width, depth) in enumerate(self.zones):
            x, y, z = anchor.get_relative_point(self.root, point)
            if abs(x) <= width and abs(y) <= depth and abs(z) < 0.05:
                return index
        return self.snow_at(position)

    def is_hidden(self, position, *, crouched, flashlight_on):
        return crouched and not flashlight_on and self.zone_at(position) is not None


class NoiseEvent(tuple):
    """A point and radius, with an optional cue for enemy behavior."""

    def __new__(cls, point, radius, kind):
        event = super().__new__(cls, (point, radius))
        event.kind = kind
        return event


class Noise:
    def __init__(self):
        self.events = []
        self.mask = 1

    def traversal(self, dt, player, hazards, audio):
        if player.scrape or player.landed:
            audio.play("slide_scrape" if player.scrape else "vault_thud")
            self.emit_noise(player.body.get_pos(), player.character.modify_noise_radius(9) if player.scrape else 8)
        hazards.update(dt, player, self, audio)

    def emit_noise(self, pos, radius, *, kind=None):
        if kind is None:
            radius *= self.mask
        if radius > 0:
            self.events.append(NoiseEvent((pos[0], pos[1]), radius, kind))

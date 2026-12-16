class Hiding:
    def __init__(self, spec):
        self.zones = []
        for zone in spec["hide_zones"]:
            furniture = spec["furniture_dimensions"][zone["type"]]
            self.zones.append(
                (
                    zone["x"],
                    zone["y"],
                    zone["z"],
                    zone.get("usable_width", furniture["width"]) / 2,
                    zone.get("usable_depth", furniture["depth"]) / 2,
                )
            )

    def zone_at(self, position):
        x, y, z = position
        for index, (cx, cy, cz, width, depth) in enumerate(self.zones):
            if abs(x - cx) <= width and abs(y - cy) <= depth and abs(z - cz) < 0.05:
                return index
        return None

    def is_hidden(self, position, *, crouched, flashlight_on):
        if not crouched or flashlight_on:
            return False
        return self.zone_at(position) is not None


class Noise:
    def __init__(self):
        self.events = []

    def traversal(self, dt, player, hazards, audio):
        if player.scrape or player.landed:
            audio.play("slide_scrape" if player.scrape else "vault_thud")
            self.emit_noise(player.body.get_pos(), 9 if player.scrape else 8)
        hazards.update(dt, player, self, audio)

    def emit_noise(self, pos, radius):
        if radius > 0:
            self.events.append(((pos[0], pos[1]), radius))

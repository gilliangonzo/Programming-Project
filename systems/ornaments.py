from math import ceil, cos, dist, sin

from panda3d.core import Vec3

from graphics.geometry import oval, rod, surface
from systems.navigation import clear_view


class Ornaments:
    def __init__(self, floor, noise, audio):
        self.floor, self.noise, self.audio = floor, noise, audio
        glass = surface(
            "Ruby", (0.72, 0.014, 0.034), 0.15, metallic=0.58, emission=(0.23, 0.004, 0.009)
        )
        gold = surface("Gilt", (0.67, 0.35, 0.04), 0.23, metallic=0.72)
        shine = surface("Glint", (0.96, 0.78, 0.44), 0.18, emission=(1, 0.67, 0.35))
        template = floor.root.attach_new_node("bauble")
        if not floor.place_model("ornament", 0, 0, -0.092, parent=template):
            oval(template, (0, 0, 0), (0.092,) * 3, glass, 16)
            rod(template, (0, 0, 0.08), (0, 0, 0.114), 0.03, gold)
            rod(template, (0, 0, -0.008), (0, 0, 0.008), 0.094, gold, n=20)
            oval(template, (-0.054, 0.054, 0.05), (0.012,) * 3, shine)
            template.flatten_strong()
        self.items = []
        for pos in floor.spec["ornaments"]:
            item = template.copy_to(floor.root)
            item.set_pos(*pos)
            self.items.append(item)
        self.pool = []
        for _ in range(2):
            ball = template.copy_to(floor.root)
            shards = [
                rod(
                    floor.root,
                    (0, 0, 0),
                    (0.018, 0.021, 0.051),
                    0.014,
                    glass if i % 3 else shine,
                    0,
                    3,
                )
                for i in range(12)
            ]
            self.pool.append((ball, shards))
        template.remove_node()
        self.reset()

    def reset(self):
        self.held = 0
        self.flights = {}
        self.powered = set()
        self.bursts = {}
        for item in self.items:
            item.show()
        for ball, shards in self.pool:
            ball.hide()
            for shard in shards:
                shard.hide()

    def nearby(self, player):
        if self.held >= 2:
            return None
        eye = player.view.get_pos(self.floor.root)
        return next(
            (
                p
                for p in self.items
                if not p.is_hidden()
                and dist(eye.xy, p.get_pos().xy) < 1.23
                and clear_view(self.floor.collision.bounds, eye, p.get_pos())
            ),
            None,
        )

    def take(self, item):
        item.hide()
        self.held += 1
        self.audio.play("task_tick")

    def toss(self, player):
        if not self.held:
            return
        for i, (ball, _) in enumerate(self.pool):
            if i in self.flights or i in self.bursts:
                continue
            self.held -= 1
            ball.set_pos(player.view.get_pos(self.floor.root))
            ball.show()
            if player.power_pitch:
                self.powered.add(i)
                player.power_pitch = False
            self.flights[i] = player.view.get_quat(self.floor.root).get_forward() * player.character.modify_throw_speed(12 if i in self.powered else 8) + Vec3(
                0, 0, 2
            )
            break

    def update(self, dt, enemies=()):
        for i, (origin, age) in list(self.bursts.items()):
            age += dt
            for j, shard in enumerate(self.pool[i][1]):
                if age > 0.42:
                    shard.hide()
                else:
                    shard.show()
                    pos = origin + Vec3(cos(j * 2.4), sin(j * 2.4), 1 + j % 4 * 0.46) * age
                    pos.z = max(0.015, pos.z - 4.9 * age * age)
                    shard.set_pos(pos)
                    shard.set_hpr(j * 31, age * 670, j * 54)
            if age > 0.42:
                del self.bursts[i]
            else:
                self.bursts[i] = (origin, age)
        for i, v in list(self.flights.items()):
            ball = self.pool[i][0]
            steps = max(1, ceil(dt * v.length() / 0.055))
            for _ in range(steps):
                h = dt / steps
                v.z -= 9.81 * h
                pos = ball.get_pos() + v * h
                if (
                    self.floor.collision.blocked(pos.x, pos.y, pos.z - 0.085, 0.17, 0.085)
                    or pos.z < 0
                ):
                    ball.hide()
                    self.audio.play("ornament_shatter", ball)
                    powered = i in self.powered
                    self.powered.discard(i)
                    self.noise.emit_noise(ball.get_pos(), 22 if powered else 14, kind="ornament")
                    if powered:
                        self.audio.play("sabotage_zap", ball, volume=.55)
                        for enemy in enemies:
                            if (enemy.kind == "gingerbread_henchman"
                                    and dist(ball.get_pos().xy, enemy.node.get_pos().xy) <= 3.5):
                                enemy.stun = max(enemy.stun, 1.8)
                    self.bursts[i] = (ball.get_pos(), 0)
                    del self.flights[i]
                    break
                ball.set_pos(pos)

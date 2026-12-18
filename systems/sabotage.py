"""Reusable fairy-light fixtures and effects. Door sensors never change collision."""

from math import cos, dist, sin

from panda3d.core import PointLight, TransparencyAttrib, Vec3

from graphics.geometry import oval, rod, surface, turn
from systems.navigation import clear_view

COPPER = surface("Copper", (0.68, 0.24, 0.06), 0.29, metallic=0.69)
ICE = surface("Ice", (0.5, 0.8, 1), 0.23, emission=(1.5, 3, 5))
MIST = surface("Ash", (0.26, 0.28, 0.34), 1)


class Door:
    def __init__(self, root, data, width):
        self.center = data["x"], data["y"]
        self.axis = int(data["orientation"] == "east-west")
        self.half = width / 2
        self.node = root.attach_new_node(data["id"])
        self.node.set_pos(*self.center, 1.15)
        self.node.set_h(90 if self.axis else 0)
        rod(self.node, (0, -self.half, 0), (0, self.half, 0), 0.009, COPPER)
        self.bulbs = self.node.attach_new_node("lights")
        for i in range(-4, 5):
            oval(self.bulbs, (0, i * width / 10, -0.019), (0.018, 0.018, 0.033), ICE, 6)
        self.bulbs.flatten_strong()
        self.node.hide()

    def touches(self, pos, radius):
        a = self.axis
        return (
            abs(pos[a] - self.center[a]) <= radius
            and abs(pos[1 - a] - self.center[1 - a]) <= self.half
        )


class Sabotage:
    def __init__(self, game, noise, audio):
        self.game = game
        self.noise, self.audio = noise, audio
        self.floor = game.floor
        root = self.floor.root.attach_new_node("fairy lights")
        spec = self.floor.spec
        self.doors = [Door(root, d, spec["doorway_size"]["width"]) for d in spec["doorways"]]
        self.portable = [Door(root, {"id": "portable", "x": 0, "y": 0,
                                     "orientation": "north-south"}, 1.3) for _ in range(3)]
        self.kits = []
        for x, y, z in spec["wire_kits"]:
            kit = root.attach_new_node("copper spool")
            for i in range(5):
                turn(
                    kit,
                    (0, 0, 0.022 * i),
                    [(0, 0.089), (0.011, 0.124), (0.022, 0.089), (0, 0.089)],
                    COPPER,
                    16,
                )
            rod(kit, (0, 0, 0), (0.12, 0.02, 0.16), 0.008, COPPER)
            oval(kit, (0.12, 0.02, 0.16), (0.044, 0.044, 0.06), ICE)
            kit.flatten_strong()
            kit.set_pos(x, y, z)
            self.kits.append(kit)
        self.flash = game.render.attach_new_node(PointLight("discharge"))
        self.flash.node().set_attenuation((1, 0.7, 2))
        self.scene = game.render
        self.sparks = []
        for i in range(20):
            spark = rod(root, (0, 0, 0), (0, 0, 0.089), 0.009, ICE, 0, 3)
            self.sparks.append((spark, Vec3(2 * cos(i * 2.4), 2 * sin(i * 2.4), i % 6 - 0.9)))
        self.smoke = [oval(root, (0, 0, 0), (0.08,) * 3, MIST, 7) for _ in range(4)]
        for puff in self.smoke:
            puff.set_transparency(TransparencyAttrib.M_alpha)
            puff.set_depth_write(False)
        self.wood = surface("Splinter", (0.61, 0.29, 0.105), 0.86)[0]
        self.limit = 12
        self.reset()

    def reset(self):
        self.held = self.count = self.progress = 0
        self.target = None
        self.armed = set()
        self.age = 2
        self.wooden = False
        self.scene.clear_light(self.flash)
        self.game.lighting.reserve(0)
        self.flash.node().set_color((0, 0, 0, 1))
        for door in self.doors + self.portable:
            door.node.hide()
        for kit in self.kits:
            kit.show()
        for spark, _ in self.sparks:
            spark.set_material(ICE[0], 1)
            spark.set_scale(1)
            spark.hide()
        for puff in self.smoke:
            puff.hide()

    def quick_wire(self, player):
        wire = next((d for d in self.portable if d not in self.armed), None)
        if not self.held or wire is None:
            return False
        pos = player.body.get_pos()
        forward = player.body.get_quat().get_forward()
        center = pos + forward * 1.15
        axis = int(abs(forward.y) > abs(forward.x))
        if not clear_view(self.floor.collision.bounds, (*pos.xy, 1), (*center.xy, 1)):
            return False
        for offset in (-.57, 0, .57):
            end = list(center.xy)
            end[1 - axis] += offset
            if self.floor.collision.blocked(*end, 0, 1.2, .05):
                return False
        wire.axis = axis
        wire.center = tuple(center.xy)
        wire.node.set_pos(*wire.center, 1.15)
        wire.node.set_h(90 if axis else 0)
        wire.node.show()
        wire.bulbs.show()
        wire.clear = True
        self.armed.add(wire)
        self.held -= 1
        self.progress = 0
        self.audio.play("sabotage_arm", wire.node)
        return True

    def interact(self, player, dt, held, pressed):
        pos = player.body.get_pos()
        door = next(
            (d for d in self.doors if self.held and d not in self.armed and d.touches(pos, 1.15)),
            None,
        )
        if door != self.target or not held:
            self.progress = 0
        self.target = door
        if door:
            if held:
                self.progress += dt
                if self.progress >= 1.2 - 1e-8:
                    self.held -= 1
                    self.armed.add(door)
                    door.node.show()
                    door.bulbs.show()
                    door.clear = not door.touches(pos, 0.22)
                    self.noise.emit_noise(door.center, 4)
                    self.audio.play("sabotage_arm", door.node)
                    self.progress = 0
                    return ""
            return "[E] RIG FAIRY-LIGHT SNARE"
        if self.held < 2:
            for kit in self.kits:
                if (
                    not kit.is_hidden()
                    and dist(pos.xy, kit.get_pos().xy) < 1.18
                    and clear_view(
                        self.floor.collision.bounds,
                        player.view.get_pos(self.floor.root),
                        kit.get_pos(),
                    )
                ):
                    if pressed:
                        kit.hide()
                        self.held += 1
                        self.audio.play("task_tick")
                    return "[E] TAKE WIRE KIT"
        return ""

    def splinters(self, center):
        self.scene.clear_light(self.flash)
        self.game.lighting.reserve(0)
        self.flash.set_pos(*center, 1.2)
        self.wooden = True
        self.age = 0
        for spark, _ in self.sparks:
            spark.set_material(self.wood, 1)
            spark.set_scale(1.4, 0.75, 2.3)

    def update(self, dt, player, t):
        for door in tuple(self.armed):
            door.bulbs.set_scale(
                1 + 0.09 * sin(31 * t) + 0.055 * sin(7 * t), 1, 1 + 0.16 * sin(17 * t)
            )
            if sin(11 * t) + sin(23 * t) > 1.92:
                door.bulbs.hide()
            else:
                door.bulbs.show()
            if not door.touches(player.body.get_pos(), 0.22):
                door.clear = True
            elif door.clear and not player.crouched:
                self.armed.remove(door)
                door.node.hide()
                self.audio.play("sabotage_zap", door.node)
                self.noise.emit_noise(door.center, 10)
        if self.age >= 1:
            return
        self.age = min(1, self.age + dt)
        a = self.age
        origin = self.flash.get_pos()
        energy = max(0, 1 - a / 0.18) ** 2
        if a >= 0.18 and self.scene.has_light(self.flash):
            self.scene.clear_light(self.flash)
            self.game.lighting.reserve(0)
        self.flash.node().set_color((9 * energy, 14 * energy, 19 * energy, 1))
        for i, (spark, v) in enumerate(self.sparks):
            if i >= self.limit or a > 0.45:
                spark.hide()
            else:
                spark.show()
                spark.set_pos(origin + v * a + Vec3(0, 0, -5 * a * a))
                spark.set_hpr(i * 66, 650 * a + i * 27, 0)
        for i, puff in enumerate(self.smoke):
            if a >= 1:
                puff.hide()
            else:
                puff.show()
                puff.set_pos(
                    origin + Vec3(0.11 * sin(i * 7 + a), 0.08 * cos(i * 3), a * 0.53 + i * 0.05)
                )
                puff.set_scale(0.05 + 0.13 * a)
                puff.set_alpha_scale(0.31 * (1 - a))

    def trigger(self, enemy):
        if enemy.stun:
            return False
        for door in tuple(self.armed):
            if door.touches(enemy.node.get_pos(), enemy.radius):
                self.armed.remove(door)
                door.node.hide()
                self.count += 1
                enemy.shock()
                if self.wooden:
                    for spark, _ in self.sparks:
                        spark.set_material(ICE[0], 1)
                        spark.set_scale(1)
                    self.wooden = False
                self.age = 0
                self.game.lighting.reserve(1)
                self.scene.set_light(self.flash)
                self.flash.set_pos(*door.center, 1.15)
                self.flash.node().set_color((9, 14, 19, 1))
                self.audio.play("sabotage_zap", door.node)
                distance = (self.game.player.body.get_pos().xy - self.flash.get_pos().xy).length()
                self.game.round.impact(max(.23, .78 - .055 * distance))
                return True
        return False

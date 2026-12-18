"""A single timeline owns the arrival camera, guest and borrowed boss."""

from math import sin

from panda3d.core import PointLight, Vec3

from entities.player import smooth
from world.winter import ground


class Arrival:
    duration = 6

    def __init__(self, game):
        self.game = game
        self.stage = None

    def start(self):
        g = self.game
        self.stage = g.floor.root.attach_new_node("arrival")
        g.yard.root.reparent_to(g.floor.root)
        self.guest = g.player.character.load_or_build_model(g.loader)
        self.guest.reparent_to(g.yard.root)
        self.guest.set_h(90)
        self.limbs = [(self.guest.find(f"**/{part}{side}"), side * amount)
                      for part, amount in (("arm", 22), ("foot", -26)) for side in (-1, 1)]
        self.light = self.stage.attach_new_node(PointLight("gallery silhouette"))
        self.light.set_pos(14, 20, 1.6)
        self.light.node().set_attenuation((1, .35, .19))
        g.render.set_light(self.light)
        self.hinge = self.stage.attach_new_node("arrival hinge")
        self.hinge.set_pos(8, 1.32, 0)
        self.closed = g.floor.exit_panel.get_transform()
        g.floor.exit_panel.wrt_reparent_to(self.hinge)
        self.porch = self.stage.attach_new_node(PointLight("arrival welcome"))
        self.porch.set_pos(6.5, 2, 2.44)
        self.porch.node().set_color((6, 2.8, .84, 1))
        self.porch.node().set_attenuation((1, .58, .4))
        g.floor.exit_panel.set_light(self.porch, 5)
        self.boss = g.round.yob.node
        self.pose = self.boss.get_transform()
        self.elapsed = 0
        self.lit = g.lighting.flashlight_on
        if self.lit:
            g.lighting.toggle_flashlight()
        g.round.audio.play("night_wind", volume=.38)
        self.update(0)

    def update(self, dt):
        g = self.game
        previous = self.elapsed
        self.elapsed += dt
        t = self.elapsed
        if t >= self.duration - 1e-8:
            self.stop()
            g.transition("PLAYING")
            return
        g.yard.update(t)
        g.lighting.update(dt, 0)
        for beat, sound, gain in ((2.4, "door_creak", .72), (3.8, "door_slam", .92),
                                  (3.94, "sabotage_arm", .42), (4.39, "distant_sleigh", .51)):
            if previous < beat <= t:
                g.round.audio.play(sound, volume=gain)
        opening = smooth((t - 2.4) / .48) - smooth((t - 3.62) / .18)
        self.hinge.set_h(-98 * opening)
        x = .35 + t * 2.46
        self.guest.set_pos(x, 2, ground(x, 2) + .034 * abs(sin(10 * t)))
        for limb, amplitude in self.limbs:
            if limb:
                limb.set_p(amplitude * sin(t * 10))
        if t >= 3.27:
            self.guest.hide()
        elif t > 3.14:
            self.guest.set_transparency(True)
            self.guest.set_alpha_scale(1 - smooth((t - 3.14) / .13))
        # Overtake the guest through the open leaf, then turn north into the gallery.
        follow = Vec3(x - 3.7, 2 + 1.33 * (1 - smooth((t - 1.6) / 1.3)), 1.68)
        through = smooth((t - 2.73) / .91)
        camera = follow + (Vec3(9.3, 2, 1.61) - follow) * through
        pan = smooth((t - 3.64) / .84)
        camera += (Vec3(14, 3.74, 1.48) - camera) * pan
        push = smooth((t - 5.4) / .6)
        camera += (g.player.view.get_pos(g.floor.root) - camera) * push
        kick = max(0, 1 - abs(t - 3.84) / .12) * sin(83*t)
        g.camera.set_pos(g.floor.root, camera)
        heading = (-107 + 17*smooth((t - 1.6) / 1.3)) * (1-pan)
        g.camera.set_hpr(g.floor.root, heading, -16*(1-through) + kick, kick*.7)
        g.camLens.set_fov(68 + (g.player.fov - 68) * push)
        tease = smooth((t - 4.29) / .32) - smooth((t - 4.99) / .38)
        self.light.node().set_color((2*tease, 3*tease, 5*tease, 1))
        if 4.36 < t < 5.35:
            self.boss.show()
            self.boss.set_color_scale(.055, .055, .076, 1)
            self.boss.set_pos_hpr(12.2 + 3.6*smooth((t-4.36)/.99), 17.8, 0, -90, 0, 0)
        else:
            self.boss.hide()
        g.menus.veil.set_color(0, 0, 0, max(1-smooth(t/.38), .51*(1-smooth(abs(t-4.55)/.071))))
        g.menus.objective.node().set_text(f"Welcome, {g.player.character.name}.  Checkout was yesterday.")
        g.menus.objective.set_alpha_scale(smooth((t-3.62)/.18) * (1-smooth((t-5.23)/.42)))

    def stop(self):
        if not self.stage:
            return
        g = self.game
        self.boss.hide()
        self.boss.clear_color_scale()
        self.boss.set_transform(self.pose)
        g.floor.exit_panel.clear_light(self.porch)
        self.porch = None
        g.floor.exit_panel.reparent_to(g.floor.root)
        g.floor.exit_panel.set_transform(self.closed)
        g.render.clear_light(self.light)
        g.yard.root.detach_node()
        self.guest.remove_node()
        self.stage.remove_node()
        self.stage = self.guest = self.hinge = self.light = self.limbs = None
        for sound in ("night_wind", "door_creak", "door_slam", "sabotage_arm", "distant_sleigh"):
            g.round.audio.stop(sound)
        g.camera.clear_transform()
        g.camLens.set_fov(g.player.fov)
        if g.lighting.flashlight_on != self.lit:
            g.lighting.toggle_flashlight()
        g.lighting.reset_atmosphere()
        g.lighting.update(0, 0)

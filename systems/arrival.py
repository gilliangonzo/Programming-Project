"""A single timeline owns the arrival camera, guest and borrowed boss."""

from math import sin

from panda3d.core import PointLight, Vec3

from entities.player import smooth
from world.winter import ground


class Arrival:
    duration = 12.5

    def __init__(self, game):
        self.game = game
        self.stage = None

    def start(self):
        g = self.game
        self.stage = g.render.attach_new_node("arrival")
        g.house.root.hide()
        g.yard.root.reparent_to(g.render)
        self.guest = g.player.character.load_or_build_model(g.loader)
        self.guest.reparent_to(g.yard.root)
        self.guest.set_h(90)
        self.guest.set_color_scale(2,2,2,1)
        self.limbs = [(self.guest.find(f"**/{part}{side}"), side * amount)
                      for part, amount in (("arm", 22), ("foot", -26)) for side in (-1, 1)]
        self.light = self.stage.attach_new_node(PointLight("gallery silhouette"))
        self.light.set_pos(14, 20, 1.6)
        self.light.node().set_attenuation((1, .35, .19))
        g.floor.root.set_light(self.light, 5)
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
        g.lighting.reserve(2)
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
        if t >= 5.65:
            g.yard.root.detach_node()
            g.house.root.show()
        else:
            g.yard.update(t)
        g.lighting.update(dt, 0)
        for beat, sound, gain in ((3.8,"door_creak",.72),(6.42,"door_slam",.92),
                                  (6.66,"sabotage_arm",.48),(8.4,"distant_sleigh",.43),
                                  (9.7,"house_creak",.38)):
            if previous < beat <= t:
                g.round.audio.play(sound, volume=gain)
        if t<5.6 and int(t*2.1)>int(previous*2.1):
            g.round.audio.play("snow_step" if t<3.8 else "footstep_wood", volume=.35)
        opening = smooth((t - 3.8) / .97) - smooth((t - 6.07) / .35)
        self.hinge.set_h(-98 * opening)
        x = .35 + t * 1.47
        self.guest.set_pos(x, 2, ground(x, 2) + .034 * abs(sin(6.6 * t)))
        for limb, amplitude in self.limbs:
            if limb:
                limb.set_p(amplitude * sin(t * 6.6))
        if t >= 5.52:
            self.guest.hide()
        elif t > 5.29:
            self.guest.set_transparency(True)
            self.guest.set_alpha_scale(1 - smooth((t - 5.29) / .23))
        # Overtake the guest through the open leaf, then turn north into the gallery.
        follow = Vec3(x - 3.7, 2 + 1.33 * (1 - smooth((t - 2.65) / 2.15)), 1.36)
        through = smooth((t - 4.66) / 1.57)
        camera = follow + (Vec3(9.3, 2, 1.61) - follow) * through
        pan = smooth((t - 6.8) / 1.66)
        camera += (Vec3(14, 3.74, 1.48) - camera) * pan
        push = smooth((t - 10.5) / 2)
        camera += (g.player.view.get_pos(g.floor.root) - camera) * push
        kick = max(0, 1 - abs(t - 6.46) / .12) * sin(83*t)
        g.camera.set_pos(g.floor.root, camera)
        heading = (-107 + 17*smooth((t - 2.65) / 2.15)) * (1-pan)
        g.camera.set_hpr(g.floor.root, heading, -11*(1-through) + kick, kick*.7)
        g.camLens.set_fov(68 + (g.player.fov - 68) * push)
        tease = smooth((t-7.63)/.8) - smooth((t-10)/.5)
        self.light.node().set_color((2*tease,3*tease,5*tease,1))
        for i,node in enumerate(g.lighting.nearest):
            if t>7.1+i*.61:
                node.node().set_color((0,0,0,1))
        if 8 < t < 10.5:
            self.boss.show()
            self.boss.set_color_scale(.04,.04,.06,1)
            crossing = smooth((t-8)/.48) + smooth((t-9.98)/.52)
            self.boss.set_pos_hpr(12.18+1.82*crossing,17.8,0,180,0,0)
            if g.round.yob.visual:
                g.round.yob.visual.update(dt,"chase",0,t,.1,1)
        else:
            self.boss.hide()
        g.menus.veil.set_color(0,0,0,1-smooth(t/.72))
        guest = g.player.character
        if t < 3.8:
            line = f"{guest.name}, {guest.role}. Our friend's last text led us to the Vance estate."
        elif t < 7.5:
            line = "That bolt slid home from outside. We're locked in."
        else:
            line = "Three circuits feed the front lock. Restore power to get out."
        g.menus.caption(line, smooth(t/.42)*(1-smooth((t-11.8)/.7)))
        if t>10.5:
            g.hud.live.show()
            g.hud.live.set_alpha_scale(push)

    def stop(self):
        if not self.stage:
            return
        g = self.game
        self.boss.hide()
        g.house.root.show()
        self.boss.clear_color_scale()
        self.boss.set_transform(self.pose)
        g.floor.exit_panel.clear_light(self.porch)
        self.porch = None
        g.floor.exit_panel.reparent_to(g.floor.root)
        g.floor.exit_panel.set_transform(self.closed)
        g.floor.root.clear_light(self.light)
        g.hud.live.clear_color_scale()
        if g.round.yob.visual:
            g.round.yob.visual.reset()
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
        g.lighting.reserve(0)
        g.lighting.reset_atmosphere()
        g.lighting.update(0, 0)

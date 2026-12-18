"""The front-door escape runs on its own clock after the round is scored."""

from math import atan2, degrees, sin

from panda3d.core import BitMask32, CardMaker, PointLight, Vec3, Vec4

from entities.player import smooth
from graphics.atmosphere import soft_card


class Escape:
    DURATION = 1.5

    def __init__(self, game):
        self.game = game
        self.stage = None

    def start(self):
        g = self.game
        floor = g.floor
        leaf = floor.exit_panel
        door = next(d for d in floor.spec["doorways"] if d.get("starts_locked"))
        room = next(room for room in floor.spec["rooms"] if room["id"] == door["connects"][0])
        center = leaf.get_pos(floor.root)
        axis = int(door["orientation"] != "north-south")
        inward = 1 if room["xy"[axis]] >= center[axis] else -1
        out = Vec3(0, 0, 0)
        out[axis] = -inward
        heading = -degrees(atan2(out.x, out.y))
        self.elapsed = 0
        self.start_pos = g.camera.get_pos(floor.root)
        self.start_hpr = g.camera.get_hpr(floor.root)
        self.start_fov = g.camLens.get_hfov()
        self.threshold = center + Vec3(0, 0, 1.51)
        self.out, self.heading = out, heading
        self.closed_pose = leaf.get_transform()
        self.stage = floor.root.attach_new_node("escape-stage")
        self.stage.set_pos(center)
        self.stage.set_h(heading)
        self.hinge = self.stage.attach_new_node("front-door-hinge")
        self.hinge.set_x(-floor.spec["doorway_size"]["width"] * .47)
        leaf.wrt_reparent_to(self.hinge)
        leaf.show()
        self.cold_light = self.stage.attach_new_node(PointLight("porch light"))
        self.cold_light.set_pos(.35, .14, 2.22)
        self.cold_light.node().set_attenuation((1, .65, 1.1))
        g.render.set_light(self.cold_light)

        exterior = self.stage.attach_new_node("snowy-exterior")
        exterior.set_y(4)
        exterior.hide(BitMask32.bit(2))
        backdrop = CardMaker("winter sky")
        backdrop.set_frame(-12, 12, -6, 12)
        sky = exterior.attach_new_node(backdrop.generate())
        sky.set_y(3)
        sky.set_shader_off(2)
        sky.set_color(.081, .127, .195, 1)
        for i in range(4):
            haze = soft_card(exterior, "drifting winter haze", (.32, .46, .60, .48), unlit=True)
            haze.set_pos((i - 1.5) * 1.1, -.65 + i * .42, .39 + i * .33)
            haze.set_scale(3.7, 1, 1.2)
        cover = CardMaker("snow-covered ground")
        cover.set_frame(-12, 12, -3.85, 12)
        floor_snow = exterior.attach_new_node(cover.generate())
        floor_snow.set_p(-90)
        floor_snow.set_shader_off(2)
        floor_snow.set_color(.22, .30, .41, 1)
        self.snow = g.winter.snow.copy_to(exterior)
        self.snow.set_pos(0, -.4, 0)
        self.snow.set_scale(.83, .73, .95)

        self.fog_color = Vec4(g.lighting.fog.get_color())
        self.fog_density = g.lighting.fog.get_exp_density()
        if g.round.yob.visual:
            g.round.yob.visual.freeze(True)
        g.round.audio.stop("heartbeat")
        g.round.audio.stop("ambience_drone")
        g.round.audio.play("night_wind", volume=.55)
        g.transition("ESCAPING")
        self.update(0)

    def update(self, dt):
        g = self.game
        self.elapsed += dt
        t = self.elapsed
        if t >= self.DURATION - 1e-8:
            self.stop()
            g.round.result(True)
            return
        open_amount = smooth((t - .13) / .55)
        self.hinge.set_h(107 * open_amount)
        self.cold_light.node().set_color((.8 * open_amount, 1.32 * open_amount, 2.2 * open_amount, 1))
        align = smooth(t / .22)
        forward = smooth((t - .45) / 1.03)
        approach = self.threshold - self.out * 1.45
        position = self.start_pos + (approach - self.start_pos) * align + self.out * (4.55 * forward)
        position.z += .043 * sin(t * 19) * sin(forward * 3.14159)
        heading, pitch, roll = self.start_hpr
        delta = (self.heading - heading + 180) % 360 - 180
        g.camera.set_pos(g.floor.root, position)
        g.camera.set_hpr(g.floor.root, heading + delta * align, pitch * (1 - align) - 3 * forward,
                         roll * (1 - align))
        g.camLens.set_fov(self.start_fov + 8 * forward)
        fog = smooth((t - .44) / .84)
        g.lighting.fog.set_color(self.fog_color + (Vec4(.18, .28, .42, 1) - self.fog_color) * fog)
        g.lighting.fog.set_exp_density(self.fog_density + .094 * fog)
        self.snow.set_shader_input("time", t * 2.8)
        g.menus.veil.set_color(.13, .21, .32, .69 * smooth((t - 1.08) / .42))

    def stop(self):
        if not self.stage:
            return
        g = self.game
        leaf = g.floor.exit_panel
        leaf.reparent_to(g.floor.root)
        leaf.set_transform(self.closed_pose)
        leaf.hide()
        g.render.clear_light(self.cold_light)
        self.stage.remove_node()
        self.stage = self.hinge = self.snow = self.cold_light = None
        g.lighting.fog.set_color(self.fog_color)
        g.lighting.fog.set_exp_density(self.fog_density)
        g.camera.clear_transform()
        g.camLens.set_fov(g.player.fov)

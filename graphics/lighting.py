from math import sin

import simplepbr
from panda3d.core import AmbientLight, Fog, PerspectiveLens, PointLight, Spotlight


class Lighting:
    def __init__(self, base, player, props):
        self.scene = base.render
        self.player = player
        # ButtonThrower can include modifiers when the window regains focus.
        for prefix in ("", "shift-", "caps_lock-", "shift-caps_lock-", "caps_lock-shift-"):
            for key in ("f", "F"):
                base.accept(prefix + key, base.toggle_flashlight)
        self.pipeline = simplepbr.init(
            enable_shadows=True, enable_fog=True, exposure=.15, max_lights=6,
        )
        base.set_background_color(.024, .032, .046)
        fog = Fog("Cold haze")
        fog.set_color(.027, .038, .054)
        fog.set_exp_density(.085)
        self.scene.set_fog(fog)

        ambient = AmbientLight("Cold ambient")
        ambient.set_color((.044, .058, .085, 1))
        self.scene.set_light(self.scene.attach_new_node(ambient))

        spot = Spotlight("Flashlight")
        lens = PerspectiveLens()
        lens.set_fov(52)
        lens.set_near_far(.25, 22.0)
        spot.set_lens(lens)
        spot.set_color((18, 16, 13, 1))
        spot.set_attenuation((1, .045, .035))
        spot.set_exponent(6)
        spot.set_shadow_caster(True, 1024, 1024)
        self.flashlight = player.view.attach_new_node(spot)
        self.flashlight.set_pos(.13, .11, -.09)
        player.flashlight_on = True
        self.scene.set_light(self.flashlight)

        self.warm_lights = []
        for name, offset_y, height, rgb, phase in (
            ("oven", .49, .82, (.72, .23, .075), .4),
            ("christmas_tree", -.57, 1.23, (.54, .23, .083), 2.8),
        ):
            prop = next(item for item in props if item["id"] == name)
            light = PointLight(name + "-glow")
            light.set_attenuation((1, .72, .97))
            path = self.scene.attach_new_node(light)
            path.set_pos(prop["x"], prop["y"] + offset_y, prop["z"] + height)
            self.scene.set_light(path)
            self.warm_lights.append((light, rgb, phase))
        self.elapsed = 0.0
        self.update(0, 0)

    @property
    def flashlight_on(self):
        return self.player.flashlight_on

    def toggle_flashlight(self):
        self.player.flashlight_on = not self.flashlight_on
        if self.flashlight_on:
            self.scene.set_light(self.flashlight)
        else:
            self.scene.clear_light(self.flashlight)

    def update(self, dt, motion):
        self.elapsed += dt
        t = self.elapsed
        self.flashlight.set_hpr(sin(t * 7) * 1.6 * motion, -2 + sin(t * 13) * .9 * motion, 0)
        for light, rgb, phase in self.warm_lights:
            flicker = .85 + .11 * sin(t * 8 + phase) + .08 * sin(t * 19 + 2 * phase)
            light.set_color((*(value * flicker for value in rgb), 1))

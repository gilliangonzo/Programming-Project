from math import sin

import simplepbr
from panda3d.core import (
    AmbientLight,
    BitMask32,
    ColorBlendAttrib,
    Fog,
    PerspectiveLens,
    PointLight,
    Shader,
    Spotlight,
    TransparencyAttrib,
)

from graphics.geometry import surface, turn

# Soften the silhouette at grazing angles and fade before the end cap.
MIST = Shader.make(
    Shader.SL_GLSL,
    """
#version 120
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
uniform mat3 p3d_NormalMatrix;
attribute vec4 p3d_Vertex;
attribute vec3 p3d_Normal;
attribute vec2 p3d_MultiTexCoord0;
varying vec3 viewPos, normal;
varying float along;
void main(){
    gl_Position=p3d_ModelViewProjectionMatrix*p3d_Vertex;
    viewPos=(p3d_ModelViewMatrix*p3d_Vertex).xyz;
    normal=p3d_NormalMatrix*p3d_Normal;
    along=p3d_MultiTexCoord0.y;
}
""",
    """
#version 120
uniform vec4 p3d_ColorScale;
uniform float distanceLimit;
varying vec3 viewPos, normal;
varying float along;
void main(){
    float rim=abs(dot(normalize(viewPos),normalize(normal)));
    float opacity=smoothstep(0.0,0.68,rim)*(1.0-smoothstep(0.04,1.0,along/distanceLimit));
    gl_FragColor=vec4(p3d_ColorScale.rgb,p3d_ColorScale.a*opacity);
}
""",
)


def beam(parent, pos, length, radius, alpha):
    obj = turn(parent, pos, [(0, 0.036), (length, radius)], surface("mist", (1, 1, 1), 1), 32)
    obj.set_p(180)
    obj.set_color_scale(1, 0.68, 0.34, alpha)
    obj.set_light_off()
    obj.set_shader(MIST, 2)
    obj.set_shader_input("distanceLimit", float(length))
    obj.set_depth_write(False)
    obj.set_two_sided(True)
    obj.set_transparency(TransparencyAttrib.M_alpha)
    obj.set_attrib(
        ColorBlendAttrib.make(
            ColorBlendAttrib.M_add, ColorBlendAttrib.O_incoming_alpha, ColorBlendAttrib.O_one
        )
    )
    obj.hide(BitMask32.bit(2))
    return obj


class Lighting:
    def __init__(self, base, player, props):
        self.scene = base.render
        self.player = player
        # ButtonThrower can include modifiers when the window regains focus.
        for prefix in ("", "shift-", "caps_lock-", "shift-caps_lock-", "caps_lock-shift-"):
            for key in ("f", "F"):
                base.accept(prefix + key, base.toggle_flashlight)
        self.pipeline = simplepbr.init(
            enable_shadows=True,
            enable_fog=True,
            exposure=0.72,
            max_lights=6,
            use_normal_maps=True,
            msaa_samples=base.preset[1],
        )
        base.set_background_color(0.010, 0.015, 0.024)
        fog = Fog("Cold haze")
        fog.set_color(0.010, 0.015, 0.024)
        fog.set_exp_density(0.053)
        self.scene.set_fog(fog)

        ambient = AmbientLight("Cold ambient")
        ambient.set_color((0.029, 0.035, 0.047, 1))
        self.scene.set_light(self.scene.attach_new_node(ambient))

        spot = Spotlight("Flashlight")
        lens = PerspectiveLens()
        lens.set_fov(52)
        lens.set_near_far(0.25, 22.0)
        spot.set_lens(lens)
        spot.set_color((12, 9.6, 6.7, 1))
        spot.set_attenuation((1, 0.18, 0.154))
        spot.set_exponent(6)
        spot.set_shadow_caster(True, 1024, 1024)
        spot.set_camera_mask(BitMask32.bit(2))
        self.flashlight = player.view.attach_new_node(spot)
        self.flashlight.set_pos(0.13, 0.11, -0.09)
        self.cone = beam(self.flashlight, (0, 0.18, 0), 5, 1.83, 0.009)
        self.cone.set_p(-90)
        self.decor = base.floor.decor
        lamps = base.floor.spec["lights"]
        self.down = beam(self.scene, (*lamps["pendant"], 2.46), 2.45, 1.22, 0.012)
        self.pantry = beam(self.scene, (*lamps["pantry"], 2.46), 2.45, 1.12, 0.005)
        self.stage = 0
        player.flashlight_on = True
        self.scene.set_light(self.flashlight)

        self.warm_lights = []
        self.light_paths = []
        for name, offset_y, height, rgb, phase in (
            ("hearth", 0, 0.77, (4, 0.86, 0.19), 0.7),
            ("oven", 0.49, 0.82, (4, 0.78, 0.14), 0.4),
            ("christmas_tree", -0.57, 1.23, (2.4, 0.18, 0.075), 2.8),
        ):
            prop = next(item for item in props if item["id"] == name)
            light = PointLight(name + "-glow")
            light.set_attenuation((1, 0.72, 0.97))
            path = self.scene.attach_new_node(light)
            path.set_pos(prop["x"], prop["y"] + offset_y, prop["z"] + height)
            self.light_paths.append(path)
            self.warm_lights.append((light, rgb, phase))

        exit_panel = base.floor.exit_panel
        security = self.scene.attach_new_node(PointLight("security"))
        security.set_pos(exit_panel.get_x() + 0.5, exit_panel.get_y(), 2.51)
        security.node().set_attenuation((1, 0.4, 0.68))
        self.light_paths.append(security)
        self.warm_lights.append((security.node(), (0.87, 0.025, 0.015), 1.5))
        for name, (x, y) in lamps.items():
            pos = (x, y, 2.39)
            color = (0.59, 0.69, 0.51) if name == "pantry" else (2.6, 1.28, 0.48)
            light = PointLight(name)
            light.set_attenuation((1, 0.4, 0.68))
            path = self.scene.attach_new_node(light)
            path.set_pos(*pos)
            self.light_paths.append(path)
            self.warm_lights.append((light, color, len(self.warm_lights)))
        self.nearest = set()
        self.last_position = None
        self.elapsed = 0.0
        self.update(0, 0)

    def quality(self, preset, lens):
        size, samples, far, _ = preset
        spot = self.flashlight.node()
        if spot.get_shadow_buffer_size()[0] != size:
            spot.set_shadow_caster(True, size, size)
        self.pipeline.msaa_samples = samples
        lens.set_far(far)
        self.pantry.hide() if not samples else self.pantry.show()

    @property
    def flashlight_on(self):
        return self.player.flashlight_on

    def toggle_flashlight(self):
        self.player.flashlight_on = not self.flashlight_on
        if self.flashlight_on:
            self.cone.show()
            self.scene.set_light(self.flashlight)
        else:
            self.cone.hide()
            self.scene.clear_light(self.flashlight)

    def update(self, dt, motion):
        pos = self.player.body.get_pos()
        if self.last_position is None or (pos - self.last_position).length_squared() > 0.25:
            self.last_position = pos
            nearest = set(
                sorted(self.light_paths, key=lambda n: (n.get_pos() - pos).length_squared())[:3]
            )
            for node in self.nearest - nearest:
                self.scene.clear_light(node)
            for node in nearest - self.nearest:
                self.scene.set_light(node)
            self.nearest = nearest
        self.elapsed += dt
        t = self.elapsed
        self.flashlight.set_hpr(sin(t * 7) * 1.6 * motion, -2 + sin(t * 13) * 0.9 * motion, 0)
        for light, rgb, phase in self.warm_lights:
            flicker = 0.85 + 0.11 * sin(t * 8 + phase) + 0.08 * sin(t * 19 + 2 * phase)
            if light.get_name() == "pendant":
                if sin(t * 4) + sin(t * 13) > 1.79:
                    flicker *= 0.12
                self.decor.lamp.set_scale(0.065, 0.065, 0.106 * flicker)
                self.down.set_color_scale(1, 0.66, 0.32, 0.012 * flicker)
            if self.stage == 3:
                rgb = (0.08, 2, 0.28) if light.get_name() == "security" else (1.8, 0.034, 0.018)
            light.set_color((*(value * flicker for value in rgb), 1))

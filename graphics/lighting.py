from math import sin
from random import Random

import simplepbr
from panda3d.core import (
    AmbientLight,
    BitMask32,
    ColorBlendAttrib,
    Fog,
    Geom,
    GeomNode,
    GeomPoints,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    PerspectiveLens,
    PointLight,
    Shader,
    ShaderAttrib,
    Spotlight,
    TransparencyAttrib,
)

from graphics.geometry import surface, turn

DUST_SHADER = Shader.make(
    Shader.SL_GLSL,
    """
#version 120
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform vec3 beamOrigin;
uniform vec3 beamForward;
uniform float elapsed;
attribute vec4 p3d_Vertex;
varying float visibility;
void main() {
    vec4 mote = p3d_Vertex;
    float phase = mote.x * 2.1 + mote.y * 0.9;
    mote.x += sin(elapsed * 0.48 + phase) * 0.16;
    mote.y += cos(elapsed * 0.34 + phase) * 0.14;
    mote.z += sin(elapsed * 0.65 + phase) * 0.13;
    vec3 delta = mote.xyz - beamOrigin;
    float distanceSquared = dot(delta, delta);
    float depth = dot(delta, beamForward);
    if (depth <= 0.0 || distanceSquared > 121.0 || depth * depth < 0.8464 * distanceSquared) {
        visibility = 0.0;
        gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
        return;
    }
    float distanceToBeam = sqrt(distanceSquared);
    float alignment = depth / max(0.01, distanceToBeam);
    visibility = 0.36 * smoothstep(0.92, 0.99, alignment)
        * smoothstep(0.35, 1.35, distanceToBeam)
        * (1.0 - smoothstep(4.0, 11.0, distanceToBeam));
    gl_Position = p3d_ModelViewProjectionMatrix * mote;
}
""",
    """
#version 120
varying float visibility;
void main() {
    if (visibility < 0.012) discard;
    gl_FragColor = vec4(0.86, 0.73, 0.54, visibility);
}
""",
)


def flashlight_dust(scene, floor):
    rng = Random(52)
    size = floor.spec["tile_size"]
    data = GeomVertexData("dust-motes", GeomVertexFormat.get_v3(), Geom.UH_static)
    positions = GeomVertexWriter(data, "vertex")
    points = GeomPoints(Geom.UH_static)
    for x, y in rng.sample(sorted(floor.tiles), min(60,len(floor.tiles))):
        positions.add_data3(
            (x + rng.random()) * size, (y + rng.random()) * size, rng.uniform(0.3, 2.3)
        )
        points.add_vertex(positions.get_write_row() - 1)
    points.close_primitive()
    geometry = Geom(data)
    geometry.add_primitive(points)
    node = GeomNode("flashlight-dust")
    node.add_geom(geometry)
    dust = scene.attach_new_node(node)
    dust.set_shader(DUST_SHADER)
    dust.set_render_mode_thickness(2)
    dust.set_transparency(TransparencyAttrib.M_alpha)
    dust.set_depth_write(False)
    dust.hide(BitMask32.bit(2))
    return dust


# Linear RGB at approximately 4100 K. Cosine of the outer core angle.
WARMTH = (1., .665, .395)
HOTSPOT = .953
HAZE_ALPHA = .029


def flashlight_shader(scene, hand):
    # simplepbr 0.13 only smooths the cutoff. Shape the existing shadowed light
    # before the BRDF, without projected textures or an extra shadow sampler.
    attrib = scene.get_attrib(ShaderAttrib)
    original = attrib.get_shader()
    fragment = original.get_text(Shader.ST_fragment)
    fragment = fragment.replace("exp(fog_distance * p3d_Fog.density)",
                                "exp(pow(fog_distance * p3d_Fog.density, 2.0))", 1)
    start = fragment.index("float shadowSpot =")
    end = fragment.index(";", start) + 1
    fragment = fragment[:start] + f"""
        float shadowSpot = 1.0;
        if (spotcutoff > SPOTSMOOTH) {{
            float spill = smoothstep(spotcutoff, .991, spotcos);
            float core = smoothstep({HOTSPOT}, 1.0, spotcos);
            shadowSpot = .29 * spill + .71 * core * core;
            if (shadowSpot < .0001) continue;
        }}
    """ + fragment[end:]
    # The perspective lamp loses depth precision with distance. Scale its
    # bias by projected depth while leaving the directional moon untouched.
    fragment = fragment.replace(
        "light_space_coords.z -= global_shadow_bias;",
        "light_space_coords.z -= global_shadow_bias * "
        "(shadowpos.w == 1. ? 1. : min(1., .16 / max(.01, shadowpos.w)));",
    )
    vertex = original.get_text(Shader.ST_vertex)
    scene.set_attrib(attrib.set_shader(Shader.make(Shader.SL_GLSL, vertex, fragment),
                                       attrib.get_shader_priority()))
    # A soft reflected strip of sky on camera-local curved metal, even in dark
    # interiors without an environment probe. Keep the scene's direct PBR lights.
    reflection = """
        vec3 reflected = reflect(-v, n);
        float strip = pow(max(0., dot(reflected, normalize(vec3(-.22,.72,-.65)))), 8.);
        float edge = pow(1.-n_dot_v, 3.);
        float fill = max(0., dot(n, normalize(vec3(-.5,.85,.23))));
        color.rgb += base_color.rgb * (.16 + .39 * fill) * (1.-.46*metallic);
        color.rgb += base_color.rgb * vec3(.34,.20,.09) * torchBounce * fill;
        color.rgb += metallic * vec3(.68,.81,1.) * (.23*strip + .084*edge);
    """
    local = fragment.replace("void main()", "uniform float torchBounce;\nvoid main()")
    local = local.replace("color.rgb += emission;", reflection+"\n    color.rgb += emission;")
    hand.set_shader_input("torchBounce", 0.)
    hand.set_shader(Shader.make(Shader.SL_GLSL, vertex, local), 1)


def wall_range(player):
    """Short eye ray against nearby world solids, using the movement broad phase."""
    view = player.view
    origin = view.get_pos(player.body.get_parent())
    direction = view.get_quat(player.body.get_parent()).get_forward()
    reach = 1.8
    cells = player.collision.cells
    # Each cell is padded by one metre. The midpoint cell covers this entire ray.
    mid = origin + direction*.9
    for box in cells.get((int(mid.x//4), int(mid.y//4)), ()):
        near, far = 0., reach
        for pos, slope, center, size in zip(origin, direction, box.center, box.size):
            d = center-pos
            if abs(slope) < .00001:
                if abs(d) > size*.5:
                    break
                continue
            t = d/slope
            radius = abs(size*.5/slope)
            near, far = max(near, t-radius), min(far, t+radius)
            if near > far:
                break
        else:
            reach = near
    return reach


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
uniform float mistTime;
varying vec3 viewPos, normal;
varying float along;
void main(){
    float rim=abs(dot(normalize(viewPos),normalize(normal)));
    float opacity=smoothstep(0.0,0.68,rim)*(1.0-smoothstep(0.04,1.0,along/distanceLimit));
    if (mistTime > 0.) {
        float eddy = sin(viewPos.x*6.+viewPos.y*4.+mistTime);
        opacity *= smoothstep(.0,.42,along) * (.94+.16*sin(4.*along+eddy-mistTime));
    }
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
    obj.set_shader_input("mistTime", 0.)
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
        self.base = base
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
            max_lights=4,
            use_normal_maps=True,
            msaa_samples=base.preset[1],
        )
        flashlight_shader(self.scene, player.hand.node)
        self.close = 0
        base.set_background_color(0.010, 0.015, 0.024)
        self.fog = Fog("Cold haze")
        self.fog.set_color(0.010, 0.015, 0.024)
        self.reset_atmosphere()

        ambient = AmbientLight("Cold ambient")
        ambient.set_color((0.029, 0.035, 0.047, 1))
        self.scene.set_light(self.scene.attach_new_node(ambient))

        spot = Spotlight("Flashlight")
        lens = PerspectiveLens()
        lens.set_fov(74)
        lens.set_near_far(.065, 26.)
        spot.set_lens(lens)
        spot.set_color((*(c*13 for c in WARMTH), 1))
        spot.set_attenuation((1.52, .17, .085))
        spot.set_exponent(30)
        spot.set_shadow_caster(True, 1024, 1024)
        spot.set_camera_mask(BitMask32.bit(2))
        self.flashlight = player.view.attach_new_node(spot)
        # The physical lamp sits behind the render-only lens. Do not illuminate
        # the hand through its own reflector or project wall shadows across it.
        player.hand.node.set_light_off(self.flashlight, 5)
        self.flashlight.set_pos(.119, .25, -.069)
        self.dust = flashlight_dust(self.scene, base.floor)
        self.cone = beam(self.flashlight, (0, .23, 0), 6, 1.62, HAZE_ALPHA)
        self.cone.set_p(-90)
        self.decor = base.floor.decor
        lamps = base.floor.spec["lights"]
        self.down = beam(base.floor.root, (*lamps["pendant"], 2.46), 2.45, 1.22, 0.012)
        self.pantry = beam(base.floor.root, (*lamps["pantry"], 2.46), 2.45, 1.12, 0.005)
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
        palettes = {
            "glass": (.53,1.1,2.1), "trophy": (1.3,.48,.19),
            "entry": (.89, 1.29, 2.04), "pantry": (.48, .83, 1.39),
            "gallery": (1.39, .79, .38), "pendant": (2.51, .28, .16),
            "bakery": (3, 1.46, .44), "parlor": (2.84, 1.15, .38),
        }
        for name, (x, y) in lamps.items():
            pos = (x, y, 2.39)
            color = palettes.get(name, (2.6, 1.28, .48))
            light = PointLight(name)
            light.set_attenuation((1, 0.4, 0.68))
            path = self.scene.attach_new_node(light)
            path.set_pos(*pos)
            self.light_paths.append(path)
            self.warm_lights.append((light, color, len(self.warm_lights)))
        self.extra = 0
        self.nearest = set()
        self.outside = False
        self.next_lights = 0
        self.last_position = None
        self.elapsed = 0.0
        self.update(0, 0)

    def quality(self, preset, lens):
        size, samples, far, _ = preset
        spot = self.flashlight.node()
        if spot.get_shadow_buffer_size()[0] != size:
            spot.set_shadow_caster(True, size, size)
        if self.pipeline.msaa_samples != samples:
            self.pipeline.msaa_samples = samples
        # Scale only the HDR scene on Low. Keep text, menus and HUD at native size.
        low = self.base.settings["quality"] == "LOW"
        filters = self.pipeline._filtermgr
        filters.sizes[0] = (5,6,1) if low else (1,1,1)
        filters.resizeBuffers()
        moon = self.base.yard.moon
        resolution = 512 if low else 1024
        if moon.get_shadow_buffer_size()[0] != resolution:
            moon.set_shadow_caster(True,resolution,resolution)
        lens.set_far(far)
        self.pantry.hide() if not samples else self.pantry.show()

    @property
    def flashlight_on(self):
        return self.player.flashlight_on

    def toggle_flashlight(self):
        self.player.flashlight_on = not self.flashlight_on
        if self.flashlight_on:
            self.cone.show()
            self.dust.show()
            self.dust.hide(BitMask32.bit(2))
            self.scene.set_light(self.flashlight)
        else:
            self.cone.hide()
            self.dust.hide()
            self.scene.clear_light(self.flashlight)

        self.player.hand.press = .16
        self.drive(1, max(0, 1-self.player.charge/.25), self.player.flash)

    def drive(self, gain, low, flash):
        burst = min(1., flash/.14)
        gain *= (1 + 3.3*burst) * (1 - .62*self.close)
        rgb = (1., WARMTH[1]-.14*low, WARMTH[2]-.17*low)
        rgb = tuple(a+(b-a)*burst for a,b in zip(rgb, (.84,.94,1.)))
        if not self.flashlight_on:
            gain = 0
        self.flashlight.node().set_color((*(c*13*gain for c in rgb), 1))
        density = (2.2 if self.base.yard.storm else 1.55) if self.outside else 1
        self.cone.set_color_scale(*rgb, HAZE_ALPHA*gain*density)
        self.player.hand.glow(rgb, gain)
        self.player.hand.node.set_shader_input('torchBounce', gain*(.42+self.close))

    def reset_atmosphere(self):
        self.close = 0
        self.elapsed = self.next_lights = 0
        self.fog.set_mode(Fog.M_exponential_squared)
        self.fog.set_exp_density(0.028)
        self.scene.set_fog(self.fog)

    def reserve(self, count):
        """Make space for temporary cinematic and discharge lights immediately."""
        if self.extra == count:
            return
        self.extra = count
        self.last_position = None
        self.update(0, 0)

    def active_count(self):
        if self.base.state == 'MENU':
            return 4
        if self.base.state == 'JUMPSCARE':
            return 2
        if self.outside:
            return 3 + int(self.flashlight_on)
        return 1 + int(self.flashlight_on) + len(self.nearest) + self.extra

    def update(self, dt, motion):
        pos = self.player.body.get_pos()
        if self.last_position is None or self.elapsed >= self.next_lights:
            self.next_lights = self.elapsed + .2
            self.last_position = pos
            nearest = set(
                sorted([] if self.outside else self.light_paths, key=lambda n: (n.get_pos() - pos).length_squared())[:min(2,3-int(self.flashlight_on)-self.extra)]
            )
            for node in self.nearest - nearest:
                self.scene.clear_light(node)
            for node in nearest - self.nearest:
                self.scene.set_light(node)
            self.nearest = nearest
        self.elapsed += dt
        t = self.elapsed
        hand = self.player.hand
        target = max(0, 1-wall_range(self.player)/1.8) if self.flashlight_on else 0
        self.close += min(1, dt*15)*(target-self.close)
        self.flashlight.set_pos(.119-.079*self.close, .25-.208*self.close, -.069+.04*self.close)
        self.flashlight.set_hpr(1.45 + hand.offset.x*.38 + sin(t*7)*motion - 7*sin(8.267*hand.brace),
                                -1.8 + hand.offset.y*.38 + sin(t*13)*.63*motion, 0)
        self.cone.set_shader_input("mistTime", t if self.outside else 0.)
        if self.outside:
            return
        if self.flashlight_on:
            self.dust.set_shader_input("elapsed", t)
            self.dust.set_shader_input("beamOrigin", self.flashlight.get_pos(self.scene))
            self.dust.set_shader_input("beamForward", self.flashlight.get_quat(self.scene).get_forward())
        for light, rgb, phase in self.warm_lights:
            flicker = 0.85 + 0.11 * sin(t * 8 + phase) + 0.08 * sin(t * 19 + 2 * phase)
            if hand.stress>.22:
                flicker *= 1 - .57*hand.stress*max(0,sin(t*7+phase))**8
            if light.get_name() == "pendant":
                if sin(t * 4) + sin(t * 13) > 1.79:
                    flicker *= 0.12
                self.decor.lamp.set_scale(0.065, 0.065, 0.106 * flicker)
                self.down.set_color_scale(1, 0.66, 0.32, 0.012 * flicker)
            if self.stage == 3:
                rgb = (0.08, 2, 0.28) if light.get_name() == "security" else (1.8, 0.034, 0.018)
            light.set_color((*(value * flicker for value in rgb), 1))

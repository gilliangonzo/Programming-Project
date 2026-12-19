"""The title scene is built once and hidden as a unit during a run."""

from math import cos, exp, sin, tau
from random import Random

import numpy as np
from panda3d.core import (
    AmbientLight,
    BitMask32,
    CardMaker,
    ColorBlendAttrib,
    Fog,
    Geom,
    GeomNode,
    GeomPoints,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    Point2,
    Point3,
    PointLight,
    Shader,
    TransparencyAttrib,
)

from graphics.geometry import box_mesh, oval, rod, surface, turn
from graphics.textures import texture_from_pixels


class ChristmasRoom:
    def __init__(self, game):
        self.game = game
        self.root = game.render.attach_new_node("winter-title")
        self.root.hide(BitMask32.bit(2))
        self.root.set_light_off(1)
        fog = Fog("midnight")
        fog.set_color(0.018, 0.032, 0.065)
        fog.set_exp_density(0.092)
        fog.set_mode(Fog.M_exponential_squared)
        self.root.set_fog(fog)
        self.rng = Random(24)
        self.static = self.root.attach_new_node("winter-furnishings")
        place = game.floor.place_model
        for x in (-3, 1, 5):
            for y in (-2, 2, 6):
                place("floor", x, y, 0, parent=self.static)
            place("doorway" if x == 1 else "wall", x, 3.0, 0, parent=self.static)
            place("wall", x, 7, 0, parent=self.static)
        place("table", 1.5, -0.85, 0, -11, self.static)
        self.gold = surface("antique gilt", (0.76, 0.36, 0.072), 0.32, metallic=0.58)
        self.wine = surface("crimson velvet", (0.46, 0.012, 0.016), 0.36)
        self.pine = surface("pine needles", (0.021, 0.086, 0.052), 0.84)
        self.ember = surface("candle core", (1, 0.57, 0.14), 0.55, emission=(7, 2.3, 0.32))
        self.glow = self.halo_texture()
        self.flames = []
        self.tree()
        self.candles()
        # Frame the open doorway in a loose swag with small brass ornaments.
        for i in range(53):
            x = -0.8 + 3.6 * i / 52
            z = 2.69 - 0.39 * abs(sin(i * tau / 52))
            oval(self.static, (x, 2.77, z), (0.13, 0.1, self.rng.uniform(0.07, 0.14)), self.pine, 6)
            if i % 4 == 0:
                oval(self.static, (x, 2.65, z - 0.08), (0.054,) * 3, self.wine if i % 8 else self.gold)
        self.static.flatten_strong()
        self.watcher = None
        if game.round.yob.visual:
            watcher = self.root.attach_new_node("doorway silhouette")
            self.watcher = watcher
            watcher.set_pos_hpr(0.96, 3.58, 0, 175, 0, 0)
            watcher.set_color_scale(0.07, 0.085, 0.11, 1)
            game.round.yob.visual.alignment.instance_to(watcher)
        self.snow = self.snowfall()
        self.light(AmbientLight("winter blue"), (0.043, 0.055, 0.093, 1))
        self.light(PointLight("moonlight"), (0.55, 1.25, 2.8, 1), (1.3, 4.9, 2.4))
        self.light(PointLight("tree lights"), (1.7, 0.48, 0.09, 1), (2.3, 0.45, 1.7))
        self.warm = self.light(PointLight("candlelight"), (1, 0.39, 0.09, 1), (1.25, -1.01, 1.54))
        self.warm.set_attenuation((0.52, 0.6, 3.8))

    def light(self, light, rgb, position=None):
        light.set_color(rgb)
        path = self.root.attach_new_node(light)
        if position:
            path.set_pos(*position)
            light.set_attenuation((1, 0.2, 0.8))
        self.root.set_light(path, 2)
        return light

    @staticmethod
    def halo_texture():
        y, x = np.mgrid[-1:1:64j, -1:1:64j]
        pixels = np.full((64, 64, 4), 255, dtype=np.uint8)
        pixels[:, :, 3] = 255 * np.maximum(0, 1 - np.hypot(x, y)) ** 3
        return texture_from_pixels("candle halo", pixels)

    def halo(self, pos, size):
        maker = CardMaker("warm halo")
        maker.set_frame(-size, size, -size, size)
        glow = self.root.attach_new_node(maker.generate())
        glow.set_pos(*pos)
        glow.set_texture(self.glow)
        glow.set_shader_off(2)
        glow.set_light_off(3)
        glow.set_fog_off()
        glow.set_color(1, 0.36, 0.07, 0.58)
        glow.set_transparency(TransparencyAttrib.M_alpha)
        glow.set_depth_write(False)
        glow.set_attrib(ColorBlendAttrib.make(
            ColorBlendAttrib.M_add, ColorBlendAttrib.O_incoming_alpha, ColorBlendAttrib.O_one
        ))

    def tree(self):
        tree = self.static.attach_new_node("evergreen")
        tree.set_pos(2.37, 1.37, 0)
        rod(tree, (0, 0, 0), (0, 0, 2.45), 0.1, self.pine)
        for layer in range(12):
            height = 0.4 + layer * 0.185
            radius = 0.82 - layer * 0.056
            turn(tree, (0, 0, height), [(0, 0), (0, radius * 0.86), (0.53, 0)], self.pine, 16)
            for branch in range(22):
                a = branch * tau / 22 + layer * 0.27
                length = radius * self.rng.uniform(0.85, 1.1)
                rod(tree, (0, 0, height + 0.35),
                    (cos(a) * length, sin(a) * length, height + self.rng.uniform(-0.12, 0.04)),
                    radius * 0.23, self.pine, 0.012, 6)
        for i in range(86):
            a = i * 0.49
            z = 0.48 + 2 * i / 86
            radius = 1.045 - 0.326 * z
            x, y = cos(a) * radius, sin(a) * radius
            oval(tree, (x, y, z), (0.018,) * 3, self.ember, 6)
            if y < 0:
                self.halo((x + 2.37, y + 1.34, z), 0.13)
            if i % 3 == 0:
                oval(tree, (x, y, z - 0.08), (0.063,) * 3, self.gold if i % 2 else self.wine)
        for i in range(5):
            a = tau * i / 5
            rod(tree, (0, 0, 2.86), (0.21 * sin(a), 0, 2.86 + 0.21 * cos(a)),
                0.074, self.gold, 0.003, 5)

    def candles(self):
        wax = surface("ivory wax", (0.74, 0.54, 0.36), 0.74)
        for x, y, h in ((0.91, -1, 0.21), (1.15, -0.86, 0.4), (1.31, -1.13, 0.16)):
            turn(self.static, (x, y, 1.15),
                 [(0, 0.12), (0.02, 0.115), (0.049, 0.083), (0.06, 0.09)], self.gold)
            top = 1.2 + h
            rod(self.static, (x, y, 1.2), (x, y, top), 0.063, wax)
            for j in range(4):
                a = 3.65 + j * 0.68
                oval(self.static, (x + 0.06 * cos(a), y + 0.06 * sin(a), top - 0.03),
                     (0.009, 0.008, self.rng.uniform(0.03, 0.059)), wax, 6)
            flame = turn(self.root, (x, y, top),
                         [(0, 0.004), (0.025, 0.021), (0.044, 0.017), (0.102, 0)], self.ember)
            self.flames.append(flame)
            self.halo((x, y - 0.03, top + 0.05), 0.35)
        for x, y, h, angle in ((1.97, -0.85, 0.35, 14), (1.68, -1.15, 0.21, -12)):
            parcel = self.static.attach_new_node("wrapped gift")
            parcel.set_pos(x, y, 1.15 + h / 2)
            parcel.set_h(angle)
            box_mesh(parcel, "velvet", (0, 0, 0), (0.44, 0.38, h), self.wine)
            box_mesh(parcel, "satin", (0, 0, 0), (0.055, 0.386, h + 0.009), self.gold)
            box_mesh(parcel, "satin", (0, 0, 0), (0.446, 0.052, h + 0.009), self.gold)
            for sign in (-1, 1):
                bow = oval(parcel, (sign * 0.057, 0, h / 2 + 0.03), (0.068, 0.023, 0.026), self.gold)
                bow.set_r(-sign * 18)

    def snowfall(self):
        data = GeomVertexData("ash", GeomVertexFormat.get_v3(), Geom.UH_static)
        vertices = GeomVertexWriter(data, "vertex")
        points = GeomPoints(Geom.UH_static)
        for i in range(120):
            vertices.add_data3(self.rng.uniform(-4, 4), self.rng.uniform(-3.3, 2.8), self.rng.uniform(0, 4))
            points.add_vertex(i)
        points.close_primitive()
        geom = Geom(data)
        geom.add_primitive(points)
        node = GeomNode("falling ash")
        node.add_geom(geom)
        path = self.root.attach_new_node(node)
        path.set_shader(Shader.make(Shader.SL_GLSL, """
#version 120
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform float time;
attribute vec4 p3d_Vertex;
varying float opacity;
void main() {
    vec4 p = p3d_Vertex;
    float seed = fract(127.0 * p.x);
    p.z = mod(p.z - time * (0.062 + seed * 0.16), 4.0);
    p.x += sin(time * 0.68 + seed * 35.0) * 0.14;
    opacity = 0.13 + 0.42 * seed;
    gl_Position = p3d_ModelViewProjectionMatrix * p;
}
""", """
#version 120
varying float opacity;
void main() { gl_FragColor = vec4(0.74, 0.79, 0.92, opacity); }
"""))
        path.set_depth_write(False)
        path.set_transparency(TransparencyAttrib.M_alpha)
        path.set_render_mode_thickness(2)
        return path

    def show(self):
        self.pan = self.lift = self.stare = self.last_time = 0
        self.alerted = False
        self.game.floor.root.hide()
        self.root.reparent_to(self.game.render)
        self.root.show()
        self.root.hide(BitMask32.bit(2))
        self.game.camLens.set_fov(66)
        self.update(0)

    def hide(self):
        self.root.hide()
        self.root.detach_node()
        self.game.floor.root.show()

    def update(self, t):
        g = self.game
        dt = min(.1, max(0, t - self.last_time))
        self.last_time = t
        x = y = 0
        tracking = g.menus.current == "MENU" and g.interactive and g.mouseWatcherNode.has_mouse()
        if tracking:
            x, y = g.mouseWatcherNode.get_mouse()
        ease = 1 - exp(-5*dt)
        self.pan += (x - self.pan)*ease
        self.lift += (y - self.lift)*ease
        phase = tau * t * 0.1
        g.camera.set_pos_hpr(g.render, .06*sin(phase) + .26*self.pan, -4.6,
                             1.77 + .022*cos(phase) + .13*self.lift,
                             1.1*sin(phase) + 1.4*self.pan, -3 + .25*cos(phase) - .65*self.lift, 0)
        if self.watcher:
            # Project the doorway so the secret works at different aspect ratios.
            spot = Point2()
            point = g.cam.get_relative_point(self.root, Point3(.96, 3.58, 1.36))
            looking = (tracking and g.camLens.project(point, spot)
                       and abs(x - spot.x) < .10 and abs(y - spot.y) < .16*g.get_aspect_ratio())
            self.stare += (float(looking) - self.stare)*(1 - exp(-2.4*dt))
            if self.stare > .68 and not self.alerted:
                g.round.audio.play("yob_growl", pitch=.72, volume=.45)
                self.alerted = True
            elif self.stare < .06:
                self.alerted = False
            self.watcher.set_y(3.58 - .93*self.stare)
            self.watcher.set_hpr(175 - 12*self.pan, -5*self.stare, 8*self.stare)
            self.watcher.set_color_scale(.07 + .66*self.stare, .085, .11, 1)
        self.snow.set_shader_input("time", float(t))
        shimmer = (1 + .08*sin(9*t) + .037*sin(25*t)) * (1 - .85*self.stare)
        self.warm.set_color((3.2 * shimmer, 1.12 * shimmer, 0.25 * shimmer, 1))
        for i, flame in enumerate(self.flames):
            flame.set_sz(0.93 + 0.16 * sin(13 * t + i) + 0.11 * sin(26 * t + 3 * i))
            flame.set_r(7 * sin(11 * t + 4 * i))

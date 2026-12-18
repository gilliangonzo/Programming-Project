"""Front grounds and small story props. All positions are in floor coordinates."""

from math import cos, pi, sin
from random import Random

import gltf
from panda3d.core import AmbientLight, BitMask32, DirectionalLight, Fog, NodePath, PointLight, TextNode, Vec3

from entities.characters import CHARACTER_CLASSES, _smooth_mesh
from graphics.atmosphere import soft_card
from graphics.geometry import box_mesh as box, oval, rod, surface, turn
from world.collision import CollisionWorld
from world.dressing import coal, cream, fir, gold, red

SNOW = surface("Blue snow", (.68, .81, .96), .92)
IRON = surface("Forged iron", (.036, .051, .079), .46, metallic=.57)
LAMP = surface("Candle", (1, .59, .22), .25, emission=(4, 1.48, .31))
FROST = surface("Frost", (.22, .36, .54), .39, emission=(.08, .14, .27))


def lettering(parent, text, pos, size, color=(.07, .022, .013, 1)):
    node = TextNode("lettering")
    node.set_text(text)
    node.set_align(TextNode.A_center)
    node.set_text_color(*color)
    path = parent.attach_new_node(node)
    path.set_pos(*pos)
    path.set_scale(size)
    path.set_shader_off(2)
    path.set_light_off(2)
    path.hide(BitMask32.bit(2))
    return path


def ground(x, y):
    if x >= 4.8 and abs(y - 2) < 2.25:
        return min(0, -.42 + .14 * int((x - 4.8) / .4))
    bank = min(1, max(0, abs(y - 2) - 5, min(-x - 9, abs(y - 2) - 1.4)))
    return -.42 + bank * (.47 + .15 * sin(x * 1.7) + .09 * cos(3 * y))


class Yard:
    def __init__(self, game, directory):
        self.game = game
        self.root = NodePath("front-yard")
        self.root.hide(BitMask32.bit(2))
        self.collision = CollisionWorld(self.root)
        self.models = {}
        for name in ("snowy_pine", "porch_lantern", "iron_gate", "crashed_sleigh"):
            file = directory / (name + ".glb")
            if file.is_file():
                try:
                    model = NodePath(gltf.load_model(str(file)))
                    low, high = model.get_tight_bounds()
                    if high.z - low.z > .001:
                        self.models[name] = model, low, high
                except (ValueError, RuntimeError, TypeError, OSError, KeyError, IndexError) as exc:
                    print(f"Using procedural {name}: {exc}")
        self.wood = game.floor.surfaces["wood"]
        self.static = self.root.attach_new_node("grounds")
        self.terrain()
        self.enclosure()
        self.porch()
        self.scenery()
        self.static.flatten_strong()
        self.root.set_light_off(3)
        for light, color in ((AmbientLight("starlight"), (.18, .26, .43)),
                             (DirectionalLight("moon"), (.48, .62, .92))):
            light.set_color((*color, 1))
            node = self.root.attach_new_node(light)
            node.set_hpr(35, -42, 0)
            self.root.set_light(node, 4)
        self.fog = Fog("midwinter")
        self.fog.set_color(.052, .087, .16)
        self.fog.set_exp_density(.063)
        self.root.set_fog(self.fog, 4)
        self.snow = game.winter.snow.copy_to(self.root)
        self.snow.set_name("yard-snow")
        self.snow.set_pos(-2, 2, -.44)
        self.snow.set_scale(2.48, 2.55, 1.6)
        self.snow.set_render_mode_thickness(2)
        flakes = self.snow.copy_to(self.root)
        flakes.set_pos(-1.9, 2.31, .15)
        flakes.set_h(180)
        flakes.set_scale(2.44, 2.48, 1.3)
        self.flakes = flakes
        self.update(0)

    def place(self, name, xyz, height, heading=0):
        anchor = self.static.attach_new_node(name)
        anchor.set_pos(*xyz)
        anchor.set_h(heading)
        if name in self.models:
            model, low, high = self.models[name]
            copy = model.copy_to(anchor)
            scale = height / (high.z - low.z)
            center = (low + high) * .5
            center.z = low.z
            copy.set_pos((model.get_pos() - center) * scale)
            copy.set_scale(model.get_scale() * scale)
            if name == "iron_gate" and high.x - low.x > .001:
                anchor.set_sx(4 / ((high.x - low.x) * scale))
            return None
        return anchor

    def terrain(self):
        points, faces = [], []
        for j in range(41):
            for i in range(51):
                x, y = -12 + .4 * i, -6 + .4 * j
                z = ground(min(x, 4.7), y) - .02 + .018 * sin(x * 2 + y) * cos(y)
                points.append(Vec3(x, y, z))
                k = j * 51 + i
                if i and j:
                    faces.extend(((k-52, k-51, k), (k-52, k, k-1)))
        _smooth_mesh(self.static, "snowdrifts", points, faces, SNOW)
        for i in range(22):
            stone = box(self.static, "flagstone", (-11.5 + i * .75, 2, -.44),
                        (.71, 1.63, .074), FROST if i % 5 == 0 else IRON)
            stone.set_h(2.5 * sin(i))
            oval(self.static, (-11.5 + i * .75, 2 + .77 * (-1)**i, -.405),
                 (.38, .24, .066), SNOW)

    def solid(self, x, y, width, depth):
        self.collision.add_box((x, y, 1), (width, depth, 4))

    def enclosure(self):
        for x, y, width, depth in ((-12, 2, .23, 16), (8, 2, .24, 16),
                                   (-2, -6, 20, .23), (-2, 10, 20, .23)):
            self.solid(x, y, width, depth)
        for x, y, length, angle in ((-12, -6, 20, 0), (-12, 10, 20, 0),
                                     (-12, -6, 6, 90), (-12, 4, 6, 90)):
            panel = self.static.attach_new_node("frosted fence")
            panel.set_pos(x, y, -.42)
            panel.set_h(angle)
            self.fence(panel, length)
        gate = self.place("iron_gate", (-11.94, 2, -.42), 2.65, 90)
        if gate:
            gate.set_y(0)
            self.fence(gate, 4)
            for side in (-1, 1):
                rod(gate, (2, 0, .2), (2 + side * 1.94, 0, 1.73), .045, gold)
                oval(gate, (2 + side * 1.97, 0, 2.19), (.14, .14, .24), LAMP)
            box(gate, "latch", (2, 0, 1), (.32, .22, .33), gold)

    @staticmethod
    def fence(panel, length):
        for i in range(length * 4 + 1):
            x = i / 4
            width = .065 if i % 8 == 0 else .023
            rod(panel, (x, 0, 0), (x, 0, 1.77), width, IRON, n=6)
            rod(panel, (x, 0, 1.77), (x, 0, 2.04), width + .035, IRON, .002, 6)
        for z in (.49, 1.58):
            box(panel, "rail", (length / 2, 0, z), (length, .085, .075), IRON)
            box(panel, "snow", (length / 2, 0, z + .053), (length, .107, .04), SNOW)

    def porch(self):
        p = self.static
        box(p, "deck", (6.96, 2, -.23), (2.05, 4.5, .45), self.wood)
        for i in range(3):
            box(p, "tread", (5 + i * .4, 2, -.48 + .07 * i), (.4, 4.5, .13 + .14 * i), self.wood)
        box(p, "porch roof", (6.8, 2, 3.26), (2.52, 4.95, .19), self.wood)
        box(p, "roof snow", (6.8, 2, 3.4), (2.7, 5.14, .15), SNOW)
        for i in range(17):
            y = -.32 + .29 * i
            oval(p, (5.53, y, 3.16), (.104, .19, .13 + .06*sin(i)), cream, 8)
            if i % 2:
                oval(p, (5.51, y, 2.99), (.054, .054, .082), LAMP, 8)
        for side in (-1, 1):
            y = 2 + side * 2.1
            self.solid(6.9, y, 2.2, .23)
            rod(p, (6, y, -.4), (6, y, 3.25), .125, self.wood)
            for i in range(9):
                rod(p, (6, y, .18 + .32*i), (6, y, .25 + .32*i), .134, cream)
            for z in (.07, .95, 2.97):
                box(p, "trim", (6, y, z), (.36, .14, .135), gold)
            for i in range(8):
                rod(p, (6 + .25*i, y, 0), (6 + .25*i, y, .97), .038, self.wood)
            box(p, "rail", (7, y, 1), (2, .16, .1), self.wood)
            lantern = self.place("porch_lantern", (5.75, y, 1.9), .64)
            if lantern:
                turn(lantern, (0, 0, 0), [(0, 0), (.09, .17), (.45, .14), (.49, 0)], LAMP, 8)
                for dx in (-.095, .095):
                    for dy in (-.095, .095):
                        rod(lantern, (dx, dy, .055), (dx, dy, .48), .014, IRON)
                rod(lantern, (0, 0, .46), (0, 0, .65), .235, IRON, .04)
            lamp = self.root.attach_new_node(PointLight("porch lantern"))
            lamp.set_pos(5.55, y, 2.12)
            lamp.node().set_color((5, 2.25, .58, 1))
            lamp.node().set_attenuation((1, .61, .88))
            self.root.set_light(lamp, 4)
            for z, width, height in ((2.1, .81, .81), (1.33, .64, 1.12)):
                halo = soft_card(self.root, "honey halo", (1, .5, .16, .23), unlit=True)
                halo.set_pos(5.52, y, z)
                halo.set_scale(width, 1, height)
                halo.set_billboard_point_eye()
        mat = p.attach_new_node("doormat")
        mat.set_pos(7.06, 2, .008)
        mat.set_h(-84)
        box(mat, "coir", (0, 0, 0), (1.45, .76, .015), cream)
        lettering(mat, "WELCOME HOME\n(DO NOT RUN)", (0, .012, .012), .119).set_p(-90)
        for y in (-3, 7):
            box(p, "facade", (8.18, y, 1.65), (.35, 6, 4.3), self.wood)
        box(p, "upper storey", (8.26, 2, 5.4), (.69, 16, 4), self.wood)
        for y in (-4, -1, 2, 5, 8):
            for z in (1.78, 5.2):
                if y == 2 and z < 3:
                    continue
                box(p, "window", (7.86, y, z), (.12, 1.53, 1.9), IRON)
                for side in (-1, 1):
                    for row in (-1, 1):
                        box(p, "frosted pane", (7.77, y + side*.34, z + row*.42),
                            (.08, .61, .76), LAMP)
                box(p, "sill", (7.67, y, z - .93), (.41, 1.81, .12), SNOW)

    def scenery(self):
        rng = Random(79)
        for side in (-1, 1):
            for i in range(8):
                x = -10.6 + i * 2.29
                y = 2 + side * rng.uniform(5.4, 7.2)
                h = rng.uniform(3.3, 6)
                tree = self.place("snowy_pine", (x, y, -.47), h)
                self.solid(x, y, .53, .53)
                if tree:
                    rod(tree, (0, 0, 0), (0, 0, h*.55), .18, self.wood)
                    for level in range(4):
                        r = h * (.24 - .036 * level)
                        z = h * (.16 + .16 * level)
                        turn(tree, (0, 0, z), [(0, 0), (0, r), (.19*r, .91*r),
                             (.72*r, .62*r), (h*.36, .01)], fir, 18)
                        turn(tree, (0, 0, z), [(.24*r, .92*r), (.59*r, .74*r),
                             (h*.37, .015)], SNOW, 18)
        # A second ridgeline beyond the ironwork breaks up the sky at the gate.
        for i in range(22):
            y = -11 + i * 1.23
            h = rng.uniform(3.4, 7.4)
            x = -14.7 - rng.random() * 4
            oval(self.static, (x, y, -.55), (3.8, 2.1, .86), SNOW, 12)
            rod(self.static, (x, y, 0), (x, y, .43*h), .14, self.wood)
            for j in range(5):
                z = h * (.16 + j*.13)
                radius = h * (.175 - .024*j)
                turn(self.static, (x, y, z), [(0, radius), (.09*h, .55*radius),
                     (.32*h, .012)], fir, 10)
        for x, y in ((2, -1.8), (-7, 5.7), (-6.1, 5.9)):
            self.solid(x, y, .84, .84)
            box(self.static, "crate", (x, y, .02), (.85, .85, .88), self.wood)
            box(self.static, "snow", (x, y, .49), (.88, .88, .09), SNOW)
            for offset in (-.3, .3):
                box(self.static, "band", (x + offset, y, .02), (.05, .87, .91), IRON)
        sleigh = self.place("crashed_sleigh", (-4, -1.6, -.4), 1.48, 57)
        self.solid(-4, -1.6, 2.15, 2.66)
        if sleigh:
            sleigh.set_r(15)
            box(sleigh, "sleigh", (0, 0, .65), (2.32, 1.14, .42), red)
            box(sleigh, "seat", (.95, 0, 1), (.25, 1.16, .93), red)
            for j in range(3):
                x = j * .53 - .58
                z = .98 + .083 * j
                box(sleigh, "parcel", (x, .06, z), (.49, .58, .49), fir if j else red)
                box(sleigh, "ribbon", (x, .06, z), (.065, .602, .51), gold)
                box(sleigh, "ribbon", (x, .06, z), (.51, .61, .057), gold)
            for side in (-.48, .48):
                rod(sleigh, (-1.18, side, .87), (1.06, side, .87), .037, gold)
                for end in (-.83, .83):
                    rod(sleigh, (end, side, .23), (end, side, .55), .06, gold)
                rod(sleigh, (-1.29, side, .24), (1.23, side, .24), .075, gold)
                rod(sleigh, (-1.29, side, .24), (-1.55, side, .69), .067, gold)

    def flashlight(self, enabled):
        light = self.game.lighting.flashlight
        if enabled:
            self.root.set_light(light, 4)
        else:
            self.root.clear_light(light)

    def update(self, t):
        self.snow.set_shader_input("time", t * 3.1)
        self.flakes.set_shader_input("time", t * 2.45 + 7)


class HouseDetails:
    def __init__(self, game):
        self.root = game.floor.root.attach_new_node("holiday details")
        self.prints = {}
        self.wood = game.floor.surfaces["wood"]
        for cls in CHARACTER_CLASSES:
            self.prints[cls.name] = self.poster(cls())
        self.dress()
        self.root.flatten_strong()

    def hang(self, floor, selected=None):
        slots = iter(((8.29, 5, 90), (13.9, .29, 180), (15.71, 15, -90), (3.4, 35.71, 0)))
        for name, frame in self.prints.items():
            frame.detach_node()
            if selected and name != selected:
                x, y, heading = next(slots)
                frame.reparent_to(floor.root)
                frame.set_pos_hpr(x, y, 1.61, heading, 0, 4 * sin(x))

    def poster(self, friend):
        frame = NodePath("missing-" + friend.name)
        art = frame.attach_new_node("print")
        box(art, "oak", (0, 0, 0), (1.14, .06, 1.51), self.wood)
        box(art, "paper", (0, -.037, 0), (1.06, .025, 1.42), cream)
        lettering(art, "M I S S I N G", (0, -.06, .49), .133)
        lettering(art, friend.name.upper(), (0, -.06, -.397), .117)
        lettering(art, friend.poster_caption, (0, -.06, -.579), .057)
        oval(art, (0, -.064, -.162), (.29, .012, .111), friend.fabric, 16)
        oval(art, (0, -.085, .087), (.203, .018, .216), friend.skin, 20)
        oval(art, (0, -.104, .27), (.222, .009, .111), friend.hair, 18)
        for side in (-1, 1):
            x = side * .089
            oval(art, (x, -.11, .065), (.018, .009, .029), coal)
            if friend.glasses_style == "none":
                continue
            points = [(.08*cos(i*pi/8), .08*sin(i*pi/8)) for i in range(16)]
            if friend.glasses_style == "rectangle":
                points = [(-.077, .056), (.077, .056), (.077, -.056), (-.077, -.056)]
            for (a, b), (c, d) in zip(points, points[1:] + points[:1]):
                rod(art, (x+a, -.119, .065+b), (x+c, -.119, .065+d), .009, coal, n=5)
        art.flatten_strong()
        return frame

    def dress(self):
        p = self.root
        box(p, "runner", (14, 21, .009), (1.8, 22, .016), red)
        for side in (-1, 1):
            box(p, "braid", (14 + .77*side, 21, .019), (.035, 22, .006), gold)
            for i in range(31):
                box(p, "fringe", (13.16 + i*.056, 21 + side*11, .013),
                    (.024, .14 + .11*sin(i*3), .01), cream)
        for i in range(19):
            oval(p, (4.7 + .16*(-1)**i, 29.4 + i*.26, .012), (.073, .127, .008), cream)
        for x, y in ((.54, 14), (.45, 15.3), (10.8, 19.52)):
            box(p, "gift", (x, y, .22), (.49, .44, .44), red)
            box(p, "bow", (x, y, .22), (.07, .46, .46), gold)
        for y in (13.7, 18.6):
            chair = p.attach_new_node("toppled chair")
            chair.set_pos(11.43, y, .32)
            chair.set_r(86)
            box(chair, "seat", (0, 0, 0), (.56, .55, .075), self.wood)
            for side in (-1, 1):
                for end in (-1, 1):
                    box(chair, "leg", (.246*side, .21*end, -.23), (.062, .065, .47), self.wood)
                rod(chair, (.24*side, .22, 0), (.24*side, .22, .56), .041, self.wood)
            box(chair, "back", (0, .22, .48), (.55, .08, .19), self.wood)
        for y in (11, 16, 21, 26, 31):
            for i in range(20):
                a, b = i / 20, (i+1) / 20
                start = (12.15 + 3.7*a, y, 3.22 - .45*sin(pi*a))
                end = (12.15 + 3.7*b, y, 3.22 - .45*sin(pi*b))
                rod(p, start, end, .054, fir, n=6)
                if i % 2:
                    oval(p, (start[0], y, start[2]-.058), (.036, .036, .064), LAMP, 7)
        for x, y in ((10, .29), (2, 19.71), (19, 39.71)):
            window = p.attach_new_node("boarded window")
            window.set_pos(x, y, 1.76)
            window.set_h(180 if y < 1 else 0)
            box(window, "ice", (0, 0, 0), (1.44, .045, 1.87), FROST)
            for i in range(3):
                plank = box(window, "board", (0, -.07, .48*(i-1)), (1.71, .07, .17), self.wood)
                plank.set_r(12 if i % 2 else -9)
            shaft = soft_card(window, "moonbeam", (.31, .56, 1, .12), unlit=True)
            shaft.set_pos(0, -.77, -.48)
            shaft.set_p(-38)
            shaft.set_scale(.88, 1, 1.54)
        plaque = p.attach_new_node("award")
        plaque.set_pos(1.54, 35.69, 1.66)
        box(plaque, "frame", (0, 0, 0), (1.42, .06, .66), gold)
        lettering(plaque, "EMPLOYEE OF THE MONTH\nTHE YOB", (0, -.04, .03), .093)
        oval(p, (11, .35, .15), (.135, .054, .14), self.wood)
        for x in (10.955, 11.045):
            oval(p, (x, .401, .15), (.018, .015, .021), coal)
        rod(p, (11, .35, .24), (11.13, .35, .41), .135, red, .012)
        oval(p, (11.13, .35, .41), (.044,)*3, cream)

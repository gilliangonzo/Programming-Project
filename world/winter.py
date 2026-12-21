"""Front grounds and small story props. All positions are in floor coordinates."""

import json
from pathlib import Path
from math import cos, pi, sin
from random import Random

import gltf
from panda3d.core import AmbientLight, BitMask32, DirectionalLight, Fog, NodePath, PointLight, TextNode, Vec3

from entities.characters import CHARACTER_CLASSES, _smooth_mesh, _build_swept_tube
from graphics.atmosphere import soft_card
from graphics.geometry import box_mesh as box, oval, rod, surface, turn
from world.collision import CollisionWorld
from systems.stealth import Hiding
from world.traversal import Hazards
from world.estate import STONE
from world.dressing import coal, cream, fir, gold, red

from world import frost, hardware
from world.frost import snow as SNOW, iron as IRON, stone as STONE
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
        return 0
    bank = min(1, max(0, abs(y - 2) - 19, min(-x - 33, abs(y - 2) - 2)))
    return bank * (.47 + .15 * sin(x * 1.7) + .09 * cos(3 * y))


def packed(x, y):
    return abs(y-2) < 1.36 or abs(x+14) < 1.26 or abs(x+32)<1.25 and 1<y<8


class Yard:
    def __init__(self, game, directory):
        self.game = game
        self.root = NodePath("front-yard")
        self.spec = json.loads(Path(__file__).with_name("level2_grounds.json").read_text())
        self.hiding = Hiding(self.root)
        self.doors = []
        self.surfaces = game.floor.surfaces
        self.visuals = self.root
        self.hazards = Hazards(self)
        self.storm = 0
        self.outdoors = True
        self.collision = CollisionWorld(self.root)
        self.collision.route_step = .5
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
        self.wood = frost.wood
        self.halos = []
        self.last_pool = -1
        self.static = self.root.attach_new_node("grounds")
        grounds = self.static
        for build in (self.terrain, self.enclosure, self.porch, self.scenery, self.landmarks):
            self.static = grounds.attach_new_node(build.__name__)
            build()
            self.static.clear_model_nodes()
            self.static.flatten_strong()
        self.static = grounds
        self.coal_hatch()
        self.watcher = self.root.attach_new_node("upper window")
        oval(self.watcher,(7.53,2,5.43),(.17,.23,.31),coal)
        oval(self.watcher,(7.53,2,4.86),(.17,.45,.44),coal)
        for side in (-1,1):
            oval(self.watcher,(7.47,2+side*.39,4.76),(.12,.14,.44),coal).set_p(12*side)
            oval(self.watcher,(7.35,2+side*.096,5.43),(.018,.031,.015),LAMP)
        self.watcher.hide()
        self.exit_panel.clear_model_nodes()
        self.exit_panel.flatten_strong()
        self.power.flatten_strong()
        self.tracks = []
        for _ in range(24):
            mark = oval(self.root,(0,0,.01),(.088,.154,.012),STONE)
            mark.set_transparency(True)
            mark.hide()
            self.tracks.append(mark)
        self.root.set_light_off(3)
        for light, color in ((AmbientLight("starlight"), (.038,.056,.104)),
                             (DirectionalLight("moon"), (.34,.49,.88))):
            light.set_color((*color, 1))
            node = self.root.attach_new_node(light)
            if isinstance(light,DirectionalLight):
                self.moon = light
                light.set_shadow_caster(True,1024,1024)
                light.set_camera_mask(BitMask32.bit(2))
                light.get_lens().set_film_size(61,61)
                light.get_lens().set_near_far(1,102)
                node.set_pos(15,-24,34)
                node.look_at(-14,2,0)
            self.root.set_light(node, 4)
        self.fog = Fog("midwinter")
        self.fog.set_mode(Fog.M_exponential_squared)
        self.fog.set_color(.009,.015,.044)
        self.warm = self.root.attach_new_node(PointLight("nearest lantern"))
        self.warm.node().set_attenuation((1,.24,.37))
        self.root.set_light(self.warm,4)
        self.mist = []
        for i in range(4):
            mist = soft_card(self.root,"spindrift",(.48,.63,.93,.045),unlit=True)
            mist.set_billboard_point_eye()
            mist.set_scale(1.43,1,.26)
            self.mist.append(mist)
        self.fog.set_exp_density(.036)
        self.root.set_fog(self.fog, 4)
        self.snow = game.winter.snow.copy_to(self.root)
        self.snow.set_name("yard-snow")
        self.snow.set_pos(2, 2, .02)
        self.snow.set_scale(2.8, 3.4, 1.6)
        self.snow.set_render_mode_thickness(3)
        self.snow.hide(BitMask32.bit(2))
        self.reset_weather()
        self.update(0)

    def place(self, name, xyz, height, heading=0):
        anchor = (self.exit_panel if name == "iron_gate" else self.static).attach_new_node(name)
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
        self.hiding.pockets = tuple(map(tuple, self.spec["snow_pockets"]))
        self.pocket_heights = frost.terrain(self.static, self.hiding.pockets)

    def solid(self, x, y, width, depth):
        self.collision.add_box((x, y, 1), (width, depth, 4))

    def enclosure(self):
        west, south, east, north = self.spec["bounds"]
        for x,y,width,depth in ((west,2,.23,44),(east,2,.24,44),(-14,south,44,.23),(-14,north,44,.23)):
            self.solid(x,y,width,depth)
        for x,y,length,angle in ((west,south,44,0),(west,north,44,0),(west,south,20,90),
                                 (west,4,20,90),(east,south,14,90),(east,10,14,90)):
            panel = self.static.attach_new_node("frosted fence")
            panel.set_pos(x, y, 0)
            panel.set_h(angle)
            self.fence(panel, length)
        self.exit_panel = self.root.attach_new_node("iron gate")
        gate = self.place("iron_gate", (-35.94, 2, 0), 2.65, 90)
        if gate:
            gate.set_y(0)
            self.fence(gate, 4)
            for side in (-1, 1):
                rod(gate, (2, 0, .2), (2 + side * 1.94, 0, 1.73), .045, gold)
                oval(gate, (2 + side * 1.97, 0, 2.19), (.14, .14, .24), LAMP)
            box(gate, "latch", (2, 0, 1), (.32, .22, .33), gold)

    @staticmethod
    def fence(panel, length):
        for i in range(length * 2 + 1):
            x = i / 2
            width = .065 if i % 8 == 0 else .023
            rod(panel, (x, 0, 0), (x, 0, 1.77), width, IRON, n=6)
            rod(panel, (x, 0, 1.77), (x, 0, 2.04), width + .035, IRON, .002, 6)
        for z in (.49, 1.58):
            box(panel, "rail", (length / 2, 0, z), (length, .085, .075), IRON)
            box(panel, "snow", (length / 2, 0, z + .053), (length, .107, .04), SNOW)

    def porch(self):
        p = self.static
        box(p, "deck", (6.96, 2, -.16), (2.05, 4.5, .45), self.wood)
        for i in range(3):
            box(p, "tread", (5 + i * .4, 2, -.06 + .019 * i), (.4, 4.5, .14), self.wood)
        # A short dark vestibule lets the cinematics borrow just the hinged leaf.
        for side in (-1,1):
            box(p,"door jamb",(8.12,2+side*1.36,1.7),(.26,1.32,3.4),self.wood)
            box(p,"brass trim",(7.96,2+side*.76,1.2),(.08,.088,2.4),gold)
        box(p,"lintel",(8.12,2,2.9),(.26,1.5,1),self.wood)
        box(p,"vestibule",(9.58,2,1.38),(.11,4,3.2),coal)
        box(p,"threshold",(8.8,2,-.06),(1.65,4,.13),self.wood)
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
            for z, width, height in ((2.1, .81, .81), (1.33, .64, 1.12)):
                halo = soft_card(self.root, "honey halo", (1, .5, .16, .23), unlit=True)
                halo.set_pos(5.52, y, z)
                halo.set_scale(width, 1, height)
                halo.set_billboard_point_eye()
        mat = p.attach_new_node("doormat")
        mat.set_pos(7.06, 2, .078)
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
        # Keep collision positions independent of foliage detail and model overrides.
        placement = Random(79)
        rng = Random(1984)
        for side in (-1, 1):
            for i in range(15):
                x = -34.6 + i * 2.85
                y = 2 + side * placement.uniform(18.5, 21)
                h = placement.uniform(3.3, 6)
                tree = self.place("snowy_pine", (x, y, -.1), h)
                self.solid(x, y, .53, .53)
                if tree:
                    frost.pine(tree,h,rng)
        for i in range(24):
            y = -18+i*1.78+rng.uniform(-.64,.64)
            if abs(y-2)>2.5:
                tree=self.place("snowy_pine",(-37-rng.random()*4,y,0),6)
                if tree:
                    frost.pine(tree,rng.uniform(4,9),rng)
        for x, y in ((2, -1.8), (-7, 5.7), (-6.1, 5.9)):
            self.solid(x, y, .84, .84)
            frost.shadow(self.static,x,y,1.1)
            box(self.static, "crate", (x, y, .02), (.85, .85, .88), self.wood)
            for dz in (.13,.34):
                box(self.static,"iron hoop",(x,y,dz),(.876,.876,.046),IRON)
            for dx in (-.44,.44):
                box(self.static,"batten",(x+dx,y,.25),(.05,.83,.068),self.wood).set_p(23)
            box(self.static, "snow", (x, y, .49), (.88, .88, .09), SNOW)
            for offset in (-.3, .3):
                box(self.static, "band", (x + offset, y, .02), (.05, .87, .91), IRON)
        sleigh = self.place("crashed_sleigh", (*self.spec["sleigh"], -.12), 1.48, 57)
        self.solid(*self.spec["sleigh"], 2.15, 1.45)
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

    def place_model(self, *args, **kwargs):
        # Pickups share the installed house models.
        return self.game.house.place_model(*args, **kwargs)

    def room_at(self, point):
        return ("north" if point[0] < -14 else "south") + ("west" if point[1] < 2 else "east")

    def landmarks(self):
        p = self.static
        self.facade = self.root.attach_new_node("boarded entrance")
        box(self.facade,"stone",(8.15,2,1.6),(.48,5,3.6),self.wood)
        for i in range(4):
            box(self.facade,"board",(7.8,2,.51+i*.55),(.15,2.1,.26),IRON).set_p(14*(-1)**i)
        for i in range(3):
            box(self.facade,"door plank",(7.81,2,1.04+i*.48),(.12,1.74,.17),IRON).set_p(9*(-1)**i)
        self.facade.hide()
        x,y = self.spec["fountain"]
        self.solid(x,y,2.2,2.2)
        turn(p,(x,y,0),[(0,1.27),(.26,1.36),(.52,1.14),(.64,1.36),(.65,0)],STONE,22)
        rod(p,(x,y,.66),(x,y,2.22),.31,STONE,.13)
        turn(p,(x,y,2.14),[(-.11,.16),(0,.34),(.082,.35),(.11,.245),(.17,.24),(.54,.018)],IRON,32)
        for z,r in ((.58,1.35),(1.08,.31),(1.88,.24),(2.19,.35)):
            turn(p,(x,y,z),[(0,r),(.036,r+.045),(.069,r)],SNOW,36)
        frost.shadow(p,x,y,2.4)
        self.power = self.root.attach_new_node("gatehouse power")
        self.market(p)
        for task in self.spec["task_anchors"]:
            x,y=task["x"],task["y"]
            side=-1 if y<2 else 1
            title={"T1":"TOOL SHED","T2":"GENERATOR","T3":"GATE WINCH"}[task["id"]]
            for dx in (-2.15,2.15):
                box(p,"wall",(x+dx,y+side*.8,1.49),(.16,5.1,3),self.wood)
                self.solid(x+dx,y+side*.8,.16,5.1)
            box(p,"back",(x,y+side*3.35,1.5),(4.5,.15,3),self.wood)
            self.solid(x,y+side*3.35,4.5,.15)
            frost.cabin(self,x,y,side)
            box(p,"station",(x,y+side*.92,.67),(1.4,.62,1.34),IRON)
            self.solid(x,y+side*.92,1.4,.62)
            sign=p.attach_new_node(title)
            sign.set_pos(x,y-side*1.93,3.19)
            sign.set_h(180 if side<0 else 0)
            box(sign,"sign",(0,0,0),(2.86,.1,.46),IRON)
            lettering(sign,title,(0,-.071,-.11),.31,(1,.88,.64,1))
            for j in (-1,0,1):
                oval(self.power,(x+j*.63,y-side*1.85,2.4),(.12,.12,.12),LAMP)
            if task["id"]=="T2":
                self.relays = hardware.relays(p, self.root, (x,y+.59,1.284), 1.32)
                for j in range(7):
                    box(p,"radiator",(x-.57+.19*j,y+side*.57,.48),(.08,.09,.59),STONE)
            elif task["id"]=="T3":
                self.crank = hardware.winch(p,self.root,x,y+side*.89)
            else:
                self.pin_marks = hardware.lock(p, self.root, x,y-.56)
        for i,(x,y) in enumerate(self.spec["hiding"]):
            anchor=self.root.attach_new_node("shelter")
            anchor.set_pos(x,y,0)
            self.hiding.add(anchor,"alcove",{"width":1.84,"depth":1.46})
            for side in (-1,1):
                if i==0:
                    box(p,"tool chest",(x+side*1.57,y-.39,.78),(.71,.83,1.56),self.wood)
                else:
                    tree = self.place("snowy_pine",(x+side*1.17,y,0),4.7)
                    if tree:
                        frost.pine(tree,4.8+.74*side+.42*i,Random(i*73+side+22))
                if i==0:
                    self.solid(x+side*1.57,y-.39,.71,.83)
                else:
                    self.solid(x+side*1.17,y,.68,1.14)
        for x,y in ((-22,2),(-6,2)):
            frost.signpost(self,p,x,y,lettering)
        rust = surface("corroded links", (.235,.096,.037),.65,metallic=.52)
        for i in range(18):
            link = self.exit_panel.attach_new_node("chain")
            link.set_pos(-35.79,.13+i*.22,1.24-.41*sin(pi*i/17))
            link.set_hpr(90,(-1)**i*31,-17*cos(pi*i/17))
            _build_swept_tube(link, "link", [
                (.16*cos(j*pi/6),0,.071*sin(j*pi/6)) for j in range(12)
            ],.025,rust,closed=True)

    def market(self,p):
        """Three shuttered stalls give the long flanking paths some cover."""
        for x,y,h,title in ((-6,-9,180,"TOYS"),(-21,-7.75,180,"CANDLES"),(-20,15,0,"WREATHS")):
            stall = p.attach_new_node("market kiosk")
            stall.set_pos_hpr(x,y,0,h,0,0)
            self.solid(x,y,3.54,1.64)
            frost.shadow(p,x,y,2.25)
            box(stall,"counter",(0,0,.56),(3.53,1.63,1.21),self.wood)
            box(stall,"ledge",(0,0,1.17),(3.67,1.77,.11),IRON)
            box(stall,"shutters",(0,.69,1.86),(3.51,.24,1.68),self.wood)
            for i in range(-6,7):
                box(stall,"batten",(i*.265,-.828,.62),(.044,.044,1.02),IRON)
                box(stall,"awning",(i*.269,-.82,2.45),(.269,.095,.36),red if i%2 else cream)
                oval(stall,(i*.269,-.82,2.27),(.134,.051,.095),red if i%2 else cream,7)
            for side in (-1,1):
                box(stall,"oak post",(side*1.68,-.69,1.83),(.16,.17,1.33),self.wood)
                roof = box(stall,"roof",(0,side*.51,2.85),(4,1.32,.16),fir)
                roof.set_p(-side*29)
                box(stall,"snow cap",(0,side*.51,2.991),(4.05,1.35,.16),SNOW).set_p(-side*29)
                for j in range(3):
                    z = 1.23+.185+j*.303
                    box(stall,"gift",(side*(1.34-.09*j),-.19,z),(.51,.58,.35),red if j%2 else fir)
                    box(stall,"ribbon",(side*(1.34-.09*j),-.19,z),(.072,.61,.36),gold)
            lettering(stall,title,(0,-.9,.56),.29,(1,.87,.58,1))
            if title=="CANDLES":
                for k in range(-4,5):
                    base = k*.196
                    z = 1.52+.095*cos(k*2.19)
                    rod(stall,(base,-.36,1.22),(base,-.36,z),.06,cream)
                    rod(stall,(base,-.36,z),(base,-.36,z+.052),.006,coal)
                    oval(stall,(base,-.36,z+.058),(.032,.031,.071),LAMP)
            elif title=="WREATHS":
                for k in range(20):
                    a = k*pi/10
                    x0,z0 = .334*cos(a),1.75+.334*sin(a)
                    oval(stall,(x0,.365,z0),(.124,.131,.113),fir,7)
                    if k%2==0:
                        oval(stall,(x0,.241,z0),(.044,)*3,red if k%4 else gold,7)
                for side in (-1,1):
                    oval(stall,(side*.106,.192,1.46),(.14,.06,.092),red)
                    box(stall,"bow",(side*.083,.192,1.369),(.08,.044,.19),red).set_r(-side*22)
            else:
                for i in range(-1,2):
                    toy = stall.attach_new_node("clockwork soldier")
                    toy.set_pos(i*.5,-.12,1.22)
                    for side in (-1,1):
                        dx = side*.064
                        rod(toy,(dx,0,0),(dx,0,.225),.052,coal)
                        rod(toy,(2.44*dx,0,.25),(2.44*dx,0,.51),.044,red)
                        oval(toy,(dx*.72,-.121,.64),(.018,)*3,coal)
                    rod(toy,(0,0,.19),(0,0,.52),.128,red if i else fir,n=12)
                    for z in (.211,.428,.502):
                        rod(toy,(0,0,z),(0,0,z+.026),.135,gold,n=12)
                    oval(toy,(0,0,.627),(.135,)*3,cream,12)
                    rod(toy,(0,0,.71),(0,0,.904),.153,coal,.119,12)
                    oval(toy,(0,-.145,.774),(.039,)*3,gold)
            for i in range(-4,5):
                oval(self.power,(x+i*.4,y+(.91 if h else -.91),2.39),(.058,)*3,
                     LAMP if i%2 else FROST,7)
        # Suspended cable and bulbs follow the generator road. Snow and
        # sight lines stay clear below the lamps.
        for side in (-1,1):
            x = -14+side*2.08
            for y in (-10,14):
                rod(p,(x,y,2.49),(x,y,4.68),.083,IRON)
                oval(p,(x,y,4.69),(.122,)*3,SNOW)
            last = (x,-10,4.48)
            for j in range(1,29):
                u = j/28
                point = (x,-10+24*u,4.48-1.23*sin(pi*u))
                rod(p,last,point,.019,IRON,n=5)
                last = point
                if j%2:
                    a,b,c = point
                    rod(p,point,(a,b,c-.12),.033,IRON,n=6)
                    oval(self.power,(a,b,c-.163),(.073,.073,.09),LAMP if side<0 else FROST,7)

    def reset_weather(self):
        self.last_hardware = None
        self.crank.set_p(0)
        self.storm = self.time = self.track_distance = 0
        self.track_index = 0
        self.next_storm = Random(1984).uniform(28,38)
        self.power.hide()
        self.exit_panel.set_y(0)
        self.exit_panel.show()
        self.fog.set_exp_density(.036)
        self.ages = [9]*len(self.tracks)
        for mark in self.tracks:
            mark.hide()

    def weather(self, dt, run):
        from random import uniform
        hardware_state = (run.tasks.switches, tuple(run.tasks.pins))
        if self.last_hardware != hardware_state:
            self.last_hardware = hardware_state
            for on,(lever,lamp) in zip(run.tasks.switches,self.relays):
                lever.set_p(32 if on else -32)
                lamp.set_material((hardware.ON if on else hardware.OFF)[0])
            for pin, ticks in zip(self.pin_marks,run.tasks.pins):
                pin.set_r(90*ticks)
        self.time += dt
        if run.tasks.active == "T3":
            self.crank.set_p((self.crank.get_p() + 290*dt)%360)
        if self.time >= self.next_storm:
            self.next_storm += uniform(28,38)
            self.storm = 8
            run.audio.play("night_wind")
            run.audio.play("house_creak", volume=.4)
            run.audio.play("yob_jingle",run.yob.node)
        self.storm = max(0,self.storm-dt)
        run.glint.show() if self.storm or 0 < run.yob.suspicion < 1 else run.glint.hide()
        self.fog.set_exp_density(.053 if self.storm else .036)
        self.update(self.time)
        player = self.game.player
        x,y = player.body.get_pos().xy
        self.snow.set_pos(x,y,.01)
        self.snow.set_render_mode_thickness(5 if self.storm else 3)
        player.snow = not packed(x,y)
        run.noise.mask = .74 if self.storm else 1
        for enemy in run.active:
            enemy.vision = (.65 if enemy is run.yob else .7) if self.storm else 1
        if "T2" in run.tasks.done:
            self.power.show()
            self.power.set_color_scale(1,1,1,1)
            if sin(19*self.time)+sin(43*self.time)>1.94:
                self.power.hide()
        if run.tasks.unlocked:
            self.exit_panel.set_y(min(1.45,self.exit_panel.get_y()+dt*.75))
        self.track_distance += player.distance
        if player.snow and self.track_distance>.47:
            self.track_distance=0
            i=self.track_index
            self.track_index=(i+1)%len(self.tracks)
            mark=self.tracks[i]
            mark.set_pos(x+.085*(-1)**i,y,.016)
            mark.set_h(player.body.get_h())
            mark.show()
            self.ages[i]=0
        for i,age in enumerate(self.ages):
            if age<6:
                self.ages[i]+=dt
                self.tracks[i].set_alpha_scale(max(0,.59-age*.1))
                if self.ages[i]>=6:
                    self.tracks[i].hide()

    def flashlight(self, enabled):
        light = self.game.lighting.flashlight
        if enabled:
            self.root.set_light(light, 4)
        else:
            self.root.clear_light(light)

    def coal_hatch(self):
        # The cellar passage comes out just behind the grounds patrol's first step.
        spawn = self.spec["yob_spawn"]
        hatch = self.hatch = self.root.attach_new_node("coal chute")
        hatch.set_pos(spawn["x"]-.92, spawn["y"], 0)
        box(hatch, "shaft", (0,0,.028), (1.83,1.72,.055), coal)
        self.lids = []
        for side in (-1,1):
            box(hatch, "sill", (side*.93,0,.055), (.07,1.82,.11), IRON)
            pivot = hatch.attach_new_node("counterweight")
            pivot.set_y(side*.86)
            self.lids.append((pivot,side))
            for i in range(5):
                x = (i-2)*.35
                box(pivot, "plank", (x,-side*.43,.10), (.345,.85,.078), self.wood)
                box(pivot, "frost", (x,-side*.43,.14), (.34,.82,.03), SNOW)
            for x in (-.58,.58):
                box(pivot, "strap", (x,-side*.43,.11), (.09,.85,.115), IRON)
                for y in (.12,.68):
                    oval(pivot,(x,-side*y,.17),(.025,.025,.018),IRON,6)
            box(pivot, "grip", (0,-side*.74,.19), (.32,.05,.07), IRON)
            pivot.flatten_strong()

    def update(self, t):
        eye = self.game.camera
        for i,halo in enumerate(self.halos):
            halo.set_scale(.92+.07*sin(13*t+i)+.055*sin(27*t))
        if t < self.last_pool or t-self.last_pool >= .2:
            self.last_pool = t
            origin = eye.get_pos(self.root)
            closest = min(self.halos,key=lambda h:(h.get_pos()-origin).length_squared())
            self.warm.set_pos(closest.get_pos()+Vec3(0,0,-.55))
        self.warm.node().set_color((7+.41*sin(15*t),2.36,.51,1))
        for i,mist in enumerate(self.mist):
            mist.set_pos(eye,1.3*sin(.58*t+i*3),2+i*.85,-.83+.32*sin(i+t))
        self.snow.set_shader_input("time", t * 3.1)



class HouseDetails:
    def __init__(self, game):
        self.root = game.floor.root.attach_new_node("holiday details")
        self.prints = {}
        self.wood = game.floor.surfaces["wood"]
        for cls in CHARACTER_CLASSES:
            self.prints[cls.name] = self.poster(cls())
        self.dress()
        self.door_plates(game.floor)
        self.root.flatten_strong()

    def door_plates(self, floor):
        names = dict(entry="FOYER",gallery="GALLERY",dining="DINING HALL",
                     kitchen="BAKERY",pantry="PANTRY",parlor="PARLOR",
                     east="EAST HALL",trophy="TROPHY HALL",glass="GLASSHOUSE",outside="EXIT")
        for door in floor.spec["doorways"]:
            x,y = door["x"],door["y"]
            vertical = door["orientation"]=="north-south"
            for side in (-1,1):
                # +Y is the far side of a plate facing the player at -Y.
                dx,dy = (side,0) if vertical else (0,side)
                room = floor.room_at((x+dx,y+dy)) or "outside"
                if room=="outside" and door["id"]!="exit_door":
                    continue
                plaque = self.root.attach_new_node("room marker")
                plaque.set_pos_hpr(x-.34*dx,y-.34*dy,2.647,
                                   -90*side if vertical else 90*(1-side),0,0)
                box(plaque,"gilt",(0,0,0),(1.54,.091,.321),gold)
                hue = red if room in ("kitchen","parlor","outside") else fir
                box(plaque,"velvet",(0,-.053,0),(1.49,.024,.277),hue)
                for s in (-1,1):
                    box(plaque,"star",(s*.678,-.074,0),(.069,.024,.069),gold).set_r(45)
                lettering(plaque,names[room],(0,-.078,-.058),.15,(1,.86,.54,1))

    def hang(self, floor, selected=None):
        slots = iter(((5.8, 4, 180), (11.45, 0, 180), (16, 14.7, -90), (3.2, 36, 0)))
        for name, frame in self.prints.items():
            frame.detach_node()
            if selected and name != selected:
                x, y, heading = next(slots)
                frame.reparent_to(floor.root)
                floor.mount_frame(frame,x,y,heading,1.94,.06,3*sin(x))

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
        for x, y in ((10, .29), (2, 19.71), (19, 39.71), (3.4, 4.29), (26, 43.71)):
            window = p.attach_new_node("boarded window")
            window.set_pos(x, y, 1.76)
            window.set_h(180 if y < 5 else 0)
            box(window, "ice", (0, 0, 0), (1.44, .045, 1.87), FROST)
            for i in range(3):
                plank = box(window, "board", (0, -.07, .48*(i-1)), (1.71, .07, .17), self.wood)
                plank.set_r(12 if i % 2 else -9)
            shaft = soft_card(window, "moonbeam", (.31, .56, 1, .12), unlit=True)
            from panda3d.core import ColorBlendAttrib
            shaft.set_attrib(ColorBlendAttrib.make(ColorBlendAttrib.M_add,
                              ColorBlendAttrib.O_incoming_alpha, ColorBlendAttrib.O_one))
            shaft.set_pos(0, -.77, -.48)
            shaft.set_p(-38)
            shaft.set_scale(.88, 1, 1.54)
        plaque = p.attach_new_node("award")
        plaque.set_pos(1.54, 35.69, 1.66)
        box(plaque, "frame", (0, 0, 0), (1.42, .06, .66), gold)
        lettering(plaque, "INCIDENT  /  DEC 1984\nSanta", (0, -.04, .03), .093)
        oval(p, (11, .35, .15), (.135, .054, .14), self.wood)
        for x in (10.955, 11.045):
            oval(p, (x, .401, .15), (.018, .015, .021), coal)
        rod(p, (11, .35, .24), (11.13, .35, .41), .135, red, .012)
        oval(p, (11.13, .35, .41), (.044,)*3, cream)

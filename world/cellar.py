"""The winding house below the estate. The south cage is both start and finish."""
from math import cos, pi, sin

from panda3d.core import AmbientLight, NodePath, PointLight

from entities.characters import missing_friends
from graphics.atmosphere import soft_card
from graphics.geometry import box_mesh as box, oval, rod, surface
from systems.stealth import Hiding
from world.collision import CollisionWorld
from world import plant, hardware
from world.hardware import BRASS, IVORY, OFF, ON, RUBBER, STEEL
from world.traversal import Hazards
from world.winter import LAMP, lettering

EMBER = surface("firebrick", (.42,.072,.031), .82)
ICE = surface("porcelain", (.19,.48,.64), .3, emission=(.36,1.76,3))
IRON = surface("oxidized iron", (.145,.163,.183), .67, metallic=.42)
WARNING = surface("warning", (.91,.04,.01),.3,emission=(5,.014,.003))


class ReliefValve:
    """Steam drains sprint stamina, but a pursuer can be lured across the same grate."""

    def __init__(self, root, x, y, offset):
        self.x,self.y,self.offset = x,y,offset
        self.node = root.attach_new_node("steam grate")
        self.node.set_pos(x,y,0)
        frame = self.node.attach_new_node("drain")
        box(frame,"bed",(0,0,.004),(2.55,.94,.01),RUBBER)
        for i in range(-10,11):
            box(frame,"slat",(i*.117,0,.013),(.068,.86,.017),IRON)
        frame.flatten_strong()
        self.strip = self.node.attach_new_node("warning strips")
        for s in (-1,1):
            box(self.strip,"rim",(0,s*.46,.023),(2.59,.052,.04),OFF)
        self.strip.flatten_strong()
        self.steam = self.node.attach_new_node("steam")
        self.clouds = []
        for i in range(13):
            cloud = soft_card(self.steam,"plume",(.76,.82,.94,.42),unlit=True)
            cloud.set_billboard_point_eye()
            self.clouds.append(cloud)
        self.mode = None

    def update(self, g, t, powered):
        phase = (t+self.offset)%5.6
        mode = 0 if not powered else 1 if phase<3.1 else 2 if phase<4.28 else 3
        if self.mode != mode:
            self.mode = mode
            self.strip.set_material((OFF,ON,LAMP,WARNING)[mode][0],2)
            self.hit_player = self.hit_boss = False
            if mode == 3:
                self.steam.show()
                g.round.audio.play("steam_vent",self.node,volume=.62)
            else:
                self.steam.hide()
        if mode != 3:
            return
        for i,cloud in enumerate(self.clouds):
            u = (t*1.83+.391*i)%1
            cloud.set_pos((i-6)*.18+.13*sin(i+t*4),.15*cos(i),.08+1.86*u)
            cloud.set_scale(.23+.5*u,1,.64+.43*u)
            cloud.set_alpha_scale(1-u*u)

        def inside(node):
            return abs(node.get_x()-self.x)<1.35 and abs(node.get_y()-self.y)<.57

        boss = g.round.yob
        if not self.hit_boss and inside(boss.node):
            self.hit_boss = True
            boss.shock()
            boss.stun = 2.4
            g.round.audio.play("yob_growl",boss.node)
        if not self.hit_player and inside(g.player.body):
            self.hit_player = True
            g.player.stamina = 0
            g.player.exhausted = True
            g.player.shake = .14
            g.round.noise.emit_noise((self.x,self.y),18,kind="task")
            g.ledger.guide.tell("Steam! Cross on green, or lure him onto the grate.",2)


class Cellar:
    basement = True

    def __init__(self, game):
        self.game = game
        self.root = NodePath("03 - Winding house")
        self.visuals = self.root.attach_new_node("plant")
        self.place_model = game.house.place_model
        self.surfaces = game.house.surfaces
        self.doors = []
        self.collision = CollisionWorld(self.root)
        self.collision.route_step = .5
        self.hiding = Hiding(self.root)
        self.spec = dict(
            rooms=[dict(id="entry", x=-2, y=0, width=4, depth=3)],
            enemies={"the_yob":dict(height=2.24, radius=.58)},
            yob_spawn=dict(x=0,y=19),
            patrol_waypoints=[dict(x=x,y=y) for x,y in (
                (-9.5,18),(-10,9),(-4,4),(0,11),(7,9),(10,20),(0,22))],
            task_anchors=[dict(id=key,x=x,y=y,z=.42,area=area,name=name)
                          for key,x,y,area,name in (
                              ("T1",-10,14,"West","Prime boiler"),
                              ("T2",10,14,"East","Wire relay"),
                              ("T3",0,24,"North","Signal lock"))],
            doorway_size=dict(width=2.7),
            doorways=[dict(id="cage",x=0,y=3,orientation="east-west",starts_locked=True),
                      *(dict(id=str(x),x=x,y=10,orientation="east-west") for x in (-6,6))],
            cursed_gift=(0,-8,-5), ornaments=[(-3.5,4,.097),(6,20,.097),(-10,21,.097),(9.5,4,.097)],
            hazards=[(-9,10),(0,8),(9,10)],
            wire_kits=[(3,4,.15),(-4.5,20,.15)])
        self.hazards = Hazards(self)
        self.lights = []
        self.signals = {}
        self.valves = [ReliefValve(self.root,x,y,i*1.63)
                       for i,(x,y) in enumerate(((0,14),(-6,9),(6,9)))]
        self.lamps = [(-10,13), (10,13), (0,23), (0,3), (-6,8), (6,8), (-5,18), (5,18)]
        self.build()
        plant.routes(self.visuals,lettering,LAMP,ICE)
        plant.carts(self)
        self.visuals.flatten_strong()
        self.root.set_light_off(3)
        ambient = AmbientLight("blue hour")
        ambient.set_color((.064,.081,.123,1))
        self.root.set_light(self.root.attach_new_node(ambient),4)
        for i in range(2):
            light = self.root.attach_new_node(PointLight("work lamp"))
            light.node().set_attenuation((1,.23,.19))
            self.root.set_light(light,4)
            self.lights.append(light)
        self.last = None
        self.opened = 0

    def room_at(self, point):
        x,y = point
        return "lift" if y<7 else "boiler" if x<-4 else "relay" if x>4 else "hoist"

    def solid(self,x,y,w,d,h,mat):
        center, size = (x,y,h/2), (w,d,h)
        box(self.visuals,"bulkhead",center,size,mat)
        self.collision.add_box(center,size)

    def build(self):
        p = self.visuals
        wood = self.surfaces["wood"]
        for i in range(52):
            box(p,"deck",(0,.25+i*.5,-.106),(24,.493,.21),wood)
        box(p,"roof",(0,13,4.62),(24,26,.26),RUBBER)
        for side in (-1,1):
            self.solid(12*side,13,.4,26,4.6,wood)
            self.solid(0,13+13*side,24,.4,4.6,wood)
            for i in range(4):
                x = side*(2+.4*i)
                rod(p,(x,0,4.04),(x,26,4.04),.14,BRASS if i==1 else STEEL)
            for y in range(2,26,4):
                x = 11.55*side
                box(p,"upright",(x,y,2.2),(.39,.44,4.4),IRON)
                rod(p,(x,y,2.8),(x-side*2,y,4.42),.13,STEEL)
                box(p,"girder",(side*6,y,4.28),(12,.33,.28),IRON)
            for z in (.46,.77,3.1):
                rod(p,(11.38*side,0,z),(11.38*side,26,z),.103,BRASS)
            # Offset baffles break sight lines and leave a route around either end.
            for x,y,w,d in ((4,8,.5,6),(7.5,16,5,.55),(3,20,.55,5),(8,6,3,.52)):
                self.solid(side*x,y,w,d,3.52,wood)
                for z in (.31,2.93,3.43):
                    box(p,"band",(side*x,y,z),(w+.09,d+.09,.13),IRON)
            for x,y in ((6,12),(8,21),(2,14)):
                x *= side
                self.collision.add_box((x,y,1.52),(2,2,3.04))
                rod(p,(x,y,.1),(x,y,2.99),1.05,EMBER if side<0 else IRON,1.05,20)
                oval(p,(x,y,3),(1.05,1.05,.42),STEEL)
                for z in (.24,1.62,2.92):
                    rod(p,(x,y,z),(x,y,z+.12),1.095,BRASS,1.095,20)
                rod(p,(x,y,3),(x,y,4.5),.24,STEEL)
                plant.boiler(p,x,y,side<0,LAMP if side<0 else ICE)
            # Open maintenance benches can be crawled under to break a pursuit.
            x = side*7
            box(p,"bench",(x,18,1.12),(2.6,1.5,.15),wood)
            self.collision.add_box((x,18,1.12),(2.6,1.5,.15))
            for dx in (-1.16,1.16):
                self.solid(x+dx,18,.17,1.5,1.08,STEEL)
            hide = self.root.attach_new_node("bench")
            hide.set_pos(x,18,0)
            self.hiding.add(hide,"hiding_table",dict(width=2.14,depth=1.46))
        self.solid(0,1.18,4.8,2,3.62,IRON)
        # Leave the lift visible through the bars, with the friends standing on deck.
        self.collision.add_box((0,2.84,1.5),(4.8,1.25,3))
        plant.lift(p,wood,LAMP,lettering)
        self.grate = self.root.attach_new_node("lift gate")
        for i in range(-10,11):
            rod(self.grate,(i*.231,3.44,0),(i*.231,3.44,3.64),.025,STEEL)
        for z in (.12,2.31,3.5):
            box(self.grate,"latch",(0,3.44,z),(4.8,.11,.14),BRASS)
        self.grate.flatten_strong()
        self.code_lights = []
        for a in self.spec["task_anchors"]:
            x,y,key = a["x"],a["y"],a["id"]
            self.solid(x,y+.51,1.58,.7,2.56,IRON)
            box(p,"panel",(x,y+.109,1.31),(1.41,.135,1.68),RUBBER)
            plant.plate(p,a["name"].upper(),(x,y,2.14),1.86,STEEL,lettering)
            for k in range(5):
                box(p,"louver",(x,y+.018,.249+.058*k),(.94,.062,.023),STEEL)
            for side in (-1,1):
                rod(p,(x+side*.743,y+.124,.045),(x+side*.743,y+.124,2.46),.055,BRASS)
                rod(p,(x+side*.62,y+.51,2.49),(x+side*.62,y+.51,4.47),.077,STEEL)
            self.signals[key] = oval(self.root,(x,y+.26,2.605),(.154,.14,.17),LAMP)
            if key=="T2":
                self.relays = hardware.relays(p,self.root,(x,y-.003,1.21),1.5)
            elif key=="T3":
                for i in range(3):
                    dx = x+(i-1)*.43
                    hardware.disc(p,dx,y+.052,1.31,.194,BRASS,.12)
                    hardware.disc(p,dx,y-.071,1.31,.16,STEEL,.036)
                    lamp = oval(self.root,(dx,y-.096,1.31),(.13,.089,.13),hardware.CABLE[i],16)
                    self.code_lights.append(lamp)
                    lettering(p,str(i+1),(dx,y-.04,.86),.21,(1,.81,.56,1))
            else:
                # Face the gauge into the aisle above a working handwheel.
                face = p.attach_new_node("boiler meter")
                face.set_pos_hpr(x,y-.086,1.618,180,0,0)
                moving = self.root.attach_new_node("boiler readout")
                moving.set_pos_hpr(x,y-.086,1.618,180,0,0)
                self.needle = hardware.gauge(face,moving,(0,0,0))
                self.wheel = self.root.attach_new_node("handwheel")
                self.wheel.set_pos(x,y-.25,1.02)
                hardware.disc(p,x,y+.13,1.02,.096,BRASS,.43)
                for j in range(20):
                    a,b = j*pi/10,(j+1)*pi/10
                    start = (.351*cos(a),0,.351*sin(a))
                    rod(self.wheel,start,(.351*cos(b),0,.351*sin(b)),.04,EMBER)
                    if j%5==0:
                        rod(self.wheel,(0,0,0),start,.028,BRASS)
                rod(self.wheel,(0,0,.351),(0,-.105,.351),.038,IVORY)
                self.wheel.flatten_strong()
        for x,y in self.lamps:
            rod(p,(x,y,3.45),(x,y,4.5),.033,RUBBER)
            rod(p,(x,y,3.27),(x,y,3.6),.47,STEEL,.12)
            oval(p,(x,y,3.24),(.28,.28,.095),ICE if x>0 else LAMP)
            tint = (.35,.7,1,.22) if x>0 else (1,.42,.15,.22)
            halo = soft_card(self.root,"lamp glow",tint,unlit=True)
            halo.set_pos(x,y,3.21)
            halo.set_billboard_point_eye()
            halo.set_scale(1.12)
            pool = soft_card(self.root,"spill",(*tint[:3],.125),unlit=True)
            pool.set_pos(x,y,.003)
            pool.set_p(-90)
            pool.set_scale(3)

    def update(self, t, tasks):
        g = self.game
        x,y = g.player.body.get_pos().xy
        nearest = sorted(self.lamps,key=lambda a:(x-a[0])**2+(y-a[1])**2)[:2]
        for lamp,(lx,ly) in zip(self.lights,nearest):
            lamp.set_pos(lx,ly,3.08)
            color = (9, .44,.13) if tasks.unlocked and sin(7*t)>0 else (
                (1.1,3.36,6) if lx>0 else (6,2.24,.72))
            lamp.node().set_color((*color,1))
        pressure = tasks.needle if tasks.active=="T1" else 0
        self.needle.set_r(-119+76*min(3,tasks.steps("T1")+pressure))
        self.wheel.set_r(90*(tasks.steps("T1")+pressure))
        state = (frozenset(tasks.done),g.player.flashlight_on,tasks.switches,tasks.lit)
        if state != self.last:
            self.last = state
            for key,lamp in self.signals.items():
                locked = key=="T3" and len(tasks.done)<2
                lamp.set_material((OFF if locked else ON if key in tasks.done else LAMP)[0],1)
            for on,(lever,lamp) in zip(tasks.switches,self.relays):
                lever.set_p(-41 if on else 41)
                lamp.set_material((ON if on else OFF)[0],1)
            for i,lamp in enumerate(self.code_lights):
                lamp.set_material((ON if tasks.unlocked else hardware.CABLE[i])[0],1)
                gain = 4 if tasks.lit==i+1 else .3 if len(tasks.done)<2 else 1
                lamp.set_color_scale(gain,gain,gain,1)
            if g.player.flashlight_on:
                self.root.set_light(g.lighting.flashlight,4)
            else:
                self.root.clear_light(g.lighting.flashlight)
        for valve in self.valves:
            valve.update(g,t,"T1" in tasks.done)
        if not tasks.unlocked:
            self.opened = t
        self.grate.set_z(min(3,(t-self.opened)*3.6))
        for i,name in enumerate(missing_friends(g.player.character.name)):
            g.cast.pose(name,self.root,((i-1.5)*1.03,2.73,.05),180,t+.73*i,
                        turn=16*sin(t+i),reach=64 if tasks.unlocked else 0)

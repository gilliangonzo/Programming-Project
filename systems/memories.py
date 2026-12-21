"""The four recordings on the camcorder outside the house."""

from math import sin, pi, exp

from panda3d.core import PointLight, TextNode, Vec3

from entities.characters import CHARACTER_CLASSES, missing_friends
from entities.player import smooth
from graphics.geometry import box_mesh, oval
from graphics.starling import spark
from graphics.tape import Playback
from graphics.cinema import Performance, handheld
from ui.hud import card
from ui.menus import GOLD
from world.hardware import BRASS, CABLE, OFF, ON, STEEL
from world.winter import LAMP, lettering


class Cast:
    """Reuse the same articulated models across the memories and the cellar."""

    def __init__(self, g):
        self.models = {cls.name: cls().load_or_build_model(g.loader) for cls in CHARACTER_CLASSES}
        self.parts = {cls.name: Performance(self.models[cls.name],cls()) for cls in CHARACTER_CLASSES}

    def pose(self, name, *args, **kwargs):
        return self.parts[name].pose(*args, **kwargs)

    def clear(self):
        for model in self.models.values():
            model.clear_color()
            model.detach_node()


class Scope:
    def __init__(self, g):
        self.root = g.render2d.attach_new_node("cinemascope")
        self.root.set_bin("fixed", 8)
        for a,b in ((.8,1),(-1,-.8)):
            card(self.root, "matte", (-1,1,a,b), (0,0,0,1))
        self.caption_pose = g.menus.objective.get_transform()
        g.menus.objective.set_scale(.061)
        g.menus.objective.set_z(-.915)
        g.menus.strip.hide()
        self.label = g.menus.text(g.menus.pages["INTRO"], "", -1.47,.856,.048,GOLD)
        self.label.node().set_align(TextNode.A_left)

    def remove(self, g):
        self.label.remove_node()
        self.root.remove_node()
        g.menus.objective.set_transform(self.caption_pose)
        g.menus.strip.show()


class Memories:
    LENGTH = 25.75
    STOPS = (8.6, 13.0)

    def __init__(self, g):
        self.g = g
        self.friends = missing_friends(g.player.character.name)
        self.root = g.yard.root.attach_new_node("earlier that night")
        self.root.hide()
        self.scope = Scope(g)
        self.playback = Playback(g)
        self.full = g.round.ornaments.held == 2
        self.cast = g.cast
        self.sequence = g.round.tasks.melody[:3]
        self.solved = self.pressed = 0
        self.waiting = False
        self.clock = self.error = 0
        self.last = None
        self.boss = g.outdoor.yob.node
        self.pose = self.boss.get_transform()
        self.ball = oval(self.root,(0,0,0),(.094,)*3,OFF,15)
        self.burst = spark(self.root)
        self.panel = self.root.attach_new_node("coded call box")
        self.panel.set_pos(-14, 16.18, 1.26)
        box_mesh(self.panel, "cabinet", (0,0,0), (1.86,.26,.84), STEEL)
        lettering(self.panel,"EMERGENCY   /   LINE 05",(0,-.144,.257),.089,(1,.8,.53,1))
        self.lamps = []
        for i,x in enumerate((-.58,0,.58)):
            oval(self.panel,(x,-.142,0),(.181,.051,.181),BRASS,18)
            lamp = oval(self.panel,(x,-.18,0),(.148,.065,.148),CABLE[i],18)
            glow = spark(self.panel)
            glow.set_pos(x,-.26,0)
            glow.set_scale(.54)
            lettering(self.panel,str(i+1),(x,-.15,-.34),.15,(1,.9,.62,1))
            self.lamps.append((lamp,glow))
        self.fill = self.root.attach_new_node(PointLight("phone light"))
        self.fill.node().set_attenuation((1,.48,.55))
        self.fill.node().set_color((3.2,2.35,1.65,1))
        self.root.set_light(self.fill, 6)

    def key(self, key):
        if not self.waiting:
            return
        r = self.g.round
        if self.solved == 0:
            if key not in (1,2,3):
                return
            if key != self.sequence[self.pressed]:
                r.audio.play("sabotage_zap",volume=.37)
                self.pressed = 0
                self.error = .62
                self.clock = 0
                return
            r.audio.play("task_tick",pitch=.64+.28*key)
            self.pressed += 1
            if self.pressed < len(self.sequence):
                return
            r.tasks.saved["T3"] = 1
            r.audio.play("task_complete")
        elif key == "q":
            r.ornaments.held = min(2, r.ornaments.held+1)
        else:
            return
        self.solved += 1
        self.waiting = False

    def update(self, u, dt):
        g, cast = self.g, self.cast
        self.root.show()
        self.clock += dt
        self.error = max(0,self.error-dt)
        for model in cast.models.values():
            model.hide()
        self.ball.hide()
        self.burst.hide()
        self.boss.hide()
        self.panel.hide()
        a,b,c,d = self.friends
        drop = u-20.55
        roll = 0
        for beat, sound, volume in ((4.17,"tape_transport",.36),(10.48,"tape_transport",.32),
                                     (16.19,"tape_transport",.42),(19.84,"yob_jingle",.67),
                                     (20.51,"vault_thud",.75),(21.09,"tape_impact",.74),
                                     (21.35,"yob_laugh",.91)):
            if u-dt < beat <= u and not self.waiting:
                g.round.audio.play(sound,volume=volume)
        if u < 4.2:
            title = "21:04    /    " + a.upper() + "    /    NORTH GATE"
            line = f'{a}: "We made it. Come to the north gate."'
            for i,name in enumerate(self.friends):
                cast.pose(name,self.root,(-34.32+(i%2)*.38,1.07+i*.59,0),82+i*9,u+i,
                          reach=72 if not i else 0,turn=18*sin(u*2+i))
            eye = Vec3(-30.4-.44*u,.6+.2*u,1.17+.11*u)
            aim = Vec3(-34.2,2.1,1.24)
            fov = 59
            if u > 2.32:
                line = f'{b}: "Wait. Who played that back? Nobody touched the camera."'
        elif u < 10.5:
            title = "21:12    /    " + b.upper() + "    /    GENERATOR"
            self.panel.show()
            v = smooth((u-4.2)/3.16)
            cast.pose(b,self.root,(-15.18,15.74,0),30,u,turn=38,reach=69*v)
            eye = Vec3(-14.63+.63*v,12.3+1.39*v,1.65-.36*v)
            aim = Vec3(-14.52+.52*v,16.18,1.27)
            fov = 54
            line = f'{b}: "I thought it was a phone. It plays the tune from the tree."'
            beat = ((self.clock if self.waiting else u-5.95) % 3.48)/.71
            lit = self.sequence[int(beat)] if u>=5.95 and beat < 3 and beat%1 < .71 else None
            if lit and self.last != lit and not self.solved:
                g.round.audio.play("task_tick",pitch=.64+.28*lit)
            self.last = lit
            for i,(lamp,glow) in enumerate(self.lamps):
                on = lit == i+1 and not self.solved
                lamp.set_material((ON if self.solved else LAMP if on else CABLE[i])[0],1)
                glow.show() if on else glow.hide()
            if u >= 5.95:
                line = "Watch the three flashes. Remember their order."
            if self.waiting:
                prefix = "Try again" if self.error else "Repeat the flashes"
                entered = "   ".join(str(n) for n in self.sequence[:self.pressed])
                line = f"{prefix}    [1]    [2]    [3]      /      {entered}" + "   _"*(3-self.pressed)
            if self.solved:
                line = "Tree lights   /   First sequence restored"
        elif u < 16.2:
            title = "21:21    /    " + c.upper() + "    /    THE FOUNTAIN"
            v = max(0,u-13)
            self.boss.show()
            self.boss.set_pos_hpr(-18.7+1.28*smooth(v/2.6),2.45+1.39*smooth(v/2.4),0,
                                  -91+66*smooth(v/.76),0,0)
            cast.pose(c,self.root,(-11.5+.44*v,1.06-.32*v,0),-89,u,min(1,v),
                      reach=101*sin(pi*smooth(v/.54)))
            eye = Vec3(-9.3,-.24+.12*sin(u),1.76)
            aim = Vec3(-13.1,1.53,1.26)
            fov = 64
            line = f'{c}: "He found us. Stay low. I’ll draw him away from the others."'
            if self.waiting:
                line = "[Q]   Throw the ornament past the fountain"
            if v < .7:
                self.ball.show()
                self.ball.set_pos(-11.86-6.1*v,1.19+5.46*v,1.2+2.6*v-5.95*v*v)
            elif v < .7+dt:
                g.round.audio.play("ornament_shatter")
                g.round.audio.play("yob_growl",volume=.46)
            if v >= .7:
                self.burst.show()
                self.burst.set_pos(-16.12,5,.25)
                self.burst.set_scale(1.5*(1-smooth((v-.7)/.48)))
                line = "He follows breaking glass.   /   " + ("Pockets full" if self.full else "+1 ornament")
        else:
            title = "21:33    /    " + d.upper() + "    /    COAL HATCH"
            v = u-16.2
            grab = smooth((drop+.51)/.89)
            carry = smooth((drop-.57)/3.77)
            cast.pose(d,self.root,(-27.56-.16*grab-.29*carry,6.66+.2*grab,
                      .52*grab-2.64*carry),-71+134*smooth((v-2)/1.4),u,
                      speed=.42*grab,reach=118*grab,lean=13*(1-smooth(v/2))+29*grab)
            push = min(4.35,v)
            eye = Vec3(-23.4-.31*push,6.4,1.03+.13*push)
            aim = Vec3(-27.8,7,1.32)
            fov = 47
            self.boss.show()
            self.boss.set_pos_hpr(-28.22+.51*grab-.25*carry,7.49-.19*grab,
                                  -2.18*(1-smooth((v-1.3)/2))-2.19*carry, -98-20*grab,0,0)
            for lid,side in g.yard.lids:
                lid.set_p(-side*103*smooth((v-1.2)/.61)*(1-smooth((drop-4.4)/.52)))
            if v-dt < 1.26 <= v:
                g.round.audio.play("door_break")
            line = f'{d}: "I thought it was a way out. I could hear you calling."'
            if v > 3.08:
                line = f'Santa: "We made it. Come to the north gate."'
            if drop >= 0:
                # Free fall, one short rebound, then a scuff across the snow.
                flight = min(.54,drop)
                after = max(0,drop-.54)
                rebound = min(.234,after)
                eye.x -= .41*flight+.21*(1-exp(-8*after))
                eye.y += .57*flight
                eye.z -= 4.905*flight*flight
                eye.z += 1.148*rebound-4.905*rebound*rebound
                roll = 119*flight + 13*exp(-10*after)*sin(32*after)
                aim.z += .27*sin(flight*9)-.52*smooth(drop/.66)
                fov += 8*smooth(drop/.54)
                line = f'{d}: "Run!"' if drop < .8 else ""
                if drop-dt < 4.89 <= drop:
                    g.round.audio.play("door_slam",volume=.68)
        if not self.boss.is_hidden() and g.outdoor.yob.visual:
            visual = g.outdoor.yob.visual
            state = "attack" if -.48<drop<.52 else "walk" if 13.5<u<15.84 else "idle"
            visual.update(dt,state,u*7,self.clock,.93,1)
        self.scope.label.node().set_text(title)
        g.camera.set_pos(g.render,eye)
        g.camera.look_at(g.render,aim)
        g.camera.set_r(g.render,roll)
        g.camLens.set_fov(fov)
        handheld(g,self.clock,.48,mix=1-smooth((drop+.52)/.51))
        self.fill.set_pos(eye+Vec3(0,0,.8))
        g.yard.snow.set_pos(eye.x,eye.y,0)
        g.yard.update(self.clock)
        flash = 1-smooth(min(abs(u-cut) for cut in (0,4.2,10.5,16.2,self.LENGTH))/.16)
        self.playback.update(dt,u,drop,flash)
        g.menus.veil.set_color(.014,.022,.047,flash)
        g.menus.caption(line)

    def close(self):
        self.playback.stop()
        self.cast.clear()
        self.boss.hide()
        self.boss.set_transform(self.pose)
        self.root.remove_node()
        for lid,side in self.g.yard.lids:
            lid.set_p(0)
        self.g.yard.snow.set_pos(2,2,0)
        self.scope.label.node().set_text("")

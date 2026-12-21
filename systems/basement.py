"""The trap at the north gate, the five-person lift and Christmas morning."""

from math import pi, sin

from panda3d.core import AmbientLight, NodePath, PointLight, Vec3, Vec4

from entities.characters import missing_friends
from entities.player import smooth
from graphics.geometry import box_mesh as box, oval, rod, surface
from graphics.morning import Road
from graphics.starling import spark
from systems.memories import Scope
from graphics.cinema import handheld
from graphics.impact import Impact
from graphics.furnace import Furnace
from graphics.awakening import Awakening, ramp
from world.hardware import BRASS, IVORY, OFF, ON, STEEL
from world.winter import LAMP, lettering


class Ending:
    REVEAL = 32
    CAPTURE = 21 + REVEAL
    DAWN = 9
    DURATION = 24

    def __init__(self, game):
        self.game = game
        self.active = False
        self.ink = Impact(game)
        self.road = Road()
        self.cellar = NodePath("coal cellar")
        self.cellar.set_fog_off(6)
        self.cellar.set_light_off(6)
        self.build_cellar()
        self.furnace = Furnace(self.cellar)
        self.performance = None

    def build_cellar(self):
        root = self.cellar
        masonry = root.attach_new_node("vault")
        wood = self.game.house.surfaces["wood"]
        brick = [surface("soot",c,.94) for c in ((.26,.107,.063),(.19,.091,.066),(.235,.132,.085))]
        for x in (-3.4,3.4):
            for j in range(13):
                for k in range(19):
                    box(masonry,"brick",(x,-10+k*.9+.45*(j%2),.18+j*.36),
                        (.29,.884,.346),brick[(j*17+k*5)%3])
            for y in range(-9,7,3):
                box(masonry,"oak brace",(x*.89,y,2.18),(.29,.31,4.4),wood)
                if y <= 0:
                    rod(masonry,(x*.88,y,2.6),(x*.56,y,4.13),.17,wood)
            for z in (.4,.68,3.61):
                rod(masonry,(x*.8,-10,z),(x*.8,6,z),.081,STEEL)
        for k in range(40):
            box(masonry,"floorboard",(0,-10+.41*k,-.11),(6.8,.404,.21),wood)
        for y in range(-9,1,3):
            box(masonry,"rafter",(0,y,4.19),(6.32,.29,.27),wood)
        for y in (-10,5.9):
            box(masonry,"wall",(0,y,2.24),(7,.25,4.6),wood)
        for y in (-7,-2,4):
            for side in (-1,1):
                x = side*2.82
                oval(masonry,(x,y,2.42),(.105,.105,.252),LAMP)
                for z in (2.16,2.66):
                    box(masonry,"lamphouse",(x,y,z),(.3,.3,.092),STEEL)
        for x in (-2.28,2.28):
            box(masonry,"hoist",(x,1.97,3.3),(.28,3.7,6.6),STEEL)
            for i in range(32):
                oval(masonry,(x*.91,.58,.13+i*.186),(.068,.07,.123),BRASS,7)
        masonry.flatten_strong()
        self.deck = root.attach_new_node("freight lift")
        box(self.deck,"platform",(0,2,.043),(4.41,3.5,.09),wood)
        box(self.deck,"back",(0,3.66,1.7),(4.4,.14,3.45),wood)
        box(self.deck,"sign",(0,3.51,2.36),(3.46,.11,.54),STEEL)
        lettering(self.deck,"COAL LIFT    /    05",(0,3.438,2.27),.26,(1,.76,.38,1))
        self.grate = self.deck.attach_new_node("safety grille")
        for i in range(-9,10):
            rod(self.grate,(i*.224,.35,0),(i*.224,.35,3.52),.026,STEEL)
        for z in (.15,2.17,3.21):
            box(self.grate,"crossbar",(0,.35,z),(4.26,.12,.14),BRASS)
        self.grate.flatten_strong()
        self.crank = self.deck.attach_new_node("main crank")
        self.crank.set_pos(.21,.88,1.13)
        box(self.deck,"pedestal",(.21,.76,.54),(.23,.14,1.01),STEEL)
        for j in range(12):
            a,b = j*pi/6,(j+1)*pi/6
            rod(self.crank,(.216*sin(a),0,.216*sin(a+pi/2)),
                (.216*sin(b),0,.216*sin(b+pi/2)),.024,BRASS)
        rod(self.crank,(0,0,-.216),(0,0,.216),.024,STEEL)
        rod(self.crank,(-.216,0,0),(.216,0,0),.024,STEEL)
        rod(self.crank,(0,0,.216),(0,.14,.216),.032,IVORY)
        self.crank.flatten_strong()
        self.handles = []
        self.indicators = []
        for x in (-1.58,-.78,.78,1.58):
            box(self.deck,"brake",(x,1.45,.52),(.46,.26,.9),STEEL)
            lamp = oval(self.deck,(x,1.29,.8),(.087,.051,.087),OFF)
            arm = self.deck.attach_new_node("brake lever")
            arm.set_pos(x,1.47,.94)
            rod(arm,(0,0,0),(0,0,.37),.032,BRASS)
            rod(arm,(-.16,0,.37),(.16,0,.37),.045,IVORY)
            self.handles.append(arm)
            self.indicators.append(lamp)
        ambient = AmbientLight("cold stone")
        ambient.set_color((.085,.111,.182,1))
        root.set_light(root.attach_new_node(ambient),7)
        self.red = root.attach_new_node(PointLight("furnace"))
        self.red.set_pos(0,-3.65,1.63)
        self.key = self.deck.attach_new_node(PointLight("shaft"))
        self.key.set_pos(-.72,.82,2.58)
        for lamp in (self.red,self.key):
            lamp.node().set_attenuation((1,.32,.43))
            root.set_light(lamp,7)
        self.motes = [spark(root) for _ in range(25)]

    def end_reveal(self):
        self.ink.show(0)
        if self.performance is not None:
            self.performance.release()
            self.performance = None
            self.red.set_y(-3.65)
            self.furnace.root.hide()
            self.game.round.audio.stop("awakening")

    def stop(self):
        self.end_reveal()
        if not self.active:
            return
        g = self.game
        self.active = False
        self.road.root.detach_node()
        self.cellar.detach_node()
        self.cellar.show()
        self.scope.remove(g)
        g.cast.clear()
        g.floor.root.show()
        g.yard.exit_panel.set_y(self.gate)
        self.boss.reparent_to(g.cellar.root)
        self.boss.set_transform(self.pose)
        self.boss.hide()
        if self.santa.visual:
            self.santa.visual.transform(1)
            self.santa.visual.reset()
        g.camera.clear_transform()
        g.camLens.set_fov(g.player.fov)

    def start(self, escape=False):
        g = self.game
        self.active = True
        self.report_started = False
        g.menus.file.still = None
        self.hero = g.player.character.name
        self.friends = missing_friends(self.hero)
        self.phase = "escape" if escape else "capture"
        self.elapsed = 0
        self.gate = g.yard.exit_panel.get_y()
        self.scope = Scope(g)
        self.deck.set_z(0)
        self.cellar.show()
        self.grate.set_z(0)
        g.round.audio.stop()
        g.round.audio.play("gate_grind" if escape else "night_wind")
        for enemy in g.round.active:
            enemy.node.hide()
        self.santa = g.underground.yob
        self.boss = self.santa.node
        self.pose = self.boss.get_transform()
        self.boss.reparent_to(g.floor.root)
        self.boss.show()
        if self.santa.visual:
            self.santa.visual.reset()
            self.santa.visual.transform(1 if escape else 0)
        g.transition("ENDING")
        self.update(0)

    def camera(self, eye, target, fov):
        g = self.game
        g.camera.set_pos(g.render,*eye)
        g.camera.look_at(g.render, Vec3(*target))
        g.camLens.set_fov(fov)
        t = self.elapsed
        impacts = (2.23,5.32,12.92,33.05,39.4) if self.phase=="capture" else (1.53,3.24)
        kick = sum(sin((t-beat)*38)*(1-smooth((t-beat)/.34))
                   for beat in impacts if 0<t-beat<.34)
        handheld(g,t,.78 if 5.8<t<9.95 else .19,kick*g.settings["shake"])

    def monster(self, dt, pos, heading, state):
        boss = self.santa
        self.boss.set_pos_hpr(*pos,heading,0,0)
        v = boss.visual
        if v:
            speed = 4.4 if state=="chase" else 1.24
            v.update(dt,state,self.elapsed*12,self.elapsed,speed,
                     v.reference_speed(state,boss.stride),rushing=state=="chase")
            if v.eyes and v.darkness >= .47:
                v.eye_material.set_emission(v.eye_emission+Vec4(7,.034,.006,0))

    def gate_shot(self, t, dt):
        g = self.game
        self.scope.label.node().set_text("00:01    /    NORTH GATE")
        y = 3.6*smooth(t/1.6)*(1-smooth((t-2.04)/.27))
        g.yard.exit_panel.set_y(y)
        turn = smooth((t-2.68)/1.4)
        run = smooth(t/2.3)
        grab = smooth((t-4.45)/.78)
        g.cast.pose(self.hero,g.yard.root,(-32.5-2.63*run+.41*grab,2,0),
                    -90+180*turn,t,1-run,82*run*(1-turn),24*sin(t*4)*turn,-14*grab)
        self.monster(dt,(-28.2-4.75*smooth(t/4.22)-.98*grab,2,0),90,
                     "attack" if t>4.42 else "walk")
        if t<2.56:
            self.camera((-37.75,.63+.51*run,1.31),(-34.2,2,1.17),57)
            line = '"We made it. Come to the north gate."'
        elif t<4.45:
            self.camera((-35.62,.43,1.24),(-34.1,2,1.56),65)
            line = "My own voice. Coming from his mouth."
        else:
            self.camera((-35.27,1.26,1.49-.32*grab),(-33.87,2,1.88),62+13*grab)
            line = 'Santa: "I needed all five. Now I have you."'
        g.yard.snow.set_pos(g.camera.get_pos(g.render))
        g.yard.update(g.yard.time+t)
        return line

    def group(self, t):
        cast = self.game.cast
        for i,name in enumerate(self.friends):
            x = self.handles[i].get_x()
            power = smooth((t-1.2-i*.29)/.68) if self.phase=="escape" else 0
            self.handles[i].set_p(27-65*power)
            self.indicators[i].set_material((ON if power>.6 else OFF)[0],1)
            reach = 67+20*power if self.phase=="escape" else 35*smooth((t-10-i*.31)/.58)
            cast.pose(name,self.deck,(x-.16,1.93,.092),-4*x,t+i,0,reach,
                      12*sin(t+i)-13*x,9*(1-power) if self.phase=="escape" else 0)
            if self.phase=="escape":
                cast.parts[name].grip(self.handles[i],(0,0,.37),smooth((t-.22-i*.09)/.66))

    def reveal(self, u, dt):
        g = self.game
        self.scope.label.node().set_text("00:04    /    THE FIFTH VOICE")
        if self.performance is None:
            self.performance=Awakening(self.santa.visual)
        self.performance.pose(u)
        # A gradual loss of gravity. The body recoils into the corridor, hangs
        # above the stones and returns to the same floor mark under its own weight.
        lift=ramp(u,8.2,15.5)*(1-ramp(u,24.8,26.4))
        drift=ramp(u,7,14)*(1-ramp(u,24.3,30.3))
        rupture=ramp(u,19.8,20.56)
        recoil=sin(pi*rupture)
        y=-1.3-2.03*drift
        z=lift*(.55+.038*sin(2.5*u))+.16*recoil
        origin=Vec3(-.22,y,z)
        self.boss.set_pos_hpr(origin,Vec3(-7*sin(u*.87)*lift,0,2*sin(u*1.3)*lift))
        eye_part=self.santa.visual.eyes
        low,high=eye_part.get_tight_bounds(g.render)
        eyes=low+(high-low)*.5
        charge=ramp(u,5.2,17.7)
        hush=ramp(u,18.1,19.54)*(1-ramp(u,19.95,20.42))
        burst=ramp(u,19.85,20.36)
        energy=charge*(1-.96*hush)*(1-ramp(u,22.2,27.6))
        after=ramp(u,24,30.5)
        self.red.set_y(y-2.35)
        key=1-.88*ramp(u,2.7,7.1)+.21*charge+.35*after
        self.key.node().set_color((key*3.5,key*(2.43-charge),key*(1.7+charge),1))
        self.red.node().set_color((2.7+energy*(7+26*burst)+5*after,.31+energy*(.6+3*burst),
                                   .19+energy*(19-18*burst),1))
        for i,m in enumerate(self.motes):
            seed=i*.618%1
            h=(i*.381+u*.38+charge*1.75+burst*.63)%3.45
            a=i*4.8+u*.74
            radius=.77+seed*.84+1.65*recoil
            m.set_pos(-.22+radius*sin(a),y+radius*.49*sin(a+1.57),.09+h)
            m.set_scale((.009+.024*energy)*sin(pi*h/3.45))
        self.ink.show(1-ramp(abs(u-20.04),.03,.085))
        line=""
        # Cuts follow the hand, the loss of gravity, horn growth and the gaze.
        if u<4.3:
            d=ramp(u,0,4.3)
            self.camera((.91-.71*d,.19-.32*d,1.26+.55*d),eyes+Vec3(0,0,-.14+.14*d),60-21*d)
            line=f'{self.hero}: "Santa? Can you hear me?"'
        elif u<8.4:
            d=ramp(u,4.3,8.4)
            self.camera((-1.58+.74*d,-.32+.38*d,1.32+.42*d),
                        eyes+Vec3(-.13*(1-d),0,-.13*(1-d)),56-15*d)
            line='Santa: "When I stop talking... cover your ears."'
        elif u<13.5:
            d=ramp(u,8.4,13.5)
            self.camera((1.92-1.67*d,.14,.21+.59*d),
                        origin+Vec3(0,0,.27+.93*d),63+14*d)
            if u>9.6:
                line=f'{self.friends[0]}: "His feet. Look at his feet."'
        elif u<18.7:
            d=ramp(u,13.5,18.7)
            angle=-1.09+1.32*d
            distance=1.87-.56*d
            self.camera((-.22+distance*sin(angle),y+distance*sin(angle+pi/2),eyes.z+.31-.48*d),
                        eyes+Vec3(0,0,.102),62+5*d)
        elif u<20:
            d=ramp(u,18.7,20)
            self.camera((eyes.x+.025,eyes.y+.63-.09*d,eyes.z+.026),eyes,43-8*d)
        elif u<25.4:
            d=ramp(u,20,25.4)
            pull=ramp(u,20,21.46)
            self.camera((-.22+.86*sin(d*pi),-.91+1.09*pull,1.43-1.09*pull+.72*d),
                        origin+Vec3(0,0,1.39-.43*pull+.23*d),65+22*pull-12*d)
        elif u<27.15:
            d=ramp(u,25.4,27.15)
            self.camera((.67-.26*d,y+1.76,.15),origin+Vec3(0,.03,.22+.15*d),52)
        else:
            d=ramp(u,27.15,32)
            self.camera((-.65+.47*d,y+1.88-.84*d,eyes.z-.49+.52*d),eyes,61-26*d)
            if u>27.72:
                line='Santa: "He can hear you. He just can’t answer."'
        hit=sin(42*u)*(recoil*.78+.47*(1-ramp(abs(u-26.4),0,.4)))
        shake=(hit+energy*.13*sin(23*u))*g.settings["shake"]
        g.camera.set_pos(g.camera,shake*.039,0,shake*.026)
        g.camera.set_r(g.camera.get_r()+shake*1.65)
        self.furnace.update(g,u,origin,energy,burst)
        return line

    def cellar_shot(self, t, dt):
        g = self.game
        if not self.cellar.get_parent():
            g.floor.root.hide()
            self.cellar.reparent_to(g.render)
            self.boss.reparent_to(self.cellar)
        self.scope.label.node().set_text(("00:03    /    BENEATH THE ESTATE" if t<13 else "00:04    /    BENEATH THE ESTATE") if self.phase=="capture"
                                         else "COAL LIFT    /    05")
        self.group(t)
        for i,mote in enumerate(self.motes):
            mote.set_pos(2.85*sin(i*5.1+t*.21),-4+i*.29,(i*.65+t*.29)%4)
            mote.set_scale(.013+.009*sin(t+i))
        self.red.node().set_color((8+sin(t*9),.41,.116,1))
        self.key.node().set_color((4+.52*sin(16*t),2.71,1.86,1))
        if self.phase == "capture":
            reveal = 13 <= t < 13+self.REVEAL
            if reveal:
                t = 13
            elif t >= 13+self.REVEAL:
                self.end_reveal()
                t -= self.REVEAL
                if self.santa.visual:
                    self.santa.visual.transform(1)
            self.crank.set_r(0)
            walk = min(1,max(0,(t-5.8)/5.31))
            release = smooth((t-10.5)/1.21)
            y = -7.4+6.1*walk
            self.grate.set_z(2.67*smooth((t-8.82)/1.24)*(1-smooth((t-12.41)/.51)))
            depart = smooth((t-13)/4.2)
            if not reveal:
                self.monster(dt,(-.22,y-6.4*depart,0),180*smooth((t-13)/1.2),
                             "walk" if t<10.98 or 13<t<17 else "idle")
            # Stagger ahead of him, break free, and turn to see the cage shut.
            g.cast.pose(self.hero,self.cellar,(.18*(1-release),y+.72+1.82*release,
                        .092*release),180*(1-smooth((t-11.62)/.86)),
                        self.elapsed*.93,.8*(1-smooth((t-11.29)/.56)),23,14*sin(t*3),14*(1-release))
            if reveal:
                return self.reveal(self.elapsed-13,dt)
            if t<9.95:
                self.camera((1.78,y+3.48,1.26),(.04,y+.39,1.43),59)
                return 'Santa: "It took me a week to learn your voice."'
            if t<13.34:
                self.camera((-.51,3.36,1.58),(0,-.43,1.42),68)
                return f'{self.friends[0]}: "{self.hero}! Get inside!"'
            if t<16.32:
                self.camera((1.44-1.38*smooth((t-13.34)/3),-2.54,1.39),(0,1.95,1.23),59)
                return f'{self.friends[1]}: "He called us, too. We thought you were down here."'
            if t<18.92:
                self.camera((1.26,.54,1.46),(.59,1.93,1.43),49)
                return f'{self.friends[2]}: "We can hold the brakes. Someone has to restart the lift."'
            self.camera((-.32,2.61,1.62),(-.12,-3,1.26),64)
            self.grate.set_z(2.67*smooth((t-18.95)/1.42))
            return f'{self.hero}: "Keep it open for me. I’m coming back."'

        close = smooth((t-.96)/.57)
        rise = smooth((t-3.24)/5.4)
        z = 5.8*rise
        self.deck.set_z(z)
        self.grate.set_z(2.68*(1-close))
        self.crank.set_r(-365*smooth((t-.86)/2.49))
        run = smooth(t/1.04)
        g.cast.pose(self.hero,self.deck,(0,-1.37+2.7*run,.092*smooth((t-.52)/.3)),180*(1-smooth((t-.64)/.6)),t,
                    1-run,run*(75+12*sin(t*5)),20*sin(t*1.8),9+7*sin(t*5)*(1-rise))
        g.cast.parts[self.hero].grip(self.crank,(0,.115,.216),smooth((t-.93)/.54))
        self.monster(dt,(0,-5.62+5.13*smooth(t/2.86),0),0,
                     "chase" if t<2.38 else "attack" if t<3.57 else "idle")
        if t<1.8:
            self.camera((1.3,3.1,1.79),(0,-.32,1.29),72)
            return f'{self.friends[-1]}: "Shut it! He’s right behind you!"'
        if t<3.24:
            self.camera((-.57,1.27,1.3),(.04,-1,1.74),67)
            return 'Santa: "Everyone here? Say your names."'
        if t<5.86:
            self.camera((1.66,-1.94,1.21+.62*z),(.17,1.51,1.24+z),62)
            return f'{self.hero}: "Don’t answer. That’s how he gets your voice."'
        # Stay on the shaft side of the platform edge as the cage recedes.
        u = smooth((t-5.86)/2.84)
        self.camera((1.61-.25*u,-4.1,1.16+.56*u),(0,.24,1.81+.56*z),68)
        return "For once, nobody said a word."

    def update(self, dt):
        g = self.game
        old = self.elapsed
        self.elapsed += dt
        t = self.elapsed
        if self.phase == "capture":
            if t>=self.CAPTURE:
                g.checkpoint = g.round.gift_recovered
                g.ledger.checkpoint = (frozenset(g.ledger.found),g.ledger.spent)
                g.play(level=3)
                return
            beats = ((.1,"gate_grind"),(2.23,"door_slam"),(3.9,"heavy_boot"),
                     (4.52,"yob_growl"),(5.32,"vault_thud"),(6.68,"heavy_boot"),
                     (7.53,"heavy_boot"),(8.42,"heavy_boot"),(8.96,"gate_grind"),
                     (11.65,"vault_thud"),(12.92,"door_slam"),(13,"awakening"),
                     (18.3,"house_creak"),(22.65,"rattle"),(29.4,"yob_growl"),
                     (33.04,"door_break"),(33.23,"snarl"),(39.4,"heavy_boot"),
                     (40.32,"yob_laugh"),(18.95+self.REVEAL,"gate_grind"))
            fade = max(1-smooth((abs(t-5.76)-.24)/.46),smooth((t-self.REVEAL-20.31)/.69))
        else:
            if t>=17:
                if not self.report_started:
                    self.report_started = True
                    g.round.audio.stop()
                    g.menus.summary(g.round,True)
                    g.menus.show("RESULT")
                    self.scope.root.hide()
                    g.menus.root.set_scale(min(1,g.get_aspect_ratio()/1.61))
                g.menus.file.animate(min(7,t-17))
                if t<self.DURATION:
                    return
                self.stop()
                g.round.result(True)
                return
            beats = ((.45,"heavy_boot"),(.98,"heavy_boot"),(1.53,"door_slam"),
                     (1.91,"sabotage_arm"),(2.16,"sabotage_arm"),(2.46,"sabotage_arm"),
                     (2.77,"sabotage_arm"),(2.94,"yob_growl"),(3.24,"vault_thud"),
                     (3.51,"gate_grind"),(7.15,"distant_sleigh"),(8.86,"night_wind"))
            fade = smooth((t-7.46)/1.54)
        for beat,sound in beats:
            if old<beat<=t:
                g.round.audio.play(sound)
        if self.phase=="escape" and t>=self.DAWN:
            self.cellar.hide()
            self.scope.label.node().set_text("06:42    /    CHRISTMAS MORNING")
            self.road.update(g,t-self.DAWN)
            if t>=13.95 and g.menus.file.still is None:
                g.menus.file.still = g.win.get_screenshot()
            g.menus.caption('We walked until the bells stopped.' if t<12.5 else
                            'I counted the tracks in the snow. Five sets. All ours.' if t<16 else "")
            fade = 1-smooth((t-self.DAWN)/.86)
            g.menus.veil.set_color(fade,.91*fade,.76*fade,fade+smooth((t-16)/1))
            return
        line = self.gate_shot(t,dt) if self.phase=="capture" and t<5.76 else self.cellar_shot(t,dt)
        g.menus.caption(line)
        light = fade if self.phase=="escape" else 0
        g.menus.veil.set_color(light,.91*light,.76*light,fade)

"""A single timeline owns the arrival camera, guest and borrowed boss."""

from math import sin

from panda3d.core import PointLight, Vec3

from entities.player import smooth
from graphics.cinema import handheld
from graphics.geometry import oval, rod
from graphics.tape import camcorder
from systems.memories import Memories
from world.winter import ground, lettering


class Arrival:
    FLASH = 8.5
    RESUME = FLASH + Memories.LENGTH
    PORCH = RESUME + 2.4
    duration = PORCH + 8.7

    def __init__(self, game):
        self.game = game
        self.stage = None

    def start(self):
        g = self.game
        self.stage = g.render.attach_new_node("arrival")
        g.house.root.hide()
        g.yard.root.reparent_to(g.render)
        self.memory = Memories(g)
        self.scope = self.memory.scope
        self.find = g.yard.root.attach_new_node("lost recording")
        self.recording = camcorder(self.find)
        lettering(self.recording, "FOR " + g.player.character.name.upper(),
                  (-.022,-.082,.148),.016,(1,.83,.52,1))
        self.glove = self.recording.attach_new_node("pickup")
        actor = g.player.character
        # The right hand closes on the cassette grip, sleeve trailing out of frame.
        rod(self.glove,(.224,-.047,.054),(.68,-.53,-.37),.061,actor.fabric,.117,16)
        rod(self.glove,(.202,-.016,.073),(.258,-.08,.021),.065,actor.trim,n=16)
        oval(self.glove,(.181,-.015,.103),(.055,.083,.075),actor.trim,16)
        for i in range(4):
            z = .061+.026*i
            end = (.113+.009*abs(i-2),-.089,z+.009)
            rod(self.glove,(.181,-.066,z),end,.015,actor.trim,n=14)
            oval(self.glove,end,(.016,.015,.015),actor.trim,12)
        rod(self.glove,(.209,.018,.14),(.151,.052,.182),.023,actor.trim,n=12)
        self.glove.flatten_strong()
        self.fill = self.find.attach_new_node(PointLight("reflected snow"))
        self.fill.set_pos(3.2,2.9,1.87)
        self.fill.node().set_color((1.1,1.58,2.25,1))
        self.fill.node().set_attenuation((1,.48,.73))
        self.find.set_light(self.fill,5)
        self.hero = g.player.character.name
        self.guest = g.cast.models[self.hero]
        self.light = self.stage.attach_new_node(PointLight("gallery silhouette"))
        self.light.set_pos(14, 7.7, 1.6)
        self.light.node().set_attenuation((1, .35, .19))
        g.floor.root.set_light(self.light, 5)
        self.hinge = self.stage.attach_new_node("arrival hinge")
        self.hinge.set_pos(8, 1.32, 0)
        self.closed = g.floor.exit_panel.get_transform()
        g.floor.exit_panel.wrt_reparent_to(self.hinge)
        self.porch = self.stage.attach_new_node(PointLight("arrival welcome"))
        self.porch.set_pos(6.5, 2, 2.44)
        self.porch.node().set_color((6, 2.8, .84, 1))
        self.porch.node().set_attenuation((1, .58, .4))
        g.floor.exit_panel.set_light(self.porch, 5)
        self.boss = g.round.yob.node
        self.pose = self.boss.get_transform()
        self.elapsed = 0
        self.lit = g.lighting.flashlight_on
        if self.lit:
            g.lighting.toggle_flashlight()
        g.lighting.reserve(2)
        g.round.audio.play("night_wind", volume=.38)
        self.update(0)

    def discovery(self, t, dt, returning=False):
        g = self.game
        self.find.show()
        self.scope.label.node().set_text("00:00    /    CHRISTMAS" if returning else "23:59    /    CHRISTMAS EVE")
        lift = smooth((t-5.22)/1.74)
        grip = smooth((t-4.51)/.88)
        hand = self.glove
        hand.set_pos(.54*(1-grip), -.12*(1-grip), .16*(1-grip))
        self.recording.set_pos_hpr(3.5-.16*lift,3.6-.28*lift,.06+1.12*lift,
                                    -16+22*lift,6-13*lift,-6+8*lift)
        if returning:
            self.guest.hide()
            hand.show()
            self.recording.set_z(1.18-.96*smooth(t/2.4))
            eye = Vec3(3.03,2.71,1.56)
            aim = Vec3(3.34,3.28,1.3+.35*smooth(t/2.4))
            line = "The tape ended at the hatch. Who left it here for me?"
            fov = 47
        elif t < 3.28:
            hand.hide()
            walk = min(1,t/3.12)
            x = .28+3.01*walk
            y = 2+.84*smooth(walk)
            stop = smooth((t-2.68)/.54)
            g.cast.pose(self.hero,g.yard.root,(x,y,ground(x,y)),90+62*smooth((t-2.34)/.89),
                        t*.8, .7*(1-stop),turn=17*stop,lean=18*stop)
            self.guest.set_color_scale(2,2,2,1)
            eye = Vec3(x-4.4+1.32*walk,3.48-1.62*walk,3.22-1.61*walk)
            aim = Vec3(x+.55,y+.26,1.29-.71*smooth((t-2.23)/1.05))
            fov = 57-12*walk
            line = "My friends came up here to film the old house. None of them came back."
        else:
            hand.show() if t>4.51 else hand.hide()
            self.guest.hide()
            eye = Vec3(2.78+.28*smooth((t-3.28)/2),2.77-.11*lift,
                       .53+.23*(1-grip)+1.01*lift)
            aim = self.recording.get_pos()+Vec3(0,0,.119)
            fov = 44-8*smooth((t-3.28)/1.5)-6*smooth((t-7.13)/1.33)
            line = "Their camcorder. The tape was still turning."
            if t>6.26:
                line = f'The label had my name on it.   "FOR {g.player.character.name.upper()}"'
        g.camera.set_pos(g.render, eye)
        g.camera.look_at(g.render, aim)
        g.camLens.set_fov(fov)
        handheld(g,t,.65 if t<3.28 and not returning else .04)
        g.yard.snow.set_pos(eye.x,eye.y,0)
        g.yard.update(t)
        g.menus.caption(line)
        fade = 1-smooth(t/.53) if returning else max(1-smooth(t/.66),smooth((t-8.23)/.27))
        g.menus.veil.set_color(0,0,0,fade)
        if not returning:
            for beat, sound in ((.54,"snow_step"),(1.49,"snow_step"),(2.45,"snow_step"),
                                (5.19,"snow_step"),(7.65,"tape_transport")):
                if t-dt < beat <= t:
                    g.round.audio.play(sound,volume=.55)

    def update(self, dt):
        g = self.game
        previous = self.elapsed
        self.elapsed += dt
        memory = self.memory
        if memory and memory.solved < len(memory.STOPS):
            stop = self.FLASH + memory.STOPS[memory.solved]
            if self.elapsed >= stop:
                self.elapsed = stop
                if not memory.waiting:
                    memory.clock = -.52
                memory.waiting = True
        if self.elapsed >= self.duration - 1e-8:
            self.stop()
            g.transition("PLAYING")
            return
        t = self.elapsed
        if t < self.FLASH:
            self.discovery(t,dt)
            return
        if t < self.RESUME:
            self.find.hide()
            self.guest.hide()
            memory.update(t-self.FLASH, dt)
            return
        if memory:
            memory.close()
            self.memory = None
            g.round.audio.play("tape_transport",pitch=.79)
        if t < self.PORCH:
            self.discovery(t-self.RESUME,dt,True)
            return
        self.find.hide()
        self.scope.label.node().set_text("")
        previous -= self.PORCH-3.8
        t -= self.PORCH-3.8
        if t >= 5.65:
            g.yard.root.detach_node()
            g.house.root.show()
        else:
            g.yard.update(t)
        g.lighting.update(dt, 0)
        for beat, sound, gain in ((1.7,"paper_call",.55),(3.8,"door_creak",.72),(6.42,"door_slam",.92),
                                  (6.66,"sabotage_arm",.48),(8.4,"distant_sleigh",.43),
                                  (9.7,"house_creak",.38)):
            if previous < beat <= t:
                g.round.audio.play(sound, volume=gain)
        if t<5.6 and int(t*2.1)>int(previous*2.1):
            g.round.audio.play("snow_step" if t<3.8 else "footstep_wood", volume=.35)
        opening = smooth((t - 3.8) / .97) - smooth((t - 6.07) / .35)
        self.hinge.set_h(-98 * opening)
        x = .35 + t * 1.47
        g.cast.pose(self.hero,g.yard.root,(x,2,ground(x,2)),90,t*.94,.83,turn=13*sin(t*2))
        if t >= 5.52:
            self.guest.hide()
        elif t > 5.29:
            self.guest.set_transparency(True)
            self.guest.set_alpha_scale(1 - smooth((t - 5.29) / .23))
        # Overtake the guest through the open leaf, then turn north into the gallery.
        follow = Vec3(x - 3.7, 2 + 1.33 * (1 - smooth((t - 2.65) / 2.15)), 1.36)
        through = smooth((t - 4.66) / 1.57)
        camera = follow + (Vec3(9.3, 2, 1.61) - follow) * through
        pan = smooth((t - 6.8) / 1.66)
        camera += (Vec3(14, 3.74, 1.48) - camera) * pan
        push = smooth((t - 10.5) / 2)
        camera += (g.player.view.get_pos(g.floor.root) - camera) * push
        kick = max(0, 1 - abs(t - 6.46) / .12) * sin(83*t)
        g.camera.set_pos(g.floor.root, camera)
        heading = (-107 + 17*smooth((t - 2.65) / 2.15)) * (1-pan)
        g.camera.set_hpr(g.floor.root, heading, -11*(1-through) + kick, kick*.7)
        g.camLens.set_fov(68 + (g.player.fov - 68) * push)
        handheld(g,t,.87*(1-through),kick*.27,1-push)
        tease = smooth((t-7.63)/.8) - smooth((t-10)/.5)
        self.light.node().set_color((2*tease,3*tease,5*tease,1))
        for i,node in enumerate(g.lighting.nearest):
            if t>7.1+i*.61:
                node.node().set_color((0,0,0,1))
        if 8 < t < 10.5:
            self.boss.show()
            self.boss.set_color_scale(.17,.13,.18,1)
            crossing = smooth((t-8)/.48) + smooth((t-9.98)/.52)
            self.boss.set_pos_hpr(12.18+1.82*crossing,7.25,0,180,0,0)
            if g.round.yob.visual:
                g.round.yob.visual.update(dt,"chase",0,t,.1,1)
        else:
            self.boss.hide()
        g.menus.veil.set_color(0,0,0,1-smooth(t/.72))
        if t < 7.5:
            line = "I heard my own voice calling them. I never made that call."
        else:
            line = "Three dead circuits. I remember the lights.   [B] Follow the memory."
        g.menus.caption(line, smooth(t/.42)*(1-smooth((t-11.8)/.7)))
        if t>10.5:
            g.hud.live.show()
            g.hud.live.set_alpha_scale(push)

    def stop(self):
        if not self.stage:
            return
        g = self.game
        if self.memory:
            self.memory.close()
            self.memory = None
        self.scope.remove(g)
        self.find.remove_node()
        self.find = self.glove = self.recording = self.fill = None
        g.yard.snow.set_pos(2,2,0)
        g.round.audio.stop("tape_transport")
        self.boss.show()
        g.ledger.guide.dismiss()
        g.house.root.show()
        self.boss.clear_color_scale()
        self.boss.set_transform(self.pose)
        g.floor.exit_panel.clear_light(self.porch)
        self.porch = None
        g.floor.exit_panel.reparent_to(g.floor.root)
        g.floor.exit_panel.set_transform(self.closed)
        g.floor.root.clear_light(self.light)
        g.hud.live.clear_color_scale()
        if g.round.yob.visual:
            g.round.yob.visual.reset()
        g.yard.root.detach_node()
        self.guest.clear_color_scale()
        self.guest.clear_transparency()
        self.guest.detach_node()
        self.stage.remove_node()
        self.stage = self.guest = self.hinge = self.light = None
        for sound in ("night_wind", "door_creak", "door_slam", "sabotage_arm", "distant_sleigh"):
            g.round.audio.stop(sound)
        g.camera.clear_transform()
        g.camLens.set_fov(g.player.fov)
        if g.lighting.flashlight_on != self.lit:
            g.lighting.toggle_flashlight()
        g.lighting.reserve(0)
        g.lighting.reset_atmosphere()
        g.lighting.update(0, 0)

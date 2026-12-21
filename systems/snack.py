"""First-person gingerbread capture and two-bite animation."""
from math import sin, pi
from entities.rig import Rig, dough
from entities.player import smooth
from graphics.geometry import oval
from panda3d.core import BitMask32, DepthOffsetAttrib, Point3
from systems.navigation import clear_view


class Snack:
    def __init__(self, stage):
        self.stage = stage
        self.root = None

    def clear(self):
        if self.root is not None:
            self.root.remove_node()
            self.root = self.rig = self.crumbs = self.wrist = self.cuff = None

    def target(self):
        r = self.stage
        p = r.game.player
        here = p.body.get_pos()
        forward = p.view.get_quat(r.game.render).get_forward()
        for enemy in r.active:
            if enemy is r.yob:
                continue
            pos = enemy.node.get_pos()
            gap = pos-here
            if gap.length() > 1.65 or forward.dot(gap) < .35*gap.length():
                continue
            if not clear_view(r.game.floor.collision.bounds, (*here.xy,p.eye), (*pos.xy,.63)):
                continue
            return enemy, bool(enemy.stun or enemy.alarm_pause or enemy.node.get_quat().get_forward().dot(gap) > 0)
        return None, False

    def press(self):
        r = self.stage
        g = r.game
        p = g.player
        if r.finished or r.tasks.active or p.is_hidden or g.ledger.opened:
            return
        if self.root is not None:
            if self.age >= .32 and self.bite is None:
                self.bite = 0
            return
        enemy, ready = self.target()
        if not ready:
            p.toast = "Sneak behind it or wait for its alarm" if enemy else "Get closer to a gingerbread man"
            p.toast_time = 1.4
            return
        r.active.remove(enemy)
        enemy.node.hide()
        self.age, self.bite = 0, None
        self.root = g.camera.attach_new_node("caught cookie")
        self.root.set_scale(.215)
        self.root.hide(BitMask32.bit(2))
        self.root.set_attrib(DepthOffsetAttrib.make(0,0,.065))
        self.root.set_bin("fixed",5)
        self.root.set_light_off(g.lighting.flashlight,5)
        self.root.set_shader(p.hand.node.get_shader(),1)
        self.root.set_shader_input("torchBounce",.52)
        self.rig = Rig(self.root, False)
        self.rig.body.set_h(180)
        self.wrist,self.cuff = p.hand.cookie_grip(self.root)
        self.crumbs = [oval(self.root,(0,0,0),(.019,.014,.023),dough,6) for _ in range(12)]
        r.audio.play("cloth",volume=.65)
        self.update(0)

    def update(self,dt):
        r = self.stage
        g = r.game
        p = g.player
        if self.root is None:
            if not r.tasks.active and not p.is_hidden and not g.dive.phase:
                enemy, ready = self.target()
                if enemy:
                    r.tasks.prompt = "[Z] Grab gingerbread" if ready else "Grab from behind or during its alarm [Z]"
            return
        if r.tasks.active or g.dive.phase:
            self.root.hide()
            return
        self.root.show()
        self.root.set_shader_input("torchBounce",.52 if p.flashlight_on else 0.)
        self.age += dt
        t = self.age
        rig = self.rig
        lift = smooth(min(1,t/.34))
        pull = 0
        b = -1
        if self.bite is None:
            if not r.tasks.prompt.startswith("[E]"):
                r.tasks.prompt = "[Z] Eat gingerbread   /   Loud crunch"
        else:
            old = self.bite
            self.bite += dt
            b = self.bite
            for i,beat in enumerate((.29,.87)):
                if old < beat <= b:
                    rig.head.hide() if not i else rig.body.hide()
                    r.audio.play("glass_crunch",volume=.46,pitch=1.38-i*.23)
                    r.audio.play("cloth",volume=.35,pitch=.8)
                    r.noise.emit_noise(p.body.get_pos(),12)
                    if i:
                        p.hp = min(2,p.hp+1)
                        p.stamina, p.exhausted = 1.,False
                        p.toast, p.toast_time = "Full stamina  /  Health restored",1.6
            if b >= 1.26:
                self.clear()
                return
            pull = sin(pi*min(1,b/.58))**2 if b<.58 else smooth(min(1,(b-.58)/.29))
        drop = smooth(max(0,(b-.87)/.39))
        # Dip the bite just below the lens so the missing piece is revealed on recoil.
        mouth = max(0,1-abs(b-.29)/.15,1-abs(b-.87)/.15)
        dip = smooth(mouth)*(.17 if b<.58 else .115)
        self.root.set_pos(-.182+.143*pull,.49-.23*pull,
                          -.181-.24*(1-lift)+.006*sin(5*t)+.046*pull-.22*drop-dip)
        self.root.set_hpr(-9+12*pull,8-25*pull,-9+17*pull+3*sin(7*t))
        # Keep the elbow below the lens as the wrist travels towards the mouth.
        elbow = Point3(-.30,.04,-.37)
        self.wrist.look_at(self.wrist.get_parent().get_relative_point(g.camera,elbow))
        self.cuff.set_pos(self.root,self.wrist.get_pos(self.root))
        self.cuff.look_at(self.root.get_relative_point(g.camera,elbow))
        self.cuff.set_sy(max(1,(self.cuff.get_pos(g.camera)-elbow).length()/.24)/.215)
        rig.head.set_r(18*sin(15*t))
        rig.head.set_h(21*sin(8*t))
        for i,limb in enumerate(rig.limbs):
            limb.set_p(46*sin(23*t+i*2))
            limb.set_r(22*sin(18*t+i*pi/2))
        for i,crumb in enumerate(self.crumbs):
            age = b-(.87 if b>=.87 else .29)
            if 0<=age<.35:
                crumb.show()
                crumb.set_pos(sin(i*7)*age*1.5,.03+i*.009,
                              (.72 if b<.87 else .45)+age*(i*.16-5*age))
            else:
                crumb.hide()

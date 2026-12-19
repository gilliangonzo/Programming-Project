"""Active snow hiding. The normal round clock, perception and damage keep running."""
from math import atan2, degrees, sin, cos, pi, dist

import numpy as np
from panda3d.core import Vec3

from entities.player import smooth
from graphics.atmosphere import soft_card
from graphics.textures import texture_from_pixels
from ui.hud import card


def snow_window(parent):
    # The aperture stays in screen space while the player turns inside the pile.
    y,x = np.mgrid[-1:1:360j,-1:1:640j]
    grain = np.random.default_rng(84).normal(size=x.shape)
    edge = np.hypot(x/.72,(y+.04)/.335)+.045*np.sin(x*29+y*8)+.021*np.sin(x*97-y*47)
    edge += .023*grain
    light = .31 + .56*np.exp(-((edge-1.05)/.43)**2)+.055*grain+.06*np.cos(14*x+11*y)
    rgba = np.stack((light*152,light*192,light*230,255*np.clip((edge-.87)*5,0,1)),axis=2)
    mask = card(parent,"inside drift",(-1,1,-1,1),(1,1,1,1))
    mask.set_texture(texture_from_pixels("packed snow",rgba.clip(0,255).astype("uint8")))
    mask.set_bin("fixed",2)
    mask.set_depth_write(False)
    mask.set_depth_test(False)
    return mask


class SnowDive:
    def __init__(self, game):
        self.g = game
        self.mask = snow_window(game.render2d)
        self.actor = None
        self.spray = game.yard.root.attach_new_node("snow burst")
        self.flakes = []
        for i in range(18):
            puff = soft_card(self.spray,"powder",(.72,.85,1,.59),unlit=True)
            puff.set_billboard_point_eye()
            self.flakes.append(puff)
        self.reset()

    def reset(self):
        self.phase = None
        self.spray.hide()
        self.mask.hide()
        if self.actor:
            self.actor.detach_node()
        self.g.player.pocket = None

    def prepare(self):
        g = self.g
        if not self.actor or self.actor.get_name() != g.player.character.name:
            self.actor = g.player.character.load_or_build_model(g.loader)
            self.limbs = [(self.actor.find(f"**/{kind}{side}"),swing)
                          for side in (-1,1) for kind,swing in
                          (("arm", -95+side*9),("foot", 38+side*18))]

    def skirt_piles(self, previous):
        # The deep core is only accessible by diving. Slide around it on foot.
        p = self.g.player
        now = p.body.get_pos()
        for center in self.g.hiding.pockets:
            offset = now-Vec3(*center,0)
            if offset.length_squared() < 1.12**2 and offset.length_squared() > 0:
                edge = Vec3(*center,0)+offset.normalized()*1.12
                p.body.set_pos(edge)
                p.distance = (edge-previous).length()
                return

    def clear_path(self, start, end):
        p = self.g.player
        for i in range(1,13):
            q = start+(end-start)*(i/12)
            if p.collision.blocked(q.x,q.y,0,p.standing_eye+.1,p.radius):
                return False
        return True

    def nearby(self):
        g = self.g
        p = g.player
        if g.level != 2 or g.round.tasks.active or p.vault or p.flash:
            return None
        pos = p.body.get_pos()
        center = min(g.hiding.pockets,key=lambda c:dist(c,pos.xy))
        end = Vec3(*center,0)
        if (end-pos).length_squared() <= 2.75**2 and self.clear_path(pos,end):
            return center

    def interact(self):
        g = self.g
        p = g.player
        if g.state != "PLAYING" or g.block_e or g.round.hitstop:
            return
        if self.phase in ("in","out"):
            return
        self.start = p.body.get_pos()
        if self.phase == "buried":
            self.end = self.start+p.body.get_quat().get_forward()*2.18
            if not self.clear_path(self.start,self.end):
                p.toast,p.toast_time = "BLOCKED  /  TURN TO JUMP OUT",1
                return
            self.phase = "out"
            g.round.yob.inspection = None
            p.pocket = None
            p.is_hidden = False
            self.mask.hide()
        else:
            if g.round.tasks.prompt.startswith("[E]"):
                return
            center = self.nearby()
            if center is None:
                return
            self.center = center
            self.end = Vec3(*center,0)
            self.phase = "in"
            self.seen_entering = False
            self.lit = p.flashlight_on
            if self.lit:
                g.lighting.toggle_flashlight()
                g.yard.flashlight(False)
        g.block_e = True
        p.hand.node.hide()
        p.step_radius = p.distance = p.speed = p.motion = p.roll = p.heave = 0
        p.turn = p.glance = p.slide = 0
        p.sprinting = p.landed = p.scrape = False
        p.view.set_hpr(0,0,0)
        p.pitch = 0
        g.reset_pointer = True
        self.elapsed = 0
        self.spray.set_pos(*self.center,1.19)
        self.actor.reparent_to(g.yard.root)
        delta = self.end-self.start
        self.forward = delta.normalized() if delta.length()>.05 else p.body.get_quat().get_forward()
        if self.phase == 'in':
            p.body.look_at(self.start+self.forward)
        self.heading = degrees(atan2(-self.forward.x,self.forward.y))
        self.side = Vec3(self.forward.y,-self.forward.x,0)
        self.actor.set_h(self.heading+180)
        self.update(0)

    def update(self,dt):
        g,p = self.g,self.g.player
        if self.phase == "buried":
            p.pitch = min(19,max(-21,p.pitch))
            p.view.set_p(p.pitch)
            return
        entering = self.phase == "in"
        self.elapsed += dt
        t = min(1,self.elapsed/(.86 if entering else .68))
        arc = sin(pi*t)
        travel = smooth(t)
        pos = self.start+(self.end-self.start)*travel
        p.body.set_pos(pos)
        boss = g.round.yob
        # Only the airborne part of this dive can give away the pocket.
        if entering and t < 1 and not self.seen_entering and boss in g.round.active and not boss.stun:
            self.seen_entering = boss.line_of_sight(pos.xy, p.standing_eye, False, False)
        p.eye = p.standing_eye if entering else p.crouched_eye+travel*(p.standing_eye-p.crouched_eye)
        p.view.set_z(p.eye)
        # Pitch around the hips so the legs trail the dive instead of pivoting at the boots.
        lean = (73*smooth(t/.75) if entering else 50*(1-travel))
        self.actor.set_p(lean)
        hip = pos+Vec3(0,0,.85+.69*arc-(.78*travel if entering else .78*(1-travel)))
        self.actor.set_pos(hip-self.actor.get_quat().xform(Vec3(0,0,.85)))
        for limb,angle in self.limbs:
            if limb:
                limb.set_p(angle*arc)
        focus = pos+Vec3(0,0,1.04+.26*arc)
        camera = focus-self.forward*3.1+self.side*1.36+Vec3(0,0,1.29)
        g.camera.set_pos(g.render,camera)
        g.camera.look_at(g.render,focus+self.forward*.29)
        g.camLens.set_fov(69)
        dust = (t-.51)/.49 if entering else t/.67
        if 0 < dust < 1:
            self.spray.show()
            self.spray.set_alpha_scale(sin(pi*dust))
            for i,puff in enumerate(self.flakes):
                radius = (.28+.16*(i%5))*dust+.27
                puff.set_pos(radius*sin(i*2.4),radius*cos(i*2.4),
                             dust*(1.4+.23*(i%4))-1.7*dust*dust)
                puff.set_scale((.09+.05*(i%4))*(1+dust))
        else:
            self.spray.hide()
        if t < 1:
            return
        self.actor.detach_node()
        g.reset_pointer = True
        g.camera.clear_transform()
        g.camLens.set_fov(p.fov)
        g.round.audio.play("snow_step",volume=.55)
        if not p.ghost:
            g.round.noise.emit_noise(pos,p.character.modify_noise_radius(2.2))
        if entering:
            self.phase = "buried"
            p.pocket = self.center
            if self.seen_entering and not boss.stun:
                boss.inspection = self.center
                boss.investigate_alert(self.center)
            p.eye = p.crouched_eye
            p.view.set_z(p.eye)
            p.hand.node.set_pos_hpr(.155,.41,-.154,20,1,-9)
            p.hand.lower = 1
            p.hand.node.show()
            self.mask.show()
        else:
            self.phase = None
            p.hand.node.show()
            if self.lit and not p.flashlight_on and p.charge:
                g.toggle_flashlight()

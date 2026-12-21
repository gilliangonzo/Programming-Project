"""A short, clock-driven close-up using the same enemy that caught the player."""

from math import exp, sin, pi
from random import randrange
from systems.surveillance import Surveillance
from ui.hud import card

from panda3d.core import Mat4, NodePath, Point3, PointLight, Spotlight, Vec3

from entities.player import smooth
from graphics.impact import Impact


class Jumpscare:
    FEED = 2.27
    DURATION = FEED + 8.85

    def __init__(self, game):
        self.game = game
        self.ink = Impact(game)
        self.last_variant = None
        self.enemy = None
        self.feed = self.freeze = self.frame = None
        self.stage = NodePath("scare-stage")
        self.stage.set_light_off(1)
        self.key = self.stage.attach_new_node(Spotlight("scare-key"))
        self.key.node().get_lens().set_fov(82)
        self.key.node().set_attenuation((1, 0.3, 0.65))
        self.rim = self.stage.attach_new_node(PointLight("scare-crimson"))
        self.rim.node().set_attenuation((1, 0.3, 2))
        self.stage.set_light(self.key, 2)
        self.stage.set_light(self.rim, 2)
        self.controls = {}

    def start(self, enemy):
        g = self.game
        self.enemy = enemy
        self.boss = enemy is g.round.yob
        self.elapsed = 0
        self.variant = 2 if g.round.basement else randrange(3)
        if self.boss and not g.round.basement:
            if self.last_variant is None:
                self.variant = int(g.player.crouched)
            else:
                self.variant = (self.last_variant+1)%3
            self.last_variant = self.variant
        self.lift = self.boss and (g.round.basement or self.variant == 1)
        self.stage.reparent_to(g.render)
        self.stage.set_pos(g.render, enemy.node.get_pos(g.render))
        origin = g.camera.get_pos(g.render)
        if (origin.xy - self.stage.get_pos().xy).length() > 0.001:
            self.stage.look_at(origin.x, origin.y, self.stage.get_z())
        self.start_pos = g.camera.get_pos(self.stage)
        self.start_angles = g.camera.get_hpr(self.stage)
        self.start_fov = g.camLens.get_hfov()
        self.transform = enemy.node.get_transform()
        self.hidden = enemy.node.is_hidden()
        enemy.node.reparent_to(self.stage)
        enemy.node.clear_transform()
        enemy.node.show()
        self.visual = getattr(enemy, "visual", None)
        if self.visual:
            self.visual.update(0, "attack", 0, 0, 0, 1, immediate=True)
            self.eyes = self.visual.eyes
            if self.visual.clips["attack"]:
                actor = self.visual.actor
                bundle = actor.get_part_bundle("modelRoot")
                for name in ("head", "beard", "upperarm.L", "upperarm.R"):
                    joint = bundle.find_child(name)
                    if joint:
                        self.controls[name] = (joint, NodePath(name))
        if hasattr(enemy, "rig"):
            rig = enemy.rig
            self.saved_pose = [(part, part.get_transform()) for part in (rig.body, rig.head, *rig.limbs)]
        # Keep walls, door leaves and the first-person light out of the close-up.
        g.floor.root.hide()
        self.lit = g.lighting.flashlight_on
        if self.lit:
            g.lighting.toggle_flashlight()
        g.round.tasks.cancel()
        g.task_keys.clear()
        g.transition("JUMPSCARE")
        g.menus.veil.show()
        self.impact = .4 if self.boss else .18
        self.strike = 1.04 if self.boss else .86
        g.round.audio.stop()
        if self.boss and self.variant != 1:
            g.round.audio.play("pant", volume=.46, pitch=.77)
        self.update(0)

    def attack_pose(self, t, grab, tilt):
        visual = self.visual
        actor = visual.actor
        clip = visual.clips["attack"]
        # Retime the grab and hold its peak for the close-up.
        for name in self.controls:
            actor.release_joint("modelRoot", name)
        last = actor.get_num_frames(clip) - 1
        progress = 0.44 * smooth(t / 0.49) + 0.32 * smooth((t - 0.49) / 1.18)
        if self.lift:
            progress = .21*smooth(t/.53)+.31*smooth((t-.55)/.25)+.17*smooth((t-1.14)/.17)
        actor.pose(clip, last * progress)
        actor.update(force=True)
        for name, (joint, control) in self.controls.items():
            world = Mat4()
            joint.get_net_transform(world)
            # Rotate around each animated pivot, then return to parent joint space.
            world.set_row(3, (0, 0, 0, 1))
            if name == "head":
                rotation = Mat4.rotate_mat(tilt, Vec3(0, 1, 0))
                rotation *= Mat4.rotate_mat(29 * grab, Vec3(1, 0, 0))
            elif name == "beard":
                rotation = Mat4.rotate_mat(-grab*(6+4*sin(t*25)),Vec3(1,0,0))
            else:
                side = 1 if name.endswith(".L") else -1
                rotation = Mat4.rotate_mat(-28 * grab, Vec3(1, 0, 0))
                rotation *= Mat4.rotate_mat(-side * 10 * grab, Vec3(0, 0, 1))
            inverse = Mat4(world)
            inverse.invert_in_place()
            control.set_mat(world * rotation * inverse * joint.get_value())
            actor.control_joint(control, "modelRoot", name)
        actor.update(force=True)

    def santa(self, t):
        grab = smooth((t - 0.21) / 0.23)
        snap = smooth((t - 0.28) / 0.085) - 1.45 * smooth((t - 0.58) / 0.14)
        tilt = 21 * snap + 2 * sin(23 * t) + 23 * smooth((t - self.strike + .08) / .1)
        tilt += (-18,15,-29)[self.variant]*smooth(t/.22)*(1-smooth((t-.39)/.24))
        surge = smooth((t - (.32 if self.variant==1 else .15)) / (.13 if self.variant==1 else .28))
        heave = 0.055 * sin(pi * surge) + grab * 0.015 * sin(16 * t)
        self.enemy.node.set_pos(0, 0.15 * surge, heave)
        self.enemy.node.set_hpr(2 * sin(9 * t), -2.5 * grab, tilt * 0.19)
        face = Point3(0, 0.2, 1.55)
        if self.visual:
            if self.visual.clips["attack"]:
                self.attack_pose(t, grab, tilt)
            else:
                self.visual.motion.set_hpr(0, -5 * grab, tilt * 0.6)
            if not self.eyes.is_empty():
                low, high = self.eyes.get_tight_bounds(self.stage)
                face = low + (high - low) * 0.5
        elif hasattr(self.enemy, "rig"):
            rig = self.enemy.rig
            rig.head.set_hpr(0, 0, tilt)
            for arm in rig.limbs[::2]:
                arm.set_p(78 * grab)
            face = rig.head.get_pos(self.stage)
        distance = 1.05 - .45 * surge + .045 * sin(11 * t) * grab
        distance += .16 * smooth((t - .65) / .27) - .39 * smooth((t - self.strike + .09) / .09)
        if self.game.round.basement:
            # Clear the projecting mask and leave room for the curled horns.
            distance += .24 - .11*smooth((t-.43)/.5)
        recoil = smooth((t-self.strike)/.47)
        side = (-1,1,.35)[self.variant]
        offset = Vec3(side*(.13*(1-surge)+.19*recoil),distance+.56*recoil,
                      .015-(.27 if self.variant==1 else .09)*(1-surge)-.64*recoil)
        return face, face+offset, .13

    def cookie(self, t):
        leap = min(t / 0.18, 1)
        impact = smooth(leap)
        twitch = impact * (0.4 + 0.6 * exp(-2 * max(0, t - 0.18)))
        self.enemy.node.set_pos(
            0.034 * sin(63 * t) * twitch, 0.58 * impact,
            0.74 * leap + 0.84 * leap * (1 - leap) + 0.03 * sin(45 * t) * twitch,
        )
        face = self.enemy.node.get_pos(self.stage) + Vec3(0, 0.13, 0.73)
        if hasattr(self.enemy, "rig"):
            rig = self.enemy.rig
            rig.body.set_hpr(0, 0, 4 * sin(41 * t) * twitch)
            rig.head.set_hpr(11 * sin(44 * t) * twitch, -5, 17 * sin(53 * t) * twitch)
            for i, limb in enumerate(rig.limbs):
                limb.set_p((102 if i % 2 == 0 else -40) * impact + 19 * sin(47 * t + i))
        bite = smooth((t - self.strike + .09) / .09)
        return face, Point3(0, 1.13 + .036 * sin(23 * t) - .09 * bite, 1.45), 0.18

    def snatch(self, t, previous):
        """Start by the boots, pull the victim up, pause, then drop the lens."""
        g = self.game
        audio = g.round.audio
        for beat, name, volume, pitch in ((.08,"heavy_boot",.82,.72),(.46,"cloth",.74,.76),
                (.61,"vault_thud",.73,.88),(.79,"pant",.46,.87),
                (1.15,"jumpscare",.88,.78),(1.26,"snarl",.85,.68),(1.54,"shut",.8,.82)):
            if previous < beat <= t:
                audio.play(name,volume=volume,pitch=pitch)
        rise = smooth((t-.49)/.33)
        catch = smooth((t-.54)/.2)
        slam = smooth((t-1.12)/.155)
        fall = smooth((t-1.29)/.33)
        lean = smooth(t/.55)
        sway = sin(pi*rise)
        tilt = -18*lean+31*rise-32*slam
        self.enemy.node.set_pos_hpr(0,.13*lean,0,8*(1-rise),-8*lean+6*rise,0)
        self.attack_pose(t,catch,tilt)
        low,high = self.eyes.get_tight_bounds(self.stage)
        face = low+(high-low)*.5
        focus = face + Vec3(0,0,-.76*(1-lean)-.16*fall)
        shake = g.settings["shake"]
        eye = face+Vec3(-.38*(1-rise)+.09*sway+.29*fall,
                        1.62-.47*lean-.51*rise-.235*slam+.76*fall,
                        -1.31*(1-rise)+.12*sway+.015-1.36*fall)
        g.camera.set_pos(self.stage,eye)
        g.camera.look_at(self.stage,focus)
        g.camera.set_r(10*(1-rise)+shake*(-14*sway+7*slam+64*fall))
        g.camLens.set_fov(72+(self.start_fov-62)*(1-lean)-16*rise+11*slam+9*fall)
        self.key.set_pos(face+Vec3(.39,.68,-.72))
        self.key.look_at(face)
        light = .11+.72*rise-.54*smooth((t-.87)/.22)+.98*slam
        self.key.node().set_color((1.74*light,.89*light,.46*light,1))
        self.rim.set_pos(face+Vec3(-.62,-.27,.26))
        self.rim.node().set_color((.36,.95,3.7,1))
        self.ink.show(1-smooth((abs(t-1.25)-.021)/.041))
        g.hud.shade.set_color(.32+.43*slam,.03,.08,.94)
        g.menus.veil.set_color(0,0,0,max(1-smooth(t/.16),smooth((t-1.48)/.18)))

    def update(self, dt):
        g = self.game
        previous = self.elapsed
        self.elapsed += dt
        t = self.elapsed
        if t >= self.DURATION - 1e-8:
            still = self.frame
            g.menus.file.still = still
            self.stop()
            g.round.result(False)
            if still:
                self.freeze = card(g.render2d,"last transmission",(-1,1,-1,1),(1,1,1,1))
                self.freeze.set_bin("fixed",38)
                self.freeze.set_depth_test(False)
                self.freeze.set_depth_write(False)
                self.freeze.set_texture(still)
                g.menus.veil.set_color(.003,.012,.019,.72)
                g.menus.result_fade = .32
                g.menus.pages["RESULT"].set_alpha_scale(0)
            return
        audio = g.round.audio
        if previous < 1.72 <= t:
            audio.play("drop",volume=.65)
            audio.play("cloth",volume=.42,pitch=.8)
        if t >= self.FEED:
            self.ink.show(0)
            if self.feed is None:
                self.release()
                g.menus.veil.hide()
                self.feed = Surveillance(g,self.variant)
            elapsed = t-self.FEED
            if self.frame is None and elapsed>=7.85 and previous>self.FEED+6:
                self.frame = g.win.get_screenshot()
            self.feed.update(elapsed)
            return
        if self.lift and self.visual and self.visual.clips["attack"]:
            self.snatch(t, previous)
            return
        if previous < self.impact - .06 <= t:
            audio.play("jumpscare", pitch=.88 if self.boss else 1.08)
        if previous < self.strike <= t:
            audio.stop("pant")
            audio.play("snarl" if self.boss else "gingerbread_screech",
                       volume=.75, pitch=1.28 if self.boss else .86)
        face, camera, whip = self.santa(t) if self.boss else self.cookie(t)
        ease = 1 - (1 - min(1, t / whip)) ** 3
        kick = ease * max(exp(-7 * abs(t - self.impact)), exp(-10 * abs(t - self.strike)))
        force = (0.14 + kick) * ease * (1 if self.boss else 1.45)
        force *= g.settings["shake"]
        jitter = Vec3(sin(93*t), sin(79*t), sin(113*t)) * (force * 0.014)
        g.camera.set_pos(self.stage, self.start_pos + (camera - self.start_pos) * ease + jitter)
        heading, pitch, roll = self.start_angles
        delta = (180 - heading + 180) % 360 - 180
        g.camera.set_hpr(self.stage, heading + delta * ease, pitch * (1 - ease) - 3 * ease
                         + force * 2 * sin(94*t), roll * (1 - ease) + force * 4 * sin(68*t))
        bite = smooth((t - self.strike + .08) / .1)
        fall = smooth((t-self.strike)/.5)
        g.camera.set_r(g.camera.get_r() + (-53,68,-37)[self.variant]*fall*g.settings["shake"])
        g.camera.set_p(g.camera.get_p()+fall*22)
        g.camLens.set_fov(self.start_fov + 10 * exp(-10*t) - 6 * ease + 5 * kick - 9 * bite)
        self.key.set_pos(face + Vec3(-.38, .72, -.32))
        self.key.look_at(face)
        light = .05 + .95 * smooth((t - self.impact + .1) / .1)
        light -= .91 * (smooth((t - self.strike + .35) / .18) - bite)
        self.key.node().set_color((1.35 * light, 1.65 * light, 2.4 * light, 1))
        self.rim.set_pos(face + Vec3(0.46, 0.05, -0.08))
        self.rim.node().set_color((1 + 2.8 * light + kick, 0.075, 0.13, 1))
        frost = 0 if g.settings["reduce_flash"] else exp(-18 * abs(t - 0.11))
        g.hud.shade.set_color(0.42 + 0.36 * kick, 0.54 * frost, 0.72 * frost + 0.08, 0.9)
        g.menus.veil.set_color(0, 0, 0, smooth((t - 1.35) / .29))

    def stop(self):
        self.ink.show(0)
        self.frame = None
        if self.freeze is not None:
            self.game.menus.result_fade = 0
            self.game.menus.pages["RESULT"].clear_color_scale()
            self.freeze.remove_node()
            self.freeze = None
        if self.feed is not None:
            self.feed.stop()
            self.feed = None
            self.game.camera.clear_transform()
            self.game.camLens.set_fov(self.game.player.fov)
        self.release()

    def release(self):
        if self.enemy is None:
            return
        g = self.game
        if self.visual:
            for name in self.controls:
                self.visual.actor.release_joint("modelRoot", name)
            self.controls.clear()
            self.visual.reset()
            self.enemy.attack_remaining = 0
        if hasattr(self.enemy, "rig"):
            for part, transform in self.saved_pose:
                part.set_transform(transform)
        self.enemy.node.reparent_to(g.floor.root)
        self.enemy.node.set_transform(self.transform)
        if self.hidden:
            self.enemy.node.hide()
        self.stage.detach_node()
        self.enemy = None
        g.floor.root.show()
        if self.lit:
            g.lighting.toggle_flashlight()
        g.hud.shade.set_color(0, 0, 0, 1)
        g.camera.clear_transform()
        g.camLens.set_fov(g.player.fov)

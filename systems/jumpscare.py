"""A short, clock-driven close-up using the same enemy that caught the player."""

from math import exp, sin, pi

from panda3d.core import Mat4, NodePath, Point3, PointLight, Spotlight, Vec3

from entities.player import smooth


class Jumpscare:
    DURATION = 1.75

    def __init__(self, game):
        self.game = game
        self.enemy = None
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
            self.eyes = self.visual.model.find("**/Yob_Eyes/+GeomNode")
            if self.visual.clips["attack"]:
                actor = self.visual.actor
                bundle = actor.get_part_bundle("modelRoot")
                for name in ("head", "upperarm.L", "upperarm.R"):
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
        g.round.audio.play("jumpscare")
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
        tilt = 14 * snap + 2 * sin(23 * t)
        surge = smooth((t - 0.15) / 0.28)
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
        distance = 0.85 - 0.23 * surge + 0.087 * sin(11 * t) * grab
        return face, face + Vec3(0, distance, 0.015), 0.13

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
        return face, Point3(0, 1.13 + 0.036 * sin(23 * t), 1.45), 0.18

    def update(self, dt):
        g = self.game
        self.elapsed += dt
        t = self.elapsed
        if t >= self.DURATION - 1e-8:
            self.stop()
            g.round.result(False)
            return
        g.round.audio.duck_loops(0.08 + 0.49 * exp(-25 * t))
        face, camera, whip = self.santa(t) if self.boss else self.cookie(t)
        ease = 1 - (1 - min(1, t / whip)) ** 3
        impact = 0.4 if self.boss else 0.18
        kick = ease * exp(-6 * abs(t - impact))
        force = (0.14 + kick) * ease * (1 if self.boss else 1.45)
        jitter = Vec3(sin(93*t), sin(79*t), sin(113*t)) * (force * 0.014)
        g.camera.set_pos(self.stage, self.start_pos + (camera - self.start_pos) * ease + jitter)
        heading, pitch, roll = self.start_angles
        delta = (180 - heading + 180) % 360 - 180
        g.camera.set_hpr(self.stage, heading + delta * ease, pitch * (1 - ease) - 3 * ease
                         + force * 2 * sin(94*t), roll * (1 - ease) + force * 4 * sin(68*t))
        g.camLens.set_fov(self.start_fov + 10 * exp(-10*t) - 6 * ease + 5 * kick)
        self.key.set_pos(face + Vec3(-0.29, 0.72, 0.36))
        self.key.look_at(face)
        self.key.node().set_color((3.1, 3.65, 4.5, 1))
        self.rim.set_pos(face + Vec3(0.46, 0.05, -0.08))
        self.rim.node().set_color((3.8 + kick, 0.075, 0.13, 1))
        frost = exp(-18 * abs(t - 0.11))
        g.hud.shade.set_color(0.42 + 0.36 * kick, 0.54 * frost, 0.72 * frost + 0.08, 0.9)
        g.menus.veil.set_color(0, 0, 0, smooth((t - 1.5) / 0.25))

    def stop(self):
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

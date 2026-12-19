import logging
from math import cos, dist, pi, radians, sin

import gltf
from panda3d.core import NodePath, Vec3

from entities.rig import Rig
from entities.yob_visual import YobVisual
from graphics.atmosphere import contact_shadow
from systems.navigation import Routes, clear_view


class Enemy:
    vision = 1
    cone_limit = 0.35
    breach_time = 2.4
    reaction = 0
    task_buffer = 0
    breach_recovery = 0

    def __init__(self, floor, models, route, routes=None):
        self.floor = floor
        self.anchors = [(a["x"], a["y"]) for a in floor.spec["task_anchors"]]
        self.route = [p for p in route if not self.near_task(p)]
        size = floor.spec["enemies"][self.kind]
        self.height, self.radius = size["height"], size["radius"]
        self.routes = routes or Routes(floor.collision, route[0], self.height, self.radius)
        self.node = floor.root.attach_new_node(self.kind)
        model = models / (self.kind + ".glb")
        if model.is_file():
            try:
                self.load_model(model)
            except (OSError, ValueError, RuntimeError, KeyError, IndexError) as error:
                logging.getLogger(__name__).warning("Enemy model %s unavailable: %s", model, error)
        if not self.node.get_num_children():
            self.rig = Rig(self.node, self.kind == "the_yob")
        self.shadow = contact_shadow(self.node, self.radius * 1.6, self.radius * 1.25)
        self.waypoints = [
            (i, floor.room_at(p)) for i, p in enumerate(self.route) if floor.room_at(p)
        ]
        self.slot = 0
        self.reset()

    def load_model(self, path):
        NodePath(gltf.load_model(str(path))).reparent_to(self.node)

    def reset(self):
        self.node.set_pos(*self.route[0], 0)
        self.node.look_at(*self.route[1], 0)
        self.index = 1
        self.guard = None
        self.state = "PATROL"
        self.target = self.route[1]
        self.search = self.step = self.clock = 0
        self.zone = self.destination = None
        self.witnessed = False
        self.spotted = self.stun = self.phase = self.lure = 0
        self.obstruction = None
        self.battering = self.breach_pause = 0
        self.path = []
        self.replan = 0
        self.shocked = False
        self.rage = 0
        self.vision = 1
        self.visible = False
        self.alert = 0
        self.last_view = None
        self.next_scan = self.slot / 42
        if hasattr(self, "rig"):
            self.rig.eyes.show()
            self.rig.body.set_hpr(0, 0, 0)
            self.rig.body.set_z(0)

    def shock(self):
        self.shocked = True
        self.stun = 4.5 if self.kind == "the_yob" else 9.0
        self.rage = self.lure = self.spotted = self.alert = 0
        self.state, self.search = "SEARCH", 3.5
        self.witnessed = False

    def recover(self, dt):
        self.stun = max(0, self.stun - dt)
        if self.shocked and hasattr(self, "rig"):
            rig = self.rig
            twitch = sin(self.clock * 57)
            rig.body.set_p((-31 if rig.boss else 88) + 3 * twitch)
            rig.body.set_r(4 * twitch)
            rig.body.set_z(0.16 if not rig.boss else 0.04)
            if not rig.boss:
                if self.stun < 0.5 and twitch > 0:
                    rig.eyes.show()
                else:
                    rig.eyes.hide()
        if self.stun < 1e-8:
            self.stun = 0
            if self.shocked and self.kind == "the_yob":
                self.rage = 6
            self.shocked = False
            if hasattr(self, "rig"):
                self.rig.body.set_p(0)
                self.rig.eyes.show()

    def near_task(self, point):
        return any(dist(point, anchor) < self.task_buffer for anchor in self.anchors)

    def sight_range(self, flashlight_on, crouched):
        return self.sight

    def react_to_sighting(self, dt, noticed, point, audio):
        return False

    def investigate_alert(self, point):
        if not self.stun and not self.guard:
            self.alert = 3.5
            self.lure = 0
            self.spotted = 0
            self.replan = 0
            self.state, self.target = "INVESTIGATE", point

    def line_of_sight(self, point, eye, flashlight_on, crouched, *, flush=False):
        delta = Vec3(point[0]-self.node.get_x(), point[1]-self.node.get_y(), 0)
        d2 = delta.length_squared()
        radius = self.sight_range(flashlight_on, crouched) * self.vision
        if self.state == "CHASE":
            radius += self.retention
        if d2 > radius * radius:
            return False
        limit = self.peripheral if d2 <= 81 else self.cone_limit
        if flush and d2 > 2.4**2:
            if self.state not in ("SEARCH", "INVESTIGATE") or d2 > 3.6**2:
                return False
            limit = .985
        facing = self.node.get_quat().get_forward().dot(delta)
        if not (flush and d2 <= 2.4**2) and (facing < 0 or facing*facing < limit*limit*d2):
            return False
        return clear_view(self.floor.collision.bounds,
                          (*self.node.get_pos().xy, self.eye_height), (*point, eye))

    def sees(self, point, eye, flashlight_on=True, crouched=False, *, exposed=False):
        if crouched and not flashlight_on and not exposed:
            zone = self.floor.hiding.zone_at((*point, 0))
            if zone is not None:
                return (isinstance(zone, tuple) and self.kind == "the_yob"
                        and self.inspection == zone
                        and self.line_of_sight(point, eye, False, True, flush=True))
        return self.line_of_sight(point, eye, flashlight_on, crouched)

    @property
    def peripheral(self):
        return self.cone_limit

    retention = 0

    def detected(self, dt, tracking, distance, player, audio):
        self.spotted = self.spotted + dt if tracking else 0
        return tracking and self.spotted >= self.reaction - 1e-8

    def blocked_door(self, goal, dt, player, audio):
        door = next(
            (
                d
                for d in self.floor.doors
                if d.closed and d.box.overlaps_body(*goal, 0, self.height, self.radius)
            ),
            None,
        )
        if door is not self.obstruction:
            self.obstruction, self.battering = door, 0
        if not door:
            return False
        self.node.look_at(*door.center, 0)
        boss = self.kind == "the_yob"
        if not door.latched:
            if boss and self.state != "CHASE" and not door.duration:
                if not self.battering:
                    audio.play("rattle",door.node,volume=.63)
                self.battering += dt
                if self.battering < .46:
                    door.batter(self.battering)
                    return True
            door.push(self.node.get_pos(), audio, self.state == "CHASE", boss and self.state!="CHASE")
            return True
        if self.state == "SEARCH":
            self.state = "INVESTIGATE"
        if not self.battering or int(self.battering / 0.6) != int((self.battering + dt) / 0.6):
            audio.play("door_slam" if boss else "vault_thud", door.node)
            if boss:
                player.shake = 0.16 * max(0, 1 - dist(player.body.get_pos().xy, door.center) / 6)
        self.battering += dt
        door.batter(self.battering)
        if self.battering >= self.breach_time - 1e-8:
            door.breach(audio)
            self.breach_pause = self.breach_recovery
            if boss:
                player.shake = max(
                    player.shake, 0.23 * max(0, 1 - dist(player.body.get_pos().xy, door.center) / 8)
                )
            self.obstruction, self.battering = None, 0
        return True

    def movement_speed(self, dt):
        speed = self.chase_speed() if self.state == "CHASE" else self.walk
        return speed * 1.12 if self.rage > 0 and self.state in ("SEARCH", "CHASE") else speed

    def footfall(self, player, audio):
        audio.play(self.sound, self.node)

    def update(self, dt, player, zone, noises, audio):
        self.clock += dt
        pos = tuple(self.node.get_pos().xy)
        point = tuple(player.body.get_pos().xy)
        if hasattr(self, "rig"):
            self.rig.pose(self.clock, self.phase, player, self.state == "CHASE", self.stun > 0)
        if self.stun > 0:
            self.obstruction, self.battering = None, 0
            self.recover(dt)
            self.spotted = 0
            self.state, self.search = "SEARCH", 3.5
            return False
        if self.breach_pause > 0:
            self.breach_pause = max(0, self.breach_pause - dt)
            return False
        previously_visible = self.visible
        distance = dist(pos, point)
        snow = isinstance(zone, tuple)
        tucked = snow and player.is_hidden
        eye = player.eye + player.body.get_z()
        view = (zone, tucked, player.flashlight_on, player.crouched)
        if (distance <= 6 or self.state == "CHASE" or self.clock >= self.next_scan
                or view != self.last_view):
            self.visible = self.sees(point, eye, player.flashlight_on, player.crouched,
                                     exposed=snow and not tucked)
            self.last_view = view
            self.next_scan = (int(self.clock * 14 - self.slot / 3) + 1 + self.slot / 3) / 14
        visible = self.visible
        if snow:
            self.witnessed = tucked and visible
        elif zone != self.zone:
            self.witnessed = zone is not None and distance < 2.5 and (visible or previously_visible)
        elif distance > 2.5:
            self.witnessed = False
        self.zone = zone
        protected = player.is_hidden and not self.witnessed
        tracking = (visible or self.witnessed) and not protected
        noticed = self.detected(dt, tracking, distance, player, audio)
        if self.react_to_sighting(dt, noticed and not self.lure, point, audio):
            return False
        lure = next(
            (
                event[0] for event in reversed(noises)
                if not self.guard
                and (getattr(event, "kind", None) == "ornament"
                     or event[1] == 14 and getattr(event, "kind", None) != "task")
                and dist(pos, event[0]) <= event[1]
            ),
            None,
        )
        self.lure = max(0, self.lure - dt)
        self.alert = max(0, self.alert - dt)
        responding = self.alert and self.state == "INVESTIGATE"
        if self.guard and self.pending_glass is not None:
            lure, self.pending_glass = self.pending_glass, None
            self.alert = 0
            responding = False
            self.destination = None
            self.path.clear()
        if lure and not responding:
            self.lure = 10 if self.guard else 2.4
            self.replan = 0
            self.state, self.target = "INVESTIGATE", lure
        heard = heard_kind = None
        for event in reversed(noises):
            p, radius = event
            kind = getattr(event, "kind", None)
            if kind == "alarm" or kind == "gift" and self.kind != "the_yob":
                continue
            if dist(pos, p) <= radius * (1 if kind in ("gift", "task") else self.hearing):
                heard, heard_kind = p, kind
                break
        if responding or self.lure:
            tracking = noticed = False
            self.spotted = 0
        elif self.guard:
            tracking = False
            noticed = distance < 1.25
            self.state = "GUARD"
            self.target = self.watch if self.clock % 5.6 < 2.8 else self.guard
        elif noticed:
            self.state, self.target = "CHASE", point
        elif heard and (heard_kind == "gift" or not protected or heard != point):
            self.state, self.target = "INVESTIGATE", heard
        elif self.state == "CHASE":
            self.state, self.search = "SEARCH", 3.5
        elif self.state == "SEARCH":
            self.search -= dt
            if self.search <= 0:
                self.state = "PATROL"

                current = self.floor.room_at(pos)
                choices = [i for i, room in self.waypoints if room != current]
                self.index = min(choices, key=lambda i: dist(pos, self.route[i]))
        if (
            self.state in ("SEARCH", "INVESTIGATE")
            and not (self.lure or responding)
            and self.near_task(self.target)
        ):
            self.target = min(
                (p for p in self.routes.links if not self.near_task(p)),
                key=lambda p: dist(p, self.target),
            )
        if self.state == "PATROL":
            if dist(pos, self.route[self.index]) < 0.14:
                self.index = (self.index + 1) % len(self.route)
            self.target = self.route[self.index]

        self.replan -= dt
        if self.destination != self.target and (self.replan <= 0 or not self.path):
            self.path = self.routes.path(pos, self.target)
            self.destination = self.target
            self.replan = 0.18
        while self.path and dist(self.path[0], pos) < 0.075:
            self.path.popleft()
        if not self.path or (tracking and not noticed):
            self.obstruction, self.battering = None, 0
        speed = self.movement_speed(dt)
        if tracking and not noticed:
            # Face the player during the reaction window instead of rushing a task noise.
            if dist(pos, point) > 0.001:
                self.node.look_at(*point, 0)
        elif self.path:
            goal = self.path[0]
            if self.blocked_door(goal, dt, player, audio):
                return False
            direction = Vec3(goal[0] - pos[0], goal[1] - pos[1], 0)
            motion = direction.normalized() * min(direction.length(), speed * dt)
            x, y = self.floor.collision.slide(*pos, 0, motion.x, motion.y, self.height, self.radius)
            self.node.look_at(*goal, 0)
            self.node.set_pos(x, y, 0)
            covered = dist(pos, (x, y))
            self.phase = (self.phase + pi * covered / self.stride) % (2 * pi)
            self.step -= covered
            if covered and self.step <= 0:
                self.footfall(player, audio)
                self.step += self.stride
        elif self.state == "GUARD":
            self.node.set_h(-90)
            if visible and distance > .01:
                self.node.look_at(*point, 0)
        elif self.guard and self.lure:
            # Keep inspecting the glass until the entire escape window ends.
            self.node.set_h(self.node.get_h()+dt*28)
        elif self.state == "INVESTIGATE":
            self.state, self.search = "SEARCH", 3.5
        elif self.state == "SEARCH":
            self.node.set_h(self.node.get_h() + 100 * dt)
        self.rage = max(0, self.rage - dt)
        reach = 0.6 if self.witnessed else 0.06
        close = dist(self.node.get_pos().xy, point) <= self.radius + player.radius + reach
        return (
            close
            and (noticed or self.witnessed or not self.reaction)
            and not protected
            and clear_view(
                self.floor.collision.bounds, (*self.node.get_pos().xy, 0.55), (*point, 0.55)
            )
        )


class Yob(Enemy):
    cone_limit = cos(radians(43))
    peripheral = cos(radians(64))
    retention = 6
    reaction = .2

    def sight_range(self, flashlight_on, crouched):
        if getattr(self.floor, "outdoors", False):
            return 32 if flashlight_on else (13 if crouched else 24)
        return 18 if flashlight_on else (8 if crouched else 14)

    def clear_suspicion(self):
        self.spotted = self.suspicion = 0
        self.inspection = None
        self.visible = self.witnessed = False
        self.last_view = self.zone = None
        self.target = self.route[1]
        self.destination = None
        self.path.clear()

    def detected(self, dt, tracking, distance, player, audio):
        if self.witnessed and player.pocket:
            self.alert = self.lure = 0
        if not tracking or self.lure or self.alert:
            self.spotted = self.suspicion = 0
            return False
        self.spotted += dt
        delay = .2
        if distance > 10:
            delay = .93 + min(.17, (distance-10)*.009)
            delay -= .24 if player.flashlight_on else 0
            delay -= .14 if player.speed < .1 else 0
        previous = self.suspicion
        self.suspicion = min(1, previous + dt/delay)
        if self.state == "CHASE" or self.witnessed:
            self.suspicion = 1
        elif distance > 10:
            for threshold, gain in ((.01,.18),(.4,.33),(.76,.56)):
                if previous < threshold <= self.suspicion:
                    audio.play("yob_jingle", volume=gain, pitch=.82+threshold*.62)
        return self.suspicion >= 1-1e-8

    eye_height = 1.75
    kind = "the_yob"
    hearing, sight, walk, stride = 1.18, 8, .86, .77
    WINDUP, RUSH, RECOVERY = .48, 1.05, 2.2
    sound = "yob_step"
    CHASE_SPEED = 4.42
    breach_time = 2.18
    breach_recovery = .10
    visual = None

    def load_model(self, path):
        self.visual = YobVisual(path, self.node, self.CHASE_SPEED)

    def reset(self):
        super().reset()
        self.clear_suspicion()
        self.pending_glass = None
        self.attack_remaining = self.momentum = 0
        self.rush_timer = 0
        self.chase_pose = 0
        self.step = self.stride
        if self.visual:
            self.visual.reset()

    def movement_speed(self, dt):
        if self.guard and self.lure:
            return 1.85
        self.momentum = min(.32, self.momentum + dt) if self.state == "CHASE" else 0
        if self.state == "CHASE":
            t = self.momentum / .32
            top = 6.25 if 0 < self.rush_timer <= self.RUSH else super().movement_speed(dt)
            return self.walk + (top - self.walk) * t * (2 - t)
        return self.walk

    def guard_exit(self, exit_point):
        self.reset()
        self.guard = self.routes.nearest((exit_point[0]+1, exit_point[1]))
        x,y = self.guard
        self.watch = self.routes.nearest((x+.25,y+1))
        self.sweep = self.routes.nearest((x+1,y+4))
        self.state, self.target = "GUARD", self.guard
        self.node.set_pos_hpr(*self.guard, 0, -90, 0, 0)

    @property
    def door_clear(self):
        return bool(self.guard and self.lure and dist(self.node.get_pos().xy, self.guard) >= 2)

    def footfall(self, player, audio):
        super().footfall(player, audio)
        distance = dist(self.node.get_pos().xy, player.body.get_pos().xy)
        for door in self.floor.doors:
            if dist(self.node.get_pos().xy,door.center)<2.8:
                door.sway = max(door.sway,.69)
        if distance <= 7:
            audio.play("yob_jingle", self.node)
        if distance < 22:
            force = (1 - distance / 22)**1.12
            player.stomp = force * (.78 if self.state == "CHASE" else 1)
            player.stomp_age = 0
            player.shake = max(player.shake, .055 * force)
            audio.play("heavy_boot", volume=.94*force, pitch=1.12 if self.state == "CHASE" else 1)

    def update(self, dt, player, zone, noises, audio):
        before = self.node.get_pos().xy
        # A hit stuns first. Preserve the sound across recovery and hitstop.
        if self.guard:
            for event in reversed(noises):
                if getattr(event,"kind",None) not in ("ornament","impact"):
                    continue
                point, radius = event
                if dist(before,point) <= radius or dist(self.guard,point) <= radius:
                    target = self.routes.nearest(point)
                    # For glass at his feet, sweep the foyer instead of standing still.
                    self.pending_glass = self.sweep if dist(target,self.guard)<3 else target
                    break
        stunned = self.stun > 0
        self.rush_timer = max(-self.RECOVERY, self.rush_timer - dt)
        hit = super().update(dt, player, zone, noises, audio)
        if stunned:
            target = self.target
            self.clear_suspicion()
            if not self.shocked:
                self.target = target
        if self.inspection != player.pocket:
            self.inspection = None
        if self.visual and 0 < self.suspicion < 1:
            self.visual.glint = self.suspicion
        speed = dist(before, self.node.get_pos().xy) / dt if dt else 0
        distance = dist(self.node.get_pos().xy, player.body.get_pos().xy)
        if self.state != "CHASE" or stunned or self.breach_pause or self.obstruction:
            self.momentum = 0
            self.rush_timer = 0
        elif self.rush_timer <= -self.RECOVERY and 2.2 < distance < 12 and self.visible:
            self.rush_timer = self.WINDUP + self.RUSH
            audio.play("yob_growl", self.node)
        state = ("chase" if self.state == "CHASE" else "walk") if speed > 0.05 else "idle"
        reach = max(0, 1 - distance / 3.5)
        if not self.visual:
            if not stunned:
                lean = (13 + 4 * reach) * min(1, speed / self.CHASE_SPEED) if state == "chase" else 0
                self.chase_pose += (lean - self.chase_pose) * min(1, 15 * dt)
                self.rig.body.set_p(-self.chase_pose)
                if state == "chase":
                    self.rig.body.set_h(8 * sin(self.phase))
                    self.rig.body.set_r(7 * sin(self.phase))
                    self.rig.body.set_z(.036 * sin(self.phase) ** 2)
                    self.rig.limbs[0].set_p(self.rig.limbs[0].get_p() + 32 * reach)
                    self.rig.limbs[2].set_p(self.rig.limbs[2].get_p() + 32 * reach)
                else:
                    self.rig.body.set_h(0)
            return hit
        if hit and not self.attack_remaining:
            self.attack_remaining = self.visual.attack_duration
        if stunned:
            self.attack_remaining = 0
            self.visual.update(dt, "stun", self.phase, self.clock, 0, 1)
        elif self.attack_remaining:
            self.animate_attack(dt)
        else:
            ref = self.visual.reference_speed(state, self.stride)
            self.visual.update(dt, state, self.phase, self.clock, speed, ref, reach=reach,
                               rushing=self.rush_timer > 0)
        return hit

    def animate_attack(self, dt):
        if self.attack_remaining and self.visual:
            elapsed = self.visual.attack_duration - self.attack_remaining
            self.visual.update(dt, "attack", self.phase, elapsed, 0, 1)
            self.attack_remaining = max(0, self.attack_remaining - dt)

    def chase_speed(self):
        return self.CHASE_SPEED

from math import dist
import logging

import gltf
from panda3d.core import NodePath, Vec3

from graphics.geometry import box_mesh, surface
from systems.navigation import clear_view, Routes


class Enemy:
    cone_limit = .35
    reaction = 0
    task_buffer = 0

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
                NodePath(gltf.load_model(str(model))).reparent_to(self.node)
            except Exception as error:
                logging.warning("Enemy model %s unavailable: %s", model, error)
        if not self.node.get_num_children():
            self.build()
        self.reset()

    def reset(self):
        self.node.set_pos(*self.route[0], 0)
        self.node.look_at(*self.route[1], 0)
        self.index = 1
        self.state = "PATROL"
        self.target = self.route[1]
        self.search = self.step = self.clock = 0
        self.zone = self.destination = None
        self.witnessed = False
        self.spotted = 0
        self.path = []
        self.replan = 0

    def near_task(self, point):
        return any(dist(point, anchor) < self.task_buffer for anchor in self.anchors)

    def sight_range(self, flashlight_on, crouched):
        return self.sight

    def sees(self, point, eye, flashlight_on=True, crouched=False):
        delta = Vec3(point[0]-self.node.get_x(), point[1]-self.node.get_y(), 0)
        if delta.length() > self.sight_range(flashlight_on, crouched):
            return False
        if delta.length() and self.node.get_quat().get_forward().dot(delta.normalized()) < self.cone_limit:
            return False
        return clear_view(self.floor.collision.bounds,
                          (*self.node.get_pos().xy, self.eye_height), (*point, eye))

    def update(self, dt, player, zone, noises, audio):
        self.clock += dt
        pos = tuple(self.node.get_pos().xy)
        point = tuple(player.body.get_pos().xy)
        visible = self.sees(point, player.eye, player.flashlight_on, player.crouched)
        if zone != self.zone:
            self.zone = zone
            self.witnessed = zone is not None and visible and self.spotted >= self.reaction - 1e-8
        protected = player.is_hidden and not self.witnessed
        tracking = visible and not protected
        self.spotted = self.spotted + dt if tracking else 0
        noticed = tracking and self.spotted >= self.reaction - 1e-8
        heard = next((p for p, radius in reversed(noises)
                      if dist(pos, p) <= radius*self.hearing), None)
        if noticed:
            self.state, self.target = "CHASE", point
        elif heard and not protected:
            self.state, self.target = "INVESTIGATE", heard
        elif self.state == "CHASE":
            self.state, self.search = "SEARCH", 4
        elif self.state == "SEARCH":
            self.search -= dt
            if self.search <= 0:
                self.state = "PATROL"
                self.index = min(range(len(self.route)), key=lambda i: dist(pos, self.route[i]))
        if self.state in ("SEARCH", "INVESTIGATE") and self.near_task(self.target):
            self.target = min((p for p in self.routes.links if not self.near_task(p)),
                              key=lambda p: dist(p, self.target))
        if self.state == "PATROL":
            if dist(pos, self.route[self.index]) < .14:
                self.index = (self.index + 1) % len(self.route)
            self.target = self.route[self.index]

        self.replan -= dt
        if self.destination != self.target and (self.replan <= 0 or not self.path):
            self.path = self.routes.path(pos, self.target)
            self.destination = self.target
            self.replan = .18
        while self.path and dist(self.path[0], pos) < .075:
            self.path.popleft()
        if tracking and not noticed:
            # Face the player during the reaction window instead of rushing a task noise.
            if dist(pos, point) > .001:
                self.node.look_at(*point, 0)
        elif self.path:
            goal = self.path[0]
            direction = Vec3(goal[0]-pos[0], goal[1]-pos[1], 0)
            speed = self.chase_speed() if self.state == "CHASE" else self.walk
            motion = direction.normalized() * min(direction.length(), speed*dt)
            x, y = self.floor.collision.slide(*pos, 0, motion.x, motion.y, self.height, self.radius)
            self.node.look_at(*goal, 0)
            self.node.set_pos(x, y, 0)
            self.step -= dist(pos, (x, y))
            if self.step <= 0:
                audio.play(self.sound, self.node)
                self.step = self.stride
        elif self.state == "INVESTIGATE":
            self.state, self.search = "SEARCH", 4
        elif self.state == "SEARCH":
            self.node.set_h(self.node.get_h() + 100*dt)
        reach = .6 if self.witnessed else .06
        close = dist(self.node.get_pos().xy, point) <= self.radius + player.radius + reach
        return close and not protected and clear_view(
            self.floor.collision.bounds, (*self.node.get_pos().xy, .55), (*point, .55))


class Yob(Enemy):
    eye_height = 1.75
    kind = "the_yob"
    hearing, sight, walk, stride = 1, 8, 1.15, .85
    sound = "yob_steps"

    def chase_speed(self):
        return 2.45

    def build(self):
        coat = surface("Oxblood", (.22, .014, .018), .88)
        black = surface("Coal", (.017, .012, .014), .8)
        trim = surface("Fur", (.47, .34, .22), .98)
        box_mesh(self.node, "coat", (0, 0, .87), (.79, .55, 1.27), coat)
        box_mesh(self.node, "collar", (0, 0, 1.49), (.87, .61, .14), trim)
        box_mesh(self.node, "hood", (0, 0, 1.74), (.51, .49, .42), coat)
        box_mesh(self.node, "mask", (0, .247, 1.73), (.38, .035, .25), black)
        for side in (-1, 1):
            box_mesh(self.node, "boot", (.21*side, 0, .14), (.24, .43, .28), black)
            box_mesh(self.node, "sleeve", (.44*side, 0, 1.05), (.18, .4, .83), coat)

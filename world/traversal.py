"""Floor 1 hinged leaves. Routes retain the open layout so pursuers reach a blocked jamb."""

from math import cos, dist, sin
from random import random

from graphics.geometry import box_mesh, oval, rod, surface
from world.hardware import BRASS
from world.collision import Bounds


class Hinge:
    def __init__(self, floor, data):
        width = floor.spec["doorway_size"]["width"]
        height = floor.spec["doorway_size"]["height"]
        x, y = self.center = data["x"], data["y"]
        self.axis = int(data["orientation"] == "east-west")
        self.collision = floor.collision
        self.box = Bounds(
            (x, y, height / 2), (width, 0.09, height) if self.axis else (0.09, width, height)
        )
        self.node = floor.root.attach_new_node(data["id"] + "-hinge")
        self.base = 0 if self.axis else 90
        pivot = (x - width / 2 if self.axis else x, y if self.axis else y - width / 2, 0)
        self.swing = -95 if data["id"] == "kitchen_pantry" else 95
        iron = surface("Forged iron", (0.09, 0.075, 0.06), 0.42, metallic=0.72)
        wood = surface("Stained oak", (0.32, 0.19, 0.11), 0.83, texture=floor.surfaces["wood"][1])
        for i in range(7):
            box_mesh(
                self.node,
                "plank",
                ((i + 0.5) * width / 7, 0, height / 2),
                (width / 7 - 0.002, 0.08, height - 0.02),
                wood,
            )
        box_mesh(self.node, "backing", (width / 2, 0, height / 2), (width, 0.04, height), wood)
        for sign in (-1, 1):
            for z in (.16, .93, height-.16):
                box_mesh(self.node,"raised oak rail",(width/2,sign*.05,z),(width-.11,.035,.085),wood)
            for j in (.09,width-.09):
                box_mesh(self.node,"stile",(j,sign*.046,height/2),(.084,.021,height-.14),wood)
            for z in (.34,height-.34):
                for dx in (.09,.25,.4):
                    rod(self.node,(dx,sign*.042,z),(dx,sign*.061,z),.014,BRASS)

            for z in (0.34, height - 0.34):
                box_mesh(self.node, "strap", (0.23, sign * 0.046, z), (0.46, 0.015, 0.063), iron)
            box_mesh(
                self.node, "plate", (width - 0.13, sign * 0.05, 1.03), (0.09, 0.02, 0.24), iron
            )
            box_mesh(
                self.node, "grip", (width - 0.20, sign * 0.083, 1.05), (0.19, 0.06, 0.043), BRASS
            )
        # Flatten local geometry before positioning. Flattening a translated pivot
        # bakes world coordinates into the vertices and makes it orbit the origin.
        self.node.flatten_strong()
        self.node.set_pos(*pivot)
        self.width = width
        # Keep the pivot hardware and suspended brass bell independent of the leaf.
        frame = floor.batches[data["connects"][0]].attach_new_node("oak casing")
        for z in (.34,1.2,height-.34):
            rod(frame,(0,0,z-.1),(0,0,z+.1),.054,BRASS)
        for x in (-.048,width+.048):
            box_mesh(frame,"jamb",(x,0,height/2),(.092,.32,height),wood)
        box_mesh(frame,"lintel",(width/2,0,height+.05),(width+.2,.32,.1),wood)
        frame.flatten_strong()
        frame.set_pos(*pivot)
        frame.set_h(self.base)
        self.bell = floor.root.attach_new_node("sleigh bell")
        rod(self.bell,(0,0,0),(0,0,-.115),.008,iron)
        oval(self.bell,(0,0,-.132),(.042,.042,.049),BRASS)
        self.bell.flatten_strong()
        self.bell.set_pos(frame,width-.11,.13,height-.01)
        self.bell.set_h(self.base)
        self.debris = floor.root.attach_new_node("splintered boards")
        for i in range(6):
            box_mesh(self.debris,"oak shard",((i-2.5)*.19,.57*sin(i*9),.014+i*.004),
                     (.089,.28+.27*abs(cos(i)),.022),wood).set_h(i*41)
        self.debris.flatten_strong()
        self.debris.set_pos_hpr(x,y,0,self.base,0,0)
        self.closed = False
        self.reset()

    def solid(self, value):
        if value == self.closed:
            return
        if value:
            self.collision.add_box(self.box.center, self.box.size)
        else:
            self.collision.remove_box(self.box)
        self.closed = value

    def reset(self, closed=False):
        self.solid(closed)
        self.latched = False
        self.broken = self.closing = False
        self.elapsed = self.duration = 0
        self.hold = 1.27
        self.peek = self.rebound = self.sway = 0
        self.hit = set()
        self.debris.hide()
        self.collision.leaves.discard(self)
        self.bell.set_p(0)
        self.node.show()
        self.node.set_h(self.base if closed else self.base + self.swing)
        if not closed:
            self.collision.leaves.add(self)

    def occludes(self, a, b):
        if not self.closed:
            return False
        axis = self.axis
        delta = b[axis]-a[axis]
        if abs(delta)<.001:
            return False
        t = (self.center[axis]-a[axis])/delta
        j = 1-axis
        return 0<t<1 and abs(a[j]+t*(b[j]-a[j])-self.center[j]) < self.width/2

    def pushing(self, player):
        a = self.axis
        gap = self.center[a] - player.body.get_pos()[a]
        return (self.closed and abs(gap) <= player.radius + .22
                and player.push[a] * gap > .025)

    def push(self, point, audio, running=False, searching=False):
        if not self.closed or self.duration:
            return
        side = 1 if point[self.axis] < self.center[self.axis] else -1
        self.swing = (1 if self.axis else -1) * side * 94
        self.start("OPEN")
        self.duration = .91 if searching else .22 if running else .35
        self.peek = .65 if searching and random() < .38 else 0
        self.sway = 1.2
        audio.play("latch", self.node, volume=.48 if running else .3)
        audio.play("door_creak", self.node, pitch=1.24 if running else .92)

    def action(self):
        return "PUSH" if self.closed else "SLAM"

    def start(self, action):
        if self.broken or self.duration:
            return
        self.initial = self.node.get_h()-self.base
        self.hit.clear()
        self.rebound = 0
        self.closing = action != "OPEN"
        self.latched = action == "SLAM"
        self.elapsed = 0
        self.duration = 0.18 if action == "SLAM" else 0.48

    def leaf_distance(self, x, y):
        # Project the capsule centre onto the actual rotated slab, not its AABB.
        x -= self.node.get_x()
        y -= self.node.get_y()
        heading = self.node.get_h()*.01745329252
        u,v = cos(heading),sin(heading)
        along = max(0,min(self.width,u*x+v*y))
        return (x-u*along)**2+(y-v*along)**2

    def resists(self,x,y,nx,ny,radius):
        if abs(nx-self.center[0])>2 or abs(ny-self.center[1])>2:
            return False
        gap = self.leaf_distance(nx,ny)
        if gap >= (radius+.042)**2 or gap>=self.leaf_distance(x,y):
            return False
        # Leaning on the open leaf folds it back against the wall.
        if not self.duration and abs(self.swing)<164:
            self.initial = self.node.get_h()-self.base
            self.swing = 164 if self.swing>0 else -164
            self.duration,self.elapsed,self.closing = .35,0,False
        return True

    def near_arc(self, point, radius):
        a = self.axis
        cross = point[1-a]-self.center[1-a]+self.width/2
        gap = (point[a]-self.center[a]) * (1 if self.axis else -1)
        depth = gap if self.swing>0 else -gap
        return ((abs(self.swing)>100 or cross >= -radius) and depth >= -radius and
                cross*cross+depth*depth <= (self.width+radius)**2)

    def update(self, dt, player, enemies):
        if self.broken:
            return
        audio = self.effects.audio
        if self.sway:
            self.sway = max(0,self.sway-dt)
            self.bell.set_p(24*self.sway*sin(16*self.sway))
        if self.rebound:
            self.rebound = max(0,self.rebound-dt)
            self.node.set_h(self.base + self.swing*.028*sin(18*self.rebound)*self.rebound/.175)
        if not self.duration and not self.closed:
            self.hold -= dt
            if self.hold <= 0:
                if (self.near_arc(player.body.get_pos(),player.radius+.14)
                        or any(self.near_arc(e.node.get_pos(),e.radius+.12) for e in enemies)):
                    self.hold = .15
                else:
                    self.start("RETURN")
                    self.duration = .81
        if not self.duration:
            return
        if self.peek and self.elapsed >= .23:
            self.peek = max(0,self.peek-dt)
            return
        # The closer yields to traffic. A deliberate slam can still strike a pursuer.
        if self.closing and not self.latched and (
                self.near_arc(player.body.get_pos(),player.radius+.035) or
                any(self.near_arc(e.node.get_pos(),e.radius+.03) for e in enemies)):
            self.duration = .24
            self.elapsed = 0
            self.initial = self.node.get_h()-self.base
            self.closing = False
        self.elapsed += dt
        t = min(1,(self.elapsed+1e-8)/self.duration)
        if self.closing and self.box.overlaps_body(*player.body.get_pos(),player.eye,player.radius):
            if self.elapsed > self.duration+.35:
                self.reset()
                return
            t = min(.18,t)
        if self.closing:
            angle = self.initial*(1-t*t*(3-2*t))
        else:
            # Momentum carries the leaf past its rest angle before the spring settles.
            travel = 1-(1-t)**3 + .065*sin(2*3.14159*(t-.34))*sin(3.14159*t)
            if self.duration > .8:
                travel = t*t*(3-2*t)
            angle = self.initial+(self.swing-self.initial)*travel
            if abs(angle)>75:
                self.solid(False)
        self.node.set_h(self.base+angle)
        if not self.closed:
            self.collision.leaves.add(self)
        # Catch the pursuer during the swing, before the next chase movement.
        if self.closing and self.latched and t >= .24:
            for enemy in enemies:
                if enemy in self.hit:
                    continue
                pos = enemy.node.get_pos()
                a = self.axis
                gap = pos[a] - self.center[a]
                across = pos[1-a] - self.center[1-a]
                hit = self.latched and abs(gap) <= .86 and abs(across) <= .77
                if hit or self.box.overlaps_body(*pos, enemy.height, enemy.radius):
                    # Knock a pursuer in the jamb back onto the far side of the door.
                    sign = 1 if gap > 0 else -1
                    if abs(gap) < enemy.radius:
                        sign = 1 if player.body.get_pos()[a] < self.center[a] else -1
                    for offset in ((1.06, enemy.radius+.06) if hit else (enemy.radius+.06,)):
                        dest = list(self.center)
                        dest[a] += sign * offset
                        if not self.collision.blocked(*dest, 0, enemy.height, enemy.radius):
                            break
                    else:
                        self.reset()
                        return
                    enemy.node.set_pos(*dest, 0)
                    enemy.destination = None
                    enemy.path.clear()
                    if hit:
                        self.hit.add(enemy)
                        audio.play("cloth",self.node)
                        enemy.stun = max(enemy.stun, 1 if enemy.kind == "the_yob" else 2)
                        enemy.lure = enemy.alert = 0
                        enemy.target = tuple(player.body.get_pos().xy)
                        player.shake = max(player.shake, .19)
        if t == 1:
            self.hold = 1.27
            if self.closing:
                self.collision.leaves.discard(self)
                self.rebound = .175
                self.sway = .82
                audio.play("shut", self.node, volume=.58 if self.latched else .24)
            self.solid(self.closing)
            self.duration = 0

    def batter(self, elapsed):
        # The latch jumps on each blow and settles before the next one.
        phase = (elapsed % .6) / .6
        self.node.set_h(self.base + 4*sin(phase*18)*(1-phase)**4)

    def breach(self, audio):
        self.solid(False)
        self.duration = 0
        self.collision.leaves.discard(self)
        self.broken = True
        self.debris.show()
        self.node.hide()
        audio.play("splinter", self.node)
        audio.play("door_break", self.node)
        self.effects.splinters(self.center)


class Hazards:
    def __init__(self, floor):
        self.patches = [tuple(p) for p in floor.spec["hazards"]]
        root = floor.visuals.attach_new_node("shattered baubles")
        glint = surface(
            "Silver edge", (0.76, 0.87, 0.95), 0.15, metallic=0.8, emission=(0.4, 0.54, 0.58)
        )
        for j, (x, y) in enumerate(self.patches):
            if j % 2:
                # Two uneven halves leave a dark, widening split between the boards.
                for side in (-1, 1):
                    plank = box_mesh(
                        root,
                        "split timber",
                        (x, y + side * 0.105, 0.008),
                        (0.86, 0.18, 0.025),
                        floor.surfaces["wood"],
                    )
                    plank.set_h(side * 2)
                    plank.set_p(side * 3)
                    for tip in (-1, 1):
                        rod(
                            root,
                            (x + tip * 0.36, y + side * 0.10, 0.025),
                            (x + tip * 0.36, y + side * 0.10, 0.034),
                            0.018,
                            glint,
                            n=6,
                        )
                continue
            color = ((0.8, 0.025, 0.045), (0.93, 0.5, 0.075), (0.025, 0.66, 0.57))[j]
            glass = surface(
                "Lacquer", color, 0.16, metallic=0.53, emission=tuple(c * 0.28 for c in color)
            )
            for i in range(27):
                a = i * 2.4
                r = 0.4 * (i / 27) ** 0.5
                shard = rod(
                    root,
                    (x + r * cos(a), y + r * sin(a), 0.017),
                    (
                        x + r * cos(a) + 0.085 * cos(3 * a),
                        y + r * sin(a) + 0.085 * sin(3 * a),
                        0.03 + i % 3 * 0.012,
                    ),
                    0.033,
                    glass if i % 4 else glint,
                    0,
                    3,
                )
                shard.set_sz(0.55)
        self.reset()

    def reset(self):
        self.cooldowns = [0.0] * len(self.patches)

    def update(self, dt, player, noise, audio):
        point = player.body.get_pos().xy
        for i, center in enumerate(self.patches):
            self.cooldowns[i] = max(0, self.cooldowns[i] - dt)
            if (
                not self.cooldowns[i]
                and player.distance
                and (player.step_radius or player.slide or player.landed)
                and dist(point, center) < 0.50
            ):
                audio.play("glass_crunch")
                noise.emit_noise(point, 11)
                self.cooldowns[i] = 1.2

"""The ledger's memory trail and its one rescue per campaign."""
from math import atan2, degrees, dist, exp, sin

from panda3d.core import TextNode, Vec3

from entities.player import smooth
from graphics.starling import Starburst, spark
from ui.menus import GOLD


class Guide:
    def __init__(self, game):
        self.g = game
        self.beacon = spark(game.render)
        self.tail = [spark(game.render) for _ in range(10)]
        self.burst = Starburst(game.render)
        self.label = game.menus.text(game.hud.live, "", 0, .707, .041, GOLD, align=TextNode.A_center)
        self.reset()

    def reset(self):
        self.dismiss()
        self.burst.root.hide()
        self.message_time = 0
        self.label.node().set_text("")

    def dismiss(self):
        self.goal = None
        self.beacon.hide()
        for mote in self.tail:
            mote.hide()

    def tell(self, message, duration=3):
        self.message_time = duration
        self.label.node().set_text(message)

    def call(self, pages=False):
        g = self.g
        if g.state != "PLAYING" or g.dive.phase or g.round.tasks.active or g.round.hitstop:
            return
        if self.goal and self.pages == pages:
            self.dismiss()
            self.tell("Memory released", 1)
            return
        self.route(pages)

    def route(self, pages):
        g = self.g
        start = g.player.body.get_pos().xy
        t = g.round.tasks
        choices = [(pos, "Lost page") for pos in g.ledger.missing()] if pages else []
        if pages and not choices:
            self.tell("No more pages here.   [B] Guide to next objective")
            return
        self.pages = pages
        if not choices:
            choices = [((a["x"], a["y"], 1), a["name"]) for a in t.anchors
                       if a["id"] not in t.done and
                       (not (t.outdoors or t.basement) or a["id"] != "T3" or len(t.done) == 2)]
        if not pages and t.unlocked and g.level == 1 and not g.round.yob.lure:
            if not g.round.ornaments.held and g.round.yob.pending_glass is None:
                choices = [(tuple(g.round.ornaments.items[0].get_pos()), "Foyer ornament")]
            elif g.round.ornaments.held:
                choices = [((13.5, 4.5, 1), "Foyer   /   [Q] Throw across the room")]
        self.goal, self.name = min(choices, key=lambda pair: dist(pair[0][:2], start),
                                   default=((*t.exit, 1), "South lift" if t.basement else "North gate" if t.outdoors else "Front door"))
        grid = g.round.yob.routes
        self.points = [Vec3(*start, .18)]
        self.points.extend(Vec3(*point, .18) for point in grid.path(start, self.goal[:2]))
        self.points.append(Vec3(*self.goal) + Vec3(0, 0, .32))
        self.index = 1
        self.age = self.next_hint = 0
        self.pos = self.points[0]
        self.beacon.set_pos(self.pos)
        self.beacon.show()
        for mote in self.tail:
            mote.set_pos(self.pos)
            mote.show()
        g.round.audio.play("paper_call", volume=.7)

    def rescue(self, boss):
        g = self.g
        if not g.ledger.protected:
            return False
        g.ledger.spent = True
        boss.shock()
        boss.attack_remaining = 0
        g.player.stamina = 1
        g.player.exhausted = False
        self.burst.start(boss.node.get_pos(g.render) + Vec3(0, 0, 1.25))
        g.round.audio.play("paper_release")
        self.tell("You remember the grab. Duck under his arm!   RUN", 3.3)
        return True

    def update(self, dt):
        self.burst.update(dt)
        if self.message_time > 0:
            self.message_time -= dt
            if self.message_time <= 0:
                self.label.node().set_text("")
        if not self.goal:
            return
        g = self.g
        player = g.player.body.get_pos().xy
        if g.dive.phase or g.round.tasks.active or dist(player, self.goal[:2]) < .85:
            self.dismiss()
            if self.message_time <= 0:
                self.label.node().set_text("")
            return
        self.age += dt
        self.next_hint -= dt
        # The memory waits around corners. Recall it to plot a fresh path after a detour.
        gap = dist(player, self.pos.xy)
        travel = dt * 4.9 * smooth((4.8-gap)/1.8)
        while self.index < len(self.points) and travel > 0:
            delta = self.points[self.index] - self.pos
            length = delta.length()
            if length > travel:
                self.pos = self.pos + delta*(travel/length)
                break
            self.pos = self.points[self.index]
            self.index += 1
            travel -= length
        t = self.age
        self.beacon.set_pos(self.pos + Vec3(0, 0, .08*sin(3*t)))
        self.beacon.set_scale(.19+.04*sin(5*t))
        prev = self.beacon.get_pos()
        for i, mote in enumerate(self.tail):
            pos = mote.get_pos()
            mote.set_pos(pos + (prev-pos)*(1-exp(-21*dt)))
            mote.set_scale((.097-.007*i)*(.84+.16*sin(9*t+i)))
            prev = pos
        if self.next_hint <= 0:
            self.next_hint = .14
            if self.message_time <= 0:
                local = self.beacon.get_pos(g.player.body)
                angle = degrees(atan2(local.x, local.y))
                heading = "Behind you" if abs(angle)>135 else (
                    "Right" if angle>32 else "Left" if angle < -32 else "Ahead")
                key = "N" if self.pages else "B"
                self.label.node().set_text(
                    f"{self.name}   /   {heading}   /   {dist(player, self.goal[:2]):.0f} m    [{key}] Recall")

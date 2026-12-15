from math import dist, sin

from panda3d.core import Vec4

from entities.gingerbread import Gingerbread
from entities.yob import Yob
from systems.audio import Audio
from systems.ornaments import Ornaments
from systems.sabotage import Sabotage
from systems.stealth import Noise
from systems.tasks import Tasks
from ui.round import RoundUI


class Round:
    def __init__(self, game, assets):
        self.game = game
        self.audio = Audio(game, assets / "audio")
        self.noise = Noise()
        self.ornaments = Ornaments(game.floor, self.noise, self.audio)
        self.sabotage = Sabotage(game, self.noise, self.audio)
        self.tasks = Tasks(game.floor, self.noise, self.audio)
        points = [(p["x"], p["y"]) for p in game.floor.spec["patrol_waypoints"]]
        models = assets / "models"
        self.points = points
        self.yob = Yob(game.floor, models, points)
        first = Gingerbread(game.floor, models, [points[i] for i in (2, 3, 4, 3)])
        second = Gingerbread(game.floor, models, [points[i] for i in (5, 6, 0, 6)], first.routes)
        self.enemies = [self.yob, first, second]
        for i, e in enumerate(self.enemies):
            e.slot = i
        self.ui = RoundUI(game)
        self.light = game.lighting.flashlight.node()
        # Panda returns a live color reference. Snapshot it before applying flicker.
        self.color = Vec4(self.light.get_color())
        self.finished = True

    def advance(self, count):
        game = self.game
        self.stage = game.lighting.stage = count
        if count == 1:
            pos = game.player.body.get_pos().xy
            spawn = max(self.points, key=lambda p: dist(p, pos))
            self.yob.node.set_pos(*spawn, 0)
            self.yob.node.look_at(*pos, 0)
            self.yob.node.show()
            self.active.append(self.yob)
            self.audio.play("yob_step", self.yob.node)
            self.yob.step = self.yob.stride
            game.hud.notice.node().set_text("Something heavy stepped onto the floorboards...")
            self.warning = 3.7
        if count == 2:
            second = self.enemies[2]
            pos = game.player.body.get_pos().xy
            second.node.set_pos(*max(second.route, key=lambda p: dist(p, pos)), 0)
            second.node.show()
            self.active.append(second)
        if count == 3:
            self.yob.walk = 2.24
            self.yob.hearing = 1.9
            self.warning = 0
            game.hud.notice.node().set_text("")

    def update(self, dt, held):
        game = self.game
        player = game.player
        self.elapsed += dt
        player.burst = max(0, player.burst - dt)
        self.step -= player.distance
        if self.step < 0:
            self.step += 0.78
            self.noise.emit_noise(player.body.get_pos(), player.step_radius)
            if player.distance:
                self.audio.play("footstep_wood")
        self.ornaments.update(dt)
        # Keep an unfinished objective reachable where the oven and doorway overlap.
        point = player.body.get_pos().xy
        working = any(
            a["id"] not in self.tasks.done and dist(point, (a["x"], a["y"])) < 0.72
            for a in self.tasks.anchors
        )
        if working:
            self.sabotage.progress = 0
            self.sabotage.target = None
            prompt = ""
        else:
            prompt = self.sabotage.interact(player, dt, held, held and not self.held)
        self.sabotage.update(dt, player, self.elapsed)
        won = self.tasks.update(dt, player, held and not prompt and not self.sabotage.target)
        if prompt:
            self.tasks.prompt = prompt
            self.tasks.progress = 0
        item = self.ornaments.nearby(player)
        if item and not self.tasks.active and not self.tasks.prompt.startswith("[E]"):
            self.tasks.prompt = "[E] TAKE ORNAMENT"
            if held and not self.held:
                self.ornaments.take(item)
        self.held = held
        while self.stage < len(self.tasks.done):
            self.advance(self.stage + 1)
        game.floor.decor.update(self.tasks.saved, self.stage, self.elapsed)
        self.ui.update(self.tasks, self.sabotage.progress)
        if won:
            self.finish(None)
            return
        zone = game.hiding.zone_at(player.body.get_pos())
        for enemy in self.active:
            if self.sabotage.trigger(enemy):
                continue
            hit = enemy.update(dt, player, zone, self.noise.events, self.audio)
            if self.sabotage.trigger(enemy):
                continue
            if hit:
                if enemy is self.yob:
                    self.hits += 1
                    self.finish(enemy)
                    return
                if player.burst <= 0:
                    self.hits += 1
                    player.hp -= 1
                    if not player.hp:
                        self.finish(enemy)
                        return
                    player.burst = 1.4
                    player.safe_time = self.pulse = 0
                    enemy.stun = 3
        self.noise.events.clear()
        pos = player.body.get_pos()
        near = min(dist(pos, e.node.get_pos()) for e in self.active)
        danger = near < 4 or any(e.state == "CHASE" for e in self.active)
        player.safe_time = 0 if danger else player.safe_time + dt
        if player.safe_time >= 25:
            player.hp = 2
        stress = player.hp < 2 or (player.is_hidden and near < 6)
        self.pulse -= dt
        if stress and self.pulse <= 0:
            self.audio.play("heartbeat")
            self.pulse = 0.93 if danger else 1.23
        self.audio.update()
        hud = game.hud
        hud.shade.set_color(
            0.34 + 0.19 * sin(6.75 * self.elapsed) + max(0, player.burst - 1) if stress else 0,
            0,
            0,
            1,
        )
        hud.dot.set_scale(1.8 if self.tasks.prompt.startswith("[E]") else 1)
        inventory = (self.stage, self.ornaments.held, self.sabotage.held)
        if inventory != self.inventory:
            self.inventory = inventory
            hud.count.node().set_text(
                f"{self.stage} / 3     |     ORNAMENTS  {self.ornaments.held} / 2     |     WIRE  {self.sabotage.held} / 2"
            )
        if self.warning > 0 and self.warning <= dt:
            hud.notice.node().set_text("")
        self.warning -= dt
        t = self.elapsed
        strength = max(0, 1 - dist(pos, self.yob.node.get_pos()) / 7) if self.stage else 0
        dip = strength * (0.14 + 0.11 * sin(33 * t) + 0.69 * max(0, sin(21 * t) + sin(47 * t) - 1))
        self.light.set_color(self.color * (1 - dip))
        game.lighting.cone.set_color_scale(1, 0.68, 0.34, 0.004 * (1 - dip))

    def finish(self, enemy):
        game = self.game
        self.audio.stop()
        if enemy:
            game.camera.look_at(game.render, enemy.node.get_pos() + (0, 0, enemy.height * 0.86))
            self.audio.play("jumpscare", game.player.body)
            self.flash = 1
        self.finished = True
        game.menus.summary(self, enemy is None)
        game.transition("GAME_OVER" if enemy else "VICTORY")
        self.fade(0)

    def grade(self):
        if not self.hits and self.elapsed <= 90:
            return "S"
        if not self.hits or self.hits == 1 and self.elapsed <= 120:
            return "A"
        return "B" if self.hits <= 2 else "C"

    def fade(self, dt):
        self.flash = max(0, self.flash - dt * 5)
        self.game.menus.veil.set_color(
            0.01 + 0.52 * self.flash, 0.01 + 0.08 * self.flash, 0.02, 0.84 - 0.36 * self.flash
        )

    def reset(self):
        self.inventory = None
        self.hits = self.thrown = 0
        self.sabotage.reset()
        game = self.game
        self.audio.stop()
        self.tasks.reset()
        self.noise.events.clear()
        self.finished = False
        self.elapsed = self.flash = 0
        self.step = 0.78
        game.player.reset()
        game.player.hand.reset()
        game.camLens.set_fov(game.player.fov)
        self.stage = game.lighting.stage = 0
        self.held = False
        self.pulse = self.warning = 0
        self.ornaments.reset()
        self.active = [self.enemies[1]]
        self.yob.walk, self.yob.hearing = Yob.walk, Yob.hearing
        self.audio.play("ambience_drone", loop=True)
        game.hud.shade.set_color(0, 0, 0, 1)
        game.hud.notice.node().set_text("")
        game.hud.alpha = 0
        game.floor.decor.update({}, 0, 0)
        game.lighting.update(0, 0)
        game.camera.set_pos_hpr(0, 0, 0, 0, 0, 0)
        if not game.lighting.flashlight_on:
            game.lighting.toggle_flashlight()
        self.light.set_color(self.color)
        for enemy in self.enemies:
            enemy.reset()
            enemy.node.show() if enemy in self.active else enemy.node.hide()
        self.ui.update(self.tasks, self.sabotage.progress)
        game.hud.update(1, False)

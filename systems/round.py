from math import dist, sin

from panda3d.core import Vec4

from entities.gingerbread import Gingerbread
from entities.yob import Yob
from systems.audio import Audio
from systems.stealth import Noise
from systems.tasks import Tasks
from ui.round import RoundUI


class Round:
    def __init__(self, game, assets):
        self.game = game
        self.audio = Audio(game, assets / "audio")
        self.noise = Noise()
        self.tasks = Tasks(game.floor, self.noise, self.audio)
        points = [(p["x"], p["y"]) for p in game.floor.spec["patrol_waypoints"]]
        models = assets / "models"
        self.yob = Yob(game.floor, models, points)
        first = Gingerbread(game.floor, models, [points[i] for i in (2, 3, 4, 3)])
        second = Gingerbread(game.floor, models, [points[i] for i in (5, 6, 0, 6)], first.routes)
        self.enemies = [self.yob, first, second]
        self.ui = RoundUI(game, self.restart)
        self.light = game.lighting.flashlight.node()
        # Panda returns a live color reference. Snapshot it before applying flicker.
        self.color = Vec4(self.light.get_color())
        self.finished = False
        self.elapsed = self.step = self.flash = 0
        game.accept("r", self.restart)

    def update(self, dt, held):
        game = self.game
        player = game.player
        self.elapsed += dt
        if player.step_radius:
            self.step -= player.distance
        if self.step < 0 and player.step_radius:
            self.step = .78
            self.noise.emit_noise(player.body.get_pos(), player.step_radius)
            self.audio.play("footsteps", player.body)
        won = self.tasks.update(dt, player, held)
        self.ui.update(self.tasks)
        if won:
            self.finish(None)
            return
        zone = game.hiding.zone_at(player.body.get_pos())
        for enemy in self.enemies:
            if enemy.update(dt, player, zone, self.noise.events, self.audio):
                self.finish(enemy)
                break
        self.noise.events.clear()
        strength = max(0, 1 - dist(player.body.get_pos(), self.yob.node.get_pos()) / 6)
        self.light.set_color(self.color * (1 - strength*.12*(1 + sin(self.elapsed*33))))

    def finish(self, enemy):
        game = self.game
        self.audio.stop()
        if enemy:
            game.camera.look_at(game.render, enemy.node.get_pos() + (0, 0, enemy.height*.86))
            self.audio.play("jumpscare", game.player.body)
            self.flash = 1
        game.set_paused(True)
        game.hud.pause.hide()
        self.finished = True
        self.ui.finish(enemy is None, self.elapsed)

    def fade(self, dt):
        if self.flash:
            self.flash = max(0, self.flash - dt*5)
            self.ui.fade(self.flash)

    def restart(self):
        if not self.finished:
            return
        game = self.game
        self.audio.stop()
        self.tasks.reset()
        self.noise.events.clear()
        self.finished = False
        self.elapsed = self.step = self.flash = 0
        game.player.reset()
        game.camera.set_hpr(0, 0, 0)
        if not game.lighting.flashlight_on:
            game.lighting.toggle_flashlight()
        self.light.set_color(self.color)
        for enemy in self.enemies:
            enemy.reset()
        self.ui.screen.hide()
        self.ui.update(self.tasks)
        game.hud.update(1, False)
        game.set_paused(False)

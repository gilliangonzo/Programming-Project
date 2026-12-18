from math import dist, exp, sin
from random import choice, uniform

from panda3d.core import Vec4

from entities.gingerbread import Gingerbread
from entities.yob import Yob
from graphics.atmosphere import Breath
from systems.audio import Audio
from systems.escape import Escape
from systems.gift import CursedGift
from systems.jumpscare import Jumpscare
from systems.ornaments import Ornaments
from systems.sabotage import Sabotage
from systems.stealth import Noise
from systems.tasks import Tasks
from ui.round import RoundUI


class Round:
    def __init__(self, game, assets, shared=None):
        self.game = game
        self.outdoors = bool(shared)
        self.audio = shared.audio if shared else Audio(game, assets / "audio")
        self.noise = Noise()
        self.ornaments = Ornaments(game.floor, self.noise, self.audio)
        self.sabotage = Sabotage(game, self.noise, self.audio)
        for door in game.floor.doors:
            door.effects = self.sabotage
        self.tasks = Tasks(game.floor, self.noise, self.audio)
        self.gift = CursedGift(game.floor, self.noise, self.audio)
        points = [(p["x"], p["y"]) for p in game.floor.spec["patrol_waypoints"]]
        models = assets / "models"
        spawn = game.floor.spec["yob_spawn"]
        origin = (spawn["x"], spawn["y"])
        self.points = [origin, *(point for point in points if point != origin)]
        self.yob = Yob(game.floor, models, self.points)
        if self.outdoors:
            from graphics.geometry import oval
            from world.winter import LAMP
            self.glint = self.yob.node.attach_new_node("frosted lenses")
            for side in (-1,1):
                oval(self.glint,(side*.068,.26,1.55),(.025,.021,.012),LAMP,8)
            self.glint.hide()
        spec = game.floor.spec
        routes = [
            [(spawn["x"], spawn["y"]), *(points[i] for i in indices)]
            for spawn, indices in zip(
                spec["gingerbread_spawns"], spec["gingerbread_patrols"], strict=True
            )
        ]
        first = Gingerbread(game.floor, models, routes[0])
        second = Gingerbread(game.floor, models, routes[1], first.routes)
        self.enemies = [self.yob, first, second]
        first.on_alarm = second.on_alarm = self.on_alarm
        for i, e in enumerate(self.enemies):
            e.slot = i
        self.ui = shared.ui if shared else RoundUI(game)
        self.light = game.lighting.flashlight.node()
        # Panda returns a live color reference. Snapshot it before applying flicker.
        self.color = Vec4(self.light.get_color())
        self.scare = Jumpscare(game)
        self.escape = Escape(game)
        self.breath = Breath()
        self.decoy = game.floor.root.attach_new_node("hallway-sound")
        self.decoy_points = tuple(dict.fromkeys(points))
        self.finished = True

    def spawn_point(self, enemy, points, pos):
        if dist(points[0], pos) >= 8 and not self.game.floor.collision.blocked(
            *points[0], 0, enemy.height, enemy.radius
        ):
            return points[0]
        clear = (
            p
            for p in points
            if not self.game.floor.collision.blocked(*p, 0, enemy.height, enemy.radius)
        )
        return max(clear, key=lambda p: dist(p, pos))

    def activate_yob(self, spawn):
        pos = self.game.player.body.get_pos().xy
        self.yob.node.set_pos(*spawn, 0)
        self.yob.node.look_at(*pos, 0)
        self.yob.node.show()
        self.active.append(self.yob)
        self.audio.play("yob_step", self.yob.node)
        self.yob.step = self.yob.stride

    def on_alarm(self, origin, last_seen):
        self.noise.emit_noise(origin, 22, kind="alarm")
        if self.yob not in self.active:
            nearby = [p for p in self.points if 8 <= dist(p, last_seen) and dist(p, origin.xy) <= 22]
            if nearby:
                spawn = self.spawn_point(self.yob, nearby, last_seen)
                self.activate_yob(spawn)
        if self.yob in self.active and dist(self.yob.node.get_pos().xy, origin.xy) <= 22:
            self.yob.investigate_alert(last_seen)

    def advance(self, count):
        game = self.game
        self.stage = count
        if self.outdoors:
            if count == 3:
                self.yob.investigate_alert(tuple(game.player.body.get_pos().xy))
            return
        game.lighting.stage = count
        if count == 1 and self.yob not in self.active:
            pos = game.player.body.get_pos().xy
            spawn = self.spawn_point(self.yob, self.points, pos)
            self.activate_yob(spawn)
            game.hud.notice.node().set_text("Something heavy stepped onto the floorboards...")
            self.warning = 3.7
        if count == 2:
            second = self.enemies[2]
            pos = game.player.body.get_pos().xy
            second.node.set_pos(*self.spawn_point(second, second.route, pos), 0)
            second.node.show()
            self.active.append(second)
        if count == 3:
            self.yob.walk = 2.24
            self.yob.hearing = 1.9
            self.warning = 0
            game.hud.notice.node().set_text("")

    def nearby_door(self, player):
        point = player.body.get_pos().xy
        return next(
            (
                d
                for d in self.game.floor.doors
                if not d.broken
                and not d.duration
                and dist(point, d.center) <= 1.25
                and abs(point[1 - d.axis] - d.center[1 - d.axis]) <= 0.72
            ),
            None,
        )

    def interact_nearby(self, player, held, door):
        rig = self.sabotage.target
        if self.tasks.prompt.startswith("[E]") and not rig:
            self.tap = None
            return
        item = self.ornaments.nearby(player)
        point = player.body.get_pos().xy
        # A nearby pickup wins unless the threshold is closer during a sprint
        # or the player is aiming to rig a nearer doorway.
        threshold = door if player.sprinting else rig
        if item and threshold and dist(point, threshold.center) < dist(point, item.get_pos().xy):
            item = None
        target = item or door
        if not target:
            self.tap = None
            return
        action = "TAKE ORNAMENT" if item else door.action(player)
        self.tasks.prompt = "[E] " + action
        if rig:
            self.tasks.prompt += "   /   HOLD E TO RIG"
        pressed = held and not self.held
        if pressed and rig and action != "SLAM":
            self.tap = target
            return
        released = not held and self.tap is target
        if not held or self.sabotage.progress > 0.28 or self.tap is not target:
            self.tap = None
        if pressed or released:
            if item:
                self.ornaments.take(item)
                return
            door.start(action)
            slam = action == "SLAM"
            if slam:
                self.impact(.92)
            self.audio.play("door_slam" if slam else "door_creak", door.node)
            self.noise.emit_noise(door.center, 11 if slam else 3)

    def impact(self, force):
        self.hitstop = .04
        self.punch = max(self.punch, force)
        self.game.camera.set_p(-1.5 * self.punch)
        if self.yob.visual:
            self.yob.visual.freeze(True)

    def update_punch(self, dt):
        self.punch *= exp(-19 * dt)
        camera = self.game.camera
        if self.punch < .006:
            self.punch = 0
            camera.clear_transform()
            return
        t = self.elapsed
        camera.set_pos(.012 * self.punch * sin(91 * t), 0, -.019 * self.punch)
        camera.set_hpr(.65 * self.punch * sin(76 * t), -1.5 * self.punch,
                       2.5 * self.punch * sin(52 * t))

    def freeze(self, frozen):
        if frozen:
            self.audio.pause_loops()
        else:
            self.audio.resume_loops()
        if self.yob.visual:
            self.yob.visual.freeze(frozen or self.hitstop > 0)

    def update(self, dt, held, task_keys=()):
        game = self.game
        player = game.player
        self.elapsed += dt
        if self.outdoors:
            game.yard.weather(dt, self)
        for timer in ("cooldown", "ghost", "wind", "flash", "toast_time"):
            setattr(player, timer, max(0, getattr(player, timer) - dt))
        if player.flashlight_on and not player.flash:
            player.charge = max(0, player.charge - player.character.modify_flashlight_drain(dt / 180))
            if not player.charge:
                game.toggle_flashlight()
        elif not player.flashlight_on:
            player.charge = min(1, player.charge + dt / 30)
        player.burst = max(0, player.burst - dt)
        if not player.ghost:
            self.noise.traversal(dt, player, game.floor.hazards, self.audio)
        self.step_delay = max(0, self.step_delay - dt)
        if player.step_radius and not player.ghost:
            self.step -= player.distance
        if self.step < 0:
            self.step += 0.78
            self.noise.emit_noise(player.body.get_pos(), player.character.modify_noise_radius(player.step_radius * (.49 if player.snow else 1)))
            if player.distance and not self.step_delay:
                surface = "stone_step" if self.outdoors else "footstep_wood"
                self.audio.play("snow_step" if player.snow else surface, volume=.6 if player.snow else 1)
                self.step_delay = 0.154
        self.ornaments.update(dt, self.active)
        # Let the closer door win when the player is outside an active station.
        point = player.body.get_pos().xy
        door = self.nearby_door(player)
        reach = dist(point, door.center) if door and not self.tasks.active else 1.25
        was_working = self.tasks.active is not None
        working = was_working or any(
            a["id"] not in self.tasks.done and dist(point, (a["x"], a["y"])) <= min(0.72, reach)
            for a in self.tasks.anchors
        )
        if working:
            self.sabotage.progress = 0
            self.sabotage.target = None
            prompt = ""
        else:
            prompt = self.sabotage.interact(player, dt, held, held and not self.held)
        self.sabotage.update(dt, player, self.elapsed)
        won = self.tasks.update(
            dt, player, held and not prompt and not self.sabotage.target, reach, keys=task_keys
        )
        if prompt:
            self.tasks.prompt = prompt
        if was_working or self.tasks.active:
            self.tap = None
        elif (
            not self.tasks.prompt.startswith("[E]") and not self.sabotage.target
            and not self.gift_recovered and self.gift.nearby(player)
        ):
            self.tasks.prompt = "[E] TAKE CURSED GIFT"
            if held and not self.held:
                self.gift.take(player)
        else:
            self.interact_nearby(player, held, door)
        if not self.gift_recovered:
            self.gift.update(dt, player)
        for door in game.floor.doors:
            door.update(dt, player, self.active)
        self.held = held
        while self.stage < len(self.tasks.done):
            self.advance(self.stage + 1)
        if not self.outdoors:
            game.floor.decor.update(self.tasks.saved, self.stage, self.elapsed, self.tasks.switches)
        self.ui.update(self.tasks, self.sabotage.progress, self.gift.carried)
        game.hud.objectives.update()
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
                    player.safe_time = 0
                    enemy.stun = 3
        self.noise.events.clear()
        pos = player.body.get_pos()
        near = min(dist(pos, e.node.get_pos()) for e in self.active)
        danger = near < 4 or any(e.state == "CHASE" for e in self.active)
        player.safe_time = 0 if danger else player.safe_time + dt
        if player.safe_time >= 25:
            player.hp = 2
        stress = player.hp < 2 or (player.is_hidden and near < 6)
        if stress != self.heartbeat:
            self.heartbeat = stress
            if stress:
                self.audio.play("heartbeat", loop=True)
            else:
                self.audio.stop("heartbeat")
        self.breath.update(dt, player, game.floor.root, game.camera)
        if self.elapsed >= self.next_decoy:
            distant = [p for p in self.decoy_points if 6 < dist(p, pos.xy) < 14]
            if distant and not danger:
                self.decoy.set_pos(*choice(distant), 1.7)
                self.audio.play(choice(("house_creak", "distant_sleigh")), self.decoy, volume=.42)
            self.next_decoy = self.elapsed + uniform(13, 26)
        self.audio.update()
        hud = game.hud
        chase = self.yob.state == "CHASE" and self.yob in self.active
        edge = 0.34 + 0.19 * sin(6.75 * self.elapsed) + max(0, player.burst - 1) if stress else 0
        if chase:
            beat = max(0, sin(14.3 * self.elapsed))
            edge = max(edge, 0.12 + 0.3 * beat**4)
        cool = .17 if player.ghost else 0
        hud.shade.set_color(edge, cool, cool * .84, 1)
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
        strength = max(0, 1 - dist(pos, self.yob.node.get_pos()) / 7) if self.yob in self.active else 0
        dip = strength * (0.14 + 0.11 * sin(33 * t) + 0.69 * max(0, sin(21 * t) + sin(47 * t) - 1))
        low_charge = max(0, 1 - player.charge / .2)
        sputter = max(0, sin(29 * t + 1.8 * sin(3.6 * t)) + sin(47 * t) - 1.28)
        battery_gain = 1 - low_charge * (.19 + .20 * sputter)
        light_gain = max(.31, (1 - dip) * battery_gain)
        if player.flash:
            light_gain = 2.6 + 1.2 * sin(40 * t)
        self.light.set_color(self.color * light_gain)
        game.lighting.cone.set_color_scale(1, 0.68, 0.34, 0.004 * light_gain)
        if not self.outdoors and self.elapsed >= self.next_portrait:
            game.floor.decor.track_portraits(game.lighting.flashlight, game.lighting.flashlight_on, 1/14)
            self.next_portrait = self.elapsed + 1/14

    def finish(self, enemy):
        self.finished = True
        self.breath.reset()
        if enemy is not None:
            self.killer = enemy.kind
            self.scare.start(enemy)
        else:
            self.gift_recovered |= self.gift.recovered(self.game.player) or self.gift.carried
            if self.outdoors:
                self.game.ending.start()
            else:
                self.escape.start()

    def result(self, won):
        game = self.game
        self.audio.stop()
        game.menus.summary(self, won)
        game.transition("VICTORY" if won else "GAME_OVER")
        if not won:
            game.menus.veil.set_color(0, 0, 0, 1)

    def grade(self):
        if self.gift_recovered:
            return "S+"
        tiers = ("C", "B", "A", "S")
        if not self.hits and self.elapsed <= 90:
            tier = 3
        elif not self.hits or self.hits == 1 and self.elapsed <= 120:
            tier = 2
        else:
            tier = 1 if self.hits <= 2 else 0
        return tiers[tier + self.gift_recovered]

    def reset(self):
        self.scare.stop()
        self.escape.stop()
        self.next_portrait = 0
        self.noise.mask = 1
        self.breath.reset()
        self.hitstop = self.punch = 0
        self.next_decoy = uniform(12, 22)
        self.inventory = None
        self.hits = self.thrown = 0
        self.sabotage.reset()
        game = self.game
        self.audio.stop()
        self.tasks.reset()
        self.gift.reset()
        self.gift_recovered = False
        self.noise.events.clear()
        self.finished = False
        self.elapsed = 0
        self.step = 0.78
        game.player.reset()
        game.player.hand.reset()
        game.camLens.set_fov(game.player.fov)
        self.stage = game.lighting.stage = 0
        self.held = False
        self.tap = None
        game.floor.hazards.reset()
        for door in game.floor.doors:
            door.reset()
        self.heartbeat = False
        self.step_delay = self.warning = 0
        self.ornaments.reset()
        character = game.player.character
        self.ornaments.held = character.bonus_ornaments
        self.sabotage.held = character.bonus_wire_kits
        self.tasks.configure_windows(character)
        self.active = [self.enemies[1]]
        self.yob.walk, self.yob.hearing = Yob.walk, Yob.hearing
        game.hud.shade.set_color(0, 0, 0, 1)
        game.hud.notice.node().set_text("")
        game.hud.alpha = 0
        if self.outdoors:
            self.glint.hide()
            game.floor.reset_weather()
            game.floor.facade.show()
            game.hud.notice.node().set_text("LEVEL 2   /   THE FROZEN GROUNDS")
            self.warning = 3.5
            self.active = [self.yob, self.enemies[1]]
            game.player.body.set_pos_hpr(4, 2, 0, 90, 0, 0)
            self.gift_recovered = game.checkpoint
            if self.gift_recovered:
                self.gift.root.hide()
                self.gift.timer = float("inf")
        else:
            game.floor.decor.update({}, 0, 0)
            game.floor.decor.reset_portraits()
        game.lighting.reset_atmosphere()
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
        game.hud.objectives.reset()

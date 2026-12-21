from math import dist, exp, sin
from random import choice, uniform

from panda3d.core import Vec4

from entities.gingerbread import Gingerbread
from entities.yob import Yob
from entities.dark_santa import DarkSanta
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
        from systems.snack import Snack
        self.snack = Snack(self)
        self.outdoors = getattr(game.floor, "outdoors", False)
        self.basement = getattr(game.floor, "basement", False)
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
        if "yob_first_patrol" in game.floor.spec:
            self.points.insert(1, tuple(game.floor.spec["yob_first_patrol"]))
        self.yob = (DarkSanta if self.basement else Yob)(game.floor, models, self.points)
        if self.outdoors:
            from graphics.geometry import oval
            from world.winter import LAMP
            self.glint = self.yob.node.attach_new_node("frosted lenses")
            for side in (-1,1):
                oval(self.glint,(side*.068,.26,1.55),(.025,.021,.012),LAMP,8)
            self.glint.hide()
        spec = game.floor.spec
        self.enemies = [self.yob]
        if not self.basement:
            routes = [
                [(spawn["x"], spawn["y"]), *(points[i] for i in indices)]
                for spawn, indices in zip(
                    spec["gingerbread_spawns"], spec["gingerbread_patrols"], strict=True
                )
            ]
            first = Gingerbread(game.floor, models, routes[0])
            second = Gingerbread(game.floor, models, routes[1], first.routes)
            self.enemies.extend((first, second))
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
        self.gift_recovered = False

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

    def on_alarm(self, origin, last_seen):
        self.noise.emit_noise(origin, 22, kind="alarm")
        if dist(self.yob.node.get_pos().xy, origin.xy) <= 22:
            self.yob.investigate_alert(last_seen)

    def advance(self, count):
        game = self.game
        self.stage = count
        if self.basement:
            self.yob.enrage(count, tuple(game.player.body.get_pos().xy))
            self.audio.play("yob_growl", self.yob.node)
            lines = ("Power the east relay." if "T1" in self.tasks.done else "Prime the west boiler.",
                     "North lock online. Repeat the lights in order.",
                     "The cage is open! Get back to the south lift!")
            game.ledger.guide.tell(lines[count-1], 4)
            return
        # Let each success tell the next part of the disappearance, in either puzzle order.
        if self.outdoors:
            next_step = "Find the west shed crank." if "T2" in self.tasks.done else "Power the east generator."
            lines = (f"A scarf is caught in the fence.   {next_step}",
                     "Four voices on the intercom.   Turn the north winch.",
                     'Intercom: "We made it. Come to the north gate."')
        else:
            lines = ("The floorboards groan. Santa heard that.",
                     "The hall clock ticks for the first time since 1984.",
                     'He guards the front door. Remember the glass. Throw it with Q!')
        game.ledger.guide.tell(lines[count-1], 4)
        game.ledger.guide.burst.start(game.player.view.get_pos(game.render)
                                     + game.player.view.get_quat(game.render).get_forward()*.85)
        if self.outdoors:
            if count == 3:
                self.yob.investigate_alert(tuple(game.player.body.get_pos().xy))
            return
        game.lighting.stage = count
        if count == 1 and self.yob.state != "CHASE":
            self.yob.investigate_alert(tuple(game.player.body.get_pos().xy))
        if count == 2:
            second = self.enemies[2]
            pos = game.player.body.get_pos().xy
            second.node.set_pos(*self.spawn_point(second, second.route, pos), 0)
            second.node.show()
            self.active.append(second)
        if count == 3:
            self.yob.guard_exit(self.tasks.exit)
            # Guarantee a first attempt even if the player spent every ornament.
            self.ornaments.held = max(1,self.ornaments.held)
            self.audio.play("door_slam", game.floor.exit_panel)
            self.audio.play("yob_jingle")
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
        # A closer slam or snare takes priority over collecting glass.
        threshold = door if door and not door.closed else rig
        if item and threshold and dist(point, threshold.center) < dist(point, item.get_pos().xy):
            item = None
        target = item or door
        if not target:
            self.tap = None
            return
        action = "TAKE ORNAMENT" if item else door.action()
        self.tasks.prompt = "Walk into door to push" if action == "PUSH" else "[E] " + action
        if rig:
            self.tasks.prompt += "   /   HOLD E TO RIG"
        pressed = held and not self.held
        if action == "PUSH":
            self.tap = None
            return
        if pressed and rig and not player.sprinting:
            self.tap = target
            return
        released = not held and self.tap is target
        if not held or self.sabotage.progress > 0.28 or self.tap is not target:
            self.tap = None
        if pressed or released:
            if item:
                self.ornaments.take(item)
                self.game.ledger.guide.tell("[Q] Hit Santa to stun him, or smash glass elsewhere to distract him.", 3.3)
                return
            door.start(action)
            self.slams += 1
            player.hand.brace = .38
            self.impact(.92)
            self.audio.play("door_slam", door.node)
            self.noise.emit_noise(door.center, 11)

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
        game.ledger.guide.update(dt)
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
        if self.ornaments.update(dt, self.active):
            self.stuns += 1
            self.impact(.66)
            message = "Santa stunned! He will move when he gets up." if self.yob.guard else "Santa stunned! Move!"
            game.ledger.guide.tell(message, 1.8)
        # Let the closer door win when the player is outside an active station.
        point = player.body.get_pos().xy
        door = self.nearby_door(player)
        if door and door.closed:
            gap = door.center[door.axis]-point[door.axis]
            if abs(gap)<.84 and player.push[door.axis]*gap>.025:
                player.hand.brace = max(.335,player.hand.brace)
        if door and door.pushing(player):
            door.push(point, self.audio, player.sprinting)
            player.hand.brace = .31
            player.shake = max(player.shake, .064 if player.sprinting else .024)
            self.noise.emit_noise(door.center, 7 if player.sprinting else 3)
            door = None
        player.push = (0, 0)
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
        if self.tasks.unlocked and game.level == 1:
            won = won and self.yob.door_clear
            if self.yob.door_clear:
                self.tasks.prompt = f"RUN   /   Front door clear for {self.yob.lure:.1f}s"
            elif self.yob.lure:
                self.tasks.prompt = "He's moving. Get ready to run."
            elif self.yob.pending_glass is not None:
                self.tasks.prompt = "Santa is stunned. Wait for him to move."
            elif not self.ornaments.held and not self.ornaments.flights:
                self.ornaments.items[0].show()
                self.tasks.prompt = "Get an ornament in the foyer   /   [B] Guide"
            elif self.ornaments.flights:
                self.tasks.prompt = "Wait for the glass to break"
            elif self.ornaments.held and dist(point,self.tasks.exit)>9:
                self.tasks.prompt = "Return to the foyer   /   [B] Guide"
            elif self.ornaments.held:
                self.tasks.prompt = "[Q] Smash an ornament across the foyer to lure Santa"
        if prompt:
            self.tasks.prompt = prompt
        if was_working or self.tasks.active:
            self.tap = None
        elif (
            not self.tasks.prompt.startswith("[E]") and not self.sabotage.target
            and not self.basement and not self.gift_recovered and self.gift.nearby(player)
        ):
            self.tasks.prompt = "[E] TAKE CURSED GIFT"
            if held and not self.held:
                self.gift.take(player)
        else:
            self.interact_nearby(player, held, door)
        if not self.basement and not self.gift_recovered:
            self.gift.update(dt, player)
        for door in game.floor.doors:
            door.update(dt, player, self.active)
        self.held = held
        while self.stage < len(self.tasks.done):
            self.advance(self.stage + 1)
        if self.basement:
            game.floor.update(self.elapsed, self.tasks)
        elif not self.outdoors:
            game.floor.decor.update(self.tasks.saved, self.stage, self.elapsed, self.tasks.switches,
                                    self.tasks.needle if self.tasks.active == "T1" else 0)
        self.snack.update(dt)
        self.ui.update(self.tasks, self.sabotage.progress, self.gift.carried)
        game.hud.objectives.update()
        if won:
            self.finish(None)
            return
        zone = game.hiding.zone_at(player.body.get_pos())
        enemy_dt = dt
        if self.tasks.active == "T2":
            board = self.tasks.circuit
            focus = min(dt, board.focus)
            board.focus -= focus
            enemy_dt -= .8 * focus
        for enemy in self.active:
            if self.sabotage.trigger(enemy):
                continue
            hit = enemy.update(enemy_dt, player, zone, self.noise.events, self.audio)
            if self.sabotage.trigger(enemy):
                continue
            if hit:
                if enemy is self.yob:
                    if game.ledger.guide.rescue(enemy):
                        continue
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
        alert = 0
        if self.yob in self.active and not self.yob.stun:
            gap = dist(pos,self.yob.node.get_pos())
            alert = max(0,min(1,(7-gap)/5.5))
            if self.yob.state == "CHASE":
                alert = max(.64,alert)
        if stress:
            alert = max(.4,alert)
        # Use one envelope for the audio and red vignette, including the release.
        pressure = self.audio.danger(alert,dt)
        self.breath.update(dt, player, game.floor.root, game.camera)
        if self.elapsed >= self.next_decoy:
            distant = [p for p in self.decoy_points if 6 < dist(p, pos.xy) < 14]
            doors = [d for d in game.floor.doors if d.closed and 2.8<dist(d.center,pos.xy)<9]
            if doors and not danger and uniform(0,1)<.55:
                door = choice(doors)
                self.audio.play(choice(("knock","rattle")),door.node,volume=.65)
                door.sway = .97
            elif distant and not danger:
                self.decoy.set_pos(*choice(distant), 1.7)
                self.audio.play(choice(("house_creak", "distant_sleigh")), self.decoy, volume=.42)
            self.next_decoy = self.elapsed + uniform(13, 26)
        hud = game.hud
        phase = self.audio.pulse
        beat = max(0,1-abs(phase-.72)*9,.85-min(phase,1-phase)*8)
        edge = pressure*(.24+.25*beat) + max(0,player.burst-1)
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
        low_charge = max(0, 1 - player.charge / .25)
        sputter = max(0, sin(29 * t + 1.8 * sin(3.6 * t)) + sin(47 * t) - 1.28)
        battery_gain = 1 - low_charge * (.19 + .20 * sputter)
        light_gain = max(.31, (1 - dip) * battery_gain)
        player.hand.stress = strength
        if game.settings["reduce_flash"]:
            light_gain = 1-.16*strength
        game.lighting.drive(light_gain, low_charge, player.flash)
        if game.level == 1 and self.elapsed >= self.next_portrait:
            game.floor.decor.track_portraits(game.lighting.flashlight, game.lighting.flashlight_on, 1/14)
            self.next_portrait = self.elapsed + 1/14

    def finish(self, enemy):
        self.snack.clear()
        self.finished = True
        self.audio.danger(0,10)
        self.game.ledger.guide.reset()
        self.breath.reset()
        if enemy is not None:
            self.killer = enemy.kind
            self.scare.start(enemy)
        else:
            if not self.basement:
                self.gift_recovered |= self.gift.recovered(self.game.player) or self.gift.carried
            if self.basement:
                self.game.ending.start(escape=True)
            elif self.outdoors:
                self.game.ending.start()
            else:
                self.escape.start()

    def result(self, won):
        game = self.game
        self.audio.stop()
        if not won or game.menus.current != "RESULT":
            game.menus.summary(self, won)
        game.transition("VICTORY" if won else "GAME_OVER")
        if not won:
            game.menus.veil.set_color(0, 0, 0, 1)

    def level_stats(self):
        return dict(elapsed=self.elapsed, hits=self.hits, thrown=self.thrown,
                    traps=self.sabotage.count, slams=self.slams, stuns=self.stuns,
                    tasks=len(self.tasks.done), available=len(self.tasks.anchors), levels=1)

    def run_stats(self):
        totals = self.level_stats()
        for stage in getattr(self.game, "completed_stats", {}).values():
            for key, value in stage.items():
                totals[key] += value
        return totals

    def grade(self):
        if self.gift_recovered:
            return "S+"
        stats = self.run_stats()
        hits = stats["hits"]
        pace = stats["elapsed"] / stats["levels"]
        if not hits and pace <= 90:
            return "S"
        if not hits or (hits == 1 and pace <= 120):
            return "A"
        return "B" if hits <= 2 else "C" if hits <= 4 else "D"

    def reset(self):
        self.snack.clear()
        self.scare.stop()
        self.escape.stop()
        self.next_portrait = 0
        self.noise.mask = 1
        self.breath.reset()
        self.hitstop = self.punch = 0
        self.next_decoy = uniform(12, 22)
        self.inventory = None
        self.slams = self.stuns = self.hits = self.thrown = 0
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
            door.reset(closed=True)
        self.step_delay = self.warning = 0
        self.ornaments.reset()
        character = game.player.character
        self.ornaments.held = character.bonus_ornaments
        self.sabotage.held = character.bonus_wire_kits
        self.tasks.configure_windows(character)
        self.active = [self.yob] if self.basement else [self.enemies[1], self.yob]
        self.yob.walk, self.yob.hearing = type(self.yob).walk, type(self.yob).hearing
        game.hud.shade.set_color(0, 0, 0, 1)
        game.hud.notice.node().set_text("")
        game.hud.alpha = 0
        if self.basement:
            self.gift.root.hide()
            self.gift_recovered = game.checkpoint
            game.player.body.set_pos_hpr(0, 5, 0, 0, 0, 0)
            game.hud.notice.node().set_text("THE COAL LIFT   /   Restore both feeds. Use B to find them.")
            self.warning = 5
            game.floor.update(0, self.tasks)
        elif self.outdoors:
            self.glint.hide()
            game.floor.reset_weather()
            game.floor.facade.show()
            game.hud.notice.node().set_text("THE FROZEN GROUNDS   /   E to dive into snow before Santa sees you")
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
        game.lighting.drive(1, 0, 0)
        for enemy in self.enemies:
            enemy.reset()
            enemy.node.show() if enemy in self.active else enemy.node.hide()
        self.ui.update(self.tasks, self.sabotage.progress)
        game.hud.update(1, False)
        game.hud.objectives.reset()

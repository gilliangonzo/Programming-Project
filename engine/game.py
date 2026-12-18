from functools import partial
from pathlib import Path

from direct.showbase.ShowBase import ShowBase
from panda3d.core import (
    ClockObject,
    GraphicsWindow,
    KeyboardButton,
    ModifierButtons,
    MouseButton,
    WindowProperties,
    load_prc_file_data,
)

from engine.settings import PRESETS, load, save
from entities.hand import Hand
from entities.player import Player
from graphics.lighting import Lighting
from graphics.christmas import ChristmasRoom
from systems.arrival import Arrival
from systems.round import Round
from world.winter import Yard, HouseDetails, ground
from ui.hud import Hud
from ui.menus import Menus
from ui.selection import Selection
from entities.characters import create_character
from ui.objectives import Objectives
from world.level import Floor


class Game(ShowBase):
    def __init__(self, project_root: Path, *, window_type=None, settings_path=None):
        load_prc_file_data(
            "gingerbread-house",
            """
            window-title Gingerbread House
            win-size 1152 648
            sync-video true
        """,
        )
        super().__init__(windowType=window_type)
        self.disable_mouse()
        self.settings_path = settings_path or project_root / "user_settings.json"
        self.settings = load(self.settings_path)
        self.preset = PRESETS[self.settings["quality"]]
        self.state = "MENU"
        self.menu_time = 0
        self.in_settings = False
        self.camLens.set_near_far(0.045, 50)
        self.camLens.set_fov(78)
        self.floor = Floor(
            self.render,
            project_root / "world" / "floor1_grid.json",
            project_root / "assets" / "models",
        )
        self.player = Player(self.render, self.camera, self.floor.spec, self.floor.collision)
        self.player.hand = Hand(self.player, self.floor)
        create_character(self.settings["selected_character"]).apply_to_player(self.player)
        self.lighting = Lighting(self, self.player, self.floor.spec["props"])
        self.hiding = self.floor.hiding
        self.hud = Hud(self)
        self.task_keys = []
        self.clock = ClockObject.get_global_clock()
        self.interactive = isinstance(self.win, GraphicsWindow)
        self.was_focused = self.interactive and self.win.get_properties().get_foreground()
        self.reset_pointer = True
        self.movement_keys = tuple(KeyboardButton.ascii_key(key) for key in "adws")
        self.round = Round(self, project_root / "assets")
        self.menus = Menus(self)
        self.selection = Selection(self)
        self.hud.objectives = Objectives(self)
        self.winter = ChristmasRoom(self)
        self.yard = Yard(self, project_root / "assets/models/env")
        self.details = HouseDetails(self)
        self.arrival = Arrival(self)
        self.accept("v", self.use_ability)
        self.windowed_size = (self.win.get_x_size(), self.win.get_y_size())
        self.accept("tab", self.toggle_objectives)
        for key in self.settings:
            self.apply(key)
        self.main_menu()
        self.accept("r", self.replay)
        self.accept("escape", self.cancel_task_or_pause)
        self.accept("q", self.toss)
        for prefix in ("", "shift-", "control-", "shift-control-", "control-shift-"):
            self.accept(prefix + "g", self.drop_gift)
            self.accept(prefix + "space", partial(self.task_key, "space"))
        for key in (1, 2, 3):
            self.accept(str(key), partial(self.task_key, key))
        self.accept("mouse3", self.toss)
        if self.interactive:
            self.buttonThrowers[0].node().set_modifier_buttons(ModifierButtons())
            self.accept("f", self.toggle_flashlight)
        self.task_mgr.add(self.update, "house-frame")

    def apply(self, key):
        value = self.settings[key]
        if key == "sensitivity":
            self.player.LOOK_SENSITIVITY = Player.LOOK_SENSITIVITY * value
        if key == "fov":
            self.player.fov = value
            if self.state != "MENU":
                self.camLens.set_fov(value)
        if key == "brightness":
            self.lighting.pipeline.exposure = 0.72 * value
        if key == "sfx":
            self.round.audio.set_sfx_volume(value)
        if key == "fullscreen" and self.interactive:
            if self.win.get_properties().get_fullscreen() != value:
                props = WindowProperties()
                props.set_fullscreen(value)
                if value:
                    self.windowed_size = (self.win.get_x_size(), self.win.get_y_size())
                    props.set_size(self.pipe.get_display_width(), self.pipe.get_display_height())
                else:
                    props.set_size(*self.windowed_size)
                self.win.request_properties(props)
        if key == "volume":
            for manager in self.sfxManagerList:
                manager.set_volume(value)
        if key == "quality":
            self.preset = PRESETS[value]
            self.lighting.quality(self.preset, self.camLens)
            self.round.sabotage.limit = self.preset[3]
        if key == "fps":
            self.set_frame_rate_meter(value)

    def change(self, key, value):
        if self.settings[key] != value:
            self.settings[key] = value
            self.apply(key)
            save(self.settings_path, self.settings)

    def transition(self, state):
        self.state = state
        self.in_settings = False
        self.menus.show("RESULT" if state in ("VICTORY", "GAME_OVER") else state)
        self.hud.live.show() if state == "PLAYING" else self.hud.live.hide()
        self.menus.gate_hint.show() if state == "YARD" else self.menus.gate_hint.hide()
        if state in ("MENU", "INTRO", "JUMPSCARE", "ESCAPING", "GAME_OVER", "VICTORY"):
            self.player.hand.node.hide()
        else:
            self.player.hand.node.show()
        if self.interactive:
            props = WindowProperties()
            props.set_cursor_hidden(state in ("PLAYING", "INTRO", "JUMPSCARE", "ESCAPING", "YARD"))
            self.win.request_properties(props)
        self.reset_pointer = True

    def choose_character(self):
        self.selection.open()

    def clear_exterior(self):
        self.arrival.stop()
        self.yard.root.detach_node()
        self.yard.flashlight(False)
        self.player.collision = self.floor.collision
        self.details.hang(self.floor)

    def main_menu(self):
        self.clear_exterior()
        self.selection.close()
        self.round.reset()
        self.transition("MENU")
        self.menu_time = 0
        self.round.audio.play("ambience_drone", loop=True)
        self.lighting.toggle_flashlight()
        self.winter.show()
        for enemy in self.round.active:
            enemy.node.hide()

    def play(self, arrival=False):
        self.clear_exterior()
        self.selection.close()
        self.winter.hide()
        self.task_keys.clear()
        self.round.reset()
        self.round.audio.play("ambience_drone", loop=True)
        self.details.hang(self.floor, self.player.character.name)
        if arrival:
            self.transition("INTRO")
            self.arrival.start()
        else:
            self.transition("PLAYING")

    def use_ability(self):
        p = self.player
        if self.state != "PLAYING" or self.round.hitstop:
            return
        if p.cooldown:
            p.toast = "RECHARGING"
        else:
            success, p.toast = p.character.activate_ability(p, self)
            if success:
                p.cooldown = p.character.ability_cooldown
        p.toast_time = 1.35
        self.hud.update(p.stamina, p.is_hidden)

    def enter_yard(self):
        self.yard_time = self.round.elapsed + self.round.escape.DURATION
        self.round.light.set_color(self.round.color)
        self.lighting.cone.set_color_scale(1, .68, .34, .004)
        self.round.audio.stop("exit_alarm")
        self.round.audio.play("ambience_drone", loop=True, volume=.38)
        self.floor.exit_panel.show()
        p = self.player
        p.collision = self.yard.collision
        p.body.set_pos_hpr(4.9, 2, ground(4.9, 2), 90, 0, 0)
        p.pitch = -3
        p.eye = p.standing_eye
        p.view.set_pos_hpr(0, 0, p.eye, 0, -3, 0)
        p.slide = p.vault = p.turn = p.glance = p.shake = 0
        p.wind = p.ghost = p.flash = p.burst = 0
        p.carrying_gift = False
        p.hand.reset()
        self.yard.flashlight(p.flashlight_on)
        self.hud.shade.set_color(0, 0, 0, 1)
        self.transition("YARD")

    def update_yard(self, dt):
        self.yard_time += dt
        self.yard.update(self.yard_time)
        p = self.player
        if self.interactive:
            self.mouse_look()
            down = self.mouseWatcherNode.is_button_down
            left, right, forward, back = (down(key) for key in self.movement_keys)
            p.move(dt, int(right)-int(left), int(forward)-int(back),
                   sprint=down(KeyboardButton.shift()), crouch=down(KeyboardButton.control()))
        x, y = p.body.get_pos().xy
        p.body.set_z(ground(x, y))
        self.lighting.update(dt, p.motion)
        p.hand.update(dt, p, 0, p.sprinting, self.camLens)
        self.round.breath.update(dt, p, self.floor.root, self.camera)
        if x < -10.65 and abs(y - 2) < 1.85:
            self.round.breath.reset()
            self.round.result(True)

    def replay(self):
        if self.state in ("PLAYING", "PAUSED", "YARD", "INTRO", "ESCAPING", "JUMPSCARE", "VICTORY", "GAME_OVER"):
            self.play()

    def toggle_objectives(self):
        if self.state == "PLAYING":
            self.hud.objectives.toggle()

    def help_page(self):
        self.in_settings = True
        self.menus.show("HELP")

    def apply_settings(self):
        save(self.settings_path, self.settings)
        self.close_settings()

    def settings_page(self):
        self.in_settings = True
        self.menus.show("SETTINGS")

    def close_settings(self):
        self.in_settings = False
        self.menus.show(self.state)

    def cancel_task_or_pause(self):
        if self.state == "INTRO":
            self.advance_intro(self.arrival.duration)
        elif self.state == "PLAYING" and self.round.tasks.active:
            self.round.tasks.cancel()
            self.task_keys.clear()
        else:
            self.toggle_pause()

    def toggle_pause(self):
        if self.selection.stage:
            self.selection.back()
        elif self.in_settings:
            self.close_settings()
        elif self.state == "PAUSED":
            self.resume()
        elif self.state in ("INTRO", "PLAYING", "YARD"):
            self.round.tasks.cancel()
            self.task_keys.clear()
            self.previous = self.state
            self.round.freeze(True)
            self.transition("PAUSED")

    def resume(self):
        if self.state == "PAUSED":
            self.round.freeze(False)
            if self.previous == "YARD" and self.round.yob.visual:
                self.round.yob.visual.freeze(True)
            self.transition(self.previous)

    def toss(self):
        if self.state == "PLAYING":
            before = self.round.ornaments.held
            self.round.ornaments.toss(self.player)
            self.round.thrown += before - self.round.ornaments.held

    def drop_gift(self):
        if self.state == "PLAYING":
            self.round.gift.drop(self.player)

    def task_key(self, key):
        if self.state == "INTRO" and key == "space":
            self.advance_intro(self.arrival.duration)
            return
        if self.state == "PLAYING" and self.round.tasks.active:
            self.task_keys.append(key)

    def toggle_flashlight(self):
        if self.state in ("PLAYING", "YARD") and not self.player.flash:
            self.lighting.toggle_flashlight()
            if self.state == "YARD":
                self.yard.flashlight(self.player.flashlight_on)
            self.round.audio.play("flashlight_click")

    def windowEvent(self, win):
        super().windowEvent(win)
        if win != self.win or not getattr(self, "interactive", False):
            return
        focused = win.get_properties().get_foreground()
        if self.was_focused and not focused and self.state in ("PLAYING", "INTRO", "YARD"):
            self.toggle_pause()
        self.was_focused = focused

    def mouse_look(self):
        if not self.was_focused:
            return
        width, height = self.win.get_x_size(), self.win.get_y_size()
        cx, cy = width // 2, height // 2
        pointer = self.win.get_pointer(0)
        if not self.win.move_pointer(0, cx, cy):
            self.reset_pointer = True
            return
        if not self.reset_pointer and pointer.get_in_window():
            self.player.look(pointer.get_x() - cx, pointer.get_y() - cy)
        self.reset_pointer = False

    def advance_intro(self, dt):
        if self.state == "INTRO":
            self.arrival.update(dt)

    def update(self, task):
        if self.state in ("MENU", "PAUSED", "GAME_OVER", "VICTORY"):
            self.menus.update(self.clock.get_dt())
        if self.state == "JUMPSCARE":
            self.round.scare.update(self.clock.get_dt())
            return task.cont
        if self.state == "ESCAPING":
            self.round.escape.update(self.clock.get_dt())
            return task.cont
        if self.state == "YARD":
            self.update_yard(max(0, min(.05, self.clock.get_dt())))
            return task.cont
        if self.round.finished:
            return task.cont
        if self.state == "PAUSED":
            return task.cont
        if self.state == "MENU":
            self.menu_time += self.clock.get_dt()
            self.winter.update(self.menu_time)
            if self.selection.stage:
                self.selection.update(self.clock.get_dt())
            return task.cont
        if self.state == "INTRO":
            self.advance_intro(self.clock.get_dt())
            return task.cont
        dt = max(0, min(self.clock.get_dt(), 0.05))
        if self.round.hitstop > 0:
            self.round.hitstop = max(0, self.round.hitstop - dt)
            if self.round.hitstop <= 1e-8:
                self.round.hitstop = 0
                if self.round.yob.visual:
                    self.round.yob.visual.freeze(False)
            return task.cont
        if self.round.punch:
            self.round.update_punch(dt)
        if self.interactive:
            self.mouse_look()
            down = self.mouseWatcherNode.is_button_down
            left, right, forward, back = (down(key) for key in self.movement_keys)
            self.player.move(
                dt,
                int(right) - int(left),
                int(forward) - int(back),
                sprint=down(KeyboardButton.shift()),
                crouch=down(KeyboardButton.control()),
                vault=down(KeyboardButton.space()) and self.round.tasks.active != "T3",
                turn=down(KeyboardButton.ascii_key("x")),
                glance=down(KeyboardButton.ascii_key("c")) or down(MouseButton.two()),
            )
        else:
            left = right = False
        self.lighting.update(dt, self.player.motion)
        self.player.is_hidden = self.hiding.is_hidden(
            self.player.body.get_pos(),
            crouched=self.player.crouched,
            flashlight_on=self.lighting.flashlight_on,
        )
        self.round.update(dt, self.interactive and down(KeyboardButton.ascii_key("e")), self.task_keys)
        self.task_keys.clear()
        if self.state == "PLAYING":
            self.player.hand.update(
                dt, self.player, int(right) - int(left), self.player.sprinting, self.camLens,
                chased=self.round.yob in self.round.active and self.round.yob.state == "CHASE",
            )
        self.player.is_hidden &= not any(e.witnessed for e in self.round.active)
        self.hud.update(self.player.stamina, self.player.is_hidden)
        return task.cont

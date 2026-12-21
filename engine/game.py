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
from systems.snow_dive import SnowDive
from systems.ledger import Ledger
from systems.memories import Cast
from systems.basement import Ending
from time import perf_counter
from systems.round import Round
from world.winter import Yard, HouseDetails
from ui.hud import Hud
from ui.menus import Menus
from ui.selection import Selection
from entities.characters import create_character
from ui.objectives import Objectives
from world.level import Floor
from world.cellar import Cellar


class Game(ShowBase):
    def __init__(self, project_root: Path, *, window_type=None, settings_path=None):
        self.settings_path = settings_path or project_root / "user_settings.json"
        self.settings = load(self.settings_path)
        load_prc_file_data(
            "gingerbread-house",
            """
            window-title Gingerbread House
            win-size 1152 648
            sync-video false
            framebuffer-multisample 0
        """,
        )
        if self.settings["vsync"] and window_type != "offscreen":
            load_prc_file_data("display", "sync-video true")
        super().__init__(windowType=window_type)
        self.disable_mouse()
        self.preset = PRESETS[self.settings["quality"]]
        self.level = 1
        self.checkpoint = self.block_e = False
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
        self.player.hand = Hand(self.player)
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
        self.round.ui.install_board(self)
        self.wiring = False
        self.selection = Selection(self)
        self.hud.objectives = Objectives(self)
        self.winter = ChristmasRoom(self)
        self.house = self.floor
        self.indoor = self.round
        self.yard = Yard(self, project_root / "assets/models/env")
        self.details = HouseDetails(self)
        self.cast = Cast(self)
        self.arrival = Arrival(self)
        self.ending = Ending(self)
        self.ledger = Ledger(self)
        self.floor = self.yard
        self.outdoor = Round(self, project_root / "assets", self.indoor)
        self.cellar = self.floor = Cellar(self)
        self.underground = Round(self, project_root / "assets", self.indoor)
        self.floor = self.house
        for enemy in self.outdoor.enemies:
            enemy.node.hide()
        self.dive = SnowDive(self)
        self.accept("e", self.interact)
        self.accept("e-up", self.release_e)
        self.accept("f3", self.toggle_stats)
        self.stats = self.hud.label(self.aspect2d, "", (1.32,0,.92),.036)
        self.stats.hide()
        self.stats_timer = self.task_ms = 0
        self.accept("v", self.use_ability)
        self.accept("b", self.ledger.guide.call)
        self.accept("n", self.ledger.guide.call, [True])
        self.windowed_size = (self.win.get_x_size(), self.win.get_y_size())
        self.accept("tab", self.toggle_objectives)
        for key in self.settings:
            self.apply(key)
        self.main_menu()
        self.accept("r", self.replay)
        self.accept("escape", self.cancel_task_or_pause)
        for prefix in ("", "shift-", "control-", "shift-control-", "control-shift-"):
            self.accept(prefix + "z", self.cookie_action)
            self.accept(prefix + "g", self.drop_gift)
            self.accept(prefix + "space", partial(self.task_key, "space"))
            self.accept(prefix + "q", self.toss)
            for key in (1, 2, 3):
                self.accept(prefix + str(key), partial(self.task_key, key))
        self.accept("mouse3", self.toss)
        if self.interactive:
            self.buttonThrowers[0].node().set_modifier_buttons(ModifierButtons())
            self.accept("f", self.toggle_flashlight)
        self.task_mgr.add(self.frame, "house-frame")

    def cookie_action(self):
        if self.state == "PLAYING" and not self.round.hitstop and not self.dive.phase:
            self.round.snack.press()

    def interact(self):
        if self.ledger.opened:
            self.ledger.toggle()
        elif self.state != 'PLAYING':
            return
        elif not self.dive.phase and self.ledger.nearby():
            self.ledger.toggle()
        else:
            self.dive.interact()

    def release_e(self):
        self.block_e = False

    def toggle_stats(self):
        self.stats.show() if self.stats.is_hidden() else self.stats.hide()
        self.stats_timer = 0

    def frame(self, task):
        start = perf_counter()
        result = self.update(task)
        self.last_task_ms = (perf_counter()-start)*1000
        self.task_ms = .91*self.task_ms + .09*self.last_task_ms
        self.stats_timer -= self.clock.get_dt()
        if not self.stats.is_hidden() and self.stats_timer <= 0:
            self.stats_timer = .4
            fps = self.clock.get_average_frame_rate()
            nodes = self.render.find_all_matches("**/+GeomNode")
            geoms = sum(n.node().get_num_geoms() for n in nodes)
            self.stats.set_x(self.get_aspect_ratio()-.47)
            self.stats.set_z(.83 if self.settings['fps'] else .92)
            self.stats.node().set_text(
                f"L{self.level}   {fps:.0f} FPS   {1000/max(fps,1):.1f} ms   Python {self.task_ms:.2f} ms\n"
                f"{geoms} geoms / {self.render.count_num_descendants()} nodes   {self.lighting.active_count()} lights")
        return result

    def apply(self, key):
        value = self.settings[key]
        if key == "frame_mode" and self.interactive:
            limited = value != "UNCAPPED"
            self.clock.set_mode(ClockObject.M_limited if limited else ClockObject.M_normal)
            if limited:
                self.clock.set_frame_rate(int(value.split()[0]))
        if key == "vsync" and self.interactive:
            from panda3d.core import ConfigVariableBool
            ConfigVariableBool("sync-video").set_value(value)
            self.update_swap_interval(value)
        if key == "sensitivity":
            self.player.LOOK_SENSITIVITY = Player.LOOK_SENSITIVITY * value
        if key == "fov":
            self.player.fov = value
            if self.state != "MENU":
                self.camLens.set_fov(value)
        if key == "brightness":
            self.lighting.pipeline.exposure = 0.72 * value
        if key == "shake":
            self.player.shake_gain=value
        if key in ("music","voice","ambience","scares"):
            self.round.audio.update(refresh_all=True)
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
            if self.level == 2:
                self.camLens.set_far(58)
        if key == "fps":
            self.set_frame_rate_meter(value)

    @staticmethod
    def update_swap_interval(enabled):
        # WGL drivers can latch sync-video at context creation.
        import sys
        if sys.platform != "win32":
            return
        import ctypes
        gl = ctypes.windll.opengl32
        if gl.wglGetCurrentContext():
            lookup = gl.wglGetProcAddress
            lookup.restype = ctypes.c_void_p
            lookup.argtypes = (ctypes.c_char_p,)
            address = lookup(b"wglSwapIntervalEXT")
            if address not in (None, 0, 1, 2, 3, ctypes.c_void_p(-1).value):
                ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_int)(address)(int(enabled))

    def change(self, key, value):
        if self.settings[key] != value:
            self.settings[key] = value
            self.apply(key)
            save(self.settings_path, self.settings)

    def transition(self, state):
        audio = self.round.audio
        if state == "PLAYING":
            track = f"carol_{self.level}"
            if not any(key[0] == track for key in audio.loop_keys):
                audio.play(track, loop=True, volume=.38)
        elif state in ("INTRO", "ENDING", "ESCAPING", "JUMPSCARE", "MENU", "GAME_OVER", "VICTORY"):
            for name in {key[0] for key in audio.loop_keys if key[0].startswith("carol_")}:
                audio.stop(name)
        if self.state in ("INTRO","ESCAPING","ENDING"):
            self.round.audio.dialogue(None,"",0)
        self.wiring = False
        self.state = state
        self.in_settings = False
        self.menus.show("RESULT" if state in ("VICTORY", "GAME_OVER") else state)
        self.hud.live.show() if state == "PLAYING" else self.hud.live.hide()
        if state in ("MENU", "INTRO", "ENDING", "JUMPSCARE", "ESCAPING", "GAME_OVER", "VICTORY"):
            self.player.hand.node.hide()
        else:
            self.player.hand.node.show()
        if self.dive.phase:
            self.player.hand.node.hide()
            if state == "PLAYING" and self.dive.phase == "buried":
                self.dive.mask.show()
            else:
                self.dive.mask.hide()
        if self.interactive:
            props = WindowProperties()
            props.set_cursor_hidden(state in ("PLAYING", "INTRO", "JUMPSCARE", "ESCAPING", "ENDING", "NOTE"))
            self.win.request_properties(props)
        self.reset_pointer = True

    def choose_character(self):
        self.selection.open()

    def load_level(self, level):
        self.round.snack.clear()
        self.dive.reset()
        self.arrival.stop()
        self.ending.stop()
        self.ledger.opened = self.block_e = False
        self.round.yob.clear_suspicion()
        self.round.scare.stop()
        self.round.escape.stop()
        self.round.breath.reset()
        self.round.sabotage.reset()
        self.round.audio.stop()
        self.yard.root.detach_node()
        self.cellar.root.detach_node()
        self.cast.clear()
        self.yard.facade.hide()
        self.house.root.detach_node()
        self.details.hang(self.house)
        self.level = level
        self.ledger.reset(level)
        self.floor, self.round = {1: (self.house, self.indoor), 2: (self.yard, self.outdoor),
                                  3: (self.cellar, self.underground)}[level]
        self.floor.root.reparent_to(self.render)
        self.floor.root.show()
        if level == 1:
            self.yard.reset_weather()
            self.yard.snow.set_pos(0,0,0)
            for enemy in self.outdoor.enemies:
                enemy.node.hide()
        self.hiding = self.floor.hiding
        self.player.collision = self.floor.collision
        self.player.tables = [z for z in self.floor.spec.get("hide_zones", [])
                              if z["type"] == "hiding_table"]
        self.camLens.set_far(58 if level == 2 else self.preset[2])
        self.lighting.outside = level == 2
        self.lighting.last_position = None
        self.task_keys.clear()
        self.round.sabotage.limit = self.preset[3]
        self.round.reset()
        if level == 2:
            self.dive.prepare()
        self.yard.flashlight(level == 2 and self.player.flashlight_on)
        if level != 1:
            self.lighting.dust.hide()
        elif self.player.flashlight_on:
            self.lighting.dust.show()
        self.round.audio.play("ambience_drone", loop=True)

    def main_menu(self):
        self.completed_stats = {}
        self.selection.close()
        self.checkpoint = False
        self.load_level(1)
        self.transition("MENU")
        self.menu_time = 0
        self.lighting.toggle_flashlight()
        self.winter.show()
        for enemy in self.round.active:
            enemy.node.hide()

    def play(self, arrival=False, level=1):
        if level == 1 or arrival:
            self.completed_stats = {}
        elif level == self.level + 1 and self.round.finished:
            self.completed_stats[self.level] = self.round.level_stats()
        elif level != self.level:
            self.completed_stats = {}
        self.selection.close()
        self.winter.hide()
        if level == 1 or arrival:
            self.checkpoint = False
        self.load_level(level)
        if level == 1:
            self.details.hang(self.house, self.player.character.name)
        if arrival and level == 1:
            self.transition("INTRO")
            self.arrival.start()
        else:
            self.transition("PLAYING")

    def use_ability(self):
        p = self.player
        if self.state != "PLAYING" or self.dive.phase or self.round.hitstop:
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
        self.checkpoint = self.round.gift_recovered
        self.ledger.checkpoint = (frozenset(self.ledger.found), self.ledger.spent)
        self.play(level=2)

    def replay(self):
        if self.state in ("PLAYING", "GAME_OVER", "VICTORY") or (
            self.state == "PAUSED" and self.previous == "PLAYING"
        ):
            self.play(level=self.level)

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
        if self.ledger.opened:
            self.ledger.toggle()
        elif self.state == "PLAYING" and self.round.tasks.active:
            self.round.tasks.cancel()
            self.task_keys.clear()
            self.round.ui.update(self.round.tasks, carrying=self.round.gift.carried)
            self.sync_wiring()
        else:
            self.toggle_pause()

    def toggle_pause(self):
        if self.selection.stage:
            self.selection.back()
        elif self.in_settings:
            self.close_settings()
        elif self.state == "PAUSED":
            self.resume()
        elif self.state in ("INTRO", "PLAYING"):
            self.round.tasks.cancel()
            self.task_keys.clear()
            self.previous = self.state
            self.round.freeze(True)
            self.transition("PAUSED")

    def resume(self):
        if self.state == "PAUSED":
            self.round.freeze(False)
            self.transition(self.previous)

    def toss(self):
        if self.state == "INTRO" and self.arrival.memory:
            self.arrival.memory.key("q")
            return
        if not self.dive.phase and self.state == "PLAYING":
            before = self.round.ornaments.held
            self.round.ornaments.toss(self.player)
            self.round.thrown += before - self.round.ornaments.held

    def drop_gift(self):
        if not self.dive.phase and self.state == "PLAYING":
            self.round.gift.drop(self.player)

    def task_key(self, key):
        if self.state == "INTRO" and self.arrival.memory and key != "space":
            self.arrival.memory.key(key)
            return
        if self.state == "PLAYING" and self.round.tasks.active:
            self.task_keys.append(key)

    def toggle_flashlight(self):
        if not self.dive.phase and self.state == "PLAYING" and not self.player.flash:
            self.lighting.toggle_flashlight()
            if self.level != 1:
                self.lighting.dust.hide()
            if self.level == 2:
                self.yard.flashlight(self.player.flashlight_on)
            self.round.audio.play("flashlight_click")

    def windowEvent(self, win):
        super().windowEvent(win)
        if win != self.win or not getattr(self, "interactive", False):
            return
        focused = win.get_properties().get_foreground()
        if self.was_focused and not focused and self.state in ("PLAYING", "INTRO"):
            self.toggle_pause()
        self.was_focused = focused

    def sync_wiring(self):
        active = self.state == "PLAYING" and self.round.tasks.active == "T2"
        if self.wiring == active:
            return
        self.wiring = active
        self.reset_pointer = True
        if self.interactive and self.state == "PLAYING":
            props = WindowProperties()
            props.set_cursor_hidden(not active)
            self.win.request_properties(props)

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
            self.player.look(pointer.get_x() - cx, (pointer.get_y()-cy)*(-1 if self.settings["invert"] else 1))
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
        if self.state in ("INTRO","ESCAPING","ENDING"):
            # Give dialogue extra reading time while keeping action and clue timing intact.
            scene_dt = min(.1,self.clock.get_dt())
            if self.round.audio.dialogue_line and self.round.audio.dialogue_line.startswith(
                    ('"', 'Santa:', 'Nick:', 'Paul:', 'Dennis:', 'Sebastian:', 'Seth:')):
                # The transformation has a continuous score locked to its timeline.
                if not (self.state=="ENDING" and self.ending.phase=="capture"
                        and 13<=self.ending.elapsed<13+self.ending.REVEAL):
                    scene_dt *= .8
        if self.state == "ESCAPING":
            self.round.escape.update(scene_dt)
            return task.cont
        if self.state == "NOTE":
            return task.cont
        if self.state == "ENDING":
            self.ending.update(scene_dt)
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
            self.advance_intro(scene_dt)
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
        down = self.mouseWatcherNode.is_button_down if self.interactive else None
        if self.wiring:
            left = right = False
            self.round.ui.board.motion()
            self.player.move(dt, 0, 0, sprint=False, crouch=False)
        elif self.dive.phase:
            left = right = False
            if self.interactive and self.dive.phase == "buried":
                self.mouse_look()
            self.dive.update(dt)
        elif self.interactive:
            self.mouse_look()
            left, right, forward, back = (down(key) for key in self.movement_keys)
            previous = self.player.body.get_pos()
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
            if self.level == 2:
                self.dive.skirt_piles(previous)
        else:
            left = right = False
        self.lighting.update(dt, self.player.motion)
        self.player.cover(self.hiding)
        self.round.update(dt, self.interactive and not self.dive.phase and not self.block_e and down(KeyboardButton.ascii_key("e")), self.task_keys)
        self.task_keys.clear()
        self.sync_wiring()
        if self.state == "PLAYING":
            prompt = self.round.ui.prompt.node()
            if self.dive.phase:
                prompt.set_text("[E] JUMP OUT OF SNOW" if self.dive.phase == "buried" else "")
            elif not self.round.tasks.active and self.ledger.nearby():
                self.round.ui.prompt.node().set_text("[E] READ LEDGER PAGE")
            elif self.dive.nearby() and not self.round.tasks.prompt.startswith("[E]"):
                prompt.set_text("[E] DIVE INTO SNOW")
            if not self.dive.phase:
                self.player.hand.update(
                    dt, self.player, int(right) - int(left), self.player.sprinting, self.camLens,
                    chased=self.round.yob in self.round.active and self.round.yob.state == "CHASE",
                )
            self.player.footstep_camera(dt)
        self.player.is_hidden &= not any(e.witnessed for e in self.round.active)
        self.hud.update(self.player.stamina, self.player.is_hidden)
        return task.cont

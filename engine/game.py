from pathlib import Path

from direct.showbase.ShowBase import ShowBase
from panda3d.core import (
    ClockObject,
    GraphicsWindow,
    KeyboardButton,
    ModifierButtons,
    WindowProperties,
    load_prc_file_data,
)

from entities.hand import Hand
from entities.player import Player
from graphics.lighting import Lighting
from systems.round import Round
from systems.stealth import Hiding
from ui.hud import Hud
from world.level import Floor


class Game(ShowBase):
    def __init__(self, project_root: Path, *, window_type=None):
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
        self.camLens.set_near_far(0.045, 50)
        self.camLens.set_fov(78)
        self.floor = Floor(
            self.render,
            project_root / "world" / "floor1_grid.json",
            project_root / "assets" / "models",
        )
        self.player = Player(self.render, self.camera, self.floor.spec, self.floor.collision)
        self.player.hand = Hand(self.player, self.floor)
        self.lighting = Lighting(self, self.player, self.floor.spec["props"])
        self.hiding = Hiding(self.floor.spec)
        self.hud = Hud(self)
        self.clock = ClockObject.get_global_clock()
        self.paused = False
        self.interactive = isinstance(self.win, GraphicsWindow)
        self.was_focused = self.interactive and self.win.get_properties().get_foreground()
        self.reset_pointer = True
        self.movement_keys = tuple(KeyboardButton.ascii_key(key) for key in "adws")
        self.round = Round(self, project_root / "assets")
        self.accept("q", self.toss)
        self.accept("mouse3", self.toss)
        if self.interactive:
            self.buttonThrowers[0].node().set_modifier_buttons(ModifierButtons())
            self.accept("escape", self.toggle_pause)
            self.accept("mouse1", self.resume)
            self.accept("f", self.toggle_flashlight)
            self.set_paused(False)
        self.task_mgr.add(self.update, "house-frame")

    def set_paused(self, paused):
        if hasattr(self, "round") and self.round.finished:
            return
        self.paused = paused
        self.hud.set_paused(paused)
        if self.interactive:
            props = WindowProperties()
            props.set_cursor_hidden(not paused)
            self.win.request_properties(props)
        self.reset_pointer = True

    def toggle_pause(self):
        self.set_paused(not self.paused)

    def resume(self):
        if self.paused:
            self.set_paused(False)

    def toss(self):
        if not self.paused and not self.round.finished:
            self.round.ornaments.toss(self.player)

    def toggle_flashlight(self):
        if not self.paused and not self.round.finished:
            self.lighting.toggle_flashlight()
            self.round.audio.play("flashlight_click")

    def windowEvent(self, win):
        super().windowEvent(win)
        if win != self.win or not getattr(self, "interactive", False):
            return
        focused = win.get_properties().get_foreground()
        if self.was_focused and not focused:
            self.set_paused(True)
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

    def update(self, task):
        if self.round.finished:
            self.round.fade(self.clock.get_dt())
            return task.cont
        if self.paused:
            return task.cont
        dt = max(0, min(self.clock.get_dt(), 0.05))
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
            )
            self.player.hand.update(
                dt, self.player, int(right) - int(left), self.player.sprinting, self.camLens
            )
        self.lighting.update(dt, self.player.motion)
        self.player.is_hidden = self.hiding.is_hidden(
            self.player.body.get_pos(),
            crouched=self.player.crouched,
            flashlight_on=self.lighting.flashlight_on,
        )
        self.hud.update(self.player.stamina, self.player.is_hidden)
        self.round.update(dt, self.interactive and down(KeyboardButton.ascii_key("e")))
        return task.cont

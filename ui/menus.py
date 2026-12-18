from functools import partial
from math import exp
from pathlib import Path

import numpy as np
from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectButton, DirectSlider
from panda3d.core import Filename, TextNode, Texture, TransparencyAttrib

from engine.settings import PRESETS, RANGES
from graphics.textures import texture_from_pixels
from ui.hud import card

GOLD = (0.88, 0.70, 0.43, 1)
CRIMSON = (0.56, 0.096, 0.132, 1)
BONE = (0.91, 0.87, 0.78, 1)
GRAY = (0.69, 0.66, 0.61, 1)
RED = (0.83, 0.25, 0.24, 1)
LINE = (0.87, 0.77, 0.65, 0.35)


class Menus:
    def __init__(self, g):
        self.game = g
        self.pages = {}
        self.buttons = []
        self.sliders = {}
        self.values = {}
        self.fonts = []
        for name in ("calibrib.ttf", "georgia.ttf", "georgiab.ttf"):
            path = Path("C:/Windows/Fonts") / name
            font = (
                g.loader.load_font(Filename.from_os_specific(str(path)).get_fullpath())
                if path.exists()
                else TextNode.get_default_font()
            )
            if hasattr(font, "set_pixels_per_unit"):
                font.set_pixels_per_unit(128)
                font.set_minfilter(Texture.FT_linear_mipmap_linear)
                font.set_magfilter(Texture.FT_linear)
            self.fonts.append(font)
        self.root = g.aspect2d.attach_new_node("menus")
        self.root.set_bin("fixed", 41)
        self.root.set_depth_write(False)
        self.root.set_depth_test(False)
        self.veil = card(g.render2d, "veil", (-1, 1, -1, 1), (0, 0, 0, 0.62))
        self.veil.set_bin("fixed", 40)
        self.veil.set_depth_write(False)
        self.veil.set_depth_test(False)
        self.scrim = card(g.render2d, "title-shadow", (-1, 1, -1, 1), (1, 1, 1, 1))
        self.scrim.set_bin("fixed", 39)
        self.scrim.set_depth_test(False)
        self.scrim.set_depth_write(False)
        y, x = np.mgrid[0:1:128j, 0:1:256j]
        rgba = np.empty((*x.shape, 4), dtype=np.uint8)
        rgba[:, :, :3] = (7, 6, 10)
        rgba[:, :, 3] = 255 * np.clip(1.1 - 1.75 * x + 0.53 * (2*y - 1)**4, 0, 0.98)
        self.scrim.set_texture(texture_from_pixels("midnight gradient", rgba))
        self.hover = {}
        self.focus = None
        main = self.page("MENU")
        self.text(main, "GINGERBREAD", -1.48, 0.494, 0.152, BONE, 2)
        self.text(main, "HOUSE", -1.49, 0.244, 0.265, BONE, 2)
        card(main, "crimson-line", (-1.47, -0.24, 0.168, 0.175), CRIMSON)
        self.text(main, "A  DARK  CHRISTMAS  NIGHTMARE", -1.465, 0.084, 0.052, GOLD)
        for i, (label, fn) in enumerate((
            ("PLAY", g.choose_character), ("HOW TO PLAY", g.help_page),
            ("SETTINGS", g.settings_page), ("QUIT", g.userExit)
        )):
            self.button(main, label, -1.455, -0.139 - i * 0.158, fn, 0.077)
        help_page = self.panel("HELP", "How to play")
        for i, line in enumerate((
            "Restore the breaker, vent the oven and splice",
            "the tree lights. Outside, power the north gate.",
            "Crouch under tables with your flashlight off.",
            "Hold E at a doorway to rig a fairy-light snare.",
            "E reads notes. Recover the gift for the ledger.",
        )):
            self.text(help_page, line, 0.144, 0.478 - i * 0.068, 0.046)
        self.rule(help_page, 0.14, 0.126, 1.27)
        for i, (key, action) in enumerate((
            ("WASD", "Move"), ("Shift", "Sprint"), ("Ctrl", "Crouch / slide"),
            ("Space", "Vault / splice"), ("F", "Light / recharge"), ("E", "Interact"),
            ("Q", "Throw ornament"), ("G", "Drop gift"), ("Tab", "Objectives"),
            ("1 2 3", "Breaker switches"), ("Esc", "Cancel / pause"), ("R", "Retry"),
        )):
            x, z = 0.14 + (i // 6) * 0.65, 0.03 - (i % 6) * 0.105
            self.text(help_page, key, x, z, 0.043, GOLD)
            self.text(help_page, action, x + 0.174, z, 0.042)
        self.text(help_page, "V       Class Ability", .81, -.704, .045, GOLD)
        self.button(help_page, "BACK", 0.16, -0.704, g.close_settings, 0.054)
        pause = self.page("PAUSED")
        self.run_card(pause)
        self.header(pause, "Paused")
        for i, (name, fn) in enumerate(
            (
                ("RESUME", g.resume),
                ("SETTINGS", g.settings_page),
                ("RETRY LEVEL", g.replay),
                ("MAIN MENU", g.main_menu),
            )
        ):
            self.button(pause, name, -1.16, 0.2 - i * 0.16, fn)
        self.controls(pause)
        intro = self.page("INTRO")
        self.strip = card(intro,"caption strip",(-1.61,1.61,-.75,-.49),(.012,.009,.014,.81))
        self.skip = self.text(intro, "[SPACE]  SKIP", 1.45, -.84, .042, GOLD, align=TextNode.A_right)
        self.objective = self.text(
            intro,
            "Restore power. Stay unheard. Reach the front door.",
            0,
            -0.62,
            0.051,
            BONE,
            1,
            TextNode.A_center,
        )
        self.objective.set_transparency(TransparencyAttrib.M_alpha)
        result = self.page("RESULT")
        self.run_card(result)
        self.title = self.header(result, "Escaped")
        self.grade_label = self.text(result, "SURVIVAL GRADE", .79, .206, .038, GOLD,
                                     align=TextNode.A_center)
        self.grade = self.text(result, "", .79, -.043, .245, BONE, 2, TextNode.A_center)
        self.gift_bonus = self.text(result, "", .79, -.171, .034, GOLD, align=TextNode.A_center)
        self.report = self.text(result, "", -1.16, -.66, .036, GOLD)
        self.incident = self.text(result, "", -1.16, -.756, .047, BONE, 1)
        self.stats = []
        for i, label in enumerate(("CLEAR TIME", "CHARACTER / CLASS", "TASKS COMPLETED",
                                   "HITS TAKEN", "ORNAMENTS THROWN", "MONSTERS SABOTAGED")):
            z = .235 - i * .089
            self.text(result, label, -1.16, z, .041, GRAY)
            self.stats.append(self.text(result, "", .31, z, .046, BONE, 0, TextNode.A_right))
        self.rule(result, -1.16, -.299, 2.26)
        self.button(result, "RETRY LEVEL", -1.16, -.49, g.replay)
        self.button(result, "MAIN MENU", .37, -.49, g.main_menu)
        settings = self.panel("SETTINGS", "Settings")
        for i, (key, label) in enumerate((
            ("volume", "Master volume"), ("sfx", "Sound effects"),
            ("sensitivity", "Mouse sensitivity"), ("fov", "Field of view"),
            ("brightness", "Brightness"),
        )):
            z = 0.458 - i * 0.127
            self.text(settings, label, 0.14, z, 0.048)
            self.values[key] = self.text(settings, "", 1.42, z, 0.043, GOLD, 0, TextNode.A_right)
            slider = DirectSlider(
                parent=settings, range=RANGES[key], value=g.settings[key],
                pos=(0.944, 0, z + 0.018), scale=0.293,
                frameSize=(-1, 1, -0.014, 0.014), frameColor=(0.33, 0.22, 0.15, 1),
                relief=DGG.FLAT, thumb_relief=DGG.FLAT,
                thumb_frameSize=(-0.038, 0.038, -0.088, 0.088),
                thumb_frameColor=GOLD, command=partial(self.slide, key),
            )
            self.sliders[key] = slider
            self.readout(key)
        self.text(settings, "Graphics", 0.14, -0.198, 0.048)
        self.options = {}
        for quality, x in zip(PRESETS, (0.66, 0.88, 1.21)):
            self.options[quality] = self.button(
                settings, quality, x, -0.198, partial(self.quality, quality), 0.044
            )
        self.text(settings, "Fullscreen", 0.14, -0.336, 0.048)
        self.fullscreen = self.button(settings, "OFF", 1.27, -0.336, partial(self.toggle, "fullscreen"), 0.048)
        self.text(settings, "FPS counter", 0.14, -0.466, 0.048)
        self.fps = self.button(settings, "OFF", 1.27, -0.466, self.toggle, 0.048)
        self.text(settings,"Frame pacing",.14,-.572,.043)
        self.pacing = self.button(settings,"",.94,-.572,self.cycle_pacing,.043)
        self.sync()
        self.rule(settings, 0.14, -0.62, 1.27)
        self.button(settings, "APPLY", 0.16, -0.704, g.apply_settings, 0.054)
        self.button(settings, "BACK", 1.25, -0.704, g.close_settings, 0.054)

    def run_card(self, page):
        background = card(page, "smoked glass", (-1.32, 1.28, -.891, .836),
                          (.031, .024, .036, .84))
        background.set_bin("fixed", 41)
        page.set_bin("fixed", 42)
        card(page, "crimson trim", (-1.32, 1.28, .827, .836), CRIMSON)

    def panel(self, key, title):
        page = self.page(key)
        page.set_bin("fixed", 43)
        card(page, "glass", (0.012, 1.544, -0.824, 0.824), (0.027, 0.024, 0.039, 0.85))
        for z in (-0.824, 0.824):
            self.rule(page, 0.012, z, 1.532)
        for x in (0.012, 1.54):
            card(page, "panel-edge", (x, x + 0.004, -0.824, 0.824), CRIMSON)
        self.text(page, title, 0.134, 0.626, 0.093, BONE, 1)
        self.rule(page, 0.14, 0.553, 1.27)
        return page

    def page(self, key):
        page = self.root.attach_new_node(key)
        self.pages[key] = page
        return page

    def text(self, page, value, x, y, size, color=BONE, font=0, align=TextNode.A_left):
        node = TextNode("caption")
        node.set_font(self.fonts[font])
        node.set_text(value)
        node.set_align(align)
        node.set_text_color(*color)
        path = page.attach_new_node(node)
        path.set_pos(x, 0, y)
        path.set_scale(size)
        return path

    def button(self, page, label, x, y, command, size=0.066):
        button = DirectButton(
            parent=page,
            text=label,
            text_font=self.fonts[0],
            text_align=TextNode.A_left,
            text_fg=BONE,
            text1_fg=RED,
            text2_fg=RED,
            scale=size,
            pos=(x, 0, y),
            relief=DGG.FLAT,
            frameColor=(0, 0, 0, 0),
            pad=(0.21, 0.18),
            pressEffect=False,
            rolloverSound=None,
            clickSound=None,
            command=command,
        )
        self.buttons.append(button)
        marker = self.text(page, ">", x - size * 0.94, y, size, GOLD)
        marker.set_transparency(TransparencyAttrib.M_alpha)
        marker.set_alpha_scale(0)
        self.hover[button] = (marker, 0)
        button.bind(DGG.ENTER, self.enter, [button])
        button.bind(DGG.EXIT, self.leave, [button])
        return button

    def enter(self, button, event):
        if self.focus != button:
            self.focus = button
            self.game.round.audio.play("task_tick", volume=0.16)

    def leave(self, button, event):
        if self.focus == button:
            self.focus = None

    def update(self, dt):
        self.root.set_scale(min(1, self.game.get_aspect_ratio() / 1.61))
        shift = 16 / max(1, self.game.win.get_y_size() * self.root.get_sx())
        for button, (marker, amount) in self.hover.items():
            target = float(self.focus == button and not button.is_hidden())
            if amount == target:
                continue
            amount += (target - amount) * (1 - exp(-17 * dt))
            if abs(amount - target) < 0.01:
                amount = target
            self.hover[button] = (marker, amount)
            marker.set_alpha_scale(amount)
            button["text_pos"] = (shift * amount / button.get_sx(), 0)

    def rule(self, page, x, y, width):
        card(page, "hairline", (x, x + width, y, y + 0.003), LINE)

    def header(self, page, title):
        self.text(page, "G I N G E R B R E A D    /    H O U S E", -1.16, 0.727, 0.039, RED)
        self.rule(page, -1.16, 0.36, 2.26)
        return self.text(page, title, -1.18, 0.46, 0.144, BONE, 1)

    def controls(self, page):
        self.rule(page, -1.16, -0.65, 2.26)
        self.text(
            page,
            "WASD  Move    |    Shift  Sprint    |    Ctrl  Crouch    |    F  Light    |    Hold E  Rig trap    |    Q  Ornament    |    Esc  Pause",
            -1.16,
            -0.747,
            0.04,
            GRAY,
        )
        self.text(
            page,
            "Sprint+Ctrl  Slide    |    Space  Vault / Splice    |    1/2/3  Breaker    |    G  Drop Gift    |    C / MMB  Look Back    |    X  180° Turn",
            -1.16,
            -0.832,
            0.041,
            GRAY,
        )

    def show(self, key):
        if key in ("ESCAPING", "ENDING"):
            key = "INTRO"
        self.focus = None
        home = self.game.state == "MENU"
        for k, page in self.pages.items():
            visible = k == key or (home and key != "SELECT" and k == "MENU")
            page.show() if visible else page.hide()
        self.scrim.show() if home else self.scrim.hide()
        if home or key in ("PLAYING", "JUMPSCARE", "YARD"):
            self.veil.hide()
        else:
            self.veil.show()
            self.veil.set_color(0.009, 0.009, 0.014, {"INTRO": 1, "PAUSED": .54, "ESCAPING": 0}.get(key, .84))

    def caption(self, line, alpha=1):
        self.objective.node().set_text(line)
        self.objective.set_alpha_scale(alpha)
        self.strip.set_alpha_scale(alpha)

    def summary(self, r, won):
        self.title.node().set_text(("The Ledger of 1984" if r.gift_recovered else "Escaped") if won else "Game over")
        self.grade.node().set_text(r.grade() if won else "")
        self.grade_label.show() if won else self.grade_label.hide()
        self.gift_bonus.node().set_text(
            ("CURSED GIFT RECOVERED" if r.gift_recovered else "CURSED GIFT LEFT BEHIND") if won else ""
        )
        character = r.game.player.character
        self.report.node().set_text("" if won else "OFFICIAL INCIDENT REPORT")
        self.incident.node().set_text("" if won else character.get_incident_report(r.killer))
        for path, value in zip(
            self.stats,
            (
                f"{int(r.elapsed // 60):02}:{int(r.elapsed % 60):02}",
                f"{character.name} / {character.role}",
                f"{len(r.tasks.done)} / {len(r.tasks.anchors)}",
                r.hits,
                r.thrown,
                r.sabotage.count,
            ),
        ):
            path.node().set_text(str(value))

    def readout(self, key):
        v = self.game.settings[key]
        if key == "sensitivity":
            label = f"{v:.2f}"
        elif key == "fov":
            label = str(round(v))
        else:
            label = f"{v:.0%}"
        self.values[key].node().set_text(label)

    def slide(self, key):
        value = round(self.sliders[key]["value"], 0 if key == "fov" else 2)
        self.game.change(key, value)
        self.readout(key)

    def quality(self, value):
        self.game.change("quality", value)
        self.sync()

    def toggle(self, key="fps"):
        self.game.change(key, not self.game.settings[key])
        self.sync()

    def cycle_pacing(self):
        modes = ("60 FPS", "UNCAPPED", "V-SYNC")
        self.game.change("frame_mode", modes[(modes.index(self.game.settings["frame_mode"])+1)%3])
        self.sync()

    def sync(self):
        self.pacing["text"] = self.game.settings["frame_mode"]
        for name, button in self.options.items():
            button["text0_fg"] = RED if name == self.game.settings["quality"] else GRAY
        self.fullscreen["text"] = "ON" if self.game.settings["fullscreen"] else "OFF"
        self.fps["text"] = "ON" if self.game.settings["fps"] else "OFF"

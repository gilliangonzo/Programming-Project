from functools import partial
from pathlib import Path

from direct.gui.DirectGui import DirectButton, DirectSlider
from panda3d.core import Filename, TextNode, TransparencyAttrib

from engine.settings import PRESETS, RANGES
from ui.hud import card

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
        for name in ("calibrib.ttf", "georgia.ttf"):
            path = Path("C:/Windows/Fonts") / name
            font = (
                g.loader.load_font(Filename.from_os_specific(str(path)).get_fullpath())
                if path.exists()
                else TextNode.get_default_font()
            )
            if hasattr(font, "set_pixels_per_unit"):
                font.set_pixels_per_unit(80)
            self.fonts.append(font)
        self.root = g.aspect2d.attach_new_node("menus")
        self.root.set_bin("fixed", 41)
        self.root.set_depth_write(False)
        self.root.set_depth_test(False)
        self.veil = card(g.render2d, "veil", (-1, 1, -1, 1), (0, 0, 0, 0.62))
        self.veil.set_bin("fixed", 40)
        self.veil.set_depth_write(False)
        self.veil.set_depth_test(False)
        main = self.page("MENU")
        self.text(main, "D E C E M B E R    /    2 4", -1.29, 0.61, 0.049, RED)
        self.text(main, "Gingerbread", -1.31, 0.345, 0.187, BONE, 1)
        self.text(main, "House", -1.31, 0.136, 0.187, BONE, 1)
        self.rule(main, -1.29, 0.026, 1.12)
        for i, (label, fn) in enumerate(
            (("PLAY", g.play), ("SETTINGS", g.settings_page), ("QUIT", g.userExit))
        ):
            self.button(main, label, -1.29, -0.146 - i * 0.154, fn)
        self.text(main, "01    /    GRAND ENTRY FOYER", -1.29, -0.83, 0.04, GRAY)
        pause = self.page("PAUSED")
        self.header(pause, "Paused")
        for i, (name, fn) in enumerate(
            (
                ("RESUME", g.resume),
                ("SETTINGS", g.settings_page),
                ("RESTART", g.play),
                ("MAIN MENU", g.main_menu),
            )
        ):
            self.button(pause, name, -1.16, 0.2 - i * 0.16, fn)
        self.controls(pause)
        intro = self.page("INTRO")
        self.objective = self.text(
            intro,
            "Restore power. Stay unheard. Reach the front door.",
            0,
            -0.55,
            0.063,
            BONE,
            1,
            TextNode.A_center,
        )
        self.objective.set_transparency(TransparencyAttrib.M_alpha)
        result = self.page("RESULT")
        self.title = self.header(result, "Escaped")
        self.grade = self.text(result, "", 0.73, 0.39, 0.23, RED, 1)
        self.gift_bonus = self.text(result, "", 0.73, 0.29, 0.032, BONE, align=TextNode.A_center)
        self.stats = []
        for i, label in enumerate(("TIME", "HITS TAKEN", "ORNAMENTS THROWN", "MONSTERS SABOTAGED")):
            self.text(result, label, -1.16, 0.197 - i * 0.122, 0.05, GRAY)
            self.stats.append(
                self.text(result, "", 0.99, 0.197 - i * 0.122, 0.056, BONE, 0, TextNode.A_right)
            )
        self.rule(result, -1.16, -0.29, 2.26)
        self.button(result, "PLAY AGAIN", -1.16, -0.53, g.play)
        self.button(result, "MAIN MENU", 0.37, -0.53, g.main_menu)
        settings = self.page("SETTINGS")
        self.header(settings, "Settings")
        for i, (key, label) in enumerate(
            zip(RANGES, ("MOUSE SENSITIVITY", "MASTER VOLUME", "FIELD OF VIEW"))
        ):
            y = 0.25 - i * 0.133
            self.text(settings, label, -1.16, y, 0.049)
            self.values[key] = self.text(settings, "", 1.05, y, 0.05, GRAY, 0, TextNode.A_right)
            slider = DirectSlider(
                parent=settings,
                range=RANGES[key],
                value=g.settings[key],
                pos=(0.25, 0, y + 0.015),
                scale=0.49,
                frameSize=(-1, 1, -0.01, 0.01),
                frameColor=GRAY,
                relief=1,
                thumb_relief=1,
                thumb_frameSize=(-0.018, 0.018, -0.045, 0.045),
                thumb_frameColor=BONE,
                command=partial(self.slide, key),
            )
            self.sliders[key] = slider
            self.readout(key)
        self.text(settings, "GRAPHICS", -1.16, -0.16, 0.049)
        self.options = {}
        for i, q in enumerate(PRESETS):
            self.options[q] = self.button(
                settings, q, -0.25 + i * 0.45, -0.16, partial(self.quality, q), 0.049
            )
        self.text(settings, "FPS COUNTER", -1.16, -0.3, 0.049)
        self.fps = self.button(settings, "OFF", -0.25, -0.3, self.toggle, 0.049)
        self.sync()
        self.button(settings, "BACK", -1.16, -0.53, g.close_settings)
        self.controls(settings)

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
            relief=None,
            pad=(0.21, 0.18),
            pressEffect=False,
            rolloverSound=None,
            clickSound=None,
            command=command,
        )
        self.buttons.append(button)
        return button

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
        for k, page in self.pages.items():
            page.show() if k == key else page.hide()
        if key == "PLAYING":
            self.veil.hide()
        else:
            self.veil.show()
            self.veil.set_color(
                0.009, 0.009, 0.014, 1 if key == "INTRO" else 0.52 if key == "MENU" else 0.84
            )

    def fade(self, t):
        self.veil.set_color(0, 0, 0, 1 - t * t * (3 - 2 * t))
        self.objective.set_alpha_scale(min(1, (1 - t) * 5))

    def summary(self, r, won):
        self.title.node().set_text("Escaped" if won else "Game over")
        self.grade.node().set_text(r.grade() if won else "")
        self.gift_bonus.node().set_text("CURSED GIFT RECOVERED" if won and r.gift_recovered else "")
        for path, value in zip(
            self.stats,
            (
                f"{int(r.elapsed // 60):02}:{int(r.elapsed % 60):02}",
                r.hits,
                r.thrown,
                r.sabotage.count,
            ),
        ):
            path.node().set_text(str(value))

    def readout(self, key):
        v = self.game.settings[key]
        self.values[key].node().set_text(
            f"{v:.2f}" if key == "sensitivity" else f"{v:.0%}" if key == "volume" else str(round(v))
        )

    def slide(self, key):
        value = round(self.sliders[key]["value"], 0 if key == "fov" else 2)
        self.game.change(key, value)
        self.readout(key)

    def quality(self, value):
        self.game.change("quality", value)
        self.sync()

    def toggle(self):
        self.game.change("fps", not self.game.settings["fps"])
        self.sync()

    def sync(self):
        for name, button in self.options.items():
            button["text0_fg"] = RED if name == self.game.settings["quality"] else GRAY
        self.fps["text"] = "ON" if self.game.settings["fps"] else "OFF"

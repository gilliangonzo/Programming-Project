from functools import partial
from math import exp, sin
from pathlib import Path

import numpy as np
from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectButton, DirectSlider
from panda3d.core import Filename, Mat4, TextNode, Texture, TransparencyAttrib

from engine.settings import PRESETS, RANGES, FRAME_MODES
from graphics.textures import texture_from_pixels
from ui import title_art
from ui.hud import card
from entities.characters import missing_friends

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
        self.result_fade = 0
        self.buttons = []
        self.sliders = {}
        self.values = {}
        self.fonts = []
        for name in ("calibrib.ttf", "georgia.ttf", "georgiab.ttf", "consolab.ttf"):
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
        self.build_title(main)
        for key, step in (("arrow_up", -1), ("arrow_down", 1), ("w", -1), ("s", 1)):
            g.accept(key, self.navigate, [step])
        g.accept("enter", self.confirm)
        help_page = self.panel("HELP", "How to play")
        for i, line in enumerate((
            "B follows a memory to the next task.",
            "N finds a memory. Read three for one rescue.",
            "Crouch under tables with your flashlight off.",
            "Walk into doors. Tap E to slam, hold E to rig.",
            "E reads notes or dives into snow. Lose Santa first.",
        )):
            self.text(help_page, line, 0.144, 0.478 - i * 0.068, 0.046)
        self.rule(help_page, 0.14, 0.126, 1.27)
        for i, (key, action) in enumerate((
            ("WASD", "Move"), ("Shift", "Sprint"), ("Ctrl", "Crouch / slide"),
            ("Space", "Vault / winch"), ("F", "Light / recharge"), ("E", "Interact"),
            ("Q", "Stun / distract"), ("G", "Drop gift"), ("Tab", "Objectives"),
            ("1 2 3", "Wires / lights"), ("Esc", "Cancel / pause"), ("R", "Retry"),
        )):
            x, z = 0.14 + (i // 6) * 0.65, 0.03 - (i % 6) * 0.105
            self.text(help_page, key, x, z, 0.043, GOLD)
            self.text(help_page, action, x + 0.174, z, 0.042)
        self.text(help_page, "Z       Grab / eat gingerbread", .14, -.602, .042, GOLD)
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
            button = self.button(pause, name, -1.16, 0.2 - i * 0.16, fn)
            if name == "RETRY LEVEL":
                self.pause_retry = button
        self.controls(pause)
        intro = self.page("INTRO")
        self.strip = card(intro,"caption strip",(-1.61,1.61,-.75,-.49),(.012,.009,.014,.81))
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
        from ui.casefile import File
        self.file = File(self,result)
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
        self.text(settings,"FPS limit",.14,-.572,.043)
        self.text(settings,"V-Sync",1,-.572,.043)
        self.vsync = self.button(settings,"",1.27,-.572,partial(self.toggle,"vsync"),.043)
        self.pacing = self.button(settings,"",.53,-.572,self.cycle_pacing,.043)
        advanced=self.panel("ADVANCED","Sound & comfort")
        self.button(settings,"MORE",.68,-.704,partial(self.show,"ADVANCED"),.054)
        for i,(key,title) in enumerate((("music","Music"),("voice","Dialogue"),("ambience","Ambience"),
                                      ("scares","Scare effects"),("shake","Camera shake"),
                                      ("text_speed","Typing speed"),("text_size","Text size"))):
            z=.447-i*.119
            self.text(advanced,title,.14,z,.048)
            self.values[key]=self.text(advanced,"",1.42,z,.043,GOLD,0,TextNode.A_right)
            self.sliders[key]=DirectSlider(parent=advanced,range=RANGES[key],value=g.settings[key],
                pos=(.944,0,z+.018),scale=.293,frameSize=(-1,1,-.014,.014),frameColor=(.33,.22,.15,1),
                relief=DGG.FLAT,thumb_relief=DGG.FLAT,thumb_frameSize=(-.038,.038,-.088,.088),
                thumb_frameColor=GOLD,command=partial(self.slide,key))
            self.readout(key)
        self.extra={}
        for i,(key,title) in enumerate((("invert","Invert mouse Y"),("reduce_flash","Reduce light pulses"))):
            z=-.39-.119*i
            self.text(advanced,title,.14,z,.048)
            self.extra[key]=self.button(advanced,"",1.27,z,partial(self.toggle,key),.048)
        self.button(advanced,"BACK",.14,-.70,partial(self.show,"SETTINGS"),.054)
        self.button(advanced,"APPLY",1.14,-.70,g.apply_settings,.054)
        self.sync()
        self.rule(settings, 0.14, -0.62, 1.27)
        self.button(settings, "APPLY", 0.16, -0.704, g.apply_settings, 0.054)
        self.button(settings, "BACK", 1.25, -0.704, g.close_settings, 0.054)

    def build_title(self, main):
        g = self.game
        def symbol(parent, name, x, z, radius):
            path = card(parent, name, (-radius, radius, -radius, radius), GOLD)
            path.set_texture(title_art.icon(name))
            path.set_pos(x, 0, z)
            return path

        from engine.version import VERSION
        self.text(main, f"v{VERSION}", -.196, -.824, .041, GRAY, 3)
        from ui.vhs import TitleTape
        self.tape=TitleTape(self,main)
        title=main.attach_new_node("letterpress")
        title.set_pos_hpr(-.82,0,.546,0,0,-3)
        for i,c in enumerate("GINGERBREAD"):
            letter=self.text(title,c,(i-5)*.128,.04+.015*sin(i*3.8),.158,BONE,2,TextNode.A_center)
            letter.set_r(4*sin(9*i))
        for i,c in enumerate("HOUSE"):
            letter=self.text(title,c,(i-2)*.274,-.245+.022*sin(i*4.6),.341,
                             (.79+.08*sin(i),.14,.115,1),2,TextNode.A_center)
            letter.set_r(4*sin(i*5))
        for offset,tint in ((-.009,(.05,.8,1,.44)),(.011,(1,.04,.14,.46))):
            ghost=title.copy_to(main)
            ghost.set_x(title.get_x()+offset)
            ghost.set_transparency(TransparencyAttrib.M_alpha)
            ghost.set_bin("fixed",40)
            for glyph in ghost.get_children():
                glyph.node().set_text_color(*tint)
        self.ribbon=card(main,"pencil mark",(-1.435,-1.34,-.005,.005),RED)
        self.pointer=symbol(main,"next",-1.37,0,.031)
        def credits():
            g.in_settings=True
            self.show("CREDITS")
        credits_page=self.panel("CREDITS","Credits")
        for i,line in enumerate(("Gingerbread House","Built with Panda3D and simplepbr",
                                 "Music box arrangements","Silent Night  /  Jingle Bells  /  Shchedryk",
                                 "Recordings and effects","Mixkit, SFXMint and contributing artists",
                                 "Full audio credits in Licenses / Audio.md")):
            self.text(credits_page,line,.14,.41-i*.137,.05,GOLD if i in (0,2,4) else BONE)
        self.button(credits_page,"BACK",.14,-.67,g.close_settings,.057)
        self.home_buttons = []
        self.icons = {}
        for i, (label, fn) in enumerate((
            ("Play", g.choose_character), ("How to Play", g.help_page),
            ("Settings", g.settings_page), ("Credits", credits), ("Quit", g.userExit)
        )):
            z = .081 - i*.159
            button = self.button(main, label, -1.228, z-.029, fn, .083)
            button["text_font"] = self.fonts[3]
            button["text2_fg"] = (1, .95, .84, 1)
            button["text1_fg"] = GOLD
            button["frameSize"] = (-3.13, 12, -.68, 1.36)
            self.home_buttons.append(button)
            self.icons[button] = self.text(main,f"{i+1:02}",-1.536,z,.046,GRAY,3)
            self.icons[button].node().set_transform(Mat4.translate_mat(0,0,-.32))

        self.selected = 0
        self.ribbon.set_z(.081)
        self.pointer.set_z(.081)
        self.hint = self.text(main, "", -1.445, -.824, .048, GRAY, 3)

    def navigate(self, step):
        if self.current != "MENU":
            return
        self.enter(self.home_buttons[(self.selected + step) % len(self.home_buttons)], None)

    def confirm(self):
        if self.current == "MENU":
            self.home_buttons[self.selected]["command"]()
        elif self.current == "SELECT" and self.game.selection.stage:
            self.game.selection.start()
        elif self.current in ("HELP","CREDITS"):
            self.game.close_settings()
        elif self.current in ("SETTINGS","ADVANCED"):
            self.game.apply_settings()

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
        for z in (.824,):
            self.rule(page, 0.012, z, 1.532)

        self.text(page, title, 0.134, 0.626, 0.093, BONE, 1)
        self.rule(page, 0.14, 0.553, .33)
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
        if button in self.home_buttons:
            if self.home_buttons[self.selected]!=button:
                self.tape.hit=.48
            self.selected = self.home_buttons.index(button)
        if self.focus != button:
            self.focus = button
            self.game.round.audio.play("cloth", volume=.12, pitch=1.65)

    def leave(self, button, event):
        if self.focus == button:
            self.focus = None

    def update(self, dt):
        if self.result_fade:
            self.result_fade = max(0,self.result_fade-dt)
            self.pages["RESULT"].set_alpha_scale(1-self.result_fade/.32)
        self.root.set_scale(min(1, self.game.get_aspect_ratio() / 1.61))
        if not self.pages["MENU"].is_hidden():
            t = self.game.menu_time
            if self.current=="MENU":
                self.tape.update(dt)
            target_z = self.icons[self.home_buttons[self.selected]].get_z()
            z = self.ribbon.get_z() + (target_z - self.ribbon.get_z()) * (1 - exp(-24*dt))
            self.ribbon.set_z(z)
            self.pointer.set_z(z)
            self.pointer.set_x(-1.357 + .012*sin(4*t))
        shift = 16 / max(1, self.game.win.get_y_size() * self.root.get_sx())
        for button, (marker, amount) in self.hover.items():
            home = button in self.icons
            active = self.home_buttons[self.selected] == button if home else self.focus == button
            target = float(active and not button.is_hidden())
            if amount == target:
                continue
            amount += (target - amount) * (1 - exp(-17 * dt))
            if abs(amount - target) < 0.01:
                amount = target
            self.hover[button] = (marker, amount)
            if home:
                self.icons[button].set_scale(.046*(1 + .16*amount))
                button["text_pos"] = (.32 * amount, 0)
            else:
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
            "Sprint+Ctrl  Slide    |    Space  Vault / Winch    |    1/2/3  Panels    |    G  Drop Gift    |    C / MMB  Look Back    |    X  180° Turn",
            -1.16,
            -0.832,
            0.041,
            GRAY,
        )

    def show(self, key):
        self.tape.show(key=="MENU")
        self.current = key
        if key == "PAUSED":
            if self.game.previous == "INTRO":
                self.pause_retry.hide()
            else:
                self.pause_retry.show()
        if key == "MENU":
            self.hint.node().set_text("W / S    Navigate         ENTER    Select")
        elif key in ("HELP", "SETTINGS"):
            self.hint.node().set_text("ESC    Back" if key == "HELP" else "ENTER    Apply         ESC    Back")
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
        g = self.game
        g.round.audio.dialogue(line,g.player.character.name,min(.1,g.clock.get_dt()))
        self.objective.set_scale((.061 if self.strip.is_hidden() else .051)*g.settings["text_size"])
        self.objective.node().set_text(g.round.audio.visible)
        self.objective.set_alpha_scale(alpha)
        self.strip.set_alpha_scale(alpha)

    def summary(self, r, won):
        self.title.node().set_text("Christmas Morning" if won else "Game over")
        self.grade.node().set_text(r.grade() if won else "")
        self.grade_label.show() if won else self.grade_label.hide()
        self.gift_bonus.node().set_text(
            ("CURSED GIFT RECOVERED" if r.gift_recovered else "CURSED GIFT LEFT BEHIND") if won else ""
        )
        character = r.game.player.character
        found = len(r.game.ledger.found)
        self.report.node().set_text(f"MEMORIES FOUND     {found} / 5" if won else "OFFICIAL INCIDENT REPORT")
        friends = missing_friends(character.name)
        outcome = f"{character.name}, {friends[0]}, {friends[1]}, {friends[2]} and {friends[3]} made it home."
        self.incident.node().set_text(outcome if won else character.get_incident_report(r.killer))
        totals = r.run_stats()
        elapsed = int(totals['elapsed'])
        for path, value in zip(
            self.stats,
            (
                f"{elapsed // 60:02}:{elapsed % 60:02}",
                f"{character.name} / {character.role}",
                f"{totals['tasks']} / {totals['available']}",
                totals["hits"],
                totals["thrown"],
                totals["traps"],
                totals["slams"],
                totals["stuns"],
            ),
        ):
            path.node().set_text(str(value))
        self.file.begin(r,won)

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
        modes = FRAME_MODES
        self.game.change("frame_mode", modes[(modes.index(self.game.settings["frame_mode"])+1)%len(modes)])
        self.sync()

    def sync(self):
        for key,b in self.extra.items():
            b["text"]="ON" if self.game.settings[key] else "OFF"
        self.vsync["text"] = "ON" if self.game.settings["vsync"] else "OFF"
        self.pacing["text"] = self.game.settings["frame_mode"]
        for name, button in self.options.items():
            button["text0_fg"] = RED if name == self.game.settings["quality"] else GRAY
        self.fullscreen["text"] = "ON" if self.game.settings["fullscreen"] else "OFF"
        self.fps["text"] = "ON" if self.game.settings["fps"] else "OFF"

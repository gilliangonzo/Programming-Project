"""Character selection lives on the existing menu clock and camera."""
from functools import partial
from math import exp, sin

from panda3d.core import AmbientLight, DirectionalLight

from engine.settings import save
from entities.characters import CHARACTER_CLASSES
from graphics.geometry import surface, turn
from ui.hud import card
from ui.menus import BONE, CRIMSON, GOLD, GRAY


class Selection:
    def __init__(self, game):
        self.game = game
        self.stage = None
        self.level = 1
        menu = game.menus
        page = menu.page("SELECT")
        menu.text(page, "WHO FOUND THE TAPE?", -1.47, .768, .088, BONE, 2)
        menu.rule(page, -1.46, .693, 1.43)
        self.level_button = menu.button(page, "LEVEL 1   /   ESTATE", -.81, .563, self.cycle_level, .046)
        self.highlight = card(page, "choice", (-1.48, -1.465, -.022, .06), CRIMSON)
        for i, cls in enumerate(CHARACTER_CLASSES):
            menu.button(page, cls.name, -1.396, .536 - i * .114, partial(self.select, i), .069)
        menu.text(page, "A / D   Choose      L   Level      ENTER   Start", -.86, .082, .039, GRAY)
        card(page, "loadout", (-1.49, .015, -.658, -.022), (.024, .018, .028, .86))
        self.title = menu.text(page, "", -1.415, -.142, .076, GOLD, 1)
        self.perk = menu.text(page, "", -1.413, -.226, .052)
        self.skill = menu.text(page, "", -1.41, -.283, .036, GOLD)
        self.bars = []
        for i, name in enumerate(("SPEED", "STEALTH", "UTILITY")):
            z = -.332 - i * .083
            menu.text(page, name, -1.41, z, .04, GRAY)
            card(page, name, (-1.113, -.074, z+.004, z+.022), (.25, .22, .21, .71))
            bar = card(page, name, (0, 1.039, z+.004, z+.022), GOLD)
            bar.set_x(-1.113)
            self.bars.append(bar)
        self.bonus = menu.text(page, "", -1.41, -.604, .045)
        menu.button(page, "START RUN", -1.413, -.815, self.start, .083)
        menu.button(page, "BACK", -.535, -.815, self.back, .065)
        for key, step in (("a", -1), ("arrow_left", -1), ("d", 1), ("arrow_right", 1)):
            game.accept(key, self.cycle, [step])
        game.accept("l", self.cycle_level)

    def cycle_level(self):
        if not self.stage:
            return
        self.level = self.level % 3 + 1
        self.level_button["text"] = ("LEVEL 1   /   ESTATE", "LEVEL 2   /   GROUNDS",
                                     "LEVEL 3   /   CELLAR")[self.level-1]

    def open(self):
        self.close()
        g = self.game
        g.menus.show("SELECT")
        self.stage = g.camera.attach_new_node("character-stage")
        self.stage.set_pos(.76, 3.22, -.88)
        self.stage.set_light_off(4)
        self.stage.set_fog_off(4)
        for light, color, angles in (
            (AmbientLight("fill"), (.14, .17, .24), (0, 0, 0)),
            (DirectionalLight("warm key"), (2.04, 1.84, 1.61), (-48, -37, 0)),
            (DirectionalLight("ice rim"), (1.25, 1.93, 3.4), (142, -22, 0)),
        ):
            light.set_color((*color, 1))
            path = self.stage.attach_new_node(light)
            path.set_hpr(*angles)
            self.stage.set_light(path, 5)
        turn(self.stage, (0, 0, 0), [(-.1, 0), (-.1, .521), (-.013, .55), (0, .53), (0, 0)],
             surface("velvet", (.2, .017, .034), .8), 48)
        turn(self.stage, (0, 0, 0), [(-.048, .547), (-.031, .55)],
             surface("gold", (.78, .39, .072), .34, metallic=.55), 48)
        self.model = None
        self.select(CHARACTER_CLASSES.index(type(g.player.character)))

    def cycle(self, step):
        if self.stage:
            self.select((self.index + step) % len(CHARACTER_CLASSES))

    def select(self, index):
        if self.model:
            self.model.remove_node()
        self.index = index
        self.highlight.set_z(.536 - index * .114)
        self.character = CHARACTER_CLASSES[index]()
        self.model = self.character.load_or_build_model(self.game.loader)
        self.model.reparent_to(self.stage)
        self.parts = {name: self.model.find("**/" + name) for name in
                      ("head", "eyes", "eyelids", "arm-1", "arm1", "foot-1", "foot1")}
        self.age = 0
        self.update(0)
        name, role, perk, bonus = self.character.get_summary_lines()
        self.title.node().set_text(f"{name}   /   {role}")
        self.perk.node().set_text(perk)
        self.skill.node().set_text(f"[V] {self.character.ability_name}   /   {self.character.ability_short_desc}")
        self.bonus.node().set_text("STARTING BONUS     " + bonus)
        for bar, score in zip(self.bars, self.character.ratings):
            bar.set_sx(score)
        self.game.round.audio.play("cloth", volume=.32,pitch=1.36)

    def update(self, dt):
        self.age += dt
        t = self.age
        pop = sin(min(t * 11, 3.14159)) * exp(-3*t)
        breath = .009*sin(3*t)
        self.model.set_z(.115*pop)
        self.model.set_scale(1-.066*pop, 1-.066*pop, 1+.102*pop+breath)
        self.model.set_h(-14 + 12*t - 10*sin(t))
        shadow = self.model.find("contact-shadow")
        if shadow:
            shadow.set_z(self.stage, .016)
            shadow.set_alpha_scale(1 - .44 * pop)
        if not self.parts["head"].is_empty():
            self.parts["head"].set_r(3*sin(1.8*t))
        if not self.parts["eyes"].is_empty():
            blink = min(1, abs(t % 3.61 - 2.34)*11)
            self.parts["eyes"].set_sz(max(.045, blink))
            lids = self.parts["eyelids"]
            if not lids.is_empty():
                lids.show() if blink < .35 else lids.hide()
        for side in (-1, 1):
            for part, angle in (("arm", 10), ("foot", -4)):
                limb = self.parts[f"{part}{side}"]
                if not limb.is_empty():
                    limb.set_p(side*angle*sin(3*t))

    def close(self):
        if self.stage:
            self.stage.remove_node()
            self.stage = self.model = self.parts = None

    def back(self):
        self.close()
        self.game.menus.show("MENU")

    def start(self):
        self.game.settings["selected_character"] = self.character.name
        save(self.game.settings_path, self.game.settings)
        self.character.apply_to_player(self.game.player)
        self.game.play(arrival=True, level=self.level)

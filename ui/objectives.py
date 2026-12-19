"""Floor 1 objectives use the same station and delivery checks as the round."""

from math import sin

from panda3d.core import LineSegs, TextNode

from ui.hud import card
from ui.menus import BONE, GOLD

SAGE = (0.57, 0.77, 0.61, 1)


class Objectives:
    def __init__(self, game):
        self.game = game
        self.root = game.hud.live.attach_new_node("objectives")
        self.root.set_pos(-game.get_aspect_ratio() + 0.055, 0, 0.946)
        self.root.set_depth_write(False)
        self.root.set_depth_test(False)
        self.background = card(self.root, "paper", (0, 1, -1, 0), (0.027, 0.024, 0.039, 0.60))
        self.title = game.menus.text(self.root, "", 0.039, -0.061, 0.045, GOLD)
        self.hint = game.menus.text(self.root, "", 0, -0.058, 0.034, BONE, align=TextNode.A_right)
        self.badge = game.menus.text(self.root, "", .386, -.058, .028, SAGE)
        self.list = self.root.attach_new_node("checklist")
        self.rows = {}
        self.tasks = game.round.tasks
        self.stations = sorted(self.tasks.anchors, key=lambda a: ("T2", "T1", "T3").index(a["id"]))
        for key in ["exit", *(a["id"] for a in self.stations), "gift", "pages"]:
            line = self.list.attach_new_node(key)
            square = LineSegs()
            square.set_color(*GOLD)
            square.move_to(0, 0, 0)
            for x, z in ((0.026, 0), (0.026, 0.026), (0, 0.026), (0, 0)):
                square.draw_to(x, 0, z)
            line.attach_new_node(square.create())
            tick = LineSegs()
            tick.set_color(*SAGE)
            tick.set_thickness(2)
            tick.move_to(0.003, 0, 0.014)
            tick.draw_to(0.012, 0, 0.004)
            tick.draw_to(0.031, 0, 0.031)
            label = game.menus.text(line, "", 0.049, 0, 0.039)
            self.rows[key] = line, label, line.attach_new_node(tick.create())
        self.divider = card(self.list, "bonus-rule", (0.038, 0.80, 0, 0.003), (0.84, 0.69, 0.43, 0.5))
        self.reset()

    def reset(self):
        self.tasks = self.game.round.tasks
        self.stations = sorted(self.tasks.anchors, key=lambda a:a["id"]) if self.tasks.outdoors else sorted(
            self.tasks.anchors, key=lambda a: ("T2","T1","T3").index(a["id"]))
        character = self.game.player.character
        self.badge.node().set_text(f"{character.name}  \u2022  {character.role}".upper())
        self.expanded = True
        self.previous = None
        self.update()

    def toggle(self):
        self.expanded = not self.expanded
        self.update()

    def row(self, key, text, z, done=False):
        line, label, check = self.rows[key]
        line.set_pos(0.04, 0, z)
        label.node().set_text(text)
        label.node().set_text_color(*(SAGE if done else BONE))
        check.show() if done else check.hide()

    def update(self):
        r = self.game.round
        t = self.tasks
        gift = r.gift
        aspect = self.game.get_aspect_ratio()
        steps = tuple(t.steps(a["id"]) for a in self.stations)
        recovered = r.gift_recovered if t.basement else gift.recovered(self.game.player)
        if t.unlocked and self.expanded:
            pulse = 0.5 + 0.5 * sin(r.elapsed * 4.6)
            self.rows["exit"][1].set_color_scale(1, 0.28 + 0.58 * pulse, 0.30 + 0.26 * pulse, 1)
        ledger = getattr(self.game, "ledger", None)
        found = len(ledger.found) if ledger else 0
        safe = ledger and ledger.protected
        state = (self.expanded, aspect, steps, len(t.done), t.unlocked, gift.carried, recovered,
                 found, safe, r.gift_recovered)
        if state == self.previous:
            return
        self.previous = state
        self.root.set_x(-aspect + 0.055)
        self.title.node().set_text(f"OBJECTIVES   {len(t.done)}/{len(self.stations)}")
        self.hint.node().set_text("[TAB]  Hide" if self.expanded else "[TAB]")
        self.hint.set_x(0.87 if self.expanded else 0.78)
        if not self.expanded:
            self.background.set_scale(0.82, 1, 0.094)
            self.list.hide()
            return
        self.list.show()
        z = -0.139
        self.rows["exit"][0].hide()
        if t.unlocked:
            self.rows["exit"][0].show()
            self.row("exit", "Return to the south lift" if t.basement else "Escape through the north gate" if t.outdoors else "Lure Santa [Q]   /   Foyer door", z)
            z -= 0.064
        for a, count in zip(self.stations, steps):
            done = a["id"] in t.done
            progress = f"  ({count}/3)" if count and not done else ""
            self.row(a["id"], f'{a["area"]} \u2014 {a["name"]}{progress}', z, done)
            z -= 0.064
        self.divider.set_z(z + 0.029)
        text = "Bonus: Deliver Cursed Gift to Foyer"
        if recovered:
            text = "Bonus: Cursed Gift Recovered"
        elif gift.carried:
            text = "Bonus: Gift carried \u2014 bring to Foyer"
        if t.outdoors:
            recovered = r.gift_recovered or gift.carried or recovered
            text = "Cursed gift secured" if recovered else "Bonus: Gift at NW sleigh"
        if t.basement:
            text, recovered = "South lift   /   Four friends inside", t.unlocked
        self.row("gift", text, z - 0.034, recovered)
        bonus = f"[N] {found}/5" + ("   Rescue ready" if safe else " pages")
        guide = "[B] Guide   /   Steam stuns Santa" if t.basement else f"[B] Follow memory     {bonus}"
        self.row("pages", guide,
                 z - .098, found == 5)
        self.background.set_scale(0.91, 1, 0.14 - z)

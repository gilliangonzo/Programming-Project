"""In-world evidence and the last walk out of the estate."""

from math import dist, sin

from panda3d.core import TextNode, Vec3

from entities.characters import missing_friends
from graphics.geometry import box_mesh
from graphics.starling import spark
from systems.guide import Guide
from systems.navigation import clear_view
from ui.hud import card
from ui.menus import BONE, GOLD
from world.dressing import coal, cream

PAGES = (
    (1, (14,.55,1.02), "9:04 PM   /   By the door",
     "Four coats. Five hooks. One already had your name on it.\nHit him with an ornament to stun him. A miss draws him to the sound."),
    (1, (4,14.75,1.17), "9:12 PM   /   Under the table",
     "He passed so close I could count the bells on his belt.\nHe only turned when I switched the light back on."),
    (1, (22,28,1.17), "9:21 PM   /   The relay",
     "We powered one circuit. The bolt stayed shut.\nAll three have to be live at once."),
    (2, (-8,3.5,1.02), "9:33 PM   /   The grounds",
     "I heard our voices on the gate intercom before we spoke.\nSomeone has been recording us."),
    (2, (-26,-10,1.02), "9:41 PM   /   Torn from the maintenance log",
     "The gate switch locks from inside the cellar.\nThe old coal lift still works. Five people can raise it."),
)


class Ledger:
    def __init__(self, g):
        self.game = g
        self.opened = False
        self.guide = Guide(g)
        self.marks = {}
        self.checkpoint = (frozenset(), False)
        self.found = set()
        self.spent = False
        for level, pos, title, body in PAGES:
            floor = g.house if level == 1 else g.yard
            paper = floor.root.attach_new_node("ledger-page")
            paper.set_pos(*pos)
            paper.set_h(13)
            if level == 2:
                box_mesh(paper, "desk", (0,0,-.5), (.92,.64,1), floor.surfaces["wood"])
                floor.collision.add_box((*pos[:2],.5),(.92,.64,1))
            box_mesh(paper, "evidence", (0,0,0), (.35,.43,.012), cream)
            for i in range(7):
                box_mesh(paper,"ink",(-.02,.13-i*.042,.007),(.21+.04*sin(i),.008,.002),coal)
            paper.flatten_strong()
            mark = spark(paper)
            mark.set_pos(0, 0, .085)
            mark.set_scale(.29)
            self.marks[pos] = mark
        menu = g.menus
        self.panel = menu.page("NOTE")
        card(self.panel, "paper", (-1.4,1.4,-.48,.48), (.135,.086,.043,.975))
        self.title = menu.text(self.panel,"",0,.24,.08,GOLD,1,TextNode.A_center)
        self.body = menu.text(self.panel,"",0,.04,.062,BONE,1,TextNode.A_center)
        self.signature = menu.text(self.panel,"",0,-.215,.046,GOLD,align=TextNode.A_center)
        menu.text(self.panel,"[E]   CLOSE",0,-.38,.04,BONE,align=TextNode.A_center)

    @property
    def protected(self):
        return len(self.found) >= 3 and not self.spent

    def reset(self, level):
        if level == 1:
            self.checkpoint = (frozenset(), False)
        saved, self.spent = self.checkpoint
        self.found = set(saved)
        self.guide.reset()
        for pos, mark in self.marks.items():
            mark.hide() if pos in self.found else mark.show()

    def missing(self):
        return [pos for level, pos, _, _ in PAGES if level == self.game.level and pos not in self.found]

    def nearby(self):
        g = self.game
        eye = g.player.view.get_pos(g.floor.root)
        return next((page for page in PAGES if page[0] == g.level and dist(eye,page[1]) < 1.65
                     and clear_view(g.floor.collision.bounds,eye,page[1])), None)

    def toggle(self):
        g = self.game
        if self.opened:
            self.opened = False
            g.round.freeze(False)
            g.transition("PLAYING")
            g.block_e = True
        elif g.state == "PLAYING" and not g.round.tasks.active:
            page = self.nearby()
            if page:
                self.opened = True
                pos = page[1]
                if pos not in self.found:
                    self.found.add(pos)
                    self.marks[pos].hide()
                    self.guide.dismiss()
                    self.guide.burst.start(Vec3(*pos))
                    g.round.audio.play("paper_call", pitch=1 + .08*len(self.found))
                    g.player.charge = min(1, g.player.charge + .25)
                    g.player.stamina = 1
                    g.player.exhausted = False
                    self.guide.tell("Three memories restored. You can evade one grab."
                                    if len(self.found) == 3 else "Stamina restored   /   +25% battery")
                    g.hud.objectives.update()
                name = (*missing_friends(g.player.character.name), "Groundskeeper")[PAGES.index(page)]
                self.signature.node().set_text(f"{name}     /     {len(self.found)} of 5 memories recovered")
                self.title.node().set_text(page[2])
                self.body.node().set_text(page[3])
                g.round.freeze(True)
                g.transition("NOTE")

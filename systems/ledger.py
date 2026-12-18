"""In-world evidence and the last walk out of the estate."""

from math import dist, sin
from panda3d.core import TextNode, Vec3

from entities.player import smooth
from graphics.geometry import box_mesh
from systems.navigation import clear_view
from ui.hud import card
from ui.menus import BONE, GOLD
from world.dressing import cream, coal

PAGES = (
    (1, (14,.55,1.02), "December 3, 1984",
     "Arthur Vance, caretaker and toymaker, has the only keys.\nThe children call him The Yob. He keeps a list of guests."),
    (1, (4,14.75,1.17), "December 12, 1984",
     "We cut the power. The deadbolt stayed shut.\nThe release needs all three circuits live at once."),
    (1, (22,28,1.17), "December 19, 1984",
     "The gingerbread figures wear our guests' name tags.\nArthur calls them living ornaments. One asked for its coat."),
    (2, (-8,3.5,1.02), "Groundsman's log",
     "The crank is chained up in the west shed.\nPrime the east generator UP, DOWN, UP. Then try the north winch."),
    (2, (-26,-10,1.02), "December 24, 1984",
     "The brass key and the missing names are inside the gift.\nTake them through the gate. Someone has to tell the families."),
)


class Ledger:
    def __init__(self, g):
        self.game = g
        self.opened = False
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
        menu = g.menus
        self.panel = menu.page("NOTE")
        card(self.panel, "paper", (-1.4,1.4,-.48,.48), (.135,.086,.043,.975))
        self.title = menu.text(self.panel,"",0,.24,.08,GOLD,1,TextNode.A_center)
        self.body = menu.text(self.panel,"",0,.01,.061,BONE,1,TextNode.A_center)
        menu.text(self.panel,"[E]   CLOSE",0,-.35,.042,GOLD,align=TextNode.A_center)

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
                self.title.node().set_text(page[2])
                self.body.node().set_text(page[3])
                g.round.freeze(True)
                g.transition("NOTE")


class Ending:
    def __init__(self, game):
        self.game = game
        self.active = False

    def start(self):
        g = self.game
        self.active = True
        self.elapsed = 0
        g.round.audio.stop()
        g.round.audio.play("gate_grind")
        g.round.audio.play("night_wind")
        g.round.yob.visual and g.round.yob.visual.freeze(True)
        for enemy in g.round.active:
            enemy.node.hide()
        g.transition("ENDING")
        self.update(0)

    def update(self, dt):
        g = self.game
        self.elapsed += dt
        t = self.elapsed
        if t >= 7 - 1e-8:
            self.stop()
            g.round.result(True)
            return
        g.yard.exit_panel.set_y(1.45 + 3.25*smooth(t/2.7))
        g.camera.set_pos(g.render,-33.4-8.4*smooth(t/6.8),2,1.64+.04*sin(5*t))
        g.camera.set_hpr(g.render,-90,3,0)
        g.yard.snow.set_pos(g.camera.get_pos(g.render))
        g.yard.update(g.yard.time+t)
        true = g.round.gift_recovered
        zoom = smooth((t-3.3)/1.6) if true else 0
        g.camLens.set_fov(67-54*zoom)
        g.yard.fog.set_exp_density(.025-.011*zoom)
        if true and t>3.6:
            g.yard.watcher.show()
        line = ("The brass key opened the ledger. Every missing name was there."
                if true else "The gate opened. The names stayed inside.")
        if t>3.65:
            line = ("Under December 1984, in fresh ink: " + g.player.character.name + "."
                    if true else "Next December, Vance will start the collection again.")
        g.menus.caption(line, smooth(t/.38)*(1-smooth((t-6.53)/.47)))
        g.menus.veil.set_color(0,0,0,smooth((t-6.3)/.7))

    def stop(self):
        if self.active:
            g = self.game
            self.active = False
            g.yard.watcher.hide()
            g.camera.clear_transform()
            g.camLens.set_fov(g.player.fov)

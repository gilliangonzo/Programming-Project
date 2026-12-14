from direct.gui.DirectGui import DirectButton

from ui.hud import Hud, card


class RoundUI:
    def __init__(self, base, restart):
        self.prompt = Hud.label(base.hud.live, "", (0, 0, -.63), .041)
        self.bar = card(base.hud.live, "hold", (0, .46, -.686, -.679), (.97, .76, .45, .9))
        self.bar.set_x(-.23)
        self.screen = base.aspect2d.attach_new_node("round-result")
        self.screen.set_bin("fixed", 30)
        self.back = card(self.screen, "fade", (-5, 5, -1, 1), (.01, .012, .02, .9))
        self.title = Hud.label(self.screen, "", (0, 0, .16), .104)
        self.button = DirectButton(parent=self.screen, command=restart, text="Restart",
                                   pos=(0, 0, -.23), scale=.06, relief=1,
                                   frameColor=(.75, .69, .58, 1), pad=(.65, .25))
        self.screen.hide()

    def update(self, tasks):
        self.prompt.node().set_text(tasks.prompt)
        self.bar.set_sx(tasks.progress / 3)
        if tasks.progress:
            self.bar.show()
        else:
            self.bar.hide()

    def finish(self, won, elapsed):
        self.screen.show()
        self.title.node().set_text(f"Escaped\n{int(elapsed//60):02}:{int(elapsed%60):02}" if won else "Game Over")
        self.button["text"] = "Play Again" if won else "Restart   [R]"
        self.fade(0 if won else 1)

    def fade(self, flash):
        self.back.set_color(.012 + .56*flash, .014 + .12*flash, .02 + .08*flash, .91-.38*flash)

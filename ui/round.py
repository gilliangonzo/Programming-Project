from ui.hud import Hud, card


class RoundUI:
    def __init__(self, base):
        self.prompt = Hud.label(base.hud.live, "", (0, 0, -0.63), 0.041)
        self.bar = card(base.hud.live, "hold", (0, 0.46, -0.686, -0.679), (0.97, 0.76, 0.45, 0.9))
        self.bar.set_x(-0.23)

    def update(self, tasks, wire=0):
        if self.prompt.node().get_text() != tasks.prompt:
            self.prompt.node().set_text(tasks.prompt)
        self.bar.set_sx(wire / 1.2 if wire else tasks.progress / 3)
        if tasks.progress or wire:
            self.bar.show()
        else:
            self.bar.hide()

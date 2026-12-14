from panda3d.core import CardMaker, TextNode, TransparencyAttrib

from graphics.textures import vignette_texture


def card(parent, name, frame, color):
    maker = CardMaker(name)
    maker.set_frame(*frame)
    path = parent.attach_new_node(maker.generate())
    path.set_color(*color)
    path.set_transparency(TransparencyAttrib.M_alpha)
    return path


class Hud:
    def __init__(self, base):
        shade = card(base.render2d, "vignette", (-1, 1, -1, 1), (1, 1, 1, 1))
        self.shade = shade
        shade.set_color(0, 0, 0, 1)
        shade.set_texture(vignette_texture())
        shade.set_bin("fixed", -10)
        shade.set_depth_test(False)
        shade.set_depth_write(False)

        self.live = base.aspect2d.attach_new_node("hud")
        self.live.set_bin("fixed", 10)
        self.dot = card(
            self.live, "crosshair", (-0.0026, 0.0026, -0.0026, 0.0026), (0.91, 0.89, 0.84, 0.78)
        )
        self.meter = self.live.attach_new_node("meter")
        self.alpha = 0
        card(self.meter, "stamina-track", (-0.17, 0.17, -0.888, -0.880), (0.71, 0.74, 0.76, 0.18))
        self.stamina = card(
            self.meter, "stamina-fill", (0, 0.34, -0.888, -0.880), (0.81, 0.78, 0.67, 0.8)
        )
        self.stamina.set_x(-0.17)
        self.hidden = self.label(self.live, "HIDDEN", (0, 0, -0.843), 0.034)
        self.count = self.label(self.live, "", (0, 0, -0.937), 0.034)
        self.notice = self.label(self.live, "", (0, 0, 0.57), 0.039)
        self.pause = self.label(
            base.aspect2d,
            "PAUSED\n\nRestore the breaker, oven and tree. Return to the front door.\n\nWASD   Move     Shift   Sprint     Ctrl   Crouch     F   Light\nHold E   Work     E   Collect     Q or RMB   Throw\nCrouch in a wardrobe or under a table with your light off.\n\nEsc or click to resume",
            (0, 0, 0.24),
            0.044,
        )
        self.pause.set_bin("fixed", 11)
        self.set_paused(False)
        self.update(1, False)

    @staticmethod
    def label(parent, text, position, scale):
        node = TextNode(text)
        node.set_text(text)
        node.set_align(TextNode.A_center)
        node.set_text_color(0.82, 0.86, 0.81, 0.85)
        path = parent.attach_new_node(node)
        path.set_pos(*position)
        path.set_scale(scale)
        return path

    def set_paused(self, paused):
        self.pause.show() if paused else self.pause.hide()
        self.live.hide() if paused else self.live.show()

    def update(self, stamina, hidden):
        self.alpha = min(1, self.alpha + 0.1) if stamina < 1 else max(0, self.alpha - 0.06)
        self.meter.set_color_scale(1, 1, 1, self.alpha)
        self.stamina.set_sx(max(0.001, stamina))
        self.hidden.show() if hidden else self.hidden.hide()

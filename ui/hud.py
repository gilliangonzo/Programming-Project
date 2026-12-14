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
        shade.set_texture(vignette_texture())
        shade.set_bin("fixed", -10)
        shade.set_depth_test(False)
        shade.set_depth_write(False)

        self.live = base.aspect2d.attach_new_node("hud")
        self.live.set_bin("fixed", 10)
        card(self.live, "crosshair", (-.0026, .0026, -.0026, .0026), (.91, .89, .84, .78))
        card(self.live, "stamina-track", (-.17, .17, -.888, -.880), (.71, .74, .76, .18))
        self.stamina = card(self.live, "stamina-fill", (0, .34, -.888, -.880), (.81, .78, .67, .8))
        self.stamina.set_x(-.17)
        self.hidden = self.label(self.live, "HIDDEN", (0, 0, -.843), .034)
        self.lighting = base.lighting
        self.light_label = self.label(self.live, "", (0, 0, -.94), .026)
        self.last_light = None
        self.pause = self.label(base.aspect2d, "PAUSED\nEsc or click to resume", (0, 0, .02), .048)
        self.pause.set_bin("fixed", 11)
        self.set_paused(False)
        self.update(1, False)

    @staticmethod
    def label(parent, text, position, scale):
        node = TextNode(text)
        node.set_text(text)
        node.set_align(TextNode.A_center)
        node.set_text_color(.82, .86, .81, .85)
        path = parent.attach_new_node(node)
        path.set_pos(*position)
        path.set_scale(scale)
        return path

    def set_paused(self, paused):
        self.pause.show() if paused else self.pause.hide()
        self.live.hide() if paused else self.live.show()

    def update(self, stamina, hidden):
        if self.last_light != self.lighting.flashlight_on:
            self.last_light = self.lighting.flashlight_on
            self.light_label.node().set_text("LIGHT: ON" if self.last_light else "LIGHT: OFF")
        self.stamina.set_sx(max(.001, stamina))
        self.hidden.show() if hidden else self.hidden.hide()

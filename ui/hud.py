from math import ceil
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
        self.clock = base.clock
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
        self.player = base.player
        self.alpha = 0
        card(self.meter, "stamina-track", (-0.17, 0.17, -0.888, -0.880), (0.71, 0.74, 0.76, 0.18))
        self.stamina = card(
            self.meter, "stamina-fill", (0, 0.34, -0.888, -0.880), (0.81, 0.78, 0.67, 0.8)
        )
        self.charge = card(self.live, "charge", (0, .34, -.905, -.899), (.95, .68, .32, .77))
        self.charge.set_x(-.17)
        self.stamina.set_x(-0.17)
        self.hidden = self.live.attach_new_node("cover-status")
        card(
            self.hidden,
            "cover-background",
            (-0.102, 0.102, -0.854, -0.805),
            (0.025, 0.065, 0.055, 0.81),
        )
        self.cover_label = self.label(self.hidden, "HIDDEN", (0, 0, -0.841), 0.034)
        self.frost = card(self.hidden, "snow fringe", (-1,1,-1,2.3), (.54,.78,1,.49))
        self.frost.set_texture(vignette_texture())
        self.frost.set_bin("fixed", -8)
        self.frost.set_depth_write(False)
        self.frost.set_depth_test(False)
        self.count = self.label(self.live, "", (0, 0, -0.937), 0.034)
        self.notice = self.label(self.live, "", (0, 0, 0.57), 0.039)
        self.ability = self.live.attach_new_node("class-ability")
        self.ability.set_pos(-base.get_aspect_ratio() + .43, 0, -.839)
        card(self.ability, "velvet", (-.37, .37, -.055, .051), (.028, .013, .021, .82))
        self.fill = card(self.ability, "gold", (0, .74, -.056, -.048), (.92, .68, .31, .94))
        self.fill.set_x(-.37)
        self.status = self.label(self.ability, "", (0, 0, -.012), .038)
        self.toast = self.label(self.ability, "", (0, 0, .09), .034)
        self.flash = card(self.live, "burst", (-3, 3, -1, 1), (1, 1, 1, .19))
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

    def update(self, stamina, hidden):
        p = self.player
        remaining = ceil(p.cooldown)
        state = f"{remaining}s" if remaining else "READY"
        if p.power_pitch:
            state = "ARMED" + (f" / {remaining}s" if remaining else "")
        self.status.node().set_text(f"[V]  {p.character.ability_name}  \u2022  {state}")
        self.toast.node().set_text(p.toast if p.toast_time else "")
        self.fill.set_sx(max(.001, 1 - p.cooldown / p.character.ability_cooldown))
        self.flash.show() if p.flash else self.flash.hide()
        self.flash.set_alpha_scale((p.flash / .3) ** 2)
        dt = min(.1,self.clock.get_dt())
        self.alpha = min(1, self.alpha + 6*dt) if stamina < 1 else max(0, self.alpha - 3.6*dt)
        self.charge.show() if p.charge<.998 else self.charge.hide()
        self.meter.set_color_scale(1, 1, 1, self.alpha)
        self.stamina.set_color_scale(
            1, 1 - 0.32 * self.player.effort, 1 - 0.48 * self.player.effort, 1
        )
        self.charge.set_sx(max(.001, self.player.charge))
        self.stamina.set_sx(max(0.001, stamina))
        self.hidden.show() if hidden else self.hidden.hide()
        if hidden and p.pocket:
            self.frost.set_sx(self.live.get_parent().get_sx() ** -1)
            self.frost.show()
            self.cover_label.node().set_text_color(.59,.87,1,1)
        else:
            self.frost.hide()
            self.cover_label.node().set_text_color(.82,.86,.81,.85)

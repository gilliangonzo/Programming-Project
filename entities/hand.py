from math import cos, exp, pi, sin

from panda3d.core import BitMask32, Vec2

from graphics.geometry import box_mesh, oval, surface, turn


class Hand:
    def __init__(self, player, floor):
        self.node = player.view.attach_new_node("right hand")
        self.node.hide(BitMask32.bit(2))
        metal = surface(
            "Enamel", (0.044, 0.048, 0.044), 0.31, metallic=0.55, emission=(0.004, 0.005, 0.007)
        )
        brass = surface(
            "Brass", (0.43, 0.22, 0.048), 0.29, metallic=0.63, emission=(0.028, 0.015, 0.005)
        )
        self.sleeve = surface("Sleeve", (1, 1, 1), .97)
        self.skin = surface("Hand", (1, 1, 1), .72)
        if not floor.place_model("flashlight", 0, 0, 0, parent=self.node):
            body = self.node.attach_new_node("torch")
            body.set_p(-90)
            turn(
                body,
                (0, 0, 0),
                [
                    (-0.13, 0),
                    (-0.13, 0.026),
                    (0.028, 0.026),
                    (0.068, 0.047),
                    (0.113, 0.047),
                    (0.113, 0),
                ],
                metal,
                20,
            )
            for i in range(8):
                z = 0.049 + i * 0.009
                r = min(0.049, 0.04 + 0.003 * i)
                turn(
                    body,
                    (0, 0, z),
                    [(0, r - 0.004), (0.002, r), (0.005, r), (0.006, r - 0.004)],
                    brass if i in (1, 6) else metal,
                    20,
                )
            box_mesh(self.node, "switch", (0, 0.008, 0.027), (0.023, 0.036, 0.009), brass)
        oval(self.node, (0.018, -0.062, -0.06), (0.051, 0.068, 0.078), self.sleeve)
        oval(self.node, (0.009, -0.06, -0.026), (.046, .064, .052), self.skin)
        for i in range(4):
            oval(self.node, (-0.019, -0.026 - i * 0.022, -0.009), (0.022, 0.014, 0.027), self.skin)
        oval(self.node, (0.024, -0.044, 0.016), (0.021, 0.043, 0.019), self.skin)
        self.node.flatten_strong()
        self.indoor = self.node.attach_new_node("indoor")
        for child in self.node.get_children():
            if child != self.indoor:
                child.reparent_to(self.indoor)
        self.outdoor = self.node.attach_new_node("outdoor")
        self.outdoor.hide()
        from graphics.frost import finish
        from graphics.geometry import smooth_oval
        shell = self.outdoor.attach_new_node("anodized")
        shell.set_p(-90)
        graphite = surface("graphite",(.074,.084,.103),.34,metallic=.74,emission=(.008,.009,.014))
        leather = surface("leather",(.049,.036,.031),.77,emission=(.009,.006,.005))
        turn(shell,(0,0,0),[(-.132,0),(-.132,.022),(-.126,.027),(-.11,.027),
            (-.106,.024),(.02,.024),(.05,.041),(.107,.042),(.112,.039),
            (.112,.034),(.093,.034),(.093,0)],graphite,64)
        grip = turn(shell,(0,0,0),[(-.108,.026),(.023,.026)],finish("grip"),64)
        from panda3d.core import GeomVertexRewriter
        uv = GeomVertexRewriter(grip.node().modify_geom(0).modify_vertex_data(),"texcoord")
        while not uv.is_at_end():
            u,v = uv.get_data2()
            uv.set_data2(u*2,v*12)
        for z in (-.098,-.089,-.019,-.01,.005,.017,.028):
            turn(shell,(0,0,z),[(0,.025),(.001,.027),(.004,.027),(.005,.025)],graphite,48)
        smooth_oval(self.outdoor,(0,.003,.027),(.013,.016,.005),graphite,24)
        for z,r in ((.031,.031),(.036,.034),(.041,.037)):
            turn(shell,(0,0,z),[(0,r),(.0008,r+.001),(.002,r+.001)],finish("iron"),56)
        for i in range(6):
            turn(shell,(0,0,.048+i*.01),[(0,.04),(.002,.044),(.005,.044),(.007,.04)],
                 brass if i==4 else graphite,56)
        turn(shell,(0,0,.108),[(0,.033),(.002,.035),(.003,.033)],
             surface("glass",(.29,.45,.54),.11,emission=(.23,.32,.42)),64)
        smooth_oval(self.outdoor,(.02,-.084,-.068),(.052,.072,.065),self.sleeve,28)
        smooth_oval(self.outdoor,(.013,-.061,-.032),(.043,.06,.046),leather,28)
        for i in range(4):
            smooth_oval(self.outdoor,(-.021,-.029-i*.021,-.014-i*.002),
                        (.019,.014,.026),leather,24).set_r(-19)
        smooth_oval(self.outdoor,(.021,-.047,.012),(.019,.044,.018),leather,26).set_r(21)
        self.outdoor.flatten_strong()
        self.reset()

    def tint(self, character):
        self.skin[0].set_base_color((*character.skin_color, 1))
        self.sleeve[0].set_base_color((*character.primary_color, 1))

    def reset(self):
        self.offset = Vec2(0)
        self.velocity = Vec2(0)
        self.phase = 0
        self.node.set_pos_hpr(0.132, 0.34, -0.114, 9, 4, 0)

    def update(self, dt, player, strafe, sprint, lens, *, chased=False):
        self.phase += pi * player.distance / 0.78
        bob = player.motion * (0.16 if player.slide or player.vault else 1)
        self.velocity -= (self.offset * 125 + self.velocity * 19) * dt
        self.offset += self.velocity * dt
        self.node.set_pos(
            0.132 + 0.011 * sin(self.phase) * bob,
            0.34,
            -0.114
            - 0.053 * player.heave
            - 0.008 * player.effort
            + 0.012 * cos(2 * self.phase) * bob,
        )
        self.node.set_hpr(9 + self.offset.x, 4 + self.offset.y, 2 * sin(self.phase) * bob)
        view = player.view
        view.set_z(player.eye + 0.021 * cos(2 * self.phase) * bob)
        ease = 1 - exp(-9 * dt)
        roll = player.roll if player.slide else -1.2 * strafe * min(1, bob * 2)
        view.set_r(view.get_r() + ease * (roll - view.get_r()))
        target = player.fov + (-4 if player.crouched else 8 if sprint and player.distance else 0)
        if player.slide:
            target = player.fov + 14
        if chased:
            target += 6
        target += 9 * max(0, (player.burst - 1) * 2.5)
        lens.set_fov(lens.get_hfov() + ease * (target - lens.get_hfov()))

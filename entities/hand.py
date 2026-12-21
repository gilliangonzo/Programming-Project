"""Camera-local flashlight and articulated right hand, dimensions in metres."""
from math import cos, exp, pi, sin, tau

from panda3d.core import (
    BitMask32, ColorBlendAttrib, DepthOffsetAttrib, GeomVertexRewriter,
    TransparencyAttrib, Vec2, Vec3,
)

from entities.characters import _smooth_mesh, _strip
from graphics.atmosphere import soft_card
from graphics.geometry import smooth_oval, surface, turn
from graphics.torch import material


def lathe(root, profile, finish, repeats=1):
    obj = turn(root, (0, 0, 0), profile, finish, 32)
    uv = GeomVertexRewriter(obj.node().modify_geom(0).modify_vertex_data(), "texcoord")
    while not uv.is_at_end():
        u, v = uv.get_data2()
        uv.set_data2(u*repeats, v*repeats*6)
    return obj


def digit(root, path, skin, axis):
    """Sweep tapering pads along the grip; end rings round off the fingertip."""
    points, faces = [], []
    centers = [Vec3(x,y,z)*.001 for x,y,z,r in path]
    for i, center in enumerate(centers):
        direction = (centers[min(i+1,len(path)-1)] - centers[max(0,i-1)]).normalized()
        across = direction.cross(axis).normalized()
        up = direction.cross(across)
        radius = path[i][3]*.001
        for j in range(16):
            a = tau*j/16
            points.append(center + (across*cos(a) + up*sin(a))*radius)
        if i:
            _strip(faces, (i-1)*16, i*16, 16)
    return _smooth_mesh(root, "finger", points, faces, skin)


class Hand:
    def __init__(self, player):
        self.node = player.view.attach_new_node("right hand")
        self.node.hide(BitMask32.bit(2))
        # Reserve the near slice for the prop, keeping normal self-occlusion and PBR.
        self.node.set_attrib(DepthOffsetAttrib.make(0, 0, .065))
        self.node.set_bin("fixed", 5)
        self.skin = surface("Hand", (1,1,1), .71)
        self.sleeve = material("weave", "Sleeve")
        self.build_torch()
        self.build_hand()
        self.palm = self.node.attach_new_node("bracing hand")
        self.palm.set_color_scale(.55,.48,.44,1)
        smooth_oval(self.palm,(0,0,0),(.041,.018,.053),self.skin,18)
        for i,h in enumerate((82,102,111,103)):
            x = i*19-29
            digit(self.palm,[(x,0,19,10),(x,2,47,9),(x*1.19,6,h-20,8),
                             (x*1.31,12,h-7,7),(x*1.31,13,h,0)], self.skin,Vec3(0,1,0))
        digit(self.palm,[(24,0,-16,15),(42,2,-2,13),(58,9,13,10),
                         (66,13,29,8),(66,13,35,0)],self.skin,Vec3(0,1,0))
        sleeve = self.palm.attach_new_node("left sleeve")
        sleeve.set_pos(-.004,-.008,-.034)
        sleeve.look_at(-.15,-.28,-.28)
        tube = sleeve.attach_new_node("cuff")
        tube.set_p(-90)
        lathe(tube,[(0,.029),(.01,.035),(.03,.036),(.04,.045),(.07,.047),
                    (.09,.042),(.14,.06),(.36,.07)],self.sleeve,3)
        self.palm.flatten_strong()
        self.reset()

    def build_torch(self):
        metal = material("gunmetal", "Parkerized steel")
        grip = material("knurl", "Diamond grip")
        edge = surface("Satin nickel", (.34,.32,.28), .32, metallic=.83)
        rubber = surface("Rubber", (.017,.019,.021), .69)
        head = self.node.attach_new_node("housing")
        head.set_p(-90)
        lathe(head, [(-.139,0),(-.139,.015),(-.143,.018),(-.143,.023),
                     (-.14,.026),(-.119,.026),(-.115,.023),(.034,.023),
                     (.04,.025),(.069,.038),(.076,.04),(.12,.04),
                     (.125,.037),(.125,.034),(.119,.033)], metal)
        lathe(head, [(-.112,.023),(-.109,.0245),(-.006,.0245),(-.003,.023)], grip, 2)
        lathe(head, [(-.138,.026),(-.136,.027),(-.124,.027),(-.123,.026)], grip, 2)
        for z, r in ((-.142,.021),(-.118,.025),(-.003,.023),(.034,.023),
                     (.074,.039),(.111,.04),(.123,.037)):
            lathe(head, [(z-.001,r), (z,r+.0009), (z+.001,r+.0009), (z+.0016,r)], edge)
        for i in range(4):
            z = .077+i*.006
            lathe(head, [(z,.04),(z+.0015,.042),(z+.003,.042),(z+.004,.04)], metal)
        lathe(head, [(.121,.034),(.117,.032),(.106,.029),(.096,.022),
                     (.09,.013),(.089,.005)], edge)
        self.bulb = surface("Filament", (.64,.55,.36), .24)
        lathe(head, [(.088,.005),(.092,.004),(.093,0)], self.bulb)
        self.glass = surface("Quartz", (.13,.23,.28), .12)
        lens = lathe(head, [(.12,.034),(.121,.028),(.122,.02),(.1226,0)], self.glass)
        lens.set_transparency(TransparencyAttrib.M_alpha)
        lens.set_alpha_scale(.24)
        lens.set_depth_write(False)
        lens.set_bin("fixed", 6)
        smooth_oval(head, (0,-.022,.016), (.012,.003,.016), edge, 24)
        smooth_oval(head, (0,-.023,.016), (.010,.003,.014), rubber, 24)
        head.flatten_strong()
        self.halo = soft_card(self.node, "lens bloom", (1,1,1,1), unlit=True)
        self.halo.set_pos(-.031,.119,.026)
        self.halo.set_scale(.045)
        self.halo.set_depth_test(False)
        self.halo.set_bin("fixed", 7)
        self.halo.set_attrib(ColorBlendAttrib.make(ColorBlendAttrib.M_add,
                             ColorBlendAttrib.O_incoming_alpha, ColorBlendAttrib.O_one))

    def build_hand(self):
        arm = self.node.attach_new_node("grasp")
        arm.set_color_scale(.52,.44,.41,1)
        smooth_oval(arm, (.023,-.051,-.025), (.034,.049,.034), self.skin, 28)
        wrist = arm.attach_new_node("wrist")
        wrist.set_pos(.044,-.082,-.036)
        wrist.look_at(.158,-.24,-.11)
        joint = wrist.attach_new_node("joint")
        joint.set_p(-90)
        lathe(joint, [(-.044,.018),(-.03,.031),(-.014,.032),(.006,.031)], self.skin)
        for i, radius in enumerate((10.8,11.1,10,8.8)):
            y = -18-20*i
            digit(arm, [(27,y,-19,radius),(11,y,-30,radius),(-7,y,-32,radius),
                        (-21,y,-26,radius),(-30,y,-15,radius*.93),(-33,y,-4,radius*.99),
                        (-32,y,6,radius*.84),(-28,y,14-i*2,radius*.85),
                        (-24,y,18-i*2,radius*.56),(-21,y,20-i*2,0)],
                  self.skin, Vec3(0,1,0))
        arm.flatten_strong()
        self.thumb = digit(self.node, [(39,-66,-14,15),(37,-48,2,16),(32,-30,15,14),
                            (24,-15,23,12),(16,-3,29,11),(10,6,33,10),
                            (6,12,33,8),(4,16,32,5),(3,18,31,0)], self.skin, Vec3(1,0,0))
        self.thumb.set_color_scale(.52,.44,.41,1)
        cuff = self.make_cuff(self.node)
        cuff.set_pos(.044,-.082,-.036)
        cuff.look_at(.158,-.24,-.11)

    def make_cuff(self, parent):
        # Batch in wrist space before aiming either sleeve at its elbow.
        cuff = parent.attach_new_node("ribbed cuff")
        cloth = cuff.attach_new_node("cloth")
        cloth.set_p(-90)
        lathe(cloth, [(0,.027),(0,.038),(.004,.043),(.038,.044),
                      (.043,.05),(.055,.055),(.074,.051),(.088,.056),(.21,.063)], self.sleeve, 3)
        for z in (.006,.011,.016,.021,.026,.031,.036):
            lathe(cloth, [(z,.043),(z+.001,.045),(z+.003,.043)], self.sleeve, 3)
        cuff.flatten_strong()
        return cuff

    def cookie_grip(self, parent):
        """Left hand in metres, palm behind the biscuit and thumb crossing its front."""
        hand = parent.attach_new_node("left grip")
        hand.set_scale(1/.215)
        hand.set_pos(-.12,.052,.256)
        hand.set_color_scale(.52,.44,.41,1)
        smooth_oval(hand,(-.018,.004,-.008),(.038,.025,.044),self.skin,24)
        for i,r in enumerate((10,10,9,8)):
            z=24-17*i
            reach=34-3*i
            digit(hand,[(-24,6,z,r),(0,15,z+2,r),(reach-8,13,z,r),
                        (reach+8,3,z-2,r*.91),(reach+10,-12,z-5,r*.84),
                        (reach+6,-21,z-7,r*.73),(reach,-24,z-8,0)],
                  self.skin,Vec3(0,0,1))
        digit(hand,[(-35,0,-24,18),(-32,-18,-12,16),(-25,-31,0,14),
                    (-11,-38,9,12),(4,-39,16,11),(15,-38,21,9),(23,-35,24,0)],
              self.skin,Vec3(0,0,1))
        wrist=hand.attach_new_node("wrist")
        wrist.set_pos(-.032,.002,-.034)
        joint=wrist.attach_new_node("skin")
        joint.set_p(-90)
        lathe(joint,[(-.033,.02),(-.014,.031),(.015,.032),(.04,.031)],self.skin)
        cuff=self.make_cuff(parent)
        cuff.set_scale(1/.215)
        return wrist,cuff

    def tint(self, character):
        self.skin[0].set_base_color((*character.skin_color, 1))
        self.sleeve[0].set_base_color((*character.primary_color, 1))

    def glow(self, rgb, gain):
        self.halo.set_color(*rgb, .068*gain)
        for mat, scale in ((self.bulb, 4), (self.glass, .4)):
            mat[0].set_emission((*(c*gain*scale for c in rgb), 1))

    def reset(self):
        self.brace = 0
        self.palm.hide()
        self.offset = Vec2(0)
        self.velocity = Vec2(0)
        self.phase = self.carry = self.lower = self.press = self.time = self.stress = 0
        self.thumb.set_z(0)
        self.node.set_pos_hpr(.146,.428,-.082,14,6,0)

    def update(self, dt, player, strafe, sprint, lens, *, chased=False):
        self.time += dt
        self.brace = max(0,self.brace-dt)
        # Fast contact, slower release as the panel swings away.
        push = min(1,(.38-self.brace)/.072)*sin(min(1,self.brace/.31)*pi/2)
        self.phase += pi * player.distance / .78
        ease = 1 - exp(-9 * dt)
        self.carry += ease*(float(bool(sprint and player.distance))-self.carry)
        self.lower += ease*(float(player.crouched or player.is_hidden)-self.lower)
        bob = player.motion * (.16 if player.slide or player.vault else 1)
        self.velocity -= (self.offset * 125 + self.velocity * 19) * dt
        self.offset += self.velocity * dt
        self.press = max(0, self.press-dt)
        click = sin(pi*self.press/.16)
        self.thumb.set_z(-.006*click)
        tremor = max(self.stress, 1-player.stamina*4)*sin(self.time*43)
        self.node.set_pos(
            .146 + .009*sin(self.phase)*bob - .022*self.carry,
            .428 - .02*self.carry + .104*push,
            -.082 - .053*player.heave - .008*player.effort - .024*self.lower
            - .016*self.carry + .007*cos(2*self.phase)*bob - .003*click,
        )
        self.node.set_hpr(14 - 12*push + self.offset.x + 18*self.carry + .36*tremor,
                          6 + self.offset.y - 6*self.carry - 2*click + .22*tremor,
                          2*sin(self.phase)*bob - 17*self.carry)
        view = player.view
        if self.brace:
            self.palm.show()
            self.palm.set_pos_hpr(view,-.23+.10*push,.27+.14*push,-.32+.265*push,
                                  -8,24*(1-push),11*push)
        else:
            self.palm.hide()
        view.set_z(player.eye + 0.021 * cos(2 * self.phase) * bob)
        roll = player.roll if player.slide else -1.2 * strafe * min(1, bob * 2) + 1.8*push
        view.set_r(view.get_r() + ease * (roll - view.get_r()))
        target = player.fov + (-4 if player.crouched else 8 if sprint and player.distance else 0)
        if player.slide:
            target = player.fov + 14
        if chased:
            target += 6
        target += 9 * max(0, (player.burst - 1) * 2.5)
        lens.set_fov(lens.get_hfov() + ease * (target - lens.get_hfov()))

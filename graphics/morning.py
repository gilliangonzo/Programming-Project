"""The road outside the estate, revealed in the last shot."""
from math import cos, sin
from random import Random

import numpy as np
from panda3d.core import BitMask32, CardMaker, NodePath

from entities.player import smooth
from graphics.geometry import oval, surface
from graphics.cinema import handheld
from panda3d.core import Vec3
from graphics.starling import folds, spark
from graphics.textures import texture_from_pixels


def horizon():
    z, x = np.mgrid[1:-.18:384j, -1:1:1024j]
    sky = np.empty((*x.shape, 3))
    for i, colors in enumerate(((251, 229, 94, 46), (159, 117, 79, 54), (87, 108, 110, 87))):
        sky[:, :, i] = np.interp(z, (0, .2, .66, 1), colors)
    r = np.hypot((x+.118)*2, z-.108)
    haze = np.exp(-r*4) + .78*np.clip((.077-r)*420, 0, 1)
    sky += haze[:, :, None]*(125, 142, 135)
    sky += np.random.default_rng(24).normal(0, 1.2, (*x.shape, 1))
    return texture_from_pixels("solstice", np.clip(sky, 0, 255).astype("uint8"))


class Road:
    def __init__(self):
        self.root = NodePath("Christmas morning")
        self.root.set_shader_off(10)
        self.root.set_light_off(10)
        self.root.set_fog_off(10)
        self.root.hide(BitMask32.bit(2))
        sky = CardMaker("first light")
        sky.set_frame(-40, 40, -3.6, 20)
        backdrop = self.root.attach_new_node(sky.generate())
        backdrop.set_y(39)
        backdrop.set_texture(horizon())
        snow = CardMaker("blue snow")
        snow.set_frame(-40, 40, -8, 42)
        plane = self.root.attach_new_node(snow.generate())
        plane.set_p(-90)
        plane.set_color(.61, .58, .71, 1)
        rng = Random(84)
        forest = []
        for y, tint in ((34, (.73,.38,.32)), (27, (.46,.25,.28)), (19, (.23,.16,.23)),
                        (12, (.11,.09,.16)), (7, (.055,.05,.11))):
            for side in (-1, 1):
                for i in range(33):
                    x = side*(3.8 + i*.59 + rng.uniform(-.29,.29))
                    depth = y + rng.uniform(-1.3, 1.3)
                    h = rng.uniform(2, 7) * (.63 if y > 30 else 1)
                    for j in range(6):
                        base = j*.137*h
                        width = h*(.18 - j*.023)
                        forest.append((tint, (x-width,depth,base), (x+width,depth,base),
                                       (x,depth,min(h,base+.39*h))))
        folds(self.root, forest).set_two_sided(True)
        # A single lit window at the end of the road, just clear of the group's silhouettes.
        cabin = self.root.attach_new_node("home")
        cabin.set_pos(2.05, 29, 0)
        wall, roof = (.23,.12,.16), (.14,.09,.14)
        folds(cabin, [
            (wall, (-1.6,0,0), (1.6,0,0), (1.6,0,2.4)),
            (wall, (-1.6,0,0), (1.6,0,2.4), (-1.6,0,2.4)),
            (roof, (-1.94,-.04,2.32), (1.94,-.04,2.32), (0,-.04,3.82)),
        ]).set_two_sided(True)
        for x in (-.95,.95):
            pane = CardMaker("window")
            pane.set_frame(x-.29,x+.29,1.05,1.74)
            window = cabin.attach_new_node(pane.generate())
            window.set_y(-.06)
            window.set_color(1,.57,.13,1)
        porch = spark(cabin)
        porch.set_pos(0,-.16,1.96)
        porch.set_scale(1.85)
        lamp = spark(cabin)
        lamp.set_pos(0,-.17,1.96)
        lamp.set_scale(.45)
        lamp.set_color(1,1,.78,1)
        self.walkers = []
        cloth = surface("wool", (.1,.1,.1), .9)
        for i in range(5):
            shadow = oval(self.root,(0,0,.004),(.23,1.65,.003),cloth)
            shadow.set_color(.34,.31,.47,1)
            trail = []
            for step in range(13):
                mark = oval(self.root,(0,0,.006),(.057,.115,.004),cloth,6)
                mark.set_color(.45,.42,.56,1)
                trail.append(mark)
            self.walkers.append((shadow, trail))

    def update(self, g, t):
        if not self.root.get_parent():
            self.root.reparent_to(g.render)
        party = (*g.ending.friends[:2],g.ending.hero,*g.ending.friends[2:])
        # Match the final line with a low tracking insert of all five trails.
        if t < 3.5:
            u = smooth(t/3.5)
            g.camera.set_pos(g.render,-.84+.84*u,2.24+.9*t,1.45+.19*u)
            g.camera.look_at(g.render,Vec3(0,6.1+t,1.14))
            g.camLens.set_fov(69)
        else:
            u = smooth((t-3.5)/4.5)
            g.camera.set_pos(g.render,.37*(1-u),3.6-.61*u,.16+2.66*u)
            g.camera.look_at(g.render,Vec3(0,7.4+5.5*u,.22+.92*u))
            g.camLens.set_fov(64-13*u)
        handheld(g,t,.51 if t<3.5 else 0,mix=1-smooth((t-4)/3))
        for i,(shadow,trail) in enumerate(self.walkers):
            x = (i-2)*.89
            y = 5.7 + t*1.03 + .32*cos(i*4)
            glance = 43*smooth((t-.54)/.71)*(1-smooth((t-2.3)/.62))
            model = g.cast.pose(party[i],self.root,(x,y,0),180,t*.79+.49*i,.64,
                                turn=glance if i==2 else -glance if i==1 else 0)
            model.set_color(.106,.068,.134,1,5)
            shadow.set_pos(x+.16,y-1.52,.005)
            shadow.set_h(6)
            spacing = .54
            for j, mark in enumerate(trail):
                n = int(y/spacing) - j
                mark.set_pos(x + (-.092 if n%2 else .092), n*spacing, .006)

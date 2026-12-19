"""Small line drawings for the title screen, rasterized once at startup."""
import itertools
from math import cos, pi, sin

import numpy as np

from graphics.textures import texture_from_pixels


def icon(name):
    y, x = np.mgrid[1:-1:96j, -1:1:96j]
    distance = np.full_like(x, 4)

    def line(*points):
        for (a, b), (c, d) in itertools.pairwise(points):
            u, v = c-a, d-b
            t = np.clip(((x-a)*u + (y-b)*v) / (u*u + v*v), 0, 1)
            np.minimum(distance, np.hypot(x-a-t*u, y-b-t*v), out=distance)

    def polar(i, radius, count=6):
        angle = 2*pi*i/count
        return radius*sin(angle), radius*cos(angle)

    if name == "snow":
        for i in range(6):
            line((0, 0), polar(i, .95))
            line(polar(i-.36, .78), polar(i, .52), polar(i+.36, .78))
            line(polar(i, .32), polar(i+1, .32))
    elif name == "Play":
        line((-.53, -.74), (-.53, .74), (.74, 0), (-.53, -.74))
    elif name == "How to Play":
        for s in (-1, 1):
            line((0, -.68), (.36*s, -.51), (.85*s, -.51), (.85*s, .67),
                 (.36*s, .67), (0, .51), (0, -.68))
    elif name == "Settings":
        for i, height in enumerate((.31, -.35, .12)):
            a = (i-1)*.62
            line((a, -.76), (a, height-.18))
            line((a, height+.18), (a, .76))
            np.minimum(distance, abs(np.hypot(x-a, y-height)-.18), out=distance)
    elif name == "Quit":
        line((0, .85), (0, .06))
        line(*(polar(i, .71, 60) for i in range(6, 55)))
    elif name == "next":
        line((-.3, .64), (.34, 0), (-.3, -.64))
    pixels = np.full((*x.shape, 4), 255, dtype=np.uint8)
    pixels[:, :, 3] = 255*np.clip((.045 if name == "snow" else .068)*48 - distance*48 + .5, 0, 1)
    return texture_from_pixels(name, pixels)


def ribbon():
    y, x = np.mgrid[-1:1:96j, 0:1:640j]
    pixels = np.empty((*x.shape, 4), dtype=np.uint8)
    noise = np.random.default_rng(1984).normal(0, 4, x.shape)
    velvet = (1-.48*x + .13*np.cos(y*3))[:, :, None]
    pixels[:, :, :3] = np.clip(velvet*(161, 28, 38) + noise[:, :, None], 0, 255)
    pixels[abs(y) > .965, :3] = (214, 127, 82)
    pixels[:, :, 3] = 255*np.clip((.966+.034*abs(y)-x)*640, 0, 1)
    return texture_from_pixels("velvet ribbon", pixels)

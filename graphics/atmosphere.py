"""Small reusable translucent geometry for grounding and cold air."""

from functools import lru_cache
from random import uniform

from panda3d.core import (
    BitMask32,
    CardMaker,
    NodePath,
    PNMImage,
    Texture,
    TransparencyAttrib,
)


@lru_cache(maxsize=1)
def radial_texture():
    size = 32
    image = PNMImage(size, size, 4)
    for x in range(size):
        for y in range(size):
            r2 = ((x + .5) * 2 / size - 1) ** 2 + ((y + .5) * 2 / size - 1) ** 2
            image.set_xel_a(x, y, 1, 1, 1, max(0, 1 - r2) ** 2.4)
    texture = Texture("soft radial alpha")
    texture.load(image)
    return texture


def soft_card(parent, name, color, *, unlit=False):
    card = CardMaker(name)
    card.set_frame(-1, 1, -1, 1)
    node = parent.attach_new_node(card.generate())
    node.set_texture(radial_texture())
    node.set_transparency(TransparencyAttrib.M_alpha)
    node.set_depth_write(False)
    node.set_color(*color)
    node.hide(BitMask32.bit(2))  # Flashlight shadow camera.
    if unlit:
        node.set_shader_off(2)
        node.set_light_off(2)
    return node


def contact_shadow(parent, width, depth):
    node = soft_card(parent, "contact-shadow", (.016, .012, .017, .59), unlit=True)
    node.set_p(-90)
    node.set_scale(width, 1, depth)
    node.set_z(.012)
    return node


class Breath:
    def __init__(self):
        self.root = NodePath("cold-breath")
        self.puffs = [
            soft_card(self.root, "vapor", (.65, .76, .84, .15), unlit=True)
            for _ in range(7)
        ]
        for puff in self.puffs:
            puff.set_billboard_point_eye()
        self.reset()

    def reset(self):
        self.root.detach_node()
        self.age = [1.0] * len(self.puffs)
        self.origins = [None] * len(self.puffs)
        self.index = self.cooldown = 0
        self.previous_eye = None
        for puff in self.puffs:
            puff.hide()

    def update(self, dt, player, floor, camera):
        self.cooldown = max(0, self.cooldown - dt)
        eye = camera.get_pos(floor)
        travel = (eye - self.previous_eye) / dt if self.previous_eye is not None and dt else eye * 0
        self.previous_eye = eye
        travel.z = 0
        if travel.length() > player.SPRINT_SPEED:
            travel = travel.normalized() * player.SPRINT_SPEED
        if (player.sprinting or player.stamina < .34) and not self.cooldown:
            if not self.root.get_parent():
                self.root.reparent_to(floor)
            front = camera.get_quat(floor).get_forward()
            side = camera.get_quat(floor).get_right()
            origin = eye + front * .39 + side * .095
            origin.z -= .21 if player.crouched else .25
            self.age[self.index] = 0
            self.origins[self.index] = (origin, front * .37 + travel * .84, uniform(-.10, .10))
            self.index = (self.index + 1) % len(self.puffs)
            self.cooldown = uniform(.18, .27) if player.sprinting else uniform(.34, .48)
        for i, puff in enumerate(self.puffs):
            if self.age[i] >= .63:
                continue
            self.age[i] += dt
            t = self.age[i] / .63
            if t >= 1:
                puff.hide()
                continue
            origin, velocity, drift = self.origins[i]
            point = origin + velocity * self.age[i]
            point.x += drift * t
            point.z += .10 * t
            puff.set_pos(point)
            puff.set_scale(.06 + .20 * t, 1, .035 + .12 * t)
            puff.set_alpha_scale(min(1, t * 9) * (1 - t) ** 1.7)
            puff.show()

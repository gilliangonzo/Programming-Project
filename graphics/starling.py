"""Memory effects. All moving parts and sparks are built at load time."""
from math import cos, sin

from panda3d.core import (
    BitMask32,
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    Vec3,
)

from graphics.atmosphere import soft_card


def folds(parent, triangles):
    data = GeomVertexData("creases", GeomVertexFormat.get_v3c4(), Geom.UH_static)
    vertices = GeomVertexWriter(data, "vertex")
    colors = GeomVertexWriter(data, "color")
    faces = GeomTriangles(Geom.UH_static)
    for i, (color, *triangle) in enumerate(triangles):
        for point in triangle:
            vertices.add_data3(*point)
            colors.add_data4(*color, 1)
        faces.add_vertices(3*i, 3*i+1, 3*i+2)
    geom = Geom(data)
    geom.add_primitive(faces)
    node = GeomNode("fold")
    node.add_geom(geom)
    return parent.attach_new_node(node)


def spark(parent):
    glow = soft_card(parent, "ember", (1, .67, .2, .87), unlit=True)
    glow.set_billboard_point_eye()
    glow.set_fog_off()
    return glow


class Starburst:
    def __init__(self, parent):
        self.root = parent.attach_new_node("loose sparks")
        self.sparks = [spark(self.root) for _ in range(22)]
        self.root.hide()

    def start(self, origin):
        self.root.set_pos(origin)
        self.root.show()
        self.age = 0

    def update(self, dt):
        if self.root.is_hidden():
            return
        self.age += dt
        t = self.age
        if t >= 1.2:
            self.root.hide()
            return
        for i, mote in enumerate(self.sparks):
            angle = i*2.4 + t
            r = (.32 + .17*(i % 5)) * (1 - (1-t)**3)
            mote.set_pos(Vec3(r*cos(angle), r*sin(angle), (.5 + i%7*.26)*t - .72*t*t))
            mote.set_scale((.12 + .046*cos(13*t+i))*(1-t/1.2))

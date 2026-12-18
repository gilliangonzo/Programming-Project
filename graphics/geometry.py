from itertools import pairwise
from math import cos, sin, tau

from panda3d.core import (
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexArrayFormat,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    InternalName,
    Material,
    TextureStage,
    Vec3,
)

fmt = GeomVertexFormat(GeomVertexFormat.get_v3n3t2())
array = GeomVertexArrayFormat()
array.add_column(InternalName.get_tangent(), 4, Geom.NT_float32, Geom.C_vector)
fmt.add_array(array)
FORMAT = GeomVertexFormat.register_format(fmt)


def stage(name, mode):
    st = TextureStage(name)
    st.set_mode(mode)
    return st


NORMAL = stage("normal", TextureStage.M_normal)
MR = stage("metal-rough", TextureStage.M_selector)


def box_mesh(parent, name, center, size, surface):
    x, y, z = (dimension / 2 for dimension in size)
    faces = (
        ((0, 0, 1), ((-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)), (2 * x, 2 * y)),
        ((0, 0, -1), ((-x, y, -z), (x, y, -z), (x, -y, -z), (-x, -y, -z)), (2 * x, 2 * y)),
        ((0, -1, 0), ((-x, -y, -z), (x, -y, -z), (x, -y, z), (-x, -y, z)), (2 * x, 2 * z)),
        ((0, 1, 0), ((x, y, -z), (-x, y, -z), (-x, y, z), (x, y, z)), (2 * x, 2 * z)),
        ((1, 0, 0), ((x, -y, -z), (x, y, -z), (x, y, z), (x, -y, z)), (2 * y, 2 * z)),
        ((-1, 0, 0), ((-x, y, -z), (-x, -y, -z), (-x, -y, z), (-x, y, z)), (2 * y, 2 * z)),
    )
    data = GeomVertexData(name, FORMAT, Geom.UH_static)
    positions = GeomVertexWriter(data, "vertex")
    normals = GeomVertexWriter(data, "normal")
    uvs = GeomVertexWriter(data, "texcoord")
    tangent = GeomVertexWriter(data, "tangent")
    triangles = GeomTriangles(Geom.UH_static)
    for index, (normal, corners, (u, v)) in enumerate(faces):
        axis = (Vec3(*corners[1]) - Vec3(*corners[0])).normalized()
        if surface[0].get_name() == "wall":
            u, v = u / 4, 1
        elif surface[0].get_name() == "floor":
            u, v = u / 4, v / 4
        for corner, uv in zip(corners, ((0, 0), (u, 0), (u, v), (0, v))):
            tangent.add_data4(*axis, 1)
            positions.add_data3(*corner)
            normals.add_data3(*normal)
            uvs.add_data2(*uv)
        start = index * 4
        triangles.add_vertices(start, start + 1, start + 2)
        triangles.add_vertices(start, start + 2, start + 3)
    return finish(parent, name, center, surface, data, triangles)


def finish(parent, name, center, surface, data, triangles):
    geom = Geom(data)
    geom.add_primitive(triangles)
    node = GeomNode(name)
    node.add_geom(geom)
    path = parent.attach_new_node(node)
    path.set_pos(*center)
    material, texture = surface
    path.set_material(material)
    if isinstance(texture, tuple):
        path.set_texture(texture[0])
        path.set_texture(NORMAL, texture[1])
        path.set_texture(MR, texture[2])
    elif texture is not None:
        path.set_texture(texture)
    return path


def surface(name, color, roughness, *, metallic=0, emission=(0, 0, 0), texture=None):
    material = Material(name)
    material.set_base_color((*color, 1))
    material.set_roughness(roughness)
    material.set_metallic(metallic)
    material.set_emission((*emission, 1))
    return material, texture


def turn(parent, center, profile, mat, n=12, name="turned", *, spherical=False):
    """Revolve (height,radius) pairs. Split rings for sharp shoulders."""
    data = GeomVertexData(name, FORMAT, Geom.UH_static)
    pos, norm, uv, tan = [
        GeomVertexWriter(data, k) for k in ("vertex", "normal", "texcoord", "tangent")
    ]
    tris = GeomTriangles(Geom.UH_static)
    for (a, r), (b, s) in pairwise(profile):
        for i in range(n + 1):
            theta = tau * i / n
            x, y = cos(theta), sin(theta)
            normal = Vec3(x * (b - a), y * (b - a), r - s).normalized()
            j = pos.get_write_row()
            for z, w in ((a, r), (b, s)):
                pos.add_data3(x * w, y * w, z)
                norm.add_data3(Vec3(x * w, y * w, z) if spherical else normal)
                tan.add_data4(-y, x, 0, 1)
                uv.add_data2(i / n, z)
            if i:
                tris.add_vertices(j - 2, j, j + 1)
                tris.add_vertices(j - 2, j + 1, j - 1)
    return finish(parent, name, center, mat, data, tris)


def smooth_oval(parent, center, size, mat, n=16):
    """Use radial normals for close-up portraits, even across latitude seams."""
    rings = max(8, n // 2)
    profile = [(sin(tau * (i / rings - .5) / 2), cos(tau * (i / rings - .5) / 2))
               for i in range(rings + 1)]
    obj = turn(parent, center, profile, mat, n, spherical=True)
    obj.set_scale(*size)
    return obj


def oval(parent, center, size, mat, n=10):
    obj = turn(
        parent, center, [(sin(tau * i / 12), cos(tau * i / 12)) for i in range(-3, 4)], mat, n
    )
    obj.set_scale(*size)
    return obj


def rod(parent, a, b, r, mat, end=None, n=8):
    delta = Vec3(*b) - Vec3(*a)
    length = delta.length()
    tip = r if end is None else end
    obj = turn(parent, a, [(0, 0), (0, r), (length, tip), (length, 0)], mat, n)
    obj.look_at(*b)
    obj.set_p(obj.get_p() - 90)
    return obj

from panda3d.core import (
    Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexFormat,
    GeomVertexWriter, Material,
)


def box_mesh(parent, name, center, size, surface):
    x, y, z = (dimension / 2 for dimension in size)
    faces = (
        ((0, 0, 1), ((-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)), (2*x, 2*y)),
        ((0, 0, -1), ((-x, y, -z), (x, y, -z), (x, -y, -z), (-x, -y, -z)), (2*x, 2*y)),
        ((0, -1, 0), ((-x, -y, -z), (x, -y, -z), (x, -y, z), (-x, -y, z)), (2*x, 2*z)),
        ((0, 1, 0), ((x, y, -z), (-x, y, -z), (-x, y, z), (x, y, z)), (2*x, 2*z)),
        ((1, 0, 0), ((x, -y, -z), (x, y, -z), (x, y, z), (x, -y, z)), (2*y, 2*z)),
        ((-1, 0, 0), ((-x, y, -z), (-x, -y, -z), (-x, -y, z), (-x, y, z)), (2*y, 2*z)),
    )
    data = GeomVertexData(name, GeomVertexFormat.get_v3n3t2(), Geom.UH_static)
    positions = GeomVertexWriter(data, "vertex")
    normals = GeomVertexWriter(data, "normal")
    uvs = GeomVertexWriter(data, "texcoord")
    triangles = GeomTriangles(Geom.UH_static)
    for index, (normal, corners, (u, v)) in enumerate(faces):
        for corner, uv in zip(corners, ((0, 0), (u, 0), (u, v), (0, v))):
            positions.add_data3(*corner)
            normals.add_data3(*normal)
            uvs.add_data2(*uv)
        start = index * 4
        triangles.add_vertices(start, start + 1, start + 2)
        triangles.add_vertices(start, start + 2, start + 3)
    geom = Geom(data)
    geom.add_primitive(triangles)
    node = GeomNode(name)
    node.add_geom(geom)
    path = parent.attach_new_node(node)
    path.set_pos(*center)
    material, texture = surface
    path.set_material(material)
    if texture is not None:
        path.set_texture(texture)
    return path


def surface(name, color, roughness, *, metallic=0, emission=(0, 0, 0), texture=None):
    material = Material(name)
    material.set_base_color((*color, 1))
    material.set_roughness(roughness)
    material.set_metallic(metallic)
    material.set_emission((*emission, 1))
    return material, texture

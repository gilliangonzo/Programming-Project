"""Fit imported modules to the grid while retaining the blueprint's collision."""

from panda3d.core import GeomVertexReader, GeomVertexRewriter, NodePath


def fit_module(model, module, spec):
    # Keep the fitted transform below the placement node so each instance can
    # apply its own position and heading without replacing the import correction.
    template = NodePath(module)
    scale = template.attach_new_node("fitted")
    model.reparent_to(scale)
    bounds = model.get_tight_bounds(scale)
    if bounds is None:
        raise ValueError("model has no geometry")
    low, high = bounds
    if module != "floor" and high.x - low.x < high.y - low.y:
        model.set_h(model.get_h() + 90)
        low, high = model.get_tight_bounds(scale)

    span = high - low
    if min(span) <= 1e-6:
        raise ValueError("module must have nonzero width, depth and height")

    tile = spec["tile_size"]
    if module == "floor":
        width, depth, height = tile, tile, 0.2
    elif module == "wardrobe":
        size = spec["furniture_dimensions"]["wardrobe"]
        width, depth, height = size["width"], size["depth"], size["height"]
    elif module == "table":
        table = spec["furniture_dimensions"]["hiding_table"]
        width, depth, height = table["width"], table["depth"], table["top_height"]
        fit_table_clearance(model, scale, low, high, table["clear_height"] / height)
    else:
        width, depth, height = tile, spec["wall_thickness"], spec["ceiling_height"]

    scale.set_scale(width / span.x, depth / span.y, height / span.z)
    scale.set_pos(
        -(low.x + high.x) * 0.5 * scale.get_sx(),
        -(low.y + high.y) * 0.5 * scale.get_sy(),
        -(high.z if module == "floor" else low.z) * scale.get_sz(),
    )
    return template


def fit_table_clearance(model, reference, low, high, clear_fraction):
    # The four legs are outside the central half of the table's long axis.
    # The lowest vertex in that strip is on the apron, below the tabletop.
    center = (low.x + high.x) / 2
    half_strip = (high.x - low.x) / 4
    apron = high.z
    parts = model.find_all_matches("**/+GeomNode")
    for part in parts:
        matrix = part.get_mat(reference)
        node = part.node()
        for index in range(node.get_num_geoms()):
            reader = GeomVertexReader(node.get_geom(index).get_vertex_data(), "vertex")
            while not reader.is_at_end():
                point = matrix.xform_point(reader.get_data3f())
                if abs(point.x - center) < half_strip:
                    apron = min(apron, point.z)

    if not low.z < apron < high.z:
        raise ValueError("could not identify a clear span under the table apron")

    target = low.z + (high.z - low.z) * clear_fraction
    leg_scale = (target - low.z) / (apron - low.z)
    apron_scale = (high.z - target) / (high.z - apron)
    for part in parts:
        to_reference = part.get_mat(reference)
        from_reference = reference.get_mat(part)
        node = part.node()
        for index in range(node.get_num_geoms()):
            data = node.modify_geom(index).modify_vertex_data()
            vertices = GeomVertexRewriter(data, "vertex")
            while not vertices.is_at_end():
                point = to_reference.xform_point(vertices.get_data3f())
                if point.z < apron:
                    point.z = low.z + (point.z - low.z) * leg_scale
                else:
                    point.z = target + (point.z - apron) * apron_scale
                vertices.set_data3f(from_reference.xform_point(point))

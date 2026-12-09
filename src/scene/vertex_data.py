# Writes a mesh's per-vertex data beside positions and weights: UV maps, colours and attributes

from array import array

# Blender keeps at most this many UV maps on a mesh (uv_layers.new returns None past it)
UV_MAP_LIMIT = 8


def uv_map_name(number):
    """The name of the UV map for UV set ``number`` (from 0): UVMap, UVMap.001, ..."""
    return 'UVMap' if number == 0 else f'UVMap.{number:03d}'


def uv_attribute_name(number):
    """The name of the attribute that holds UV set ``number``, for sets past Blender's UV map limit."""
    return f'flver_uv_{number}'


def add_uv_sets(mesh, uv_sets):
    """
    Write every UV set of a mesh.

    Sets 0 to 7 become UV maps, in set order; later sets become per-vertex
    FLOAT2 attributes, because Blender keeps at most 8 UV maps. Every set
    holds ``(u, 1 - v)``: FLVER counts v down, Blender up. ``v`` is first
    rounded to float32, as SoulsFormats holds it, so ``1 - v`` lands on the
    same float32 value as in tools built on it.

    Parameters
    ----------
    mesh : bpy.types.Mesh
        The mesh, with its vertices and faces.
    uv_sets : list of list of tuple
        Per set, per vertex ``(u, v)`` as decoded.
    """
    loop_vertices = [0] * len(mesh.loops)
    mesh.loops.foreach_get('vertex_index', loop_vertices)
    for number, uv_set in enumerate(uv_sets):
        uv32 = array('f', [c for uv in uv_set for c in uv]).tolist()
        flipped = [(uv32[k], 1.0 - uv32[k + 1]) for k in range(0, len(uv32), 2)]
        if number < UV_MAP_LIMIT:
            layer = mesh.uv_layers.new(name=uv_map_name(number))
            layer.data.foreach_set('uv', [c for i in loop_vertices for c in flipped[i]])
        else:
            attribute = mesh.attributes.new(uv_attribute_name(number), 'FLOAT2', 'POINT')
            attribute.data.foreach_set('vector', [c for uv in flipped for c in uv])


def colour_name(number):
    """The name of the colour attribute for colour set ``number`` (from 0): Color, Color.001, ..."""
    return 'Color' if number == 0 else f'Color.{number:03d}'


def add_colours(mesh, colour_sets):
    """
    Write every colour set of a mesh as a per-vertex FLOAT_COLOR attribute.

    Values are stored as read, with no colour-space change. The first set is
    the active and the render colour.

    Parameters
    ----------
    mesh : bpy.types.Mesh
        The mesh, with its vertices.
    colour_sets : list of list of tuple
        Per set, per vertex ``(r, g, b, a)`` as decoded.
    """
    for number, colour_set in enumerate(colour_sets):
        attribute = mesh.color_attributes.new(colour_name(number), 'FLOAT_COLOR', 'POINT')
        attribute.data.foreach_set('color', [c for colour in colour_set for c in colour])
        if number == 0:
            mesh.color_attributes.active_color = attribute
            mesh.color_attributes.render_color_index = mesh.color_attributes.active_color_index

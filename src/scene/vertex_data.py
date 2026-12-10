# Writes a mesh's per-vertex data beside positions and weights: UV maps, colours, tangents and normal W

from array import array

from mathutils import Vector

from .axes import convert_coordinates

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


def blender_direction(xyz, matrix, z_up, normal=False):
    """
    A FLVER direction (tangent or normal) in Blender's space.

    Parameters
    ----------
    xyz : sequence of float
        The direction in FLVER space (only the first three values are used).
    matrix : mathutils.Matrix or None
        The world matrix of the node a static mesh's vertex sits in, or None.
        A tangent goes through its 3x3, a normal through the inverse transpose
        of it; the result is made unit length unless it is zero.
    z_up : bool
        The Coordinate System option; its axis map only swaps or negates axes.
    normal : bool
        True for a normal.

    Returns
    -------
    tuple of float
    """
    x, y, z = xyz[0], xyz[1], xyz[2]
    if matrix is not None:
        m = matrix.to_3x3()
        if normal:
            m = m.inverted_safe().transposed()
        v = m @ Vector((x, y, z))
        if v.length > 0:
            v.normalize()
        x, y, z = v
    return convert_coordinates(x, y, z, z_up)


def tangent_names(number):
    """The XYZ and W attribute names of tangent set ``number``: flver_tangent(_w), flver_tangent_1(_w), ..."""
    base = 'flver_tangent' if number == 0 else f'flver_tangent_{number}'
    return base, base + '_w'


def add_tangents(mesh, tangent_sets, matrices, z_up):
    """
    Write every tangent set of a mesh as two per-vertex attributes: XYZ
    (FLOAT_VECTOR, in Blender's space) and W (FLOAT, kept as read; under the
    options' mirror W keeps its value, as FbxImporter's Z mirror does).

    Parameters
    ----------
    mesh : bpy.types.Mesh
        The mesh, with its vertices.
    tangent_sets : list of list of tuple
        Per set, per vertex ``(x, y, z, w)`` as decoded.
    matrices : list
        Per vertex, the node matrix of a static mesh's vertex, or None
        (``mesh.node_matrices``).
    z_up : bool
        The Coordinate System option.
    """
    for number, tangents in enumerate(tangent_sets):
        xyz_name, w_name = tangent_names(number)
        xyz = mesh.attributes.new(xyz_name, 'FLOAT_VECTOR', 'POINT')
        xyz.data.foreach_set('vector', [c for t, matrix in zip(tangents, matrices)
                                        for c in blender_direction(t, matrix, z_up)])
        w = mesh.attributes.new(w_name, 'FLOAT', 'POINT')
        w.data.foreach_set('value', [t[3] for t in tangents])


def add_normal_w(mesh, normal_w):
    """
    Write each vertex's normal W, as read, as the INT attribute flver_normal_w.

    Parameters
    ----------
    mesh : bpy.types.Mesh
        The mesh, with its vertices.
    normal_w : list
        Per vertex, the normal W, or None where the layout has no normal.
    """
    if any(w is None for w in normal_w):
        return
    attribute = mesh.attributes.new('flver_normal_w', 'INT', 'POINT')
    attribute.data.foreach_set('value', normal_w)


def set_custom_normals(mesh, normals, matrices, z_up):
    """
    Make the file's vertex normals the mesh's custom normals.

    A static mesh's normal goes through the inverse transpose of its node's
    3x3 world matrix. Each normal is made unit length: the file's are about
    1% off, and Blender 4.2.1 stores a normal that isn't unit length up to
    0.15 off (4.5.0 makes it unit itself). A zero normal keeps Blender's own
    (Blender's rule for a zero custom normal).

    Blender stores custom normals packed, relative to the faces around each
    vertex: most come back within 0.014 of the file's, a few hundred corners
    in about 1.8 million of the test files much further (the same on 4.2.1
    and 4.5.0; cause not known). Packed normals follow an armature's pose;
    Blender 4.5's float ``custom_normal`` attribute is exact but doesn't, and
    Blender 4.2 ignores it.

    Parameters
    ----------
    mesh : bpy.types.Mesh
        The mesh, with its vertices and faces.
    normals : list
        Per vertex, ``(x, y, z)`` as decoded, or None where the layout has no
        normal; then nothing is set.
    matrices : list
        Per vertex, the node matrix of a static mesh's vertex, or None.
    z_up : bool
        The Coordinate System option.
    """
    if any(n is None for n in normals):
        return
    mesh.normals_split_custom_set_from_vertices(
        [Vector(blender_direction(n, matrix, z_up, normal=True)).normalized()
         for n, matrix in zip(normals, matrices)])

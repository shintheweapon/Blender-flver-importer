# The tests' reference: SoulsFormats' reading of each FLVER, as JSON written by tests/oracle (C#).
# The axis maps and the degenerate-triangle rule are written out here, apart from the add-on's code,
# so the tests check the add-on against an independent statement of each rule.

import json
import os
from typing import Dict, List, Optional, Tuple

from mathutils import Matrix, Vector

import helpers

FIXTURES_DIR = os.path.join(helpers.TESTS_DIR, 'fixtures')
LOCAL_ORACLE_DIR = os.path.join(helpers.TESTS_DIR, 'local_oracle')


def fixture_path(name: str) -> str:
    """
    The path of a fixture FLVER.

    Parameters
    ----------
    name : str
        The fixture's name, for example ``"static"``.

    Returns
    -------
    str
        ``tests/fixtures/<name>.flver``.
    """
    return os.path.join(FIXTURES_DIR, name + '.flver')


def load_fixture(name: str) -> dict:
    """
    SoulsFormats' reading of a fixture.

    Parameters
    ----------
    name : str
        The fixture's name.

    Returns
    -------
    dict
        The parsed ``tests/fixtures/<name>.json``.
    """
    with open(os.path.join(FIXTURES_DIR, name + '.json'), encoding='utf-8') as fp:
        return json.load(fp)


def load_local(role: str) -> Optional[dict]:
    """
    SoulsFormats' reading of a local game file, written by ``tests/make_oracle.py``.

    Parameters
    ----------
    role : str
        The file's role in ``tests/local_paths.json``.

    Returns
    -------
    dict or None
        The parsed JSON, or None when it has not been written on this machine.
    """
    path = os.path.join(LOCAL_ORACLE_DIR, role + '.json')
    if not os.path.isfile(path):
        return None
    with open(path, encoding='utf-8') as fp:
        return json.load(fp)


# FLVER space is left-handed with +Y up. Both import options mirror one axis:
# Z-up swaps Y and Z; Y-up negates Z (as the README states).
AXIS_MAPS = {
    'Z_UP': lambda x, y, z: (x, z, y),
    'Y_UP': lambda x, y, z: (x, y, -z),
}


def map_point(option: str, p) -> Vector:
    """
    A FLVER point in Blender's space for an import option.

    Parameters
    ----------
    option : str
        ``"Z_UP"`` or ``"Y_UP"``.
    p : sequence of float
        The point in FLVER space.

    Returns
    -------
    mathutils.Vector
    """
    return Vector(AXIS_MAPS[option](p[0], p[1], p[2]))


def node_world(node: dict) -> Matrix:
    """
    A node's world matrix in FLVER space, for column vectors.

    The JSON holds System.Numerics' row-vector layout (a point maps to
    ``p * M``), so it is transposed here.

    Parameters
    ----------
    node : dict
        One entry of the JSON's ``nodes``.

    Returns
    -------
    mathutils.Matrix
        4x4, such that ``matrix @ p`` gives the world position.
    """
    w = node['world']
    return Matrix([w[0:4], w[4:8], w[8:12], w[12:16]]).transposed()


def drop_degenerate(triangles: List[List[int]]) -> List[Tuple[int, int, int]]:
    """
    The triangles that have three different vertex indices.

    Parameters
    ----------
    triangles : list of list of int
        The JSON's ``triangles`` of one mesh.

    Returns
    -------
    list of tuple
        The same order, without triangles that repeat a vertex.
    """
    return [tuple(t) for t in triangles if len({t[0], t[1], t[2]}) == 3]


def drawable_meshes(data: dict) -> List[Tuple[int, dict]]:
    """
    The meshes an import should create: those with a triangle left after
    dropping the degenerate ones.

    Parameters
    ----------
    data : dict
        A loaded oracle JSON.

    Returns
    -------
    list of tuple
        ``(mesh index, mesh)`` in file order.
    """
    return [(i, m) for i, m in enumerate(data['meshes']) if drop_degenerate(m['triangles'])]


def float32(x: float) -> float:
    """The nearest float32 value, as a Python float."""
    import struct
    return struct.unpack('f', struct.pack('f', x))[0]


def by_index(objects) -> Dict[int, object]:
    """Mesh objects keyed by their ``flver_mesh_index`` custom property."""
    return {o['flver_mesh_index']: o for o in objects if 'flver_mesh_index' in o}


def axis_matrix(option: str) -> Matrix:
    """The 3x3 matrix of an option's axis map (both are mirrors: determinant -1)."""
    return Matrix([AXIS_MAPS[option](*row) for row in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]).transposed()


def winding_mismatches(data: dict, objects: Dict[int, object], option: str) -> Tuple[int, int]:
    """
    Count faces whose winding disagrees with the file's normals in Blender.

    The game's convention (er_conventions, measured): a triangle's stored normals oppose
    ``(b - a) x (c - a)`` in FLVER space. Each import option mirrors one axis and keeps the
    index order, so in Blender the face normal from the winding agrees with the normals
    exactly where FLVER's opposed them; a node with a mirroring world matrix reverses that
    once more. The normals are mapped as normals (inverse transpose).

    Parameters
    ----------
    data : dict
        A loaded oracle JSON.
    objects : dict
        Mesh objects by FLVER mesh index (:func:`by_index`).
    option : str
        ``"Z_UP"`` or ``"Y_UP"``.

    Returns
    -------
    tuple of int
        ``(mismatches, faces checked)``.
    """
    axes = axis_matrix(option)
    worlds = [node_world(n).to_3x3() for n in data['nodes']]
    mismatches = checked = 0
    for index, mesh in drawable_meshes(data):
        obj = objects[index]
        for poly, tri in zip(obj.data.polygons, drop_degenerate(mesh['triangles'])):
            m = axes
            if not mesh['dynamic']:
                w = mesh['normal_w'][tri[0]]
                node = w if 0 <= w < len(worlds) else mesh['bone_indices'][tri[0]][0]
                m = axes @ worlds[node]
            p = [Vector(mesh['position'][i]) for i in tri]
            n = sum((Vector(mesh['normal'][i]) for i in tri), Vector())
            d = n.dot((p[1] - p[0]).cross(p[2] - p[0]))
            if d == 0 or n.length == 0:
                continue
            expected_agree = (d < 0) == (m.determinant() < 0)
            agrees = poly.normal.dot(m.inverted().transposed() @ n) > 0
            checked += 1
            if agrees != expected_agree:
                mismatches += 1
    return mismatches, checked


def static_node(data: dict, mesh: dict, vertex: int) -> Optional[int]:
    """
    The node a static mesh's vertex sits in: its normal W, else its first bone index, else none.

    Parameters
    ----------
    data : dict
        A loaded oracle JSON.
    mesh : dict
        One of its meshes.
    vertex : int
        The vertex index.

    Returns
    -------
    int or None
        The node index, or None for a skinned mesh or when neither names a node.
    """
    if mesh['dynamic']:
        return None
    count = len(data['nodes'])
    w = mesh['normal_w'][vertex]
    node = w if 0 <= w < count else mesh['bone_indices'][vertex][0]
    return node if 0 <= node < count else None


def direction_in_blender(data: dict, mesh: dict, vertex: int, xyz, option: str, normal: bool = False) -> Vector:
    """
    A vertex's tangent or normal direction in Blender's space.

    A static mesh's vertex sits in its node's space: a tangent goes through the node's 3x3 world
    matrix, a normal through its inverse transpose, and either is then made unit length (unless
    zero). Then the option's axis map applies, as to points; it only swaps or negates axes.

    Parameters
    ----------
    data, mesh, vertex
        As for :func:`static_node`.
    xyz : sequence of float
        The direction in FLVER space.
    option : str
        ``"Z_UP"`` or ``"Y_UP"``.
    normal : bool
        True for a normal, False for a tangent.

    Returns
    -------
    mathutils.Vector
    """
    v = Vector(xyz[:3])
    node = static_node(data, mesh, vertex)
    if node is not None:
        m = node_world(data['nodes'][node]).to_3x3()
        if normal:
            m = m.inverted_safe().transposed()
        v = m @ v
        if v.length > 0:
            v.normalize()
    return map_point(option, v)


def dummy_in_blender(data: dict, dummy: dict, option: str) -> Tuple[Vector, Optional[Matrix]]:
    """
    Where a dummy should sit in Blender, and how it should be turned.

    The dummy's position, forward and upward are in its parent node's space (the node's world matrix
    takes them to FLVER space). Its frame is Aqua's ``CreateWorld(position, -forward, upward)``: Z along
    forward, Y toward upward. Carried through the option's axis map, which is a mirror, Blender's frame is
    Z = forward, X = upward x Z, Y = Z x X, all unit length.

    Parameters
    ----------
    data : dict
        A loaded oracle JSON.
    dummy : dict
        One of its dummies.
    option : str
        ``"Z_UP"`` or ``"Y_UP"``.

    Returns
    -------
    tuple
        The location, and the 3x3 rotation, or None when the frame is degenerate (zero forward, upward
        zero or parallel to forward, or the upward vector not used).
    """
    nodes = data['nodes']
    world = node_world(nodes[dummy['parent']]) if 0 <= dummy['parent'] < len(nodes) else Matrix.Identity(4)
    axes = axis_matrix(option)
    location = axes @ (world @ Vector(dummy['position']))
    forward = axes @ (world.to_3x3() @ Vector(dummy['forward']))
    upward = axes @ (world.to_3x3() @ Vector(dummy['upward']))
    if (not dummy['use_upward_vector'] or forward.length == 0 or upward.length == 0
            or upward.normalized().cross(forward.normalized()).length < 1e-6):
        return location, None
    z = forward.normalized()
    x = upward.cross(z).normalized()
    return location, Matrix((x, z.cross(x), z)).transposed()


def dummy_parent_node(data: dict, dummy: dict, to_attach: bool) -> Optional[int]:
    """The node whose bone a dummy's empty is parented to: the attach node (when asked and set), else the parent."""
    count = len(data['nodes'])
    if to_attach and 0 <= dummy['attach'] < count:
        return dummy['attach']
    return dummy['parent'] if 0 <= dummy['parent'] < count else None


# Armature2JSON's default export, restated: a node's axes are F @ bone @ T @ K, where F takes Blender
# (x, y, z) to FLVER (x, z, y), T mirrors Z, and K puts bone Y on node X and bone Z on node -Z
A2J_K = Matrix(((0.0, 1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, -1.0)))
A2J_T = Matrix(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, -1.0)))


def node_rotation(node: dict) -> Optional[Matrix]:
    """
    A node's world 3x3 made a rotation: X kept (made unit length), Y made perpendicular to X, Z = X x Y.
    For a node that isn't sheared this is the world rotation with the scale taken out. None for a node
    scaled to nothing, which has no axes.
    """
    m = node_world(node).to_3x3()
    x = m.col[0].normalized()
    y = (m.col[1] - x * x.dot(m.col[1])).normalized()
    if x.length == 0 or y.length == 0:
        return None
    return Matrix((x, y, x.cross(y))).transposed()


def game_bone_matrix(node: dict, option: str) -> Matrix:
    """
    The armature-space matrix a Game bone should have: rotation ``A @ R @ K^-1 @ T^-1`` (solved from
    Armature2JSON's export, R = :func:`node_rotation`), head at the node's world position.
    """
    axes = axis_matrix(option)
    # A node scaled to nothing has no axes: its bone takes the identity in place of R
    rotation = node_rotation(node) or Matrix.Identity(3)
    matrix = (axes @ rotation @ A2J_K.inverted() @ A2J_T.inverted()).to_4x4()
    matrix.translation = axes @ node_world(node).translation
    return matrix


def sheared(node: dict, tolerance: float = 1e-4) -> bool:
    """
    Whether a node's world axes are not at right angles: its 3x3 columns, made unit length, are more than
    ``tolerance`` from perpendicular (non-uniform scale with a rotation below it). No rotation gives such a node.
    """
    m = node_world(node).to_3x3()
    cols = [m.col[k].normalized() for k in range(3)]
    return max(abs(cols[0].dot(cols[1])), abs(cols[0].dot(cols[2])), abs(cols[1].dot(cols[2]))) > tolerance


def uv_in_blender(uv) -> list:
    """
    An oracle UV as a test reads it back from Blender: Blender holds ``1 - v`` in float32, and the
    test turns it back with ``1 - stored``.

    Parameters
    ----------
    uv : sequence of float
        ``(u, v)`` from the JSON.

    Returns
    -------
    list of float
        ``[u, 1 - float32(1 - v)]``.
    """
    u, v = uv
    return [u, 1.0 - float32(1.0 - v)]


def bones_by_node(armature) -> list:
    """
    An armature's bones in FLVER node order, by their ``flver_node_index`` custom property.

    Blender keeps its own bone order (roots first), so list order says nothing about nodes.
    """
    bones = {b['flver_node_index']: b for b in armature.data.bones}
    return [bones[i] for i in range(len(bones))]


def bones_by_node_index(armature) -> dict:
    """An armature's bones by their ``flver_node_index``; nodes without a bone are missing."""
    return {b['flver_node_index']: b for b in armature.data.bones}


# Bit 1 of a node's flags: SoulsFormats' FLVER.Node.NodeFlags.Disabled
DISABLED = 1


def used_nodes(data: dict, to_attach: bool = True, import_dummies: bool = True) -> set:
    """
    The nodes an import uses: those a drawn mesh's vertex follows, and those the dummies follow.

    A skinned vertex follows its bone indices with a weight other than zero; a static vertex, or a
    skinned one whose weights are all zero, follows its normal W node, else its first bone index.
    Up to version 0x20010 bone indices go through the mesh's palette.
    """
    count = len(data['nodes'])
    used = set()
    for _, mesh in drawable_meshes(data):
        palette = mesh['palette'] if data['version'] <= 0x20010 else []
        for j in range(len(mesh['position'])):
            indices = mesh['bone_indices'][j]
            if palette:
                indices = [palette[i] if 0 <= i < len(palette) else i for i in indices]
            weighted = []
            if mesh['dynamic']:
                weighted = [i for i, w in zip(indices, mesh['bone_weights'][j]) if w != 0 and 0 <= i < count]
            if not weighted:
                w = mesh['normal_w'][j]
                node = w if 0 <= w < count else indices[0]
                weighted = [node] if 0 <= node < count else []
            used.update(weighted)
    if import_dummies:
        for dummy in data['dummies']:
            node = dummy_parent_node(data, dummy, to_attach)
            if node is not None:
                used.add(node)
    return used


def kept_nodes(data: dict, to_attach: bool = True, import_dummies: bool = True) -> set:
    """
    The nodes Skip Disabled Bones makes bones for: every node not Disabled, every used node,
    and every parent of those.
    """
    nodes = data['nodes']
    kept = {i for i, n in enumerate(nodes) if not n['flags'] & DISABLED}
    kept |= used_nodes(data, to_attach, import_dummies)
    for i in list(kept):
        parent, steps = nodes[i]['parent'], 0
        while 0 <= parent < len(nodes) and steps < len(nodes):
            kept.add(parent)
            parent, steps = nodes[parent]['parent'], steps + 1
    return kept

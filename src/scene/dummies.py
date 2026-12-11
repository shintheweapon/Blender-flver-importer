# Makes one Blender empty per FLVER dummy: placed in its parent node's space, turned by its forward and
# upward vectors, and parented to the bone it follows

import bpy
from mathutils import Matrix, Vector

from .armature import bone_names_by_node
from .axes import axis_matrix

# The empties' arrow length, in metres
DUMMY_SIZE = 0.05
# Upward and forward closer to parallel than this (sine of the angle) give no frame
PARALLEL = 1e-6


def dummy_matrix(dummy, node_worlds, z_up):
    """
    Where a dummy sits in Blender, and how it is turned.

    A dummy's position, forward and upward are in its parent node's space. Its frame is Aqua's
    ``CreateWorld(position, -forward, upward)``: Z along forward, Y toward upward. Carried through the
    axis map (a mirror), Blender's frame is Z = forward, X = upward x Z, Y = Z x X, so Blender's X is the
    mirrored FLVER X.

    Parameters
    ----------
    dummy : Dummy
        The FLVER dummy.
    node_worlds : list of mathutils.Matrix
        Each node's world matrix in FLVER space.
    z_up : bool
        The Coordinate System option.

    Returns
    -------
    mathutils.Matrix
        4x4 world matrix. With no frame (zero forward, upward zero or parallel to it, or the upward
        vector unused) it holds the position only.
    """
    parent = dummy.parent_bone_index
    world = node_worlds[parent] if 0 <= parent < len(node_worlds) else Matrix.Identity(4)
    axes = axis_matrix(z_up)
    matrix = Matrix.Identity(4)
    matrix.translation = axes @ (world @ Vector(dummy.position))
    forward = axes @ (world.to_3x3() @ Vector(dummy.forward))
    upward = axes @ (world.to_3x3() @ Vector(dummy.upward))
    if (not dummy.use_upward_vector or forward.length == 0 or upward.length == 0
            or upward.normalized().cross(forward.normalized()).length < PARALLEL):
        return matrix
    z = forward.normalized()
    x = upward.cross(z).normalized()
    rotation = Matrix((x, z.cross(x), z)).transposed().to_4x4()
    rotation.translation = matrix.translation
    return rotation


def follow_node(dummy, node_count, to_attach):
    """The node whose bone the dummy follows: its attach node (when asked and set), else its parent; or None."""
    if to_attach and 0 <= dummy.attach_bone_index < node_count:
        return dummy.attach_bone_index
    return dummy.parent_bone_index if 0 <= dummy.parent_bone_index < node_count else None


def keep_dummy_values(empty, index, dummy):
    """Keep the dummy's index and its values, as the file stores them, as custom properties."""
    empty['flver_dummy_index'] = index
    empty['flver_reference_id'] = dummy.reference_id
    empty['flver_parent'] = dummy.parent_bone_index
    empty['flver_attach'] = dummy.attach_bone_index
    empty['flver_position'] = list(dummy.position)
    empty['flver_forward'] = list(dummy.forward)
    empty['flver_upward'] = list(dummy.upward)
    empty['flver_color'] = list(dummy.color)
    empty['flver_flag1'] = bool(dummy.flag1)
    empty['flver_use_upward_vector'] = bool(dummy.use_upward_vector)
    empty['flver_unk30'] = dummy.unk30
    empty['flver_unk34'] = dummy.unk34


def create_dummies(collection, dummies, armature, node_worlds, z_up, to_attach=True):
    """
    Make one empty per dummy, named ``Dummy_<reference ID>`` (Blender adds .001 to repeats).

    Each is parented to the bone of the node it follows (see :func:`follow_node`), or to the armature
    object when it follows none, and then placed by :func:`dummy_matrix`, so it sits there in rest pose
    and moves with its bone. Without an armature it is not parented.

    Parameters
    ----------
    collection : bpy.types.Collection
        The model's collection.
    dummies : list of Dummy
        The FLVER's dummies.
    armature : bpy.types.Object or None
        The imported armature.
    node_worlds : list of mathutils.Matrix
        Each node's world matrix in FLVER space.
    z_up : bool
        The Coordinate System option.
    to_attach : bool
        The Parent to Attach Bone option.

    Returns
    -------
    list of bpy.types.Object
        The empties, in dummy order.
    """
    names = bone_names_by_node(armature, len(node_worlds)) if armature is not None else []
    made = []
    for index, dummy in enumerate(dummies):
        empty = bpy.data.objects.new(f'Dummy_{dummy.reference_id}', None)
        empty.empty_display_type = 'ARROWS'
        empty.empty_display_size = DUMMY_SIZE
        collection.objects.link(empty)
        keep_dummy_values(empty, index, dummy)
        if armature is not None:
            empty.parent = armature
            node = follow_node(dummy, len(names), to_attach)
            # The node a dummy follows always has a bone (bone_selection.kept_nodes keeps it)
            if node is not None and names[node] is not None:
                empty.parent_type = 'BONE'
                empty.parent_bone = names[node]
        empty.matrix_world = dummy_matrix(dummy, node_worlds, z_up)
        made.append(empty)
    return made

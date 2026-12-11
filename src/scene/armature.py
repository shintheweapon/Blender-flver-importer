# Builds the Blender armature from the FLVER nodes

import bpy
from mathutils import Matrix, Vector

from .axes import axis_matrix, convert_coordinates

# Bone length before the geometric pass sets the direction, in metres
PLACEHOLDER_LENGTH = 0.05
# Shortest bone kept: shorter ones are given PLACEHOLDER_LENGTH along +Z
MIN_LENGTH = 0.001
# The custom property on each bone holding its FLVER node index
NODE_INDEX = 'flver_node_index'


def bone_names_by_node(armature, node_count):
    """
    The armature's bone names, in FLVER node order.

    Parameters
    ----------
    armature : bpy.types.Object
        An armature made by :func:`create_armature`.
    node_count : int
        The number of nodes in the file.

    Returns
    -------
    list of str or None
        Entry ``i`` is the name of the bone made for node ``i``, or None when node ``i`` has no bone.
    """
    names = [None] * node_count
    for bone in armature.data.bones:
        names[bone[NODE_INDEX]] = bone.name
    return names


def get_rotation_matrix(bone):
    """Get rotation matrix from bone's rotation (Y, Z, X order)."""
    return (
        Matrix.Rotation(bone.rotation[1], 4, 'Y') @
        Matrix.Rotation(bone.rotation[2], 4, 'Z') @
        Matrix.Rotation(bone.rotation[0], 4, 'X')
    )


def create_armature(name, collection, flver_data, z_up, connect_bones=False, bone_orientation='TIDY',
                    nodes_kept=None):
    """
    Create a Blender armature from FLVER bone data.

    Args:
        name (str): Base name for the armature.
        collection (Collection): Blender collection to place the armature in.
        flver_data (Flver): FLVER data containing bone information.
        z_up (bool): If True, convert to Z-up coordinate system.
        connect_bones (bool): Connect single-child bones to their parent (Tidy only).
        bone_orientation (str): 'TIDY' (bones point at their children) or 'GAME' (each bone takes its
            node's own axes, as Armature2JSON exports them).
        nodes_kept (list of int): The nodes that get a bone, in node order; None for every node.

    Returns:
        Object: The armature object, or None if no bones.
    """
    nodes = flver_data.bones
    if nodes_kept is None:
        nodes_kept = list(range(len(nodes)))
    if not nodes_kept:
        return None

    armature = bpy.data.objects.new(name, bpy.data.armatures.new(name))
    collection.objects.link(armature)
    armature.data.display_type = "OCTAHEDRAL"
    armature.show_in_front = True

    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.editmode_toggle()

    # One edit bone per kept node, in node order (Blender renames duplicate names, e.g. "dup.001")
    edit_bones = {index: armature.data.edit_bones.new(nodes[index].name) for index in nodes_kept}
    worlds = node_world_matrices(nodes)
    for index, edit_bone in edit_bones.items():
        node, world = nodes[index], worlds[index]
        # Blender keeps its own bone order (roots first), so each bone carries its node's index
        edit_bone[NODE_INDEX] = index
        # A kept node's parent is kept too (bone_selection.kept_nodes)
        if node.parent_index in edit_bones:
            edit_bone.parent = edit_bones[node.parent_index]
        # Head at the node's world position; the tail is a placeholder along the node's
        # rotated +Y (scale left out), reset by the orientation below
        head = world.translation
        tail = head + world.to_quaternion() @ Vector((0, PLACEHOLDER_LENGTH, 0))
        edit_bone.head = convert_coordinates(head[0], head[1], head[2], z_up)
        edit_bone.tail = convert_coordinates(tail[0], tail[1], tail[2], z_up)

    if bone_orientation == 'GAME':
        orient_game(list(edit_bones.values()), [worlds[i] for i in edit_bones], z_up)
    else:
        orient_tidy(armature, connect_bones)

    # Blender deletes bones shorter than about a micrometre on leaving Edit Mode
    for edit_bone in armature.data.edit_bones:
        if edit_bone.length < MIN_LENGTH:
            edit_bone.tail = edit_bone.head + Vector((0, 0, PLACEHOLDER_LENGTH))

    bpy.ops.object.editmode_toggle()
    return armature


def orient_tidy(armature, connect_bones):
    """
    Tidy bone orientation, in Edit Mode: each bone points at its children's average head, a leaf
    follows its parent, every roll faces global +Z; optionally single-child bones are connected.
    """
    # Geometric bone orientation (mirrors blender_bone_util auto bone orientation):
    # Step 1: redirect non-leaf bone tails toward average child head
    for edit_bone in armature.data.edit_bones:
        children = edit_bone.children
        if not children:
            continue
        avg_child_head = sum((c.head for c in children), Vector((0.0, 0.0, 0.0))) / len(children)
        direction = avg_child_head - edit_bone.head
        if direction.length > 1e-6:
            bone_len = (edit_bone.tail - edit_bone.head).length or 0.05
            edit_bone.tail = edit_bone.head + direction.normalized() * bone_len

    # Step 2: leaf bones inherit parent direction
    for edit_bone in armature.data.edit_bones:
        if edit_bone.children or not edit_bone.parent:
            continue
        parent_dir = edit_bone.parent.tail - edit_bone.parent.head
        if parent_dir.length > 1e-6:
            bone_len = (edit_bone.tail - edit_bone.head).length or 0.05
            edit_bone.tail = edit_bone.head + parent_dir.normalized() * bone_len

    # Step 3: align all rolls so local Z faces global +Z
    for eb in armature.data.edit_bones:
        eb.select = True
    bpy.ops.armature.calculate_roll(type='GLOBAL_POS_Z')

    # Optional: snap single-child bone tails to child head and set use_connect.
    # Not when the child sits on the bone's head: the bone would have no length.
    if connect_bones:
        for edit_bone in armature.data.edit_bones:
            children = edit_bone.children
            if len(children) != 1:
                continue
            child = children[0]
            if (child.head - edit_bone.head).length < MIN_LENGTH:
                continue
            edit_bone.tail = child.head
            child.use_connect = True


# Armature2JSON's default export: a node's axes are F @ bone @ T @ K, where F takes Blender (x, y, z) to
# FLVER (x, z, y), T = diag(1, 1, -1) mirrors Z, and K puts bone Y on node X and bone Z on node -Z
GAME_K = Matrix(((0.0, 1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, -1.0)))
GAME_T = Matrix(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, -1.0)))


def game_bone_rotation(world, z_up):
    """
    The bone rotation that Armature2JSON exports as this node's axes.

    Solving ``R = F @ B @ T @ K`` (armature at the identity) gives ``B = A @ R @ K^-1 @ T^-1``, where A is
    the import's axis map (for Z-up the inverse of F; Y-up is the Z-up import turned by Rx(-90 degrees)).
    R is the node's world 3x3 made a rotation: X kept, Y made perpendicular to X, Z = X x Y. A sheared
    node (non-uniform scale with a rotation below it) has no exact rotation; its X axis is kept exactly.

    Parameters
    ----------
    world : mathutils.Matrix
        The node's world matrix in FLVER space.
    z_up : bool
        The Coordinate System option.

    Returns
    -------
    mathutils.Matrix
        3x3 rotation for the bone, in armature space.
    """
    m = world.to_3x3()
    x = m.col[0].normalized()
    y = (m.col[1] - x * x.dot(m.col[1])).normalized()
    if x.length == 0 or y.length == 0:
        rotation = Matrix.Identity(3)
    else:
        rotation = Matrix((x, y, x.cross(y))).transposed()
    return axis_matrix(z_up) @ rotation @ GAME_K.inverted() @ GAME_T.inverted()


def orient_game(edit_bones, worlds, z_up):
    """
    Game bone orientation, in Edit Mode: each bone takes :func:`game_bone_rotation`, keeping its head
    and its placeholder length. Bones are not connected.
    """
    for edit_bone, world in zip(edit_bones, worlds):
        frame = game_bone_rotation(world, z_up).to_4x4()
        frame.translation = edit_bone.head.copy()
        edit_bone.matrix = frame


def node_world_matrices(nodes):
    """
    Each node's world matrix in FLVER space.

    A node's local matrix is ``T @ Ry @ Rz @ Rx @ S`` (SoulsFormats'
    ``Node.ComputeLocalTransform``, written for column vectors), and its world
    matrix is its parent's world matrix times that, by ``parent_index``. Every
    node is reached, whatever its sibling links say.

    Parameters
    ----------
    nodes : list of Bone
        The FLVER's nodes.

    Returns
    -------
    list of mathutils.Matrix
        One 4x4 matrix per node, in node order.
    """
    worlds = [None] * len(nodes)

    def world(index, depth=0):
        if worlds[index] is None:
            node = nodes[index]
            local = (Matrix.Translation(Vector(node.translation)) @ get_rotation_matrix(node)
                     @ Matrix.Diagonal((*node.scale, 1.0)))
            parent = node.parent_index
            # A parent outside the list, or a loop of parents, counts as no parent
            if 0 <= parent < len(nodes) and depth < len(nodes):
                worlds[index] = world(parent, depth + 1) @ local
            else:
                worlds[index] = local
        return worlds[index]

    return [world(i) for i in range(len(nodes))]

# Builds the Blender armature from the FLVER nodes

import bpy
from mathutils import Matrix, Vector

from .axes import convert_coordinates

# Bone length before the geometric pass sets the direction, in metres
PLACEHOLDER_LENGTH = 0.05
# Shortest bone kept: shorter ones are given PLACEHOLDER_LENGTH along +Z
MIN_LENGTH = 0.001
# The custom property on each bone holding its FLVER node index
NODE_INDEX = 'flver_node_index'


def bone_names_by_node(armature):
    """
    The armature's bone names, in FLVER node order.

    Parameters
    ----------
    armature : bpy.types.Object
        An armature made by :func:`create_armature`.

    Returns
    -------
    list of str
        Entry ``i`` is the name of the bone made for node ``i``.
    """
    names = [None] * len(armature.data.bones)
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


def create_armature(name, collection, flver_data, z_up, connect_bones=False):
    """
    Create a Blender armature from FLVER bone data.

    Args:
        name (str): Base name for the armature.
        collection (Collection): Blender collection to place the armature in.
        flver_data (Flver): FLVER data containing bone information.
        z_up (bool): If True, convert to Z-up coordinate system.

    Returns:
        Object: The armature object, or None if no bones.
    """
    if len(flver_data.bones) == 0:
        return None

    armature = bpy.data.objects.new(name, bpy.data.armatures.new(name))
    collection.objects.link(armature)
    armature.data.display_type = "OCTAHEDRAL"
    armature.show_in_front = True

    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.editmode_toggle()

    # One edit bone per node, in node order (Blender renames duplicate names, e.g. "dup.001")
    nodes = flver_data.bones
    edit_bones = [armature.data.edit_bones.new(node.name) for node in nodes]
    worlds = node_world_matrices(nodes)
    for index, (node, edit_bone, world) in enumerate(zip(nodes, edit_bones, worlds)):
        # Blender keeps its own bone order (roots first), so each bone carries its node's index
        edit_bone[NODE_INDEX] = index
        if 0 <= node.parent_index < len(nodes):
            edit_bone.parent = edit_bones[node.parent_index]
        # Head at the node's world position; the tail is a placeholder along the node's
        # rotated +Y (scale left out), reset by the geometric pass below
        head = world.translation
        tail = head + world.to_quaternion() @ Vector((0, PLACEHOLDER_LENGTH, 0))
        edit_bone.head = convert_coordinates(head[0], head[1], head[2], z_up)
        edit_bone.tail = convert_coordinates(tail[0], tail[1], tail[2], z_up)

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

    # Blender deletes bones shorter than about a micrometre on leaving Edit Mode
    for edit_bone in armature.data.edit_bones:
        if edit_bone.length < MIN_LENGTH:
            edit_bone.tail = edit_bone.head + Vector((0, 0, PLACEHOLDER_LENGTH))

    bpy.ops.object.editmode_toggle()
    return armature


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

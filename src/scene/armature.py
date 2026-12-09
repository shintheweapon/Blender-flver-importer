# Builds the Blender armature from the FLVER nodes

import bpy
from mathutils import Matrix, Vector

from .axes import convert_coordinates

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

    # Create all edit bones first
    root_bones = []
    for f_bone in flver_data.bones:
        bone = armature.data.edit_bones.new(f_bone.name)
        if f_bone.parent_index < 0:
            root_bones.append(bone)

    # Process bones using parent chain traversal to set head positions and hierarchy
    def transform_bone(bone_index, parent_matrix):
        if bone_index < 0 or bone_index >= len(flver_data.bones):
            return

        flver_bone = flver_data.bones[bone_index]
        edit_bone = armature.data.edit_bones[bone_index]

        # Set parent if valid
        if 0 <= flver_bone.parent_index < len(flver_data.bones):
            edit_bone.parent = armature.data.edit_bones[flver_bone.parent_index]

        # Compute accumulated world-space matrix for this bone
        translation_vector = Vector(flver_bone.translation)
        child_matrix = parent_matrix @ Matrix.Translation(translation_vector) @ get_rotation_matrix(flver_bone)

        # Head position from parent matrix; tail is a placeholder (overridden by geometric pass)
        head = parent_matrix @ translation_vector
        tail = head + child_matrix.to_3x3() @ Vector((0, 0.05, 0))

        edit_bone.head = convert_coordinates(head[0], head[1], head[2], z_up)
        edit_bone.tail = convert_coordinates(tail[0], tail[1], tail[2], z_up)

        # Process child and sibling
        if flver_bone.child_index >= 0 and flver_bone.child_index < len(flver_data.bones):
            transform_bone(flver_bone.child_index, child_matrix)
        if flver_bone.next_sibling_index >= 0 and flver_bone.next_sibling_index < len(flver_data.bones):
            transform_bone(flver_bone.next_sibling_index, parent_matrix)

    if len(flver_data.bones) > 0:
        transform_bone(0, Matrix())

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

    # Optional: snap single-child bone tails to child head and set use_connect
    if connect_bones:
        for edit_bone in armature.data.edit_bones:
            children = edit_bone.children
            if len(children) != 1:
                continue
            child = children[0]
            edit_bone.tail = child.head
            child.use_connect = True

    bpy.ops.object.editmode_toggle()
    return armature

# Builds one Blender mesh object from one inflated FLVER mesh

import bpy
import bmesh
from mathutils import Vector
from bpy.app.translations import pgettext

from .armature import bone_names_by_node
from .axes import convert_coordinates


def create_mesh(base_name, collection, flver_data, flver_mesh, inflated_mesh, armature, z_up):
    """
    Create a Blender mesh from inflated FLVER mesh data.

    Returns
    -------
    bpy.types.Object
        The new mesh object.
    """
    material_name = flver_data.materials[flver_mesh.material_index].name
    mesh_name = f"{base_name}_{material_name}"

    # Create vertices with coordinate conversion
    verts = [
        Vector(convert_coordinates(v[0], v[1], v[2], z_up))
        for v in inflated_mesh.vertices.positions
    ]

    # Create mesh
    mesh = bpy.data.meshes.new(name=mesh_name)
    mesh.from_pydata(verts, [], inflated_mesh.faces)

    # Create object and link to collection
    obj = bpy.data.objects.new(mesh_name, mesh)
    collection.objects.link(obj)

    # Setup armature modifier (only if armature exists)
    if armature is not None:
        obj.modifiers.new(type="ARMATURE", name=pgettext(
            "Armature")).object = armature
        obj.parent = armature

        # One vertex group per node, in node order, so a group's index is its node's index.
        # Named as Blender named the bone made for that node: duplicate node names
        # become "name.001" and so on, and the group must match.
        for name in bone_names_by_node(armature):
            obj.vertex_groups.new(name=name)

    # Use bmesh for UVs and bone weights
    bm = bmesh.new()
    bm.from_mesh(mesh)

    # Create UV layer
    # UV set 0 only, for now
    uv_layer = bm.loops.layers.uv.new()
    uv_set = inflated_mesh.vertices.uv_sets[0] if inflated_mesh.vertices.uv_sets else None
    for face in bm.faces:
        for loop in face.loops:
            u, v = uv_set[loop.vert.index] if uv_set else (0.0, 0.0)
            loop[uv_layer].uv = (u, 1.0 - v)
        face.smooth = True

    # Apply bone weights (only if armature exists)
    if armature is not None:
        weight_layer = bm.verts.layers.deform.new()
        num_bones = len(flver_data.bones)

        for vert in bm.verts:
            try:
                weights = inflated_mesh.vertices.bone_weights[vert.index]
                indices = inflated_mesh.vertices.bone_indices[vert.index]
                if weights is None or indices is None:
                    continue

                for index, weight in zip(indices, weights):
                    if weight != 0.0:
                        bone_idx = int(index)
                        if 0 <= bone_idx < num_bones:
                            vert[weight_layer][bone_idx] = weight
            except IndexError:
                continue

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj

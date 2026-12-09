# Builds one Blender mesh object from one inflated FLVER mesh

import bpy
import bmesh
from mathutils import Vector
from bpy.app.translations import pgettext

from .armature import bone_names_by_node
from .axes import convert_coordinates
from ..flver.model import Mesh


def vertex_bindings(flver_mesh, vertices, node_count):
    """
    The nodes each vertex follows, with their weights.

    Parameters
    ----------
    flver_mesh : Mesh
        The FLVER mesh, for its Dynamic flag.
    vertices : InflatedMesh.Vertices
        The mesh's decoded vertices.
    node_count : int
        The number of nodes in the file.

    Returns
    -------
    list of list of tuple
        Per vertex, ``(node index, weight)`` pairs. A skinned vertex follows
        its weighted bone indices. A static mesh's vertex (Dynamic = 0), and a
        skinned vertex whose weights are all zero, follows one node fully: the
        one its normal W names, or its first bone index when W is out of range
        (as SoulsFormats documents and Aqua's converter does).
    """
    bindings = []
    static = flver_mesh.dynamic_mode == Mesh.DynamicMode.NON_DYNAMIC
    for i in range(len(vertices.positions)):
        indices = vertices.bone_indices[i]
        weights = vertices.bone_weights[i]
        weighted = []
        if not static and indices is not None and weights is not None:
            weighted = [(int(n), w) for n, w in zip(indices, weights) if w != 0.0 and 0 <= n < node_count]
        if weighted:
            bindings.append(weighted)
            continue
        w = vertices.normal_w[i]
        node = w if w is not None and 0 <= w < node_count else (indices[0] if indices else None)
        bindings.append([(node, 1.0)] if node is not None and 0 <= node < node_count else [])
    return bindings


def create_mesh(base_name, collection, flver_data, flver_mesh, inflated_mesh, armature, z_up, node_worlds):
    """
    Create a Blender mesh from inflated FLVER mesh data.

    Parameters
    ----------
    node_worlds : list of mathutils.Matrix
        Each node's world matrix in FLVER space; a static mesh's vertices are
        stored in their node's space and are moved by it.

    Returns
    -------
    bpy.types.Object
        The new mesh object.
    """
    material_name = flver_data.materials[flver_mesh.material_index].name
    mesh_name = f"{base_name}_{material_name}"

    bindings = vertex_bindings(flver_mesh, inflated_mesh.vertices, len(flver_data.bones))
    static = flver_mesh.dynamic_mode == Mesh.DynamicMode.NON_DYNAMIC

    # Create vertices with coordinate conversion
    verts = []
    for position, binding in zip(inflated_mesh.vertices.positions, bindings):
        p = Vector(position)
        if static and binding:
            p = node_worlds[binding[0][0]] @ p
        verts.append(Vector(convert_coordinates(p[0], p[1], p[2], z_up)))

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

    # Apply bone weights (only if armature exists); group index = node index
    if armature is not None:
        weight_layer = bm.verts.layers.deform.new()
        for vert, binding in zip(bm.verts, bindings):
            for node, weight in binding:
                vert[weight_layer][node] = weight

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj

# Builds one Blender mesh object from one inflated FLVER mesh

import bpy
import bmesh
from mathutils import Vector
from bpy.app.translations import pgettext

from .armature import bone_names_by_node
from .axes import convert_coordinates
from .vertex_data import add_colours, add_normal_w, add_tangents, add_uv_sets, set_custom_normals
from ..flver.model import Mesh

# The last FLVER version whose vertex bone indices point into a mesh palette
PALETTE_LAST_VERSION = 0x20010


def vertex_bindings(flver_mesh, vertices, node_count, version):
    """
    The nodes each vertex follows, with their weights.

    Parameters
    ----------
    flver_mesh : Mesh
        The FLVER mesh, for its Dynamic flag and its bone palette.
    vertices : InflatedMesh.Vertices
        The mesh's decoded vertices.
    node_count : int
        The number of nodes in the file.
    version : int
        The FLVER version: up to 0x20010, bone indices go through the palette.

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
    # Up to version 0x20010 (DS2 and older) a vertex's bone indices point into the mesh's own
    # palette; later versions index the node list directly (Aqua's converter, SoulsConvert.cs:906).
    # Untested on real files: none of these versions is at hand.
    palette = list(flver_mesh.bone_indices) if version <= PALETTE_LAST_VERSION else []
    for i in range(len(vertices.positions)):
        indices = vertices.bone_indices[i]
        if indices is not None and palette:
            indices = tuple(palette[n] if 0 <= n < len(palette) else n for n in indices)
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


def node_matrices(flver_mesh, bindings, node_worlds):
    """
    Per vertex, the world matrix of the node a static mesh's vertex sits in.

    One rule for every kind of vertex data: positions, normals and tangents
    of a static mesh (Dynamic = 0) are stored in the space of the node
    ``vertex_bindings`` gives the vertex.

    Parameters
    ----------
    flver_mesh : Mesh
        The FLVER mesh, for its Dynamic flag.
    bindings : list of list of tuple
        From :func:`vertex_bindings`.
    node_worlds : list of mathutils.Matrix
        Each node's world matrix in FLVER space.

    Returns
    -------
    list
        A ``mathutils.Matrix`` per vertex, or None for a skinned mesh's vertex
        and for a static vertex with no node.
    """
    if flver_mesh.dynamic_mode != Mesh.DynamicMode.NON_DYNAMIC:
        return [None] * len(bindings)
    return [node_worlds[binding[0][0]] if binding else None for binding in bindings]


def create_mesh(base_name, collection, flver_data, flver_mesh, inflated_mesh, armature, z_up, node_worlds,
                bindings, custom_normals=True):
    """
    Create a Blender mesh from inflated FLVER mesh data.

    Parameters
    ----------
    bindings : list of list of tuple
        The mesh's :func:`vertex_bindings`.
    node_worlds : list of mathutils.Matrix
        Each node's world matrix in FLVER space; a static mesh's vertices are
        stored in their node's space and are moved by it.
    custom_normals : bool
        If True, the file's normals become the mesh's custom normals.

    Returns
    -------
    bpy.types.Object
        The new mesh object.
    """
    material_name = flver_data.materials[flver_mesh.material_index].name
    mesh_name = f"{base_name}_{material_name}"

    vertices = inflated_mesh.vertices
    matrices = node_matrices(flver_mesh, bindings, node_worlds)

    # Create vertices with coordinate conversion
    verts = []
    for position, matrix in zip(vertices.positions, matrices):
        p = Vector(position)
        if matrix is not None:
            p = matrix @ p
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

        # One vertex group per node that has a bone, in node order. Named as Blender named
        # the bone made for that node: duplicate node names become "name.001" and so on,
        # and the group must match.
        group_of = {}
        for node, name in enumerate(bone_names_by_node(armature, len(flver_data.bones))):
            if name is not None:
                group_of[node] = obj.vertex_groups.new(name=name).index

    # Apply bone weights (only if armature exists), through each node's group
    if armature is not None:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        weight_layer = bm.verts.layers.deform.new()
        for vert, binding in zip(bm.verts, bindings):
            for node, weight in binding:
                # Every node a vertex follows has a bone (bone_selection.kept_nodes keeps it)
                vert[weight_layer][group_of[node]] = weight
        bm.to_mesh(mesh)
        bm.free()

    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    add_uv_sets(mesh, vertices.uv_sets)
    add_colours(mesh, vertices.colors)
    add_tangents(mesh, vertices.tangents, matrices, z_up)
    add_normal_w(mesh, vertices.normal_w)
    if custom_normals:
        set_custom_normals(mesh, vertices.normals, matrices, z_up)
    mesh.update()
    return obj

# Imports one FLVER file: reads it, then builds the armature and meshes

import bpy
import time
from bpy.app.translations import pgettext_rpt
from pathlib import Path

from .flver.decode import inflate
from .flver.reader import read_flver
from . import messages
from .scene.armature import create_armature, node_world_matrices
from .scene.bone_selection import kept_nodes
from .scene.dummies import create_dummies, follow_node
from .scene.mesh import create_mesh, vertex_bindings
from .scene.raw_values import add_header_values, add_mesh_values, add_node_values


def import_flver(file_path, z_up=True, connect_bones=False, custom_normals=True, import_dummies=True,
                 parent_to_attach=True, bone_orientation='TIDY', skip_disabled_bones=True):
    """
    Import a FLVER file into Blender.

    Args:
        file_path (Path): Path to the .flver file.
        z_up (bool): If True, convert to Blender's Z-up coordinate system.
                     If False, keep Y up and negate Z (a mirror, as in glTF).
        connect_bones (bool): Connect single-child bones to their parent (Tidy only).
        bone_orientation (str): 'TIDY' or 'GAME' (each bone takes its node's own axes).
        custom_normals (bool): If True, the file's normals become custom normals;
                     if False, Blender computes the normals from the faces.
        import_dummies (bool): Make an empty for each dummy.
        parent_to_attach (bool): Parent each dummy's empty to its attach bone (else its parent bone).
        skip_disabled_bones (bool): Make no bones for the nodes the file marks Disabled, unless a mesh
                     or an imported dummy uses them.
    """
    file_path = Path(file_path)
    print(f"Importing FLVER from {file_path}")

    time_start = time.perf_counter()

    base_name = file_path.stem

    # Read FLVER data
    flver_data = read_flver(file_path)
    inflated_meshes = inflate(flver_data)

    # Create collection for this model
    collection = bpy.data.collections.new(base_name)
    bpy.context.scene.collection.children.link(collection)
    add_header_values(collection, flver_data.header)

    # The nodes each drawn mesh's vertices follow, worked out once for the bones and the meshes
    node_count = len(flver_data.bones)
    bindings = [None if inflated is None else
                vertex_bindings(flver_mesh, inflated.vertices, node_count, flver_data.header.version)
                for flver_mesh, inflated in zip(flver_data.meshes, inflated_meshes)]

    nodes_kept = None
    if skip_disabled_bones:
        follow = []
        if import_dummies:
            follow = [node for node in (follow_node(d, node_count, parent_to_attach) for d in flver_data.dummies)
                      if node is not None]
        nodes_kept, disabled_kept = kept_nodes(flver_data.bones, [b for b in bindings if b is not None], follow)
        if disabled_kept:
            print(pgettext_rpt(messages.DISABLED_KEPT).format(name=file_path.name, count=disabled_kept))

    # Create armature only if there are bones
    armature = None
    if node_count > 0:
        armature = create_armature(base_name, collection, flver_data, z_up, connect_bones, bone_orientation,
                                   nodes_kept)
        if armature is not None:
            add_node_values(armature, flver_data.bones)

    # Create meshes
    node_worlds = node_world_matrices(flver_data.bones)
    for mesh_index, (flver_mesh, inflated_mesh) in enumerate(zip(flver_data.meshes, inflated_meshes)):
        if inflated_mesh is None:
            continue

        obj = create_mesh(
            base_name,
            collection,
            flver_data,
            flver_mesh,
            inflated_mesh,
            armature,
            z_up,
            node_worlds,
            bindings[mesh_index],
            custom_normals
        )
        # Ties the object to its FLVER mesh; names repeat when meshes share a material
        obj['flver_mesh_index'] = mesh_index
        add_mesh_values(obj, flver_data, flver_mesh, inflated_mesh.vertices)

    if import_dummies:
        create_dummies(collection, flver_data.dummies, armature, node_worlds, z_up, parent_to_attach)

    time_end = time.perf_counter()
    print(f"FLVER import completed in {time_end - time_start:.2f}s")

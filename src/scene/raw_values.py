# Keeps the FLVER's own values as custom properties (and the Bitangent as attributes), exactly as the file
# stores them: in FLVER space, with no axis change, for tools and checks that need the file's numbers

from ..flver.model import Endianness, Mesh, TextEncoding
from .armature import NODE_INDEX


def add_header_values(collection, header):
    """
    Keep the file header's values on the model's collection.

    Parameters
    ----------
    collection : bpy.types.Collection
        The collection the import made for the model.
    header : Header
        The FLVER header.
    """
    collection['flver_version'] = header.version
    collection['flver_big_endian'] = header.endianness == Endianness.BIG
    collection['flver_unicode'] = header.text_encoding == TextEncoding.UTF_16
    collection['flver_bounding_box_min'] = list(header.bounding_box_min)
    collection['flver_bounding_box_max'] = list(header.bounding_box_max)
    collection['flver_unk4a'] = bool(header.unk4A)
    collection['flver_unk4c'] = header.unk4C
    collection['flver_unk5c'] = header.unk5C
    collection['flver_unk5d'] = header.unk5D
    collection['flver_unk68'] = header.unk68
    collection['flver_default_vertex_index_size'] = header.default_vertex_index_size


def add_node_values(armature, nodes):
    """
    Keep each node's values on its bone: flags, transform as stored (rotation as Euler XZY radians),
    bounding box and links.

    Parameters
    ----------
    armature : bpy.types.Object
        The armature the import made; its bones carry ``flver_node_index``.
    nodes : list of Bone
        The FLVER's nodes.
    """
    for bone in armature.data.bones:
        node = nodes[bone[NODE_INDEX]]
        bone['flver_node_flags'] = node.unk3C
        bone['flver_translation'] = list(node.translation)
        bone['flver_rotation'] = list(node.rotation)
        bone['flver_scale'] = list(node.scale)
        bone['flver_bounding_box_min'] = list(node.bounding_box_min)
        bone['flver_bounding_box_max'] = list(node.bounding_box_max)
        bone['flver_parent_index'] = node.parent_index
        bone['flver_child_index'] = node.child_index
        bone['flver_next_sibling_index'] = node.next_sibling_index
        bone['flver_previous_sibling_index'] = node.previous_sibling_index


def vertex_layout_text(layout):
    """One vertex buffer's layout as text: ``"POSITION:FLOAT3, NORMAL:UBYTE4, ..."``."""
    return ', '.join(f'{m.attribute_type.name}:{m.data_type.name}' for m in layout)


def add_mesh_values(obj, flver, flver_mesh, vertices):
    """
    Keep a mesh's values on its object, and its Bitangent as two attributes.

    Parameters
    ----------
    obj : bpy.types.Object
        The mesh object.
    flver : Flver
        The whole file, for the mesh's material, face sets and vertex layouts.
    flver_mesh : Mesh
        The FLVER mesh.
    vertices : InflatedMesh.Vertices
        The decoded vertices, for the Bitangent.
    """
    material = flver.materials[flver_mesh.material_index]
    obj['flver_dynamic'] = flver_mesh.dynamic_mode == Mesh.DynamicMode.DYNAMIC
    obj['flver_mesh_node_index'] = flver_mesh.default_bone_index
    obj['flver_bone_indices'] = list(flver_mesh.bone_indices)
    obj['flver_mesh_material_index'] = flver_mesh.material_index
    obj['flver_material_name'] = material.name
    obj['flver_mtd_path'] = material.mtd_path
    obj['flver_material_index'] = material.index
    # As hex text: flags such as motion blur (0x80000000) don't fit Blender's 32-bit integer properties
    obj['flver_face_set_flags'] = [f'0x{flver.index_buffers[i].flags:08X}' for i in flver_mesh.index_buffer_indices]
    obj['flver_vertex_layouts'] = [
        vertex_layout_text(flver.vertex_buffer_structs[flver.vertex_buffers[i].struct_index])
        for i in flver_mesh.vertex_buffer_indices]
    add_bitangent(obj.data, vertices.bitangents)


def add_bitangent(mesh, bitangents):
    """
    Keep the vertex Bitangent field as read: ``flver_bitangent`` (XYZ) and ``flver_bitangent_w`` (W), with
    no axis change; nothing when the layout has no Bitangent member.

    Parameters
    ----------
    mesh : bpy.types.Mesh
        The mesh, with its vertices.
    bitangents : list
        Per vertex ``(x, y, z, w)``, or None.
    """
    if any(b is None for b in bitangents):
        return
    xyz = mesh.attributes.new('flver_bitangent', 'FLOAT_VECTOR', 'POINT')
    xyz.data.foreach_set('vector', [c for b in bitangents for c in b[:3]])
    w = mesh.attributes.new('flver_bitangent_w', 'FLOAT', 'POINT')
    w.data.foreach_set('value', [b[3] for b in bitangents])

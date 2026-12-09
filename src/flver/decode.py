# Turns the parsed FLVER structures into per-mesh face and vertex lists

import struct

from .model import InflatedMesh, IndexBuffer, VertexBufferStructMember


# Strip index that starts a new strip, when the mesh has fewer vertices than this
RESTART = 0xFFFF


def triangulate(index_buffer, vertex_count):
    """
    The triangles of a face set, without degenerate ones.

    Follows SoulsFormats' ``FaceSet.Triangulate``: a strip alternates its
    winding, and an index of 0xFFFF restarts it when the mesh has fewer than
    0xFFFF vertices. Triangles that repeat a vertex are dropped, from lists
    too: Blender cannot hold them (an import of such a mesh crashed Blender).

    Parameters
    ----------
    index_buffer : IndexBuffer
        The face set.
    vertex_count : int
        The mesh's vertex count.

    Returns
    -------
    list of tuple
        ``(a, b, c)`` vertex indices per triangle, in file order.
    """
    idx = index_buffer.indices
    if index_buffer.primitive_mode == IndexBuffer.PrimitiveMode.TRIANGLES:
        triangles = [tuple(idx[i:i + 3]) for i in range(0, len(idx) - 2, 3)]
    else:
        triangles = []
        restarts = vertex_count < RESTART
        flip = False
        for i in range(len(idx) - 2):
            a, b, c = idx[i], idx[i + 1], idx[i + 2]
            if restarts and RESTART in (a, b, c):
                flip = False
                continue
            triangles.append((c, b, a) if flip else (a, b, c))
            flip = not flip
    return [t for t in triangles if t[0] != t[1] and t[1] != t[2] and t[2] != t[0]]


_AT = VertexBufferStructMember.AttributeType
_DT = VertexBufferStructMember.DataType

# Members that hold one value per vertex. When a mesh's vertex buffers hold the
# same one twice, the later buffer's value stands, as in SoulsFormats' Vertex.Read.
PER_VERTEX = {
    _AT.POSITION: 'positions',
    _AT.BONE_WEIGHTS: 'bone_weights',
    _AT.BONE_INDICES: 'bone_indices',
}

# UV member types that hold two UV sets (SoulsFormats adds two UVs for each)
TWO_UV_SETS = {_DT.FLOAT4, _DT.UBYTE4_NORM, _DT.SHORT4, _DT.HALF4}


def inflate_vertex_buffer(vertex_buffer, vertices, layout, version):
    """
    Decode one vertex buffer into a mesh's vertex lists.

    Parameters
    ----------
    vertex_buffer : VertexBuffer
        The buffer, with ``vertex_count`` vertices.
    vertices : InflatedMesh.Vertices
        The mesh's lists, made for ``vertex_count`` vertices. Position, bone
        weights and bone indices are set per vertex; each UV member adds one
        or two UV sets to ``uv_sets``.
    layout : list of VertexBufferStructMember
        The buffer's member layout.
    version : int
        The FLVER version.
    """
    struct_size = sum(member.size() for member in layout)
    if vertex_buffer.struct_size != struct_size:
        print(f"Warning: struct size mismatch (expected {vertex_buffer.struct_size}, calculated {struct_size})")
    assert len(vertex_buffer.buffer_data) % vertex_buffer.struct_size == 0

    count = vertex_buffer.vertex_count
    for member in layout:
        if member.attribute_type in PER_VERTEX:
            target = getattr(vertices, PER_VERTEX[member.attribute_type])
            for i in range(count):
                target[i] = unpack(member, vertex_buffer.buffer_data, i * vertex_buffer.struct_size, version)
        elif member.attribute_type == _AT.UV:
            values = [unpack(member, vertex_buffer.buffer_data, i * vertex_buffer.struct_size, version)
                      for i in range(count)]
            vertices.uv_sets.append([tuple(v[0:2]) for v in values])
            if member.data_type in TWO_UV_SETS:
                vertices.uv_sets.append([tuple(v[2:4]) for v in values])


def unpack(member, buf, offset, version):
    if version >= 0x2000F:
        uv_divisor = 2048.0
    else:
        uv_divisor = 1024.0
    offset += member.struct_offset

    # Float types
    if member.data_type == VertexBufferStructMember.DataType.FLOAT1:
        return struct.unpack_from("f", buf, offset)[0]
    if member.data_type == VertexBufferStructMember.DataType.FLOAT2:
        return tuple(struct.unpack_from("ff", buf, offset))
    if member.data_type == VertexBufferStructMember.DataType.FLOAT3:
        return tuple(struct.unpack_from("fff", buf, offset))
    if member.data_type == VertexBufferStructMember.DataType.FLOAT4:
        return tuple(struct.unpack_from("ffff", buf, offset))

    # Byte types
    if member.data_type in {VertexBufferStructMember.DataType.COLOR, VertexBufferStructMember.DataType.UBYTE4}:
        return tuple(struct.unpack_from("BBBB", buf, offset))
    if member.data_type == VertexBufferStructMember.DataType.BYTE4:
        return tuple(struct.unpack_from("bbbb", buf, offset))
    if member.data_type == VertexBufferStructMember.DataType.UBYTE4_NORM:
        values = struct.unpack_from("BBBB", buf, offset)
        return tuple(v / 255.0 for v in values)
    if member.data_type == VertexBufferStructMember.DataType.BYTE4_NORM:
        values = struct.unpack_from("bbbb", buf, offset)
        return tuple(v / 127.0 for v in values)
    if member.data_type == VertexBufferStructMember.DataType.BYTE4E:
        return tuple(struct.unpack_from("BBBB", buf, offset))

    # Short types (used for UV coordinates and bone indices)
    if member.data_type == VertexBufferStructMember.DataType.SHORT2:
        uv = struct.unpack_from("hh", buf, offset)
        return tuple(component / uv_divisor for component in uv)
    if member.data_type == VertexBufferStructMember.DataType.SHORT4:
        uv = struct.unpack_from("hhhh", buf, offset)
        return tuple(component / uv_divisor for component in uv)
    if member.data_type == VertexBufferStructMember.DataType.USHORT2:
        uv = struct.unpack_from("HH", buf, offset)
        return tuple(component / uv_divisor for component in uv)
    if member.data_type == VertexBufferStructMember.DataType.USHORT4:
        return tuple(struct.unpack_from("HHHH", buf, offset))
    if member.data_type == VertexBufferStructMember.DataType.SHORT4_NORM:
        values = struct.unpack_from("hhhh", buf, offset)
        return tuple(v / 32767.0 for v in values)

    # Half precision floats
    if member.data_type == VertexBufferStructMember.DataType.HALF2:
        return tuple(struct.unpack_from("ee", buf, offset))
    if member.data_type == VertexBufferStructMember.DataType.HALF4:
        return tuple(struct.unpack_from("eeee", buf, offset))

    raise Exception(f'Unsupported type {member.data_type}')


# For every mesh, combine all index buffers into a single index buffer and
# all vertex buffer attributes into individual corresponding attribute
# lists.
def inflate(flver):
    return [inflate_mesh(flver, mesh) for mesh in flver.meshes]


def inflate_mesh(flver, mesh):
    """
    One mesh's triangles and vertex data.

    Returns
    -------
    InflatedMesh or None
        None when the mesh has nothing to draw: no main face set (flags 0;
        the others are LOD and motion-blur copies), or only degenerate
        triangles, as mods use to hide a mesh. A line says so in the console.
    """
    mesh_index = flver.meshes.index(mesh)

    vertex_buffers = [
        flver.vertex_buffers[index] for index in mesh.vertex_buffer_indices
    ]
    assert len(vertex_buffers) > 0
    result = InflatedMesh(vertex_buffers[0].vertex_count)

    # The main face set: the first with no flags at all
    main = [flver.index_buffers[index] for index in mesh.index_buffer_indices
            if flver.index_buffers[index].flags == 0]
    if not main:
        print(f"Mesh {mesh_index} has no main face set; skipped")
        return None
    result.faces.extend(triangulate(main[0], vertex_buffers[0].vertex_count))
    if not result.faces:
        print(f"Mesh {mesh_index} has no triangles that are not degenerate; skipped")
        return None

    # Parse vertex buffer attributes
    for vertex_buffer in vertex_buffers:
        layout = flver.vertex_buffer_structs[vertex_buffer.struct_index]
        inflate_vertex_buffer(vertex_buffer, result.vertices, layout,
                              flver.header.version)

    return result

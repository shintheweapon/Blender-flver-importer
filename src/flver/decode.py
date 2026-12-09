# Turns the parsed FLVER structures into per-mesh face and vertex lists

import struct

from .model import InflatedMesh, IndexBuffer, VertexBufferStructMember


def triangulate(index_buffer, faces):
    if index_buffer.primitive_mode == IndexBuffer.PrimitiveMode.TRIANGLES:
        for i in range(0, len(index_buffer.indices), 3):
            faces.append(tuple(index_buffer.indices[i:i + 3]))
    else:
        direction = -1
        f1 = index_buffer.indices[0]
        f2 = index_buffer.indices[1]
        for i in range(2, len(index_buffer.indices)):
            f3 = index_buffer.indices[i]
            direction *= -1
            if f1 != f2 and f2 != f3 and f3 != f1:
                if direction > 0:
                    faces.append((f1, f2, f3))
                else:
                    faces.append((f1, f3, f2))
            f1 = f2
            f2 = f3


def inflate_vertex_buffer(vertex_buffer, vertices, layout, version):
    struct_size = sum(member.size() for member in layout)
    if vertex_buffer.struct_size != struct_size:
        print(f"Warning: struct size mismatch (expected {vertex_buffer.struct_size}, calculated {struct_size})")
    assert len(vertex_buffer.buffer_data) % vertex_buffer.struct_size == 0

    # For now, only select from a limited set of attributes: POSITION,
    # BONE_WEIGHTS, BONE_INDICES, and UV.
    struct_members = [
        member for member in layout if member.attribute_type in {
            VertexBufferStructMember.AttributeType.POSITION,
            VertexBufferStructMember.AttributeType.BONE_WEIGHTS,
            VertexBufferStructMember.AttributeType.BONE_INDICES,
            VertexBufferStructMember.AttributeType.UV,
        }
    ]

    attribute_map = {
        VertexBufferStructMember.AttributeType.POSITION:
        vertices.positions,
        VertexBufferStructMember.AttributeType.BONE_WEIGHTS:
        vertices.bone_weights,
        VertexBufferStructMember.AttributeType.BONE_INDICES:
        vertices.bone_indices,
        VertexBufferStructMember.AttributeType.UV: 
        vertices.uv,
    }
    for member in struct_members:
        for i in range(vertex_buffer.vertex_count):
            data = unpack(member, vertex_buffer.buffer_data, i * vertex_buffer.struct_size, version)
            attribute_map[member.attribute_type].append(data)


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
    result = InflatedMesh()

    # Triangulate faces
    index_buffers = [
        flver.index_buffers[index] for index in mesh.index_buffer_indices
        if len(flver.index_buffers[index].detail_flags) == 0
    ]
    if len(index_buffers) == 0:
        return None
    assert len(index_buffers) == 1
    triangulate(index_buffers[0], result.faces)

    # Parse vertex buffer attributes
    vertex_buffers = [
        flver.vertex_buffers[index] for index in mesh.vertex_buffer_indices
    ]
    assert len(vertex_buffers) > 0
    for vertex_buffer in vertex_buffers:
        layout = flver.vertex_buffer_structs[vertex_buffer.struct_index]
        inflate_vertex_buffer(vertex_buffer, result.vertices, layout,
                              flver.header.version)

    return result

# Turns the parsed FLVER structures into per-mesh face and vertex lists

import struct

from .. import messages
from .errors import FlverError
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


# --- Member decoders, after SoulsFormats' FLVER.Vertex.Read -----------------
# Each takes (buffer, offset, uv_factor) and returns the member's value.

def _ints(fmt):
    return lambda buf, o, f: tuple(struct.unpack_from('<' + fmt, buf, o))


def _byte_norm(b):
    """SoulsFormats' ReadByteNorm: (byte - 127) / 127."""
    return (b - 127) / 127.0


def _normal_from_bytes(buf, o, f):
    """XYZ as ReadByteNorm, then W as a byte (Color, UByte4, UByte4Norm, Byte4E normals)."""
    x, y, z, w = struct.unpack_from('<BBBB', buf, o)
    return (_byte_norm(x), _byte_norm(y), _byte_norm(z)), w


def _normal_byte4(buf, o, f):
    """W as a byte first, then Z, Y, X as signed bytes / 127 (Byte4 normals)."""
    w, z, y, x = struct.unpack_from('<Bbbb', buf, o)
    return (x / 127.0, y / 127.0, z / 127.0), w


def _normal_short4_norm(buf, o, f):
    x, y, z, w = struct.unpack_from('<hhhh', buf, o)
    return (x / 32767.0, y / 32767.0, z / 32767.0), w


def _normal_half4(buf, o, f):
    """SoulsFormats' ReadUShortNormXYZ: (ushort - 32767) / 32767, then W as an int16."""
    x, y, z = struct.unpack_from('<HHH', buf, o)
    w, = struct.unpack_from('<h', buf, o + 6)
    return ((x - 32767) / 32767.0, (y - 32767) / 32767.0, (z - 32767) / 32767.0), w


def _f32(x):
    """The nearest float32 value."""
    return struct.unpack('<f', struct.pack('<f', x))[0]


def _normal_ushort4(buf, o, f):
    """SoulsFormats' ReadShortNormXYZAC6: int16 / 127 - 1 in float32 steps, then W as an int16."""
    x, y, z, w = struct.unpack_from('<hhhh', buf, o)
    return tuple(_f32(_f32(c / 127.0) - 1.0) for c in (x, y, z)), w


def _normal_float4(buf, o, f):
    x, y, z, w = struct.unpack_from('<ffff', buf, o)
    return (x, y, z), int(w)


def _weights_short4(buf, o, f):
    """Unsigned shorts with the top bit flipped, / 65535."""
    return tuple(((v - 0x8000) if v >= 0x8000 else (v + 0x8000)) / 65535.0
                 for v in struct.unpack_from('<HHHH', buf, o))


def _uv_int16_pair(buf, o, f):
    """Two int16 / uv_factor: SoulsFormats reads Color, UByte4, Byte4, Short2 and Half2 UVs this way."""
    u, v = struct.unpack_from('<hh', buf, o)
    return (u / f, v / f)


def _uv_int16_two_pairs(buf, o, f):
    a, b, c, d = struct.unpack_from('<hhhh', buf, o)
    return (a / f, b / f, c / f, d / f)


def _byte_norm4(buf, o, f):
    """SoulsFormats' ReadByteNormXYZW: (byte - 127) / 127 for each of X, Y, Z, W."""
    return tuple(_byte_norm(b) for b in struct.unpack_from('<BBBB', buf, o))


def _tangent_sbyte4(buf, o, f):
    """SoulsFormats' ReadSByteNormWZYX: signed bytes / 127, stored W, Z, Y, X."""
    w, z, y, x = struct.unpack_from('<bbbb', buf, o)
    return (x / 127.0, y / 127.0, z / 127.0, w / 127.0)


def _color_bytes(buf, o, f):
    """SoulsFormats' ReadByteRGBA: R, G, B, A bytes / 255."""
    return tuple(b / 255.0 for b in struct.unpack_from('<BBBB', buf, o))


DECODERS = {
    (_AT.POSITION, _DT.FLOAT3): lambda buf, o, f: struct.unpack_from('<fff', buf, o),
    (_AT.POSITION, _DT.FLOAT4): lambda buf, o, f: struct.unpack_from('<fff', buf, o),

    (_AT.BONE_WEIGHTS, _DT.COLOR): lambda buf, o, f: tuple(b / 127.0 for b in struct.unpack_from('<bbbb', buf, o)),
    (_AT.BONE_WEIGHTS, _DT.UBYTE4_NORM): lambda buf, o, f: tuple(b / 255.0 for b in struct.unpack_from('<BBBB', buf, o)),
    (_AT.BONE_WEIGHTS, _DT.SHORT4): _weights_short4,
    (_AT.BONE_WEIGHTS, _DT.SHORT4_NORM): lambda buf, o, f: tuple(s / 32767.0 for s in struct.unpack_from('<hhhh', buf, o)),

    (_AT.BONE_INDICES, _DT.UBYTE4): _ints('BBBB'),
    (_AT.BONE_INDICES, _DT.USHORT2): lambda buf, o, f: struct.unpack_from('<HH', buf, o) + (0, 0),
    (_AT.BONE_INDICES, _DT.USHORT4): _ints('HHHH'),
    (_AT.BONE_INDICES, _DT.BYTE4E): _ints('BBBB'),
    (_AT.BONE_INDICES, _DT.BYTE4): _ints('BBBB'),

    (_AT.NORMAL, _DT.FLOAT3): lambda buf, o, f: (struct.unpack_from('<fff', buf, o), 0),
    (_AT.NORMAL, _DT.FLOAT4): _normal_float4,
    (_AT.NORMAL, _DT.COLOR): _normal_from_bytes,
    (_AT.NORMAL, _DT.UBYTE4): _normal_from_bytes,
    (_AT.NORMAL, _DT.UBYTE4_NORM): _normal_from_bytes,
    (_AT.NORMAL, _DT.BYTE4E): _normal_from_bytes,
    (_AT.NORMAL, _DT.BYTE4): _normal_byte4,
    (_AT.NORMAL, _DT.SHORT4_NORM): _normal_short4_norm,
    (_AT.NORMAL, _DT.HALF4): _normal_half4,
    (_AT.NORMAL, _DT.USHORT4): _normal_ushort4,

    (_AT.UV, _DT.FLOAT2): lambda buf, o, f: struct.unpack_from('<ff', buf, o),
    (_AT.UV, _DT.FLOAT3): lambda buf, o, f: struct.unpack_from('<ff', buf, o),
    (_AT.UV, _DT.FLOAT4): lambda buf, o, f: struct.unpack_from('<ffff', buf, o),
    (_AT.UV, _DT.COLOR): _uv_int16_pair,
    (_AT.UV, _DT.UBYTE4): _uv_int16_pair,
    (_AT.UV, _DT.BYTE4): _uv_int16_pair,
    (_AT.UV, _DT.UBYTE4_NORM): lambda buf, o, f: tuple(b / 255.0 for b in struct.unpack_from('<BBBB', buf, o)),
    (_AT.UV, _DT.SHORT2): _uv_int16_pair,
    (_AT.UV, _DT.HALF2): _uv_int16_pair,
    (_AT.UV, _DT.SHORT4): _uv_int16_two_pairs,
    (_AT.UV, _DT.HALF4): _uv_int16_two_pairs,

    (_AT.TANGENT, _DT.FLOAT4): lambda buf, o, f: struct.unpack_from('<ffff', buf, o),
    (_AT.TANGENT, _DT.COLOR): _byte_norm4,
    (_AT.TANGENT, _DT.UBYTE4): _byte_norm4,
    (_AT.TANGENT, _DT.UBYTE4_NORM): _byte_norm4,
    (_AT.TANGENT, _DT.BYTE4E): _byte_norm4,
    (_AT.TANGENT, _DT.BYTE4_NORM): _tangent_sbyte4,
    (_AT.TANGENT, _DT.SHORT4_NORM): lambda buf, o, f: tuple(s / 32767.0 for s in struct.unpack_from('<hhhh', buf, o)),

    (_AT.VERTEX_COLOR, _DT.FLOAT4): lambda buf, o, f: struct.unpack_from('<ffff', buf, o),
    (_AT.VERTEX_COLOR, _DT.COLOR): _color_bytes,
    (_AT.VERTEX_COLOR, _DT.UBYTE4_NORM): _color_bytes,

    (_AT.BITANGENT, _DT.COLOR): _byte_norm4,
    (_AT.BITANGENT, _DT.UBYTE4): _byte_norm4,
    (_AT.BITANGENT, _DT.UBYTE4_NORM): _byte_norm4,
    (_AT.BITANGENT, _DT.BYTE4E): _byte_norm4,
}

# Members kept one value per vertex. When a mesh's vertex buffers hold the same
# one twice, the later buffer's value stands, as in SoulsFormats' Vertex.Read.
PER_VERTEX = {
    _AT.POSITION: 'positions',
    _AT.BONE_WEIGHTS: 'bone_weights',
    _AT.BONE_INDICES: 'bone_indices',
    _AT.BITANGENT: 'bitangents',
}

# UV member types that hold two UV sets (SoulsFormats adds two UVs for each)
TWO_UV_SETS = {_DT.FLOAT4, _DT.UBYTE4_NORM, _DT.SHORT4, _DT.HALF4}


def uv_factor(version):
    """The divisor of packed UVs: 2048 from version 0x2000E, else 1024 (SoulsFormats' VertexBuffer)."""
    return 2048.0 if version >= 0x2000E else 1024.0


def decoder(member):
    """
    The decoder of one layout member.

    Raises
    ------
    FlverError
        When SoulsFormats does not read this semantic and type pair either.
    """
    try:
        return DECODERS[(member.attribute_type, member.data_type)]
    except KeyError:
        raise FlverError(messages.UNSUPPORTED_MEMBER, semantic=member.attribute_type.name,
                         type=member.data_type.name) from None


# Semantics read (every semantic SoulsFormats' Vertex.Read reads)
READ = set(PER_VERTEX) | {_AT.NORMAL, _AT.UV, _AT.TANGENT, _AT.VERTEX_COLOR}

# Semantics that add one set per member, as SoulsFormats' Vertex.Tangents and Vertex.Colors do
SETS = {_AT.TANGENT: 'tangents', _AT.VERTEX_COLOR: 'colors'}


def check_members_fit(vertex_buffer, layout):
    """
    Check that every member read ends inside the buffer, for every vertex.

    Parameters
    ----------
    vertex_buffer : VertexBuffer
        The buffer, with ``vertex_count`` vertices of ``struct_size`` bytes.
    layout : list of VertexBufferStructMember
        The buffer's member layout.

    Raises
    ------
    FlverError
        When a member of the last vertex ends past the buffer.
    """
    count = vertex_buffer.vertex_count
    if count == 0:
        return
    last = (count - 1) * vertex_buffer.struct_size
    for member in layout:
        if member.attribute_type in READ and last + member.struct_offset + member.size() > len(vertex_buffer.buffer_data):
            raise FlverError(messages.FILE_ENDS_EARLY)


def inflate_vertex_buffer(vertex_buffer, vertices, layout, version):
    """
    Decode one vertex buffer into a mesh's vertex lists.

    Parameters
    ----------
    vertex_buffer : VertexBuffer
        The buffer, with ``vertex_count`` vertices.
    vertices : InflatedMesh.Vertices
        The mesh's lists, made for ``vertex_count`` vertices. Position, bone
        weights, bone indices, bitangent, normal and normal W are set per vertex; each
        UV member adds one or two UV sets to ``uv_sets``, each tangent member
        a set to ``tangents`` and each colour member a set to ``colors``.
    layout : list of VertexBufferStructMember
        The buffer's member layout.
    version : int
        The FLVER version.

    Raises
    ------
    FlverError
        When a member read for the last vertex would end past the buffer:
        the header gives a buffer shorter than its vertices.
    """
    struct_size = sum(member.size() for member in layout)
    if vertex_buffer.struct_size != struct_size:
        print(f"Warning: struct size mismatch (expected {vertex_buffer.struct_size}, calculated {struct_size})")
    check_members_fit(vertex_buffer, layout)
    assert len(vertex_buffer.buffer_data) % vertex_buffer.struct_size == 0

    count = vertex_buffer.vertex_count
    stride = vertex_buffer.struct_size
    buf = vertex_buffer.buffer_data
    factor = uv_factor(version)
    for member in layout:
        if member.attribute_type not in READ:
            continue
        decode = decoder(member)
        values = [decode(buf, i * stride + member.struct_offset, factor) for i in range(count)]
        if member.attribute_type in PER_VERTEX:
            getattr(vertices, PER_VERTEX[member.attribute_type])[:] = [tuple(v) for v in values]
        elif member.attribute_type == _AT.NORMAL:
            vertices.normals[:] = [tuple(n) for n, w in values]
            vertices.normal_w[:] = [w for n, w in values]
        elif member.attribute_type in SETS:
            getattr(vertices, SETS[member.attribute_type]).append([tuple(v) for v in values])
        else:
            vertices.uv_sets.append([tuple(v[0:2]) for v in values])
            if member.data_type in TWO_UV_SETS:
                vertices.uv_sets.append([tuple(v[2:4]) for v in values])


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

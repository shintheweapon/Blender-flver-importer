# Turns the parsed FLVER structures into per-mesh face and vertex lists

import gc

import numpy as np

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
# Each takes (raw, uv_factor): raw holds the member's bytes, one row per vertex
# (uint8, count x member size). It returns one row of values per vertex, in
# float64 or int64, with the arithmetic SoulsFormats uses, step for step; a
# normal decoder returns (XYZ rows, list of W). Integers divide as Python's
# int / float does: the int widened to a double, then one division.

def _f64(values):
    """The values widened to float64 (exact for float32 and small integers)."""
    return values.astype(np.float64)


def _f32(values):
    """Each value rounded to the nearest float32, then widened back to float64."""
    return values.astype(np.float32).astype(np.float64)


def _ints(dtype, n):
    """The first ``n`` values of type ``dtype`` (little-endian), as int64."""
    return lambda raw, f: raw.view(dtype)[:, :n].astype(np.int64)


def _floats(n):
    """The first ``n`` float32 values, widened."""
    return lambda raw, f: _f64(raw.view('<f4')[:, :n])


def _byte_norm(raw):
    """SoulsFormats' ReadByteNorm: (byte - 127) / 127."""
    return _f64(raw.astype(np.int64) - 127) / 127.0


def _indices_ushort2(raw, f):
    """Two unsigned shorts, then two zeros."""
    pairs = raw.view('<u2').astype(np.int64)
    return np.hstack([pairs, np.zeros((len(pairs), 2), dtype=np.int64)])


def _normal_from_bytes(raw, f):
    """XYZ as ReadByteNorm, then W as a byte (Color, UByte4, UByte4Norm, Byte4E normals)."""
    return _byte_norm(raw[:, :3]), raw[:, 3].astype(np.int64).tolist()


def _normal_byte4(raw, f):
    """W as a byte first, then Z, Y, X as signed bytes / 127 (Byte4 normals)."""
    signed = raw.view('i1')
    return _f64(signed[:, [3, 2, 1]]) / 127.0, raw[:, 0].astype(np.int64).tolist()


def _normal_short4_norm(raw, f):
    shorts = raw.view('<i2')
    return _f64(shorts[:, :3]) / 32767.0, shorts[:, 3].astype(np.int64).tolist()


def _normal_half4(raw, f):
    """SoulsFormats' ReadUShortNormXYZ: (ushort - 32767) / 32767, then W as an int16."""
    xyz = _f64(raw.view('<u2')[:, :3].astype(np.int64) - 32767) / 32767.0
    return xyz, raw.view('<i2')[:, 3].astype(np.int64).tolist()


def _normal_ushort4(raw, f):
    """SoulsFormats' ReadShortNormXYZAC6: int16 / 127 - 1 in float32 steps, then W as an int16."""
    shorts = raw.view('<i2')
    xyz = _f32(_f32(_f64(shorts[:, :3]) / 127.0) - 1.0)
    return xyz, shorts[:, 3].astype(np.int64).tolist()


def _normal_float3(raw, f):
    xyz = _f64(raw.view('<f4')[:, :3])
    return xyz, [0] * len(xyz)


def _normal_float4(raw, f):
    """XYZ, then W truncated by Python's int(), which raises on NaN and infinity as SoulsFormats' cast can't."""
    floats = _f64(raw.view('<f4'))
    return floats[:, :3], [int(w) for w in floats[:, 3].tolist()]


def _weights_short4(raw, f):
    """Unsigned shorts with the top bit flipped, / 65535."""
    return _f64(raw.view('<u2').astype(np.int64) ^ 0x8000) / 65535.0


def _divided(dtype, n, divisor):
    """The first ``n`` values of type ``dtype``, each / ``divisor``."""
    return lambda raw, f: _f64(raw.view(dtype)[:, :n]) / divisor


def _uv_int16(n):
    """``n`` int16 / uv_factor: SoulsFormats reads Color, UByte4, Byte4, Short2, Half2, Short4 and Half4 UVs this way."""
    return lambda raw, f: _f64(raw.view('<i2')[:, :n]) / f


def _byte_norm4(raw, f):
    """SoulsFormats' ReadByteNormXYZW: (byte - 127) / 127 for each of X, Y, Z, W."""
    return _byte_norm(raw)


def _tangent_sbyte4(raw, f):
    """SoulsFormats' ReadSByteNormWZYX: signed bytes / 127, stored W, Z, Y, X."""
    return _f64(raw.view('i1')[:, [3, 2, 1, 0]]) / 127.0


DECODERS = {
    (_AT.POSITION, _DT.FLOAT3): _floats(3),
    (_AT.POSITION, _DT.FLOAT4): _floats(3),

    (_AT.BONE_WEIGHTS, _DT.COLOR): _divided('i1', 4, 127.0),
    (_AT.BONE_WEIGHTS, _DT.UBYTE4_NORM): _divided('u1', 4, 255.0),
    (_AT.BONE_WEIGHTS, _DT.SHORT4): _weights_short4,
    (_AT.BONE_WEIGHTS, _DT.SHORT4_NORM): _divided('<i2', 4, 32767.0),

    (_AT.BONE_INDICES, _DT.UBYTE4): _ints('u1', 4),
    (_AT.BONE_INDICES, _DT.USHORT2): _indices_ushort2,
    (_AT.BONE_INDICES, _DT.USHORT4): _ints('<u2', 4),
    (_AT.BONE_INDICES, _DT.BYTE4E): _ints('u1', 4),
    (_AT.BONE_INDICES, _DT.BYTE4): _ints('u1', 4),

    (_AT.NORMAL, _DT.FLOAT3): _normal_float3,
    (_AT.NORMAL, _DT.FLOAT4): _normal_float4,
    (_AT.NORMAL, _DT.COLOR): _normal_from_bytes,
    (_AT.NORMAL, _DT.UBYTE4): _normal_from_bytes,
    (_AT.NORMAL, _DT.UBYTE4_NORM): _normal_from_bytes,
    (_AT.NORMAL, _DT.BYTE4E): _normal_from_bytes,
    (_AT.NORMAL, _DT.BYTE4): _normal_byte4,
    (_AT.NORMAL, _DT.SHORT4_NORM): _normal_short4_norm,
    (_AT.NORMAL, _DT.HALF4): _normal_half4,
    (_AT.NORMAL, _DT.USHORT4): _normal_ushort4,

    (_AT.UV, _DT.FLOAT2): _floats(2),
    (_AT.UV, _DT.FLOAT3): _floats(2),
    (_AT.UV, _DT.FLOAT4): _floats(4),
    (_AT.UV, _DT.COLOR): _uv_int16(2),
    (_AT.UV, _DT.UBYTE4): _uv_int16(2),
    (_AT.UV, _DT.BYTE4): _uv_int16(2),
    (_AT.UV, _DT.UBYTE4_NORM): _divided('u1', 4, 255.0),
    (_AT.UV, _DT.SHORT2): _uv_int16(2),
    (_AT.UV, _DT.HALF2): _uv_int16(2),
    (_AT.UV, _DT.SHORT4): _uv_int16(4),
    (_AT.UV, _DT.HALF4): _uv_int16(4),

    (_AT.TANGENT, _DT.FLOAT4): _floats(4),
    (_AT.TANGENT, _DT.COLOR): _byte_norm4,
    (_AT.TANGENT, _DT.UBYTE4): _byte_norm4,
    (_AT.TANGENT, _DT.UBYTE4_NORM): _byte_norm4,
    (_AT.TANGENT, _DT.BYTE4E): _byte_norm4,
    (_AT.TANGENT, _DT.BYTE4_NORM): _tangent_sbyte4,
    (_AT.TANGENT, _DT.SHORT4_NORM): _divided('<i2', 4, 32767.0),

    (_AT.VERTEX_COLOR, _DT.FLOAT4): _floats(4),
    (_AT.VERTEX_COLOR, _DT.COLOR): _divided('u1', 4, 255.0),
    (_AT.VERTEX_COLOR, _DT.UBYTE4_NORM): _divided('u1', 4, 255.0),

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

    factor = uv_factor(version)
    for member in layout:
        if member.attribute_type not in READ:
            continue
        decode = decoder(member)
        values = decode(member_bytes(vertex_buffer, member), factor)
        if member.attribute_type in PER_VERTEX:
            getattr(vertices, PER_VERTEX[member.attribute_type])[:] = rows(values)
        elif member.attribute_type == _AT.NORMAL:
            normals, normal_w = values
            vertices.normals[:] = rows(normals)
            vertices.normal_w[:] = normal_w
        elif member.attribute_type in SETS:
            getattr(vertices, SETS[member.attribute_type]).append(rows(values))
        else:
            vertices.uv_sets.append(rows(values[:, 0:2]))
            if member.data_type in TWO_UV_SETS:
                vertices.uv_sets.append(rows(values[:, 2:4]))


def member_bytes(vertex_buffer, member):
    """
    One member's bytes for every vertex of a buffer.

    Parameters
    ----------
    vertex_buffer : VertexBuffer
        The buffer; :func:`check_members_fit` has checked that the member
        ends inside it for every vertex.
    member : VertexBufferStructMember
        The member.

    Returns
    -------
    numpy.ndarray
        uint8, one row of the member's ``size()`` bytes per vertex, a copy.
    """
    data = np.frombuffer(vertex_buffer.buffer_data, dtype=np.uint8)
    view = np.lib.stride_tricks.as_strided(
        data[member.struct_offset:], shape=(vertex_buffer.vertex_count, member.size()),
        strides=(vertex_buffer.struct_size, 1), writeable=False)
    return np.ascontiguousarray(view)


def rows(values):
    """Per vertex, a tuple of Python floats or ints, as the vertex lists hold them."""
    return list(map(tuple, values.tolist()))


def inflate(flver):
    """
    Every mesh's triangles and vertex lists (see :func:`inflate_mesh`).

    Python's garbage collector is paused while decoding: the decoder makes
    millions of small tuples, and the collector would scan them again and
    again (most of the decoding time on a large file). Nothing it decodes
    holds a reference cycle, and the values are the same either way. The
    collector's earlier state is restored afterwards, also when decoding
    fails.

    Returns
    -------
    list
        Per mesh, an InflatedMesh or None.
    """
    was_enabled = gc.isenabled()
    gc.disable()
    try:
        return [inflate_mesh(flver, mesh) for mesh in flver.meshes]
    finally:
        if was_enabled:
            gc.enable()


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

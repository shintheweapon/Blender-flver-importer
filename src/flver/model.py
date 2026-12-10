# The FLVER data classes, as the reader fills them

from enum import Enum


class Endianness(Enum):
    BIG = b"B\0"
    LITTLE = b"L\0"


class TextEncoding(Enum):
    SHIFT_JIS = 0
    UTF_16 = 1


class Header:
    def __init__(self, endianness, version, bounding_box_min, bounding_box_max,
                 default_vertex_index_size, text_encoding, unk4A, unk4C, unk5C,
                 unk5D, unk68):
        self.endianness = endianness
        self.version = version
        self.bounding_box_min = bounding_box_min
        self.bounding_box_max = bounding_box_max
        self.default_vertex_index_size = default_vertex_index_size
        self.text_encoding = text_encoding
        self.unk4A = unk4A
        self.unk4C = unk4C
        self.unk5C = unk5C
        self.unk5D = unk5D
        self.unk68 = unk68


class Dummy:
    def __init__(self, position, color, forward, reference_id,
                 parent_bone_index, upward, attach_bone_index, flag1,
                 use_upward_vector, unk30, unk34):
        self.position = position
        self.color = color
        self.forward = forward
        self.reference_id = reference_id
        self.parent_bone_index = parent_bone_index
        self.upward = upward
        self.attach_bone_index = attach_bone_index
        self.flag1 = flag1
        self.use_upward_vector = use_upward_vector
        self.unk30 = unk30
        self.unk34 = unk34


class Material:
    def __init__(self, name, mtd_path, texture_count, texture_index, string_bytes,
                 index):
        self.name = name
        self.mtd_path = mtd_path
        self.texture_count = texture_count
        self.texture_index = texture_index
        # The size of the material's strings, as SoulsFormats' CalculateNumStringBytes gives it (not used)
        self.string_bytes = string_bytes
        # SoulsFormats' Material.Index: the material's index in the material list, used since Sekiro in cutscenes
        self.index = index


class Bone:
    def __init__(self, translation, name, rotation, parent_index, child_index,
                 scale, next_sibling_index, previous_sibling_index,
                 bounding_box_min, unk3C, bounding_box_max):
        self.translation = translation
        self.name = name
        self.rotation = rotation
        self.parent_index = parent_index
        self.child_index = child_index
        self.scale = scale
        self.next_sibling_index = next_sibling_index
        self.previous_sibling_index = previous_sibling_index
        self.bounding_box_min = bounding_box_min
        self.unk3C = unk3C
        self.bounding_box_max = bounding_box_max


class Mesh:
    # According to upstream: when 1, mesh is in bind pose; when 0, it isn't.
    # Most likely has further implications.
    class DynamicMode(Enum):
        NON_DYNAMIC = 0
        DYNAMIC = 1

    def __init__(self, dynamic_mode, material_index, default_bone_index,
                 bone_indices, index_buffer_indices, vertex_buffer_indices):
        self.dynamic_mode = dynamic_mode
        self.material_index = material_index
        self.default_bone_index = default_bone_index
        self.bone_indices = bone_indices
        self.index_buffer_indices = index_buffer_indices
        self.vertex_buffer_indices = vertex_buffer_indices


class IndexBuffer:
    class DetailFlags(Enum):
        LOD_LEVEL1 = 0x01000000
        LOD_LEVEL2 = 0x02000000
        MOTION_BLUR = 0x80000000

    class PrimitiveMode(Enum):
        TRIANGLES = 0
        TRIANGLE_STRIP = 1

    class BackfaceVisibility(Enum):
        SHOW = 0
        CULL = 1

    def __init__(self, flags, detail_flags, primitive_mode, backface_visibility,
                 unk06, indices):
        # All flag bits as read; 0 marks a mesh's main face set. detail_flags
        # holds only the bits DetailFlags names.
        self.flags = flags
        self.detail_flags = detail_flags
        self.primitive_mode = primitive_mode
        self.backface_visibility = backface_visibility
        self.unk06 = unk06
        self.indices = indices


class VertexBuffer:
    def __init__(self, buffer_index, struct_index, struct_size, vertex_count,
                 buffer_data):
        self.buffer_index = buffer_index
        self.struct_index = struct_index
        self.struct_size = struct_size
        self.vertex_count = vertex_count
        self.buffer_data = buffer_data


class VertexBufferStructMember:
    class DataType(Enum):
        # 1 single precision float
        FLOAT1 = 0x00
        # 2 single precision floats
        FLOAT2 = 0x01
        # 3 single precision floats
        FLOAT3 = 0x02
        # 4 single precision floats
        FLOAT4 = 0x03
        # 4 bytes (color)
        COLOR = 0x10
        # 4 unsigned bytes
        UBYTE4 = 0x11
        # 4 signed bytes
        BYTE4 = 0x12
        # 4 unsigned bytes normalized
        UBYTE4_NORM = 0x13
        # 4 signed bytes normalized
        BYTE4_NORM = 0x14
        # 2 signed shorts
        SHORT2 = 0x15
        # 4 signed shorts
        SHORT4 = 0x16
        # 2 unsigned shorts
        USHORT2 = 0x17
        # 4 unsigned shorts
        USHORT4 = 0x18
        # 4 signed shorts normalized
        SHORT4_NORM = 0x1A
        # 2 half precision floats
        HALF2 = 0x2D
        # 4 half precision floats
        HALF4 = 0x2E
        # 4 bytes (edge compressed)
        BYTE4E = 0x2F
        # Edge compressed format
        EDGE_COMPRESSED = 0xF0

    class AttributeType(Enum):
        # Location of the vertex.
        POSITION = 0
        # Weight of the vertex's attachment to bones.
        BONE_WEIGHTS = 1
        # Bones the vertex is weighted to, indexing the parent mesh's bone
        # indices.
        BONE_INDICES = 2
        # Orientation of the vertex.
        NORMAL = 3
        # Texture coordinates of the vertex.
        UV = 5
        # Vector pointing perpendicular to the normal.
        TANGENT = 6
        # Vector pointing perpendicular to the normal and tangent.
        BITANGENT = 7
        # Data used for blending, alpha, etc.
        VERTEX_COLOR = 10

    def __init__(self, unk00, struct_offset, data_type, attribute_type, index):
        self.unk00 = unk00
        self.struct_offset = struct_offset
        self.data_type = data_type
        self.attribute_type = attribute_type
        self.index = index

    def size(self):
        """The member's size in bytes, as SoulsFormats' LayoutMember.Size gives it."""
        if self.data_type == self.DataType.FLOAT1:
            return 4
        if self.data_type in {
                self.DataType.COLOR,
                self.DataType.UBYTE4,
                self.DataType.BYTE4,
                self.DataType.UBYTE4_NORM,
                self.DataType.BYTE4_NORM,
                self.DataType.SHORT2,
                self.DataType.USHORT2,
                self.DataType.BYTE4E,
                self.DataType.HALF2,
        }:
            return 4
        if self.data_type in {
                self.DataType.FLOAT2,
                self.DataType.SHORT4,
                self.DataType.USHORT4,
                self.DataType.SHORT4_NORM,
                self.DataType.HALF4,
        }:
            return 8
        if self.data_type == self.DataType.FLOAT3:
            return 12
        if self.data_type == self.DataType.FLOAT4:
            return 16
        if self.data_type == self.DataType.EDGE_COMPRESSED:
            return 1  # As SoulsFormats; its data sits in edge-compressed buffers, which are not read
        raise Exception(f"unknown size for data type: {self.data_type}")


class Texture:
    def __init__(self, path, type_name, scale, unk10, unk11, unk14, unk18,
                 unk1C):
        self.path = path
        self.type_name = type_name
        self.scale = scale
        self.unk10 = unk10
        self.unk11 = unk11
        self.unk14 = unk14
        self.unk18 = unk18
        self.unk1C = unk1C


class InflatedMesh:
    class Vertices:
        """One mesh's vertex data: one entry per vertex (None where the
        layout has no such member), and a list per UV set."""

        def __init__(self, count=0):
            self.positions = [None] * count
            self.bone_weights = [None] * count
            self.bone_indices = [None] * count
            self.normals = [None] * count
            self.normal_w = [None] * count
            self.uv_sets = []
            # Per tangent set, per vertex (x, y, z, w); per colour set, per vertex (r, g, b, a)
            self.tangents = []
            self.colors = []
            # Per vertex (x, y, z, w), or None where the layout has no Bitangent member
            self.bitangents = [None] * count

    def __init__(self, vertex_count=0):
        self.faces = []
        self.vertices = self.Vertices(vertex_count)


class Flver:
    def __init__(self, header, dummies, materials, bones, meshes,
                 index_buffers, vertex_buffers, vertex_buffer_structs,
                 textures):
        self.header = header
        self.dummies = dummies
        self.materials = materials
        self.bones = bones
        self.meshes = meshes
        self.index_buffers = index_buffers
        self.vertex_buffers = vertex_buffers
        self.vertex_buffer_structs = vertex_buffer_structs
        self.textures = textures

# Tests of the import against SoulsFormats' reading of the fixtures (tests/fixtures/*.json)

import gc
import os
import shutil
import tempfile
import unittest

import bpy
from mathutils import Vector

import helpers
import oracle
import src
from src import messages
from src.flver import decode
from src.flver.decode import inflate
from src.flver.errors import FlverError
from src.flver.reader import read_flver


class ImportCase(unittest.TestCase):
    """Imports fixtures through the operator, the way the File > Import menu does, and keeps its error report."""

    option = 'Z_UP'

    def setUp(self):
        helpers.new_scene()
        src.register()
        self.error = None

    def tearDown(self):
        src.unregister()

    def import_fixtures(self, *names, **options):
        """
        Import fixtures in one operator call.

        In background Blender an operator's ERROR report reaches the caller as a RuntimeError
        once the operator has finished; its text is kept in ``self.error``.
        """
        try:
            bpy.ops.import_scene.flver(directory=oracle.FIXTURES_DIR,
                                       files=[{'name': n + '.flver'} for n in names],
                                       coordinate_system=self.option, **options)
        except RuntimeError as error:
            self.error = str(error)

    def meshes(self):
        """The imported mesh objects by FLVER mesh index."""
        return oracle.by_index(o for o in bpy.data.objects if o.type == 'MESH')


class SpeedTreeTests(ImportCase):

    def test_a_speedtree_file_is_refused_with_a_message(self):
        self.assertTrue(oracle.load_fixture('speedtree')['speedtree'])
        self.import_fixtures('speedtree')
        self.assertEqual(len(bpy.data.objects), 0)
        self.assertIsNotNone(self.error)
        self.assertIn('speedtree.flver', self.error)
        self.assertIn('SpeedTree', self.error)

    def test_other_files_of_the_same_version_still_import(self):
        self.import_fixtures('precision')
        self.assertEqual(sorted(self.meshes()), [0])
        self.assertIsNone(self.error)


class FileListTests(ImportCase):

    def setUp(self):
        super().setUp()
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder)
        with open(oracle.fixture_path('precision'), 'rb') as fp:
            data = fp.read()
        with open(os.path.join(self.folder, 'broken.flver'), 'wb') as fp:
            fp.write(data[:200])
        with open(os.path.join(self.folder, 'header.flver'), 'wb') as fp:
            fp.write(data[:40])
        with open(os.path.join(self.folder, 'good.flver'), 'wb') as fp:
            fp.write(data)

    def test_broken_files_are_reported_and_the_next_file_still_imports(self):
        # broken.flver ends inside a string; header.flver ends inside the header
        try:
            bpy.ops.import_scene.flver(directory=self.folder, files=[
                {'name': 'broken.flver'}, {'name': 'header.flver'}, {'name': 'good.flver'}])
        except RuntimeError as error:
            self.error = str(error)
        self.assertIn('good', bpy.data.collections)
        self.assertEqual(sorted(self.meshes()), [0])
        self.assertIsNotNone(self.error)
        self.assertIn('broken.flver', self.error)
        self.assertIn('ends early', self.error)
        self.assertIn('header.flver', self.error)

    def test_a_call_with_only_a_filepath_imports_that_file(self):
        bpy.ops.import_scene.flver(filepath=os.path.join(self.folder, 'good.flver'))
        self.assertIn('good', bpy.data.collections)
        self.assertEqual(sorted(self.meshes()), [0])


class CutVertexDataTests(ImportCase):
    """A file that ends inside its vertex data is reported as ending early."""

    def setUp(self):
        super().setUp()
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder)
        with open(oracle.fixture_path('precision'), 'rb') as fp:
            self.data = fp.read()
        # Where the vertex buffer that ends last in the file starts, and its stride
        buffers = read_flver(oracle.fixture_path('precision')).vertex_buffers
        self.start, self.stride = max((self.data.find(b.buffer_data), b.struct_size) for b in buffers)

    def import_cut(self, length):
        """Import the fixture's first ``length`` bytes as cut.flver."""
        with open(os.path.join(self.folder, 'cut.flver'), 'wb') as fp:
            fp.write(self.data[:length])
        try:
            bpy.ops.import_scene.flver(directory=self.folder, files=[{'name': 'cut.flver'}])
        except RuntimeError as error:
            self.error = str(error)

    def test_a_cut_after_a_whole_vertex_is_reported_as_ending_early(self):
        self.import_cut(self.start + self.stride)
        self.assertIsNotNone(self.error)
        self.assertIn('cut.flver', self.error)
        self.assertIn('ends early', self.error)

    def test_a_cut_inside_a_vertex_is_reported_as_ending_early(self):
        self.import_cut(self.start + self.stride + self.stride // 2)
        self.assertIsNotNone(self.error)
        self.assertIn('cut.flver', self.error)
        self.assertIn('ends early', self.error)


def cyclic(triangle):
    """A triangle's vertex indices, rotated so the smallest comes first (same winding)."""
    k = triangle.index(min(triangle))
    return tuple(triangle[k:]) + tuple(triangle[:k])


def polygons(obj):
    """A mesh object's faces as vertex index tuples, in order, rotated by :func:`cyclic`."""
    return [cyclic(tuple(p.vertices)) for p in obj.data.polygons]


class FaceSetTests(ImportCase):

    def check_triangles(self, name):
        """Every drawable mesh's faces equal the oracle's main-face-set triangles without degenerate ones."""
        data = oracle.load_fixture(name)
        meshes = self.meshes()
        expected = {i: [cyclic(t) for t in oracle.drop_degenerate(m['triangles'])]
                    for i, m in oracle.drawable_meshes(data)}
        self.assertEqual(sorted(meshes), sorted(expected))
        for i, triangles in expected.items():
            self.assertEqual(polygons(meshes[i]), triangles, f'{name} mesh {i}')

    def test_the_main_face_set_is_chosen_by_its_flags_and_strips_restart(self):
        # facesets: mesh 0's main set is second and is a strip with a 0xFFFF restart;
        # a LodLevelEx set comes first
        self.import_fixtures('facesets')
        self.check_triangles('facesets')

    def test_degenerate_triangles_are_dropped_and_a_mesh_of_only_them_is_skipped(self):
        self.import_fixtures('degenerate')
        self.check_triangles('degenerate')

    def test_a_mesh_without_a_face_set_is_skipped(self):
        self.import_fixtures('nofaces')
        self.check_triangles('nofaces')

    def test_a_mesh_of_only_degenerate_triangles_does_not_crash_blender(self):
        result = helpers.import_in_child_blender(oracle.fixture_path('degenerate'))
        self.assertEqual(result.returncode, 0, result.stdout[-2000:] + result.stderr[-2000:])
        self.assertIn('MESHES 1', result.stdout)


def as_float32(values):
    """Round each value to float32, so Blender's float32 storage and the JSON compare exactly."""
    return [oracle.float32(v) for v in values]


def uv_layer_values(obj, layer_index=0):
    """Per vertex, the (u, v) a mesh's UV layer gives it, in the file's convention (v counted down)."""
    layer = obj.data.uv_layers[layer_index]
    per_vertex = {}
    for loop in obj.data.loops:
        u, v = layer.data[loop.index].uv
        per_vertex[loop.vertex_index] = as_float32([u, 1.0 - v])
    return per_vertex


class VertexAssemblyTests(ImportCase):

    def test_a_position_in_two_buffers_gives_one_vertex(self):
        # doubled: the position is in both of the mesh's vertex buffers
        data = oracle.load_fixture('doubled')['meshes'][0]
        self.import_fixtures('doubled')
        obj = self.meshes()[0]
        self.assertEqual(len(obj.data.vertices), len(data['position']))
        for vertex, p in zip(obj.data.vertices, data['position']):
            self.assertEqual(as_float32(vertex.co), as_float32(oracle.map_point(self.option, p)))

    def test_each_uv_set_is_its_own_uv_map(self):
        # doubled: UV set 0 is in the first buffer, UV set 1 in the second
        data = oracle.load_fixture('doubled')['meshes'][0]
        self.import_fixtures('doubled')
        obj = self.meshes()[0]
        self.assertEqual([layer.name for layer in obj.data.uv_layers], ['UVMap', 'UVMap.001'])
        for number, uv_set in enumerate(data['uvs']):
            expected = {i: as_float32(oracle.uv_in_blender(uv)) for i, uv in enumerate(uv_set)}
            self.assertEqual(uv_layer_values(obj, number), expected, f'set {number}')


class DecodeTests(unittest.TestCase):
    """The decoder's output against the oracle, without Blender objects."""

    def inflate(self, name):
        return inflate(read_flver(oracle.fixture_path(name)))

    def test_a_buffer_shorter_than_its_vertices_is_reported_as_ending_early(self):
        # A header whose buffer length is less than vertex count x stride; cut by half a vertex and by a whole one
        for cut in ('half', 'whole'):
            with self.subTest(cut=cut):
                flver = read_flver(oracle.fixture_path('precision'))
                buffer = flver.vertex_buffers[0]
                length = len(buffer.buffer_data) - (buffer.struct_size // 2 if cut == 'half' else buffer.struct_size)
                buffer.buffer_data = buffer.buffer_data[:length]
                with self.assertRaises(FlverError) as caught:
                    inflate(flver)
                self.assertEqual(caught.exception.template, messages.FILE_ENDS_EARLY)

    def collector_left_after(self, enabled, flver=None):
        """Whether the garbage collector is on after ``inflate``, started with it on or off; it ends on."""
        self.addCleanup(gc.enable)
        (gc.enable if enabled else gc.disable)()
        try:
            inflate(flver or read_flver(oracle.fixture_path('precision')))
        except FlverError:
            pass
        return gc.isenabled()

    def test_the_garbage_collector_is_paused_while_decoding(self):
        # precision's position is Float3; its decoder notes the collector's state when it runs
        key = (decode.VertexBufferStructMember.AttributeType.POSITION, decode.VertexBufferStructMember.DataType.FLOAT3)
        original = decode.DECODERS[key]
        seen = []

        def noting(raw, factor):
            seen.append(gc.isenabled())
            return original(raw, factor)
        decode.DECODERS[key] = noting
        self.addCleanup(decode.DECODERS.__setitem__, key, original)
        self.addCleanup(gc.enable)
        gc.enable()
        inflate(read_flver(oracle.fixture_path('precision')))
        self.assertEqual(seen, [False])

    def test_a_collector_that_was_on_is_on_again_after_decoding(self):
        self.assertTrue(self.collector_left_after(enabled=True))

    def test_a_collector_that_was_off_stays_off_after_decoding(self):
        self.assertFalse(self.collector_left_after(enabled=False))

    def test_a_collector_that_was_on_is_on_again_when_decoding_fails(self):
        flver = read_flver(oracle.fixture_path('precision'))
        buffer = flver.vertex_buffers[0]
        buffer.buffer_data = buffer.buffer_data[:-buffer.struct_size]
        self.assertTrue(self.collector_left_after(enabled=True, flver=flver))

    def test_each_uv_member_is_its_own_set(self):
        data = oracle.load_fixture('doubled')['meshes'][0]
        vertices = self.inflate('doubled')[0].vertices
        self.assertEqual(len(vertices.uv_sets), len(data['uvs']))
        for got, expected in zip(vertices.uv_sets, data['uvs']):
            self.assertEqual([as_float32(uv) for uv in got], [as_float32(uv) for uv in expected])

    def test_every_member_type_decodes_as_soulsformats_reads_it(self):
        # layouts: mesh i holds LAYOUT_PAIRS[i] (beside a Float3 position), as tests/oracle/Fixtures.cs builds it
        data = oracle.load_fixture('layouts')['meshes']
        meshes = self.inflate('layouts')
        self.assertEqual(len(meshes), len(LAYOUT_PAIRS))
        wrong = []
        for (semantic, kind), inflated, expected in zip(LAYOUT_PAIRS, meshes, data):
            try:
                got, want = self.decoded_pair(semantic, inflated.vertices, expected)
            except (TypeError, IndexError) as error:
                got, want = f'{type(error).__name__}: {error}', 'a value'
            if got != want:
                wrong.append(f'{semantic} {kind}: {str(got)[:80]} != {str(want)[:80]}')
        if wrong:
            self.fail('member types that decode differently from SoulsFormats:\n' + '\n'.join(wrong))

    @staticmethod
    def decoded_pair(semantic, v, expected):
        """The decoder's and the oracle's values for one semantic, both rounded to float32."""
        if semantic == 'Position':
            return [as_float32(p) for p in v.positions], [as_float32(p) for p in expected['position']]
        if semantic == 'BoneWeights':
            return [as_float32(w) for w in v.bone_weights], [as_float32(w) for w in expected['bone_weights']]
        if semantic == 'BoneIndices':
            return [list(i) for i in v.bone_indices], expected['bone_indices']
        if semantic == 'Normal':
            return ([(as_float32(n), w) for n, w in zip(v.normals, v.normal_w)],
                    [(as_float32(n), w) for n, w in zip(expected['normal'], expected['normal_w'])])
        if semantic == 'UV':
            return ([[as_float32(uv) for uv in s] for s in v.uv_sets],
                    [[as_float32(uv) for uv in s] for s in expected['uvs']])
        tangents = ([[as_float32(t) for t in s] for s in v.tangents],
                    [[as_float32(t) for t in s] for s in expected['tangents']])
        if semantic == 'VertexColor':
            return (([[as_float32(c) for c in s] for s in v.colors], tangents[0]),
                    ([[as_float32(c) for c in s] for s in expected['colors']], tangents[1]))
        # Tangent: the tested set and the Byte4E set after it; Bitangent (not imported): the Byte4E
        # tangent after it, whose place shows the bitangent's size was right
        return tangents


# The order of tests/oracle/Fixtures.cs Layouts(), written out again here
LAYOUT_PAIRS = (
    [('Position', t) for t in ('Float3', 'Float4')]
    + [('BoneWeights', t) for t in ('Color', 'UByte4Norm', 'Short4', 'Short4Norm')]
    + [('BoneIndices', t) for t in ('UByte4', 'UShort2', 'UShort4', 'Byte4E', 'Byte4')]
    + [('Normal', t) for t in ('Float3', 'Float4', 'Color', 'UByte4', 'Byte4', 'UByte4Norm', 'Short4Norm', 'Half4',
                               'Byte4E', 'UShort4')]
    + [('UV', t) for t in ('Float2', 'Float3', 'Float4', 'Color', 'UByte4', 'Byte4', 'UByte4Norm', 'Short2', 'Half2',
                           'Short4', 'Half4')]
    + [('Tangent', t) for t in ('Float4', 'Color', 'UByte4', 'UByte4Norm', 'Byte4Norm', 'Short4Norm', 'Byte4E')]
    + [('Bitangent', t) for t in ('Color', 'UByte4', 'UByte4Norm', 'Byte4E')]
    + [('VertexColor', t) for t in ('Float4', 'Color', 'UByte4Norm')]
)


def close(a, b, tolerance=1e-5):
    """Whether two vectors are within ``tolerance`` of each other."""
    return (Vector(a) - Vector(b)).length <= tolerance


class BoneTests(ImportCase):
    """bones: rootA > dup (on rootA's position), rootB > dup, rootC (scaled) > leafC; no sibling links."""

    def armature(self):
        return next(o for o in bpy.data.objects if o.type == 'ARMATURE')

    def test_every_node_becomes_a_bone_in_node_order_with_its_parent(self):
        nodes = oracle.load_fixture('bones')['nodes']
        self.import_fixtures('bones')
        self.assertEqual(len(self.armature().data.bones), len(nodes))
        bones = oracle.bones_by_node(self.armature())
        for bone, node in zip(bones, nodes):
            parent = bones[node['parent']].name if node['parent'] >= 0 else None
            self.assertEqual(bone.parent.name if bone.parent else None, parent, bone.name)

    def test_heads_sit_at_the_nodes_world_positions(self):
        nodes = oracle.load_fixture('bones')['nodes']
        self.import_fixtures('bones')
        for bone, node in zip(oracle.bones_by_node(self.armature()), nodes):
            expected = oracle.map_point(self.option, oracle.node_world(node).translation)
            self.assertTrue(close(bone.head_local, expected), f'{bone.name}: {bone.head_local} != {expected}')

    def test_weights_land_on_the_bone_of_their_node_even_with_duplicate_names(self):
        data = oracle.load_fixture('bones')
        self.import_fixtures('bones')
        bone_names = [b.name for b in oracle.bones_by_node(self.armature())]
        obj = self.meshes()[0]
        for vertex, indices, weights in zip(obj.data.vertices, data['meshes'][0]['bone_indices'],
                                            data['meshes'][0]['bone_weights']):
            owner = indices[weights.index(max(weights))]
            groups = [obj.vertex_groups[g.group].name for g in vertex.groups if g.weight > 0]
            self.assertEqual(groups, [bone_names[owner]], f'vertex {vertex.index}')


def static_owner(mesh, vertex_index, node_count):
    """The node a static-mesh vertex belongs to: its normal W, else its first bone index."""
    w = mesh['normal_w'][vertex_index]
    return w if 0 <= w < node_count else mesh['bone_indices'][vertex_index][0]


class StaticMeshTests(ImportCase):
    """static: a mesh with Dynamic = 0; each vertex sits in the space of the node its normal W names."""

    def test_vertices_sit_in_their_nodes_world_space(self):
        data = oracle.load_fixture('static')
        mesh = data['meshes'][0]
        self.import_fixtures('static')
        obj = self.meshes()[0]
        for j, vertex in enumerate(obj.data.vertices):
            node = data['nodes'][static_owner(mesh, j, len(data['nodes']))]
            expected = oracle.map_point(self.option, oracle.node_world(node) @ Vector(mesh['position'][j]))
            self.assertTrue(close(vertex.co, expected), f'vertex {j}: {tuple(vertex.co)} != {tuple(expected)}')

    def test_each_vertex_is_bound_fully_to_its_node(self):
        data = oracle.load_fixture('static')
        mesh = data['meshes'][0]
        self.import_fixtures('static')
        obj = self.meshes()[0]
        armature = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
        names = [b.name for b in oracle.bones_by_node(armature)]
        for j, vertex in enumerate(obj.data.vertices):
            groups = [(obj.vertex_groups[g.group].name, g.weight) for g in vertex.groups if g.weight > 0]
            self.assertEqual(groups, [(names[static_owner(mesh, j, len(names))], 1.0)], f'vertex {j}')


class ZeroWeightTests(ImportCase):
    """skinned_zero: vertices 3 to 5 of a skinned mesh have all-zero weights; 3 and 4 have normal W 2,
    5 has W 200 (out of range) and first bone index 3."""

    def test_a_vertex_without_weights_follows_its_normal_w_node_or_first_bone_index(self):
        data = oracle.load_fixture('skinned_zero')
        mesh = data['meshes'][0]
        self.import_fixtures('skinned_zero')
        obj = self.meshes()[0]
        armature = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
        names = [b.name for b in oracle.bones_by_node(armature)]
        for j, vertex in enumerate(obj.data.vertices):
            groups = {obj.vertex_groups[g.group].name: g.weight for g in vertex.groups if g.weight > 0}
            weights = mesh['bone_weights'][j]
            if any(weights):
                expected = {names[i]: oracle.float32(w) for i, w in zip(mesh['bone_indices'][j], weights) if w > 0}
            else:
                expected = {names[static_owner(mesh, j, len(names))]: 1.0}
            self.assertEqual({k: oracle.float32(v) for k, v in groups.items()}, expected, f'vertex {j}')


class PaletteTests(ImportCase):
    """palette: version 0x20010; the mesh's palette is [3, 1] and vertex bone indices point into it."""

    def test_bone_indices_go_through_the_mesh_palette_in_old_versions(self):
        data = oracle.load_fixture('palette')
        mesh = data['meshes'][0]
        self.assertEqual(data['version'], 0x20010)
        self.import_fixtures('palette')
        obj = self.meshes()[0]
        armature = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
        names = [b.name for b in oracle.bones_by_node(armature)]
        for j, vertex in enumerate(obj.data.vertices):
            local = mesh['bone_indices'][j][0]
            groups = [obj.vertex_groups[g.group].name for g in vertex.groups if g.weight > 0]
            self.assertEqual(groups, [names[mesh['palette'][local]]], f'vertex {j}')

    def test_newer_versions_use_bone_indices_as_node_indices(self):
        # palette_new: the same mesh and palette, version 0x2001A
        data = oracle.load_fixture('palette_new')
        mesh = data['meshes'][0]
        self.assertEqual((data['version'], mesh['palette']), (0x2001A, [3, 1]))
        self.import_fixtures('palette_new')
        obj = self.meshes()[0]
        armature = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
        names = [b.name for b in oracle.bones_by_node(armature)]
        for j, vertex in enumerate(obj.data.vertices):
            groups = [obj.vertex_groups[g.group].name for g in vertex.groups if g.weight > 0]
            self.assertEqual(groups, [names[mesh['bone_indices'][j][0]]], f'vertex {j}')


class WindingTests(ImportCase):
    """Faces point the way the file's normals do, in both options (see oracle.winding_mismatches)."""

    FIXTURES = ['static', 'facesets', 'bones', 'doubled', 'degenerate', 'skinned_zero']

    def check(self, option):
        self.option = option
        for name in self.FIXTURES:
            helpers.new_scene()
            self.import_fixtures(name)
            mismatches, checked = oracle.winding_mismatches(oracle.load_fixture(name), self.meshes(), option)
            self.assertGreater(checked, 0, name)
            self.assertEqual(mismatches, 0, f'{option} {name}: {mismatches} of {checked} faces')

    def test_z_up(self):
        self.check('Z_UP')

    def test_y_up(self):
        self.check('Y_UP')

    def test_y_up_points_up_y_and_mirrors_z(self):
        # A point at FLVER (x, y, z) lands at (x, y, -z) with Y-up
        data = oracle.load_fixture('precision')
        self.option = 'Y_UP'
        self.import_fixtures('precision')
        x, y, z = data['meshes'][0]['position'][0]
        self.assertTrue(close(self.meshes()[0].data.vertices[0].co, (x, y, -z)))


if __name__ == '__main__':
    unittest.main()

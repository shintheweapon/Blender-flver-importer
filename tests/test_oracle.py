# Tests of the oracle itself and of the key that ties Blender objects to FLVER meshes

import unittest

import bpy

import helpers
import oracle
import src
from src.flver.decode import inflate
from src.flver.reader import read_flver

FIXTURES = ['bones', 'degenerate', 'doubled', 'facesets', 'layouts', 'nofaces', 'palette', 'palette_new', 'precision',
            'skinned_zero', 'speedtree', 'static', 'vertex_data', 'dummies', 'disabled', 'all_disabled']


class FixtureTests(unittest.TestCase):

    def test_every_fixture_has_its_flver_and_its_reading(self):
        for name in FIXTURES:
            data = oracle.load_fixture(name)
            self.assertIn('meshes', data, name)
            with open(oracle.fixture_path(name), 'rb') as fp:
                self.assertEqual(fp.read(6), b'FLVER\0', name)

    def test_float_values_reach_python_bit_for_bit(self):
        # Numbers between programs: 0.1f has more digits than its shortest decimal; the JSON must
        # give the very float32 value stored in the file.
        data = oracle.load_fixture('precision')
        expected = data['meshes'][0]['position'][0]
        self.assertEqual(expected[0], oracle.float32(0.1))
        decoded = inflate(read_flver(oracle.fixture_path('precision')))[0].vertices.positions[0]
        self.assertEqual(list(decoded), expected)

    def test_vertex_values_differ_between_vertices(self):
        # A set whose value is the same for every vertex can't show a vertex read in another's place
        same = []
        for name in ('layouts', 'vertex_data'):
            for index, mesh in enumerate(oracle.load_fixture(name)['meshes']):
                for key in ('uvs', 'tangents', 'colors'):
                    for number, values in enumerate(mesh[key]):
                        if len({tuple(v) for v in values}) < 2:
                            same.append(f'{name} mesh {index} {key} set {number}')
        self.assertEqual(same, [])

    def test_every_reading_has_the_raw_values(self):
        node_keys = {'flags', 'translation', 'rotation', 'scale', 'bounding_box_min', 'bounding_box_max',
                     'first_child', 'next_sibling', 'previous_sibling'}
        mesh_keys = {'material_index', 'mtd', 'material_index_field', 'face_set_flags', 'layouts', 'bitangent'}
        missing = []
        for name in FIXTURES:
            data = oracle.load_fixture(name)
            missing += [f'{name}: {k}' for k in ('header', 'dummies') if k not in data]
            missing += [f'{name} node: {k}' for n in data['nodes'] for k in node_keys - set(n)]
            missing += [f'{name} mesh: {k}' for m in data['meshes'] for k in mesh_keys - set(m)]
        self.assertEqual(sorted(set(missing)), [])

    def test_the_dummies_fixture_holds_its_cases(self):
        data = oracle.load_fixture('dummies')
        dummies, nodes = data['dummies'], data['nodes']
        moved = [oracle.node_world(nodes[d['parent']]).translation.length > 1e-3 for d in dummies]
        self.assertIn(-1, [d['attach'] for d in dummies])
        self.assertTrue(any(d['attach'] not in (-1, d['parent']) for d in dummies))
        self.assertTrue(any(moved) and not all(moved))
        ids = [d['reference_id'] for d in dummies]
        self.assertLess(len(set(ids)), len(ids))
        self.assertLess(min(ids), 0, 'a negative reference ID (read signed)')
        self.assertTrue(any(oracle.sheared(n) for n in nodes))
        self.assertTrue(any(any(l.startswith('Bitangent:') for l in b) for m in data['meshes'] for b in m['layouts']))


class MeshIndexTests(unittest.TestCase):
    """Each mesh object carries the index of its FLVER mesh, so tests and later tools can find it."""

    def setUp(self):
        helpers.new_scene()
        src.register()

    def tearDown(self):
        src.unregister()

    def test_mesh_objects_carry_their_flver_mesh_index(self):
        path = oracle.fixture_path('nofaces')
        bpy.ops.import_scene.flver(filepath=path, directory=oracle.FIXTURES_DIR, files=[{'name': 'nofaces.flver'}])
        indices = sorted(o['flver_mesh_index'] for o in bpy.data.objects if o.type == 'MESH')
        # nofaces: meshes 0 and 2 have triangles, mesh 1 has no face set
        self.assertEqual(indices, [0, 2])


if __name__ == '__main__':
    unittest.main()

# Tests of the oracle itself and of the key that ties Blender objects to FLVER meshes

import unittest

import bpy

import helpers
import oracle
import src
from src.flver.decode import inflate
from src.flver.reader import read_flver

FIXTURES = ['bones', 'degenerate', 'doubled', 'facesets', 'layouts', 'nofaces', 'palette', 'palette_new', 'precision',
            'skinned_zero', 'speedtree', 'static']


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

# Tests of the import against SoulsFormats' reading of the fixtures (tests/fixtures/*.json)

import os
import shutil
import tempfile
import unittest

import bpy

import helpers
import oracle
import src


class ImportCase(unittest.TestCase):
    """Imports fixtures through the operator, the way the File > Import menu does, and keeps its error report."""

    option = 'Z_UP'

    def setUp(self):
        helpers.new_scene()
        src.register()
        self.error = None

    def tearDown(self):
        src.unregister()

    def import_fixtures(self, *names):
        """
        Import fixtures in one operator call.

        In background Blender an operator's ERROR report reaches the caller as a RuntimeError
        once the operator has finished; its text is kept in ``self.error``.
        """
        try:
            bpy.ops.import_scene.flver(directory=oracle.FIXTURES_DIR,
                                       files=[{'name': n + '.flver'} for n in names],
                                       coordinate_system=self.option)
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


if __name__ == '__main__':
    unittest.main()

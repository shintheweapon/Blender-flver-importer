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


if __name__ == '__main__':
    unittest.main()

# Tests of the import against SoulsFormats' reading of the fixtures (tests/fixtures/*.json)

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


if __name__ == '__main__':
    unittest.main()

# Imports a real FLVER through the operator; skipped without tests/local_paths.json

import os
import unittest

import bpy

import helpers
import src


class WeaponImportTests(unittest.TestCase):
    """The ``weapon`` file is the Elden Ring part WP_A_7050."""

    def setUp(self):
        self.path = helpers.local_path('weapon')
        if self.path is None:
            self.skipTest('no "weapon" entry in tests/local_paths.json')
        helpers.new_scene()
        src.register()

    def tearDown(self):
        src.unregister()

    def test_one_armature_with_every_node_and_six_meshes_in_a_collection_named_after_the_file(self):
        folder, name = os.path.split(self.path)
        result = bpy.ops.import_scene.flver(directory=folder, files=[{'name': name}])
        self.assertEqual(result, {'FINISHED'})
        stem = os.path.splitext(name)[0]
        collection = bpy.data.collections[stem]
        armatures = [o for o in collection.objects if o.type == 'ARMATURE']
        meshes = [o for o in collection.objects if o.type == 'MESH']
        # SoulsFormats reads 6 meshes and 36 nodes (all roots) in this file. Before the bone fix
        # the importer kept 3 bones, and this test held that count; it now holds the file's.
        self.assertEqual(len(armatures), 1)
        self.assertEqual(len(armatures[0].data.bones), 36)
        self.assertEqual(len(meshes), 6)


if __name__ == '__main__':
    unittest.main()

# Imports a real FLVER through the operator; skipped without tests/local_paths.json

import os
import unittest

import bpy

import helpers
import oracle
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

    def import_weapon(self, **options):
        folder, name = os.path.split(self.path)
        result = bpy.ops.import_scene.flver(directory=folder, files=[{'name': name}], **options)
        self.assertEqual(result, {'FINISHED'})
        collection = bpy.data.collections[os.path.splitext(name)[0]]
        armatures = [o for o in collection.objects if o.type == 'ARMATURE']
        meshes = [o for o in collection.objects if o.type == 'MESH']
        self.assertEqual(len(armatures), 1)
        self.assertEqual(len(meshes), 6)
        return armatures[0]

    def test_by_default_one_armature_with_the_nodes_not_disabled_and_six_meshes_in_a_collection(self):
        # SoulsFormats reads 6 meshes and 36 nodes (all roots) in this file, 3 of them not Disabled:
        # the 3 bones importers before 0.3.0 made
        data = oracle.load_local('weapon')
        if data is None:
            self.skipTest('no "weapon" oracle reading on this machine')
        expected = oracle.kept_nodes(data)
        self.assertEqual(len(expected), 3)
        self.assertEqual(set(oracle.bones_by_node_index(self.import_weapon())), expected)

    def test_with_skip_disabled_bones_off_every_node_is_a_bone(self):
        self.assertEqual(len(self.import_weapon(skip_disabled_bones=False).data.bones), 36)


if __name__ == '__main__':
    unittest.main()

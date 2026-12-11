# Tests for registering the importer and its options

import unittest

import bpy

import helpers
import src
from src import operator


# Blender's name for the registered operator type (from its bl_idname import_scene.flver)
OPERATOR_TYPE = 'IMPORT_SCENE_OT_flver'


def import_menu_functions():
    """The draw functions appended to File > Import."""
    return list(bpy.types.TOPBAR_MT_file_import._dyn_ui_initialize())


class RegisterTests(unittest.TestCase):

    def setUp(self):
        helpers.new_scene()

    def test_register_adds_the_operator_and_the_menu_entry(self):
        src.register()
        try:
            self.assertTrue(hasattr(bpy.types, OPERATOR_TYPE))
            self.assertIn(operator.menu_import, import_menu_functions())
        finally:
            src.unregister()

    def test_unregister_removes_both(self):
        src.register()
        src.unregister()
        self.assertFalse(hasattr(bpy.types, OPERATOR_TYPE))
        self.assertNotIn(operator.menu_import, import_menu_functions())


class OptionTests(unittest.TestCase):

    def setUp(self):
        helpers.new_scene()
        src.register()
        self.props = bpy.ops.import_scene.flver.get_rna_type().properties

    def tearDown(self):
        src.unregister()

    def test_z_up_is_the_first_choice_and_the_default(self):
        items = [item.identifier for item in self.props['coordinate_system'].enum_items]
        self.assertEqual(items, ['Z_UP', 'Y_UP'])
        self.assertEqual(self.props['coordinate_system'].default, 'Z_UP')

    def test_tidy_is_the_first_bone_orientation_and_the_default(self):
        items = [item.identifier for item in self.props['bone_orientation'].enum_items]
        self.assertEqual(items, ['TIDY', 'GAME'])
        self.assertEqual(self.props['bone_orientation'].default, 'TIDY')

    def test_connect_child_bones_is_on_by_default(self):
        # The README: "enabled by default"
        self.assertTrue(self.props['connect_bones'].default)

    def test_custom_normals_is_on_by_default(self):
        self.assertTrue(self.props['custom_normals'].default)

    def test_import_dummies_and_parent_to_attach_bone_are_on_by_default(self):
        self.assertTrue(self.props['import_dummies'].default)
        self.assertTrue(self.props['parent_to_attach'].default)

    def test_skip_disabled_bones_is_on_by_default(self):
        self.assertTrue(self.props['skip_disabled_bones'].default)

    def test_the_file_filter_shows_flver_files(self):
        self.assertEqual(self.props['filter_glob'].default, '*.flver')


if __name__ == '__main__':
    unittest.main()

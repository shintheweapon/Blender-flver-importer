# Tests for the Simplified Chinese table and its registration

import string
import unittest

import bpy

import helpers
import src
from src import i18n_zh_hans, messages


def fields(text):
    """The named fields of a format string, sorted."""
    return sorted(name for _, name, _, _ in string.Formatter().parse(text) if name)


def property_texts():
    """Every text the operator's options show: names, descriptions and enum items."""
    props = bpy.ops.import_scene.flver.get_rna_type().properties
    texts = []
    for key in ('coordinate_system', 'bone_orientation', 'connect_bones', 'custom_normals', 'import_dummies',
                'parent_to_attach'):
        prop = props[key]
        texts += [prop.name, prop.description]
        if prop.type == 'ENUM':
            for item in prop.enum_items:
                texts += [item.name, item.description]
    return [t for t in texts if t]


class TableTests(unittest.TestCase):

    def setUp(self):
        helpers.new_scene()
        src.register()
        self.table = i18n_zh_hans.table()

    def tearDown(self):
        src.unregister()

    def test_every_option_text_has_an_entry_in_both_contexts(self):
        missing = [(c, t) for t in property_texts() for c in ('*', i18n_zh_hans.CONTEXT)
                   if (c, t) not in self.table]
        self.assertEqual(missing, [])

    def test_every_report_text_has_an_entry(self):
        missing = [t for t in messages.templates().values() if ('*', t) not in self.table]
        self.assertEqual(missing, [])

    def test_the_options_use_the_add_on_context(self):
        props = bpy.ops.import_scene.flver.get_rna_type().properties
        for key in ('coordinate_system', 'connect_bones'):
            self.assertEqual(props[key].translation_context, 'FLVER', key)

    def test_translations_keep_the_same_fields(self):
        for (_, english), chinese in self.table.items():
            self.assertEqual(fields(english), fields(chinese), english)

    def test_no_entry_is_empty_or_untranslated(self):
        for (_, english), chinese in self.table.items():
            self.assertTrue(chinese.strip(), english)
            self.assertNotEqual(chinese, english)


class ChineseInterfaceTests(unittest.TestCase):

    def setUp(self):
        helpers.new_scene()
        src.register()
        view = bpy.context.preferences.view
        self.saved = (view.language, view.use_translate_interface, view.use_translate_tooltips)
        view.language = 'zh_HANS'
        view.use_translate_interface = True
        view.use_translate_tooltips = True

    def tearDown(self):
        view = bpy.context.preferences.view
        view.language, view.use_translate_interface, view.use_translate_tooltips = self.saved
        src.unregister()

    def test_option_texts_in_chinese(self):
        tr = bpy.app.translations
        self.assertEqual(tr.pgettext_iface("Connect Child Bones"), "连接子骨骼")
        self.assertEqual(tr.pgettext_iface("Z-up (Blender)"), "Z轴朝上 (Blender)")

    def test_options_show_the_add_on_chinese_in_their_own_context(self):
        # Blender draws an option's name and enum items through the property's
        # translation context. Blender's own catalog also has "Coordinate
        # System" (坐标系统); the option must still show the add-on's 坐标系.
        tr = bpy.app.translations
        props = bpy.ops.import_scene.flver.get_rna_type().properties
        expected = {
            "Coordinate System": "坐标系",
            "Z-up (Blender)": "Z轴朝上 (Blender)",
            "Y-up (Z mirrored)": "Y轴朝上（Z 轴镜像）",
            "Connect Child Bones": "连接子骨骼",
            "Custom Normals": "自定义法向",
            "Import Dummies": "导入 Dummy",
            "Parent to Attach Bone": "Dummy 父级设为挂载骨骼",
            "Bone Orientation": "骨骼朝向",
            "Tidy": "整理",
            "Game": "原版",
        }
        shown = {}
        for key in ('coordinate_system', 'bone_orientation', 'connect_bones', 'custom_normals', 'import_dummies',
                'parent_to_attach'):
            prop = props[key]
            shown[prop.name] = tr.pgettext_iface(prop.name, prop.translation_context)
            if prop.type == 'ENUM':
                for item in prop.enum_items:
                    shown[item.name] = tr.pgettext_iface(item.name, prop.translation_context)
        self.assertEqual(shown, expected)

    def test_english_again_after_unregister(self):
        src.unregister()
        try:
            self.assertEqual(bpy.app.translations.pgettext_iface("Connect Child Bones"),
                             "Connect Child Bones")
        finally:
            src.register()


if __name__ == '__main__':
    unittest.main()

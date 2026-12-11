# Tests of Skip Disabled Bones: which nodes become bones, against SoulsFormats' reading of the fixtures

import contextlib
import io
import os
import unittest

import bpy

import helpers
import oracle
import src
from src import messages
from test_local_files import ROLES

TOLERANCE = 1e-4


def armature():
    return next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)


def node_weights():
    """Per mesh index, per vertex, the sorted (node index, weight) pairs of its groups."""
    rig = armature()
    node_of = {b.name: b['flver_node_index'] for b in rig.data.bones} if rig else {}
    result = {}
    for index, obj in oracle.by_index(o for o in bpy.data.objects if o.type == 'MESH').items():
        result[index] = [sorted((node_of[obj.vertex_groups[g.group].name], g.weight) for g in v.groups)
                         for v in obj.data.vertices]
    return result


def bone_frames():
    """Per node index, the bone's head, tail and roll in armature space."""
    return {i: (b.head_local.copy(), b.tail_local.copy(), b.matrix_local.to_3x3().copy())
            for i, b in oracle.bones_by_node_index(armature()).items()}


class SelectionCase(unittest.TestCase):

    def setUp(self):
        helpers.new_scene()
        src.register()

    def tearDown(self):
        src.unregister()

    def import_file(self, folder, name, **options):
        """Import one file through the operator in a new scene; returns what it printed."""
        helpers.new_scene()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            bpy.ops.import_scene.flver(directory=folder, files=[{'name': name}], coordinate_system='Z_UP',
                                       **options)
        return out.getvalue()

    def import_fixture(self, name, **options):
        return self.import_file(oracle.FIXTURES_DIR, name + '.flver', **options)

    def kept_line(self, name, count):
        return messages.DISABLED_KEPT.format(name=name, count=count)

    def bone_set(self):
        rig = armature()
        return set(oracle.bones_by_node_index(rig)) if rig else set()


class FixtureTests(SelectionCase):

    def test_disabled_nodes_have_no_bones_and_each_dummy_still_follows_its_bone(self):
        data = oracle.load_fixture('dummies')
        printed = self.import_fixture('dummies')
        expected = oracle.kept_nodes(data)
        self.assertEqual(expected, {0, 1, 2, 3, 5})
        self.assertEqual(self.bone_set(), expected)
        bones = oracle.bones_by_node_index(armature())
        for index, dummy in enumerate(data['dummies']):
            empty = next(o for o in bpy.data.objects if o.get('flver_dummy_index') == index)
            node = oracle.dummy_parent_node(data, dummy, True)
            self.assertEqual((empty.parent_type, empty.parent_bone), ('BONE', bones[node].name))
        self.assertNotIn('Disabled bones', printed)

    def test_a_disabled_node_a_dummy_follows_is_kept_and_reported(self):
        data = oracle.load_fixture('dummies')
        printed = self.import_fixture('dummies', parent_to_attach=False)
        expected = oracle.kept_nodes(data, to_attach=False)
        self.assertEqual(expected, {0, 1, 2, 3, 4, 5})
        self.assertEqual(self.bone_set(), expected)
        self.assertIn(self.kept_line('dummies.flver', 1), printed)

    def test_with_import_dummies_off_their_nodes_do_not_count(self):
        data = oracle.load_fixture('dummies')
        self.import_fixture('dummies', import_dummies=False, parent_to_attach=False)
        expected = oracle.kept_nodes(data, to_attach=False, import_dummies=False)
        self.assertEqual(expected, {0, 1, 2, 3, 5})
        self.assertEqual(self.bone_set(), expected)

    def test_a_weighted_disabled_node_is_kept_with_its_parent_and_the_weights_are_unchanged(self):
        data = oracle.load_fixture('disabled')
        self.import_fixture('disabled', skip_disabled_bones=False)
        weights_off = node_weights()
        printed = self.import_fixture('disabled')
        expected = oracle.kept_nodes(data)
        self.assertEqual(expected, {0, 1, 3, 4})
        self.assertEqual(self.bone_set(), expected)
        bones = oracle.bones_by_node_index(armature())
        self.assertEqual(bones[4].parent, bones[3])
        mesh = oracle.by_index(o for o in bpy.data.objects if o.type == 'MESH')[0]
        self.assertEqual(sorted(g.name for g in mesh.vertex_groups), sorted(b.name for b in bones.values()))
        self.assertEqual(node_weights(), weights_off)
        self.assertIn(self.kept_line('disabled.flver', 2), printed)

    def test_a_file_of_only_disabled_nodes_gets_no_armature(self):
        self.import_fixture('all_disabled')
        self.assertIsNone(armature())
        self.assertIn('all_disabled', bpy.data.collections)

    def test_a_file_without_disabled_nodes_keeps_every_node(self):
        data = oracle.load_fixture('bones')
        self.import_fixture('bones')
        self.assertEqual(self.bone_set(), set(range(len(data['nodes']))))

    def test_off_every_node_becomes_a_bone(self):
        data = oracle.load_fixture('dummies')
        self.import_fixture('dummies', skip_disabled_bones=False)
        self.assertEqual(self.bone_set(), set(range(len(data['nodes']))))
        self.import_fixture('all_disabled', skip_disabled_bones=False)
        self.assertEqual(self.bone_set(), {0, 1})


class LocalTests(SelectionCase):
    """Every local role: the kept bones by the rule, the same weights and the same bones as with the option off."""

    def check_role(self, role):
        path = helpers.local_path(role)
        data = oracle.load_local(role)
        if path is None or data is None:
            self.skipTest(f'no "{role}" file or oracle reading on this machine')
        folder, name = os.path.split(path)
        self.import_file(folder, name, skip_disabled_bones=False)
        weights_off, frames_off = node_weights(), bone_frames()
        self.import_file(folder, name)
        self.assertEqual(self.bone_set(), oracle.kept_nodes(data))
        self.assertEqual(node_weights(), weights_off)
        far = []
        for i, (head, tail, rot) in bone_frames().items():
            head0, tail0, rot0 = frames_off[i]
            if ((head - head0).length > TOLERANCE or (tail - tail0).length > TOLERANCE
                    or max(abs(a - b) for r, r0 in zip(rot, rot0) for a, b in zip(r, r0)) > TOLERANCE):
                far.append(i)
        self.assertEqual(far, [])

    def test_every_role(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.check_role(role)


if __name__ == '__main__':
    unittest.main()

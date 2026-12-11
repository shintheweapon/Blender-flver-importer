# Tests of the dummies an import makes: one empty per FLVER dummy, placed and parented as
# tests/oracle.py states (dummy_in_blender, dummy_parent_node), against SoulsFormats' reading

import os
import unittest

import bpy
from mathutils import Matrix

import helpers
import oracle
import src
from test_decoding import ImportCase
from test_local_files import ROLES

# How far an empty may sit from the expected place. Measured: 1.9e-6 on vanilla c3560, 1.02e-5 on a
# Sekiro-folder mod file, where SoulsFormats' and our float32 builds of the parent matrix differ by 1.9e-7
# and a short upward vector (length 0.099) magnifies it. A wrong rule is off by about 1.
TOLERANCE = 5e-5


def empties():
    """The dummy empties, by their flver_dummy_index."""
    return {o['flver_dummy_index']: o for o in bpy.data.objects if 'flver_dummy_index' in o}


def matrix_far(a, b):
    """The largest difference between two matrices' entries."""
    return max(abs(x - y) for ra, rb in zip(a, b) for x, y in zip(ra, rb))


def dummy_mismatches(data, option, to_attach):
    """
    Every way the imported empties differ from the oracle's dummies.

    Parameters
    ----------
    data : dict
        The oracle's reading of the file.
    option : str
        The Coordinate System option used.
    to_attach : bool
        The Parent to Attach Bone option used.

    Returns
    -------
    list of str
    """
    wrong = []
    found = empties()
    if sorted(found) != list(range(len(data['dummies']))):
        return [f'{len(found)} empties for {len(data["dummies"])} dummies']
    armature = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    bones = oracle.bones_by_node_index(armature) if armature else {}
    for index, dummy in enumerate(data['dummies']):
        empty = found[index]
        name = f'Dummy_{dummy["reference_id"]}'
        if empty.name != name and not empty.name.startswith(name + '.'):
            wrong.append(f'dummy {index}: named {empty.name}')
        if empty.type != 'EMPTY' or empty.empty_display_type != 'ARROWS':
            wrong.append(f'dummy {index}: not an arrows empty')
        location, rotation = oracle.dummy_in_blender(data, dummy, option)
        if (empty.matrix_world.translation - location).length > TOLERANCE:
            wrong.append(f'dummy {index}: location')
        want = rotation if rotation is not None else Matrix.Identity(3)
        if matrix_far(empty.matrix_world.to_3x3(), want) > TOLERANCE:
            wrong.append(f'dummy {index}: rotation')
        node = oracle.dummy_parent_node(data, dummy, to_attach)
        bone = bones.get(node)
        expected_parent = (armature, 'BONE', bone.name if bone else f'no bone for node {node}') \
            if node is not None else (armature, 'OBJECT', '')
        if (empty.parent, empty.parent_type, empty.parent_bone) != expected_parent:
            wrong.append(f'dummy {index}: parent {empty.parent_type} {empty.parent_bone}')
        raw = {k: empty.get('flver_' + k) for k in ('reference_id', 'parent', 'attach', 'flag1',
                                                    'use_upward_vector', 'unk30', 'unk34')}
        raw.update({k: [oracle.float32(v) for v in empty.get('flver_' + k, [])]
                    for k in ('position', 'forward', 'upward')})
        raw['color'] = list(empty.get('flver_color', []))
        expected = {k: dummy[k] for k in raw}
        expected.update({k: [oracle.float32(v) for v in dummy[k]] for k in ('position', 'forward', 'upward')})
        if raw != expected:
            wrong.append(f'dummy {index}: raw {sorted(k for k in raw if raw[k] != expected[k])}')
    return wrong


class DummyTests(ImportCase):
    """dummies: moved and origin parents, attach -1, parent != attach, a degenerate frame, repeated IDs."""

    def test_each_dummy_is_an_empty_placed_and_parented_to_its_attach_bone(self):
        self.import_fixtures('dummies')
        self.assertEqual(dummy_mismatches(oracle.load_fixture('dummies'), self.option, True), [])

    def test_with_parent_to_attach_off_each_follows_its_parent_bone(self):
        self.import_fixtures('dummies', parent_to_attach=False)
        self.assertEqual(dummy_mismatches(oracle.load_fixture('dummies'), self.option, False), [])

    def test_an_empty_follows_its_bone_when_posed(self):
        # Moves the root of the empty's bone chain: a connected bone ignores a pose location
        self.import_fixtures('dummies')
        empty = empties()[0]
        before = empty.matrix_world.copy()
        armature = empty.parent
        root = armature.pose.bones[empty.parent_bone]
        while root.parent is not None:
            root = root.parent
        root.location = (0.0, 0.3, 0.0)
        bpy.context.view_layer.update()
        self.assertGreater((empty.matrix_world.translation - before.translation).length, 0.1)

    def test_with_import_dummies_off_there_are_none(self):
        self.import_fixtures('dummies', import_dummies=False)
        self.assertEqual(empties(), {})

    def test_the_colour_order_of_old_and_new_versions(self):
        for name in ('palette', 'palette_new'):
            helpers.new_scene()
            self.import_fixtures(name)
            self.assertEqual(dummy_mismatches(oracle.load_fixture(name), self.option, True), [], name)


class DummyYUpTests(DummyTests):
    option = 'Y_UP'


class DummyLocalTests(unittest.TestCase):
    """Every local role (Z-up): the empties against the oracle; none for files without dummies."""

    def setUp(self):
        src.register()

    def tearDown(self):
        src.unregister()

    def test_every_role(self):
        for role in ROLES:
            with self.subTest(role=role):
                path = helpers.local_path(role)
                data = oracle.load_local(role)
                if path is None or data is None:
                    self.skipTest(f'no "{role}" file or oracle reading on this machine')
                helpers.new_scene()
                folder, name = os.path.split(path)
                bpy.ops.import_scene.flver(directory=folder, files=[{'name': name}], coordinate_system='Z_UP')
                self.assertEqual(dummy_mismatches(data, 'Z_UP', True), [])


if __name__ == '__main__':
    unittest.main()

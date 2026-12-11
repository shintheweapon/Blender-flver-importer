# Tests of the Bone Orientation option: Game bones take their node's own axes as Armature2JSON exports
# them (tests/oracle.py game_bone_matrix), checked against the rule and, with local files, against
# Armature2JSON's own export code

import importlib
import os
import sys
import unittest

import bpy
from mathutils import Matrix

import helpers
import oracle
import src
from test_decoding import ImportCase
from test_local_files import ROLES

# Positions
TOLERANCE = 1e-5
# Rotations: Blender stores a bone as float32 head and tail plus a roll, so a 5 cm bone pointing near -Y,
# the more so with its head far from the origin, comes back turned slightly (measured: up to 6.0e-4 on
# vanilla ER files, for toe bones within 0.0003 of -Y; the same frame at the origin within 3e-7, and a
# 50 cm bone about 5 times better). A wrong rule is off by about 1.
ROTATION_TOLERANCE = 1e-3


def matrix_far(a, b):
    """The largest difference between two matrices' entries."""
    return max(abs(x - y) for ra, rb in zip(a, b) for x, y in zip(ra, rb))


def armature():
    return next(o for o in bpy.data.objects if o.type == 'ARMATURE')


class GameBoneTests(ImportCase):
    """dummies: rotated, scaled and sheared nodes; bones: several roots, duplicate names, a node on its parent."""

    def test_each_game_bone_has_its_nodes_axes(self):
        for name in ('dummies', 'bones', 'static'):
            helpers.new_scene()
            # Every node, to compare with every node of the reading
            self.import_fixtures(name, bone_orientation='GAME', skip_disabled_bones=False)
            data = oracle.load_fixture(name)
            far = [bone.name for bone, node in zip(oracle.bones_by_node(armature()), data['nodes'])
                   if matrix_far(bone.matrix_local.to_3x3(), oracle.game_bone_matrix(node, self.option).to_3x3())
                   > ROTATION_TOLERANCE
                   or (bone.head_local - oracle.game_bone_matrix(node, self.option).translation).length > TOLERANCE]
            self.assertEqual(far, [], name)

    def test_game_ignores_connect_child_bones(self):
        self.import_fixtures('bones', bone_orientation='GAME', connect_bones=True)
        self.assertEqual([b.name for b in armature().data.bones if b.use_connect], [])


class GameBoneYUpTests(GameBoneTests):
    option = 'Y_UP'


def load_armature2json_transforms():
    """Armature2JSON's core.transforms, from the folder named by armature2json_src in local_paths.json, or None."""
    folder = helpers.local_folder('armature2json_src')
    if folder is None or not os.path.isdir(os.path.join(folder, 'core')):
        return None
    if folder not in sys.path:
        sys.path.insert(0, folder)
    return importlib.import_module('core.transforms')


class GameRoundTripLocalTests(unittest.TestCase):
    """Every unsheared node of each local role: Armature2JSON's export of the Game bone gives the node back."""

    def setUp(self):
        src.register()
        self.transforms = load_armature2json_transforms()
        if self.transforms is None:
            self.skipTest('no "armature2json_src" folder on this machine')

    def tearDown(self):
        src.unregister()

    def check(self, option, armature_world):
        t = self.transforms
        for role in ROLES:
            with self.subTest(role=role, option=option):
                path = helpers.local_path(role)
                data = oracle.load_local(role)
                if path is None or data is None:
                    self.skipTest(f'no "{role}" file or oracle reading on this machine')
                helpers.new_scene()
                folder, name = os.path.split(path)
                bpy.ops.import_scene.flver(directory=folder, files=[{'name': name}], coordinate_system=option,
                                           bone_orientation='GAME', skip_disabled_bones=False)
                rig = armature()
                rig.matrix_world = armature_world
                space = t.space_mapping('BLENDER_WORLD', rig.matrix_world)
                axes = t.axis_matrix()
                far = []
                for bone, node in zip(oracle.bones_by_node(rig), data['nodes']):
                    # Sheared and zero-scale nodes have no rotation for a bone to give back
                    if oracle.sheared(node) or oracle.node_rotation(node) is None:
                        continue
                    exported = t.node_matrix(space, rig.matrix_world, bone.matrix_local, axes)
                    world = oracle.node_world(node)
                    if (matrix_far(exported.to_3x3(), oracle.node_rotation(node)) > ROTATION_TOLERANCE
                            or (exported.translation - world.translation).length > TOLERANCE):
                        far.append(bone.name)
                self.assertEqual(far, [])

    def test_z_up(self):
        self.check('Z_UP', Matrix.Identity(4))

    def test_y_up_with_the_armature_turned_back_to_z_up(self):
        # The Y-up import is the Z-up one turned by Rx(-90 degrees); Rx(+90) turns it back
        self.check('Y_UP', Matrix.Rotation(1.5707963267948966, 4, 'X'))


if __name__ == '__main__':
    unittest.main()

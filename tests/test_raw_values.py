# Tests of the raw FLVER values the import keeps as custom properties (bones, meshes, the header) and
# of the Bitangent attribute, against SoulsFormats' reading: fixtures, and every local role

import os
import unittest

import bpy

import helpers
import oracle
import src
from test_decoding import ImportCase
from test_local_files import ROLES


def f32(values):
    """Each value rounded to float32."""
    return [oracle.float32(v) for v in values]


def layout_key(text):
    """A layout member name without case and underscores: 'BONE_WEIGHTS:UBYTE4_NORM' = 'BoneWeights:UByte4Norm'."""
    return text.replace('_', '').upper()


def raw_value_mismatches(data, objects, armature, collection, path):
    """
    Every raw value the import kept that differs from the oracle's reading.

    Parameters
    ----------
    data : dict
        The oracle's reading of the file.
    objects : dict
        Mesh objects by FLVER mesh index.
    armature : bpy.types.Object or None
        The imported armature.
    collection : bpy.types.Collection
        The model's collection.
    path : str
        The FLVER file, for the header byte SoulsFormats does not expose.

    Returns
    -------
    list of str
    """
    wrong = []
    if armature is not None:
        for bone, node in zip(oracle.bones_by_node(armature), data['nodes']):
            got = {k: bone.get(k) for k in ('flver_node_flags', 'flver_parent_index', 'flver_child_index',
                                             'flver_next_sibling_index', 'flver_previous_sibling_index')}
            want = {'flver_node_flags': node['flags'], 'flver_parent_index': node['parent'],
                    'flver_child_index': node['first_child'], 'flver_next_sibling_index': node['next_sibling'],
                    'flver_previous_sibling_index': node['previous_sibling']}
            for key in ('translation', 'rotation', 'scale', 'bounding_box_min', 'bounding_box_max'):
                value = bone.get('flver_' + key)
                got['flver_' + key] = f32(value) if value is not None else None
                want['flver_' + key] = f32(node[key])
            if got != want:
                wrong.append(f'bone {bone.name}: {sorted(k for k in got if got[k] != want[k])}')
    for index, mesh in oracle.drawable_meshes(data):
        obj = objects[index]
        got = {k: obj.get(k) for k in ('flver_mesh_node_index', 'flver_mesh_material_index', 'flver_material_name',
                                        'flver_mtd_path', 'flver_material_index')}
        got['flver_dynamic'] = obj.get('flver_dynamic')
        got['flver_bone_indices'] = list(obj.get('flver_bone_indices', [None]))
        got['flver_face_set_flags'] = list(obj.get('flver_face_set_flags', [None]))
        got['flver_vertex_layouts'] = [layout_key(t) for t in obj.get('flver_vertex_layouts', [])]
        want = {'flver_mesh_node_index': mesh['node_index'], 'flver_mesh_material_index': mesh['material_index'],
                'flver_material_name': mesh['material'], 'flver_mtd_path': mesh['mtd'],
                'flver_material_index': mesh['material_index_field'], 'flver_dynamic': mesh['dynamic'],
                'flver_bone_indices': mesh['palette'],
                'flver_face_set_flags': [f'0x{flags:08X}' for flags in mesh['face_set_flags']],
                'flver_vertex_layouts': [layout_key(', '.join(b)) for b in mesh['layouts']]}
        if got != want:
            wrong.append(f'mesh {index}: {sorted(k for k in got if got[k] != want[k])}')
        wrong += bitangent_mismatches(obj, mesh, index)
    header = data['header']
    with open(path, 'rb') as fp:
        fp.seek(0x48)
        index_size = fp.read(1)[0]
    got = {k: collection.get('flver_' + k) for k in ('version', 'big_endian', 'unicode', 'unk4a', 'unk4c', 'unk5c',
                                                      'unk5d', 'unk68', 'default_vertex_index_size')}
    want = {k: header[k] for k in ('version', 'big_endian', 'unicode', 'unk4a', 'unk4c', 'unk5c', 'unk5d', 'unk68')}
    want['default_vertex_index_size'] = index_size
    for key in ('bounding_box_min', 'bounding_box_max'):
        value = collection.get('flver_' + key)
        got[key] = f32(value) if value is not None else None
        want[key] = f32(header[key])
    if got != want:
        wrong.append(f'header: {sorted(k for k in got if got[k] != want[k])}')
    return wrong


def bitangent_mismatches(obj, mesh, index):
    """The Bitangent attributes against the oracle: XYZ and W as read; none without the member."""
    has = any(m.startswith('Bitangent:') for b in mesh['layouts'] for m in b)
    attributes = obj.data.attributes
    if not has:
        return [f'mesh {index}: a Bitangent attribute without the member'] if 'flver_bitangent' in attributes else []
    if 'flver_bitangent' not in attributes or 'flver_bitangent_w' not in attributes:
        return [f'mesh {index}: no Bitangent attributes']
    xyz, w = attributes['flver_bitangent'], attributes['flver_bitangent_w']
    if (xyz.data_type, xyz.domain, w.data_type, w.domain) != ('FLOAT_VECTOR', 'POINT', 'FLOAT', 'POINT'):
        return [f'mesh {index}: Bitangent attribute types']
    got = [f32(v.vector) + f32([s.value]) for v, s in zip(xyz.data, w.data)]
    return [] if got == [f32(b) for b in mesh['bitangent']] else [f'mesh {index}: Bitangent values']


def imported():
    """The armature, the mesh objects by index, and the model's collection, after one import."""
    objects = oracle.by_index(o for o in bpy.data.objects if o.type == 'MESH')
    armature = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    any_object = armature or next(iter(objects.values()))
    return armature, objects, any_object.users_collection[0]


class RawValueTests(ImportCase):
    """Fixtures with every kind of raw value: dummies (nodes, header, Bitangent), vertex_data, palette, facesets."""

    FIXTURES = ['dummies', 'vertex_data', 'palette', 'facesets', 'doubled', 'static']

    def test_every_raw_value_equals_soulsformats_reading(self):
        for name in self.FIXTURES:
            helpers.new_scene()
            # Every node, to compare with every node of the reading
            self.import_fixtures(name, skip_disabled_bones=False)
            armature, objects, collection = imported()
            wrong = raw_value_mismatches(oracle.load_fixture(name), objects, armature, collection,
                                         oracle.fixture_path(name))
            self.assertEqual(wrong, [], name)


class RawValueYUpTests(RawValueTests):
    """Raw values don't depend on the axis option."""
    option = 'Y_UP'


class RawValueLocalTests(unittest.TestCase):
    """Every local role, imported once (Z-up)."""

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
                bpy.ops.import_scene.flver(directory=folder, files=[{'name': name}], coordinate_system='Z_UP',
                                           skip_disabled_bones=False)
                armature, objects, collection = imported()
                self.assertEqual(raw_value_mismatches(data, objects, armature, collection, path), [])


if __name__ == '__main__':
    unittest.main()

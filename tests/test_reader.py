# Tests of the reader's raw values (nodes, materials, dummies, header) and of the Bitangent decoding,
# against SoulsFormats' reading of the fixtures; no Blender objects

import unittest

import oracle
from src.flver.decode import inflate
from src.flver.reader import read_flver


def f32(values):
    """Each value rounded to float32."""
    return [oracle.float32(v) for v in values]


class ReaderRawValueTests(unittest.TestCase):
    """dummies: nodes with links, flags, scale and bounding boxes; dummies with every field set."""

    def setUp(self):
        self.data = oracle.load_fixture('dummies')
        self.flver = read_flver(oracle.fixture_path('dummies'))

    def test_every_node_link_is_kept(self):
        got = [(b.parent_index, b.child_index, b.next_sibling_index, b.previous_sibling_index)
               for b in self.flver.bones]
        expected = [(n['parent'], n['first_child'], n['next_sibling'], n['previous_sibling'])
                    for n in self.data['nodes']]
        self.assertEqual(got, expected)

    def test_dummy_fields_are_read_as_soulsformats_reads_them(self):
        got = [(f32(d.position), f32(d.forward), f32(d.upward), d.reference_id, d.parent_bone_index,
                d.attach_bone_index, list(d.color), d.flag1, d.use_upward_vector, d.unk30, d.unk34)
               for d in self.flver.dummies]
        expected = [(d['position'], d['forward'], d['upward'], d['reference_id'], d['parent'], d['attach'],
                     d['color'], d['flag1'], d['use_upward_vector'], d['unk30'], d['unk34'])
                    for d in self.data['dummies']]
        self.assertEqual(got, expected)

    def test_the_material_index_field_is_soulsformats_index(self):
        for mesh, expected in zip(self.flver.meshes, self.data['meshes']):
            material = self.flver.materials[mesh.material_index]
            self.assertEqual((mesh.material_index, material.mtd_path, material.index),
                             (expected['material_index'], expected['mtd'], expected['material_index_field']))


class DummyColourOrderTests(unittest.TestCase):
    """palette (0x20010) stores a dummy's colour B, G, R, A; palette_new (0x2001A) A, R, G, B."""

    def test_both_orders(self):
        for name in ('palette', 'palette_new'):
            expected = [d['color'] for d in oracle.load_fixture(name)['dummies']]
            got = [list(d.color) for d in read_flver(oracle.fixture_path(name)).dummies]
            self.assertEqual(got, expected, name)


class BitangentTests(unittest.TestCase):
    """layouts: one mesh per Bitangent type SoulsFormats reads; dummies mesh 0 has a UByte4 Bitangent."""

    def test_each_bitangent_type_decodes_as_soulsformats_reads_it(self):
        for name in ('layouts', 'dummies'):
            data = oracle.load_fixture(name)
            for index, (inflated, expected) in enumerate(zip(inflate(read_flver(oracle.fixture_path(name))),
                                                             data['meshes'])):
                has = any(m.startswith('Bitangent:') for b in expected['layouts'] for m in b)
                got = inflated.vertices.bitangents
                if has:
                    self.assertEqual([f32(b) if b else b for b in got], [f32(b) for b in expected['bitangent']],
                                     f'{name} mesh {index}')
                else:
                    self.assertEqual(set(got), {None}, f'{name} mesh {index}')


if __name__ == '__main__':
    unittest.main()

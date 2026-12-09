# Tests of the vertex data an import writes beside positions and weights: UV maps and attributes,
# against SoulsFormats' reading of the vertex_data fixture (tests/fixtures/vertex_data.json)

import unittest

import oracle
from test_decoding import ImportCase, as_float32

# Blender keeps at most this many UV maps on a mesh; later UV sets become attributes
UV_MAPS = 8


def uv_map_names(count):
    """The UV map names an import gives the first ``count`` UV sets, written out apart from the add-on."""
    return ['UVMap'] + [f'UVMap.{n:03d}' for n in range(1, count)]


def point_values(obj, name, field):
    """Per vertex, the values of a POINT attribute, rounded to float32."""
    attribute = obj.data.attributes[name]
    return [as_float32(getattr(item, field)) for item in attribute.data]


class UvSetTests(ImportCase):
    """vertex_data mesh 0 has 10 UV sets: sets 0 to 7 become UV maps, sets 8 and 9 attributes."""

    def setUp(self):
        super().setUp()
        self.data = oracle.load_fixture('vertex_data')
        self.import_fixtures('vertex_data')

    def test_the_first_eight_sets_are_uv_maps_in_set_order(self):
        obj = self.meshes()[0]
        uvs = self.data['meshes'][0]['uvs']
        self.assertEqual(len(uvs), 10)
        self.assertEqual([layer.name for layer in obj.data.uv_layers], uv_map_names(UV_MAPS))
        for number in range(UV_MAPS):
            layer = obj.data.uv_layers[number]
            got = {loop.vertex_index: as_float32(layer.data[loop.index].uv) for loop in obj.data.loops}
            expected = {i: as_float32(oracle.uv_in_blender(uv)) for i, uv in enumerate(uvs[number])
                        if i in got}
            # Blender holds 1 - v; compare in the file's convention
            got = {i: as_float32([u, 1.0 - v]) for i, (u, v) in got.items()}
            self.assertEqual(got, expected, f'set {number}')

    def test_later_sets_are_point_attributes_in_the_same_convention(self):
        obj = self.meshes()[0]
        uvs = self.data['meshes'][0]['uvs']
        for number in range(UV_MAPS, len(uvs)):
            name = f'flver_uv_{number}'
            attribute = obj.data.attributes[name]
            self.assertEqual((attribute.data_type, attribute.domain), ('FLOAT2', 'POINT'), name)
            got = [as_float32([u, 1.0 - v]) for u, v in point_values(obj, name, 'vector')]
            self.assertEqual(got, [as_float32(oracle.uv_in_blender(uv)) for uv in uvs[number]], name)
        self.assertNotIn(f'flver_uv_{len(uvs)}', obj.data.attributes)

    def test_a_mesh_with_one_set_has_one_uv_map(self):
        # vertex_data mesh 1: one Short2 UV member
        obj = self.meshes()[1]
        self.assertEqual([layer.name for layer in obj.data.uv_layers], ['UVMap'])


class UvSetYUpTests(UvSetTests):
    option = 'Y_UP'


if __name__ == '__main__':
    unittest.main()

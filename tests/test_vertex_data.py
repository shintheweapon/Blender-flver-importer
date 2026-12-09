# Tests of the vertex data an import writes beside positions and weights: UV maps and attributes,
# against SoulsFormats' reading of the vertex_data fixture (tests/fixtures/vertex_data.json)

import unittest

import helpers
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


def colour_names(count):
    """The colour attribute names an import gives ``count`` colour sets, written out apart from the add-on."""
    return ['Color'] + [f'Color.{n:03d}' for n in range(1, count)]


class ColourTests(ImportCase):
    """vertex_data: mesh 0 has 2 colour sets, mesh 1 one; layouts mesh 0 has none."""

    def test_each_set_is_a_point_colour_attribute_with_the_values_as_read(self):
        data = oracle.load_fixture('vertex_data')
        self.import_fixtures('vertex_data')
        objects = self.meshes()
        for index, mesh in enumerate(data['meshes']):
            colours = objects[index].data.color_attributes
            self.assertEqual([c.name for c in colours], colour_names(len(mesh['colors'])), f'mesh {index}')
            for name, expected in zip(colour_names(len(mesh['colors'])), mesh['colors']):
                attribute = colours[name]
                self.assertEqual((attribute.data_type, attribute.domain), ('FLOAT_COLOR', 'POINT'), name)
                self.assertEqual([as_float32(c.color) for c in attribute.data],
                                 [as_float32(c) for c in expected], f'mesh {index} {name}')

    def test_the_first_set_is_the_active_and_the_render_colour(self):
        self.import_fixtures('vertex_data')
        colours = self.meshes()[0].data.color_attributes
        self.assertEqual(colours.active_color_name, 'Color')
        self.assertEqual(colours.default_color_name, 'Color')

    def test_a_mesh_without_colour_sets_has_no_colour_attribute(self):
        data = oracle.load_fixture('layouts')
        self.assertEqual(data['meshes'][0]['colors'], [])
        self.import_fixtures('layouts')
        self.assertEqual(len(self.meshes()[0].data.color_attributes), 0)


def tangent_names(number):
    """The XYZ and W attribute names of tangent set ``number``, written out apart from the add-on."""
    base = 'flver_tangent' if number == 0 else f'flver_tangent_{number}'
    return base, base + '_w'


class TangentTests(ImportCase):
    """vertex_data: mesh 0 (skinned) has 3 tangent sets; mesh 1 (static, in rotated, scaled and
    mirrored nodes) has one; the static fixture has none."""

    def setUp(self):
        super().setUp()
        self.data = oracle.load_fixture('vertex_data')
        self.import_fixtures('vertex_data')

    def test_each_set_is_a_direction_and_a_w_attribute(self):
        objects = self.meshes()
        for index, mesh in enumerate(self.data['meshes']):
            obj = objects[index]
            for number, tangents in enumerate(mesh['tangents']):
                xyz_name, w_name = tangent_names(number)
                xyz, w = obj.data.attributes[xyz_name], obj.data.attributes[w_name]
                self.assertEqual((xyz.data_type, xyz.domain), ('FLOAT_VECTOR', 'POINT'), xyz_name)
                self.assertEqual((w.data_type, w.domain), ('FLOAT', 'POINT'), w_name)
                expected = [oracle.direction_in_blender(self.data, mesh, j, t, self.option)
                            for j, t in enumerate(tangents)]
                got = [item.vector for item in xyz.data]
                if mesh['dynamic']:
                    # Only axes swapped or negated: the values stay exact
                    self.assertEqual([as_float32(v) for v in got], [as_float32(v) for v in expected],
                                     f'mesh {index} {xyz_name}')
                else:
                    far = [j for j, (g, e) in enumerate(zip(got, expected)) if (g - e).length > 1e-5]
                    self.assertEqual(far, [], f'mesh {index} {xyz_name}')
                # W is kept as read, also under the options' mirror
                self.assertEqual([as_float32([item.value]) for item in w.data],
                                 [as_float32([t[3]]) for t in tangents], f'mesh {index} {w_name}')
            self.assertNotIn(tangent_names(len(mesh['tangents']))[0], obj.data.attributes)

    def test_the_normal_w_is_an_integer_attribute(self):
        objects = self.meshes()
        for index, mesh in enumerate(self.data['meshes']):
            attribute = objects[index].data.attributes['flver_normal_w']
            self.assertEqual((attribute.data_type, attribute.domain), ('INT', 'POINT'))
            self.assertEqual([item.value for item in attribute.data], mesh['normal_w'], f'mesh {index}')

    def test_a_mesh_without_tangent_sets_has_no_tangent_attribute(self):
        helpers.new_scene()
        self.assertEqual(oracle.load_fixture('static')['meshes'][0]['tangents'], [])
        self.import_fixtures('static')
        self.assertNotIn('flver_tangent', self.meshes()[0].data.attributes)


class TangentYUpTests(TangentTests):
    option = 'Y_UP'


# How far a corner normal may be from the file's: Blender stores custom normals packed. Measured on a
# vanilla ER body part (35,613 corners): up to 0.0027, on Blender 4.2.1 and 4.5.0.
NORMAL_TOLERANCE = 5e-3


def expected_normal(data, mesh, vertex, option):
    """A vertex's normal as Blender should show it: mapped, unit length (unless zero)."""
    n = oracle.direction_in_blender(data, mesh, vertex, mesh['normal'][vertex], option, normal=True)
    return n.normalized() if n.length > 0 else n


class CustomNormalTests(ImportCase):
    """vertex_data: the file's normals become custom normals, a static mesh's through its node."""

    def test_corner_normals_are_the_files_normals(self):
        data = oracle.load_fixture('vertex_data')
        self.import_fixtures('vertex_data')
        for index, obj in self.meshes().items():
            mesh = data['meshes'][index]
            self.assertTrue(obj.data.has_custom_normals, f'mesh {index}')
            far = [loop.vertex_index for loop, corner in zip(obj.data.loops, obj.data.corner_normals)
                   if (corner.vector - expected_normal(data, mesh, loop.vertex_index, self.option)).length
                   > NORMAL_TOLERANCE]
            self.assertEqual(far, [], f'mesh {index}: vertices whose corner normal is off')

    def test_with_the_option_off_blender_computes_the_normals(self):
        self.import_fixtures('vertex_data', custom_normals=False)
        for index, obj in self.meshes().items():
            self.assertFalse(obj.data.has_custom_normals, f'mesh {index}')


class CustomNormalYUpTests(CustomNormalTests):
    option = 'Y_UP'


if __name__ == '__main__':
    unittest.main()

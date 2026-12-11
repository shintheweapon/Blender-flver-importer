# Imports real game and mod files listed in tests/local_paths.json (git-ignored); each test skips
# when its file or its oracle reading (tests/make_oracle.py local) is missing on this machine.

import os
import unittest

import bpy
from mathutils import Vector

import helpers
import oracle
from test_vertex_data import expected_normal

# How far a corner normal may be from the reference Blender makes of the oracle's normals; measured:
# none, on Blender 4.2.1 and 4.5.0 and every local role
REFERENCE_TOLERANCE = 0.0
import src
from src.flver.decode import inflate
from src.flver.reader import read_flver


class CrashTests(unittest.TestCase):
    """Files whose meshes are only degenerate triangles; such a mesh crashed Blender."""

    def check_imports_without_crashing(self, role):
        path = helpers.local_path(role)
        data = oracle.load_local(role)
        if path is None or data is None:
            self.skipTest(f'no "{role}" file or oracle reading on this machine')
        result = helpers.import_in_child_blender(path)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        self.assertIn(f'MESHES {len(oracle.drawable_meshes(data))}', result.stdout)

    def test_mod_with_hidden_meshes(self):
        self.check_imports_without_crashing('mod_crash')

    def test_sekiro_folder_file_with_degenerate_meshes(self):
        self.check_imports_without_crashing('sk_static_degenerate')


def f32(values):
    """Each value as float32, for exact comparison with the oracle."""
    return [oracle.float32(v) for v in values]


# Every local role; 'souls_formats_project' in local_paths.json is a setting, not a file
ROLES = ['weapon', 'body', 'bb_body', 'static', 'half4_uv', 'byte4_uv', 'nr_ushort2', 'sk_static_degenerate',
         'mod_crash', 'many_uv', 'dummy_parent']


class DecodeLocalTests(unittest.TestCase):
    """The decoder's vertex data against SoulsFormats', mesh by mesh, for every mesh that is drawn."""

    def check_role(self, role):
        path = helpers.local_path(role)
        data = oracle.load_local(role)
        if path is None or data is None:
            self.skipTest(f'no "{role}" file or oracle reading on this machine')
        inflated = inflate(read_flver(path))
        wrong = []
        for index, expected in oracle.drawable_meshes(data):
            v = inflated[index].vertices
            checks = {
                'position': ([f32(p) for p in v.positions], [f32(p) for p in expected['position']]),
                'normal': ([f32(n) + [w] for n, w in zip(v.normals, v.normal_w)],
                           [f32(n) + [w] for n, w in zip(expected['normal'], expected['normal_w'])]),
                'uv sets': ([[f32(uv) for uv in s] for s in v.uv_sets], [[f32(uv) for uv in s] for s in expected['uvs']]),
                'tangents': ([[f32(t) for t in s] for s in v.tangents], [[f32(t) for t in s] for s in expected['tangents']]),
                'colours': ([[f32(c) for c in s] for s in v.colors], [[f32(c) for c in s] for s in expected['colors']]),
            }
            if any(m.startswith('Bitangent:') for buffer in expected['layouts'] for m in buffer):
                checks['bitangent'] = ([f32(b) for b in v.bitangents], [f32(b) for b in expected['bitangent']])
            if all(w is not None for w in v.bone_weights):
                checks['bone weights'] = ([f32(w) for w in v.bone_weights], [f32(w) for w in expected['bone_weights']])
                checks['bone indices'] = ([list(i) for i in v.bone_indices], expected['bone_indices'])
            for what, (got, want) in checks.items():
                if got != want:
                    wrong.append(f'mesh {index} {what}')
        self.assertEqual(wrong, [])

    def test_every_role(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.check_role(role)


class BoneLocalTests(unittest.TestCase):
    """Every node becomes a bone, with its head at the node's world position (Z-up)."""

    def setUp(self):
        helpers.new_scene()
        src.register()

    def tearDown(self):
        src.unregister()

    def check_role(self, role):
        path = helpers.local_path(role)
        data = oracle.load_local(role)
        if path is None or data is None:
            self.skipTest(f'no "{role}" file or oracle reading on this machine')
        helpers.new_scene()
        folder, name = os.path.split(path)
        # Every node, to compare with every node of the reading
        bpy.ops.import_scene.flver(directory=folder, files=[{'name': name}], coordinate_system='Z_UP',
                                   skip_disabled_bones=False)
        armature = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
        self.assertEqual(len(armature.data.bones), len(data['nodes']))
        far = [bone.name for bone, node in zip(oracle.bones_by_node(armature), data['nodes'])
               if (bone.head_local - oracle.map_point('Z_UP', oracle.node_world(node).translation)).length > 1e-4]
        self.assertEqual(far, [])
        # Skinned vertices: the weighted groups are the bones of the oracle's bone indices; a vertex whose
        # weights are all zero follows its normal W node (else its first bone index) fully
        names = [b.name for b in oracle.bones_by_node(armature)]
        objects = oracle.by_index(o for o in bpy.data.objects if o.type == 'MESH')
        wrong, zero_weight = 0, 0
        for index, mesh in oracle.drawable_meshes(data):
            if not mesh['dynamic'] or data['version'] <= 0x20010:
                continue
            obj = objects[index]
            for j, vertex in enumerate(obj.data.vertices):
                indices, weights = mesh['bone_indices'][j], mesh['bone_weights'][j]
                expected = {names[i] for i, w in zip(indices, weights) if w > 0}
                if not expected:
                    zero_weight += 1
                    w = mesh['normal_w'][j]
                    expected = {names[w if 0 <= w < len(names) else indices[0]]}
                if {obj.vertex_groups[g.group].name for g in vertex.groups if g.weight > 0} != expected:
                    wrong += 1
        self.assertEqual(wrong, 0, f'{zero_weight} vertices with all-zero weights')
        # Positions: a static mesh's vertex moved by its node's world matrix, a skinned one as stored;
        # a static vertex follows its node fully
        misplaced, unbound = 0, 0
        worlds = [oracle.node_world(n) for n in data['nodes']]
        for index, mesh in oracle.drawable_meshes(data):
            obj = objects[index]
            for j, vertex in enumerate(obj.data.vertices):
                p = Vector(mesh['position'][j])
                if not mesh['dynamic']:
                    w = mesh['normal_w'][j]
                    node = w if 0 <= w < len(worlds) else mesh['bone_indices'][j][0]
                    p = worlds[node] @ p
                    groups = [(obj.vertex_groups[g.group].name, g.weight) for g in vertex.groups if g.weight > 0]
                    if groups != [(names[node], 1.0)]:
                        unbound += 1
                if (vertex.co - oracle.map_point('Z_UP', p)).length > 1e-4:
                    misplaced += 1
        self.assertEqual((misplaced, unbound), (0, 0))

    def test_every_role(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.check_role(role)


def flat_f32(values):
    """A list of number sequences as one flat list of float32 values."""
    return [oracle.float32(c) for v in values for c in v]


class VertexDataLocalTests(unittest.TestCase):
    """Each role imported once (Z-up): every drawn mesh's vertex data against the oracle."""

    def setUp(self):
        src.register()

    def tearDown(self):
        src.unregister()

    def check_uv_sets(self, obj, mesh, wrong):
        """Sets 0 to 7 as UV maps in set order, later sets as flver_uv_<n> attributes, all as (u, 1 - v)."""
        index = obj['flver_mesh_index']
        data = obj.data
        loop_vertices = [0] * len(data.loops)
        data.loops.foreach_get('vertex_index', loop_vertices)
        if len(data.uv_layers) != min(len(mesh['uvs']), 8):
            wrong.append(f'mesh {index}: {len(data.uv_layers)} UV maps for {len(mesh["uvs"])} sets')
            return
        for number, uv_set in enumerate(mesh['uvs']):
            expected = [oracle.uv_in_blender(uv) for uv in uv_set]
            if number < 8:
                stored = [0.0] * (2 * len(data.loops))
                data.uv_layers[number].data.foreach_get('uv', stored)
                expected = [expected[i] for i in loop_vertices]
            else:
                attribute = data.attributes.get(f'flver_uv_{number}')
                if attribute is None or attribute.domain != 'POINT':
                    wrong.append(f'mesh {index}: no point attribute flver_uv_{number}')
                    continue
                stored = [0.0] * (2 * len(data.vertices))
                attribute.data.foreach_get('vector', stored)
            got = [(stored[k], 1.0 - stored[k + 1]) for k in range(0, len(stored), 2)]
            if flat_f32(got) != flat_f32(expected):
                wrong.append(f'mesh {index}: UV set {number}')

    @staticmethod
    def point_values(attribute, field, width):
        """A POINT attribute's values, ``width`` numbers per vertex, as tuples."""
        stored = [0.0] * (width * len(attribute.data))
        attribute.data.foreach_get(field, stored)
        return [tuple(stored[k:k + width]) for k in range(0, len(stored), width)]

    def check_colours(self, obj, mesh, wrong):
        """Each colour set as a POINT FLOAT_COLOR attribute Color, Color.001 ..., values as read."""
        index = obj['flver_mesh_index']
        colours = obj.data.color_attributes
        if len(colours) != len(mesh['colors']):
            wrong.append(f'mesh {index}: {len(colours)} colour attributes for {len(mesh["colors"])} sets')
            return
        for number, expected in enumerate(mesh['colors']):
            attribute = colours[number]
            if (attribute.data_type, attribute.domain) != ('FLOAT_COLOR', 'POINT'):
                wrong.append(f'mesh {index}: colour set {number} is {attribute.data_type} {attribute.domain}')
            elif flat_f32(self.point_values(attribute, 'color', 4)) != flat_f32(expected):
                wrong.append(f'mesh {index}: colour set {number}')

    def check_tangents(self, data, obj, mesh, wrong):
        """Each tangent set as flver_tangent(_n) in Blender's space and flver_tangent(_n)_w as read;
        the normal W as flver_normal_w."""
        index = obj['flver_mesh_index']
        attributes = obj.data.attributes
        for number, tangents in enumerate(mesh['tangents']):
            base = 'flver_tangent' if number == 0 else f'flver_tangent_{number}'
            if base not in attributes or base + '_w' not in attributes:
                wrong.append(f'mesh {index}: no {base}')
                continue
            got = self.point_values(attributes[base], 'vector', 3)
            expected = [oracle.direction_in_blender(data, mesh, j, t, 'Z_UP') for j, t in enumerate(tangents)]
            if mesh['dynamic']:
                if flat_f32(got) != flat_f32(expected):
                    wrong.append(f'mesh {index}: {base}')
            elif any((Vector(g) - e).length > 1e-5 for g, e in zip(got, expected)):
                wrong.append(f'mesh {index}: {base} (static)')
            if flat_f32(self.point_values(attributes[base + '_w'], 'value', 1)) != flat_f32([[t[3]] for t in tangents]):
                wrong.append(f'mesh {index}: {base}_w')
        if f'flver_tangent_{len(mesh["tangents"])}' in attributes:
            wrong.append(f'mesh {index}: more tangent attributes than sets')
        normal_w = attributes.get('flver_normal_w')
        if normal_w is None or [int(v[0]) for v in self.point_values(normal_w, 'value', 1)] != mesh['normal_w']:
            wrong.append(f'mesh {index}: flver_normal_w')

    @staticmethod
    def corner_normals(mesh_data):
        """A mesh's corner normals as one flat list."""
        corners = [0.0] * (3 * len(mesh_data.loops))
        mesh_data.corner_normals.foreach_get('vector', corners)
        return corners

    def check_normals(self, data, obj, mesh, wrong):
        """
        The corner normals are what Blender makes of the file's normals.

        Blender stores custom normals packed; on real files a few hundred of about 1.8 million
        corners come back far from the normal given (cause not known; the same on 4.2.1 and
        4.5.0). So the reference is a copy of the mesh given the oracle's normals through the
        same Blender call: the import must give Blender the same normals.
        """
        index = obj['flver_mesh_index']
        if not obj.data.has_custom_normals:
            wrong.append(f'mesh {index}: no custom normals')
            return
        reference = obj.data.copy()
        try:
            reference.normals_split_custom_set_from_vertices(
                [expected_normal(data, mesh, j, 'Z_UP') for j in range(len(mesh['normal']))])
            got, want = self.corner_normals(obj.data), self.corner_normals(reference)
        finally:
            bpy.data.meshes.remove(reference)
        worst = max(abs(g - w) for g, w in zip(got, want))
        if worst > REFERENCE_TOLERANCE:
            wrong.append(f'mesh {index}: a corner normal {worst:.6f} from the reference')

    def check_role(self, role):
        path = helpers.local_path(role)
        data = oracle.load_local(role)
        if path is None or data is None:
            self.skipTest(f'no "{role}" file or oracle reading on this machine')
        helpers.new_scene()
        folder, name = os.path.split(path)
        bpy.ops.import_scene.flver(directory=folder, files=[{'name': name}], coordinate_system='Z_UP')
        objects = oracle.by_index(o for o in bpy.data.objects if o.type == 'MESH')
        wrong = []
        for index, mesh in oracle.drawable_meshes(data):
            self.check_uv_sets(objects[index], mesh, wrong)
            self.check_colours(objects[index], mesh, wrong)
            self.check_tangents(data, objects[index], mesh, wrong)
            self.check_normals(data, objects[index], mesh, wrong)
        self.assertEqual(wrong, [])

    def test_every_role(self):
        for role in ROLES:
            with self.subTest(role=role):
                self.check_role(role)


class WindingLocalTests(unittest.TestCase):
    """Faces point the way the file's normals do, in both options (see oracle.winding_mismatches)."""

    def setUp(self):
        src.register()

    def tearDown(self):
        src.unregister()

    def check(self, option):
        for role in ROLES:
            with self.subTest(role=role, option=option):
                path = helpers.local_path(role)
                data = oracle.load_local(role)
                if path is None or data is None:
                    self.skipTest(f'no "{role}" file or oracle reading on this machine')
                helpers.new_scene()
                folder, name = os.path.split(path)
                bpy.ops.import_scene.flver(directory=folder, files=[{'name': name}], coordinate_system=option)
                objects = oracle.by_index(o for o in bpy.data.objects if o.type == 'MESH')
                mismatches, checked = oracle.winding_mismatches(data, objects, option)
                self.assertEqual(mismatches, 0, f'{mismatches} of {checked} faces')

    def test_z_up(self):
        self.check('Z_UP')

    def test_y_up(self):
        self.check('Y_UP')


if __name__ == '__main__':
    unittest.main()

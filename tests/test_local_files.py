# Imports real game and mod files listed in tests/local_paths.json (git-ignored); each test skips
# when its file or its oracle reading (tests/make_oracle.py local) is missing on this machine.

import unittest

import helpers
import oracle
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
         'mod_crash']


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
            }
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


if __name__ == '__main__':
    unittest.main()

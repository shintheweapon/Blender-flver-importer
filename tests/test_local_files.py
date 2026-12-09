# Imports real game and mod files listed in tests/local_paths.json (git-ignored); each test skips
# when its file or its oracle reading (tests/make_oracle.py local) is missing on this machine.

import unittest

import helpers
import oracle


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


if __name__ == '__main__':
    unittest.main()

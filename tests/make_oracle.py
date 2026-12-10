"""
Build the test oracle (``tests/oracle``, C# on SoulsFormatsNEXT) and write its JSON.

    python tests/make_oracle.py fixtures   rewrite tests/fixtures/*.flver and *.json (committed)
    python tests/make_oracle.py local      write tests/local_oracle/<role>.json for every role in
                                           tests/local_paths.json (git-ignored)

SoulsFormatsNEXT is not included. Its project file is read from the ``souls_formats_project`` key of
``tests/local_paths.json``, for example ``"<path to SoulsFormatsNEXT>/SoulsFormats/SoulsFormats.csproj"``.
Runs with any Python 3; Blender is not needed.
"""

import json
import os
import subprocess
import sys

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
ORACLE_DIR = os.path.join(TESTS_DIR, 'oracle')
EXE = os.path.join(ORACLE_DIR, 'bin', 'Release', 'net9.0', 'flveroracle.exe')
LOCAL_PATHS = os.path.join(TESTS_DIR, 'local_paths.json')
SETTINGS_KEY = 'souls_formats_project'
# Keys of local_paths.json that are settings, not FLVER files to read
SETTINGS_KEYS = {SETTINGS_KEY, 'armature2json_src'}


def local_paths() -> dict:
    """
    Read ``tests/local_paths.json``.

    Returns
    -------
    dict
        Role (or setting) to path.

    Raises
    ------
    SystemExit
        When the file is missing.
    """
    if not os.path.isfile(LOCAL_PATHS):
        sys.exit(f'{LOCAL_PATHS} is missing; see the module docstring')
    with open(LOCAL_PATHS, encoding='utf-8') as fp:
        return json.load(fp)


def build(paths: dict) -> None:
    """
    Build the oracle in Release against SoulsFormatsNEXT.

    Parameters
    ----------
    paths : dict
        The local paths; must hold ``souls_formats_project``.
    """
    project = paths.get(SETTINGS_KEY)
    if not project:
        sys.exit(f'set "{SETTINGS_KEY}" in {LOCAL_PATHS}')
    subprocess.run(['dotnet', 'build', '-c', 'Release', '-nologo', '-v', 'q',
                    f'-p:SoulsFormatsProject={project}'], cwd=ORACLE_DIR, check=True)


def run(*args: str) -> None:
    """Run the built oracle with a 1 GB heap cap."""
    env = dict(os.environ, DOTNET_GCHeapHardLimit='0x40000000')
    subprocess.run([EXE, *args], check=True, env=env)


def main() -> int:
    """Build the oracle and write the fixtures or the local JSON."""
    if len(sys.argv) != 2 or sys.argv[1] not in ('fixtures', 'local'):
        print(__doc__)
        return 2
    paths = local_paths()
    build(paths)
    if sys.argv[1] == 'fixtures':
        run('fixtures', os.path.join(TESTS_DIR, 'fixtures'))
        return 0
    out_dir = os.path.join(TESTS_DIR, 'local_oracle')
    os.makedirs(out_dir, exist_ok=True)
    for role, path in paths.items():
        if role in SETTINGS_KEYS:
            continue
        run('dump', path, os.path.join(out_dir, role + '.json'))
        print(f'wrote {role}')
    return 0


if __name__ == '__main__':
    sys.exit(main())

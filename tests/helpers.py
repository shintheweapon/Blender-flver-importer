# Shared helpers for the tests: a clean scene, this machine's local test files, and imports in a
# child Blender

import json
import os
import subprocess
from typing import Optional

import bpy

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(TESTS_DIR)
LOCAL_PATHS = os.path.join(TESTS_DIR, 'local_paths.json')


def new_scene() -> None:
    """Empty the current file so each test starts from a clean scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def local_path(key: str) -> Optional[str]:
    """
    Look up a local test file by its role.

    The paths live in ``tests/local_paths.json``, which git ignores, because
    they point at game files on this machine. The file holds one JSON object
    of role to path, for example ``{"weapon": "<path to a .flver>"}``.

    Parameters
    ----------
    key : str
        The role of the file, for example ``"weapon"``.

    Returns
    -------
    str or None
        The path, or None when the JSON file, the key or the file it names
        is missing, so the test can skip.
    """
    if not os.path.isfile(LOCAL_PATHS):
        return None
    with open(LOCAL_PATHS, encoding='utf-8') as fp:
        path = json.load(fp).get(key)
    return path if path and os.path.isfile(path) else None


def local_folder(key: str) -> Optional[str]:
    """
    Look up a local folder setting in ``tests/local_paths.json``, for example ``"armature2json_src"``.

    Returns
    -------
    str or None
        The folder, or None when the JSON file, the key or the folder is missing, so the test can skip.
    """
    if not os.path.isfile(LOCAL_PATHS):
        return None
    with open(LOCAL_PATHS, encoding='utf-8') as fp:
        path = json.load(fp).get(key)
    return path if path and os.path.isdir(path) else None


def import_in_child_blender(path: str, timeout: float = 300) -> subprocess.CompletedProcess:
    """
    Import a FLVER in a separate background Blender, so a crash cannot end the test run.

    Parameters
    ----------
    path : str
        The FLVER to import.
    timeout : float
        Seconds before the child is stopped.

    Returns
    -------
    subprocess.CompletedProcess
        The child's exit code and output. On success its output has a line
        ``MESHES <n>`` with the number of mesh objects made.

    Raises
    ------
    subprocess.TimeoutExpired
        When the child runs longer than ``timeout``.
    """
    code = (
        "import sys, bpy\n"
        f"sys.path.insert(0, {REPO_DIR!r})\n"
        "import src, src.importer\n"
        "src.register()\n"
        f"src.importer.import_flver({path!r})\n"
        "print('MESHES', sum(1 for o in bpy.data.objects if o.type == 'MESH' and 'flver_mesh_index' in o))\n"
    )
    return subprocess.run([bpy.app.binary_path, '-b', '--factory-startup', '--python-expr', code],
                          capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)

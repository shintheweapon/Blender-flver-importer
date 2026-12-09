# Shared helpers for the tests: a clean scene and this machine's local test files

import json
import os
from typing import Optional

import bpy

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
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

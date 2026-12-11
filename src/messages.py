# Every report text of the add-on, as templates with named fields; plain Python.
# The templates are also the keys of the translations.

SPEEDTREE = "{name} is a SpeedTree FLVER, which this add-on cannot import"
IMPORT_FAILED = "Could not import {name}: {error}"
FILE_ENDS_EARLY = "the file ends early; it may be cut short or not a FLVER file"
UNSUPPORTED_MEMBER = "a vertex member of semantic {semantic} stored as {type}, which cannot be read"
DISABLED_KEPT = "{name}: kept {count} Disabled bones that meshes or dummies use"


def templates() -> dict:
    """
    List every message template of this module.

    Returns
    -------
    dict
        Constant name to template, for every upper-case string constant.
    """
    return {name: value for name, value in globals().items()
            if name.isupper() and isinstance(value, str)}

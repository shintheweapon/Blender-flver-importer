# Simplified Chinese (zh_HANS) translations of the add-on's texts; plain Python.
# Keys are (context, English text) as bpy.app.translations expects; the
# English texts must match the code exactly (tests check this).

from typing import Dict, Tuple

# Blender's default translation context
DEFAULT = '*'

_TEXTS = {
    "Coordinate System": "坐标系",
    "Z-up (Blender)": "Z轴朝上 (Blender)",
    "Convert to Blender's Z-up coordinate system": "转换为 Blender 的 Z 轴朝上坐标系",
    "Y-up (Native)": "Y轴朝上 (原生)",
    "Keep FromSoftware's Y-up coordinate system": "保留 FromSoftware 的 Y 轴朝上坐标系",
    "Connect Child Bones": "连接子骨骼",
    ("Connect single-child bones to their parent (sets use_connect). "
     "Branching bones are unaffected."):
        "将单子骨骼连接到父骨骼（设置 use_connect）。分支骨骼不受影响。",
}


def table() -> Dict[Tuple[str, str], str]:
    """
    Build the translation table to register with Blender.

    Returns
    -------
    dict
        ``{(context, English): Chinese}``, every text under the default
        context.
    """
    return {(DEFAULT, english): chinese for english, chinese in _TEXTS.items()}

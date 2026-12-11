# Simplified Chinese (zh_HANS) translations of the add-on's texts; plain Python.
# Keys are (context, English text) as bpy.app.translations expects; the
# English texts must match the code exactly (tests check this).

from typing import Dict, Tuple

from . import messages

# Blender's default translation context
DEFAULT = '*'
# The importer options' own context. Blender looks an option's name and enum
# items up in the property's context; with the default one, its own catalog
# wins for "Coordinate System" (坐标系统) over this table's 坐标系.
CONTEXT = 'FLVER'

_TEXTS = {
    "Coordinate System": "坐标系",
    "Z-up (Blender)": "Z轴朝上 (Blender)",
    "Convert to Blender's Z-up coordinate system": "转换为 Blender 的 Z 轴朝上坐标系",
    "Y-up (Z mirrored)": "Y轴朝上（Z 轴镜像）",
    "Y up, with Z negated so the model is the right way round, as in glTF (faces +Z)":
        "Y 轴朝上，并将 Z 取反，使模型方向正确，与 glTF 相同（面向 +Z）",
    "Bone Orientation": "骨骼朝向",
    "How each bone is turned": "每根骨骼的朝向方式",
    "Tidy": "整理",
    "Each bone points at its children; a leaf follows its parent; rolls face up (+Z)":
        "每根骨骼指向其子骨骼；末端骨骼沿父骨骼方向；扭转朝上（+Z）",
    "Game": "原版",
    "Each bone takes its node's own axes, as Armature2JSON exports them; Connect Child Bones is not used":
        "每根骨骼使用其节点自身的轴向，与 Armature2JSON 导出时相同；不使用“连接子骨骼”",
    "Skip Disabled Bones": "跳过禁用的骨骼",
    "Make no bones for the nodes the file marks Disabled, unless a mesh or dummy uses them; off, every node becomes a bone":
        "不为文件标记为禁用的节点创建骨骼（网格或 Dummy 用到的除外）；关闭则每个节点都成为骨骼",
    "Connect Child Bones": "连接子骨骼",
    ("Connect single-child bones to their parent (sets use_connect). "
     "Branching bones are unaffected. Tidy only"):
        "将单子骨骼连接到父骨骼（设置 use_connect）。分支骨骼不受影响。仅限整理",
    "Custom Normals": "自定义法向",
    "Use the file's vertex normals. Off: Blender computes smooth normals from the faces":
        "使用文件中的顶点法向。关闭时由 Blender 根据面计算平滑法向",
    "Import Dummies": "导入 Dummy",
    "Make an empty for each dummy point (FLVER markers for hits, effects and attachments)":
        "为每个 Dummy 点创建空物体（FLVER 中用于命中、特效和挂载的标记点）",
    "Parent to Attach Bone": "Dummy 父级设为挂载骨骼",
    "Each dummy follows its attach bone; off, its parent bone":
        "每个 Dummy 跟随其挂载骨骼；关闭时跟随其父骨骼",
}

# Report texts (messages.py); reports are looked up under the default context
_MESSAGES = {
    messages.SPEEDTREE: "{name} 是 SpeedTree FLVER，本插件无法导入",
    messages.IMPORT_FAILED: "无法导入 {name}：{error}",
    messages.FILE_ENDS_EARLY: "文件提前结束；它可能不完整，或不是 FLVER 文件",
    messages.UNSUPPORTED_MEMBER: "顶点成员的语义为 {semantic}、存储类型为 {type}，无法读取",
    messages.DISABLED_KEPT: "{name}：保留了 {count} 根被网格或 Dummy 使用的禁用骨骼",
}


def table() -> Dict[Tuple[str, str], str]:
    """
    Build the translation table to register with Blender.

    Returns
    -------
    dict
        ``{(context, English): Chinese}``: the option texts under both the
        default context and :data:`CONTEXT`, the importer options' own, and
        the report texts under the default context.
    """
    entries = {(context, english): chinese
               for context in (DEFAULT, CONTEXT)
               for english, chinese in _TEXTS.items()}
    entries.update({(DEFAULT, english): chinese for english, chinese in _MESSAGES.items()})
    return entries

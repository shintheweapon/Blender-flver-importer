# The FLVER import command and its File > Import menu entry

import bpy
from bpy_extras.io_utils import ImportHelper
from bpy.props import BoolProperty, StringProperty, CollectionProperty, EnumProperty
from bpy.app.translations import pgettext_rpt
from pathlib import Path

from . import messages
from .flver.errors import FlverError
from .i18n_zh_hans import CONTEXT


class FLVER_OT_importer(bpy.types.Operator, ImportHelper):
    bl_idname = "import_scene.flver"
    bl_label = "FromSoftware FLVER (.flver)"
    bl_options = {"REGISTER", "UNDO"}

    filter_glob: StringProperty(
        default="*.flver",
        options={"HIDDEN"}
    )

    files: CollectionProperty(
        type=bpy.types.OperatorFileListElement,
        options={"HIDDEN", "SKIP_SAVE"}
    )

    directory: StringProperty(
        subtype="DIR_PATH"
    )

    coordinate_system: EnumProperty(
        name="Coordinate System",
        translation_context=CONTEXT,
        items=[
            ('Z_UP', "Z-up (Blender)", "Convert to Blender's Z-up coordinate system"),
            ('Y_UP', "Y-up (Native)", "Keep FromSoftware's Y-up coordinate system"),
        ],
        default='Z_UP',
    )

    connect_bones: BoolProperty(
        name="Connect Child Bones",
        translation_context=CONTEXT,
        description="Connect single-child bones to their parent (sets use_connect). "
                    "Branching bones are unaffected.",
        default=True,
    )

    def execute(self, context):
        from .importer import import_flver

        z_up = (self.coordinate_system == 'Z_UP')
        connect_bones = self.connect_bones

        for file in self.files:
            file_path = Path(self.directory) / file.name
            try:
                import_flver(file_path, z_up=z_up, connect_bones=connect_bones)
            except FlverError as error:
                text = pgettext_rpt(error.template).format(**error.fields)
                self.report({'ERROR'}, pgettext_rpt(messages.IMPORT_FAILED).format(name=file.name, error=text))

        return {"FINISHED"}


def menu_import(self, context):
    self.layout.operator(FLVER_OT_importer.bl_idname)

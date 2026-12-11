# The FLVER import command and its File > Import menu entry

import bpy
from bpy_extras.io_utils import ImportHelper
from bpy.props import BoolProperty, StringProperty, CollectionProperty, EnumProperty
from bpy.app.translations import pgettext_rpt
import traceback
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
            ('Y_UP', "Y-up (Z mirrored)",
             "Y up, with Z negated so the model is the right way round, as in glTF (faces +Z)"),
        ],
        default='Z_UP',
    )

    bone_orientation: EnumProperty(
        name="Bone Orientation",
        translation_context=CONTEXT,
        description="How each bone is turned",
        items=[
            ('TIDY', "Tidy", "Each bone points at its children; a leaf follows its parent; rolls face up (+Z)"),
            ('GAME', "Game",
             "Each bone takes its node's own axes, as Armature2JSON exports them; Connect Child Bones is not used"),
        ],
        default='TIDY',
    )

    skip_disabled_bones: BoolProperty(
        name="Skip Disabled Bones",
        translation_context=CONTEXT,
        description="Make no bones for the nodes the file marks Disabled, unless a mesh or dummy uses them; "
                    "off, every node becomes a bone",
        default=True,
    )

    connect_bones: BoolProperty(
        name="Connect Child Bones",
        translation_context=CONTEXT,
        description="Connect single-child bones to their parent (sets use_connect). "
                    "Branching bones are unaffected. Tidy only",
        default=True,
    )

    custom_normals: BoolProperty(
        name="Custom Normals",
        translation_context=CONTEXT,
        description="Use the file's vertex normals. Off: Blender computes smooth normals from the faces",
        default=True,
    )

    import_dummies: BoolProperty(
        name="Import Dummies",
        translation_context=CONTEXT,
        description="Make an empty for each dummy point (FLVER markers for hits, effects and attachments)",
        default=True,
    )

    parent_to_attach: BoolProperty(
        name="Parent to Attach Bone",
        translation_context=CONTEXT,
        description="Each dummy follows its attach bone; off, its parent bone",
        default=True,
    )

    def execute(self, context):
        from .importer import import_flver

        z_up = (self.coordinate_system == 'Z_UP')
        connect_bones = self.connect_bones

        for file_path in self.file_paths():
            try:
                import_flver(file_path, z_up=z_up, connect_bones=connect_bones,
                             bone_orientation=self.bone_orientation,
                             custom_normals=self.custom_normals, import_dummies=self.import_dummies,
                             parent_to_attach=self.parent_to_attach,
                             skip_disabled_bones=self.skip_disabled_bones)
            except FlverError as error:
                self.report_failure(file_path, pgettext_rpt(error.template).format(**error.fields))
            except Exception as error:
                # Any other failure: report it, keep the trace in the console, go on with the next file
                traceback.print_exc()
                self.report_failure(file_path, f"{type(error).__name__}: {error}")

        return {"FINISHED"}

    def file_paths(self):
        """
        The files to import.

        Returns
        -------
        list of pathlib.Path
            The files chosen in the file browser; for a call from a script
            that sets only ``filepath``, that one file.
        """
        paths = [Path(self.directory) / f.name for f in self.files if f.name]
        if not paths and self.filepath:
            paths = [Path(self.filepath)]
        return paths

    def report_failure(self, file_path, text):
        """Report that one file could not be imported, with the reason."""
        self.report({'ERROR'}, pgettext_rpt(messages.IMPORT_FAILED).format(name=file_path.name, error=text))


def menu_import(self, context):
    self.layout.operator(FLVER_OT_importer.bl_idname)

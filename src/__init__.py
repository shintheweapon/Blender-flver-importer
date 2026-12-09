# FLVER Importer: imports FLVER model files from FromSoftware games

import bpy

from . import i18n_zh_hans, operator


def register():
    """Register the translations, the operator and its File > Import entry."""
    bpy.app.translations.register(__name__, {'zh_HANS': i18n_zh_hans.table()})
    bpy.utils.register_class(operator.FLVER_OT_importer)
    bpy.types.TOPBAR_MT_file_import.append(operator.menu_import)


def unregister():
    """Unregister everything added by :func:`register`."""
    bpy.types.TOPBAR_MT_file_import.remove(operator.menu_import)
    bpy.utils.unregister_class(operator.FLVER_OT_importer)
    bpy.app.translations.unregister(__name__)

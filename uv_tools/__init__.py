# SPDX-License-Identifier: GPL-3.0-or-later
"""UV Tools: Lightmap Auto UV, Sure UVW Map, UV Equalize and Batch FBX Export."""

import bpy

from . import batch_fbx_export, lightmap_auto_uv, sure_uvw_map, uv_equalize

_modules = (lightmap_auto_uv, sure_uvw_map, uv_equalize, batch_fbx_export)


class UVTOOLS_PT_uv(bpy.types.Panel):
    bl_label = "UV Tools"
    bl_idname = "UVTOOLS_PT_uv"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "UV"

    def draw(self, context):
        col = self.layout.column(align=True)
        col.operator("uv_tools.lightmap_auto_uv", icon='LIGHT_SUN')
        col.separator()
        col.operator("uv_tools.sure_uvw_map", text="Box Map", icon='MESH_CUBE').mode = 'BOX'
        col.operator("uv_tools.sure_uvw_map", text="Best Planar Map", icon='MESH_PLANE').mode = 'PLANAR'
        col.separator()
        col.operator("uv_tools.uv_equalize", icon='FULLSCREEN_EXIT')


class UVTOOLS_PT_export(bpy.types.Panel):
    bl_label = "Batch FBX Export"
    bl_idname = "UVTOOLS_PT_export"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Export"

    def draw(self, context):
        self.layout.operator("uv_tools.batch_fbx_export", text="Batch FBX Export…", icon='EXPORT')


def menu_uv(self, context):
    lay = self.layout
    lay.separator()
    lay.operator("uv_tools.lightmap_auto_uv", text="Lightmap Auto UV…")
    lay.operator("uv_tools.sure_uvw_map", text="Sure UVW Box Map…").mode = 'BOX'
    lay.operator("uv_tools.sure_uvw_map", text="Sure UVW Best Planar…").mode = 'PLANAR'
    lay.operator("uv_tools.uv_equalize", text="UV Equalize…")


def menu_object(self, context):
    self.layout.separator()
    self.layout.operator("uv_tools.uv_equalize", text="UV Equalize…")


def menu_export(self, context):
    self.layout.operator("uv_tools.batch_fbx_export", text="Batch FBX (one file per object)")


_classes = [c for m in _modules for c in m.classes] + [UVTOOLS_PT_uv, UVTOOLS_PT_export]
_menus = (
    (bpy.types.VIEW3D_MT_uv_map, menu_uv),
    (bpy.types.IMAGE_MT_uvs, menu_uv),
    (bpy.types.VIEW3D_MT_object, menu_object),
    (bpy.types.TOPBAR_MT_file_export, menu_export),
)


def register():
    for cls in _classes:
        bpy.utils.register_class(cls)
    for menu, fn in _menus:
        menu.append(fn)


def unregister():
    for menu, fn in reversed(_menus):
        menu.remove(fn)
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)

# SPDX-FileCopyrightText: 2018-2026 Tomasz Muszynski
# SPDX-FileCopyrightText: 2014-2015 Jakub Uhlik
# SPDX-FileCopyrightText: Alexander Milovsky
# SPDX-FileCopyrightText: Patrick Jezek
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
        col.operator("object.auto_lightmap", icon='LIGHT_SUN')
        col.separator()
        col.operator("object.sureuvw_operator", text="Box Map", icon='MESH_CUBE').action = 'box'
        col.operator("object.sureuvw_operator", text="Best Planar Map", icon='MESH_PLANE').action = 'bestplanar'
        col.separator()
        col.operator("uv.uv_equalize", icon='FULLSCREEN_EXIT')


class UVTOOLS_PT_export(bpy.types.Panel):
    bl_label = "Batch FBX Export"
    bl_idname = "UVTOOLS_PT_export"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Export"

    def draw(self, context):
        col = self.layout.column(align=True)
        col.operator("pea.batch_export", text="Batch Export WORLD origin", icon='WORLD').selforigin = False
        col.operator("pea.batch_export", text="Batch Export SELF origin", icon='OBJECT_DATA').selforigin = True


CREDITS = (
    ("Lightmap Auto UV", "Tomasz Muszyński"),
    ("Sure UVW Map", "Alexander Milovsky (original), Tomasz Muszyński (port and rework)"),
    ("UV Equalize", "Jakub Uhlik (original), Tomasz Muszyński (port and rework)"),
    ("Batch FBX Export", "Patrick Jezek (original), Tomasz Muszyński (rework)"),
)


class UVTOOLS_preferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    def draw(self, context):
        box = self.layout.box()
        box.label(text="Credits", icon='COMMUNITY')
        for tool, authors in CREDITS:
            split = box.split(factor=0.3)
            split.label(text=tool)
            split.label(text=authors)


def menu_uv(self, context):
    lay = self.layout
    lay.separator()
    lay.operator("object.auto_lightmap", text="Lightmap Auto UV…")
    lay.operator("object.sureuvw_operator", text="Sure UVW Box Map…").action = 'box'
    lay.operator("object.sureuvw_operator", text="Sure UVW Best Planar…").action = 'bestplanar'
    lay.operator("uv.uv_equalize", text="UV Equalize…")


def menu_object(self, context):
    self.layout.separator()
    self.layout.operator("uv.uv_equalize", text="UV Equalize…")


def menu_export(self, context):
    self.layout.operator("pea.batch_export", text="Batch FBX – WORLD origin").selforigin = False
    self.layout.operator("pea.batch_export", text="Batch FBX – SELF origin").selforigin = True


_classes = [c for m in _modules for c in m.classes] + [UVTOOLS_PT_uv, UVTOOLS_PT_export, UVTOOLS_preferences]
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

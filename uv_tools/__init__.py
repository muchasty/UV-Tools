# SPDX-FileCopyrightText: 2018-2026 Tomasz Muszynski
# SPDX-FileCopyrightText: 2014-2015 Jakub Uhlik
# SPDX-FileCopyrightText: Alexander Milovsky
# SPDX-License-Identifier: GPL-3.0-or-later
"""UV Tools: Lightmap Auto UV, Sure UVW Map and UV Equalize."""

import pathlib
import tomllib

import bpy

from . import lightmap_auto_uv, sure_uvw_map, uv_equalize

VERSION = tomllib.loads((pathlib.Path(__file__).parent / "blender_manifest.toml").read_text())["version"]

_modules = (lightmap_auto_uv, sure_uvw_map, uv_equalize)


class UVTOOLS_PT_uv(bpy.types.Panel):
    bl_label = f"UV Tools {VERSION}"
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


AUTHORS = ("Tomasz Muszyński", "Jakub Uhlik", "Alexander Milovsky")


class UVTOOLS_preferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    def draw(self, context):
        box = self.layout.box()
        box.label(text="Authors", icon='COMMUNITY')
        for name in AUTHORS:
            box.label(text=name)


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


_classes = [c for m in _modules for c in m.classes] + [UVTOOLS_PT_uv, UVTOOLS_preferences]
_menus = (
    (bpy.types.VIEW3D_MT_uv_map, menu_uv),
    (bpy.types.IMAGE_MT_uvs, menu_uv),
    (bpy.types.VIEW3D_MT_object, menu_object),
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

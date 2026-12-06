# SPDX-FileCopyrightText: Patrick Jezek
# SPDX-FileCopyrightText: 2018-2026 Tomasz Muszynski
# SPDX-License-Identifier: GPL-3.0-or-later
"""Batch FBX Export: one FBX file per selected object."""

import pathlib
import tomllib

import bpy

from . import exporter

VERSION = tomllib.loads((pathlib.Path(__file__).parent / "blender_manifest.toml").read_text())["version"]
AUTHORS = ("Tomasz Muszyński", "Patrick Jezek")


class BATCHFBX_PT_export(bpy.types.Panel):
    bl_label = f"Batch FBX Export {VERSION}"
    bl_idname = "BATCHFBX_PT_export"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Export"

    def draw(self, context):
        self.layout.label(text="Export Path:")
        self.layout.prop(context.scene, "pea_batch_export_path", text="")
        col = self.layout.column(align=True)
        col.operator("pea.batch_export", text="Batch Export WORLD origin", icon='WORLD').selforigin = False
        col.operator("pea.batch_export", text="Batch Export SELF origin", icon='OBJECT_DATA').selforigin = True


class BATCHFBX_preferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    def draw(self, context):
        box = self.layout.box()
        box.label(text="Authors", icon='COMMUNITY')
        for name in AUTHORS:
            box.label(text=name)


def menu_export(self, context):
    self.layout.operator("pea.batch_export", text="Batch FBX – WORLD origin").selforigin = False
    self.layout.operator("pea.batch_export", text="Batch FBX – SELF origin").selforigin = True


_classes = exporter.classes + (BATCHFBX_PT_export, BATCHFBX_preferences)


def register():
    exporter.register_props()
    for cls in _classes:
        bpy.utils.register_class(cls)
    bpy.types.TOPBAR_MT_file_export.append(menu_export)


def unregister():
    bpy.types.TOPBAR_MT_file_export.remove(menu_export)
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
    exporter.unregister_props()

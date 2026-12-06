# SPDX-FileCopyrightText: 2018-2026 Tomasz Muszynski
# SPDX-License-Identifier: GPL-3.0-or-later
"""Lightmap Auto UV: a separate, non-overlapping lightmap UV map for every selected mesh."""

from math import radians

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty

from .utils import isolate, preserved_selection, recall, remember, selected_meshes

MAX_UV_MAPS = 8
SETTINGS_KEY = "uv_tools_lightmap"
SETTINGS = ("uv_name", "resolution", "margin_px", "angle", "packer",
            "correct_aspect", "replace", "keep_active_uv", "keep_edit")


def packmaster_version():
    """Installed UVPackmaster major version (4 or 3), or 0."""
    ops = dir(bpy.ops)
    for ver in (4, 3):
        if f"uvpackmaster{ver}" in ops:
            return ver
    return 0


def pack_with_packmaster(context, ver, resolution, margin_px):
    """Pack the current UV selection with UVPackmaster (pixel margin).

    Returns the operator result: {'FINISHED'} when packing is done, or
    {'RUNNING_MODAL'} when UVPackmaster keeps working in the background.
    """
    props = getattr(context.scene, f"uvpm{ver}_props", None)
    if props is not None:
        for name, value in (("margin", 0.0), ("pixel_margin_enable", True),
                            ("pixel_margin_tex_size", resolution), ("pixel_margin", margin_px)):
            if hasattr(props, name):
                try:
                    setattr(props, name, value)
                except (TypeError, ValueError, AttributeError):
                    pass
    ops = getattr(bpy.ops, f"uvpackmaster{ver}")
    if ver >= 4:
        # pack_op_type '0' = Pack (selected islands only); mode as in the UVPM "Single Tile" panel
        try:
            return ops.pack(mode_id="pack.single_tile", pack_op_type='0')
        except (TypeError, RuntimeError):
            return ops.pack(mode_id="__active__", pack_op_type='0')
    return ops.pack(mode_id="pack.single_tile", pack_to_others=False)


class UVTOOLS_OT_lightmap_auto_uv(bpy.types.Operator):
    """Create a lightmap UV map (smart unwrap + packing with pixel margin) on every selected mesh"""

    bl_idname = "object.auto_lightmap"  # old name kept: quick favorites / keymaps
    bl_label = "Lightmap Auto UV"
    bl_options = {'REGISTER', 'UNDO'}

    uv_name: StringProperty(name="UV Map Name", default="SmartUV Lightmap")
    resolution: IntProperty(name="Lightmap Resolution [px]", default=256, min=4, max=65536)
    margin_px: IntProperty(name="Margin [px]", description="Space between UV islands in lightmap pixels",
                           default=4, min=0, max=64)
    angle: FloatProperty(name="Angle Limit", description="Smart UV Project angle limit in degrees",
                         default=66.0, min=1.0, max=89.0)
    packer: EnumProperty(
        name="Packing",
        items=(
            ('SMART', "Smart UV Project", "Use the packing of Smart UV Project only"),
            ('BLENDER', "Blender Packer", "Repack with Blender's island packer (bounding boxes, fast)"),
            ('LIGHTMAP', "Lightmap Pack", "Repack with Blender's Lightmap Pack (one box per face)"),
            ('UVPM', "UVPackmaster", "Repack with the UVPackmaster add-on (if installed)"),
        ),
        default='SMART',
    )
    correct_aspect: BoolProperty(name="Correct Aspect Ratio", default=True)
    replace: BoolProperty(name="Replace Existing Lightmap UV",
                          description="Reuse the UV map with this name if it exists; otherwise add a new one",
                          default=True)
    keep_active_uv: BoolProperty(name="Keep Current UV Map Active",
                                 description="After unwrapping, make the previously active UV map active again",
                                 default=True)
    keep_edit: BoolProperty(name="Stay in Edit Mode", default=False)

    @classmethod
    def poll(cls, context):
        return any(o.type == 'MESH' for o in context.selected_objects) or (
            context.active_object is not None and context.active_object.type == 'MESH')

    def invoke(self, context, event):
        recall(self, context, SETTINGS_KEY)
        return context.window_manager.invoke_props_dialog(self, confirm_text="Unwrap", width=360)

    def draw(self, context):
        lay = self.layout
        lay.use_property_split = True
        lay.prop(self, "uv_name")
        lay.prop(self, "resolution")
        lay.prop(self, "margin_px")
        lay.prop(self, "angle")
        lay.prop(self, "packer")
        if self.packer == 'UVPM':
            ver = packmaster_version()
            lay.label(text=f"UVPackmaster {ver} detected" if ver else "UVPackmaster is not installed: Blender Packer will be used",
                      icon='INFO' if ver else 'ERROR')
        lay.prop(self, "correct_aspect")
        lay.prop(self, "replace")
        lay.prop(self, "keep_active_uv")
        lay.prop(self, "keep_edit")
        n = len(selected_meshes(context))
        lay.label(text=f"Objects: {n}", icon='OBJECT_DATA')

    def execute(self, context):
        remember(self, context, SETTINGS_KEY, SETTINGS)
        meshes = selected_meshes(context)
        if not meshes and context.active_object and context.active_object.type == 'MESH':
            meshes = [context.active_object]
        margin = self.margin_px / self.resolution
        packer = self.packer
        pm_ver = packmaster_version() if packer == 'UVPM' else 0
        if packer == 'UVPM' and not pm_ver:
            self.report({'WARNING'}, "UVPackmaster is not installed, Blender Packer used instead")
            packer = 'BLENDER'

        done, skipped = [], []
        background = None
        with preserved_selection(context) as state:
            for obj in meshes:
                isolate(context, obj)
                me = obj.data
                prev_active = me.uv_layers.active_index
                layer = me.uv_layers.get(self.uv_name) if self.replace else None
                if layer is None:
                    if len(me.uv_layers) >= MAX_UV_MAPS:
                        skipped.append(obj.name)
                        continue
                    layer = me.uv_layers.new(name=self.uv_name, do_init=False)
                index = list(me.uv_layers).index(layer)
                me.uv_layers.active_index = index

                bpy.ops.object.mode_set(mode='EDIT')
                bpy.ops.mesh.reveal()
                bpy.ops.mesh.select_all(action='SELECT')
                bpy.ops.uv.smart_project(angle_limit=radians(self.angle), margin_method='FRACTION',
                                         island_margin=margin, correct_aspect=self.correct_aspect,
                                         scale_to_bounds=False)
                bpy.ops.uv.select_all(action='SELECT')
                if packer == 'BLENDER':
                    bpy.ops.uv.pack_islands(udim_source='CLOSEST_UDIM', rotate=True, rotate_method='ANY',
                                            scale=True, margin_method='FRACTION', margin=margin,
                                            shape_method='AABB')
                elif packer == 'LIGHTMAP':
                    bpy.ops.uv.lightmap_pack(PREF_CONTEXT='ALL_FACES', PREF_PACK_IN_ONE=True,
                                             PREF_NEW_UVLAYER=False, PREF_BOX_DIV=48,
                                             PREF_MARGIN_DIV=max(margin, 0.001))
                elif packer == 'UVPM':
                    try:
                        result = pack_with_packmaster(context, pm_ver, self.resolution, self.margin_px)
                    except Exception as err:  # noqa: BLE001 - third-party add-on
                        result = set()
                        self.report({'WARNING'}, f"UVPackmaster failed ({err}), Smart UV Project packing kept")
                    if 'RUNNING_MODAL' in result:
                        # UVPackmaster packs in the background: leave this object in Edit Mode
                        # with the lightmap UV active and stop here.
                        background = obj
                        state["keep"] = True
                        done.append(obj)
                        break
                bpy.ops.object.mode_set(mode='OBJECT')

                if self.keep_active_uv and 0 <= prev_active < len(me.uv_layers) and prev_active != index:
                    me.uv_layers.active_index = prev_active
                done.append(obj)

        if background is not None:
            rest = len(meshes) - len(done) - len(skipped)
            msg = "UVPackmaster is packing in the background"
            if rest:
                msg += f"; {rest} object(s) not processed, run them one at a time"
            self.report({'WARNING'} if rest else {'INFO'}, msg)
            return {'FINISHED'}

        if self.keep_edit and done:
            context.view_layer.objects.active = done[0]
            bpy.ops.object.mode_set(mode='EDIT')

        if skipped:
            self.report({'WARNING'}, f"Skipped (already {MAX_UV_MAPS} UV maps): {', '.join(skipped)}")
        self.report({'INFO'}, f"Lightmap UV: {len(done)} object(s)")
        return {'FINISHED'} if done else {'CANCELLED'}


classes = (UVTOOLS_OT_lightmap_auto_uv,)

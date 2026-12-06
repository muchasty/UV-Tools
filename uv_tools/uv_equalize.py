# SPDX-FileCopyrightText: 2014-2015 Jakub Uhlik (original UV Equalize)
# SPDX-FileCopyrightText: 2018-2026 Tomasz Muszynski
# SPDX-License-Identifier: GPL-3.0-or-later
"""UV Equalize: give selected objects the same UV scale - a real-world one (1 UV tile = N meters)
or the one of the active object.

Original add-on by Jakub Uhlik (GPL-2.0-or-later); Blender 2.80+ port and rework by Tomasz Muszynski.
"""

from math import sqrt

import bmesh
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty

from .utils import isolate, preserved_selection, recall, remember, selected_meshes, unit_scale

SETTINGS_KEY = "uv_tools_equalize"
SETTINGS = ("mode", "size", "use_pack", "rotate", "margin")


def areas(context, obj):
    """(surface area in m², UV area in tiles²) of the evaluated object (modifiers included)."""
    depsgraph = context.evaluated_depsgraph_get()
    ob_eval = obj.evaluated_get(depsgraph)
    me = ob_eval.to_mesh()
    try:
        uv_layer = me.uv_layers.active
        if uv_layer is None:
            return 0.0, 0.0
        uv = uv_layer.data
        uv_area = 0.0
        for poly in me.polygons:
            idx = poly.loop_indices
            s = 0.0
            for a, b in zip(idx, list(idx[1:]) + [idx[0]]):
                ua, ub = uv[a].uv, uv[b].uv
                s += ua.x * ub.y - ub.x * ua.y
            uv_area += abs(s) * 0.5
        bm = bmesh.new()
        try:
            bm.from_mesh(me)
            bm.transform(obj.matrix_world)
            mesh_area = sum(f.calc_area() for f in bm.faces)
        finally:
            bm.free()
    finally:
        ob_eval.to_mesh_clear()
    unit = unit_scale(context)
    return mesh_area * unit * unit, uv_area


def scale_uvs(obj, factor):
    """Scale the active UV map of obj around its bounding-box center."""
    uv = obj.data.uv_layers.active.data
    if not len(uv):
        return
    us = [d.uv.x for d in uv]
    vs = [d.uv.y for d in uv]
    cu, cv = (min(us) + max(us)) * 0.5, (min(vs) + max(vs)) * 0.5
    for d in uv:
        d.uv = (cu + (d.uv.x - cu) * factor, cv + (d.uv.y - cv) * factor)
    obj.data.update()


class UVTOOLS_OT_uv_equalize(bpy.types.Operator):
    """Give the selected objects the same UV scale: real-world (1 tile = N meters) or the active object's"""

    bl_idname = "uv.uv_equalize"  # old name kept: quick favorites / keymaps
    bl_label = "UV Equalize"
    bl_options = {'REGISTER', 'UNDO'}

    mode: EnumProperty(name="Scale To", items=(
        ('METRIC', "Real-World Size", "One UV tile = Tile Size in meters, on every selected object"),
        ('ACTIVE', "Active Object", "UV scale of the active object (as in the original add-on)"),
        ('AVERAGE', "Average", "Average UV scale of all selected objects"),
    ), default='METRIC')
    size: FloatProperty(name="Tile Size [m]", description="Real-world size of one UV tile (0-1)",
                        default=1.0, min=0.0001, soft_max=100.0, precision=4)
    use_pack: BoolProperty(name="Average Islands and Pack",
                           description="First equalize UV islands inside each object and pack them, then scale",
                           default=False)
    rotate: BoolProperty(name="Rotate Islands", default=True)
    margin: FloatProperty(name="Island Margin", min=0.0, max=1.0, default=0.001, precision=4)

    @classmethod
    def poll(cls, context):
        return any(o.type == 'MESH' for o in context.selected_objects)

    def invoke(self, context, event):
        recall(self, context, SETTINGS_KEY)
        return context.window_manager.invoke_props_dialog(self, confirm_text="Equalize", width=340)

    def draw(self, context):
        lay = self.layout
        lay.use_property_split = True
        lay.prop(self, "mode")
        if self.mode == 'METRIC':
            lay.prop(self, "size")
        lay.prop(self, "use_pack")
        col = lay.column()
        col.enabled = self.use_pack
        col.prop(self, "rotate")
        col.prop(self, "margin")
        n = len(selected_meshes(context))
        if self.mode == 'ACTIVE':
            ao = context.active_object
            lay.label(text=f"Reference: {ao.name if ao else '-'}  ·  objects: {max(n - 1, 0)}", icon='OBJECT_DATA')
        else:
            lay.label(text=f"Objects: {n}", icon='OBJECT_DATA')

    def execute(self, context):
        remember(self, context, SETTINGS_KEY, SETTINGS)
        meshes = selected_meshes(context)
        active = context.active_object if context.active_object in meshes else None
        if self.mode == 'ACTIVE' and active is None:
            self.report({'ERROR'}, "Active object must be a selected mesh")
            return {'CANCELLED'}
        targets = [o for o in meshes if not (self.mode == 'ACTIVE' and o is active)]
        no_uv = [o.name for o in meshes if not o.data.uv_layers]
        if no_uv:
            self.report({'ERROR'}, f"No UV map: {', '.join(no_uv)}")
            return {'CANCELLED'}
        if not targets:
            self.report({'ERROR'}, "Select at least one more mesh")
            return {'CANCELLED'}

        with preserved_selection(context):
            if self.use_pack:
                for o in targets:
                    isolate(context, o)
                    bpy.ops.object.mode_set(mode='EDIT')
                    bpy.ops.mesh.reveal()
                    bpy.ops.mesh.select_all(action='SELECT')
                    bpy.ops.uv.select_all(action='SELECT')
                    bpy.ops.uv.average_islands_scale()
                    bpy.ops.uv.pack_islands(rotate=self.rotate, margin=self.margin)
                    bpy.ops.object.mode_set(mode='OBJECT')
            elif context.object and context.object.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')

            if self.mode == 'METRIC':
                ratio = 1.0 / (self.size * self.size)
            elif self.mode == 'ACTIVE':
                m, u = areas(context, active)
                if m <= 0 or u <= 0:
                    self.report({'ERROR'}, f"{active.name}: zero surface or UV area")
                    return {'CANCELLED'}
                ratio = u / m
            else:
                ms = [areas(context, o) for o in meshes]
                ms = [(m, u) for m, u in ms if m > 0 and u > 0]
                if not ms:
                    self.report({'ERROR'}, "Zero surface or UV area")
                    return {'CANCELLED'}
                ratio = sum(u for _, u in ms) / sum(m for m, _ in ms)

            bad = []
            for o in targets:
                m, u = areas(context, o)
                if m <= 0 or u <= 0:
                    bad.append(o.name)
                    continue
                scale_uvs(o, sqrt(ratio * m / u))
        if bad:
            self.report({'WARNING'}, f"Skipped (zero surface or UV area): {', '.join(bad)}")
        self.report({'INFO'}, f"UV Equalize: {len(targets) - len(bad)} object(s)")
        return {'FINISHED'}


classes = (UVTOOLS_OT_uv_equalize,)

# SPDX-FileCopyrightText: Patrick Jezek
# SPDX-FileCopyrightText: 2018-2026 Tomasz Muszynski
# SPDX-License-Identifier: GPL-3.0-or-later
"""Batch FBX Export: one FBX file per selected object, without changing the scene."""

import os

import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from mathutils import Matrix



def recall(op, context, key):
    """Load the last used operator settings stored in the scene (if any)."""
    data = context.scene.get(key)
    if not data:
        return
    props = op.properties.bl_rna.properties  # the operator's own properties (not op.bl_rna)
    for name, value in data.items():
        if name in props:
            try:
                setattr(op, name, value)
            except (TypeError, ValueError):
                pass


def remember(op, context, key, names):
    """Store operator settings in the scene so they survive saving the .blend."""
    context.scene[key] = {n: getattr(op, n) for n in names}

SETTINGS_KEY = "uv_tools_fbx"
SETTINGS = ("apply_transform", "meshes_only", "axis_forward", "axis_up", "smoothing")

AXES = (('X', "X", ""), ('Y', "Y", ""), ('Z', "Z", ""), ('-X', "-X", ""), ('-Y', "-Y", ""), ('-Z', "-Z", ""))


def export_objects(context, objs, directory, origin, apply_transform, axis_forward, axis_up, smoothing):
    """Export each object to <directory>/<name>.fbx. The scene is left exactly as it was."""
    depsgraph = context.evaluated_depsgraph_get()
    coll = context.scene.collection
    view_layer = context.view_layer
    selected = set(context.selected_objects)
    all_objects = list(view_layer.objects)
    active = view_layer.objects.active
    written, used = [], set()
    try:
        for obj in objs:
            mw = obj.matrix_world.copy()
            loc, rot, scl = mw.decompose()
            if apply_transform:
                me = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph),
                                                     preserve_all_data_layers=True, depsgraph=depsgraph)
                me.transform(Matrix.LocRotScale(None, rot, scl))
                if mw.to_3x3().determinant() < 0:
                    me.flip_normals()
                tmp = bpy.data.objects.new("uv_tools_tmp", me)
                tmp.matrix_world = Matrix.Identity(4) if origin == 'SELF' else Matrix.Translation(loc)
            else:
                tmp = obj.copy()
                tmp.parent = None
                me = None
                m = mw.copy()
                if origin == 'SELF':
                    m.translation = (0.0, 0.0, 0.0)
                tmp.matrix_world = m
            name = obj.name
            coll.objects.link(tmp)
            try:
                obj.name = name + "__uv_tools_export"
                tmp.name = name
                for o in context.selected_objects:
                    o.select_set(False)
                tmp.select_set(True)
                view_layer.objects.active = tmp
                base = bpy.path.clean_name(name)
                fname, i = base, 1
                while fname.lower() in used:
                    fname, i = f"{base}_{i}", i + 1
                used.add(fname.lower())
                path = os.path.join(directory, fname + ".fbx")
                bpy.ops.export_scene.fbx(filepath=path, use_selection=True, axis_forward=axis_forward,
                                         axis_up=axis_up, mesh_smooth_type=smoothing)
                written.append(path)
            finally:
                coll.objects.unlink(tmp)
                bpy.data.objects.remove(tmp)
                if me is not None:
                    bpy.data.meshes.remove(me)
                obj.name = name
    finally:
        # restore from the snapshot: the view layer's object list can be stale right after
        # the temporary object is removed
        for o in all_objects:
            o.select_set(o in selected)
        view_layer.objects.active = active
    return written


class PEA_OT_batch_export(bpy.types.Operator):
    """Export every selected object to its own FBX file (the scene is not modified)"""

    bl_idname = "pea.batch_export"  # old name kept: quick favorites / keymaps
    bl_label = "Batch FBX Export"
    bl_options = {'REGISTER'}

    directory: StringProperty(name="Export Path", subtype='DIR_PATH', default="", options={'SKIP_SAVE'},
                              description="Folder for the FBX files (empty: the path set in the Sidebar)")
    selforigin: BoolProperty(name="Self Origin",
                             description="Export each object at its own origin (off: keep positions relative to the world origin)",
                             default=False, options={'SKIP_SAVE'})
    apply_transform: BoolProperty(name="Apply Rotation & Scale",
                                  description="Bake rotation and scale into the exported mesh (the scene is not changed)",
                                  default=True)
    meshes_only: BoolProperty(name="Meshes Only", default=True)
    axis_forward: EnumProperty(name="Forward", items=AXES, default='-Z')
    axis_up: EnumProperty(name="Up", items=AXES, default='Y')
    smoothing: EnumProperty(name="Smoothing", items=(
        ('OFF', "Normals Only", ""), ('FACE', "Face", ""), ('EDGE', "Edge", ""), ('SMOOTH_GROUP', "Smoothing Groups", ""),
    ), default='FACE')

    def _objects(self, context):
        obs = [o for o in context.selected_objects if o.type in {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT'}]
        return [o for o in obs if o.type == 'MESH'] if self.meshes_only else obs

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and bool(context.selected_objects)

    def invoke(self, context, event):
        recall(self, context, SETTINGS_KEY)
        self.directory = context.scene.pea_batch_export_path
        title = "Batch Export – SELF origin" if self.selforigin else "Batch Export – WORLD origin"
        return context.window_manager.invoke_props_dialog(self, title=title, confirm_text="Export", width=380)

    def draw(self, context):
        lay = self.layout
        lay.use_property_split = True
        lay.prop(self, "directory")
        lay.prop(self, "apply_transform")
        lay.prop(self, "meshes_only")
        row = lay.row(align=True)
        row.prop(self, "axis_forward")
        row.prop(self, "axis_up")
        lay.prop(self, "smoothing")
        obs = self._objects(context)
        box = lay.box()
        box.label(text=f"Files to write: {len(obs)}", icon='EXPORT')
        for o in obs[:8]:
            box.label(text=f"{bpy.path.clean_name(o.name)}.fbx")
        if len(obs) > 8:
            box.label(text=f"… and {len(obs) - 8} more")

    def execute(self, context):
        remember(self, context, SETTINGS_KEY, SETTINGS)
        if not self.directory:
            self.directory = context.scene.pea_batch_export_path
        context.scene.pea_batch_export_path = self.directory  # same path in the Sidebar and the dialog
        if self.directory.startswith("//") and not bpy.data.filepath:
            self.report({'ERROR'}, "Save the .blend file first or choose an absolute folder")
            return {'CANCELLED'}
        directory = bpy.path.abspath(self.directory)
        if not directory:
            self.report({'ERROR'}, "Choose an export folder")
            return {'CANCELLED'}
        os.makedirs(directory, exist_ok=True)
        obs = self._objects(context)
        if not obs:
            self.report({'ERROR'}, "Nothing to export")
            return {'CANCELLED'}
        written = export_objects(context, obs, directory, 'SELF' if self.selforigin else 'WORLD', self.apply_transform,
                                 self.axis_forward, self.axis_up, self.smoothing)
        self.report({'INFO'}, f"Exported {len(written)} file(s) to {directory}")
        return {'FINISHED'}


classes = (PEA_OT_batch_export,)


def register_props():
    # old property name kept, so paths saved in existing .blend files are still there
    bpy.types.Scene.pea_batch_export_path = StringProperty(
        name="Export Path", description="Folder for the batch-exported FBX files",
        subtype='DIR_PATH', default="//")


def unregister_props():
    del bpy.types.Scene.pea_batch_export_path

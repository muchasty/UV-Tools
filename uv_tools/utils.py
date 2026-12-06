# SPDX-FileCopyrightText: 2026 Tomasz Muszynski
# SPDX-License-Identifier: GPL-3.0-or-later
"""Helpers shared by the UV Tools operators."""

from contextlib import contextmanager

import bpy


def selected_meshes(context):
    """Selected mesh objects, active object first (if it is a selected mesh)."""
    obs = [o for o in context.selected_objects if o.type == 'MESH']
    act = context.active_object
    if act in obs:
        obs.remove(act)
        obs.insert(0, act)
    return obs


def unit_scale(context):
    """Blender units -> meters (scene unit scale)."""
    return context.scene.unit_settings.scale_length or 1.0


@contextmanager
def preserved_selection(context):
    """Restore mode, selection and active object after the block."""
    view_layer = context.view_layer
    active = view_layer.objects.active
    mode = active.mode if active else 'OBJECT'
    selected = [o for o in context.selected_objects]
    state = {"keep": False}  # set state["keep"] = True to leave mode/selection as they are
    try:
        yield state
    finally:
        if state["keep"]:
            return
        if context.object and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for o in view_layer.objects:
            o.select_set(o in selected)
        view_layer.objects.active = active
        if active and mode != 'OBJECT' and active.type == 'MESH':
            try:
                bpy.ops.object.mode_set(mode=mode)
            except RuntimeError:
                pass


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


def isolate(context, obj):
    """Make obj the only selected object and the active one (object mode)."""
    if context.object and context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj

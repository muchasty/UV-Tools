# SPDX-FileCopyrightText: Alexander Milovsky (original Sure UVW Map)
# SPDX-FileCopyrightText: 2018-2026 Tomasz Muszynski
# SPDX-License-Identifier: GPL-3.0-or-later
"""Sure UVW Map: box and best-planar projection with a real-world scale (1 UV tile = N meters).

Original mapping math by Alexander Milovsky; Blender 2.80+ port and rework by Tomasz Muszynski.
"""

from math import cos, radians, sin

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty
from mathutils import Vector

from .utils import recall, remember, selected_meshes, unit_scale

SETTINGS_KEY = "uv_tools_sure_uvw"
SETTINGS = ("size", "use_world", "aspect", "use_image_aspect", "rot", "offset", "zrot", "xoffset", "yoffset")


def image_aspect(obj):
    """Width/height of the image in the active material's active Image Texture node (1.0 if none)."""
    mat = obj.active_material
    if not (mat and mat.use_nodes and mat.node_tree):
        return 1.0
    nodes = mat.node_tree.nodes
    node = nodes.active if nodes.active and nodes.active.type == 'TEX_IMAGE' else None
    node = node or next((n for n in nodes if n.type == 'TEX_IMAGE' and n.image), None)
    if node and node.image and node.image.size[1]:
        return node.image.size[0] / node.image.size[1]
    return 1.0


def _geometry(obj, use_world, scale):
    """Callables mapping local vertex coords / normals to the projection space (meters)."""
    if not use_world:
        return (lambda co: co * scale), (lambda n: n)
    mw = obj.matrix_world
    nm = mw.to_3x3().inverted_safe().transposed()
    return (lambda co: (mw @ co) * scale), (lambda n: (nm @ n).normalized())


def box_map(obj, op, only_selected, unit):
    me = obj.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uvs = me.uv_layers.active.data
    aspect = op.aspect * (image_aspect(obj) if op.use_image_aspect else 1.0)
    sc = 1.0 / op.size if op.size else 1.0
    to_space, to_normal = _geometry(obj, op.use_world, unit)

    ofx, ofy, ofz = op.offset
    rx, ry, rz = (radians(a) for a in op.rot)
    crx, srx, cry, sry, crz, srz = cos(rx), sin(rx), cos(ry), sin(ry), cos(rz), sin(rz)
    verts = me.vertices
    for poly in me.polygons:
        if only_selected and not poly.select:
            continue
        n = to_normal(poly.normal)
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            co = to_space(verts[me.loops[li].vertex_index].co)
            x, y, z = co.x * sc, co.y * sc, co.z * sc
            if ax > ay and ax > az:
                if n.x >= 0:
                    u = y * crx + z * srx - ofy * crx - ofz * srx
                    v = -y * aspect * srx + z * aspect * crx + ofy * srx - ofz * crx
                else:
                    u = -y * crx + z * srx + ofy * crx - ofz * srx
                    v = y * aspect * srx + z * aspect * crx - ofy * srx - ofz * crx
            elif ay > ax and ay > az:
                if n.y >= 0:
                    u = -x * cry + z * sry + ofx * cry - ofz * sry
                    v = x * aspect * sry + z * aspect * cry - ofx * sry - ofz * cry
                else:
                    u = x * cry + z * sry - ofx * cry - ofz * sry
                    v = -x * aspect * sry + z * aspect * cry + ofx * sry - ofz * cry
            else:
                if n.z >= 0:
                    u = x * crz + y * srz - ofx * crz - ofy * srz
                    v = -x * aspect * srz + y * aspect * crz + ofx * srz - ofy * crz
                else:
                    u = -y * srz - x * crz + ofx * crz - ofy * srz
                    v = y * aspect * crz - x * aspect * srz - ofx * srz - ofy * crz
            uvs[li].uv = (u, v)


def best_planar_map(obj, op, only_selected, unit):
    me = obj.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uvs = me.uv_layers.active.data
    aspect = op.aspect * (image_aspect(obj) if op.use_image_aspect else 1.0)
    sc = 1.0 / op.size if op.size else 1.0
    to_space, to_normal = _geometry(obj, op.use_world, unit)

    polys = [p for p in me.polygons if p.select] if only_selected else list(me.polygons)
    if not polys:
        return False
    normal = Vector((0.0, 0.0, 0.0))
    for p in polys:
        normal += to_normal(p.normal) * p.area
    if normal.length < 1e-9:
        normal = Vector((0.0, 0.0, 1.0))
    q = normal.rotation_difference(Vector((0.0, 0.0, 1.0)))

    crz, srz = cos(radians(op.zrot)), sin(radians(op.zrot))
    verts = me.vertices
    for poly in polys:
        for li in poly.loop_indices:
            co = q @ to_space(verts[me.loops[li].vertex_index].co)
            x, y = co.x * sc, co.y * sc
            uvs[li].uv = (x * crz - y * srz + op.xoffset,
                          aspect * (-x * srz - y * crz) + op.yoffset)
    return True


class UVTOOLS_OT_sure_uvw_map(bpy.types.Operator):
    """Box or best-planar UV projection with a real-world scale (one UV tile = Tile Size in meters)"""

    bl_idname = "object.sureuvw_operator"  # old name kept: quick favorites / keymaps
    bl_label = "Sure UVW Map"
    bl_options = {'REGISTER', 'UNDO'}

    action: EnumProperty(name="Projection", items=(
        ('box', "Box", "Project each face along its dominant world axis"),
        ('bestplanar', "Best Planar", "Project along the average normal of the (selected) faces"),
    ), default='box')
    size: FloatProperty(name="Tile Size [m]", description="Real-world size of one UV tile (0-1)",
                        default=1.0, min=0.0001, soft_max=100.0, precision=4)
    use_world: BoolProperty(name="World Space",
                            description="Use object scale and rotation, so 1 m stays 1 m on scaled objects",
                            default=True)
    aspect: FloatProperty(name="Aspect V/U", default=1.0, min=0.0001, precision=4)
    use_image_aspect: BoolProperty(name="Use Texture Aspect",
                                   description="Multiply by the aspect of the material's image texture (breaks 1 tile = 1 m for non-square textures)",
                                   default=False)
    rot: FloatVectorProperty(name="Rotation XYZ [°]", size=3, default=(0.0, 0.0, 0.0))
    offset: FloatVectorProperty(name="Offset XYZ [m]", size=3, default=(0.0, 0.0, 0.0), precision=4)
    zrot: FloatProperty(name="Rotation [°]", default=0.0)
    xoffset: FloatProperty(name="Offset U", default=0.0, precision=4)
    yoffset: FloatProperty(name="Offset V", default=0.0, precision=4)

    @classmethod
    def poll(cls, context):
        return any(o.type == 'MESH' for o in context.selected_objects) or (
            context.active_object is not None and context.active_object.type == 'MESH')

    def invoke(self, context, event):
        action = self.action
        recall(self, context, SETTINGS_KEY)
        self.action = action
        label = "Box Map" if self.action == 'box' else "Planar Map"
        return context.window_manager.invoke_props_dialog(self, confirm_text=label, width=340)

    def draw(self, context):
        lay = self.layout
        lay.use_property_split = True
        lay.prop(self, "action")
        lay.prop(self, "size")
        lay.prop(self, "use_world")
        if self.action == 'box':
            lay.prop(self, "rot")
            lay.prop(self, "offset")
        else:
            lay.prop(self, "zrot")
            col = lay.column(align=True)
            col.prop(self, "xoffset")
            col.prop(self, "yoffset")
        lay.prop(self, "aspect")
        lay.prop(self, "use_image_aspect")

    def execute(self, context):
        remember(self, context, SETTINGS_KEY, SETTINGS)
        meshes = selected_meshes(context) or [context.active_object]
        edit = context.mode == 'EDIT_MESH'
        if edit:
            bpy.ops.object.mode_set(mode='OBJECT')
        unit = unit_scale(context)
        count = 0
        for obj in meshes:
            if self.action == 'box':
                box_map(obj, self, edit, unit)
                count += 1
            elif best_planar_map(obj, self, edit, unit):
                count += 1
            obj.data.update()
        if edit:
            bpy.ops.object.mode_set(mode='EDIT')
        self.report({'INFO'}, f"Sure UVW Map: {count} object(s)")
        return {'FINISHED'}


classes = (UVTOOLS_OT_sure_uvw_map,)

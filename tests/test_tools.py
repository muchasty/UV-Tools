"""Headless tests for UV Tools and Batch FBX Export. Run with the `bpy` Python module (pip install bpy==<blender version>):

    python -m pytest tests
"""

import math
import os
import sys
import tempfile

import bpy
import pytest
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import batch_fbx_export  # noqa: E402
import uv_tools  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def addon():
    uv_tools.register()
    batch_fbx_export.register()
    yield
    batch_fbx_export.unregister()
    uv_tools.unregister()


@pytest.fixture(autouse=True)
def empty_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    yield


def cube(name, size=2.0, location=(0, 0, 0), scale=(1, 1, 1), rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=size, location=location, rotation=rotation)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = scale
    bpy.context.view_layer.update()
    return ob


def plane(name, size=2.0, scale=(1, 1, 1), **kw):
    bpy.ops.mesh.primitive_plane_add(size=size, **kw)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = scale
    bpy.context.view_layer.update()
    return ob


def select(*obs, active=None):
    for o in bpy.context.view_layer.objects:
        o.select_set(o in obs)
    bpy.context.view_layer.objects.active = active or obs[0]


def uv_list(ob, layer=None):
    lay = ob.data.uv_layers[layer] if layer else ob.data.uv_layers.active
    return [tuple(round(c, 6) for c in d.uv) for d in lay.data]


def span(ob, axis):
    """UV extent of every face along axis (all faces must agree)."""
    uv = ob.data.uv_layers.active.data
    spans = set()
    for p in ob.data.polygons:
        vals = [uv[i].uv[axis] for i in p.loop_indices]
        spans.add(round(max(vals) - min(vals), 4))
    assert len(spans) == 1, spans
    return spans.pop()


# ------------------------------------------------------------------ Lightmap Auto UV
@pytest.mark.parametrize("packer", ["SMART", "BLENDER", "LIGHTMAP"])
def test_lightmap_all_selected_objects_keep_texture_uvs(packer):
    a = cube("A", scale=(2, 1, 1))
    b = cube("B", location=(5, 0, 0))
    before = {o.name: uv_list(o) for o in (a, b)}
    select(a, b)
    assert bpy.ops.object.auto_lightmap(packer=packer, resolution=256, margin_px=4) == {'FINISHED'}
    for o in (a, b):
        assert "SmartUV Lightmap" in o.data.uv_layers, o.name
        assert uv_list(o, "UVMap") == before[o.name], f"{o.name}: texture UVs changed"
        assert o.data.uv_layers.active_index == 0
        lm = o.data.uv_layers["SmartUV Lightmap"].data
        assert all(-1e-4 <= d.uv.x <= 1 + 1e-4 and -1e-4 <= d.uv.y <= 1 + 1e-4 for d in lm)
        assert len({tuple(d.uv) for d in lm}) > 4
    assert bpy.context.mode == 'OBJECT'
    assert set(bpy.context.selected_objects) == {a, b}


def test_lightmap_replace_and_add():
    a = cube("A")
    select(a)
    bpy.ops.object.auto_lightmap(replace=True)
    bpy.ops.object.auto_lightmap(replace=True)
    assert [l.name for l in a.data.uv_layers] == ["UVMap", "SmartUV Lightmap"]
    bpy.ops.object.auto_lightmap(replace=False)
    names = [l.name for l in a.data.uv_layers]
    assert names == ["UVMap", "SmartUV Lightmap", "SmartUV Lightmap.001"]
    new = a.data.uv_layers["SmartUV Lightmap.001"].data
    assert len({tuple(d.uv) for d in new}) > 4, "new layer must be unwrapped, not the old one"


def test_lightmap_uv_limit():
    a = cube("A")
    for i in range(7):
        a.data.uv_layers.new(name=f"X{i}")
    select(a)
    assert bpy.ops.object.auto_lightmap(replace=True) == {'CANCELLED'}
    assert len(a.data.uv_layers) == 8


# ------------------------------------------------------------------ Sure UVW Map
def test_box_map_world_meters():
    a = cube("A", size=2.0, scale=(3, 3, 3))  # 6 m cube
    select(a)
    assert bpy.ops.object.sureuvw_operator(action='box', size=1.0) == {'FINISHED'}
    assert span(a, 0) == pytest.approx(6.0, abs=1e-4)
    bpy.ops.object.sureuvw_operator(action='box', size=2.0)
    assert span(a, 0) == pytest.approx(3.0, abs=1e-4)
    bpy.ops.object.sureuvw_operator(action='box', size=1.0, use_world=False)
    assert span(a, 0) == pytest.approx(2.0, abs=1e-4)


def test_box_map_multiple_objects():
    a = cube("A", size=1.0)
    b = cube("B", size=4.0, location=(5, 0, 0))
    select(a, b)
    bpy.ops.object.sureuvw_operator(action='box', size=1.0)
    assert span(a, 0) == pytest.approx(1.0, abs=1e-4)
    assert span(b, 0) == pytest.approx(4.0, abs=1e-4)


def test_best_planar_rotated_plane():
    p = plane("P", size=2.0, rotation=(math.radians(40), math.radians(25), 0), scale=(2, 2, 2))
    select(p)
    bpy.ops.object.sureuvw_operator(action='bestplanar', size=1.0)
    us = [d.uv for d in p.data.uv_layers.active.data]
    area = 0.0
    for i in range(len(us)):
        a, b = us[i], us[(i + 1) % len(us)]
        area += a.x * b.y - b.x * a.y
    assert abs(area) / 2 == pytest.approx(16.0, rel=1e-4)  # 4 m x 4 m plane


def test_box_map_edit_mode_selected_faces_only():
    a = cube("A", size=2.0)
    select(a)
    before = uv_list(a)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.object.mode_set(mode='OBJECT')
    a.data.polygons[0].select = True
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.object.sureuvw_operator(action='box', size=1.0)
    assert bpy.context.mode == 'EDIT_MESH'
    bpy.ops.object.mode_set(mode='OBJECT')
    after = uv_list(a)
    changed = {i for i, (x, y) in enumerate(zip(before, after)) if x != y}
    assert changed and changed <= set(a.data.polygons[0].loop_indices)


# ------------------------------------------------------------------ UV Equalize
def uv_area(ob):
    tot = 0.0
    uv = ob.data.uv_layers.active.data
    for p in ob.data.polygons:
        idx = list(p.loop_indices)
        s = 0.0
        for i, j in zip(idx, idx[1:] + idx[:1]):
            s += uv[i].uv.x * uv[j].uv.y - uv[j].uv.x * uv[i].uv.y
        tot += abs(s) / 2
    return tot


def test_equalize_metric():
    p = plane("P", size=4.0)              # 16 m²
    q = plane("Q", size=1.0, scale=(3, 3, 3), location=(10, 0, 0))  # 9 m²
    select(p, q)
    assert bpy.ops.uv.uv_equalize(mode='METRIC', size=1.0) == {'FINISHED'}
    assert uv_area(p) == pytest.approx(16.0, rel=1e-4)
    assert uv_area(q) == pytest.approx(9.0, rel=1e-4)
    bpy.ops.uv.uv_equalize(mode='METRIC', size=2.0)
    assert uv_area(p) == pytest.approx(4.0, rel=1e-4)


def test_equalize_active_like_reference_box():
    ref = cube("Ref", size=1.0)           # the user's old 1x1x1 m box workflow
    bpy.ops.object.sureuvw_operator(action='box', size=1.0)
    p = plane("P", size=4.0)
    select(p, ref, active=ref)
    assert bpy.ops.uv.uv_equalize(mode='ACTIVE') == {'FINISHED'}
    assert uv_area(p) == pytest.approx(16.0, rel=1e-3)


def test_equalize_with_pack():
    a = cube("A", size=2.0)
    select(a)
    assert bpy.ops.uv.uv_equalize(mode='METRIC', size=1.0, use_pack=True) == {'FINISHED'}
    assert uv_area(a) == pytest.approx(24.0, rel=1e-3)


# ------------------------------------------------------------------ Batch FBX Export
def test_fbx_export_leaves_scene_untouched():
    a = cube("Wall.A", location=(3, 1, 0), rotation=(0, 0, math.radians(30)), scale=(2, 1, 1))
    b = cube("Pillar", location=(-2, 0, 0))
    b.parent = a
    c = cube("Other", location=(0, 5, 0))
    select(a, b, active=b)
    state = {o.name: (o.matrix_world.copy(), o.data.name, len(o.data.vertices)) for o in bpy.data.objects}
    n_meshes, n_objects = len(bpy.data.meshes), len(bpy.data.objects)
    with tempfile.TemporaryDirectory() as d:
        assert bpy.ops.pea.batch_export(directory=d, selforigin=True) == {'FINISHED'}
        files = sorted(os.listdir(d))
        assert files == ["Pillar.fbx", "Wall_A.fbx"]
        for o in bpy.data.objects:
            m, dn, nv = state[o.name]
            assert o.matrix_world == m and o.data.name == dn and len(o.data.vertices) == nv
        assert len(bpy.data.meshes) == n_meshes and len(bpy.data.objects) == n_objects
        assert set(bpy.context.selected_objects) == {a, b} and bpy.context.active_object == b

        # re-import: object at origin, rotation/scale baked into the mesh
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=os.path.join(d, "Wall_A.fbx"), axis_forward='-Z', axis_up='Y')
        imp = bpy.context.selected_objects[0]
        assert imp.name == "Wall.A"
        assert imp.matrix_world.to_translation().length == pytest.approx(0.0, abs=1e-4)
        xs = [v.co.x for v in imp.data.vertices]
        ys = [v.co.y for v in imp.data.vertices]
        assert max(xs) - min(xs) == pytest.approx(4 * math.cos(math.radians(30)) + 2 * math.sin(math.radians(30)), rel=1e-3)
        assert max(ys) - min(ys) == pytest.approx(4 * math.sin(math.radians(30)) + 2 * math.cos(math.radians(30)), rel=1e-3)


def test_fbx_export_world_origin_keeps_position():
    a = cube("Box", location=(3, 1, 0))
    select(a, active=a)
    with tempfile.TemporaryDirectory() as d:
        assert bpy.ops.pea.batch_export(directory=d, selforigin=False) == {'FINISHED'}
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=os.path.join(d, "Box.fbx"), axis_forward='-Z', axis_up='Y')
        imp = bpy.context.selected_objects[0]
        center = sum((imp.matrix_world @ v.co for v in imp.data.vertices), Vector()) / len(imp.data.vertices)
        assert (center - Vector((3, 1, 0))).length == pytest.approx(0.0, abs=1e-3)


def test_legacy_operator_names():
    """Old command names used by quick favorites / keymaps keep working."""
    for idname in ("pea.batch_export", "object.auto_lightmap", "object.sureuvw_operator", "uv.uv_equalize"):
        mod, name = idname.split(".")
        assert hasattr(getattr(bpy.ops, mod), name)
        getattr(getattr(bpy.ops, mod), name).get_rna_type()


def test_fbx_export_uses_sidebar_path():
    a = cube("Box")
    select(a, active=a)
    with tempfile.TemporaryDirectory() as d:
        bpy.context.scene.pea_batch_export_path = d
        assert bpy.ops.pea.batch_export(selforigin=True) == {'FINISHED'}
        assert os.listdir(d) == ["Box.fbx"]


def test_panel_labels_show_version():
    assert bpy.types.UVTOOLS_PT_uv.bl_label == f"UV Tools {uv_tools.VERSION}"
    assert bpy.types.BATCHFBX_PT_export.bl_label == f"Batch FBX Export {batch_fbx_export.VERSION}"


class RECALLTEST_OT_probe(bpy.types.Operator):
    """Calls recall() like the dialogs do in invoke (execute runs headless)."""
    bl_idname = "recalltest.probe"
    bl_label = "Recall probe"
    packer: bpy.props.EnumProperty(items=(('SMART', "", ""), ('UVPM', "", "")), default='SMART')
    size: bpy.props.FloatProperty(default=1.0)

    def execute(self, context):
        from uv_tools.utils import recall
        recall(self, context, "recalltest")
        context.scene["recalltest_out"] = {"packer": self.packer, "size": self.size}
        return {'FINISHED'}


def test_recall_loads_stored_settings():
    bpy.utils.register_class(RECALLTEST_OT_probe)
    try:
        bpy.context.scene["recalltest"] = {"packer": "UVPM", "size": 2.5, "unknown": 1}
        bpy.ops.recalltest.probe()
        out = bpy.context.scene["recalltest_out"]
        assert out["packer"] == "UVPM" and out["size"] == pytest.approx(2.5)
    finally:
        bpy.utils.unregister_class(RECALLTEST_OT_probe)

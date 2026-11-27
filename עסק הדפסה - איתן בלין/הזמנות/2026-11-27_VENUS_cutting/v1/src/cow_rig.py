"""Rig the CC-BY 'Animated Cow 3D Model' (3DModelsFree) for posing as a cutting calf. Horns removed (polled calf, as in refs R1-R8)."""
import bpy, numpy as np
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/tmp/claude-0/work/cow_raw.blend')
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
B = {  # name: (head, tail, parent)   joints read from cow_grid.png (side + front scatter)
 'root':    ((0, 0.15, 1.15), (0, 0.15, 1.35), None),
 'spine_f': ((0, 0.15, 1.20), (0, -0.55, 1.22), 'root'),
 'spine_r': ((0, 0.15, 1.20), (0, 0.85, 1.20), 'root'),
 'neck':    ((0, -0.62, 1.18), (0, -1.05, 1.28), 'spine_f'),
 'head':    ((0, -1.05, 1.28), (0, -1.52, 1.05), 'neck'),
 'tail1':   ((0, 1.17, 1.38), (0, 1.21, 1.00), 'spine_r'),
 'tail2':   ((0, 1.21, 1.00), (0, 1.21, 0.60), 'tail1'),
}
for s, x in (('L', 0.17), ('R', -0.17)):
    B.update({
     f'f_sc.{s}':   ((x*0.8, -0.55, 1.30), (x, -0.45, 0.95), 'spine_f'),
     f'f_up.{s}':   ((x, -0.45, 0.95), (x, -0.40, 0.66), f'f_sc.{s}'),
     f'f_lo.{s}':   ((x, -0.40, 0.66), (x, -0.42, 0.33), f'f_up.{s}'),
     f'f_can.{s}':  ((x, -0.42, 0.33), (x, -0.43, 0.13), f'f_lo.{s}'),
     f'f_hoof.{s}': ((x, -0.43, 0.13), (x, -0.50, 0.00), f'f_can.{s}'),
     f'h_th.{s}':   ((x, 0.80, 1.15), (x, 0.72, 0.80), 'spine_r'),
     f'h_ti.{s}':   ((x, 0.72, 0.80), (x, 0.98, 0.45), f'h_th.{s}'),
     f'h_can.{s}':  ((x, 0.98, 0.45), (x, 0.93, 0.12), f'h_ti.{s}'),
     f'h_hoof.{s}': ((x, 0.93, 0.12), (x, 0.87, 0.00), f'h_can.{s}'),
    })
ad = bpy.data.armatures.new('CRIG'); rig = bpy.data.objects.new('CRIG', ad)
bpy.context.scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
eb = {}
for n, (h, t, p) in B.items():
    b = ad.edit_bones.new(n); b.head, b.tail = Vector(h), Vector(t); eb[n] = b
for n, (h, t, p) in B.items():
    if p: eb[n].parent = eb[p]
eb['root'].use_deform = False
bpy.ops.object.mode_set(mode='OBJECT')
# automatic (bone heat) weights
bpy.ops.object.select_all(action='DESELECT')
for o in meshes: o.select_set(True)
rig.select_set(True); bpy.context.view_layer.objects.active = rig
r = bpy.ops.object.parent_set(type='ARMATURE_AUTO')
print('parent_set', r)
for o in meshes:
    nz = sum(1 for v in o.data.vertices if not any(g.weight > 0.001 for g in v.groups))
    print(o.name, 'groups', len(o.vertex_groups), 'unweighted', nz)
bpy.ops.wm.save_as_mainfile(filepath='/tmp/claude-0/work/cow_rig.blend')

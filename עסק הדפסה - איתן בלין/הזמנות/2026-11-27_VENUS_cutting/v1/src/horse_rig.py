"""Build a clean FK rig for the CC-BY 'Horse (RIGGED ANIMATED)' by CGJAY1111 and save horse_rig.blend.
Original Rigify skin weights are merged per anatomical name (DEF-x + control x -> x)."""
import bpy, sys, re, collections
from mathutils import Vector

SRC = sys.argv[sys.argv.index('--')+1]
OUT = sys.argv[sys.argv.index('--')+2]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)

def canon(n):
    n = re.sub(r'_\d+$', '', n)
    return re.sub(r'^(DEF-|ORG-|MCH-|tweak_|VIS_)', '', n)

arm0 = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
# rest head/tail per canonical name (prefer DEF bone)
pos = {}
for b in arm0.data.bones:
    c = canon(b.name)
    pri = 0 if b.name.startswith('DEF-') else (1 if b.name.startswith('ORG-') else 2)
    if c not in pos or pri < pos[c][2]:
        pos[c] = (arm0.matrix_world @ b.head_local, arm0.matrix_world @ b.tail_local, pri)

REV = {'spine.002', 'spine.001'}   # reversed (pivot toward torso centre)
P = {'spine.003': None, 'spine.002': 'spine.003', 'spine.001': 'spine.002',
     'spine.004': 'spine.003', 'spine.005': 'spine.004', 'spine.006': 'spine.005', 'chest': 'spine.004',
     'neck.001': 'spine.006', 'neck.002': 'neck.001', 'neck.003': 'neck.002', 'neck.004': 'neck.003',
     'head': 'neck.004', 'skull': 'head', 'skull.L': 'head', 'skull.R': 'head', 'jaw': 'head', 'jaw.001': 'jaw',
     'eye.L': 'head', 'eye.R': 'head', 'nose.L': 'head', 'nose.R': 'head',
     'mane_base.01': 'neck.004', 'mane_base.02': 'neck.003', 'mane_base.03': 'neck.002', 'mane_base.04': 'neck.001',
     'mane_base.05': 'spine.006', 'mane_base.06': 'head',
     'tail.001': 'spine.001', 'tail.002': 'tail.001', 'tail.003': 'tail.002', 'tail.004': 'tail.003', 'tail.005': 'tail.004'}
for s in 'LR':
    P.update({f'ear.{s}': 'head', f'ear.{s}.001': f'ear.{s}', f'breast.{s}': 'spine.005',
              f'shoulder.{s}': 'spine.005', f'upper_arm.{s}': f'shoulder.{s}', f'upper_arm.{s}.001': f'upper_arm.{s}',
              f'forearm.{s}': f'upper_arm.{s}.001', f'forearm.{s}.001': f'forearm.{s}', f'forefoot.{s}': f'forearm.{s}.001',
              f'forefoot.{s}.001': f'forefoot.{s}', f'f_toe.{s}': f'forefoot.{s}.001', f'f_hoof.{s}': f'f_toe.{s}',
              f'pelvis.{s}': 'spine.001', f'thigh.{s}': 'spine.001', f'thigh.{s}.001': f'thigh.{s}',
              f'lower_leg.{s}': f'thigh.{s}.001', f'lower_leg.{s}.001': f'lower_leg.{s}', f'hind_foot.{s}': f'lower_leg.{s}.001',
              f'hind_foot.{s}.001': f'hind_foot.{s}', f'r_toe.{s}': f'hind_foot.{s}.001', f'r_hoof.{s}': f'r_toe.{s}'})
for n in range(1, 6):
    P[f'mane_top.0{n}'] = f'mane_base.0{n}'

# ---- meshes: freeze rest geometry, merge weights
meshes = [o for o in bpy.data.objects if o.type == 'MESH' and o.name != 'Icosphere']
for o in list(bpy.data.objects):
    if o.name == 'Icosphere':
        bpy.data.objects.remove(o)
for o in meshes:
    mw = o.matrix_world.copy()
    for m in list(o.modifiers):
        o.modifiers.remove(m)
    o.parent = None
    o.matrix_world = mw
    o.data.transform(mw)
    o.matrix_world.identity()
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data); n0 = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bm.to_mesh(o.data); bm.free()
    if o.name in ('Object_109', 'Object_110'): print('weld', o.name, n0, '->', len(o.data.vertices))
    old = {g.index: canon(g.name) for g in o.vertex_groups}
    acc = [collections.defaultdict(float) for _ in o.data.vertices]
    for v in o.data.vertices:
        for g in v.groups:
            if g.weight > 0 and old[g.group] in P:
                acc[v.index][old[g.group]] += g.weight
    o.vertex_groups.clear()
    groups = {}
    for i, d in enumerate(acc):
        tot = sum(d.values())
        if tot <= 0:
            continue
        for k, w in d.items():
            if k not in groups:
                groups[k] = o.vertex_groups.new(name=k)
            groups[k].add([i], w / tot, 'REPLACE')
    nz = sum(1 for d in acc if not d)
    print('mesh', o.name, len(o.data.vertices), 'unweighted', nz)

for o in list(bpy.data.objects):
    if o.type in ('ARMATURE', 'EMPTY'):
        bpy.data.objects.remove(o)

# ---- new armature
ad = bpy.data.armatures.new('RIG')
rig = bpy.data.objects.new('RIG', ad)
bpy.context.scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
eb = {}
for name in P:
    h, t, _ = pos[name]
    if name in REV:
        h, t = t, h
    b = ad.edit_bones.new(name)
    b.head, b.tail = h, t
    if (t - h).length < 1e-4:
        b.tail = h + Vector((0, 0, 0.02))
    eb[name] = b
for name, par in P.items():
    if par:
        eb[name].parent = eb[par]
bpy.ops.object.mode_set(mode='OBJECT')

for o in meshes:
    o.parent = rig
    md = o.modifiers.new('Armature', 'ARMATURE')
    md.object = rig

names = {o.name: o.data.materials[0].name if o.data.materials else '' for o in meshes}
print('materials', collections.Counter(names.values()))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('saved', OUT)

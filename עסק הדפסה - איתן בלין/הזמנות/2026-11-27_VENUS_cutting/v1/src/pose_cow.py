import bpy, sys, json, math, numpy as np, os
from mathutils import Vector, Matrix
a = sys.argv[sys.argv.index('--')+1:]
bpy.ops.wm.open_mainfile(filepath=a[0]); pose = json.load(open(a[1])); OUT = a[2]
rig = bpy.data.objects['CRIG']; pb = rig.pose.bones; upd = bpy.context.view_layer.update
def leg_dir(fwd, abd, side):
    s = 1 if side == 'L' else -1; f, b = math.radians(fwd), math.radians(abd)
    return Vector((s*math.sin(b), -math.sin(f)*math.cos(b), -math.cos(f)*math.cos(b))).normalized()
def elev_dir(e, y=0.0):
    e, y = math.radians(e), math.radians(y)
    return Vector((math.sin(y)*math.cos(e), -math.cos(y)*math.cos(e), math.sin(e))).normalized()
def set_dir(name, d):
    upd(); p = pb[name]; M = p.matrix.copy(); cur = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
    R = cur.rotation_difference(d).to_matrix().to_4x4(); h = M.translation
    p.matrix = Matrix.Translation(h) @ R @ Matrix.Translation(-h) @ M
def rot(name, axis, deg):
    upd(); p = pb[name]; M = p.matrix.copy(); h = M.translation
    p.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, Vector(axis).normalized()) @ Matrix.Translation(-h) @ M
for b in rig.data.bones: b.inherit_scale = 'NONE'
for op in pose['ops']:
    if op[0] == 'rot': rot(*op[1:])
    elif op[0] == 'leg': set_dir(op[1], leg_dir(op[2], op[3], op[4]))
    elif op[0] == 'elev': set_dir(op[1], elev_dir(op[2], op[3]))
    elif op[0] == 'scale': pb[op[1]].scale = Vector(op[2])
upd()
for o in bpy.data.objects:
    if o.type == 'MESH' and 'Body' in o.name and not any(m.type == 'CORRECTIVE_SMOOTH' for m in o.modifiers):
        cs = o.modifiers.new('cs', 'CORRECTIVE_SMOOTH'); cs.factor = 0.5; cs.iterations = 6; cs.rest_source = 'ORCO'
dg = bpy.context.evaluated_depsgraph_get()
D = {}
for o in [x for x in bpy.data.objects if x.type == 'MESH']:
    e = o.evaluated_get(dg); m = e.to_mesh(); m.calc_loop_triangles()
    D[o.name] = (np.array([v.co[:] for v in m.vertices]), np.array([t.vertices[:] for t in m.loop_triangles])); e.to_mesh_clear()
# hoof contact points = posed tails of hoof bones
tips = {n: np.array((rig.matrix_world @ pb[n].tail)[:]) for n in pb.keys() if 'hoof' in n}
gl = pose.get('ground', [])
G = np.eye(4)
if len(gl) == 2:
    p1, p2 = tips[gl[0]], tips[gl[1]]
    # rotate about axis perpendicular (in XY) to the p1->p2 line so both tips are level
    d = p2 - p1; hd = np.array([d[0], d[1], 0]); L = np.linalg.norm(hd)
    ax = np.cross(hd/L, [0, 0, 1]); ang = math.atan2(d[2], L)
    R = np.array(Matrix.Rotation(ang, 4, Vector(ax)))
    G = R @ G
body = [k for k in D if 'Body' in k][0]
Vb = D[body][0] @ G[:3, :3].T
zmin = min((G[:3, :3] @ tips[g])[2] for g in gl) if gl else Vb[:, 2].min()
# use mesh minimum near the contact tips (hoof underside), not the bone tip
near = np.vstack([Vb[np.linalg.norm(Vb - G[:3, :3] @ tips[g], axis=1) < 0.12] for g in gl]) if gl else Vb
zmin = near[:, 2].min()
G[2, 3] -= zmin
os.makedirs(OUT, exist_ok=True)
for k, (v, f) in D.items():
    np.savez_compressed(f'{OUT}/{k}.npz', v=v @ G[:3, :3].T + G[:3, 3], f=f)
tipsw = {k: (G[:3, :3] @ v + G[:3, 3]).round(3).tolist() for k, v in tips.items()}
V = D[body][0] @ G[:3, :3].T + G[:3, 3]
json.dump({'tips': tipsw, 'G': G.tolist(), 'bbox': [V.min(0).tolist(), V.max(0).tolist()]}, open(f'{OUT}/metrics.json', 'w'))
print('tips', tipsw, 'zbody_min', round(V[:, 2].min(), 3))

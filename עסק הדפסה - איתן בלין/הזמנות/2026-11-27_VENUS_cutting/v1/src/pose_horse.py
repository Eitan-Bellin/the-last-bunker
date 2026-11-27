"""Pose the horse from pose JSON (segment directions measured from reference photos), seat hooves on ground,
export posed meshes (PLY per material class) + landmark metrics JSON.
Axes: X lateral (L=+X), -Y = forward (toward head), Z up.  Angles in degrees."""
import bpy, sys, json, math, numpy as np
from mathutils import Vector, Matrix, Quaternion

a = sys.argv[sys.argv.index('--')+1:]
BLEND, POSE, OUTDIR = a[0], a[1], a[2]
bpy.ops.wm.open_mainfile(filepath=BLEND)
pose = json.load(open(POSE))
rig = bpy.data.objects['RIG']
pb = rig.pose.bones
upd = bpy.context.view_layer.update

def leg_dir(fwd, abd, side, back_ref=False):
    # fwd: angle from straight-down toward the head (+) ; abd: outward angle
    s = 1 if side == 'L' else -1
    f, b = math.radians(fwd), math.radians(abd)
    return Vector((s*math.sin(b), -math.sin(f)*math.cos(b), -math.cos(f)*math.cos(b))).normalized()

def elev_dir(elev, yaw=0.0):
    e, y = math.radians(elev), math.radians(yaw)
    return Vector((math.sin(y)*math.cos(e), -math.cos(y)*math.cos(e), math.sin(e))).normalized()

def set_dir(name, d):
    """rotate bone (world/armature space; rig object has identity until seating) so its axis points along d"""
    upd()
    p = pb[name]
    M = p.matrix.copy()
    cur = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
    q = cur.rotation_difference(d)
    R = q.to_matrix().to_4x4()
    h = M.translation
    p.matrix = Matrix.Translation(h) @ R @ Matrix.Translation(-h) @ M

def rot_delta(name, axis, deg):
    upd()
    p = pb[name]; M = p.matrix.copy(); h = M.translation
    R = Matrix.Rotation(math.radians(deg), 4, Vector(axis).normalized())
    p.matrix = Matrix.Translation(h) @ R @ Matrix.Translation(-h) @ M


# ---- quarter-horse proportions: bone scale (local X/Z = thickness, Y = length); children do not inherit scale
import bpy as _b
for b in rig.data.bones:
    b.inherit_scale = 'NONE'
for name, sc in pose.get('scale', {}).items():
    for n in ([name] if name in pb else [f'{name}.L', f'{name}.R']):
        pb[n].scale = Vector(sc)
upd()
# ---- trunk
for item in pose.get('trunk', []):          # [bone, axis, deg]  e.g. spine bend / root pitch
    rot_delta(*item)
# ---- neck & head
for item in pose.get('neck', []):           # [bone, elev, yaw]
    set_dir(item[0], elev_dir(item[1], item[2]))
for item in pose.get('head', []):           # [bone, axis, deg] delta
    rot_delta(*item)
# ---- legs
FORE = ['upper_arm', 'forearm', 'forefoot', 'f_toe', 'f_hoof']
HIND = ['thigh', 'lower_leg', 'hind_foot', 'r_toe', 'r_hoof']
for side in 'LR':
    for key, chain in (('fore', FORE), ('hind', HIND)):
        spec = pose.get(f'{key}_{side}')       # list of [fwd, abd] per segment
        if not spec: continue
        for seg, (fwd, abd) in zip(chain, spec):
            set_dir(f'{seg}.{side}', leg_dir(fwd, abd, side))
            if f'{seg}.{side}.001' in pb:
                set_dir(f'{seg}.{side}.001', leg_dir(fwd, abd, side))
    for item in pose.get(f'scap_{side}', []):
        rot_delta(*item)
# ---- tail, ears, mane extra deltas
for item in pose.get('tail', []):
    set_dir(item[0], elev_dir(item[1], item[2]))
for item in pose.get('extra', []):
    rot_delta(*item)
upd()

# ---- corrective smooth on the body to soften joint creases (poll, shoulder, stifle)
b_ = bpy.data.objects['Object_109']
cs = b_.modifiers.new('cs', 'CORRECTIVE_SMOOTH'); cs.factor = 0.5; cs.iterations = 8; cs.rest_source = 'ORCO'
# ---- evaluate meshes
dg = bpy.context.evaluated_depsgraph_get()
def mesh_np(o):
    e = o.evaluated_get(dg); m = e.to_mesh()
    v = np.array([(o.matrix_world @ x.co)[:] for x in m.vertices]); m.loop_triangles
    m.calc_loop_triangles()
    f = np.array([t.vertices[:] for t in m.loop_triangles])
    e.to_mesh_clear(); return v, f
data = {}
for o in [x for x in bpy.data.objects if x.type == 'MESH']:
    data[o.name] = mesh_np(o) + (o.data.materials[0].name if o.data.materials else '',)

# hoof bottoms per leg (hoof mesh Object_110 vertex groups)
hoof = bpy.data.objects['Object_110']
gi = {g.name: g.index for g in hoof.vertex_groups}
hv = data['Object_110'][0]
def hoof_pts(gname):
    idx = [v.index for v in hoof.data.vertices if any(g.group == gi[gname] and g.weight > 0.5 for g in v.groups)]
    return hv[idx]
H = {k: hoof_pts(k) for k in ['f_hoof.L', 'f_hoof.R', 'r_hoof.L', 'r_hoof.R']}

# ---- seat on ground: pitch about X so front & hind low points equal, then translate to z=0
def seat(Hd):
    fz = min(Hd['f_hoof.L'][:, 2].min(), Hd['f_hoof.R'][:, 2].min())
    rz = min(Hd['r_hoof.L'][:, 2].min(), Hd['r_hoof.R'][:, 2].min())
    fy = np.mean([Hd[k][Hd[k][:, 2].argmin(), 1] for k in ['f_hoof.L', 'f_hoof.R']])
    ry = np.mean([Hd[k][Hd[k][:, 2].argmin(), 1] for k in ['r_hoof.L', 'r_hoof.R']])
    return math.atan2(fz - rz, ry - fy)
G = Matrix.Identity(4)
allv = lambda: None
for it in range(6):
    Hd = {k: np.array([(G @ Vector(p))[:] for p in v]) for k, v in H.items()}
    ang = seat(Hd)
    if abs(ang) < 1e-5:
        break
    G = Matrix.Rotation(ang, 4, "X") @ G
Hd = {k: np.array([(G @ Vector(p))[:] for p in v]) for k, v in H.items()}
zmin = min(h[:, 2].min() for h in Hd.values())
G = Matrix.Translation((0, 0, -zmin)) @ G
Gn = np.array(G)
def apply(v):
    return v @ Gn[:3, :3].T + Gn[:3, 3]
pitch_deg = math.degrees(math.atan2(Gn[2, 1], Gn[1, 1]))

import os
os.makedirs(OUTDIR, exist_ok=True)
groups = {}
for name, (v, f, mat) in data.items():
    groups.setdefault(mat, []).append((apply(v), f))
for mat, lst in groups.items():
    V, F, off = [], [], 0
    for v, f in lst:
        V.append(v); F.append(f + off); off += len(v)
    np.savez_compressed(f'{OUTDIR}/{mat}.npz', v=np.vstack(V), f=np.vstack(F))

# ---- landmarks (rest vertex ids fixed in pose json 'landmarks' or computed now from rest)
body = bpy.data.objects['Object_109']
rv = np.array([v.co[:] for v in body.data.vertices])
bv = apply(data['Object_109'][0])
def pick(mask, key, sign):
    idx = np.where(mask)[0]; return idx[np.argmax(sign*rv[idx, key])]
mid = np.abs(rv[:, 0]) < 0.06
LM = {
  'withers': pick(mid & (rv[:, 1] > -0.75) & (rv[:, 1] < -0.35), 2, 1),
  'croup': pick(mid & (rv[:, 1] > 0.35) & (rv[:, 1] < 0.75), 2, 1),
  'buttock': pick(mid & (rv[:, 2] > 1.1) & (rv[:, 2] < 1.6), 1, 1),
  'sternum': pick(mid & (rv[:, 1] > -0.75) & (rv[:, 1] < -0.45) & (rv[:, 2] < 1.4), 2, -1),
  'muzzle': pick(rv[:, 2] > 1.4, 1, -1),
  'poll': pick(mid & (rv[:, 1] < -1.25) & (rv[:, 1] > -1.45), 2, 1),
  'pt_shoulder': pick((np.abs(rv[:, 0]) > 0.12) & (rv[:, 2] > 1.1) & (rv[:, 2] < 1.4) & (rv[:, 1] > -1.1), 1, -1),
}
P = {k: bv[i].tolist() for k, i in LM.items()}
BL = math.hypot(P['buttock'][1] - P['pt_shoulder'][1], P['buttock'][2] - P['pt_shoulder'][2])
R = {k: round(P[k][2] / BL, 3) for k in ['withers', 'croup', 'sternum', 'muzzle', 'poll']}
hz = {k: (Hd[k] + Gn[:3, 3]).tolist() for k in []}
# hoof contact centres (for pins)
hoofc = {}
for k, h in H.items():
    hh = apply(h); low = hh[hh[:, 2] < hh[:, 2].min() + 0.03]
    hoofc[k] = [float(low[:, 0].mean()), float(low[:, 1].mean()), float(hh[:, 2].min())]
out = {'BL_units': BL, 'ratios_over_BL': R, 'landmarks': P, 'pitch_deg': pitch_deg, 'hoof_contacts': hoofc,
       'G': Gn.tolist(), 'bbox_min': bv.min(0).tolist(), 'bbox_max': bv.max(0).tolist()}
json.dump(out, open(f'{OUTDIR}/metrics.json', 'w'), indent=1)
print(json.dumps({'BL': round(BL, 3), 'ratios': R, 'pitch': round(pitch_deg, 1), 'hooves': {k: [round(x, 3) for x in v] for k, v in hoofc.items()}}))

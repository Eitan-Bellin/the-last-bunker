"""Solve leg angles so landmark ratios match the reference-photo targets (see ref/INDEX.md), all 4 hooves on ground.
Writes pose_opt.json (input base pose json + solved legs)."""
import bpy, sys, json, math, numpy as np
from mathutils import Vector, Matrix
from scipy.optimize import minimize

a = sys.argv[sys.argv.index('--')+1:]
BLEND, BASE, OUT = a[0], a[1], a[2]
TG = json.loads(a[3]) if len(a) > 3 else {}
T = dict(withers=0.65, croup=0.67, sternum=0.19, hind_under=0.25)
T.update(TG)
bpy.ops.wm.open_mainfile(filepath=BLEND)
base = json.load(open(BASE))
rig = bpy.data.objects['RIG']; pb = rig.pose.bones
upd = bpy.context.view_layer.update
for b in rig.data.bones:
    b.inherit_scale = 'NONE'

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
def rot_delta(name, axis, deg):
    upd(); p = pb[name]; M = p.matrix.copy(); h = M.translation
    p.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, Vector(axis).normalized()) @ Matrix.Translation(-h) @ M

FORE = ['upper_arm', 'forearm', 'forefoot', 'f_toe', 'f_hoof']
HIND = ['thigh', 'lower_leg', 'hind_foot', 'r_toe', 'r_hoof']
AR, AL = 32, 27
HINDFIX = json.loads(a[5]) if len(a) > 5 else None   # front-view abduction measured on R2/R5 (forearm+cannon ~25-35 deg outward)
def legs_from(x):
    uR, fR, kR, uL, fL, kL, aR, aL = x[:8]
    t, k, c = (x[8:] if len(x) > 8 else HINDFIX)
    return {
     'fore_R': [[uR, aR*0.75], [fR, aR], [fR-kR, aR], [fR-kR+10, aR-6], [40, 12]],
     'fore_L': [[uL, aL*0.85], [fL, aL], [fL-kL, aL], [fL-kL+10, aL-4], [46, 10]],
     'hind_L': [[t, 10], [-k, 8], [c, 8], [c+12, 8], [34, 4]],
     'hind_R': [[t, 10], [-k, 8], [c, 8], [c+12, 8], [34, 4]]}

def apply(p):
    for q in pb:
        q.matrix_basis.identity(); q.scale = (1, 1, 1)
    upd()
    for name, sc in p.get('scale', {}).items():
        for n in ([name] if name in pb else [f'{name}.L', f'{name}.R']):
            pb[n].scale = Vector(sc)
    upd()
    for it in p.get('trunk', []): rot_delta(*it)
    for it in p.get('neck', []): set_dir(it[0], elev_dir(it[1], it[2]))
    for it in p.get('head', []): rot_delta(*it)
    for side in 'LR':
        for key, chain in (('fore', FORE), ('hind', HIND)):
            spec = p.get(f'{key}_{side}')
            if not spec: continue
            for seg, (fwd, abd) in zip(chain, spec):
                set_dir(f'{seg}.{side}', leg_dir(fwd, abd, side))
                if f'{seg}.{side}.001' in pb: set_dir(f'{seg}.{side}.001', leg_dir(fwd, abd, side))
    upd()

body = bpy.data.objects['Object_109']; hoof = bpy.data.objects['Object_110']
rv = np.array([v.co[:] for v in body.data.vertices])
mid = np.abs(rv[:, 0]) < 0.06
def pick(mask, key, sign):
    idx = np.where(mask)[0]; return idx[np.argmax(sign*rv[idx, key])]
LM = {'withers': pick(mid & (rv[:, 1] > -0.75) & (rv[:, 1] < -0.35), 2, 1),
      'croup': pick(mid & (rv[:, 1] > 0.35) & (rv[:, 1] < 0.75), 2, 1),
      'buttock': pick(mid & (rv[:, 2] > 1.1) & (rv[:, 2] < 1.6), 1, 1),
      'sternum': pick(mid & (rv[:, 1] > -0.75) & (rv[:, 1] < -0.45) & (rv[:, 2] < 1.4), 2, -1),
      'pt_shoulder': pick((np.abs(rv[:, 0]) > 0.12) & (rv[:, 2] > 1.1) & (rv[:, 2] < 1.4) & (rv[:, 1] > -1.1), 1, -1)}
gi = {g.name: g.index for g in hoof.vertex_groups}
HI = {k: [v.index for v in hoof.data.vertices if any(g.group == gi[k] and g.weight > 0.5 for g in v.groups)]
      for k in ['f_hoof.L', 'f_hoof.R', 'r_hoof.L', 'r_hoof.R']}

def evalm():
    dg = bpy.context.evaluated_depsgraph_get()
    def V(o):
        e = o.evaluated_get(dg); m = e.to_mesh(); v = np.array([x.co[:] for x in m.vertices]); e.to_mesh_clear(); return v
    return V(body), V(hoof)

def metrics(p):
    apply(p); bv, hv = evalm()
    H = {k: hv[i] for k, i in HI.items()}
    # seat: pitch so the lowest front and lowest hind contacts are level, then drop to z=0
    G = np.eye(3)
    for _ in range(5):
        Hd = {k: h @ G.T for k, h in H.items()}
        f = min(Hd['f_hoof.L'], Hd['f_hoof.R'], key=lambda h: h[:, 2].min())
        r = min(Hd['r_hoof.L'], Hd['r_hoof.R'], key=lambda h: h[:, 2].min())
        fl, rl = f[f[:, 2].argmin()], r[r[:, 2].argmin()]
        ang = math.atan2(fl[2]-rl[2], rl[1]-fl[1])
        c, s = math.cos(ang), math.sin(ang)
        G = np.array([[1, 0, 0], [0, c, -s], [0, s, c]]) @ G
    Hd = {k: h @ G.T for k, h in H.items()}; z0 = min(h[:, 2].min() for h in Hd.values())
    B = bv @ G.T; B[:, 2] -= z0
    hz = {k: h[:, 2].min()-z0 for k, h in Hd.items()}
    P = {k: B[i] for k, i in LM.items()}
    BL = math.hypot(*(P['buttock'][1:]-P['pt_shoulder'][1:]))
    hy = np.mean([Hd[k][:, 1].mean() for k in ['r_hoof.L', 'r_hoof.R']])
    m = dict(withers=P['withers'][2]/BL, croup=P['croup'][2]/BL, sternum=P['sternum'][2]/BL,
             hind_under=(P['buttock'][1]-hy)/BL, hoofz=hz, BL=BL,
             belly_min=(B[(rv[:, 1] > -0.95) & (rv[:, 2] > 1.05) & (np.abs(rv[:, 0]) < 0.2)][:, 2].min())/BL)
    return m

def cost(x):
    p = dict(base); p.update(legs_from(x))
    m = metrics(p)
    c = sum(((m[k]-T[k])/0.02)**2 for k in T.get('keys', ['withers', 'croup', 'sternum'])) + ((m['hind_under']-T['hind_under'])/0.05)**2
    c += sum((max(0, z)/0.005)**2 for z in m['hoofz'].values())
    c += (max(0, 0.06-m['belly_min'])/0.01)**2   # no body part may touch ground (except legs)
    uR, fR, kR, uL, fL, kL = x[:6]
    c += (max(0, 12-((fL-kL/2)-(fR-kR/2)))/3)**2               # leading leg reaches further forward (R1, R7)
    return c

x0 = [28, 44, 38, 58, 52, 62, 50]
x0 = [20, 50, 10, 40, 65, 30, 34, 27] + ([] if HINDFIX else [52, 62, 50])
bnds = ([(0, 55), (15, 85), (-5, 70), (10, 60), (40, 88), (-5, 80), (25, 42), (20, 40)] + [(5, 75), (35, 92), (25, 70)])[:len(x0)]
def clip(x): return [min(max(v, lo), hi) for v, (lo, hi) in zip(x, bnds)]
best = {'c': 1e18}
def f(x):
    x = clip(x); c = cost(x)
    if c < best['c']: best.update(c=c, x=x)
    return c
r = minimize(f, x0, method='Nelder-Mead', options=dict(maxfev=int(a[4]) if len(a) > 4 else 250, xatol=0.5, fatol=0.05))
p = dict(base); p.update(legs_from(best['x']))
m = metrics(p)
json.dump(p, open(OUT, 'w'), indent=0)
print('BEST', round(best['c'], 3), [round(v, 1) for v in best['x']])
print('METRICS', {k: (round(v, 3) if not isinstance(v, dict) else {kk: round(vv, 3) for kk, vv in v.items()}) for k, v in m.items()})

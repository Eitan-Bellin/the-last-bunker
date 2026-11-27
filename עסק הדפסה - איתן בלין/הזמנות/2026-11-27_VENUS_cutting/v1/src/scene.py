"""VENUS cutting-horse display, v1 kit builder (mm, PLA, Bambu A1).
World: base centre at origin, X = long axis, -Y = front (viewer, sign), Z up; base top nominal Z_TOP.
Every mating feature derives from its counterpart + a named clearance (print-guide 4.4)."""
import numpy as np, trimesh, manifold3d as m3d, json, sys, os
from shapely.geometry import Point, Polygon, MultiPolygon
from shapely.ops import unary_union
sys.path.insert(0, '/tmp/claude-0/work')
from pinfind import best_pin
from textgeom import text_polys
W = '/tmp/claude-0/work'
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
# ---------------------------------------------------------------- parameters
L = json.load(open(f'{W}/layout_final.json'))
K, KC, A, B = L['K'], L['KC'], L['A'], L['B']
SCALE = 14 / K                      # 1:16
Z_TOP = 20.0                        # base height (brief: 18-22)
CH_TOP, CH_BOT = 3.0, 0.6           # top chamfer 45 deg, elephant-foot chamfer
GROOVE_Z, GROOVE_W, GROOVE_D = 8.0, 0.9, 0.45   # V groove [print-guide 3.1: V 0.8 mouth, 0.4 deep, PLA printed]
C_PIN = 0.20                        # pin-in-hole clearance per side; ribs give 0.05 overlap [4.4 crush-rib tab 0.05, PLA printed]
RIB_H, RIB_W = C_PIN + 0.05, 0.6
C_SOCKET = 0.25                     # hoof in dirt socket, per side ("part between walls" 0.25 [estimate])
C_SADDLE = 0.20                     # saddle underside to skin (built into saddle2.py)
C_CRADLE = 0.20                     # calf belly on dust cloud
C_TENON = 0.25                      # fence tenon in base hole, per side; tenon ribs -> 0.05 overlap
C_PLAQUE = 0.25                     # sign plaque in pocket, per side ("small accessory click socket" 0.25 [estimate])
WALL_PIN = 0.9                      # min wall around a pin hole [3.1 min 0.9]
EF_CH = 0.45                        # elephant-foot chamfer at holes that start on the bed [mechanisms.md]
CUT_H, MOUND_H = 3.0, 4.0           # horse: sole plane / dirt-mound top (z in horse frame) -> socket 1.0 deep
CUT_C, MOUND_C = 1.0, 1.8           # calf: sole plane / mound top -> socket 0.8 deep
BASE_PIN_DEPTH = 6.0
rng = np.random.default_rng(7)
def R(tm):
    return m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(tm.vertices, np.float32), tri_verts=np.asarray(tm.faces, np.uint32)))
def T(mf):
    m = mf.to_mesh(); return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=False)
def Rz(deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a); M = np.eye(4); M[:2, :2] = [[c, -s], [s, c]]; return M
def load(n, f):
    z = np.load(f'{W}/{n}.npz'); return trimesh.Trimesh(z['v'] * f, z['f'], process=False)
report = {'params': dict(scale=f'1:{SCALE:.0f}', base_mm=[2 * A, 2 * B, Z_TOP], C_PIN=C_PIN, C_SOCKET=C_SOCKET, C_TENON=C_TENON, C_PLAQUE=C_PLAQUE)}
# ---------------------------------------------------------------- animals in their own frames
horse = load('horse_solid', K); saddle = load('saddle_solid', K); calf = load('calf_solid', K * KC)
MH = Rz(L['psi_h']); MH[:2, 3] = [L['tx'], L['ty']]; MH[2, 3] = Z_TOP
MC = Rz(L['psi_c']); MC[:2, 3] = L['tc'][:2]; MC[2, 3] = Z_TOP

def pins_for(mesh, cut, zlim, options):
    """vertical pins in every ground contact below zlim"""
    low = mesh.slice_plane([0, 0, 14], [0, 0, -1])
    sec = low.section(plane_origin=[0, 0, cut + 0.02], plane_normal=[0, 0, 1])
    p2, Tm = sec.to_2D()
    pts = [trimesh.transform_points(np.c_[np.array(p.exterior.coords), np.zeros(len(p.exterior.coords))], Tm)[:, :2] for p in p2.polygons_full]
    groups = []
    for p in pts:
        c = p.mean(0)
        for g in groups:
            if np.linalg.norm(g['c'] - c) < 7: g['pts'].append(p); break
        else:
            groups.append({'c': c, 'pts': [p]})
    res = []
    for g in groups:
        sole = unary_union([Polygon(p).buffer(0) for p in g['pts']])
        found = None
        for dia, rn in options:
            d, xy = best_pin(low, g['c'], cut, rn, search=4.0)
            if d >= 3.0: found = (dia, d, xy); break
        res.append(dict(contact=g['c'].tolist(), sole=sole, pin=found))
    return res

# ---------- horse soles, pins
hpins = pins_for(horse, CUT_H, MOUND_H, [(2.5, 1.45 + WALL_PIN), (2.0, 1.2 + WALL_PIN)])
report['horse_pins'] = [dict(contact=np.round(p['contact'], 1).tolist(), dia=p['pin'][0] if p['pin'] else None,
                             hoof_depth_ok=round(p['pin'][1], 2) if p['pin'] else 0, axis=np.round(p['pin'][2], 2).tolist() if p['pin'] else None) for p in hpins]
print('horse pins', report['horse_pins'])
cpins = pins_for(calf, CUT_C, MOUND_C, [(2.0, 1.2 + WALL_PIN)])
# hoof footprints for sockets: union of sections between cut and mound top (+0.3)
def footprints(mesh, z0, z1, contacts):
    secs = mesh.section_multiplane(plane_origin=[0, 0, 0], plane_normal=[0, 0, 1], heights=np.arange(z0, z1 + 0.31, 0.25))
    polys = []
    for s in secs:
        if s is None: continue
        polys += [p for p in s.polygons_full]
    U = unary_union([p.buffer(0) for p in polys])
    geoms = U.geoms if isinstance(U, MultiPolygon) else [U]
    out = []
    for c in contacts:
        near = [g for g in geoms if g.distance(Point(c)) < 3.0]
        out.append(unary_union(near))
    return out
hfoot = footprints(horse, CUT_H, MOUND_H, [p['contact'] for p in hpins])
cfoot = footprints(calf, CUT_C, MOUND_C, [p['contact'] for p in cpins])

# ---------- pin solids (printed lying: D-flat down, 3 crush ribs on the upper half, 0.3 chamfers)
def pin_solid(dia, length):
    r = dia / 2
    core = m3d.Manifold.cylinder(length, r, r, 40)
    flat = m3d.Manifold.cube([dia + 2, dia + 2, length + 2]).translate([-dia / 2 - 1, -r - dia - 2 + 0.3, -1])
    core = core - flat
    for ang in (40, 90, 140):
        a = np.radians(ang)
        rib = m3d.Manifold.cube([RIB_W, RIB_H + 0.3, length - 1.6]).translate([-RIB_W / 2, r - 0.3, 0.8]).rotate([0, 0, ang - 90])
        core = core + rib
    ch = m3d.Manifold.cylinder(0.31, r + 2, r + 2, 40) - m3d.Manifold.cylinder(0.31, r - 0.3, r + 0.01, 40)
    core = core - ch - ch.mirror([0, 0, 1]).translate([0, 0, length])
    return core
def hole(dia, z_from, depth, up=True, chamfer=0.0):
    """vertical hole cylinder; up=True grows +z from z_from"""
    r = dia / 2 + C_PIN
    h = m3d.Manifold.cylinder(depth, r, r, 40)
    if chamfer:
        h = h + m3d.Manifold.cylinder(chamfer, r + chamfer, r, 40)
    return h.translate([0, 0, z_from]) if up else h.mirror([0, 0, 1]).translate([0, 0, z_from])

# ---------------------------------------------------------------- horse print part
H = R(horse) ^ m3d.Manifold.cube([400, 400, 200]).translate([-200, -200, CUT_H])
pin_list = []
for p in hpins:
    if not p['pin']: continue
    dia, d, (x, y) = p['pin']
    dh = min(d, 5.0) - 0.3
    H = H - hole(dia, CUT_H - 0.01, dh + 0.01, chamfer=EF_CH).translate([x, y, 0])
    p['hoof_hole_depth'] = dh
    pin_list.append(dict(part='horse', dia=dia, length=round(dh - 0.3 + BASE_PIN_DEPTH - 0.3, 2), xy_h=[x, y]))
# saddle pins: front Ø2.5, rear Ø2.0 (keyed - cannot be swapped); vertical through the seat into the back
sv = np.asarray(saddle.vertices)
rayer = trimesh.ray.ray_triangle.RayMeshIntersector(horse)
rayS = trimesh.ray.ray_triangle.RayMeshIntersector(saddle)
spins = []
mid_seat = saddle.bounds.mean(0)
# seat axis = horse midline under the saddle: find top-of-back points on the line between saddle bbox ends
fwd_dir = np.array([0, -1.0, 0])
for frac, dia in ((0.30, 2.5), (0.72, 2.0)):
    y = saddle.bounds[0, 1] + (saddle.bounds[1, 1] - saddle.bounds[0, 1]) * frac
    xs = sv[np.abs(sv[:, 1] - y) < 1.0][:, 0]; x = (xs.min() + xs.max()) / 2
    loc, _, _ = rayer.intersects_location([[x, y, 200]], [[0, 0, -1]])
    ztop_h = loc[:, 2].max()                               # horse back surface
    locs, _, _ = rayS.intersects_location([[x, y, ztop_h - 5]], [[0, 0, 1]])
    zbot_s = locs[:, 2].min()                              # saddle underside
    zs_top = locs[:, 2].max()
    s_depth = min(3.0, zs_top - zbot_s - 1.0)
    H = H - hole(dia, ztop_h + 0.5, 4.5, up=False).translate([x, y, 0])
    SADDLE_HOLE = hole(dia, zbot_s - 0.5, s_depth + 0.5).translate([x, y, 0])
    spins.append(dict(dia=dia, x=x, y=y, horse_top=ztop_h, saddle_bot=zbot_s, saddle_depth=s_depth, hole=SADDLE_HOLE))
    pin_list.append(dict(part='saddle', dia=dia, length=round((zbot_s - ztop_h) + s_depth + 4.0 - 0.3, 2)))
HOFF = R(trimesh.Trimesh(horse.vertices + horse.vertex_normals * C_SADDLE, horse.faces, process=False))
S_ = R(saddle) - HOFF
for sp in spins: S_ = S_ - sp['hole']
_St = T(S_); _rs = trimesh.ray.ray_triangle.RayMeshIntersector(_St)
for sp in spins:
    lo_, _, _ = _rs.intersects_location([[sp['x'] + 1.6, sp['y'], 0]], [[0, 0, 1]])
    sp['gap_measured'] = float(lo_[:, 2].min() - sp['horse_top']) if len(lo_) else None
report['saddle_pins'] = [dict(dia=s['dia'], horse_hole_depth=4.0, saddle_hole_depth=round(s['saddle_depth'], 2), gap_next_to_pin=None if s['gap_measured'] is None else round(s['gap_measured'], 2)) for s in spins]

# ---------------------------------------------------------------- calf print part + dust cloud
C_ = R(calf) ^ m3d.Manifold.cube([400, 400, 200]).translate([-200, -200, CUT_C])
cog_c = calf.center_mass
loc, _, _ = trimesh.ray.ray_triangle.RayMeshIntersector(calf).intersects_location([[cog_c[0], cog_c[1], -5]], [[0, 0, 1]])
belly_z = loc[:, 2].min(); top_z = loc[:, 2].max()
CLOUD_PIN = 3.0
c_belly_depth = min(6.0, (top_z - belly_z) - 3.0)
C_ = C_ - hole(CLOUD_PIN, belly_z - 0.6, c_belly_depth + 0.6).translate([cog_c[0], cog_c[1], 0])
pin_list.append(dict(part='calf_cloud', dia=CLOUD_PIN, length=round(c_belly_depth - 0.3 + 7.0 - 0.3, 2)))
report['calf_cloud'] = dict(belly_z=round(belly_z, 2), body_thickness=round(top_z - belly_z, 1), belly_hole_depth=round(c_belly_depth, 2))
# cloud: surface of revolution, radius decreasing with height (no overhang), lumpy in theta
def cloud_solid(h, r0, r1, n_z=40, n_t=72, seed=3):
    g = np.random.default_rng(seed)
    zs = np.linspace(0, h, n_z); ts = np.linspace(0, 2 * np.pi, n_t, endpoint=False)
    ph = g.uniform(0, 2 * np.pi, 6)
    V = []
    for z in zs:
        f = z / h; base = r1 + (r0 - r1) * (1 - f) ** 2.2          # flares out at the ground like settling dust
        for t in ts:
            lump = (0.22 * np.sin(3 * t + ph[0] + 2.5 * f) + 0.12 * np.sin(5 * t + ph[1] - 3.5 * f) + 0.07 * np.sin(9 * t + ph[2] + 6 * f)) * (0.6 + 0.4 * np.sin(np.pi * f * 3 + ph[3]) ** 2)
            V.append([base * (1 + lump) * np.cos(t), base * (1 + lump) * np.sin(t), z])
    V = np.array(V + [[0, 0, 0], [0, 0, h]]); F = []
    for i in range(n_z - 1):
        for j in range(n_t):
            a, b = i * n_t + j, i * n_t + (j + 1) % n_t
            F += [[a, b, b + n_t], [a, b + n_t, a + n_t]]
    cb, ct = len(V) - 2, len(V) - 1
    for j in range(n_t):
        F += [[cb, (j + 1) % n_t, j], [ct, (n_z - 1) * n_t + j, (n_z - 1) * n_t + (j + 1) % n_t]]
    m = trimesh.Trimesh(V, F, process=True); trimesh.repair.fix_normals(m); return m
cloud = R(cloud_solid(belly_z + 2.5, 17.0, 5.0)).translate([cog_c[0], cog_c[1], 0])
calf_off = R(trimesh.Trimesh(calf.vertices + calf.vertex_normals * C_CRADLE, calf.faces, process=False))
cloud = cloud - calf_off
cloud = cloud - hole(CLOUD_PIN, belly_z + 0.01, 7.0, up=False).translate([cog_c[0], cog_c[1], 0])

# ---------------------------------------------------------------- terrain heightfield (base top)
HS = 0.35
xs = np.arange(-A, A + HS, HS); ys = np.arange(-B, B + HS, HS); X, Y = np.meshgrid(xs, ys, indexing='ij')
def vnoise(X, Y, wl, seed):
    g = np.random.default_rng(seed); n = int(max(2 * A, 2 * B) / wl) + 4
    grid = g.uniform(-1, 1, (n, n))
    u = (X + A + 2 * wl) / wl; v = (Y + B + 2 * wl) / wl
    i, j = np.floor(u).astype(int), np.floor(v).astype(int); fu, fv = u - i, v - j
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    i, j = np.clip(i, 0, n - 2), np.clip(j, 0, n - 2)
    return (grid[i, j] * (1 - fu) * (1 - fv) + grid[i + 1, j] * fu * (1 - fv) + grid[i, j + 1] * (1 - fu) * fv + grid[i + 1, j + 1] * fu * fv)
Hf = 0.95 + 0.45 * vnoise(X, Y, 28, 1) + 0.16 * vnoise(X, Y, 1.6, 2) + 0.11 * vnoise(X, Y, 0.8, 3) + 0.07 * vnoise(X, Y, 3.5, 4)
def to_world(M, xy):
    return (M[:2, :2] @ np.asarray(xy).T).T + M[:2, 3]
# hoof prints along the cutting path (behind horse, behind calf), slide marks behind front hooves
hdir = MH[:2, :2] @ np.array([0, -1.0]); cdir = MC[:2, :2] @ np.array([0, -1.0])
def stamp_print(H_, c, d, depth=0.55, a=3.6, b=3.0):
    dx, dy = X - c[0], Y - c[1]; u = (dx * d[0] + dy * d[1]) / a; v = (-dx * d[1] + dy * d[0]) / b
    rr = u * u + v * v; H_ -= depth * np.clip(1 - rr, 0, None) ** 0.6 * (rr < 1)
    rim = (rr >= 1) & (rr < 1.6); H_ += 0.22 * np.exp(-((rr - 1.15) / 0.25) ** 2) * rim
horse_contacts_w = to_world(MH, [p['contact'] for p in hpins])
calf_contacts_w = to_world(MC, [p['contact'] for p in cpins])
for k in range(7):                                   # older prints of the horse moving laterally along the herd line
    c = horse_contacts_w[k % 4] - hdir * (rng.uniform(16, 40)) + np.array([-hdir[1], hdir[0]]) * rng.uniform(-14, 14)
    stamp_print(Hf, c, hdir)
for k in range(5):
    c = calf_contacts_w[k % len(calf_contacts_w)] - cdir * rng.uniform(14, 34)
    stamp_print(Hf, c, cdir, depth=0.45, a=2.6, b=2.2)
# slide furrows behind the front hooves (the stop) + dirt wave thrown forward/outward of the front hooves
front_idx = np.argsort([np.dot(c, -hdir) for c in horse_contacts_w])[:2]  # two most forward... in -hdir sense = behind
front_idx = np.argsort([-np.dot(c - MH[:2, 3], hdir) for c in horse_contacts_w])[:2]
for i in front_idx:
    c = horse_contacts_w[i]
    dx, dy = X - c[0], Y - c[1]; u = -(dx * hdir[0] + dy * hdir[1]); v = (-dx * hdir[1] + dy * hdir[0])
    m = (u > 2) & (u < 18) & (np.abs(v) < 2.0); Hf -= 0.5 * m * np.clip(1 - (v / 2.0) ** 2, 0, None) * np.clip((18 - u) / 6, 0, 1)
    out = c - MH[:2, 3]; out /= np.linalg.norm(out)
    wdir = (hdir * 0.8 + out * 0.6); wdir /= np.linalg.norm(wdir)
    u = dx * wdir[0] + dy * wdir[1]; v = -dx * wdir[1] + dy * wdir[0]
    crest = 2.8 * np.exp(-((u - 6.5) / 2.6) ** 2) * np.exp(-(v / 6.5) ** 2)
    Hf += crest * (1 + 0.35 * vnoise(X, Y, 1.2, 11 + i))
    for q in range(6):                                # clods thrown further out
        cc = c + wdir * rng.uniform(11, 20) + np.array([-wdir[1], wdir[0]]) * rng.uniform(-7, 7)
        rr = ((X - cc[0]) ** 2 + (Y - cc[1]) ** 2) / rng.uniform(0.9, 1.8) ** 2
        Hf += rng.uniform(0.7, 1.2) * np.clip(1 - rr, 0, None) ** 0.5
# dirt mounds around every hoof (hide the sunk sole), plateau = mound top
def mound(H_, poly, top, wall=1.6, fall=4.5):
    from shapely import contains_xy
    pad = poly.buffer(C_SOCKET + wall)
    minx, miny, maxx, maxy = pad.buffer(fall + 1).bounds
    sel = (X > minx) & (X < maxx) & (Y > miny) & (Y < maxy)
    pts = np.c_[X[sel], Y[sel]]
    import shapely
    d = shapely.distance(pad, shapely.points(pts))
    h = np.where(d <= 0, top, top * np.clip(1 - d / fall, 0, 1) ** 1.6)
    h = h * (1 + 0.12 * vnoise(X[sel], Y[sel], 1.0, 21))
    H_[sel] = np.maximum(H_[sel], h)
def poly_world(M, poly):
    from shapely.affinity import affine_transform
    a, b, c, d = M[0, 0], M[0, 1], M[1, 0], M[1, 1]
    return affine_transform(poly, [a, b, c, d, M[0, 3], M[1, 3]])
hfoot_w = [poly_world(MH, p) for p in hfoot]; cfoot_w = [poly_world(MC, p) for p in cfoot]
for p in hfoot_w: mound(Hf, p, MOUND_H)
for p in cfoot_w: mound(Hf, p, MOUND_C, wall=1.2, fall=3.0)
# fence pad (flat) and edge fade
F_ = L['fence']; fc = np.array(F_['centre']); ft = np.array(F_['tangent']); fn = np.array([ft[1], -ft[0]])
if fn @ fc < 0: fn = -fn
du = (X - fc[0]) * ft[0] + (Y - fc[1]) * ft[1]; dv = (X - fc[0]) * fn[0] + (Y - fc[1]) * fn[1]
fpad = (np.abs(du) < F_['length'] / 2 + 3) & (np.abs(dv) < F_['depth'] / 2 + 3)
FENCE_Z = 0.9
Hf[fpad] = FENCE_Z
rnorm = np.sqrt((X / (A - CH_TOP)) ** 2 + (Y / (B - CH_TOP)) ** 2)
fade = np.clip((1 - rnorm) * min(A, B) / 5.0, 0, 1)
Hf = 0.7 + (Hf - 0.7) * fade
np.savez_compressed(f'{OUT}/hf_debug.npz', Hf=Hf, X=X, Y=Y)
print('terrain min before clamp', round(float(Hf.min()), 3))
Hf = np.maximum(Hf, 0.05)
# heightfield block -> manifold, clipped to the inset ellipse
nx, ny = X.shape
Vt = np.c_[X.ravel(), Y.ravel(), (Z_TOP + Hf).ravel()]; Vb = np.c_[X.ravel(), Y.ravel(), np.full(X.size, Z_TOP - 1.0)]
V = np.vstack([Vt, Vb]); off = X.size
idx = np.arange(X.size).reshape(nx, ny)
a, b, c, d = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()
Ft = np.r_[np.c_[a, b, c], np.c_[a, c, d]]
Fb = np.r_[np.c_[a, c, b], np.c_[a, d, c]] + off
def wall(e):
    e = np.asarray(e); f1 = np.c_[e[:-1], e[1:] + off, e[1:]]; f2 = np.c_[e[:-1], e[:-1] + off, e[1:] + off]; return np.r_[f1, f2]
Fw = np.r_[wall(idx[:, 0]), wall(idx[::-1, -1]), wall(idx[-1, :]), wall(idx[0, ::-1])]
hf = trimesh.Trimesh(V, np.r_[Ft, Fb, Fw], process=False)
if hf.volume < 0: hf.invert()
TER = R(hf)
def ellipse_cs(a, b, n=360):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False); return m3d.CrossSection([np.c_[a * np.cos(t), b * np.sin(t)]], m3d.FillRule.EvenOdd)
TER = TER ^ ellipse_cs(A - CH_TOP + 0.01, B - CH_TOP + 0.01).extrude(40).translate([0, 0, Z_TOP - 2])
# ---------------------------------------------------------------- base body with chamfers and V groove
def tapered(a0, b0, a1, b1, z0, z1):
    return ellipse_cs(a0, b0).extrude(z1 - z0, 0, 0, [a1 / a0, b1 / b0]).translate([0, 0, z0])
BASE = tapered(A - CH_BOT, B - CH_BOT, A, B, 0, CH_BOT) + tapered(A, B, A, B, CH_BOT, Z_TOP - CH_TOP) + tapered(A, B, A - CH_TOP, B - CH_TOP, Z_TOP - CH_TOP, Z_TOP)
gv = (ellipse_cs(A + 3, B + 3).extrude(GROOVE_W).translate([0, 0, GROOVE_Z - GROOVE_W / 2])
      - tapered(A, B, A - GROOVE_D, B - GROOVE_D, GROOVE_Z - GROOVE_W / 2, GROOVE_Z) - tapered(A - GROOVE_D, B - GROOVE_D, A, B, GROOVE_Z, GROOVE_Z + GROOVE_W / 2))
BASE = BASE - gv
BASE = BASE + TER + cloud.transform(MC[:3, :]) if False else BASE + TER
# the cloud is placed in world coordinates below (after transform)
CLOUD_W = cloud.transform(MC[:3, :])
BASE = BASE + CLOUD_W
# sockets & pin holes for horse/calf hooves
for (p, poly) in zip(hpins, hfoot_w):
    sock = m3d.CrossSection([np.array(poly.buffer(C_SOCKET).exterior.coords)[:-1]], m3d.FillRule.EvenOdd).extrude(10).translate([0, 0, Z_TOP + CUT_H])
    BASE = BASE - sock
    if p['pin']:
        dia, d, xy = p['pin']; w = to_world(MH, [xy])[0]
        BASE = BASE - hole(dia, Z_TOP + CUT_H + 0.01, BASE_PIN_DEPTH + 0.01, up=False).translate([w[0], w[1], 0])
        BASE = BASE - m3d.Manifold.cylinder(0.4, dia / 2 + C_PIN, dia / 2 + C_PIN + 0.4, 40).translate([w[0], w[1], Z_TOP + CUT_H - 0.4])
for poly in cfoot_w:
    sock = m3d.CrossSection([np.array(poly.buffer(C_SOCKET).exterior.coords)[:-1]], m3d.FillRule.EvenOdd).extrude(10).translate([0, 0, Z_TOP + CUT_C])
    BASE = BASE - sock
# ---------------------------------------------------------------- fence (built lying: X along fence, Y up the post, Z = thickness)
FS = 1000 / SCALE                          # mm per metre
POST, POST_H, SPAN = 0.15 * FS, 1.50 * FS, 1.20 * FS
RAIL_H, RAIL_T, RAIL_Z = 0.15 * FS, 0.05 * FS, [0.45 * FS, 0.90 * FS, 1.35 * FS]
TEN, TEN_L = 4.0, 6.0
fence = None
for sx in (-SPAN / 2, SPAN / 2):
    post = m3d.Manifold.cube([POST, POST_H, POST]).translate([sx - POST / 2, 0, 0])
    cap = m3d.Manifold.cylinder(1.2, POST * 0.75, 0.01, 4).rotate([0, 0, 45]).scale([1.0, 1.0, 1.0])
    post = post - (m3d.Manifold.cube([POST + 2, 3, POST + 2]).translate([sx - POST / 2 - 1, POST_H - 1.2, -1]) -
                   m3d.Manifold.cube([POST - 2.4, 3, POST]).translate([sx - POST / 2 + 1.2, POST_H - 1.2, 0]))  # stepped cap edge
    ten = m3d.Manifold.cube([TEN, TEN_L + 0.5, TEN]).translate([sx - TEN / 2, -TEN_L, 0])
    for side in (-1, 1):
        rib = m3d.Manifold.cube([C_TENON + 0.05, TEN_L - 1.2, 0.7]).translate([sx + side * TEN / 2 - (0 if side > 0 else C_TENON + 0.05), -TEN_L + 0.6, TEN / 2 - 0.35])
        ten = ten + rib
    tch = m3d.Manifold.cube([TEN + 2, 0.5, TEN + 2]).translate([sx - TEN / 2 - 1, -TEN_L - 0.01, -1])
    fence = (post + ten - tch) if fence is None else fence + post + ten - tch
for rz in RAIL_Z:
    rl = SPAN + POST + 10
    rail = m3d.Manifold.cube([rl, RAIL_H, RAIL_T]).translate([-rl / 2, rz - RAIL_H / 2, 0])
    for gy in (-RAIL_H / 4, RAIL_H / 4):           # wood grain grooves on the visible (top-printed) face of the rail
        rail = rail - m3d.Manifold.cube([rl - 2, 0.45, 0.3]).translate([-rl / 2 + 1, rz + gy - 0.225, RAIL_T - 0.3])
    fence = fence + rail
for sx in (-SPAN / 2, SPAN / 2):
    for gx in (-POST / 4, POST / 4):
        fence = fence - m3d.Manifold.cube([0.45, POST_H - 6, 0.3]).translate([sx + gx - 0.225, 3, POST - 0.3])
FENCE_PRINT = fence
# assemble: lying (x, y_up, z_thick) -> world: x->tangent, y->Z, z-> -inward normal (rails toward the rim, posts face inward)
# printed (top) face with the grain grooves faces the arena / viewer; rails toward the rim
Mf = np.eye(4); Mf[:3, 0] = [-ft[0], -ft[1], 0]; Mf[:3, 1] = [0, 0, 1]; Mf[:3, 2] = [-fn[0], -fn[1], 0]
Mf[:3, 3] = [fc[0] + fn[0] * POST / 2, fc[1] + fn[1] * POST / 2, Z_TOP + FENCE_Z]
FENCE_W = fence.transform(Mf[:3, :])
for sx in (-SPAN / 2, SPAN / 2):
    cxy = (Mf @ np.array([sx, 0, TEN / 2, 1]))[:2]
    th = m3d.Manifold.cube([TEN + 2 * C_TENON, TEN + 2 * C_TENON, TEN_L + 0.6]).translate([-(TEN + 2 * C_TENON) / 2, -(TEN + 2 * C_TENON) / 2, -TEN_L - 0.6])
    ang = np.degrees(np.arctan2(ft[1], ft[0]))
    BASE = BASE - th.rotate([0, 0, ang]).translate([cxy[0], cxy[1], Z_TOP + FENCE_Z + 0.01])
# ---------------------------------------------------------------- sign: front facet, open-top pocket, snap plaque
FACET_Y = -(B - 4.4)
BASE = BASE - m3d.Manifold.cube([400, 50, 60]).translate([-200, FACET_Y - 50, -5])
PL_W, PL_H, PL_T = 66.0, 17.0, 2.4
PL_Z0 = Z_TOP + 0.5 - PL_H                 # plaque top flush with the terrain edge
POCK = m3d.Manifold.cube([PL_W + 2 * C_PLAQUE, PL_T + 0.05, 40]).translate([-(PL_W + 2 * C_PLAQUE) / 2, FACET_Y - 0.01, PL_Z0 - C_PLAQUE])
ARM_L, ARM_T, ARM_GAP, BARB, BARB_T = 11.0, 1.2, 1.0, 0.8, 1.3     # arm strain = 1.5*t*y/L^2
strain = 1.5 * ARM_T * BARB / ARM_L ** 2
NOTCH = m3d.Manifold.cube([PL_W + 2 * (BARB + C_PLAQUE + 0.25), BARB_T + 0.2, ARM_L - 1.0]).translate([-(PL_W + 2 * (BARB + C_PLAQUE + 0.25)) / 2, FACET_Y + PL_T - BARB_T - 0.2 + 0.05, PL_Z0 + 2.0])
BASE = BASE - POCK - NOTCH
report['sign'] = dict(arm_len=ARM_L, arm_t=ARM_T, barb=BARB, strain_pct=round(100 * strain, 2), limit_pct=1.5)
font = '/tmp/claude-0/dl/fonts/fontsource-sancreek-5.3.0/package/files/sancreek-latin-400-normal.woff'
txt, (tw, th_) = text_polys(font, 'VENUS', 10.0, tracking=0.10)
# plaque built face-up: X width, Y height, Z thickness (back on the bed)
plate = m3d.Manifold.cube([PL_W, PL_H, PL_T]).translate([-PL_W / 2, -PL_H / 2, 0])
rim = m3d.Manifold.cube([PL_W, PL_H, 0.8]).translate([-PL_W / 2, -PL_H / 2, PL_T]) - m3d.Manifold.cube([PL_W - 2.4, PL_H - 2.4, 2]).translate([-PL_W / 2 + 1.2, -PL_H / 2 + 1.2, PL_T - 0.5])
geoms = txt.geoms if isinstance(txt, MultiPolygon) else [txt]
letters = m3d.Manifold.batch_boolean([m3d.CrossSection([np.array(g.exterior.coords)[:-1]] + [np.array(i.coords)[:-1] for i in g.interiors], m3d.FillRule.EvenOdd).extrude(1.0) for g in geoms], m3d.OpType.Add)
plaque = plate + rim + letters.translate([0, 0.2, PL_T])
for side in (-1, 1):   # in-plane cantilever arms with wedge barbs (arms flex in the bed plane)
    xs_ = side * (PL_W / 2 - ARM_T - ARM_GAP / 2)
    slot = m3d.Manifold.cube([ARM_GAP, ARM_L, 10]).translate([xs_ - ARM_GAP / 2, -PL_H / 2 + 2.0, -1])
    top = m3d.Manifold.cube([ARM_T + ARM_GAP, ARM_GAP, 10]).translate([(PL_W / 2 - ARM_T - ARM_GAP) if side > 0 else -PL_W / 2, -PL_H / 2 + 2.0 + ARM_L - ARM_GAP, -1])
    plaque = plaque - slot - top
    wedge_pts = np.array([[0, 0], [BARB, BARB_T * 0.6], [BARB, BARB_T], [0, BARB_T]])   # x outward, z up: 0 at back -> 0.8 at 0.78 (45-55 deg)
    wedge = m3d.CrossSection([wedge_pts], m3d.FillRule.EvenOdd).extrude(ARM_L - 3.5).rotate([90, 0, 0])      # profile in XZ, extruded along -Y
    wedge = wedge.translate([PL_W / 2, -PL_H / 2 + 2.0 + 1.0 + ARM_L - 3.5 - 1.0, 0]) if side > 0 else wedge.mirror([1, 0, 0]).translate([-PL_W / 2, -PL_H / 2 + 2.0 + 1.0 + ARM_L - 3.5 - 1.0, 0])
    plaque = plaque + wedge
PLAQUE_PRINT = plaque
Mp = np.eye(4); Mp[:3, 0] = [1, 0, 0]; Mp[:3, 1] = [0, 0, 1]; Mp[:3, 2] = [0, -1, 0]
Mp[:3, 3] = [0, FACET_Y + PL_T + 0.0, PL_Z0 + PL_H / 2]
PLAQUE_W = plaque.transform(Mp[:3, :])
# ---------------------------------------------------------------- world placement of animals
HORSE_W = H.transform(MH[:3, :]); SADDLE_W = S_.transform(MH[:3, :]); CALF_W = C_.transform(MC[:3, :])
PINS = []
for i, p in enumerate(pin_list):
    PINS.append(dict(p, idx=i))
# ---------------------------------------------------------------- export
def save(name, mf):
    t = T(mf); t.export(f'{OUT}/{name}.stl'); return t
parts_world = dict(base=BASE, horse=HORSE_W, saddle=SADDLE_W, calf=CALF_W, fence=FENCE_W, sign=PLAQUE_W)
for k, v in parts_world.items():
    print('asm', k, round(v.volume(),1))
    if v.volume() > 0: save(f'ASM_{k}', v)
prints = dict(horse=H.translate([0, 0, -CUT_H]), saddle=S_, calf=C_.translate([0, 0, -CUT_C]), base=BASE, fence=FENCE_PRINT, sign=PLAQUE_PRINT)
for k, v in prints.items():
    print('part', k, 'vol', round(v.volume(), 1), 'status', v.status())
    if v.volume() <= 0: continue
    t = save(f'PRINT_{k}', v)
    report.setdefault('parts', {})[k] = dict(watertight=bool(t.is_watertight), volume_cm3=round(t.volume / 1000, 2), bbox=np.round(t.extents, 1).tolist(),
                                            genus=int(v.genus()), status=str(v.status()))
pin_solids = {}; from collections import Counter
cnt = Counter(f"pin_{p['part']}_d{p['dia']}_L{p['length']}" for p in pin_list)
for p in pin_list:
    key = f"pin_{p['part']}_d{p['dia']}_L{p['length']}"
    pin_solids[f'{key}_x{cnt[key]}'] = pin_solid(p['dia'], p['length'])
for k, v in pin_solids.items():
    save(f'PRINT_{k}', v.rotate([90, 0, 0]))          # lying, flat side down
report['pins'] = pin_list
# assembled interference (should be ~0 except designed crush-rib/pin overlaps)
inter = {}
names = list(parts_world)
for i in range(len(names)):
    for j in range(i + 1, len(names)):
        v = (parts_world[names[i]] ^ parts_world[names[j]]).volume()
        inter[f'{names[i]}~{names[j]}'] = round(v, 3)
report['assembled_overlap_mm3'] = inter
# extra numbers for the report
report['horse_cog_xy'] = np.round(T(HORSE_W).center_mass[:2], 2).tolist()
report['calf_cog_xy'] = np.round(T(CALF_W).center_mass[:2], 2).tolist()
report['horse_contacts_w'] = np.round(horse_contacts_w, 2).tolist(); report['calf_contacts_w'] = np.round(calf_contacts_w, 2).tolist()
report['calf_cloud_xy_w'] = np.round(to_world(MC, [cog_c[:2]])[0], 2).tolist()
report['fence'] = dict(post=round(POST, 2), height=round(POST_H, 1), span=round(SPAN, 1), rail_h=round(RAIL_H, 2), rail_t=round(RAIL_T, 2), tenon=TEN)
json.dump(report, open(f'{OUT}/build_report.json', 'w'), indent=1, default=str)
print(json.dumps({k: report[k] for k in ['parts', 'assembled_overlap_mm3', 'sign', 'saddle_pins', 'calf_cloud']}, indent=1, default=str))

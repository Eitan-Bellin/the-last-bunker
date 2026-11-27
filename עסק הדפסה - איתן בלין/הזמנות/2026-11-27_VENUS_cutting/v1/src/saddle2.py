"""Parametric western saddle on the posed horse (mm). Surface patches are found by ray casting from the barrel axis
to the skin, offset by GAP, and extruded; hard parts (swell, horn, cantle, stirrups) are overlapped primitives.
All pieces are written as one mesh and fused by robust_solid.py.  Real sizes (cm) / 14 -> mm."""
import numpy as np, trimesh, sys
POSED, S, OUT = sys.argv[1], float(sys.argv[2]), sys.argv[3]
GAP = 0.20
cm = lambda c: c * 10 / 14
rest = np.load('/tmp/claude-0/work/body_rest.npz'); R = rest['v']; F = rest['f']
Pz = np.load(POSED + '/horse_body.npz'); P = Pz['v'] * S
body = trimesh.Trimesh(P, Pz['f'], process=False)
ray = trimesh.ray.ray_triangle.RayMeshIntersector(body)

def top_idx(y0):
    s = (np.abs(R[:, 0]) < 0.15) & (np.abs(R[:, 1] - y0) < 0.05) & (R[:, 2] > 1.4)
    i = np.where(s)[0]; return i[np.argmax(R[i, 2])]
U = np.linspace(-0.75, 0.32, 40)
T = np.array([P[top_idx(u)] for u in U])
# smooth the topline
from scipy.ndimage import gaussian_filter1d
T = gaussian_filter1d(T, 1.5, axis=0)
def frame(u):
    t = np.array([np.interp(u, U, T[:, k]) for k in range(3)])
    t2 = np.array([np.interp(u + 0.02, U, T[:, k]) for k in range(3)])
    tan = (t - t2); tan /= np.linalg.norm(tan)          # toward the head
    up = np.array([0, 0, 1.0]); up = up - tan * up.dot(tan); up /= np.linalg.norm(up)
    lat = np.cross(tan, up)
    return t, tan, up, lat
RAD = 0.36 * S
def skin(u, phi):
    t, tan, up, lat = frame(u)
    c = t - up * RAD
    d = np.cos(phi) * up + np.sin(phi) * lat
    loc, ir, it = ray.intersects_location([c], [d], multiple_hits=True)
    if len(loc) == 0:
        return None, None
    k = np.argmax(np.linalg.norm(loc - c, axis=1))
    n = body.face_normals[it[k]]
    if n.dot(d) < 0: n = -n
    return loc[k], n

def patch(u0, u1, phimax_fn, inner, outer, nu=36, nphi=40, name=''):
    """thick shell between offsets inner..outer (mm) over u in [u0,u1], phi in [-phimax(u), phimax(u)]"""
    us = np.linspace(u0, u1, nu)
    grid_i, grid_o = [], []
    for u in us:
        pm = phimax_fn(u)
        row_i, row_o = [], []
        for ph in np.linspace(pm[0], pm[1], nphi):
            p, n = skin(u, ph)
            if p is None:
                p, n = row_i[-1] - (row_i[-1] - row_i[-1]), np.array([0, 0, 1.0])
            row_i.append(p + n * inner); row_o.append(p + n * outer)
        grid_i.append(row_i); grid_o.append(row_o)
    gi, go = np.array(grid_i), np.array(grid_o)
    # build closed box-topology mesh
    V = np.vstack([gi.reshape(-1, 3), go.reshape(-1, 3)]); off = gi.shape[0] * gi.shape[1]
    idx = lambda a, b: a * nphi + b
    Fs = []
    for a in range(nu - 1):
        for b in range(nphi - 1):
            q = [idx(a, b), idx(a + 1, b), idx(a + 1, b + 1), idx(a, b + 1)]
            Fs += [[q[0], q[2], q[1]], [q[0], q[3], q[2]]]                       # inner (facing skin)
            Fs += [[q[0] + off, q[1] + off, q[2] + off], [q[0] + off, q[2] + off, q[3] + off]]
    def side(seq):
        for (p0, p1) in zip(seq[:-1], seq[1:]):
            Fs.append([p0, p1, p1 + off]); Fs.append([p0, p1 + off, p0 + off])
    side([idx(a, 0) for a in range(nu)][::-1]); side([idx(a, nphi - 1) for a in range(nu)])
    side([idx(0, b) for b in range(nphi)]); side([idx(nu - 1, b) for b in range(nphi)][::-1])
    m = trimesh.Trimesh(V, np.array(Fs), process=True)
    return m

def rounded(pmax, u0, u1, rc_u, rc_phi):
    def f(u):
        d = min(u - u0, u1 - u)
        if d >= rc_u: return (-pmax, pmax)
        x = 1 - d / rc_u
        pm = pmax - rc_phi * (1 - np.sqrt(max(0, 1 - x * x)))
        return (-pm, pm)
    return f
D = np.radians
parts = []
parts.append(patch(-0.70, 0.27, rounded(D(66), -0.70, 0.27, 0.10, D(18)), GAP, GAP + 1.0))              # Navajo pad
parts.append(patch(-0.62, 0.19, rounded(D(58), -0.62, 0.19, 0.12, D(22)), GAP + 0.8, GAP + 2.8))        # skirt
parts.append(patch(-0.50, 0.04, rounded(D(24), -0.50, 0.04, 0.05, D(8)), GAP + 2.6, GAP + 4.2, nphi=24))  # seat
for sgn in (1, -1):                                                                                   # fenders
    lo, hi = (D(40), D(108)) if sgn > 0 else (-D(108), -D(40))
    parts.append(patch(-0.34, -0.15, lambda u, lo=lo, hi=hi: (lo, hi), GAP + 1.8, GAP + 3.0, nu=14, nphi=30))
# swell, horn, cantle in the local frame
def place(m, u, lift, fwd=0.0, tilt_deg=0.0):
    t, tan, up, lat = frame(u)
    M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2] = lat, tan, up; M[:3, 3] = t + up * lift + tan * fwd
    if tilt_deg:
        m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(tilt_deg), [1, 0, 0]))
    m.apply_transform(M); return m
sw = trimesh.creation.icosphere(4); sw.apply_scale([cm(17), cm(9), cm(8)]); parts.append(place(sw, -0.47, GAP + 3.0))
hn = trimesh.creation.cylinder(radius=cm(2.6), height=cm(10), sections=32); parts.append(place(hn, -0.47, GAP + 3.0 + cm(10) / 2 + cm(3), fwd=cm(2)))
hc = trimesh.creation.cylinder(radius=cm(4.6), height=cm(2.2), sections=40); parts.append(place(hc, -0.47, GAP + 3.0 + cm(13.5), fwd=cm(2.6)))
ct = trimesh.creation.icosphere(4); ct.apply_scale([cm(19), cm(3.4), cm(10)]); parts.append(place(ct, 0.02, GAP + 4.0, tilt_deg=-18))
# stirrups at fender bottoms: box stirrup ring, plane = (tan, down), tread horizontal
for sgn in (1, -1):
    p, n = skin(-0.245, sgn * D(106))
    t, tan, up, lat = frame(-0.245)
    W, H, Tb, Dd = cm(12), cm(14), cm(2.4), cm(6)
    ob = trimesh.creation.box([Dd, W, H]); ib = trimesh.creation.box([Dd * 3, W - 2 * Tb, H - 2 * Tb])
    ring = ob.difference(ib)
    side_out = n / np.linalg.norm(n)
    M = np.eye(4); M[:3, 0] = side_out; M[:3, 1] = tan; M[:3, 2] = np.cross(side_out, tan)
    if M[2, 2] < 0: M[:3, 2] = -M[:3, 2]
    M[:3, 3] = p + side_out * (GAP + 2.4 + Dd / 2 - 1.2) - M[:3, 2] * (H / 2 - 2.5)
    ring.apply_transform(M); parts.append(ring)
m = trimesh.util.concatenate(parts)
np.savez_compressed(OUT, v=m.vertices, f=m.faces)
print('saddle parts', len(parts), 'tris', len(m.faces), m.bounds.round(1).tolist())

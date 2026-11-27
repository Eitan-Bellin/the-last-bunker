"""Bridle relief (one-ear style headstall, curb bit) mapped from rest head surface onto the posed head.
Output: closed tube meshes in MODEL UNITS (posed, seated) -> fed into robust_solid together with the horse."""
import numpy as np, trimesh, sys
POSED, S, OUT = sys.argv[1], float(sys.argv[2]), sys.argv[3]
rest = np.load('/tmp/claude-0/work/body_rest.npz'); R, F = rest['v'], rest['f']
P = np.load(POSED + '/horse_body.npz')['v']
rm = trimesh.Trimesh(R, F, process=False)
pm = trimesh.Trimesh(P, F, process=False)
W, Hh = 1.3 / S, 0.95 / S          # strap width, thickness (model units); centre 0.25 mm above skin -> ~0.7 mm relief
LIFT = 0.25 / S
def path(ctrl, step=0.006):
    ctrl = np.array(ctrl, float); pts = [ctrl[0]]
    for a, b in zip(ctrl[:-1], ctrl[1:]):
        n = max(2, int(np.linalg.norm(b - a) / step))
        pts += [a + (b - a) * t for t in np.linspace(0, 1, n)[1:]]
    pts = np.array(pts)
    cp, dist, tri = trimesh.proximity.closest_point(rm, pts)
    bc = trimesh.triangles.points_to_barycentric(rm.triangles[tri], cp)
    pp = (pm.triangles[tri] * bc[:, :, None]).sum(1)
    nn = pm.face_normals[tri]
    from scipy.ndimage import gaussian_filter1d
    pp = gaussian_filter1d(pp, 2, axis=0); nn = gaussian_filter1d(nn, 2, axis=0)
    nn /= np.linalg.norm(nn, axis=1)[:, None]
    return pp, nn
def strap(pp, nn):
    """rectangular strap swept along pp, flat side on the skin (normal nn)"""
    V, Fs = [], []
    for i in range(len(pp)):
        t = pp[min(i + 1, len(pp) - 1)] - pp[max(i - 1, 0)]; t /= np.linalg.norm(t)
        n = nn[i] - t * nn[i].dot(t); n /= np.linalg.norm(n); b = np.cross(t, n)
        c = pp[i] + n * LIFT
        for (u, v) in [(-W / 2, -Hh / 2), (W / 2, -Hh / 2), (W / 2, Hh / 2), (-W / 2, Hh / 2)]:
            V.append(c + b * u + n * v)
    V = np.array(V); n = len(pp)
    for i in range(n - 1):
        for k in range(4):
            a, b2 = i * 4 + k, i * 4 + (k + 1) % 4
            Fs += [[a, b2, b2 + 4], [a, b2 + 4, a + 4]]
    Fs += [[0, 2, 1], [0, 3, 2], [(n - 1) * 4, (n - 1) * 4 + 1, (n - 1) * 4 + 2], [(n - 1) * 4, (n - 1) * 4 + 2, (n - 1) * 4 + 3]]
    m = trimesh.Trimesh(V, np.array(Fs), process=True); trimesh.repair.fix_normals(m); return m
parts = []
for s in (1, -1):   # cheek pieces: behind the ear base, down the cheek, to the mouth corner (bit)
    pp, nn = path([(s * 0.075, -1.355, 2.215), (s * 0.115, -1.40, 2.13), (s * 0.135, -1.50, 2.03), (s * 0.12, -1.62, 1.93), (s * 0.085, -1.735, 1.84)])
    parts.append(strap(pp, nn))
    # curb bit ring + short shank at the mouth corner
    end = pp[-1] + nn[-1] * LIFT; t = pp[-1] - pp[-4]; t /= np.linalg.norm(t)
    ring = trimesh.creation.annulus(r_min=0.75 / S, r_max=1.6 / S, height=0.9 / S, sections=32)
    z = nn[-1]; x = np.cross([0, 0, 1], z); x = x / np.linalg.norm(x) if np.linalg.norm(x) > 1e-6 else np.array([1, 0, 0]); y = np.cross(z, x)
    M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = x, y, z, end
    ring.apply_transform(M); parts.append(ring)
    sh = trimesh.creation.box([0.9 / S, 0.9 / S, 3.2 / S])
    M2 = np.eye(4); M2[:3, 0], M2[:3, 1], M2[:3, 2] = z, np.cross(z, [0, 0, 1]) / max(1e-6, np.linalg.norm(np.cross(z, [0, 0, 1]))), [0, 0, 1]
    M2[:3, 2] = np.cross(M2[:3, 0], M2[:3, 1]); M2[:3, 3] = end - np.array([0, 0, 1]) * 2.0 / S
    sh.apply_transform(M2); parts.append(sh)
pp, nn = path([(0.075, -1.355, 2.215), (0.0, -1.345, 2.245), (-0.075, -1.355, 2.215)]); parts.append(strap(pp, nn))   # crown
pp, nn = path([(0.085, -1.735, 1.84), (0.0, -1.70, 1.765), (-0.085, -1.735, 1.84)]); parts.append(strap(pp, nn))      # curb strap
m = trimesh.util.concatenate(parts)
np.savez_compressed(OUT, v=m.vertices, f=m.faces); print('bridle parts', len(parts), 'tris', len(m.faces))

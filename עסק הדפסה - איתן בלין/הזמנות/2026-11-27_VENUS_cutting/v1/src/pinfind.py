"""For each ground contact: best vertical pin axis (x,y) and max depth such that a disc of (hole radius + wall) stays
inside the solid at every slice from the cut plane up. Slices with shapely (exact polygons)."""
import numpy as np, trimesh, json
from shapely.geometry import Point
def slices(m, z0, z1, dz):
    zs = np.arange(z0, z1, dz)
    secs = m.section_multiplane(plane_origin=[0, 0, 0], plane_normal=[0, 0, 1], heights=zs)
    out = []
    for z, s in zip(zs, secs):
        out.append((z, s.polygons_full if s is not None else []))
    return out
def best_pin(m, contact_xy, cut, r_need, zmax=9.0, search=3.5, step=0.25):
    sl = slices(m, cut + 0.1, cut + zmax, 0.3)
    best = (0, None)
    cx, cy = contact_xy
    for x in np.arange(cx - search, cx + search + 1e-6, step):
        for y in np.arange(cy - search, cy + search + 1e-6, step):
            disc = Point(x, y).buffer(r_need, 24)
            depth = 0
            for z, polys in sl:
                if any(p.contains(disc) for p in polys):
                    depth = z - cut
                else:
                    break
            if depth > best[0] + 1e-6:
                best = (depth, (float(x), float(y)))
    return best
if __name__ == '__main__':
    import sys
    L = json.load(open('layout_final.json')); K, KC = L['K'], L['KC']
    for name, sol, f in [('horse', 'horse_solid.npz', K), ('calf', 'calf_solid.npz', K * KC)]:
        z = np.load(sol); m = trimesh.Trimesh(z['v'] * f, z['f'], process=False)
        lo = m.slice_plane([0, 0, 12], [0, 0, -1])            # only the low part
        cut = float(sys.argv[1]) if len(sys.argv) > 1 else 1.5
        sec = lo.section(plane_origin=[0, 0, cut + 0.01], plane_normal=[0, 0, 1]); p2, T = sec.to_2D()
        # cluster sole polygons into contacts (merge pieces closer than 4 mm)
        polys = [trimesh.transform_points(np.c_[np.array(p.exterior.coords), np.zeros(len(p.exterior.coords))], T)[:, :2] for p in p2.polygons_full]
        cents = [p.mean(0) for p in polys]
        groups = []
        for c in cents:
            for g in groups:
                if np.linalg.norm(g[0] - c) < 6: break
            else:
                groups.append([c])
        for g in groups:
            for dia, r_need in ((2.5, 1.45 + 0.9), (2.0, 1.2 + 0.9), (1.8, 1.1 + 0.85)):
                d, xy = best_pin(lo, g[0], cut, r_need)
                if d >= 3.0:
                    break
            print(name, 'contact', np.round(g[0], 1), 'pin dia', dia, 'depth %.1f' % d, 'axis', None if xy is None else np.round(xy, 2))

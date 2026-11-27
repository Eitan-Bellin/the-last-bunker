"""Overhang / island analysis per printed part (skill method): slice every layer (trimesh), shapely polygons,
region of layer i not resting on layer i-1 grown by layer_h*tan(45deg) = unsupported; polygons with no overlap = islands.
Writes print_analysis.json."""
import numpy as np, trimesh, json, sys, glob, os
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
D = sys.argv[1]; out = sys.argv[2]
LAYER = {'horse': 0.12, 'calf': 0.12, 'saddle': 0.12, 'sign': 0.12, 'base': 0.16, 'fence': 0.16, 'pin': 0.12}
def polys_of(path2d):
    if path2d is None: return MultiPolygon()
    ps = [p.buffer(0) for p in path2d.polygons_full]
    return unary_union(ps) if ps else MultiPolygon()
res = {}
for f in sorted(glob.glob(f'{D}/PRINT_*.stl')):
    name = os.path.basename(f)[6:-4]; kind = 'pin' if name.startswith('pin') else name
    h = LAYER[kind]
    m = trimesh.load(f); z0, z1 = m.bounds[:, 2]
    zs = np.arange(z0 + h / 2, z1, h)
    secs = m.section_multiplane(plane_origin=[0, 0, 0], plane_normal=[0, 0, 1], heights=zs)
    prev = None; tot = 0.0; islands = []; per_layer = []; clusters = []
    for z, s in zip(zs, secs):
        P = polys_of(s)
        if prev is not None and not P.is_empty:
            sup = prev.buffer(h * 1.0)                      # 45 deg self-supporting
            un = P.difference(sup)
            a = un.area
            if a > 0.02:
                tot += a; per_layer.append((round(float(z), 2), round(a, 3)))
                for g in (un.geoms if hasattr(un, 'geoms') else [un]):
                    if g.area > 0.15:
                        clusters.append((float(z), g.area, g.centroid.x, g.centroid.y))
            for g in (P.geoms if hasattr(P, 'geoms') else [P]):
                if g.area > 0.05 and not g.intersects(prev):
                    islands.append(dict(z=round(float(z), 2), area=round(g.area, 2), xy=[round(g.centroid.x, 1), round(g.centroid.y, 1)]))
        prev = P if not P.is_empty else prev
    # group unsupported clusters spatially (10 mm cells) to name the zones
    zones = {}
    for z, a, x, y in clusters:
        key = (int(x // 10), int(y // 10))
        zz = zones.setdefault(key, dict(area=0, zmin=99, zmax=0, x=x, y=y))
        zz['area'] += a; zz['zmin'] = min(zz['zmin'], z); zz['zmax'] = max(zz['zmax'], z)
    zl = sorted([dict(xy=[round(v['x'], 1), round(v['y'], 1)], area_mm2=round(v['area'], 1), z=[round(v['zmin'], 1), round(v['zmax'], 1)]) for v in zones.values()], key=lambda d: -d['area_mm2'])
    res[name] = dict(layer_h=h, layers=len(zs), height_mm=round(z1 - z0, 2), unsupported_area_mm2=round(tot, 1),
                     layers_with_overhang=len(per_layer), islands=islands[:40], n_islands=len(islands), zones=zl[:25],
                     needs_support=bool(tot > 5 or len(islands) > 0))
    print(f"{name:32s} layers {len(zs):4d}  unsupported {tot:8.1f} mm2  islands {len(islands):3d}  zones {len(zl)}")
json.dump(res, open(out, 'w'), indent=1)

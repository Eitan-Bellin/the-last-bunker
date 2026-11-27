"""Robust solidification immune to self-intersections / open shells:
surface rasterisation -> 1-voxel dilation -> exterior flood fill -> solid = not exterior -> gaussian -> marching cubes
usage: robust_solid.py out.npz voxel_mm level mm_per_unit in1.npz [in2.npz ...]   (inputs in model units, posed & seated)"""
import numpy as np, sys, time
from scipy import ndimage
from skimage import measure
out, h, level, S = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
t0 = time.time()
V, F = [], []
off = 0
for f in sys.argv[5:]:
    z = np.load(f)
    import trimesh
    tm = trimesh.Trimesh(z['v'] * S, z['f'], process=True)
    nb0 = len(trimesh.grouping.group_rows(tm.edges_sorted, require_count=1))
    trimesh.repair.fill_holes(tm)
    nb1 = len(trimesh.grouping.group_rows(tm.edges_sorted, require_count=1))
    print(f.split('/')[-1], 'boundary edges', nb0, '->', nb1)
    V.append(tm.vertices); F.append(tm.faces + off); off += len(tm.vertices)
V = np.vstack(V); F = np.vstack(F)
lo = V.min(0) - 3 * h; hi = V.max(0) + 3 * h
shape = np.ceil((hi - lo) / h).astype(int) + 1
occ = np.zeros(shape, bool)
A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
L = np.max([np.linalg.norm(A - B, axis=1), np.linalg.norm(B - C, axis=1), np.linalg.norm(C - A, axis=1)], axis=0)
N = np.maximum(1, np.ceil(L / (0.5 * h)).astype(int))
for n in np.unique(N):
    sel = N == n
    i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing='ij'); m = (i + j) <= n
    u = (i[m] / n)[None, :, None]; w = (j[m] / n)[None, :, None]
    P = A[sel][:, None] * (1 - u - w) + B[sel][:, None] * u + C[sel][:, None] * w
    idx = np.rint((P.reshape(-1, 3) - lo) / h).astype(int)
    occ[idx[:, 0], idx[:, 1], idx[:, 2]] = True
occ = ndimage.binary_dilation(occ, iterations=1)
lab, nl = ndimage.label(~occ)
ext = lab == lab[0, 0, 0]
del lab
solid = ~ext
print('grid', shape, 'solid voxels', solid.sum(), 'time', round(time.time() - t0, 1))
g = ndimage.gaussian_filter(solid.astype(np.float32), 0.8)
del solid, ext, occ
verts, faces, _, _ = measure.marching_cubes(g, level=level, spacing=(h, h, h))
verts += lo
print('mc tris', len(faces), 'time', round(time.time() - t0, 1))
np.savez_compressed(out, v=verts, f=faces[:, ::-1] if False else faces)

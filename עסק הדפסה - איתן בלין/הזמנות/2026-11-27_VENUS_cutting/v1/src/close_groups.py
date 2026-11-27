import bpy, bmesh, numpy as np, glob, sys, os
a=sys.argv[sys.argv.index('--')+1:]; ind, outd = a[0], a[1]; os.makedirs(outd, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
for f in sorted(glob.glob(ind+'/*.npz')):
    z=np.load(f); me=bpy.data.meshes.new('m'); me.from_pydata(z['v'].tolist(),[],z['f'].tolist()); me.update()
    bm=bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.holes_fill(bm, edges=bm.edges, sides=0)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    nb=sum(1 for e in bm.edges if e.is_boundary)
    V=np.array([v.co[:] for v in bm.verts]); bm.verts.index_update()
    Fc=np.array([[v.index for v in fc.verts] for fc in bm.faces])
    np.savez_compressed(outd+'/'+os.path.basename(f), v=V, f=Fc); print(os.path.basename(f),'open edges left',nb)

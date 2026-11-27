"""npz groups (posed, seated, model units) -> one watertight solid in mm via voxel remesh. args: indir scale_mm_per_unit voxel_mm target_faces out.stl [rotZdeg]"""
import bpy, bmesh, sys, glob, numpy as np, math
a=sys.argv[sys.argv.index('--')+1:]
ind, S, vox, tgt, out = a[0], float(a[1]), float(a[2]), int(a[3]), a[4]
bpy.ops.wm.read_factory_settings(use_empty=True)
objs=[]
for f in sorted(glob.glob(ind+'/*.npz')):
    z=np.load(f); v=z['v']*S; fc=z['f']
    me=bpy.data.meshes.new('m'); me.from_pydata(v.tolist(),[],fc.tolist()); me.update()
    import bmesh
    bm=bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.holes_fill(bm, edges=bm.edges, sides=0)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bnd=sum(1 for e in bm.edges if e.is_boundary); print('closed',f.split('/')[-1],'boundary left',bnd)
    bm.to_mesh(me); bm.free()
    o=bpy.data.objects.new('o',me); bpy.context.scene.collection.objects.link(o); objs.append(o)
# split every object into loose parts; parts still open after hole filling are voxel-closed on their own
parts=[]
for o in objs:
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.separate(type='LOOSE'); bpy.ops.object.mode_set(mode='OBJECT')
    parts += list(bpy.context.selected_objects)
nfix=0
for p in parts:
    bm=bmesh.new(); bm.from_mesh(p.data)
    bad=sum(1 for e in bm.edges if not e.is_manifold); bm.free()
    if bad:
        nfix+=1
        r=p.modifiers.new('r','REMESH'); r.mode='VOXEL'; r.voxel_size=vox*0.8
        bpy.context.view_layer.objects.active=p; bpy.ops.object.modifier_apply(modifier='r')
print('parts',len(parts),'self-closed',nfix)
objs=[p for p in bpy.data.objects if p.type=='MESH' and len(p.data.polygons)>0]
bpy.ops.object.select_all(action='DESELECT')
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active=objs[0]; bpy.ops.object.join()
o=bpy.context.view_layer.objects.active
r=o.modifiers.new('r','REMESH'); r.mode='VOXEL'; r.voxel_size=vox; r.adaptivity=0.0
bpy.ops.object.modifier_apply(modifier='r')
n=len(o.data.polygons); print('remesh faces',n)
if n>tgt:
    d=o.modifiers.new('d','DECIMATE'); d.ratio=tgt/n; bpy.ops.object.modifier_apply(modifier='d')
print('final faces',len(o.data.polygons))
o.data.calc_loop_triangles()
V=np.array([v.co[:] for v in o.data.vertices]); F=np.array([t.vertices[:] for t in o.data.loop_triangles])
np.savez_compressed(out, v=V, f=F); print('saved',out,V.min(0),V.max(0))

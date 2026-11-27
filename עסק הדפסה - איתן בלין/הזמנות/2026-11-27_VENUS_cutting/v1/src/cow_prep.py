import bpy, sys, numpy as np
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/tmp/claude-0/meshes/c_anim/scene.gltf')
keep=[o for o in bpy.data.objects if o.type=='MESH' and 'Horn' not in o.name]
for o in list(bpy.data.objects):
    if o.type=='MESH' and 'Horn' in o.name: bpy.data.objects.remove(o)
for o in keep:
    mw=o.matrix_world.copy(); o.parent=None; o.matrix_world=mw; o.data.transform(mw); o.matrix_world.identity()
import bmesh
for o in keep:
    bm=bmesh.new(); bm.from_mesh(o.data); n0=len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4); bm.to_mesh(o.data); print('weld',o.name,n0,'->',len(bm.verts)); bm.free()
for o in list(bpy.data.objects):
    if o.type=='EMPTY': bpy.data.objects.remove(o)
V=np.vstack([[v.co[:] for v in o.data.vertices] for o in keep]); print('bbox',V.min(0),V.max(0))
bpy.ops.wm.save_as_mainfile(filepath='/tmp/claude-0/work/cow_raw.blend')
for o in keep:
    m=o.data; m.calc_loop_triangles()
    np.savez_compressed(f'/tmp/claude-0/work/cow_raw/{o.name}.npz', v=np.array([v.co[:] for v in m.vertices]), f=np.array([t.vertices[:] for t in m.loop_triangles]))
    print(o.name, len(m.vertices))

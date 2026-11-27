import sys, numpy as np, pyvista as pv, trimesh
pv.OFF_SCREEN=True
d, out = sys.argv[1], sys.argv[2]; views = sys.argv[3].split(',') if len(sys.argv)>3 else ['front34','top','side']
COL={'base':'#C9A66B','horse':'#B5652B','saddle':'#4A2E1E','calf':'#222222','fence':'#7A5A3A','sign':'#2B2B2B'}
explode = float(sys.argv[4]) if len(sys.argv)>4 else 0
EXP={'horse':(0,0,40),'saddle':(0,0,75),'calf':(0,0,40),'fence':(0,40,30),'sign':(0,-35,0),'base':(0,0,0)}
ms={}
for k in COL:
    t=trimesh.load(f'{d}/ASM_{k}.stl'); v=t.vertices+np.array(EXP[k])*explode
    ms[k]=pv.PolyData(v,np.hstack([np.full((len(t.faces),1),3),t.faces]).ravel())
cams={'front34':((-0.35,-1,0.55)),'top':(0,-0.001,1),'side':(0,-1,0.12),'back34':(0.5,1,0.6),'left':(-1,-0.2,0.3),'right':(1,-0.3,0.35),'front':(0,-1,0.35)}
p=pv.Plotter(off_screen=True, shape=(1,len(views)), window_size=(1000*len(views),800))
for i,v in enumerate(views):
    p.subplot(0,i); p.set_background('#f4f1ea')
    for k,m in ms.items(): p.add_mesh(m,color=COL[k],smooth_shading=True,specular=0.25,specular_power=20)
    c=np.array([0,0,35+explode*25]); dv=np.array(cams[v],float); dv/=np.linalg.norm(dv)
    p.camera_position=[c+dv*420,c,(0,1,0) if v=='top' else (0,0,1)]; p.camera.view_angle=34 if not explode else 40
p.screenshot(out); print('saved',out)

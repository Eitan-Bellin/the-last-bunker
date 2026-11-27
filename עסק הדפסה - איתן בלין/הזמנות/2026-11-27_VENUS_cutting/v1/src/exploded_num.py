import numpy as np, trimesh, pyvista as pv, sys
pv.OFF_SCREEN=True; D=sys.argv[1]
COL={'base':'#C9A66B','horse':'#B5652B','saddle':'#4A2E1E','calf':'#222222','fence':'#7A5A3A','sign':'#2B2B2B'}
EXP={'horse':(0,0,55),'saddle':(0,0,105),'calf':(0,0,55),'fence':(0,45,45),'sign':(0,-45,0),'base':(0,0,0)}
STEP={'fence':'1 Fence: tenons into base','sign':'2 Sign: snap into front pocket','horse':'3 Horse: 4 pins, hooves into sockets','calf':'4 Calf: belly onto dust-cloud pin','saddle':'5 Saddle: keyed pins Ø2.5 front / Ø2.0 rear'}
p=pv.Plotter(off_screen=True,window_size=(1600,1100)); p.set_background('#f2f2ef')
for k,c in COL.items():
    t=trimesh.load(f'{D}/ASM_{k}.stl'); v=t.vertices+np.array(EXP[k])
    p.add_mesh(pv.PolyData(v,np.hstack([np.full((len(t.faces),1),3),t.faces]).ravel()),color=c,smooth_shading=True,specular=0.2)
    if k in STEP:
        cpos=v.mean(0)+np.array([0,0,(v[:,2].max()-v.mean(0)[2])+8])
        p.add_point_labels([cpos],[STEP[k]],font_size=20,point_size=1,shape_opacity=0.85,always_visible=True)
c=np.array([0,0,70]); dv=np.array([-0.35,-1,0.7]); dv/=np.linalg.norm(dv)
p.camera_position=[c+dv*520,c,(0,0,1)]; p.camera.view_angle=38
p.screenshot(f'{D}/images/exploded_steps.png'); print('ok')

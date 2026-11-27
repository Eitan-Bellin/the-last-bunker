import numpy as np, trimesh, pyvista as pv, json, sys
from PIL import Image, ImageDraw, ImageFont
pv.OFF_SCREEN=True
D=sys.argv[1]; REF=sys.argv[2]; OUT=sys.argv[3]
L=json.load(open('/tmp/claude-0/work/layout_final.json')); a=np.radians(L['psi_h'])
Rm=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]])
COL={'base':'#C9A66B','horse':'#B5652B','saddle':'#4A2E1E','calf':'#222222','fence':'#7A5A3A','sign':'#2B2B2B'}
ms={k:trimesh.load(f'{D}/ASM_{k}.stl') for k in COL}
hc=np.array([L['tx'],L['ty'],20+30])
VIEWS={ # name: (refs, camera dir in HORSE frame (x=left side, -y=forward), elevation, distance)
 'side_right':(['R1_side_sweep_KM.png','R7_side_drop_calf_HJ.png'],(-1,0.05),0.10,330),
 'front':(['R2_front_drop_KM.png','R5_front_drop_wide_KM.png'],(0,-1),0.12,330),
 '34_front_right':(['R4_34front_facing_calf_KM.png','R6_34_drop_bw_KM.png'],(-0.55,-0.83),0.12,340),
 '34_front_left':(['R8_34front_sweep_calf_NP.png','R3_34rear_drop_KM.png'],(0.6,-0.8),0.15,340)}
font=ImageFont.load_default()
for name,(refs,d,el,dist) in VIEWS.items():
    dv=Rm@np.array([d[0],d[1],0.0]); dv[2]=el; dv/=np.linalg.norm(dv)
    p=pv.Plotter(off_screen=True,window_size=(1000,650)); p.set_background('#e9e4da')
    for k,t in ms.items():
        p.add_mesh(pv.PolyData(t.vertices,np.hstack([np.full((len(t.faces),1),3),t.faces]).ravel()),color=COL[k],smooth_shading=True,specular=0.25)
    p.camera_position=[hc+dv*dist,hc,(0,0,1)]; p.camera.view_angle=30
    img=Image.fromarray(p.screenshot(return_img=True)); p.close()
    tiles=[Image.open(f'{REF}/{r}').convert('RGB') for r in refs]+[img]
    H=420; tiles=[t.resize((int(t.width*H/t.height),H)) for t in tiles]
    W=sum(t.width for t in tiles)+10*(len(tiles)-1); sheet=Image.new('RGB',(W,H+26),'white'); x=0
    dr=ImageDraw.Draw(sheet)
    for t,lab in zip(tiles,refs+['MODEL v1 (same viewpoint)']):
        sheet.paste(t,(x,26)); dr.text((x+4,6),lab,fill='black',font=font); x+=t.width+10
    sheet.save(f'{OUT}/compare_{name}.png'); print('saved',name)

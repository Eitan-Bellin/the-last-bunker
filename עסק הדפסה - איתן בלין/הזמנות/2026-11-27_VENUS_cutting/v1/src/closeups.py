import numpy as np, trimesh, pyvista as pv, json, sys
pv.OFF_SCREEN=True
D=sys.argv[1]
def pvm(t): return pv.PolyData(t.vertices, np.hstack([np.full((len(t.faces),1),3),t.faces]).ravel())
# 1) sign top view
s=trimesh.load(f'{D}/PRINT_sign.stl'); p=pv.Plotter(off_screen=True, window_size=(1400,420)); p.set_background('white')
p.add_mesh(pvm(s),color='#2B2B2B',smooth_shading=False,specular=0.6); p.view_xy(); p.camera.zoom(1.6)
p.add_light(pv.Light(position=(-60,-40,80),light_type='scene light',intensity=0.9))
p.screenshot(f'{D}/img_sign_top.png'); p.close()
# 2) section through the front-L hoof pin (assembled): base + horse + pin
r=json.load(open(f'{D}/build_report.json'))
H=trimesh.load(f'{D}/ASM_horse.stl'); Bm=trimesh.load(f'{D}/ASM_base.stl')
L=json.load(open('/tmp/claude-0/work/layout_final.json'))
a=np.radians(L['psi_h']); Rm=np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]])
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
pins=[p for p in r['pins'] if p['part']=='horse']
fig,axs=plt.subplots(1,len(pins),figsize=(4*len(pins),4.2))
for ax,p in zip(axs,pins):
    w=Rm@np.array(p['xy_h'])+[L['tx'],L['ty']]
    for m,c in ((Bm,'#C9A66B'),(H,'#B5652B')):
        sec=m.section(plane_origin=[w[0],w[1],0],plane_normal=[1,0,0])
        if sec is None: continue
        for e in sec.discrete:
            ax.plot(e[:,1]-w[1],e[:,2],c=c,lw=0.8)
    d=p['dia']; L_=p['length']
    ax.add_patch(plt.Rectangle((-d/2,23.0-6.0+0.3),d,L_,fc='#555',alpha=0.45))
    ax.set_xlim(-9,9); ax.set_ylim(14,36); ax.set_aspect('equal'); ax.set_title(f"hoof pin Ø{d} L{L_}",fontsize=9); ax.grid(lw=0.3)
plt.suptitle('Section X=const through each hoof pin: tan=base (socket+hole), brown=horse (hoof+hole), grey=pin',fontsize=9)
plt.tight_layout(); plt.savefig(f'{D}/img_section_hoof_pins.png',dpi=110)
print('ok')

import numpy as np, trimesh, pymeshlab, json, gzip, base64, sys
D=sys.argv[1]; out=sys.argv[2]
T={'base':160000,'horse':140000,'saddle':30000,'calf':70000,'fence':8000,'sign':12000}
COL={'base':'#C9A66B','horse':'#B5652B','saddle':'#4A2E1E','calf':'#232323','fence':'#7A5A3A','sign':'#2B2B2B'}
NAME={'base':'בסיס + ענן אבק','horse':'סוסה VENUS','saddle':'אוכף','calf':'עגל','fence':'גדר','sign':'שלט VENUS'}
EXP={'horse':[0,0,45],'saddle':[0,0,85],'calf':[0,0,45],'fence':[0,40,35],'sign':[0,-40,0],'base':[0,0,0]}
parts=[]
for k,t in T.items():
    m=trimesh.load(f'{D}/ASM_{k}.stl')
    if len(m.faces)>t:
        ms=pymeshlab.MeshSet(); ms.add_mesh(pymeshlab.Mesh(m.vertices,m.faces))
        ms.meshing_decimation_quadric_edge_collapse(targetfacenum=t,preservetopology=True,preservenormal=True,qualitythr=0.3)
        mm=ms.current_mesh(); v,f=mm.vertex_matrix(),mm.face_matrix()
    else: v,f=m.vertices,m.faces
    lo=v.min(0); hi=v.max(0); q=np.round((v-lo)/(hi-lo)*65535).astype('<u2')
    parts.append(dict(id=k,name=NAME[k],color=COL[k],lo=lo.tolist(),hi=hi.tolist(),explode=EXP[k],
                      v=base64.b64encode(q.tobytes()).decode(),f=base64.b64encode(f.astype('<u4').tobytes()).decode(),nv=len(v),nf=len(f)))
    print(k,len(f))
blob=base64.b64encode(gzip.compress(json.dumps(parts).encode(),9)).decode()
open(out,'w').write(blob); print('blob MB',round(len(blob)/1e6,2))

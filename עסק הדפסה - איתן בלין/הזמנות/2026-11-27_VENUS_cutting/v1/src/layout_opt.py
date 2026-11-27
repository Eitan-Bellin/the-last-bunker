import numpy as np, json, sys
from scipy.optimize import minimize
from scipy.spatial import cKDTree
rng=np.random.default_rng(2)
A,B=float(sys.argv[1]),float(sys.argv[2]); S=56.86988171064605
K=float(sys.argv[3]) if len(sys.argv)>3 else 1.0; AMAX=float(sys.argv[4]) if len(sys.argv)>4 else 75
KC=float(sys.argv[5]) if len(sys.argv)>5 else 1.0
def sub(n,k): v=np.load(n)['v']; return v[rng.choice(len(v),min(k,len(v)),replace=False)]
H=np.vstack([sub('horse_solid.npz',4000),sub('saddle_solid.npz',800)]); C=sub('calf_solid.npz',3000); H=H*K; C=C*K*KC
he=np.load('posed_v7/horse_eyes.npz')['v'].mean(0)*S; ce=np.load('cposed_v3/Cattle_Eyes_Cattle_Pupil_0.npz')['v'].mean(0)*50.0; he=he*K; ce=ce*K*KC; D0,D1=float(sys.argv[6])*K if len(sys.argv)>6 else 62*K,83*K
def Rz(a): c,s=np.cos(a),np.sin(a); return np.array([[c,-s,0],[s,c,0],[0,0,1]])
def build(x):
    ph,tx,ty,al,d,pc=x; Rh=Rz(np.radians(ph)); Hw=H@Rh.T+[tx,ty,0]; eh=Rh@he+[tx,ty,0]; lh=Rh@[np.sin(np.radians(-8.7)),-np.cos(np.radians(-8.7)),0]
    tgt=eh+Rz(np.radians(al))@lh*d; Rc=Rz(np.radians(pc)); ec=Rc@ce; tc=tgt-ec; tc[2]=0; Cw=C@Rc.T+tc
    ecw=ec+tc; lc=Rc@[1,0,0]; th=eh-ecw; th[2]=0; th/=np.linalg.norm(th)
    look=np.degrees(np.arccos(np.clip(lc@th,-1,1)))
    return Hw,Cw,look,tc
def marg(P): return ((1-np.sqrt((P[:,0]/A)**2+(P[:,1]/B)**2))*min(A,B)).min()
SC0=14/K; FLn=1200/SC0+10; FWn=150/SC0+2
def fence_pts(th, inset=4.0):
    p=np.array([A*np.cos(th),B*np.sin(th)]); t=np.array([-A*np.sin(th),B*np.cos(th)]); t/=np.linalg.norm(t); n=np.array([t[1],-t[0]])
    if n@p<0: n=-n
    # push inward until both ends are inside with 'inset'
    for k in range(60):
        c=p-n*(inset+FWn/2+k*0.5); pts=np.array([c+t*u+n*w for u in np.linspace(-FLn/2,FLn/2,30) for w in (-FWn/2,0,FWn/2)])
        if marg(np.c_[pts,np.zeros(len(pts))])>=inset: return pts,c,t
    return pts,c,t
FENCE_TH=[np.radians(a) for a in (50,60,120,130)]
FP={th:fence_pts(th) for th in FENCE_TH}
def obj(x):
    Hw,Cw,look,_=build(x)
    allxy=np.vstack([Hw,Cw])[:,:2]; tr=cKDTree(allxy[::2])
    fclear=max(tr.query(FP[th][0])[0].min() for th in FENCE_TH)
    low=np.vstack([Hw[Hw[:,2]<15],Cw[Cw[:,2]<15]]); up=np.vstack([Hw[Hw[:,2]>=15],Cw[Cw[:,2]>=15]])
    m=min(marg(low)-6, marg(up)-3); gap=cKDTree(Hw[::3]).query(Cw[::3])[0].min()
    pen=max(0,look-25)*2+max(0,3-gap)*5+max(0,D0-x[4])*2+max(0,x[4]-D1)*2+max(0,abs(x[3])-AMAX)*3+max(0,4-fclear)*3
    return -m+pen
best=(1e9,None); seeds=[]
for i in range(6000):
    x=[rng.uniform(-180,180),rng.uniform(-50,50),rng.uniform(-25,25),rng.uniform(-AMAX,AMAX),rng.uniform(D0,D1),rng.uniform(-180,180)]
    seeds.append((obj(x),x))
seeds.sort(key=lambda s:s[0])
for f0,x0 in seeds[:25]:
    r=minimize(obj,x0,method='Nelder-Mead',options=dict(maxfev=1500,xatol=0.1,fatol=0.01))
    if r.fun<best[0]: best=(r.fun,r.x)
x=best[1]; Hw,Cw,look,tc=build(x)
print('A,B',A,B,'best margin',round(-best[0],2),'params',np.round(x,1).tolist(),'look',round(look,1),'margins',round(marg(Hw),1),round(marg(Cw),1))
low=np.vstack([Hw[Hw[:,2]<15],Cw[Cw[:,2]<15]]); print('ground footprint margin',round(marg(low),1),'upper overhang',round(-marg(np.vstack([Hw,Cw])),1))
json.dump(dict(KC=KC,K=K,A=A,B=B,psi_h=x[0],tx=x[1],ty=x[2],alpha=x[3],d=x[4],psi_c=x[5],tc=tc.tolist(),margin=-best[0]),open(f'layout_{int(A*2)}x{int(B*2)}_k{K:.3f}_kc{KC:.3f}.json','w'),indent=1)
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig,ax=plt.subplots(figsize=(10,7)); t=np.linspace(0,2*np.pi,200); ax.plot(A*np.cos(t),B*np.sin(t),'k')
ax.scatter(Hw[:,0],Hw[:,1],s=1,c=np.where(Hw[:,2]<15,'red','sienna')); ax.scatter(Cw[:,0],Cw[:,1],s=1,c=np.where(Cw[:,2]<15,'blue','gray'))
ax.set_aspect('equal'); ax.grid(); plt.savefig('layout_best.png',dpi=70)
allxy=np.vstack([Hw,Cw])[:,:2]; tr=cKDTree(allxy)
fs=[(tr.query(FP[th][0])[0].min(), np.degrees(th), FP[th][1].tolist(), FP[th][2].tolist()) for th in FENCE_TH]
for f in fs: print(' fence th',round(f[1]),'clear',round(f[0],1),'centre',np.round(f[2],1))
bf=max(fs,key=lambda f:f[0])
L=json.load(open(f'layout_{int(A*2)}x{int(B*2)}_k{K:.3f}_kc{KC:.3f}.json')); L.update(fence=dict(clear=bf[0],theta=bf[1],centre=bf[2],tangent=bf[3],length=FLn,depth=FWn),scale=14/K)
json.dump(L,open('layout_final.json','w'),indent=1); print('saved layout_final.json scale 1:%.2f'%(14/K))

# 几何小工具：三角网格 = dict(co, tri, W(nv×nb), col, uv)
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
PART_TW=re_tw=None
BONES=['pelvis','spine_01','spine_02','spine_03','spine_04','spine_05','neck_01','neck_02','head']
PAR={'pelvis':None,'spine_01':'pelvis','spine_02':'spine_01','spine_03':'spine_02','spine_04':'spine_03','spine_05':'spine_04','neck_01':'spine_05','neck_02':'neck_01','head':'neck_02'}
for s in 'lr':
    ch=[('clavicle','spine_05'),('upperarm','clavicle'),('lowerarm','upperarm'),('hand','lowerarm'),('thigh','pelvis'),('calf','thigh'),('foot','calf'),('ball','foot')]
    for a,p in ch: BONES.append(f'{a}_{s}'); PAR[f'{a}_{s}']=p if p in('spine_05','pelvis') else f'{p}_{s}'
    for f in ('thumb','index','middle','ring','pinky'):
        p=f'hand_{s}'
        for k in '123': b=f'{f}_0{k}_{s}'; BONES.append(b); PAR[b]=p; p=b
    for b in (f'eye_{s}',f'lid_{s}'): BONES.append(b); PAR[b]='head'
NTAIL,NSK=12,16
for i in range(NTAIL): BONES.append(f'tail_{i:02d}'); PAR[f'tail_{i:02d}']='pelvis' if i==0 else f'tail_{i-1:02d}'
for i in range(NSK): BONES.append(f'skirt_{i:02d}'); PAR[f'skirt_{i:02d}']='pelvis'
HAIRC=['bl','bc','br','fl','fr']
for c in HAIRC:
    for i in range(3): b=f'hair_{c}_{i}'; BONES.append(b); PAR[b]=('spine_05' if i==0 else f'hair_{c}_{i-1}')
BI={b:i for i,b in enumerate(BONES)}; NB=len(BONES)
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def tn(co,tri): return np.cross(co[tri[:,1]]-co[tri[:,0]],co[tri[:,2]]-co[tri[:,0]])
def vnorm(co,tri,merge=True):
    n=tn(co,tri); vn=np.zeros_like(co)
    if merge:
        _,inv=np.unique(np.round(co*2e4).astype(int),axis=0,return_inverse=True); inv=inv.ravel(); acc=np.zeros((inv.max()+1,3))
        for k in range(3): np.add.at(acc,inv[tri[:,k]],n)
        vn=acc[inv]
    else:
        for k in range(3): np.add.at(vn,tri[:,k],n)
    return vn/np.maximum(np.linalg.norm(vn,axis=1,keepdims=True),1e-12)
def edges(tri):
    e=np.sort(np.concatenate([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]]),axis=1); return np.unique(e,axis=0,return_counts=True)
def smooth(co,tri,it=10,lam=.5,mask=None):
    e,_=edges(tri); co=co.copy(); d=np.zeros(len(co)); np.add.at(d,e[:,0],1); np.add.at(d,e[:,1],1); d=np.maximum(d,1)[:,None]
    m=1 if mask is None else mask[:,None]
    for _ in range(it):
        a=np.zeros_like(co); np.add.at(a,e[:,0],co[e[:,1]]); np.add.at(a,e[:,1],co[e[:,0]]); co+=lam*m*(a/d-co)
    return co
def bvh(co,tri): return BVHTree.FromPolygons([Vector(v) for v in co.tolist()],tri.tolist(),all_triangles=True)
def near(bv,P):
    L=np.empty_like(P); N=np.empty_like(P); D=np.empty(len(P)); I=np.empty(len(P),int)
    for i,p in enumerate(P.tolist()):
        a,b,c,d=bv.find_nearest(p); L[i]=a;N[i]=b;I[i]=c;D[i]=d
    return L,N,I,D
def ray(bv,P,Q,dist=1.):
    H=np.full(len(P),np.inf)
    for i,(p,q) in enumerate(zip(P.tolist(),Q.tolist())):
        r=bv.ray_cast(p,q,dist)
        if r[0] is not None: H[i]=r[3]
    return H
def sub(m,keep):  # 取顶点子集保留的三角面
    t=m['tri'][keep]; u,inv=np.unique(t,return_inverse=True); o={k:(v[u] if isinstance(v,np.ndarray) and k!='tri' and len(v)==len(m['co']) else v) for k,v in m.items()}
    o['tri']=inv.reshape(-1,3); return o
def clip(m,f):    # 保留 f>0 的部分，在 f=0 处切出干净边界
    co,tri=m['co'],m['tri']; keys=[k for k,v in m.items() if isinstance(v,np.ndarray) and k!='tri' and len(v)==len(co)]
    A={k:[m[k]] for k in keys}; n=len(co); cache={}; out=[]; pend=[]
    s=f>0; c=s[tri].sum(1); out.append(tri[c==3])
    def cut(a,b):
        nonlocal n
        k=(min(a,b),max(a,b))
        if k not in cache:
            i,j=k; t=np.clip(f[i]/(f[i]-f[j]),.0,1.); cache[k]=n; pend.append((i,j,t)); n+=1
        return cache[k]
    ex=[]
    for t in tri[(c==1)|(c==2)]:
        for r in range(3):
            a,b,d=t[r],t[(r+1)%3],t[(r+2)%3]
            if s[a] and not s[b] and not s[d]: ex.append((a,cut(a,b),cut(a,d))); break
            if not s[a] and s[b] and s[d]: p,q=cut(a,b),cut(a,d); ex+=[(p,b,d),(p,d,q)]; break
    if pend:
        I=np.array([p[0] for p in pend]);J=np.array([p[1] for p in pend]);T=np.array([p[2] for p in pend])
        for k in keys: v=m[k]; tt=T.reshape(-1,*[1]*(v.ndim-1)); A[k].append(v[I]*(1-tt)+v[J]*tt)
    r=dict(m); r.update({k:np.concatenate(A[k]) for k in keys}); r['tri']=np.concatenate([out[0],np.array(ex,int).reshape(-1,3)])
    t=r['tri']; bad=(t[:,0]==t[:,1])|(t[:,1]==t[:,2])|(t[:,0]==t[:,2]); r['tri']=t[~bad]
    return sub(r,np.ones(len(r['tri']),bool))
def subdiv(m):
    tri=m['tri']; e=np.sort(np.concatenate([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]]),axis=1); u,inv=np.unique(e,axis=0,return_inverse=True); inv=inv.ravel()
    n=len(m['co']); T=len(tri); a,b,c=inv[:T]+n,inv[T:2*T]+n,inv[2*T:]+n; r=dict(m)
    for k,v in m.items():
        if isinstance(v,np.ndarray) and k!='tri' and len(v)==n: r[k]=np.concatenate([v,(v[u[:,0]]+v[u[:,1]])/2])
    r['tri']=np.concatenate([np.c_[tri[:,0],a,c],np.c_[a,tri[:,1],b],np.c_[c,b,tri[:,2]],np.c_[a,b,c]]); return r
def loops(tri):  # 边界环（有向）
    e=np.concatenate([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]]); S={(a,b) for a,b in e.tolist()}; nx={a:b for a,b in S if (b,a) not in S}; L=[]
    while nx:
        a,b=nx.popitem(); l=[a]
        while b!=a and b in nx: l.append(b); b=nx.pop(b)
        L.append(l)
    return L
def cat(ms):
    n=0; T=[]; ks=set.intersection(*[set(k for k,v in m.items() if isinstance(v,np.ndarray)) for m in ms])-{'tri'}
    for m in ms: T.append(m['tri']+n); n+=len(m['co'])
    r={k:np.concatenate([m[k] for m in ms]) for k in ks}; r['tri']=np.concatenate(T); return r
def grid(P,close=True):  # P: rows×cols×3 → 网格（列闭合），法线朝外取决于列方向
    r,c=P.shape[:2]; i=np.arange(r*c).reshape(r,c); j=np.roll(i,-1,1) if close else None
    if close: a,b,d,e=i[:-1],j[:-1],i[1:],j[1:]
    else: a,b,d,e=i[:-1,:-1],i[:-1,1:],i[1:,:-1],i[1:,1:]
    return dict(co=P.reshape(-1,3),tri=np.concatenate([np.stack([a,b,e],-1).reshape(-1,3),np.stack([a,e,d],-1).reshape(-1,3)]))
def wone(n,b): w=np.zeros((n,NB),np.float32); w[:,BI[b]]=1; return w
def hem(m,off=.0018,up=.012):  # 沿边界往里翻一条边，做出布料厚度
    nn=vnorm(m['co'],m['tri']); ms=[m]
    e,_=edges(m['tri'])
    for l in loops(m['tri']):
        if len(l)<8: continue
        l=np.array(l); P=m['co'][l]; tang=np.roll(P,-1,0)-np.roll(P,1,0); tang/=np.maximum(np.linalg.norm(tang,axis=1,keepdims=True),1e-9)
        inw=np.cross(nn[l],tang)   # 指向面内
        for _ in range(6): inw=(np.roll(inw,1,0)+np.roll(inw,-1,0)+inw)/3
        inw/=np.maximum(np.linalg.norm(inw,axis=1,keepdims=True),1e-9)
        R=np.stack([P,P-nn[l]*off,P-nn[l]*off+inw*up]); r,c=R.shape[:2]; g=grid(R)
        x={k:np.concatenate([v[l]]*3) for k,v in m.items() if isinstance(v,np.ndarray) and k!='tri' and len(v)==len(m['co'])}
        x['co']=g['co']; x['tri']=g['tri'][:,::-1]; ms.append(x)
    return cat(ms)
def lbs(co,W,M): # M: nb×4×4
    h=np.c_[co,np.ones(len(co))]; return np.einsum('vb,bij,vj->vi',W,M,h)[:,:3]
def rot(axis,a):
    x,y,z=np.array(axis,float)/np.linalg.norm(axis); c,s=np.cos(a),np.sin(a); C=1-c
    return np.array([[c+x*x*C,x*y*C-z*s,x*z*C+y*s],[y*x*C+z*s,c+y*y*C,y*z*C-x*s],[z*x*C-y*s,z*y*C+x*s,c+z*z*C]])
def fk(J,R): # J 关节位置, R {bone:3x3 世界轴增量}
    M=np.zeros((NB,4,4)); G={}
    for b in BONES:
        L=np.eye(4); p=J[b]; r=R.get(b,np.eye(3)); L[:3,:3]=r; L[:3,3]=p-r@p
        G[b]=(G[PAR[b]] if PAR[b] else np.eye(4))@L; M[BI[b]]=G[b]
    return M
def save(fn,parts):
    np.savez(fn,**{f'{n}|{k}':v for n,m in parts.items() for k,v in m.items()})
def load(fn):
    z=np.load(fn,allow_pickle=False); o={}
    for k in z.files: n,a=k.split('|'); o.setdefault(n,{})[a]=z[k]
    return o
def srgb(h): c=np.array([int(h[i:i+2],16) for i in (1,3,5)])/255; return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)

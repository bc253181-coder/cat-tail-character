# 阶段3：衬衫（领子、门襟、口袋、打结）、包臀裙、安全裤、丝袜
import sys,os,json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib import *
from mathutils.kdtree import KDTree
OUT=sys.argv[sys.argv.index('--')+1]; rng=np.random.default_rng(3)
Bp=load(OUT+'/p_body.npz'); sk=Bp['skin']; J={k:np.array(v) for k,v in json.load(open(OUT+'/J.json')).items()}
co,tri,W=sk['co'],sk['tri'],sk['W']; N=vnorm(co,tri); bv=bvh(co,tri)
kd=KDTree(len(co)); [kd.insert(p,i) for i,p in enumerate(co.tolist())]; kd.balance()
armB=[BI[b] for b in BONES if b.split('_')[0] in('upperarm','lowerarm','hand','thumb','index','middle','ring','pinky')]
aw=W[:,armB].sum(1); legB=[BI[b] for b in BONES if b.split('_')[0] in('thigh','calf','foot','ball')]; lw=W[:,legB].sum(1); hd=W[:,BI['head']]+W[:,BI['lid_l']]+W[:,BI['lid_r']]
for z0 in (1.30,1.24,1.20,1.15,1.10,1.07,1.04,1.0,.95,.90,.85,.81,.7,.6):
    q=(np.abs(co[:,2]-z0)<.006)&(aw<.3); print('z',z0,'x',np.round(co[q,0].max()-co[q,0].min(),3),'y',np.round([co[q,1].min(),co[q,1].max()],3),end=' | ')
print()
def noise(P,f,seed=0):
    r=np.random.default_rng(seed); o=np.zeros(len(P))
    for _ in range(5): k=r.normal(size=3); k/=np.linalg.norm(k); o+=np.sin(P@k*f*r.uniform(.7,1.4)*6.283+r.uniform(0,6.283))
    return o/2.2
def push(P,off,bv=bv):  # 保证布料离身体至少 off
    L,n,_,_=near(bv,P); d=((P-L)*n).sum(1); far=np.linalg.norm(P-L,axis=1); s=np.where(d<0,-far,far); k=s<off; P=P.copy(); o=np.broadcast_to(off,len(P)); P[k]=L[k]+n[k]*o[k][:,None]; return P
# ================= 衬衫
def armt(P,sgn):
    s='l' if sgn>0 else 'r'; a,b=J[f'upperarm_{s}'],J[f'lowerarm_{s}']; L=np.linalg.norm(b-a); d=(b-a)/L; t=(P-a)@d; return t/L,a,d,L,P-a-t[:,None]*d
ZH=1.082; side=np.where(co[:,0]>0,1,-1); T=np.zeros(len(co))
for g in (1,-1): q=side==g; T[q]=armt(co[q],g)[0]
CUFF=.90; NA=np.array([0,.018])
rho=np.hypot(co[:,0]/1.05,(co[:,1]-NA[1]))
big=np.full(len(co),.2)
f=np.where(aw>.5,(CUFF-T)*.21,np.where((T>.2)&(aw>.2),big,co[:,2]-ZH-.012*np.exp(-(co[:,0]/.05)**2)*(co[:,1]<0)))
f=np.minimum(f,np.where(co[:,2]>1.36,rho-.060,big)); f[hd>.3]=-.1
f=np.where((aw>.3)&(T>1.05),-.1,f)
sh=sub(dict(co=co,tri=tri,W=W,f=f),(f[tri]>-.05).all(1)); base=sh['co'].copy(); nn=vnorm(base,sh['tri'])
def sarm(P,w): return w[:,armB].sum(1)
a_s=sarm(None,sh['W']); P=base+nn*.008
for k in range(9): P=smooth(P,sh['tri'],5,.5); P=push(P,.0065)
sg=np.where(P[:,0]>0,1,-1); tS=np.zeros(len(P))
for g in (1,-1):
    q=np.where(sg==g)[0]; t,a,d,L,r=armt(P[q],g); tS[q]=t; k=ss(.25,.75,a_s[q]); rr=np.linalg.norm(r,axis=1,keepdims=True)
    grow=k*(.0035+.0135*ss(.15,.92,t)); inn=np.cross([0,1.,0],d); inn/=np.linalg.norm(inn); inn*=-np.sign(inn[0])*g; grow=grow*(1-.85*ss(.05,.85,(r/np.maximum(rr,1e-6))@inn)); P[q]+=r/np.maximum(rr,1e-6)*grow[:,None]
torso=1-ss(.2,.6,a_s); fr=ss(.02,-.06,P[:,1])
P[:,1]-=torso*fr*.010*np.exp(-((P[:,2]-1.165)/.035)**2)*np.exp(-(P[:,0]/.10)**2)   # 胸下自然垂落
P+=vnorm(P,sh['tri'])*(torso*.004*ss(1.10,1.16,P[:,2])*ss(1.33,1.26,P[:,2]))[:,None]
sh['co']=P
# 裁出干净边：下摆、袖口、领口、V 领
sh=clip(sh,sh['f']); P=sh['co']; a_s=sarm(None,sh['W']); VZ=1.268
def vw(z): return .0015+.050*np.clip((z-VZ)/(1.405-VZ),0,1.4)**.85
fv=np.where((P[:,1]<-.0)&(P[:,2]>VZ-.02)&(a_s<.3),np.where(P[:,2]>VZ,np.abs(P[:,0])-vw(P[:,2]),.05+VZ-P[:,2]),.2); 
fv=np.where((P[:,1]<0)&(np.abs(P[:,0])<.09)&(P[:,2]>VZ-.02)&(a_s<.3),np.maximum(np.abs(P[:,0])-vw(np.maximum(P[:,2],VZ)),(VZ-P[:,2])),.2)
sh=clip(sh,fv); P=sh['co']; a_s=sarm(None,sh['W']); nn=vnorm(P,sh['tri'])
# 褶皱：真实位移
K0=np.array([0.004,0,1.112]); h=ray(bvh(P,sh['tri']),np.array([[K0[0],-.4,K0[2]]]),np.array([[0,1.,0]]),1)[0]; K0[1]=-.4+h; print('knot',K0)
dx,dz=P[:,0]-K0[0],P[:,2]-K0[2]; rk=np.hypot(dx,dz); th=np.arctan2(dx,dz); torso=1-ss(.2,.6,a_s); fr=ss(.01,-.05,P[:,1])
ridge=lambda x:(1-np.abs(np.sin(x)))**1.6*2-.75
wob=noise(P,7,1)
d=torso*fr*.0042*ridge(th*5.2+.5*wob+1.2)*ss(.012,.045,rk)*np.exp(-(rk/.135)**2)
d+=torso*.0026*ridge(P[:,2]*3.1416/.021+np.sin(np.arctan2(P[:,0],-P[:,1])*2.3)*2.2+.6*wob)*ss(1.15,1.095,P[:,2])*(1-.6*fr)
d+=torso*.0020*noise(P*[1,1,.55],16,2)*(1-.3*fr)
back=ss(.0,.05,P[:,1]); d+=torso*back*.0024*ridge(P[:,0]*3.1416/.040+2.2*(P[:,2]-1.1)*6*np.sign(P[:,0])+.8*wob)*ss(1.34,1.2,P[:,2])
sg=np.where(P[:,0]>0,1,-1); tS=np.zeros(len(P)); ph=np.zeros(len(P))
for g in (1,-1):
    q=np.where(sg==g)[0]; t,a,dd,L,r=armt(P[q],g); e1=np.cross(dd,[0,1.,0]); e1/=np.linalg.norm(e1); e2=np.cross(dd,e1); tS[q]=t; ph[q]=np.arctan2(r@e2,r@e1)*g
slv=ss(.4,.8,a_s); d+=slv*.0030*ridge(tS*5.4+np.sin(ph+.7)*1.5+.7*wob)*ss(.95,.7,tS)*ss(-.05,.25,tS); d+=slv*.0018*noise(P,13,5)
ed=np.minimum(np.where(a_s<.5,ss(1.082,1.105,P[:,2]),1),np.where(a_s>.5,ss(CUFF,CUFF-.12,tS),1)); d*=.35+.65*ed
P=P+nn*(d*(1-.8*ss(.02,.0,np.abs(P[:,0]))*fr*ss(1.13,1.16,P[:,2])))[:,None]; P=push(P,.0042); sh['co']=smooth(P,sh['tri'],1,.3)
sh.pop('f'); shB=sh  # 折边在下面
shB=sh; sbv=bvh(sh['co'],sh['tri']); skd=KDTree(len(sh['co'])); [skd.insert(p,i) for i,p in enumerate(sh['co'].tolist())]; skd.balance()
def wnear(P,K=6):
    o=np.zeros((len(P),NB),np.float32)
    for i,p in enumerate(P.tolist()):
        for (_,j,d) in skd.find_n(p,K): o[i]+=shB['W'][j]/(d+.002)
    return o/o.sum(1,keepdims=True)
# UV：按布料经纬方向铺，角点展开后再拆点
def split_uv(m,cuv):
    key=np.c_[m['tri'].ravel(),np.round(cuv.reshape(-1,2)*1e4).astype(int)]; _,ix,inv=np.unique(key,axis=0,return_index=True,return_inverse=True); v=m['tri'].ravel()[ix]
    o={k:x[v] for k,x in m.items() if isinstance(x,np.ndarray) and k!='tri'}; o['uv']=cuv.reshape(-1,2)[ix]; o['tri']=inv.reshape(-1,3); return o
def shirt_uv(m):
    P=m['co']; t=m['tri']; a=m['W'][:,armB].sum(1); sg=np.where(P[:,0]>0,1,-1); isA=a[t].mean(1)>.5; tt=np.zeros(len(P)); pp=np.zeros(len(P)); L=.21
    for g in (1,-1):
        q=np.where(sg==g)[0]; x,_,dd,_,r=armt(P[q],g); e1=np.cross(dd,[0,1.,0]); e1/=np.linalg.norm(e1); e2=np.cross(dd,e1); tt[q]=x*L; pp[q]=np.arctan2(r@e2,r@e1)
    phi=np.arctan2(P[:,0],P[:,1]-.0); uT=np.stack([phi*.133052,P[:,2]],1); uA=np.stack([pp*.0604789,-tt],1); c=np.where(isA[:,None,None],uA[t],uT[t]); per=np.where(isA,6.283185*.0604789,6.283185*.133052)[:,None]
    u=c[...,0]; ref=u[:,:1]; c[...,0]=u-np.round((u-ref)/per)*per; return split_uv(m,c)
_P=sh['co']; _a=sarm(None,sh['W']); sh=clip(sh,np.where((_P[:,1]<0)&(np.abs(_P[:,0])<.09)&(_P[:,2]>VZ-.02)&(_a<.3),np.abs(_P[:,0])-vw(np.maximum(_P[:,2],VZ))+.02*ss(1.33,1.30,_P[:,2])-.009*ss(1.345,1.372,_P[:,2]),.2))   # 领口尖角藏到门襟后面
shirt=hem(sh,.0016,.010); shirt=shirt_uv(shirt); shirt['col']=np.full((len(shirt['co']),3),.8)
extra=[]
def on_shirt(x,zz,off):  # 正面投到衬衫表面
    x,zz=np.broadcast_arrays(x,zz); Q=np.stack([x.ravel(),np.full(x.size,-.4),zz.ravel()],1); H=ray(sbv,Q,np.tile([0,1.,0],(len(Q),1)),1.); H=np.where(np.isfinite(H),H,np.nan)
    if np.isnan(H).any(): H=np.where(np.isnan(H),np.nanmean(H),H)
    Q[:,1]+=H-off; return Q.reshape(*x.shape,3)
def slab(G,th,uv):  # 有厚度的片：上表面 + 侧边
    r,c=G.shape[:2]; g=grid(G,False); n=vnorm(g['co'],g['tri']); s=np.sign((n[:,1]).mean()); 
    if s>0: g['tri']=g['tri'][:,::-1]; n=-n
    top=dict(co=g['co'],tri=g['tri'],uv=uv.reshape(-1,2)); i=np.arange(r*c).reshape(r,c); lp=np.r_[i[0,:-1],i[:-1,-1],i[-1,:0:-1],i[:0:-1,0]]
    R=np.stack([g['co'][lp],g['co'][lp]-n[lp]*th]); e=grid(R); cen=g['co'].mean(0); q=(tn(e['co'],e['tri'])*(e['co'][e['tri']].mean(1)-cen)).sum()
    if q<0: e['tri']=e['tri'][:,::-1]
    e['uv']=np.tile(uv.reshape(-1,2)[lp],(2,1)); return cat([top,e])
def fin(m,w=None): m['W']=wnear(m['co']) if w is None else w; m['col']=np.full((len(m['co']),3),.8); return m
# 门襟（V 领以下）
zs=np.linspace(K0[2]+.012,VZ+.004,26); xs=np.linspace(-.0125,.0125,7); G=on_shirt(xs[None,:]+0*zs[:,None],zs[:,None]+0*xs[None,:],.0030); extra.append(fin(slab(G,.0032,np.stack(np.meshgrid(xs+.3,zs),-1))))
# V 领两侧门襟条
for g in (1,-1):
    zz=np.linspace(VZ-.004,1.398,30); s=np.linspace(-.0025,.0195,6); X=g*(vw(zz)[:,None]+s[None]*(1+.25*ss(1.33,1.40,zz))[:,None]); G=on_shirt(np.where(np.abs(X)<vw(zz)[:,None]+.0025,g*(vw(zz)[:,None]+.0025),X),zz[:,None]+0*X,.0030); G[...,0]=X; extra.append(fin(slab(G,.0030,np.stack([X+.5*g,zz[:,None]+0*X],-1))))
# 口袋（角色右胸，斜裁）
u=np.linspace(0,1,15); v=np.linspace(0,1,15); U,V=np.meshgrid(u,v); X=-.112+U*.066; Z=1.198+V*.070-(1-V)*0+np.where(V<.15,(np.abs(U-.5)*2)**2*.010*(1-V/.15),0); G=on_shirt(X,Z,.0024); a=.72; uv=np.stack([X*np.cos(a)-Z*np.sin(a),X*np.sin(a)+Z*np.cos(a)],-1); extra.append(fin(slab(G,.0026,uv)))
X=-.112+U*.066; Z=1.255+V*.0135; G=on_shirt(X,Z,.0046); extra.append(fin(slab(G[:5],.0022,uv[:5]*1.0+.03)) if False else fin(slab(on_shirt(X[:4],1.2545+np.linspace(0,.0135,4)[:,None]+0*X[:4],.0046),.0024,uv[:4]+.02)))
# 纽扣
btn=[]
for zc,xc in ((VZ-.010,0),(VZ-.055,0),(VZ-.100,0),(1.2612,-.079)):
    q=np.arange(20)*2*np.pi/20; c=on_shirt(np.array([xc]),np.array([zc]),.0062 if xc==0 else .0078)[0]; rr=[(.0052,.0026),(.0054,.0008),(.0050,-.0002),(.0042,.0002),(.0036,.0006),(.0002,.0006)]
    g=grid(np.array([np.stack([c[0]+r*np.cos(q),np.full(20,c[1]+y),c[2]+r*np.sin(q)],1) for r,y in rr])); 
    if (tn(g['co'],g['tri'])[-40:,1]).mean()>0: g['tri']=g['tri'][:,::-1]
    g['W']=np.tile(wnear(c[None]),(len(g['co']),1)); g['col']=np.tile(srgb('#d9d5cf'),(len(g['co']),1)); btn.append(g)
# 领子：领座 + 翻领
n=57; s=np.linspace(-1,1,n); ang=s*np.pi*.768; dirs=np.stack([np.sin(ang),np.cos(ang),0*ang],1)   # 0=后颈
fz=1.4*0+np.interp(np.abs(s),[0,.35,.7,1],[1.418,1.412,1.396,1.374]); rad=np.interp(np.abs(s),[0,.4,.75,1],[.062,.066,.069,.069]); ctr=np.array([0,NA[1],0])
seam=ctr+dirs*rad[:,None]*[1.0,1,1]+np.stack([0*s,0*s,fz],1); up=np.interp(np.abs(s),[0,.6,1],[.032,.029,.003]); ln=np.interp(np.abs(s),[0,.5,.85,1],[.040,.042,.055,.064])
rows=[seam-[0,0,.004]]; rows.append(seam+dirs*-.002+np.stack([0*s,0*s,up*.6],1)); rows.append(seam+dirs*.0005+np.stack([0*s,0*s,up],1)); rows.append(seam+dirs*.0045+np.stack([0*s,0*s,up+.0025],1)); rows.append(seam+dirs*.0085+np.stack([0*s,0*s,up-.001],1))
tilt=np.interp(np.abs(s),[0,.6,1],[.55,.70,.62]); bk=np.zeros((n,3)); bk[:,1]=np.interp(np.abs(s),[0,.8,1],[0,0,-.010])
for q in (.25,.5,.75,.9,1.): rows.append(rows[4]+(dirs*np.sin(tilt)[:,None]+np.array([0,0,-1.])*np.cos(tilt)[:,None])*(ln*q)[:,None]+bk*q)
G=np.array(rows)
Q=G[4:].reshape(-1,3); G[4:]=push(Q,.0050,sbv).reshape(-1,n,3); Q=G[1:4].reshape(-1,3); G[1:4]=push(Q,.003).reshape(-1,n,3); G[5:-1]=(G[5:-1]*2+G[4:-2]+G[6:])/4
for _ in range(10): G[:,1:-1]=(G[:,:-2]+2*G[:,1:-1]+G[:,2:])/4
G[1:4]=push(G[1:4].reshape(-1,3),.0018).reshape(-1,n,3)
g=grid(G,False); g['uv']=np.stack([np.tile(s*.21,len(G)),np.repeat(np.r_[0,.02,.03,.034,.038,.05,.06,.07,.076,.08],n)],1)
c=(tn(g['co'],g['tri'])*np.tile(dirs[:-1],(2*(len(G)-1),1))[:]).sum(1)[-4*(n-1):].sum()
if c<0: g['tri']=g['tri'][:,::-1]
w=wnear(g['co']); extra.append(fin(hem(dict(co=g['co'],tri=g['tri'],uv=g['uv'],W=w),.0022,.006),None)); 
# 打结
def tubeish(C,ra,rb,m=22,fold=.0,nf=5,seed=0):  # C: k×3 中心线; ra 宽 rb 厚
    k=len(C); T=np.gradient(C,axis=0); T/=np.linalg.norm(T,axis=1,keepdims=True); up=np.array([0,-1.,.15]); a=np.cross(T,up); a/=np.linalg.norm(a,axis=1,keepdims=True); b=np.cross(a,T); q=np.arange(m)*2*np.pi/m
    rr=1+fold*(np.abs(np.sin(q*nf/2+seed))-.5); return C[:,None]+a[:,None]*(np.cos(q)*rr)[None,:,None]*ra[:,None,None]+b[:,None]*(np.sin(q)*rr)[None,:,None]*rb[:,None,None]
def closed(G,uvs=1.):
    g=grid(G); r,c=G.shape[:2]; cen=G.mean((0,1)); g['uv']=np.stack([np.tile(np.arange(c)/c*.09,r),np.repeat(np.arange(r)/r*.09*uvs,c)],1); caps=[]
    for i,fl in ((0,1),(r-1,0)):
        k=len(g['co']); g['co']=np.r_[g['co'],G[i].mean(0)[None]]; g['uv']=np.r_[g['uv'],g['uv'][i*c][None]]; l=np.arange(c)+i*c; t=np.stack([l,np.roll(l,-1),np.full(c,k)],1); g['tri']=np.r_[g['tri'],t[:,::-1] if fl else t]
    v=(g['co'][g['tri'][:,0]]*tn(g['co'],g['tri'])).sum(); 
    if v<0: g['tri']=g['tri'][:,::-1]
    return g
Kc=K0+np.array([0,-.012,0]); kn=[]
t=np.linspace(0,1,15); C=Kc+np.stack([(t-.5)*.050,-.010*np.sin(t*np.pi),(.5-t)*.014],1); r0=np.sin(np.clip(t,.03,.97)*np.pi)**.5; kn.append(closed(tubeish(C,.0165*r0+.003,.0125*r0+.002,28,.20,9)))   # 结芯
t=np.linspace(-.12,1.12,17); q=t*np.pi; C=Kc+np.stack([.004+.006*np.cos(q),-.0185*np.sin(q)+.004,.021*np.cos(q)],1); kn.append(closed(tubeish(C,np.full(17,.0125),np.full(17,.0052),20,.22,7,1)))  # 绕过的一圈
def tail(P0,P1,bend,w1,seed):
    t=np.linspace(0,1,18); C=P0+(P1-P0)*t[:,None]+np.array(bend)*np.sin(t*np.pi)[:,None]; wd=np.interp(t,[0,.25,.8,1],[.009,.015,w1,w1*.55]); s=np.linspace(-1,1,25); T=np.gradient(C,axis=0); T/=np.linalg.norm(T,axis=1,keepdims=True); a=np.cross(T,[0,-1.,0]); a/=np.linalg.norm(a,axis=1,keepdims=True); b=np.cross(a,T)
    amp=np.interp(t,[0,.3,1],[.0065,.0060,.0042]); wv=np.sin(s[None]*7.2+seed+1.2*t[:,None]); X=C[:,None]+a[:,None]*(s[None]*wd[:,None])[...,None]+b[:,None]*(wv*amp[:,None]+(s[None]**2)*.004)[...,None]; lenv=np.where(t[:,None]>.8,(t[:,None]-.8)/.2*(-.012*np.abs(s[None])+.012*s[None]*np.sign(seed-2)),0); X+=T[:,None]*lenv[...,None]
    up=X+b[:,None]*.0011; dn=X-b[:,None]*.0011; ring=np.concatenate([up,dn[:,::-1]],1); g=closed(ring); r,c=ring.shape[:2]; ss_=np.r_[s,s[::-1]]; uv=np.stack([np.tile(ss_,r)*.03+.2*seed,np.repeat(t*.085,c)],1); g['uv']=np.r_[uv,uv[:1],uv[-1:]]; return g
kn.append(tail(Kc+[-.012,-.004,-.008],Kc+[-.030,-.014,-.078],[-.006,-.010,0],.021,1)); kn.append(tail(Kc+[.014,-.006,.002],Kc+[.062,-.010,-.030],[0,-.010,.010],.018,3))
kw=wnear(K0[None],20)
for g in kn: g['co']=push(g['co'],.0035,sbv) if False else g['co']; extra.append(fin(g,np.tile(kw,(len(g['co']),1))))
shirt=cat([{k:x[k] for k in('co','tri','W','col','uv')} for x in [shirt]+extra])
# ================= 裙子
def hull(P):
    P=P[np.lexsort((P[:,1],P[:,0]))]; 
    def h(Q):
        o=[]
        for p in Q:
            while len(o)>1 and (o[-1][0]-o[-2][0])*(p[1]-o[-2][1])-(o[-1][1]-o[-2][1])*(p[0]-o[-2][0])<=0: o.pop()
            o.append(p)
        return o[:-1]
    return np.array(h(P)+h(P[::-1]))
def radial(H,c,phi):
    r=np.zeros(len(phi)); A=H-c; Bq=np.roll(A,-1,0); D=np.stack([np.sin(phi),-np.cos(phi)],1)  # phi=0 朝前(-y)
    for a,b in zip(A,Bq):
        e=b-a; den=D[:,0]*e[1]-D[:,1]*e[0]; den=np.where(np.abs(den)<1e-12,1e-12,den); t=(a[0]*e[1]-a[1]*e[0])/den; u=(a[0]*D[:,1]-a[1]*D[:,0])/den; k=(t>0)&(u>=-1e-6)&(u<=1+1e-6); r=np.where(k,np.maximum(r,t),r)
    return r
NP=176; ZT,ZB=1.060,.806; phi=np.arange(NP)*2*np.pi/NP; cz=lambda z:np.array([0,.004]); zs=np.linspace(ZB,ZT+.012,60); bodyq=aw<.3
R=np.array([radial(hull(co[bodyq&(np.abs(co[:,2]-z0)<.007)][:,:2]),cz(z0),phi) for z0 in zs])
for _ in range(3): R=(np.roll(R,1,1)+np.roll(R,-1,1)+2*R)/4
Rs=R.copy()
for _ in range(4): Rs[1:-1]=(Rs[:-2]+Rs[2:]+2*Rs[1:-1])/4
R=np.maximum(R,Rs)+.0045; iw=np.argmin(np.abs(zs-.895)); wide=R[iw]
for i in range(iw): k=(zs[iw]-zs[i])/(zs[iw]-ZB); R[i]=np.maximum(R[i]+.004*k,wide*(1+.012*k))
nrow=52; tz=np.linspace(0,1,nrow); top=ZT+.010*np.abs(np.sin(phi))**2; rows=[]
for k in tz:
    z0=ZB+(top-ZB)*k; i=np.clip((z0-zs[0])/(zs[1]-zs[0]),0,len(zs)-1.001); i0=i.astype(int); fr=i-i0; r=R[i0,np.arange(NP)]*(1-fr)+R[i0+1,np.arange(NP)]*fr
    p=np.stack([np.sin(phi)*r,.004-np.cos(phi)*r,z0],1); wv=noise(np.stack([np.cos(phi)*.10,np.sin(phi)*.10,np.full(NP,z0)*3.2],1),6,9)
    amp=.0016*ss(.03,.15,k)*ss(1.0,.80,k); r2=r+amp*(np.maximum(wv,-.3))+.0006*np.sin(z0*2*np.pi/.034+2*np.sin(phi*2+1))*ss(.45,.6,k)*ss(.95,.8,k)
    band=(z0>top-.030); r2=r2+np.where(band,.0011,0)-.0016*np.exp(-((z0-(top-.031))/.0018)**2)-.0010*np.exp(-((z0-ZB-.018)/.0014)**2)
    rows.append(np.stack([np.sin(phi)*r2,.004-np.cos(phi)*r2,z0],1))
G=np.array(rows); skt=grid(G); 
if (tn(skt['co'],skt['tri'])*(skt['co'][skt['tri']].mean(1)-[0,0,.93])).sum()<0: skt['tri']=skt['tri'][:,::-1]
z_=skt['co'][:,2]; HZ=.972; ws=np.zeros((len(z_),NB),np.float32); k=ss(HZ+.012,HZ-.035,z_)
pf=np.tile(phi,nrow)/(2*np.pi)*NSK; i0=np.floor(pf).astype(int)%NSK; fr=pf-np.floor(pf); fr=fr*fr*(3-2*fr)*.0+fr
ii=np.arange(len(z_)); ws[ii,[BI[f'skirt_{a:02d}'] for a in i0]]+=k*(1-fr); ws[ii,[BI[f'skirt_{(a+1)%NSK:02d}'] for a in i0]]+=k*fr
up=ss(.99,1.06,z_)*.75; ws[:,BI['pelvis']]+=(1-k)*(1-up); ws[:,BI['spine_01']]+=(1-k)*up
skt['W']=ws; skt=hem(skt,.0016,.016); skt['col']=np.tile(srgb('#17161a'),(len(skt['co']),1)); skt['uv']=np.zeros((len(skt['co']),2))
for i in range(NSK):
    p=2*np.pi*i/NSK; r=np.interp(HZ,zs,[np.interp(p,np.r_[phi,2*np.pi],np.r_[R[j],R[j,0]]) for j in range(len(zs))]); rb=np.interp(p,np.r_[phi,2*np.pi],np.r_[R[0],R[0,0]]); J[f'skirt_{i:02d}']=np.array([np.sin(p)*r,.004-np.cos(p)*r,HZ])
    J[f'skirtend_{i:02d}']=np.array([np.sin(p)*rb,.004-np.cos(p)*rb,ZB])
# ================= 安全裤 / 丝袜
def shell(f,off,it=0):
    m=sub(dict(co=co,tri=tri,W=W,f=f),(f[tri]>-.05).all(1)); m['co']=m['co']+vnorm(m['co'],m['tri'])*off; 
    if it: m['co']=push(smooth(m['co'],m['tri'],it),off)
    m=clip(m,m['f']); m.pop('f'); return m
fz=np.where(aw<.3,np.minimum(co[:,2]-.842,1.02-co[:,2]),-1); sho=shell(fz,.0022,4); sho=hem(sho,.001,.004); sho['col']=np.tile(srgb('#0e0d10'),(len(sho['co']),1)); sho['uv']=np.zeros((len(sho['co']),2))
ST=.612; stk=shell(np.where(lw>.5,ST-co[:,2],-1),.0011); toe=np.maximum(ss(-.115,-.135,stk['co'][:,1]),0)*ss(.06,.04,stk['co'][:,2]); stk['col']=np.stack([1-.0*toe]*3,1)*1.; stk['col'][:,1]=1-toe*.6; stk['uv']=np.zeros((len(stk['co']),2))
band=[]
for l in loops(stk['tri']):
    P=stk['co'][l]; print('stocking loop',len(l),np.round(P.mean(0),3)); c=P.mean(0); a=np.arctan2(P[:,1]-c[1],P[:,0]-c[0]); o=np.argsort(a); P=P[o]; w=stk['W'][np.array(l)[o]]
    a=a[o]; q=np.arange(72)*2*np.pi/72-np.pi; PP=np.stack([np.interp(q,np.r_[a-6.28319,a,a+6.28319],np.tile(P[:,k],3)) for k in range(3)],1); WW=np.stack([np.interp(q,np.r_[a-6.28319,a,a+6.28319],np.tile(w[:,k],3)) for k in range(NB)],1)
    for _ in range(4): PP=(np.roll(PP,1,0)+np.roll(PP,-1,0)+2*PP)/4
    d=PP-c; d[:,2]=0; d/=np.linalg.norm(d,axis=1,keepdims=True); e=np.arange(12)*2*np.pi/12
    G=np.stack([PP+d*(.0008+.0026*np.cos(x))+np.array([0,0,1.])*.0032*np.sin(x) for x in e]+[PP+d*(.0008+.0026)]); g=grid(G); 
    if (tn(g['co'],g['tri'])*(g['co'][g['tri']].mean(1)-np.tile(PP,(24,1)))).sum()<0: g['tri']=g['tri'][:,::-1]
    g['W']=np.tile(WW,(13,1)).astype(np.float32); g['col']=np.tile(srgb('#0f0e11'),(len(g['co']),1)); g['uv']=np.zeros((len(g['co']),2)); band.append(g)
P=dict(shirt=shirt,buttons=cat(btn),skirt=skt,shorts=sho,stocking=stk,band=cat(band)); save(OUT+'/p_cloth.npz',P)
J['_knot']=K0; json.dump({k:np.asarray(v).tolist() for k,v in J.items()},open(OUT+'/J2.json','w'))
print({k:(len(v['co']),len(v['tri'])) for k,v in P.items()})

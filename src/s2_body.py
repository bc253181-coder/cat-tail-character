# 阶段2：焊接头身、修脸型、眼球、睫毛、眉毛、皮肤顶点色
import sys,os,json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib import *
SP,OUT=sys.argv[sys.argv.index('--')+1:][:2]; rng=np.random.default_rng(7)
z=np.load(OUT+'/raw.npz'); Jr=json.load(open(OUT+'/joints_raw.json')); lm=np.array(json.load(open(SP+'/ue/out/lm_V_C.json')))/100*np.array([1,-1,1])
def mapw(W,names):
    o=np.zeros((W.shape[1],NB),np.float32)
    for w,n in zip(W,names):
        n=str(n); b=n
        if '_twist_' in n: b=n.split('_twist')[0]+n[-2:]
        if 'metacarpal' in n: b='hand'+n[-2:]
        o[:,BI[b]]+=w
    return o/np.maximum(o.sum(1,keepdims=True),1e-9)
fW=mapw(z['fW'],z['fWn']); bW=mapw(z['bW'],z['bWn'])
lid=np.stack([z['lid_l'],z['lid_r']],1)
fm=z['fmat']; F=dict(co=z['fco'],tri=z['ftri'],W=fW,lid=lid)
head=sub(F,fm==0); cart=sub(F,fm==8); eyeL=sub(F,fm==3); eyeR=sub(F,fm==4)
B=dict(co=z['bco'],tri=z['btri'],W=bW,lid=np.zeros((len(bW),2)))
m=cat([head,B])
# 焊接：同位置顶点合并（头身接缝 + UV 接缝）
_,ix,inv=np.unique(np.round(m['co']/2e-4).astype(int),axis=0,return_index=True,return_inverse=True); inv=inv.ravel()
co=np.zeros((len(ix),3));W=np.zeros((len(ix),NB));L=np.zeros((len(ix),2));c=np.zeros(len(ix))
np.add.at(co,inv,m['co']);np.add.at(W,inv,m['W']);np.add.at(L,inv,m['lid']);np.add.at(c,inv,1)
tri=inv[m['tri']]; tri=tri[(tri[:,0]!=tri[:,1])&(tri[:,1]!=tri[:,2])&(tri[:,0]!=tri[:,2])]
m=dict(co=co/c[:,None],tri=tri,W=(W/c[:,None]).astype(np.float32),lid=L/c[:,None])
bl=[l for l in loops(m['tri'])]; print('weld',len(ix),'tri',len(tri),'boundary loops',sorted(map(len,bl))[-8:],[np.round(m['co'][l].mean(0),3).tolist() for l in bl if len(l)>20])
def fit(P):
    A=np.c_[2*P,np.ones(len(P))]; s=np.linalg.lstsq(A,(P**2).sum(1),rcond=None)[0]; return s[:3],np.sqrt(s[3]+(s[:3]**2).sum())
E={}
for s,e in (('l',eyeL),('r',eyeR)):
    P=e['co'];
    if (P[:,0].mean()>0)!=(s=='l'): P=eyeR['co'] if s=='l' else eyeL['co']
    c0,r=fit(P); back=P[P[:,1]>c0[1]]; c0,r=fit(back); E[s]=(c0,r); print('eye',s,np.round(c0,4),round(r,4))
chin=lm[62]; mouth=lm[50]; print('chin',chin,'mouth',mouth,'lm16',lm[16])
# ---- 修形（在 Blender 坐标里，脸朝 -y）
def warp(P,wn,face):
    P=P.copy(); x,y,zz=P.T
    k=1-.17*wn; P[:,0]=x*k; P[:,1]=.012+(y-.012)*k                      # 脖子收细
    f=np.clip((mouth[2]+.066-zz)/(mouth[2]+.066-chin[2]-.004),0,1)**1.25*ss(.03,-.015,y)*(1-wn)*(1 if face is None else face)            # 下颌收窄
    P[:,0]*=1-.095*f
    ax=np.abs(P[:,0]); er=ss(.060,.070,ax)*ss(-.02,.0,y)*ss(chin[2]+.01,chin[2]+.03,zz)
    P[:,0]=np.sign(P[:,0])*(ax-er*(ax-.062)*.55)                          # 耳朵贴头
    for s in 'lr':                                                        # 眼睛开大一点
        c0,r=E[s]; d=np.hypot((P[:,0]-c0[0])/.021,(P[:,2]-c0[2])/.016); g=np.exp(-d**2)*ss(.01,-.005,P[:,1]-c0[1])
        P[:,2]+=g*(P[:,2]-c0[2])*.12; P[:,0]+=g*(P[:,0]-c0[0])*.05
    nz=lm[14][2]-.002; P[:,0]*=1-.17*np.exp(-((P[:,2]-nz)/.013)**2)*ss(-.080,-.096,P[:,1])*ss(.034,.018,np.abs(P[:,0]))*(1-wn)*(1 if face is None else face)      # 鼻翼收窄
    fw=ss(-.04,-.07,P[:,1])*(1-wn)*(1 if face is None else face); mz=mouth[2]; ax=np.abs(P[:,0])
    fc_=(1-wn)*(1 if face is None else face); ax=np.abs(P[:,0]); sx=np.sign(P[:,0]); ck=np.exp(-((ax-.047)/.019)**2-((P[:,2]-mz-.016)/.023)**2)*ss(-.005,-.045,P[:,1])*fc_      # 两颊饱满
    P[:,0]+=sx*ck*.0042; P[:,1]-=ck*.0040
    P[:,2]+=.0050*np.exp(-((P[:,2]-chin[2]-.002)/.017)**2)*ss(-.03,-.065,P[:,1])*fc_                # 下巴短一点、圆一点
    P[:,2]+=fw*(.0024*np.exp(-((ax-.0205)/.0075)**2-((P[:,2]-mz)/.008)**2)+.0010*np.exp(-((ax-.028)/.012)**2-((P[:,2]-mz-.006)/.014)**2))   # 嘴角上扬
    q=fw*np.exp(-(ax/.016)**2-((P[:,2]-mz)/.0085)**2); P[:,2]+=q*(P[:,2]-mz)*.02; P[:,1]-=q*.0008                                # 嘴唇略丰满
    return P
# 头放大 7%，贴近参考图的头身比
HC=np.array(Jr['head']); HS=1.03
def hscale(P,w): return P+(P-HC)*(HS-1)*w[:,None]
hw=m['W'][:,BI['head']]+.5*m['W'][:,BI['neck_02']]; m['co']=hscale(m['co'],hw); one=np.ones; cart['co']=hscale(cart['co'],one(len(cart['co']))); lm=hscale(lm,one(len(lm)))
for s in 'lr': c0,r=E[s]; E[s]=(hscale(c0[None],one(1))[0],r*HS)
chin=lm[62]; mouth=lm[50]
nk=m['W'][:,BI['neck_01']]+m['W'][:,BI['neck_02']]
m['co']=warp(m['co'],nk,np.clip(m['W'][:,BI['head']]+m['W'][:,BI['neck_02']],0,1)); cart['co']=warp(cart['co'],np.zeros(len(cart['co'])),None); lm2=warp(lm,np.zeros(len(lm)),None)
J={b:np.array(Jr[b]) for b in BONES if b in Jr}
for s in 'lr': J[f'eye_{s}']=E[s][0]; J[f'lid_{s}']=E[s][0]
# 躯干和腿横向收窄 7%，手臂整体平移，骨骼同步
SX=.905; k_=ss(1.42,1.34,m['co'][:,2]); armw=m['W'][:,[BI[b] for b in BONES if b.split('_')[0] in('upperarm','lowerarm','hand','thumb','index','middle','ring','pinky')]].sum(1); sh_=J['upperarm_l'][0]*(1-SX)
def slim(P,a,k): 
    P=P.copy(); P[:,0]=np.where(a>0,(1-a)*P[:,0]*(1-(1-SX)*k)+a*(P[:,0]-np.sign(P[:,0])*sh_),P[:,0]*(1-(1-SX)*k)); return P
m['co']=slim(m['co'],armw,k_)
for b in BONES:
    if b in J:
        t=b.split('_')[0]; a=1. if t in('upperarm','lowerarm','hand','thumb','index','middle','ring','pinky') else 0.; k=float(ss(1.42,1.34,J[b][2])) if t!='clavicle' else .5; J[b]=slim(J[b][None],np.array([a]),np.array([k]))[0]
# ---- 模特身材：收腰、四肢变细（围绕骨骼轴缩截面），骨骼不动
def waist(P,a):
    P=P.copy(); g=np.exp(-((P[:,2]-1.098)/np.where(P[:,2]>1.098,.070,.052))**2)*(1-a); P[:,0]*=1-.19*g; P[:,1]=-.022+(P[:,1]+.022)*(1-.175*g); return P
co_=waist(m['co'],np.clip(armw,0,1))
for s in 'lr':
    for a_,b_,k0,zz in ((f'upperarm_{s}',f'lowerarm_{s}',.10,None),(f'lowerarm_{s}',f'hand_{s}',.07,None),(f'thigh_{s}',f'calf_{s}',.075,1),(f'calf_{s}',f'foot_{s}',.06,1)):
        p,q=J[a_],J[b_]; d=(q-p)/np.linalg.norm(q-p); r=m['co']-p; t=(r@d)/np.linalg.norm(q-p); r=r-(r@d)[:,None]*d; w=m['W'][:,BI[a_]]*k0
        w=w*(ss(.93,.78,m['co'][:,2]) if zz else ss(.05,.35,t) if 'upper' in a_ else ss(1.02,.85,t)); co_=co_-r*w[:,None]
m['co']=co_
# 眼皮权重：独立眨眼骨
for i,s in enumerate('lr'):
    w=np.clip(m['lid'][:,i],0,1); c0,r=E[s]; w=w*ss(.0,.004,m['co'][:,2]-(c0[2]-.004))
    m['W']*=(1-w[:,None]); m['W'][:,BI[f'lid_{s}']]+=w
co=m['co']; bv=bvh(co,m['tri']); N=vnorm(co,m['tri'])
# ---- 皮肤顶点色
skin,blush,lip,shade=srgb('#eec6ae'),srgb('#e08f7c'),srgb('#d18d7d'),srgb('#b9766a')
col=np.tile(skin,(len(co),1)); 
def mix(w,c): global col; col=col*(1-w[:,None])+c*w[:,None]
def poly_sd(P,Q):
    d=np.full(len(P),9.); ins=np.zeros(len(P),bool); n=len(Q)
    for i in range(n):
        a,b=Q[i],Q[(i+1)%n]; ab=b-a; t=np.clip(((P-a)@ab)/(ab@ab),0,1); d=np.minimum(d,np.linalg.norm(P-a-t[:,None]*ab,axis=1))
        cr=((a[1]>P[:,1])!=(b[1]>P[:,1]))&(P[:,0]<(b[0]-a[0])*(P[:,1]-a[1])/(b[1]-a[1]+1e-12)+a[0]); ins^=cr
    return np.where(ins,d,-d)
def curve(P,n=8):
    P=np.array(P); k=len(P); o=[]
    for i in range(k):
        p0,p1,p2,p3=P[(i-1)%k],P[i],P[(i+1)%k],P[(i+2)%k]
        for t in np.arange(n)/n: o.append(.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+(-p0+3*p1-3*p2+p3)*t**3))
    return np.array(o)
front=ss(-.02,-.05,co[:,1])*(np.abs(co[:,2]-mouth[2])<.05)
LQ=curve(lm2[[48,47,5,31,32,16,4,9]][:,[0,2]]); sd=poly_sd(co[:,[0,2]],LQ)
mix(ss(-.0014,.0024,sd)*front*.85,lip); ln=np.exp(-((co[:,2]-np.interp(co[:,0],[lm2[48,0],0,lm2[32,0]],[lm2[48,2],lm2[50,2],lm2[32,2]]))/.0011)**2)*ss(0,.002,sd)*front; mix(ln*.55,srgb('#8a453e'))
hz=ss(chin[2]-.02,chin[2],co[:,2])
for s,sg in (('l',1),('r',-1)):
    c0,r=E[s]; ck=np.array([sg*.043,c0[2]-.030]); d=np.hypot((co[:,0]-ck[0])/.022,(co[:,2]-ck[1])/.015); mix(np.exp(-d**2)*.30*ss(.0,-.03,co[:,1])*hz,blush)
    d=np.hypot((co[:,0]-c0[0]-sg*.002)/.019,(co[:,2]-c0[2]-.004)/.0095); mix(np.exp(-d**2)*.42*ss(-.0,-.03,co[:,1]),shade)
nt=lm2[14]; d=np.linalg.norm(co-nt,axis=1); mix(np.exp(-(d/.010)**2)*.18,blush)
# 指关节、膝盖、指甲
for s in 'lr':
    for f in ('thumb','index','middle','ring','pinky'):
        a,b=J[f'{f}_02_{s}'],J[f'{f}_03_{s}']; dr=(b-a)/np.linalg.norm(b-a)
        for p in (a,b): mix(np.exp(-(np.linalg.norm(co-p,axis=1)/.011)**2)*.16,blush)
m['col']=col; 
# ---- 眼睑开口：正面射线
eyb={}
for s in 'lr':
    c0,r=E[s]; v,t=[],[]
    xs=np.linspace(-.0175,.0175,57); zs=np.linspace(-.010,.012,111); up,lo,X=[],[],[]
    P=np.array([[c0[0]+x,c0[1]-.05,c0[2]+zz] for x in xs for zz in zs]); H=ray(bv,P,np.tile([0,1.,0],(len(P),1)),.1).reshape(57,-1)
    for i,x in enumerate(xs):
        ey=.05-np.sqrt(np.maximum((r*1.02)**2-x**2-zs**2,0)); op=(H[i]>ey+.0008)
        k=np.where(op)[0]
        if len(k)>3:
            q=np.split(k,np.where(np.diff(k)>1)[0]+1); k=max(q,key=len); X.append(x); lo.append((zs[k[0]],H[i][max(k[0]-1,0)])); up.append((zs[k[-1]],H[i][min(k[-1]+1,len(zs)-1)]))
    eyb[s]=(np.array(X),np.array(up),np.array(lo)); print('open',s,len(X),'w',np.round((X[-1]-X[0])*1000,1),'h',np.round((np.array(up)[:,0]-np.array(lo)[:,0]).max()*1000,1),'mm')
np.savez(OUT+'/lids.npz',**{f'{s}_{k}':v for s in 'lr' for k,v in zip(('x','u','d'),eyb[s])},**{f'c_{s}':E[s][0] for s in 'lr'},r=E['l'][1])
# ---- 细丝（睫毛、眉毛）：三棱锥丝
def fibers(P,w0,cols,bone):  # P: n×k×3
    n,k=P.shape[:2]; T=np.gradient(P,axis=1); T/=np.linalg.norm(T,axis=2,keepdims=True)+1e-12; a=np.cross(T,np.array([.3,.9,.2])); a/=np.linalg.norm(a,axis=2,keepdims=True); b=np.cross(T,a)
    wd=w0[:,None]*np.linspace(1,.12,k)[None]**.8; V=np.stack([P+(a*np.cos(q)+b*np.sin(q))*wd[...,None] for q in (0,2.0944,4.18879)],2)
    ts=[]; idx=np.arange(n*k*3).reshape(n,k,3)
    for j in range(3):
        A,Bb,C,D=idx[:,:-1,j],idx[:,:-1,(j+1)%3],idx[:,1:,j],idx[:,1:,(j+1)%3]; ts+=[np.stack([A,Bb,D],-1).reshape(-1,3),np.stack([A,D,C],-1).reshape(-1,3)]
    return dict(co=V.reshape(-1,3),tri=np.concatenate(ts),W=bone,col=np.repeat(cols,k*3,0))
lash=[]
for s,sg in (('l',1),('r',-1)):
    c0,r=E[s]; X,U,D=eyb[s]
    for arr,n,ln,sw,bn in ((U,95,.0088,1,f'lid_{s}'),(D,42,.0042,-1,'head')):
        kk=9; ker=np.ones(kk)/kk; zz=np.convolve(np.pad(arr[:,0],kk//2,'edge'),ker,'valid'); yy=np.convolve(np.pad(arr[:,1],kk//2,'edge'),ker,'valid')
        t=np.linspace(.03,.985,n)+rng.normal(0,.004,n); xq=X[0]+(X[-1]-X[0])*np.clip(t,0,1); o=(xq*sg-X.min())/(X.max()-X.min()) if sg>0 else (-xq+X.max())/(X.max()-X.min()); o=np.clip(o,0,1)
        R=np.stack([c0[0]+xq,c0[1]-.05+np.interp(xq,X,yy)-.0002,c0[2]+np.interp(xq,X,zz)+sw*.0001],1)
        l=ln*(.62+.5*o)*rng.uniform(.85,1.1,n); out=np.stack([sg*(-.25+1.0*o),-np.ones(n)*1.0,np.full(n,.05*sw)],1); out/=np.linalg.norm(out,axis=1,keepdims=True)
        u=np.linspace(0,1,6); P=R[:,None]+out[:,None]*(l[:,None]*u[None]*(1-.25*u))[...,None]+np.array([0,0,1.])*(sw*l[:,None]*(u**1.8)*(.72 if sw>0 else .35))[...,None]
        lash.append(fibers(P,np.full(n,.00021 if sw>0 else .00012),np.tile(srgb('#1a100d'),(n,1)),wone(n*18,bn)))
    # 上眼线：贴着睑缘的细带
    ker=np.ones(9)/9; zz=np.convolve(np.pad(U[:,0],4,'edge'),ker,'valid'); yy=np.convolve(np.pad(U[:,1],4,'edge'),ker,'valid'); xq=np.linspace(X[0],X[-1],40); o=np.linspace(0,1,40) if sg>0 else np.linspace(1,0,40)
    P=np.stack([c0[0]+xq,c0[1]-.05+np.interp(xq,X,yy)-.0003,c0[2]+np.interp(xq,X,zz)],1); lash.append(fibers(P[None],np.array([.00042]),srgb('#24130f')[None],wone(120,f'lid_{s}')))
brow=[]
for ids,sg in (([24,26,25],1),([77,10,78],-1)):
    p=lm2[ids]; n=230; t=rng.uniform(0,1,n)**.9; c0=E['l' if sg>0 else 'r'][0]
    x=np.interp(t,[0,.5,1],[abs(p[0,0])-.001,abs(p[1,0]),abs(p[2,0])]); zc=np.interp(t,[0,.33,.66,1],[c0[2]+.0195,c0[2]+.0225,c0[2]+.0235,c0[2]+.0185]); hw=np.interp(t,[0,.15,.6,1],[.0022,.0030,.0023,.0006])
    zz=zc+rng.uniform(-1,1,n)*hw; ang=np.interp(t,[0,.2,.6,1],[1.15,.62,.18,-.35])+rng.normal(0,.12,n)-(zz-zc)/.003*.25; l=rng.uniform(.0055,.0082,n)*np.interp(t,[0,.2,1],[.8,1,.75])
    u=np.linspace(0,1,5); px=x[:,None]+np.cos(ang)[:,None]*l[:,None]*u; pz=zz[:,None]+np.sin(ang)[:,None]*l[:,None]*u-l[:,None]*.12*u*u
    Q=np.stack([sg*px,np.full_like(px,-.2),pz],-1).reshape(-1,3); h=ray(bv,Q,np.tile([0,1.,0],(len(Q),1)),.4); Q[:,1]=-.2+h-.0003-.0007*np.tile(np.sin(u*np.pi*.8),n)
    c=srgb('#5b4238')*rng.uniform(.8,1.2,n)[:,None]; brow.append(fibers(Q.reshape(n,5,3),np.full(n,.00013),c,wone(n*15,'head')))
# ---- 眼球：巩膜球 + 凹陷虹膜 + 透明角膜，全部实体
ey=[];cor=[]
for s in 'lr':
    c0,r=E[s]; R=r*.995; ir=.0070; a0=np.arcsin(ir/R); K=64
    def ring(rad,y): q=np.arange(K)*2*np.pi/K; return np.stack([c0[0]+rad*np.cos(q),np.full(K,c0[1]+y),c0[2]+rad*np.sin(q)],1)
    rows=[];cs=[]; ylim=-R*np.cos(a0)
    for a in np.linspace(np.pi*.97,a0,26): rows.append(ring(R*np.sin(a),-R*np.cos(a))); w=ss(a0+.45,a0,a); cs.append(np.tile(srgb('#efe6e0')*(1-.10*w),(K,1)))
    limb=srgb('#1d120e');mid=srgb('#4a3227');inn=srgb('#6e4f3c'); fib=rng.uniform(.65,1.25,K)
    for f,c in ((.985,limb),(.93,limb*.6+mid*.4),(.82,mid),(.68,mid*.7+inn*.3),(.54,inn),(.50,inn*.6),(.46,limb*.1)):
        rows.append(ring(ir*f,ylim+.0010*(1-f)+.0002)); cs.append(c[None]*(fib[:,None] if .4<f<.95 else np.ones((K,1))))
    for f in (.44,.24,.02): rows.append(ring(ir*f,ylim+.0011)); cs.append(np.tile(limb*.05,(K,1)))
    g=grid(np.array(rows)); g['col']=np.concatenate(cs); g['W']=wone(len(g['co']),f'eye_{s}'); ey.append(g)
    rows=[ring(ir*1.05*f,ylim-.0002-.0019*(1-f*f)) for f in (1,.9,.75,.55,.35,.15,.02)]; g=grid(np.array(rows)); g['col']=np.ones((len(g['co']),3)); g['W']=wone(len(g['co']),f'eye_{s}'); cor.append(g)
def orient(g,cen):
    n=tn(g['co'],g['tri']); c=g['co'][g['tri']].mean(1)-cen; 
    if (n*c).sum()<0: g['tri']=g['tri'][:,::-1]
for g,h,s in zip(ey,cor,'lr'): orient(g,E[s][0]); orient(h,E[s][0])
cart['co'][:,1]+=.0013; cart['col']=np.tile(srgb('#dba596'),(len(cart['co']),1)); cart.pop('lid'); m.pop('lid')
P=dict(skin=m,caruncle=cart,eyes=cat(ey),cornea=cat(cor),lash=cat(lash),brow=cat(brow))
save(OUT+'/p_body.npz',P); np.save(OUT+'/lm2.npy',lm2); json.dump({k:v.tolist() for k,v in J.items()},open(OUT+'/J.json','w'))
print({k:(len(v['co']),len(v['tri'])) for k,v in P.items()})

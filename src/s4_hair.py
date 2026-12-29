# 阶段4：长发、刘海、发帽、毛尾巴；裁掉被衣服和头发盖住的皮肤
import sys,os,json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib import *
OUT=sys.argv[sys.argv.index('--')+1]; rng=np.random.default_rng(11)
B=load(OUT+'/p_body.npz'); C=load(OUT+'/p_cloth.npz'); J={k:np.array(v) for k,v in json.load(open(OUT+'/J2.json')).items()}; lm=np.load(OUT+'/lm2.npy')
sk=B['skin']; hc=np.array([0,.004,(J['head'][2]+sk['co'][:,2].max())/2+.012]); print('head centre',hc,'top',sk['co'][:,2].max())
# ---- 碰撞体：手臂放下后的姿势
R={'upperarm_l':rot([0,1,0],np.radians(23)),'upperarm_r':rot([0,1,0],-np.radians(23))}
for i in range(3):
    for c in HAIRC: J[f'hair_{c}_{i}']=np.array([{'bl':.075,'bc':0,'br':-.075,'fl':.105,'fr':-.105}[c],.10 if c[0]=='b' else -.10,[1.40,1.27,1.14][i]])
tb=np.array([0,.0,.962]); r_=ray(bvh(C['skirt']['co'],C['skirt']['tri']),np.array([[0,.4,.962]]),np.array([[0,-1.,0]]),1)[0]; tb[1]=.4-r_; TL=.62; td=np.array([0,np.cos(np.radians(50)),-np.sin(np.radians(50))])
for i in range(NTAIL): J[f'tail_{i:02d}']=tb-td*.012+td*TL*i/NTAIL
M=fk(J,R); pb=lbs(sk['co'],sk['W'],M); ps=lbs(C['shirt']['co'],C['shirt']['W'],M)
lo=np.array([-.30,-.26,.86]); h=.009; dim=np.array([67,60,104]); g=np.stack(np.meshgrid(*[lo[k]+h*np.arange(dim[k]) for k in range(3)],indexing='ij'),-1).reshape(-1,3)
def sd(co,tri,lim=None):
    L,n,_,D=near(bvh(co,tri),g); s=((g-L)*n).sum(1); d=np.where(s<0,-D,D); return d if lim is None else np.where((d<0)&(D>lim),D,d)
S=np.minimum(sd(pb,sk['tri']),np.minimum(sd(ps,C['shirt']['tri'],.03),sd(C['skirt']['co'],C['skirt']['tri'],.03))).reshape(dim); 
GR=np.stack(np.gradient(S,h),-1)
def samp(P,F):
    q=np.clip((P-lo)/h,0,dim-1.001); i=q.astype(int); f=q-i; o=0
    for a in (0,1):
        for b in (0,1):
            for c in (0,1): w=((f[...,0] if a else 1-f[...,0])*(f[...,1] if b else 1-f[...,1])*(f[...,2] if c else 1-f[...,2])); o=o+(w[...,None] if F.ndim==4 else w)*F[i[...,0]+a,i[...,1]+b,i[...,2]+c]
    return o
# ---- 发根
hv=bvh(sk['co'],sk['tri']); brow=lm[[10,26],2].mean(); top=sk['co'][:,2].max()
def scalp(az,el): # az: 0=正前(-y)，el: 仰角
    d=np.stack([np.sin(az)*np.cos(el),-np.cos(az)*np.cos(el),np.sin(el)],-1); H=ray(hv,hc+d*.3,-d,.4); return hc+d*(.3-H)[:,None],d
def hairline(az):  # 各方位发际线仰角
    return np.interp(np.abs(az),[0,.5,.95,1.35,1.7,2.3,3.1416],[.66,.60,.34,.05,-.30,-.62,-.70])
cap_f=None; c=sk['co']-hc; az=np.arctan2(c[:,0],-c[:,1]); el=np.arctan2(c[:,2],np.hypot(c[:,0],c[:,1])); headw=sk['W'][:,BI['head']]+sk['W'][:,BI['neck_02']]+sk['W'][:,BI['neck_01']]
fcap=np.where((headw>.6)&(np.linalg.norm(c,axis=1)<.17),el-hairline(az)-.02,-1)
cap=sub(dict(co=sk['co'],tri=sk['tri'],W=sk['W'],f=fcap),(fcap[sk['tri']]>-.2).all(1)); cap['co']=cap['co']+vnorm(cap['co'],cap['tri'])*(.0022+.004*ss(0,.35,cap['f'])[:,None]+.0095*ss(1.650,1.686,cap['co'][:,2])[:,None]); cap=clip(cap,cap['f']); cap['col']=np.tile(srgb('#1c110d'),(len(cap['co']),1)); cap.pop('f')
cap['W']=wone(len(cap['co']),'head'); cap['nrm']=vnorm(cap['co'],cap['tri']); cap['dir']=np.tile([0,0,-1.],(len(cap['co']),1))
# ---- 模拟：定长链 + 重力 + 碰撞 + 导向
def proj(P,off,k0=0):
    D=samp(P,S)-off; G=samp(P,GR); G/=np.maximum(np.linalg.norm(G,axis=-1,keepdims=True),1e-6); return P+G*np.maximum(-D,0)[...,None],G
def sim(root,az,el,d,L,layer,ze,K=22,it=130,PIN=8):
    n=len(root); t=np.arange(K)/(K-1); wk=np.interp(t[1:],[0,.35,1],[.42,1,1.3]); sg=L[:,None]*wk/wk.sum(); P=np.empty((n,K,3)); P[:,0]=root; v=flow(az,el,d); s_=np.cumsum(np.c_[np.zeros(n),sg],1)
    off=layer[:,None]*ss((-.022-.07*ss(.95,1.45,el))[:,None],.045,s_)+.002
    P[:,0]=root+d*off[:,:1]*ss(.95,1.45,el)[:,None]
    for k in range(1,K):   # 先贴着头皮表面一步步走
        c=P[:,k-1]-hc; aa=np.arctan2(c[:,0],-c[:,1]); aa=np.where(np.abs(c[:,0])<.012,np.sign(az)*np.maximum(np.abs(aa),.02),aa); ee=np.arctan2(c[:,2],np.hypot(c[:,0],c[:,1])); f=flow(aa,ee,norm(c)); g=ss(.10,.17,np.linalg.norm(c,axis=1)+np.maximum(-c[:,2],0))
        v=norm(v*.55+f*(1-g)[:,None]*.6+np.array([0,0,-1.])*(.12+.6*g)[:,None]); Q=P[:,k-1]+v*sg[:,k-1:k]; Q2,G=proj(Q,off[:,k]); Q2=Q2-G*(np.maximum(samp(Q2,S)-off[:,k]*1.05,0)*.85*(1-g)*ss(1.52,1.57,Q2[:,2]))[:,None]
        fc=ss(-.03,-.06,Q2[:,1])*ss(1.665,1.63,Q2[:,2]); Q2[:,0]+=np.sign(az)*np.maximum(.070-np.abs(Q2[:,0]),0)*fc*.7; v=norm(Q2-P[:,k-1]); P[:,k]=P[:,k-1]+v*sg[:,k-1:k]
    for _ in range(3): P[:,1:-1]=(P[:,:-2]+P[:,2:]+2*P[:,1:-1])/4; P[:,1:]=proj(P[:,1:],off[:,1:]*.95)[0]
    pin=P[:,:PIN].copy(); V=P.copy(); seg=np.linalg.norm(P[:,1:]-P[:,:-1],axis=2)
    for s in range(it):
        v=(P-V)*.86; V=P.copy(); P=P+v; P[...,2]-=.0011; z=P[...,2]
        lowr=ss(1.475,1.43,z)*ss(1.30,1.36,z); P[...,1]+=lowr*FR[:,None]*-.0007; tx=TX[:,None]; P[...,0]+=ss(1.45,1.22,z)*(tx-P[...,0])*.014
        fz_=ss(1.42,1.45,z)*ss(1.64,1.60,z)*ss(-.02,-.05,P[...,1]); xx=np.abs(P[...,0]); P[...,0]+=np.sign(TX)[:,None]*np.maximum(.078-xx,0)*fz_*.6
        P[:,:PIN]=pin
        for _ in range(6):
            for a in (0,1):
                e=P[:,1+a::2]-P[:,a:-1:2][:, :P[:,1+a::2].shape[1]]; l=np.linalg.norm(e,axis=2,keepdims=True); c=e*(1-seg[:,a::2][:,:e.shape[1],None]/np.maximum(l,1e-6))*.5; m_=e.shape[1]; P[:,a:-1:2][:,:m_]+=c; P[:,1+a::2]-=c
            P[:,:PIN]=pin
        Q,_=proj(P[:,PIN:],off[:,PIN:]); V[:,PIN:]+=(Q-P[:,PIN:])*.8; P[:,PIN:]=Q
    for _ in range(4): P[:,2:-1]=(P[:,1:-2]+P[:,3:]+2*P[:,2:-1])/4
    P[:,2:]=proj(P[:,2:],off[:,2:]*.85)[0]
    # 按目标高度修剪发尾，再均匀重采样
    return trim(P,ze)
def trim(P,ze,Ko=None):
    n,K=P.shape[:2]; Ko=Ko or K
    o=np.empty((n,Ko,3))
    for i in range(n):
        q=P[i]; k=np.where(q[:,2]<ze[i])[0]; k=k[0] if len(k) else K-1; j=max(k,3); f=np.clip((q[j-1,2]-ze[i])/max(q[j-1,2]-q[j,2],1e-6),.05,1); u=np.linspace(0,1,Ko)**1.45*(j-1+f); i0=np.minimum(u.astype(int),K-2); r_=(u-i0)[:,None]; o[i]=q[i0]*(1-r_)+q[i0+1]*r_
    return o
def norm(v): return v/np.maximum(np.linalg.norm(v,axis=1,keepdims=True),1e-9)
def flow(az,el,d): # 发流：从中缝往两侧、往下
    side=np.sign(az)+(az==0); bk=ss(.1,-.5,np.cos(az))[:,None]; lat=np.stack([side*np.ones_like(az),0*az,0*az],1)*(1-bk)+np.stack([np.sin(az),-np.cos(az),0*az],1)*bk; t=lat*ss(.6,1.3,el)[:,None]+np.array([0,0,-1.])*(1-.6*ss(.6,1.3,el))[:,None]; t-=d*(t*d).sum(1,keepdims=True); t/=np.linalg.norm(t,axis=1,keepdims=True); return t
def norm(v): return v/np.linalg.norm(v,axis=1,keepdims=True)
def strands(P,w0,m,flat,col,jit=0,taper=.55,W=None):
    n,K=P.shape[:2]; t=np.linspace(0,1,K); T=np.gradient(P,axis=1); T/=np.maximum(np.linalg.norm(T,axis=2,keepdims=True),1e-9); G=samp(P,GR); a=np.cross(T,G); a/=np.maximum(np.linalg.norm(a,axis=2,keepdims=True),1e-9)
    for _ in range(3): a[:,1:-1]=(a[:,:-2]+a[:,2:]+2*a[:,1:-1])/4
    a/=np.maximum(np.linalg.norm(a,axis=2,keepdims=True),1e-9); b=np.cross(a,T); prof=np.clip(np.minimum(.42+t*16,1)*np.clip((1-t)/taper,0,1)**.7,.02,1)
    w=w0[:,None]*prof[None]; q=(np.arange(m)+.5)*2*np.pi/m; V=np.stack([P+a*(np.cos(x)*w)[...,None]+b*(np.sin(x)*w*flat)[...,None] for x in q],2); idx=np.arange(n*K*m).reshape(n,K,m); ts=[]
    for j in range(m): A,Bb,Cc,D=idx[:,:-1,j],idx[:,:-1,(j+1)%m],idx[:,1:,j],idx[:,1:,(j+1)%m]; ts+=[np.stack([A,Bb,D],-1).reshape(-1,3),np.stack([A,D,Cc],-1).reshape(-1,3)]
    o=dict(co=V.reshape(-1,3),tri=np.concatenate(ts)); Gn=G/np.maximum(np.linalg.norm(G,axis=2,keepdims=True),1e-9); Gn=Gn-T*(Gn*T).sum(2,keepdims=True); Gn/=np.maximum(np.linalg.norm(Gn,axis=2,keepdims=True),1e-9)
    tb_=np.stack([a*np.cos(x)+b*np.sin(x) for x in q],2); nr=tb_*.42+Gn[:,:,None]*.75; o['nrm']=(nr/np.maximum(np.linalg.norm(nr,axis=3,keepdims=True),1e-9)).reshape(-1,3)
    ao=np.repeat((.42+.58*ss(.001,.021,samp(P,S))).reshape(-1),m); cc=col[:,None]*(1+.55*ss(.35,1,t))[None,:,None]*np.array([1.06,1,.97])**ss(.3,1,t)[None,:,None]; o['col']=np.repeat(cc.reshape(-1,3),m,0)*ao[:,None]; o['dir']=np.repeat(T.reshape(-1,3),m,0)
    v=(o['co'][o['tri'][:,0]]*tn(o['co'],o['tri'])).sum(); cen=np.repeat(P.reshape(-1,3),m,0); s=(tn(o['co'],o['tri'])*(o['co'][o['tri']].mean(1)-cen[o['tri'][:,0]])).sum()
    if s<0: o['tri']=o['tri'][:,::-1]
    return o
def hw(co,front,headonly=False):
    n=len(co); w=np.zeros((n,NB),np.float32)
    if headonly: w[:,BI['head']]=1; return w
    z=co[:,2]; h_=ss(1.395,1.505,z); a1=ss(1.33,1.21,z); a2=ss(1.20,1.08,z); lv=[(1-a1),a1*(1-a2),a1*a2]
    x=co[:,0]; fr=front; bl=ss(0,.075,x); br=ss(0,-.075,x); bc=1-bl-br; fl=(x>0)*1.
    for i in range(3):
        for c,k in (('bl',bl*(1-fr)),('br',br*(1-fr)),('bc',bc*(1-fr)),('fl',fl*fr),('fr',(1-fl)*fr)): w[:,BI[f'hair_{c}_{i}']]+=(1-h_)*lv[i]*k
    w[:,BI['head']]+=h_; return w
base=srgb('#231713')
def color(n): return base*rng.uniform(.62,1.35,(n,1))*np.array([1,1,1])+rng.uniform(0,1,(n,1))**5*np.array([.030,.013,.008])
out=[]; 
def longhair(n,thin):
    global FR,TX
    d=rng.normal(size=(n*6,3)); d/=np.linalg.norm(d,axis=1,keepdims=True); a=np.arctan2(d[:,0],-d[:,1]); e=np.arcsin(d[:,2]); up=rng.uniform(0,1,len(a))<.45+.55*ss(.2,1.2,e)
    ok=(e>hairline(a)+.02)&~((np.abs(a)<.60)&(e<hairline(a)+.30))&up; a,e=a[ok],e[ok]; r,d=scalp(a,e); ok=np.isfinite(r).all(1)&(np.linalg.norm(r-hc,axis=1)<.16); a,e,r,d=[q[ok][:n] for q in (a,e,r,d)]
    k=int(n*.20); yy=rng.uniform(-.062,.060,k); xx=rng.choice([-1,1],k)*(.0015+.016*rng.uniform(0,1,k)**1.4); H=ray(hv,np.stack([xx,yy,np.full(k,hc[2]+.3)],1),np.tile([0,0,-1.],(k,1)),.4); r2=np.stack([xx,yy,hc[2]+.3-H],1); d2=(r2-hc)/np.linalg.norm(r2-hc,axis=1,keepdims=True); a2=np.arctan2(d2[:,0],-d2[:,1]); a2=np.where(np.abs(a2)<.25,np.sign(xx)*rng.uniform(.55,.95,k),a2); e2_=np.arcsin(d2[:,2])
    a,e,r,d=np.r_[a,a2],np.r_[e,e2_],np.r_[r,r2],np.r_[d,d2]; n=len(a)
    f=(np.abs(a)<rng.uniform(1.05,1.6,n)); s=np.sign(a); u=(e-hairline(a))/(1.5-hairline(a))
    FR=np.where(f,1.,-.8); TX=np.where(f,s*rng.uniform(.092,.166,n),np.where(np.abs(a)>2.7,rng.uniform(-.07,.07,n),s*rng.uniform(.02,.152,n)))
    ze=np.where(f,np.clip(rng.normal(1.128,.026,n),1.075,1.19),np.clip(rng.normal(1.012,.026,n),.965,1.09)); L=(r[:,2]-ze)*1.10+.09+u*.05; layer=.005+(.0300*u**.70*(1-.62*ss(.62,1.,u))+.006*np.exp(-(a/1.0)**2))*(np.minimum(rng.uniform(.35,1.35,n),1)+rng.uniform(-.04,.04,n)); layer=layer*(.80 if thin else 1)
    P=sim(r+d*.0005,a,e,d,L,layer,ze); bad=((P[...,1]<-.01)&(np.abs(P[...,0])<.046)&(P[...,2]>1.18)&(P[...,2]<1.50)).any(1)|(np.sign(P[:,-1,0])!=np.sign(TX))&(np.abs(P[:,-1,0])>.03)&f; bad|=((P[...,1]<-.035)&(np.abs(P[...,0])<.061)&(P[...,2]>1.44)&(P[...,2]<1.605)).any(1); low=P[:,-7:,1].mean(1); nf_=low<-.015; P=trim(P,np.where(nf_,np.maximum(ze,1.056+.05*rng.uniform(0,1,n)),ze),22); f=nf_; bad|=((P[...,1]<0)&(np.abs(P[...,0])<np.where(P[...,2]<1.165,.086,.074))&(P[...,2]<1.19)).any(1); P,f,n=P[~bad],f[~bad],int((~bad).sum())
    T_=np.diff(P,axis=1); T_/=np.maximum(np.linalg.norm(T_,axis=2,keepdims=True),1e-9); kink=(T_[:,2:-1]*T_[:,1:-2]).sum(2).min(1)<np.cos(np.radians(38)); a=a[~bad]; print('折角发丝剔除',int(kink.sum()),'/',n); P,f,a,n=P[~kink],f[~kink],a[~kink],int((~kink).sum()); bad=np.zeros(n,bool)
    k=np.linspace(0,1,P.shape[1]); ph=a[~bad][:,None]*2.3+rng.normal(0,.45,n)[:,None]; am=rng.uniform(.003,.0085,n)[:,None]*ss(.12,.6,k)
    P[...,0]+=np.sin(k*8.5+ph)*am; P[...,1]+=np.cos(k*7.3+ph*1.3)*am*.8; P[:,2:]=proj(P[:,2:],np.full(P[:,2:].shape[:2],.0080))[0]
    w=rng.uniform(.0021,.0054,n) if not thin else rng.uniform(.0005,.0010,n)
    if thin: k=np.linspace(0,1,P.shape[1]); P[...,0]+=np.sin(k*rng.uniform(4,9,n)[:,None]+rng.uniform(0,6,n)[:,None])*.006*k; P[...,1]+=np.sin(k*rng.uniform(4,9,n)[:,None]+rng.uniform(0,6,n)[:,None])*.005*k; q=np.maximum(.0075-samp(P,S),0); G=samp(P,GR); P=P+G/np.maximum(np.linalg.norm(G,axis=2,keepdims=True),1e-6)*q[...,None]
    o=strands(P,w,3,.9 if thin else .5,color(n),taper=.7); o['W']=hw(o['co'],np.repeat(f*1.,P.shape[1]*3)); return o,P
o,PL=longhair(1950,False); out.append(o); o,_=longhair(520,True); out.append(o)
print('long',PL.shape,'zmin',PL[...,2].min(),'width@1.55',np.ptp(PL[np.abs(PL[...,2]-1.55)<.01][:,0]))
# ---- 空气刘海 + 两侧修脸
def bangs(n,thin,side):
    s=rng.choice([-1,1],n); 
    if side: a=s*rng.uniform(.42,.80,n); L=rng.uniform(.18,.30,n)
    else: a=s*rng.uniform(.0,.62,n); m_=rng.uniform(0,1,n)<.16; a=np.where(m_,rng.uniform(-.13,.13,n),a); L=np.interp(np.abs(a),[0,.3,.62],[.112,.120,.150])*rng.uniform(.86,1.08,n)
    bk=rng.uniform(0,1,n)**.8*(.95 if not side else .55); e=np.minimum(hairline(a)+.08+bk,1.5); L=L+np.maximum(bk-.1,0)*.088; r,d=scalp(a,e); K=20; t=np.linspace(0,1,K); 
    sx=np.where(np.abs(a)<.24,rng.uniform(-1,1,n),s); fw=np.stack([sx*(.03+.95*np.abs(a)),-np.ones(n)*1.0,0*a+.25],1); fw/=np.linalg.norm(fw,axis=1,keepdims=True); d0=fw*.75+d*.45; d0/=np.linalg.norm(d0,axis=1,keepdims=True)
    P=np.empty((n,K,3)); P[:,0]=r-d*.001; v=d0.copy(); sg=(L/(K-1))[:,None]; lf=rng.uniform(.5,1.,n); P[:,0]+=d*(.004+.013*ss(1.652,1.688,r[:,2]))[:,None]; out_=np.stack([np.where(np.abs(a)<.16,sx*.10,s*np.interp(np.abs(a),[0,.3,.8],[.0,.11,.26])),0*a,0*a],1)
    for k in range(1,K):
        v=v+np.array([0,0,-.34])+out_*(.10+.16*t[k])+np.array([0,.05,0])*(t[k]>.45); v/=np.linalg.norm(v,axis=1,keepdims=True); P[:,k]=P[:,k-1]+v*sg
        off=.004+lf*.007*(1 if not side else 1.3)+.0135*ss(1.652,1.688,P[:,k,2]); D=samp(P[:,k],S)-off; G=samp(P[:,k],GR); G/=np.maximum(np.linalg.norm(G,axis=1,keepdims=True),1e-6); q=np.maximum(-D,0); 
        if k>1: P[:,k]+=G*q[:,None]
    for _ in range(2): P[:,1:-1]=(P[:,:-2]+P[:,2:]+2*P[:,1:-1])/4
    w=rng.uniform(.0004,.0008,n) if thin else rng.uniform(.0009,.0021,n); o=strands(P,w,3,.9 if thin else .4,color(n),taper=.75); o['W']=hw(o['co'],0,True); return o
bg= [bangs(720,False,False),bangs(380,True,False),bangs(300,False,True),bangs(130,True,True)]
hair=cat(out); bgs=cat(bg)
# 飞出轮廓的孤立发丝剔除：离别的发丝太远的整根去掉
from mathutils import kdtree
def lone(h,K,r=.0095,need=5):
    C=h['co'].reshape(-1,3,3).mean(1); S_=len(C)//K; T=kdtree.KDTree(len(C)); [T.insert(c,i) for i,c in enumerate(C)]; T.balance(); bad=np.zeros(S_,bool)
    for i in range(S_):
        q=C[i*K:i*K+K]; m=0
        for c in q[(q[:,2]>1.22)][2:]: m+=len({j//K for _,j,_ in T.find_range(c,r)})<need
        bad[i]=m>=3
    print('孤立发丝剔除',int(bad.sum()),'/',S_); return np.repeat(~bad,K*3)
def keep(h,k): 
    m=np.cumsum(k)-1; n=len(k); o={a:(v[k] if len(v)==n else v) for a,v in h.items() if a!='tri'}; o['tri']=m[h['tri'][k[h['tri']].all(1)]]; return o
hair=keep(hair,lone(hair,22)); bgs=keep(bgs,lone(bgs,20,.012,4))
# ---- 尾巴：实心芯 + 真毛片
K=61; t=np.linspace(0,1,K); rad=.0195*np.interp(t,[0,.06,.5,.9,.97,1],[.80,.95,1.05,1.05,.75,.05]); A0=tb-td*.012; e1=np.array([1.,0,0]); e2=np.cross(td,e1); q=np.arange(20)*2*np.pi/20
G=A0+td*TL*t[:,None,None]+(np.cos(q)[None,:,None]*e1+np.sin(q)[None,:,None]*e2)*rad[:,None,None]; core=grid(G); 
if (tn(core['co'],core['tri'])*(core['co'][core['tri']].mean(1)-(A0+td*((core['co'][core['tri']].mean(1)-A0)@td)[:,None]))).sum()<0: core['tri']=core['tri'][:,::-1]
core['col']=np.tile(srgb('#0b090c'),(len(core['co']),1)); core['dir']=np.tile(td,(len(core['co']),1))
def tw(P):
    s=np.clip((P-A0)@td/TL*NTAIL-.5,0,NTAIL-1-1e-6); i=s.astype(int); f=s-i; f=f*f*(3-2*f); w=np.zeros((len(P),NB),np.float32); r=np.arange(len(P)); w[r,[BI[f'tail_{k:02d}'] for k in i]]+=1-f; w[r,[BI[f'tail_{min(k+1,NTAIL-1):02d}'] for k in i]]+=f; return w
nf=9500; tt=np.concatenate([rng.uniform(.012,.985,nf-700),rng.uniform(.93,1.0,700)]); ph=rng.uniform(0,2*np.pi,nf); rr=np.interp(tt,t,rad); n_=np.cos(ph)[:,None]*e1+np.sin(ph)[:,None]*e2; root=A0+td*(tt*TL)[:,None]+n_*(rr*.9)[:,None]; tip=ss(.93,1,tt)
ln=rng.uniform(.015,.027,nf)*np.interp(tt,[0,.05,1],[.55,1,1]); lift=rng.uniform(.38,.85,nf)*(1-.45*tip); side_=np.cross(td,n_); sw=rng.normal(0,.28,nf)
d1=td*np.cos(lift)[:,None]+n_*np.sin(lift)[:,None]+side_*sw[:,None]; d1/=np.linalg.norm(d1,axis=1,keepdims=True); d2=d1*.8+td*.55; d2/=np.linalg.norm(d2,axis=1,keepdims=True); bw=rng.uniform(.0006,.0012,nf)
wv=np.cross(d1,n_); wv/=np.linalg.norm(wv,axis=1,keepdims=True); mid=root+d1*(ln*.5)[:,None]; end=mid+d2*(ln*.5)[:,None]; V=np.stack([root-wv*bw[:,None],root+wv*bw[:,None],mid-wv*(bw*.8)[:,None],mid+wv*(bw*.8)[:,None],end],1); i=np.arange(nf*5).reshape(nf,5)
fur=dict(co=V.reshape(-1,3),tri=np.concatenate([i[:,[0,1,3]],i[:,[0,3,2]],i[:,[2,3,4]]])); cf=srgb('#15121a')*rng.uniform(.5,1.6,(nf,1)); fur['col']=(cf[:,None]*np.array([.45,.45,.9,.9,1.5])[None,:,None]).reshape(-1,3); fur['dir']=np.repeat(d1,5,0)
fur['nrm']=np.repeat(n_*.85+td*.25,5,0); fur['nrm']/=np.linalg.norm(fur['nrm'],axis=1,keepdims=True)
Wr=tw(root); fur['W']=np.repeat(Wr,5,0); core['W']=tw(core['co']); core['nrm']=vnorm(core['co'],core['tri'])
tail=cat([core,fur])
# 尾巴根部的布圈
q=np.arange(36)*2*np.pi/36; e=np.arange(10)*2*np.pi/10; sb=bvh(C['skirt']['co'],C['skirt']['tri']); rg=[]
for x in q:
    p=np.array([np.cos(x)*.0195,.4,tb[2]+np.sin(x)*.0225]); y=.4-ray(sb,p[None],np.array([[0,-1.,0]]),1)[0]; o_=np.array([np.cos(x),0,np.sin(x)]); rg.append([[*(np.array([p[0],y,p[2]])+o_*.0032*np.cos(k)+np.array([0,1,0])*(.0028*np.sin(k)+.0004))] for k in e])
ring=grid(np.array(rg).transpose(1,0,2)[np.r_[np.arange(10),0]]); cen=ring['co'].mean(0)
if (tn(ring['co'],ring['tri'])[:,1]*np.sign(ring['co'][ring['tri']].mean(1)[:,1]-cen[1])).sum()<0: ring['tri']=ring['tri'][:,::-1]
ring['W']=wone(len(ring['co']),'pelvis'); ring['col']=np.tile(srgb('#17161a'),(len(ring['co']),1)); ring['uv']=np.zeros((len(ring['co']),2)); C['skirt']=cat([C['skirt'],ring])
# ---- 裙腰一带的皮肤和安全裤只跟骨盆走，不被大腿带着鼓出来
for q in (sk,C['shorts']):
    z_=q['co'][:,2]; aw_=q['W'][:,[i for i,b in enumerate(BONES) if b.split('_')[0] in('upperarm','lowerarm','hand','thumb','index','middle','ring','pinky')]].sum(1); k=(ss(1.078,1.050,z_)*ss(.955,1.0,z_)*(aw_<.05))[:,None]
    q['W']=(q['W']*(1-k)+wone(len(z_),'pelvis')*k).astype(np.float32)
C['shorts']=clip(C['shorts'],.905-C['shorts']['co'][:,2])   # 裙内看不到的上半截去掉
# ---- 裁掉盖住的皮肤
co,tri=sk['co'],sk['tri']; N=vnorm(co,tri); cov=np.zeros(len(co),bool)
for m,dist in ((C['shirt'],.06),(C['skirt'],.075)): cov|=np.isfinite(ray(bvh(m['co'],m['tri']),co+N*.0004,N,dist))
armw=sk['W'][:,[i for i,b in enumerate(BONES) if b.split('_')[0] in('upperarm','lowerarm','hand','thumb','index','middle','ring','pinky')]].sum(1); cov|=(co[:,2]>.835)&(co[:,2]<1.05)&(armw<.05); cov&=(co[:,2]<1.42); e_,_=edges(tri)
def grow(q,n):
    for _ in range(n): z=q.copy(); np.logical_or.at(z,e_[:,0],q[e_[:,1]]); np.logical_or.at(z,e_[:,1],q[e_[:,0]]); q=z
    return q
cov=~grow(~cov,1); cs=~grow(~(fcap>.0),7); kill=cov|cs; keep=~kill[tri].all(1); print('skin tris',len(tri),'->',keep.sum()); ns=vnorm(co,tri); sk['nrm']=ns; B['skin']=sub(sk,keep)
save(OUT+'/p_body2.npz',B); save(OUT+'/p_cloth2.npz',C); save(OUT+'/p_hair.npz',dict(cap=cap,hair=hair,bangs=bgs,tail=tail)); json.dump({k:np.asarray(v).tolist() for k,v in J.items()},open(OUT+'/J3.json','w'))
print({k:(len(v['co']),len(v['tri'])) for d in (B,C,dict(cap=cap,hair=hair,tail=tail)) for k,v in d.items()})

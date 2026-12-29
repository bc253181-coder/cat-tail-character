# 自检：逐帧蒙皮，量穿模深度和三角形拉伸。用法 -- OUT 动作名… ；结果写 chk_动作.json
import sys,os,json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib import *
a=sys.argv[sys.argv.index('--')+1:]; O=a[0]; PO=json.load(open(O+'/poses.json')); O+='/fin' if os.path.isdir(O+'/fin') else ''; UPD=json.load(open(O+'/J3.json'))['_prop'][2]; P={}; [P.update(load(O+'/'+f)) for f in ('p_body2.npz','p_cloth2.npz','p_hair.npz')]; rng=np.random.default_rng(1); P['hair']=cat([P['hair'],P.pop('bangs')])
G=lambda *n:[BI[b] for b in BONES if any(b==x or b.startswith(x+'_') for x in n)]
def part(m,bones,th=.5):   # 按权重取子网格
    w=m['W'][:,bones].sum(1)>th; k=w[m['tri']].all(1); return sub(m,k) if k.any() else None
def pts(m,n,q=None):
    i=np.arange(len(m['co'])) if q is None else np.where(q)[0]; i=i if len(i)<=n else rng.choice(i,n,False); return dict(co=m['co'][i],W=m['W'][i])
def sided(x): 
    return [i for i in x]
sk=P['skin']; S={}
full=load(O+'/p_body.npz')['skin']; FB=bvh(full['co'],full['tri'])
def outer(m):   # 只留朝外的一层布（去掉翻边内层）
    c=m['co'][m['tri']].mean(1); n=tn(m['co'],m['tri']); n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12); L,nb,_,_=near(FB,c); d=c-L; d/=np.maximum(np.linalg.norm(d,axis=1,keepdims=True),1e-9); return sub(m,((n*d).sum(1)>.15)&((n*nb).sum(1)>-.2))
sh=outer(P['shirt']); SKO=outer(P['skirt'])
for s,g in (('左','l'),('右','r')):
    S['臂'+s]=part(sk,[BI[b] for b in BONES if b.endswith('_'+g) and b.split('_')[0] in('upperarm','lowerarm','hand','thumb','index','middle','ring','pinky')]); S['腿'+s]=part(sk,[BI[b] for b in BONES if b in(f'thigh_{g}',f'calf_{g}',f'foot_{g}',f'ball_{g}')])
    S['袖'+s]=part(sh,[BI[f'upperarm_{g}'],BI[f'lowerarm_{g}']],.75); S['手'+s]=part(sk,[BI[b] for b in BONES if b.endswith('_'+g) and b.split('_')[0] in('hand','thumb','index','middle','ring','pinky')]); S['前臂'+s]=part(sk,[BI[f'lowerarm_{g}']])
S['衣身']=part(sh,[BI[b] for b in BONES if b.startswith('spine') or b=='pelvis'],.6); S['头颈']=part(sk,[BI['head'],BI['neck_01'],BI['neck_02']]); S['裙']=SKO; S['安全裤']=P['shorts']; S['丝袜']=P['stocking']
nr=len(P['skirt']['co'])
tail=P['tail']; core=tail['co'][:1220],tail['W'][:1220]; tc=dict(co=core[0][61:],W=core[1][61:])   # 芯
zt=((tail['co'][:1220]-J0) if False else tail['co'][:1220]); 
hair=P['hair']; _r=hair['co'].reshape(-1,3,3); vis=np.repeat(np.linalg.norm(_r-_r[:,:1],axis=2).max(1)>1e-7,3); hp=pts(hair,5200,vis); fr=pts(hair,2600,vis&(hair['co'][:,2]<1.40+UPD))   # 粗细为 0 的隐藏发丝不查
sample={k:pts(v,900) for k,v in S.items() if v is not None}
# (名称, 被检查的点, 作为实体的网格, 容许毫米, 只看多近的面)
T=[('大腿/安全裤穿出裙子','out',('腿左','腿右','安全裤'),'裙',0.5)]
T+=[('两腿互穿','in',('腿左',),'腿右',2),('手臂穿裙子','in',('臂左','臂右'),'裙',3),('手臂穿衣身','in',('前臂左','前臂右','手左','手右'),'衣身',3),('袖子穿衣身','in',('袖左','袖右'),'衣身',16),('尾巴穿腿','in',('尾',),'腿左',1),('尾巴穿腿','in',('尾',),'腿右',1),('尾巴穿裙子','in',('尾',),'裙',2),('尾巴穿手','in',('尾',),'臂左',1),('尾巴穿手','in',('尾',),'臂右',1)]
T+=[('头发穿头颈','in',('发',),'头颈',2.5),('头发穿衣身','in',('发下',),'衣身',5),('头发穿裙子','in',('发下',),'裙',5),('头发穿手臂','in',('发下',),'臂左',5),('头发穿手臂','in',('发下',),'臂右',5),('头发穿袖子','in',('发下',),'袖左',12),('头发穿袖子','in',('发下',),'袖右',12)]
for s,g in (('左','l'),('右','r')):
    a_,b_=[np.array(json.load(open(O+'/J3.json'))[f'{x}_{g}']) for x in ('upperarm','lowerarm')]; m=S['袖'+s]; t=((m['co']-a_)@(b_-a_))/((b_-a_)@(b_-a_)); sample['袖'+s]=pts(m,900,t>.38)   # 腋下褶皱处布料叠在一起，不算
sample['尾']=tc; sample['发']=hp; sample['发下']=fr
body=pts(sk,1500,(sk['co'][:,2]>1.12+UPD)&(sk['co'][:,2]<1.36+UPD)); 
def closed(b,p,dirs): # 奇偶法判断点是否在封闭体内（多方向多数表决）
    c=0
    for d in dirs:
        n=0; q=Vector(p)
        for _ in range(12):
            h=b.ray_cast(q,d,3)
            if h[0] is None: break
            n+=1; q=h[0]+d*1e-5
        c+=n%2
    return c*2>len(dirs)
EDGE={}
def rim(k):   # 开口布料的边缘面：最近点落在边缘时，里外无法判断，不计
    if k not in EDGE: t=S[k]['tri']; e,c=edges(t); v=np.zeros(len(S[k]['co']),bool); v[e[c==1].ravel()]=1; EDGE[k]=v[t].any(1) if k in('裙','衣身') else np.zeros(len(t),bool)
    return EDGE[k]
def depth(b,X,maxd=.05,k=None):   # 点在网格内的深度（最近面法线判断）
    L,n,I,D=near(b,X); D=np.where(rim(k)[I],9,D); s=((X-L)*n).sum(1); return np.where((s<0)&(D<maxd)&(np.abs(s)>.8*D),D,0)
res={}
E0={}
for k in ('skin','shirt','stocking','skirt'):
    m=P[k]; e,_=edges(m['tri']); l=np.linalg.norm(m['co'][e[:,0]]-m['co'][e[:,1]],axis=1); q=l>.0025; E0[k]=(e[q],l[q])
for act in a[1:]:
    R={}; 
    for f,fr_ in enumerate(PO[act]):
        A=np.array(fr_); M=np.zeros((len(A),4,4)); M[:,:3,:3]=A[:,:9].reshape(-1,3,3); M[:,:3,3]=A[:,9:]; M[:,3,3]=1
        BV={}; 
        def B(k):
            if k not in BV: BV[k]=bvh(lbs(S[k]['co'],S[k]['W'],M),S[k]['tri'])
            return BV[k]
        for nm,mode,src,dst,tol in T:
            for s0 in src:
                if s0 not in sample: continue
                X=lbs(sample[s0]['co'],sample[s0]['W'],M)
                if mode=='out':   # 裙内的东西跑到裙外：从骨盆轴向外看，点比裙面更远
                    pz=M[BI['pelvis']]; Y=(np.linalg.inv(pz)@np.c_[X,np.ones(len(X))].T).T[:,:3]; q=(Y[:,2]>.807+UPD)&(Y[:,2]<1.05+UPD); X=X[q]
                    if not len(X): continue
                    L,n,I,D=near(B(dst),X); sgn=((X-L)*n).sum(1); d=np.where((sgn>0)&(~rim(dst)[I])&(np.abs(sgn)>.8*D),D,0)
                elif s0=='发': d=depth(B(dst),X,.02,dst)
                else: d=depth(B(dst),X,.05,dst)
                if s0=='尾' and dst=='裙': d=d[180:] if len(d)>180 else d
                m=float(d.max()*1000) if len(d) else 0; c=int((d*1000>tol).sum()); r=R.setdefault(nm,[0,0,0,tol,'']); 
                if m>r[0]: r[0]=round(m,1); r[2]=f; r[4]=s0+'→'+dst+' '+str(np.round(X[d.argmax()],3).tolist())
                r[1]=max(r[1],round(100*c/max(len(d),1),2))
        # 地面
        X=lbs(sample['腿左']['co'],sample['腿左']['W'],M); 
        q=sk['co'][:,2]<.10; X=lbs(sk['co'][q],sk['W'][q],M); r=R.setdefault('脚底穿地',[0,0,0,7,'']); m=float(-X[:,2].min()*1000)
        if m>r[0]: r[0]=round(m,1); r[2]=f
        r[1]=max(r[1],round(100*float((X[:,2]<-.007).mean()),2)); R.setdefault('最低点mm',[]).append(round(float(X[:,2].min()*1000),1))
        for k,(e,l) in E0.items():
            m=P[k]; Y=lbs(m['co'],m['W'],M); z=np.linalg.norm(Y[e[:,0]]-Y[e[:,1]],axis=1)/l; r=R.setdefault('拉伸 '+k,[1,1,0]); 
            hi,lo=np.percentile(z,99.9),np.percentile(z,.1)
            if hi>r[0]: r[0]=round(float(hi),2); r[2]=f; i=z.argmax(); r.append(BONES[m['W'][e[i,0]].argmax()]) if len(r)<4 else r.__setitem__(3,BONES[m['W'][e[i,0]].argmax()])
            r[1]=round(min(r[1],float(lo)),2)
    res[act]=R
    print('==',act,len(PO[act]),'帧')
    for k,v in R.items():
        if k=='最低点mm': print('  最低点mm',v); continue
        bad=('拉伸' in k and (v[0]>2 or v[1]<.3)) or ('拉伸' not in k and v[0]>v[3]); print('  ','✗' if bad else '✓',k,v)

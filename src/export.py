# 写标准 GLB：网格 + 骨骼 + 蒙皮（位置 16 位量化，全身共用一套量化参数）
import sys,os,json,struct; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib import *
a=sys.argv[sys.argv.index('--')+1:]; O,OUTF=a[:2]; P={}; [P.update(load(O+'/'+f)) for f in ('p_body2.npz','p_cloth2.npz','p_hair.npz')]; J={k:np.array(v) for k,v in json.load(open(O+'/J3.json')).items()}
lo=np.min([m['co'].min(0) for m in P.values()],0)-.001; sc=float(max(np.max([m['co'].max(0) for m in P.values()],0)-lo)+.002)
buf=bytearray(); views=[]; acc=[]; meshes=[]; nodes=[]; mats=[]
CT={'u1':5121,'i1':5120,'i2':5122,'u2':5123,'f4':5126}
def add(arr,typ,target,norm=False,stride=None,mm=False):
    b=arr.tobytes(); 
    while len(buf)%4: buf.append(0)
    v=dict(buffer=0,byteOffset=len(buf),byteLength=len(b),target=target)
    if stride: v['byteStride']=stride
    buf.extend(b); views.append(v); n=len(arr); k=dict(bufferView=len(views)-1,componentType=CT[arr.dtype.str[1:]],count=n if typ!='SCALAR' else arr.size,type=typ)
    if norm: k['normalized']=True
    if mm: k['min']=[int(x) for x in arr[:,:3].min(0)]; k['max']=[int(x) for x in arr[:,:3].max(0)]
    acc.append(k); return len(acc)-1
def pad(x,w): return np.concatenate([x,np.zeros((len(x),w-x.shape[1]),x.dtype)],1)
def chunks(m,lim=65000,strand=0):
    if strand: t=m['tri']; q=t[:,0]//(strand*(lim//strand)); return [t[q==i] for i in range(q.max()+1)]   # 头发按整根切块
    if False: pass
    t=m['tri']; t=t[np.argsort(t.min(1),kind='stable')]; o=[]; s=0
    while s<len(t):
        base=t[s].min(); far=t.max(1)-base; k=np.where((np.arange(len(t))>=s)&(far>=lim))[0]; e=k[0] if len(k) else len(t); o.append((t[s:e])); s=e
    return o
tot=[0,0]; names=[]
for n,m in P.items():
    nr=m['nrm'] if 'nrm' in m else vnorm(m['co'],m['tri']); f=np.maximum(m['col'].max(0),1e-4); f=np.array([f.max()]*3) if n not in('stocking',) else np.ones(3); mats.append(dict(name=n,pbrMetallicRoughness=dict(baseColorFactor=[round(float(x),5) for x in f]+[1],metallicFactor=0,roughnessFactor=.6),doubleSided=n in('shirt','skirt','shorts','tail','lash','brow','hair')))
    pr=[]
    for t in chunks(m,strand=dict(hair=66,bangs=60).get(n,0)):
        u,inv=np.unique(t,return_inverse=True); t=inv.reshape(-1,3); W=m['W'][u]; o=np.argsort(-W,axis=1)[:,:4]; w=np.take_along_axis(W,o,1); w=w/w.sum(1,keepdims=True); q=np.floor(w*255+.5).astype(int); q[:,0]+=255-q.sum(1); o=np.where(q>0,o,0)
        at=dict(POSITION=add(pad(np.round((m['co'][u]-lo)/sc*65535).astype('<u2'),4),'VEC3',34962,stride=8,mm=True,norm=True))
        at['NORMAL']=add(pad(np.round(nr[u]*32767).astype('<i2'),4),'VEC3',34962,True,8) if n in('skin','eyes','shirt','skirt') else add(pad(np.round(nr[u]*127).astype('i1'),4),'VEC3',34962,True,4)
        at['COLOR_0']=add(np.concatenate([np.round(np.clip(m['col'][u]/f,0,1)*255).astype('u1'),np.full((len(u),1),255,'u1')],1),'VEC4',34962,True)
        at['JOINTS_0']=add(o.astype('u1'),'VEC4',34962); at['WEIGHTS_0']=add(q.astype('u1'),'VEC4',34962,True)
        if 'uv' in m and n in('shirt',): at['TEXCOORD_0']=add(m['uv'][u].astype('<f4'),'VEC2',34962)
        if 'dir' in m: at['_DIR']=add(pad(np.round(m['dir'][u]*127).astype('i1'),4),'VEC3',34962,True,4)
        pr.append(dict(attributes=at,indices=add(t.astype('<u2').reshape(-1),'SCALAR',34963),material=len(mats)-1)); tot[0]+=len(u); tot[1]+=len(t)
    meshes.append(dict(name=n,primitives=pr)); names.append(n)
for k in acc:   # 归一化位置的 min/max 用整数即可
    pass
NBASE=0; ch={b:[] for b in BONES}
for b in BONES:
    if PAR[b]: ch[PAR[b]].append(BI[b])
for b in BONES:
    t=J[b]-(J[PAR[b]] if PAR[b] else 0); d=dict(name=b,translation=[round(float(x),6) for x in t]); 
    if ch[b]: d['children']=ch[b]
    nodes.append(d)
ibm=np.zeros((NB,4,4),'<f4')
for b in BONES: M=np.eye(4); M[:3,:3]*=sc; M[:3,3]=lo-J[b]; ibm[BI[b]]=M.T
while len(buf)%4: buf.append(0)
views.append(dict(buffer=0,byteOffset=len(buf),byteLength=ibm.nbytes)); buf.extend(ibm.tobytes()); acc.append(dict(bufferView=len(views)-1,componentType=5126,count=NB,type='MAT4'))
mn=[]
for i,n in enumerate(names): nodes.append(dict(name='mesh_'+n,mesh=i,skin=0)); mn.append(len(nodes)-1)
nodes.append(dict(name='character',rotation=[-0.70710678,0,0,0.70710678],children=[BI['pelvis']]+mn))
g=dict(asset=dict(version='2.0',generator='custom numpy exporter'),extensionsUsed=['KHR_mesh_quantization'],extensionsRequired=['KHR_mesh_quantization'],scene=0,scenes=[dict(nodes=[len(nodes)-1])],nodes=nodes,meshes=meshes,materials=mats,skins=[dict(joints=list(range(NB)),inverseBindMatrices=len(acc)-1,skeleton=0)],accessors=acc,bufferViews=views,buffers=[dict(byteLength=len(buf))])
js=json.dumps(g,separators=(',',':')).encode(); js+=b' '*(-len(js)%4); buf+=b'\0'*(-len(buf)%4)
with open(OUTF,'wb') as fh: fh.write(struct.pack('<III',0x46546C67,2,28+len(js)+len(buf))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(buf),0x004E4942)+buf)
print('GLB',round(os.path.getsize(OUTF)/1e6,2),'MB 顶点',tot[0],'三角面',tot[1],{n:len(m['tri']) for n,m in P.items()})

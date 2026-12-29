# 阶段1：合并头和身体，辅助骨并回主骨，存成 npz
import bpy,sys,os,re,json
import numpy as np
from mathutils import Matrix
SP,OUT=sys.argv[sys.argv.index('--')+1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
def load(f):
    b=set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f); n=[o for o in bpy.data.objects if o not in b]
    return [o for o in n if o.type=='MESH'][0],[o for o in n if o.type=='ARMATURE'][0]
MAIN=re.compile(r'^(pelvis|spine_0[1-5]|neck_0[12]|head|(clavicle|upperarm|lowerarm|hand|thigh|calf|foot|ball)_[lr]|(thumb_0[123]|(index|middle|ring|pinky)_(0[123]|metacarpal))_[lr]|(upperarm|lowerarm)_twist_0[12]_[lr])$')
def grab(o,arm):
    M=np.array(o.matrix_world); me=o.data; nv=len(me.vertices)
    co=np.empty(nv*3); me.vertices.foreach_get('co',co); co=co.reshape(-1,3)@M[:3,:3].T+M[:3,3]
    me.calc_loop_triangles(); nt=len(me.loop_triangles)
    tri=np.empty(nt*3,int); me.loop_triangles.foreach_get('vertices',tri); mat=np.empty(nt,int); me.loop_triangles.foreach_get('material_index',mat)
    A=np.array(arm.matrix_world); B={b.name:b for b in arm.data.bones}
    J={n:(A@np.append(np.array(b.head_local),1))[:3].tolist() for n,b in B.items()}
    def anc(n):
        b=B.get(n)
        while b and not MAIN.match(b.name): b=b.parent
        return b.name if b else None
    gn=[g.name for g in o.vertex_groups]; W={}
    lid={}
    for v in me.vertices:
        for g in v.groups:
            n=gn[g.group]; a=anc(n)
            if a is None: a='head'
            W.setdefault(a,np.zeros(nv))[v.index]+=g.weight
            if 'EyelidUpper' in n and 'FACIAL' in n:
                s='lid_l' if '_L_' in n else 'lid_r'; lid.setdefault(s,np.zeros(nv))[v.index]+=g.weight
    return dict(co=co,tri=tri.reshape(-1,3),mat=mat,mats=[m.name for m in me.materials],W=W,lid=lid,J=J,par={n:(b.parent.name if b.parent else None) for n,b in B.items()},gn=gn)
F=grab(*load(SP+'/ue/out/V_C_face.fbx')); Bd=grab(*load(SP+'/ue/out/V_C_body.fbx'))
print('FACE bones',len(F['J']),sorted(F['W']),'lid',{k:int((v>.05).sum()) for k,v in F['lid'].items()})
print('BODY bones',len(Bd['J']),sorted(Bd['W']),Bd['co'].shape,Bd['tri'].shape,Bd['mats'],np.bincount(Bd['mat']))
print('body z',Bd['co'].min(0),Bd['co'].max(0),'face z',F['co'].min(0),F['co'].max(0))
print([n for n in F['J'] if re.search('Eye',n)][:60])
json.dump({k:Bd['J'][k] for k in Bd['J'] if MAIN.match(k)}|{'FACE_'+k:v for k,v in F['J'].items() if re.search('EyeParallel|_Eye$|FACIAL_[LR]_Eye$|Jaw$|head|neck',k)},open(OUT+'/joints_raw.json','w'),indent=0)
np.savez(OUT+'/raw.npz',fco=F['co'],ftri=F['tri'],fmat=F['mat'],bco=Bd['co'],btri=Bd['tri'],bmat=Bd['mat'],
  fW=np.array(list(F['W'].values())),fWn=np.array(list(F['W'])),bW=np.array(list(Bd['W'].values())),bWn=np.array(list(Bd['W'])),lid_l=F['lid']['lid_l'],lid_r=F['lid']['lid_r'])
for k in ('pelvis','thigh_l','calf_l','foot_l','ball_l','upperarm_l','lowerarm_l','hand_l','spine_01','spine_05','neck_01','head'): print(k,np.round(Bd['J'][k],3),np.round(F['J'].get(k,[0,0,0]),3))

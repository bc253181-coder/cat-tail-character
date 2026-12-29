import unreal, json, os, traceback
D=os.path.dirname(os.path.abspath(__file__)); OUT=D+"/out"
sub=unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
L=lambda s:unreal.log("CATX "+str(s))
unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/MetaHumanCharacter"],True)
def exp(mesh,fn):
    t=unreal.AssetExportTask(); t.object=mesh; t.filename=fn; t.automated=True; t.replace_identical=True; t.prompt=False
    t.exporter=unreal.SkeletalMeshExporterFBX()
    o=unreal.FbxExportOption(); o.ascii=False; o.export_morph_targets=False; o.level_of_detail=False; t.options=o
    L("EXPORT %s %s"%(fn,unreal.Exporter.run_asset_export_task(t)))
cfg=json.load(open(D+"/cfg.json",encoding="utf8"))
CO={n:json.load(open(OUT+"/coef_C_%s.json"%n)) for n in ("Aera","Vivian","Tuya","Celeste")}
for name,c in cfg.items():
    try:
        before={m.get_path_name() for m in unreal.ObjectIterator(unreal.SkeletalMesh)}
        p="/Game/V_"+name
        ch=unreal.EditorAssetLibrary.duplicate_asset("/MetaHumanCharacter/Optional/Presets/Aera",p)
        L("%s add %s"%(name,sub.try_add_object_to_edit(ch)))
        cs=list(sub.get_body_constraints(ch))
        for k in cs:
            n=str(k.name)
            if n in c["body"]: k.is_active=True; k.target_measurement=c["body"][n]
        sub.set_body_constraints(ch,cs); sub.commit_body_state(ch)
        L("%s body %s"%(name,{str(k.name):round(k.target_measurement,1) for k in sub.get_body_constraints(ch)}))
        w=c["blend"]; N=len(CO["Aera"])
        sub.set_face_model_coefficients(ch,[sum(w[n]*CO[n][i] for n in w) for i in range(N)])
        for st in range(c.get("steps",3)):
            ids=[int(i) for i in c["lm"]]
            sub.translate_face_landmarks(ch,ids,[unreal.Vector(*[v/c.get("steps",3) for v in c["lm"][str(i)]]) for i in ids])
        sub.commit_face_state(ch)
        json.dump([[v.x,v.y,v.z] for v in sub.get_face_landmarks(ch)],open(OUT+"/lm_V_%s.json"%name,"w"))
        for m in list(unreal.ObjectIterator(unreal.SkeletalMesh)):
            q=m.get_path_name()
            if q not in before and "Transient" in q: exp(m,OUT+"/V_%s_%s.fbx"%(name,"face" if "Face" in q else "body"))
        sub.remove_object_to_edit(ch)
    except Exception as e:
        L("ERR %s %s"%(name,traceback.format_exc().replace("\n"," | ")))
L("DONE")

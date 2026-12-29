import unreal, json, os, traceback
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),"out")
sub=unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
L=lambda s:unreal.log("CATX "+str(s))
unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/MetaHumanCharacter"],True)
def exp(mesh,fn):
    t=unreal.AssetExportTask(); t.object=mesh; t.filename=fn; t.automated=True; t.replace_identical=True; t.prompt=False
    t.exporter=unreal.SkeletalMeshExporterFBX()
    o=unreal.FbxExportOption(); o.ascii=False; o.export_morph_targets=False; o.level_of_detail=False; t.options=o
    L("EXPORT %s %s"%(fn,unreal.Exporter.run_asset_export_task(t)))
seen=set()
for P in ["Aera","Sook-ja","Tuya","Vivian","Lani","Celeste"]:
    try:
        n="C_"+P.replace("-","")
        ch=unreal.EditorAssetLibrary.duplicate_asset("/MetaHumanCharacter/Optional/Presets/"+P,"/Game/"+n)
        L("%s add %s"%(P,sub.try_add_object_to_edit(ch)))
        L("%s body %s"%(P,{str(c.name):round(c.target_measurement,1) for c in sub.get_body_constraints(ch) if str(c.name) in("Height","Waist","Hip","Masculine/Feminine")}))
        json.dump(list(sub.get_face_model_coefficients(ch)),open(OUT+"/coef_%s.json"%n,"w"))
        json.dump([[v.x,v.y,v.z] for v in sub.get_face_landmarks(ch)],open(OUT+"/lm_%s.json"%n,"w"))
        k=0
        for m in unreal.ObjectIterator(unreal.SkeletalMesh):
            q=m.get_path_name()
            if q in seen: continue
            seen.add(q); L("MESH "+q)
            if "Transient" in q or n in q: exp(m,OUT+"/%s_%d.fbx"%(n,k)); k+=1
        sub.remove_object_to_edit(ch)
    except Exception as e:
        L("ERR %s %s"%(P,traceback.format_exc().replace("\n"," | ")))
L("DONE")

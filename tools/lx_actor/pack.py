"""Blender 5.3 -b --factory-startup --python-exit-code 1 -P tools/lx_actor/pack.py
Optional: -- ROOT [--native-body] where ROOT contains garment, rider, ear, braid.
UE default import uses ConvertScene=True, ForceFrontXAxis=False, scale=1.
Default target is the supplied JSON frame. --native-body selects the unrotated
Source_Body skeletal component frame, yaw 180 degrees relative to that JSON.
"""
from pathlib import Path
import hashlib
import json
import sys
import bpy
import numpy as np
from io_scene_fbx import parse_fbx


def require(test, msg):
    if not test:
        raise ValueError(msg)


def metadata(path):
    root=parse_fbx.parse(str(path))[0]
    settings={k.props[0].decode():k.props[-1] for e in root.elems if e.id==b"GlobalSettings"
              for sub in e.elems for k in sub.elems if k.id==b"P"}
    axes={k:settings[k] for k in ("UpAxis","UpAxisSign","FrontAxis","FrontAxisSign",
                                  "CoordAxis","CoordAxisSign","UnitScaleFactor")}
    require(list(axes.values())==[2,1,1,-1,0,1,1.0],(path,axes))
    nodes=[e for section in root.elems if section.id==b"Objects" for e in section.elems]
    geo=[e for e in nodes if e.id==b"Geometry"]
    models=[e for e in nodes if e.id==b"Model"]
    require(len(geo)==len(models)==1,"Not a single static FBX mesh")
    for p in models[0].elems:
        if p.id!=b"Properties70":
            continue
        for k in p.elems:
            if k.props[0] in (b"Lcl Translation",b"Lcl Rotation",b"PreRotation",b"GeometricTranslation"):
                require(np.allclose(k.props[-3:],0),k.props)
            if k.props[0]==b"Lcl Scaling":
                require(np.allclose(k.props[-3:],1),k.props)
    verts=next(e for e in geo[0].elems if e.id==b"Vertices").props[0]
    return axes,np.asarray(verts).reshape((-1,3))


def build(root,name,subdir,prefix,transform,out):
    src=root/subdir/(name+".json")
    content=src.read_bytes()
    raw=json.loads(content.decode("utf-8-sig"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=.01
    verts,faces,slotids,materials=[],[],[],[]
    offset=0
    for index,g in enumerate(raw):
        v=np.array(g["v"],dtype=np.float64)
        f=np.array(g["f"],dtype=np.int32)
        require(v.ndim==2 and v.shape[1]==3 and np.isfinite(v).all(),(name,index,"positions"))
        require(f.ndim==2 and f.shape[1]==3 and len(f)>0 and f.min()>=0 and f.max()<len(v),
                (name,index,"faces"))
        slot=prefix+f"{index:03d}"
        materials.append(dict(name=slot,source=g["name"],color=g["color"],metal=g["metal"],
                              rough=g["rough"],glow=g.get("glow",0)))
        verts.append(v)
        faces.append(f[:,[0,2,1]]+offset)
        slotids.extend([index]*len(f))
        offset+=len(v)
    # UE's FBX converter reflects Y when moving from RH FBX to LH UE.
    target=np.concatenate(verts)*transform
    fbx=target*[1,-1,1]
    indices=np.concatenate(faces)
    label="SM_LX_"+name
    mesh=bpy.data.meshes.new(label)
    mesh.from_pydata(fbx.tolist(),[],indices.tolist())
    ob=bpy.data.objects.new(label,mesh)
    scene.collection.objects.link(ob)
    for item in materials:
        mat=bpy.data.materials.new(item["name"])
        mat.diffuse_color=(*item["color"][:3],1.)
        mat.roughness=float(item["rough"])
        mat.metallic=float(item["metal"])
        mat.use_nodes=True
        bs=mat.node_tree.nodes.get("Principled BSDF")
        for key,val in [("Base Color",mat.diffuse_color),("Metallic",mat.metallic),
                        ("Roughness",mat.roughness),("Emission Color",mat.diffuse_color),
                        ("Emission Strength",float(item["glow"]))]:
            bs.inputs[key].default_value=val
        mesh.materials.append(mat)
    mesh.polygons.foreach_set("material_index",slotids)
    mesh.update()
    require(not mesh.validate(),name+" mesh failed validation")
    mesh.set_sharp_from_angle(angle=1.05)
    mesh.polygons.foreach_set("use_smooth",[True]*len(slotids))
    mesh.update()
    path=out/(name+".fbx")
    result=bpy.ops.export_scene.fbx(filepath=str(path),object_types={'MESH'},axis_forward='Y',
        axis_up='Z',global_scale=1,apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',
        bake_anim=False,add_leaf_bones=False,mesh_smooth_type='EDGE',use_mesh_modifiers=False,
        use_triangles=False,use_custom_props=False)
    require(result=={'FINISHED'},str(result))
    axes,file_vertices=metadata(path)
    delta=float(np.max(np.abs(file_vertices*[1,-1,1]-target)))
    require(delta<.0001,(name,delta))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path),use_image_search=False,use_anim=False)
    objects=list(bpy.context.scene.objects)
    require(len(objects)==1 and objects[0].type=='MESH',name+" FBX object count")
    ob=objects[0]
    mesh=ob.data
    positions=np.array([ob.matrix_world@v.co for v in mesh.vertices])*[100,-100,100]
    reimport_error=float(np.max(np.abs(positions-target)))
    require(reimport_error<.0001,(name,reimport_error))
    require([m.name for m in mesh.materials]==[m["name"] for m in materials],name+" slot names")
    actual=[f.material_index for f in mesh.polygons]
    require(actual==slotids,name+" material assignments")
    require(np.array_equal(indices,np.array([f.vertices[:] for f in mesh.polygons])),name+" triangle winding")
    audit=dict(source=str(src.relative_to(root)),source_sha256=hashlib.sha256(content).hexdigest(),
               fbx_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),axes=axes,vertices=len(target),
               triangles=len(actual),slots=len(materials),slot_triangles=np.bincount(actual).tolist(),
               bounds_cm=[target.min(0).tolist(),target.max(0).tolist()],
               file_vertex_error_cm=delta,roundtrip_error_cm=reimport_error)
    print("PACK PASS",name,len(actual),"tris",len(materials),"slots",reimport_error,"cm",flush=True)
    return materials,audit


def main():
    require(bpy.app.background,"Background Blender only")
    args=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    native="--native-body" in args
    paths=[a for a in args if a!="--native-body"]
    root=Path(paths[0]).resolve() if paths else Path(__file__).resolve().parents[2]/".local/lx-actor"
    out=root/"pack"
    tmp=out/"verified"
    tmp.mkdir(parents=True,exist_ok=True)
    manifest={}
    audit=dict(frame="native-body" if native else "json",unit="cm",up="+Z",
               forward="+Y" if native else "-Y",right="-X" if native else "+X",parts={})
    for part,directory,code in [("jacket","garment","J"),("rider","rider","R"),("fitted","ear","E"),
                                ("braid","braid","B"),("tattoo","tattoo","T"),("fringe","fringe","F")]:
        if part=="tattoo" and not (root/"tattoo/tattoo.json").is_file():
            continue
        manifest[part],audit["parts"][part]=build(root,part,directory,code,
            [-1,-1,1] if native else [1,1,1],tmp)
    if (root/"stance/posed.fbx").exists() and not native:
        for target,key,code in [("rest_suit","rider","R"),("rest_ink","tattoo","T")]:
            rest=tmp/"pose"
            rest.mkdir(exist_ok=True)
            rows,check=build(root,key,"stance",code,[1,1,1],rest)
            (rest/(key+".fbx")).replace(tmp/(target+".fbx"))
            require(rows==manifest[key],"pose slot mismatch")
            audit['parts'][target]=check
        for part in ("rest_suit","rest_ink"):
            (tmp/(part+".fbx")).replace(out/(part+".fbx"))
    slots=[m["name"] for values in manifest.values() for m in values]
    require(len(slots)==len(set(slots)),"duplicate slot")
    for filename,data in [("materials.json",manifest),("verification.json",audit)]:
        (tmp/filename).write_text(json.dumps(data,indent=2),encoding="utf8")
    for name in [k+".fbx" for k in manifest]+["verification.json","materials.json"]:
        (tmp/name).replace(out/name)
    print("PACK COMPLETE",list(manifest),len(slots),"unique slots",audit["frame"],flush=True)


if __name__=="__main__":
    main()

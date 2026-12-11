"""Native scratch-world author/reload/render. Never issue commands in the artist's session."""
import os, sys, json, types, traceback, unreal, time
from pathlib import Path

D = Path(__file__).resolve().parent
N = D.parent
S = Path(os.environ["NATIVE_RIVER_QA"])
P = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
assert P == (N.parents[2]/".local/concept-1211-isolated").resolve(), P
sys.path[:0] = [str(D),str(N)]
SRC = "/Game/RiverNative/L_RiverVillage_Fieldstone"
DST = "/Game/RiverConcept/L_RiverVillage_Concept"
VERIFY = os.environ.get("CONCEPT_VERIFY")=="1"
st = dict(start=time.monotonic(),phase="wait")

def write(name, data):
    with (S/name).open("x",encoding="utf8") as f: json.dump(data,f,indent=1,default=str)

def quit_(err=None):
    if err:
        unreal.log_error(err)
        (S/"boot_error.log").write_text(err,encoding="utf8")
    unreal.unregister_slate_post_tick_callback(st["h"])
    unreal.SystemLibrary.quit_editor()

def run():
    import concept_build as cb, concept_silt, concept_bars, concept_walls, concept_canopy, creek_probes, concept_sky, concept_roots, concept_wakes
    rec=dict(verify=VERIFY,source=SRC,map=DST)
    if VERIFY:
        assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(DST)
    else:
        rec["build"]=cb.build(SRC,DST,[m.apply for m in (concept_sky,concept_silt,concept_bars,concept_roots,concept_wakes,concept_walls,concept_canopy)])
    snap=creek_probes.snapshot(DST)
    assert snap["protectedActorCount"]==615 and snap["transformCollisionDigest"]=="6b0b1e0ae23ac9ac8cd9f9df8f07ac1727edc687417aaf61bc3784bd25b6ee21",snap
    rec["layout"]={k:snap[k] for k in ("protectedActorCount","transformCollisionDigest")}
    acts=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    rb=next(a for a in acts if a.get_actor_label()=="RB_IncisedValley")
    rec["fords"]=creek_probes.trace_fords(rb.get_components_by_class(unreal.ProceduralMeshComponent))
    wall=[a for a in acts if a.get_actor_label().startswith("Fieldstone_")]
    rec["wallHits"]=[]
    for x in (-750,750):
        for y in (-900,2020):
            for off in (-90,0,90):
                ok=any(a.static_mesh_component.line_trace_component(unreal.Vector(x-135,y+off,96),unreal.Vector(x+135,y+off,96),mode,False,False)
                       for a in wall if abs(a.get_actor_location().x-x)<50 and abs(a.get_actor_location().y-y-off)<110 for mode in (False,True))
                rec["wallHits"].append([x,y+off,ok])
    assert all(p[-1] for p in rec["wallHits"])
    write("record.json",rec)
    m=types.ModuleType("concept_capture");m.__file__=str(N/"capture_village.py")
    sys.modules[m.__name__]=m
    m.DETAIL_VIEWS={"elevated":((-735,3490,585),(-170,-2200,85),83),
                    "bank":((-690,1640,390),(-45,-1450,34),75),
                    "eye":((-585,1240,170),(-94,-1820,24),82)}
    exec(compile(Path(m.__file__).read_bytes(),m.__file__,"exec"),m.__dict__)
    m.MAP,m.W,m.H,m.WARM_TICKS=DST,1536,1024,30
    st["cap"]=m

def tick(dt):
    try:
        if time.monotonic()-st["start"]>650: raise TimeoutError(st["phase"])
        if st["phase"]=="wait":
            if time.monotonic()-st["start"]<3 or not (VERIFY or (S/"go.flag").exists()): return
            st["phase"]="authoring";run();st["phase"]="cap"
        elif st["phase"]=="cap" and st["cap"].S["phase"]=="done":
            assert all((S/("detail_"+k+".png")).is_file() for k in st["cap"].DETAIL_VIEWS)
            write("complete.json",{"map":DST,"kind":"UE scene capture","size":[1536,1024],"verify":VERIFY})
            quit_()
    except Exception: quit_(traceback.format_exc())

st["h"]=unreal.register_slate_post_tick_callback(tick)

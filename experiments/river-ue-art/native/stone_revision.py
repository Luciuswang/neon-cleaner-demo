"""Scoped RiverArt stone revision. Operate only in the already-open native world."""
import hashlib
import json
import re
import sys
import traceback
import types
from pathlib import Path
import unreal as u

HERE = Path(__file__).parent
MAP = '/Game/RiverNative/L_RiverVillage'
OWN_MATS={'/Game/RiverNative/Materials/M_SplitFieldstoneDamp','/Game/RiverNative/Materials/M_FracturedStreamstone'}
DIGEST = '6b0b1e0ae23ac9ac8cd9f9df8f07ac1727edc687417aaf61bc3784bd25b6ee21'
BANK = ((175,-470,194),(746,-907,103),63)

def sibling(stem, inject=None, keep=None):
    p = HERE / (stem+'.py')
    m = types.ModuleType(keep or stem)
    m.__file__ = str(p)
    m.__dict__.update(inject or {})
    if keep: sys.modules[keep] = m
    exec(compile(p.read_bytes(),str(p),'exec'),m.__dict__)
    return m

def dirty():
    ed = u.EditorLoadingAndSavingUtils
    return [p.get_name() for p in list(ed.get_dirty_map_packages())+list(ed.get_dirty_content_packages())]

def guard():
    s = sibling('creek_probes').snapshot()
    assert (s['transformCollisionDigest'],s['protectedActorCount']) == (DIGEST,615)
    return {k:s[k] for k in ('transformCollisionDigest','protectedActorCount')}

def inventory():
    result={}
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        if not (a.actor_has_tag('RF_FittedBankWalls') or a.get_actor_label()=='RB_FracturedOutcrops'): continue
        result[a.get_actor_label()]=[dict(mesh=c.static_mesh.get_path_name(),material=c.get_material(0).get_name(),
                                          collision=str(c.get_collision_enabled()))
            for c in a.get_components_by_class(u.StaticMeshComponent) if c.static_mesh]
    assert len(result)==11 and 'RB_FracturedOutcrops' in result, list(result)
    return result

def surroundings():
    """Check non-target scene geometry/material assignments, pose and light settings."""
    rows=[]
    def pose(t):
        v,q,s=t.translation,t.rotation,t.scale3d
        return [round(x,5) for x in (v.x,v.y,v.z,q.x,q.y,q.z,q.w,s.x,s.y,s.z)]
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        label=a.get_actor_label()
        if a.actor_has_tag('RF_FittedBankWalls') or label=='RB_FracturedOutcrops':continue
        pieces=[]
        for c in a.get_components_by_class(u.MeshComponent):
            sm=c.static_mesh if isinstance(c,u.StaticMeshComponent) else None
            mats=[m.get_path_name() if m else None for m in c.get_materials()]
            pieces.append([sm.get_path_name() if sm else '',mats,pose(c.get_world_transform()),
                           c.get_instance_count() if isinstance(c,u.InstancedStaticMeshComponent) else 0])
        lights=[(float(c.get_editor_property('intensity')),[color.r,color.g,color.b,color.a])
                for c in a.get_components_by_class(u.LightComponent) for color in [c.get_editor_property('light_color')]]
        rows.append(json.dumps([label,pose(a.get_actor_transform()),pieces,lights],sort_keys=True))
    return dict(actors=len(rows),sha256=hashlib.sha256('\n'.join(sorted(rows)).encode()).hexdigest())

def run(qa,ticket,mode):
    assert mode in ('preflight','apply','preview','probe','capture') and re.fullmatch(r'\d+',str(ticket))
    out=Path(qa)/('stone-'+str(ticket));out.mkdir(exist_ok=False)
    report={'mode':mode,'success':False}
    bindings=[];restore_attached=False
    def restore():
        for c,mesh,mat in bindings:
            if c.static_mesh!=mesh:c.set_static_mesh(mesh)
            if c.get_material(0)!=mat:c.set_material(0,mat)
        assert inventory()==report['beforeAssets']
        (out/'preview-restored.json').write_text(json.dumps({'restored':True,'dirtyMapNotSaved':True}))
    try:
        world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
        assert world and world.get_path_name().split('.')[0]==MAP
        report.update(dirtyAtStart=dirty(),before=guard(),beforeAssets=inventory())
        if mode=='preflight':
            report['surroundings']=surroundings()
        if mode in ('apply','preview'):
            if mode=='apply':
                assert not report['dirtyAtStart'], 'Unrelated or unsaved editor work; leave it intact'
            else:
                assert not set(report['dirtyAtStart'])-{MAP}-OWN_MATS
                for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
                    if a.get_actor_label() in report['beforeAssets']:
                        bindings.extend((c,c.static_mesh,c.get_material(0)) for c in a.get_components_by_class(u.StaticMeshComponent) if c.static_mesh)
            report['surroundingsBefore']=surroundings()
            report['walls']=sibling('bank_masonry').apply_sample()
            report['outcrops']=sibling('fractured_streamstone').apply()
            report.update(after=guard(),afterAssets=inventory(),dirtyBeforeSave=dirty())
            report['surroundingsAfter']=surroundings()
            assert report['surroundingsBefore']==report['surroundingsAfter']
            assert not set(report['dirtyBeforeSave'])-{MAP}-OWN_MATS, report['dirtyBeforeSave']
            for name in OWN_MATS.intersection(report['dirtyBeforeSave']):
                assert u.EditorAssetLibrary.save_asset(name,only_if_is_dirty=True)
            if mode=='apply':assert u.get_editor_subsystem(u.LevelEditorSubsystem).save_current_level()
            report['mapSaved']=mode=='apply'
        if mode in ('probe','apply','preview'):
            try:
                sibling('verify_saved_surfaces',{'LIVE_OUTPUT':str(out/'probes.json')})
            except Exception:
                report['probeError']=traceback.format_exc()
        if mode in ('apply','preview','capture'):
            views={'reference':sibling('detail_views').REFERENCE,'bank':BANK}
            cap=sibling('capture_village',{'EVIDENCE_DIR':str(out),'DETAIL_VIEWS':views},
                        'stone_revision_capture_'+str(ticket))
            report['captureQueued']=True
            if mode=='preview':
                def finished(dt):
                    if cap.S['phase']=='done':
                        u.unregister_slate_post_tick_callback(cap.restore_cb);restore()
                cap.restore_cb=u.register_slate_post_tick_callback(finished);restore_attached=True
        report['success']=True
    except Exception:
        report['error']=traceback.format_exc()
        u.log_error(report['error'])
    finally:
        if bindings and not restore_attached:restore()
        (out/'report.json').write_text(json.dumps(report,indent=2,default=str),encoding='utf8')
    return report

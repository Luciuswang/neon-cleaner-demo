"""UE5.8 editor-only portrait stage. Fixed operations on a private copy."""
from pathlib import Path
import os,json,time,math,traceback,sys
import unreal as u
O=Path(os.environ['LX_OUT'])
P=Path(u.Paths.project_dir()).resolve()
D=Path(__file__).resolve().parent
B=P.parent
assert P.name=='Studio' and (P/'LinXia.uproject').is_file()
V=u.Vector
A=u.EditorAssetLibrary
C=u.get_editor_subsystem(u.MetaHumanCharacterEditorSubsystem)
E=u.get_editor_subsystem(u.EditorActorSubsystem)
W=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
def write(f,d):
    (O/f).write_text(json.dumps(d,indent=1,default=str),encoding='utf-8')
def log(s):
    u.log('[LX] '+str(s))
    with (O/'stage.txt').open('a',encoding='utf8') as f:f.write(str(s)+'\n')
def XYZ(v):return [v.x,v.y,v.z]
def load(name):
    obj=u.load_asset(name)
    if not obj:raise RuntimeError(name)
    return obj
def identify(ch,label):
    data={'points':[XYZ(v) for v in C.get_face_landmarks(ch)],'name':ch.get_name()}
    for key in ['skin_settings','eyes_settings','eye_settings','head_model_settings','body_model_settings','groom_settings','preview_material_type']:
        try:
            x=ch.get_editor_property(key)
            data[key]=x.export_text() if hasattr(x,'export_text') else str(x)
        except Exception:pass
    write(label+'.json',data)
def runpart(name):
    f=D/(name+'.py')
    exec(compile(f.read_text(encoding='utf-8-sig'),str(f),'exec'),globals())

def tick(dt):
    global count
    count+=1
    try:
        if count==3:
            runpart('session')
        if globals().get('work') is not None and not work.gi_running:
            next(work)
        return
    except StopIteration:
        frames=sorted(p.name for p in O.glob('*.png') if not p.name.startswith('HairCheck'))
        if len(frames)==8 and (O/'assembly.json').exists():
            write('complete.json',{'profile':'offscreen-cinematic-v1','frames':frames})
            log('Job complete')
        else:
            log('Incomplete frame set')
    except Exception:
        log(traceback.format_exc())
    u.unregister_slate_post_tick_callback(callback)
    u.SystemLibrary.quit_editor()
count=0
log('Ready')
callback=u.register_slate_post_tick_callback(tick)

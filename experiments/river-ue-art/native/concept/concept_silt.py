import importlib.util,inspect,json
from pathlib import Path
import unreal as u

MAP='/Game/RiverConcept/L_RiverVillage_Concept';D='/Game/RiverConcept/Materials';B='/Game/RiverNative/Materials/'
h=Path(__file__).resolve().parent
SRC=h.parent
e=u.EditorAssetLibrary

def _scans(kit):  # read-only stand-in for creek_microsurface.scans
    t=[e.load_asset('/Game/RiverNative/BendScans/T_%s_%s'%(kit,c)) for c in ('Color','Normal','ARM')]
    assert all(t[:2]),kit;return t

def _build(mod,fn,base,name,subs,**extra):
    dst=D+'/'+name
    if not e.does_asset_exist(dst):assert e.does_asset_exist(B+base) and e.duplicate_asset(B+base,dst),base
    sp=importlib.util.spec_from_file_location('concept_'+mod,str(SRC/(mod+'.py')));m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
    s=inspect.getsource(getattr(m,fn))
    for old,new,n in subs:
        assert s.count(old)==n,(fn,old);s=s.replace(old,new)
    g=dict(vars(m));g.update(extra);exec(s,g);a=g[fn]()
    assert a.get_path_name().split('.')[0]==dst,a.get_path_name();return a

GROUND=[("d='/Game/RiverNative/Materials'","d='"+D+"'",1),
    ("name='M_IncisedRiverSediment'","name='M_ConceptDampSediment'",1),
    ("'sunbank-v3'","'concept-silt-v1'",2),
    ("load('creek_microsurface')['scans']('ganges_river_pebbles')","_scans('ganges_river_pebbles')",1),
    ('float3(.51,.355,.205)*(.42+1.32*sqrt(max(ag,.001)))','float3(.30,.19,.105)*(.18+1.6*ag)',1),
    ('float3(.31,.246,.164)*(.36+1.63*sqrt(max(bg,.001)))','float3(.36,.25,.15)*(.2+1.7*bg)',1),
    ('lerp(A*1.27,sand,.68+.27*silty)','lerp(A*.62,sand,.38+.2*silty)',1),
    ('lerp(B*.89,gravel,.73)','lerp(B*.8,gravel,.5)',1),
    ('dry=lerp(dry,F*.85,V.b);','dry=lerp(dry,F*float3(.62,.86,.5),saturate(V.b*1.25+.22*smoothstep(.45,.8,silty)*(1.-s)));',1),
    ('lerp(1.,.58,smoothstep(.20,.85,V.g+n*.5))','lerp(.82,.46,smoothstep(.12,.8,V.g+n*.5))',1),
    ('return normalize(lerp(A,B,V.r));','float3 q=lerp(A,B,V.r);return normalize(float3(q.xy*1.6,q.z));',1),
    ('lerp(.89,.42,','lerp(.8,.36,',1)]
WATER=[('"sky-flow-v4"','"concept-olive-v1"',2),
    ('unreal.LinearColor(0.104, 0.150, 0.121, 1)','unreal.LinearColor(0.16, 0.15, 0.085, 1)',1),
    ('unreal.LinearColor(0.016, 0.075, 0.083, 1)','unreal.LinearColor(0.058, 0.078, 0.052, 1)',1),
    ('const_a=0.115, const_b=0.59','const_a=0.04, const_b=0.72',1),
    ('.032+.79*pow(','.014+.55*pow(',1),
    ('float3(4900,5600,6900)','float3(1700,1750,1500)',1),
    ('E("Constant", r=0.24)','E("Constant", r=0.31)',1)]

# Same path mask controls both the pigment and the gloss of shallow rut water.
_rut=json.loads((h/'path_shader.json').read_text(encoding='utf8'))
def _line(key):
    text=' '.join(s.strip() for s in _rut[key].splitlines() if s.strip() and not s.lstrip().startswith('//'))
    return text.replace('float3(.11,.15,.065),float3(.16,.17,.08)','dry*float3(.64,.8,.56),dry*float3(.79,.85,.59)')
_mask='float wet=saturate(V.g); '+_line('common')
GROUND += [('return dry*lerp(.82,.46,smoothstep(.12,.8,V.g+n*.5));',
            'dry*=lerp(.82,.46,smoothstep(.12,.8,V.g+n*.5)); '+_mask+_line('color'),1),
           ('return lerp(.8,.36,smoothstep(.22,.97,V.g+n));',_mask+_line('rough'),1)]

def apply():
    w=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    assert w.get_path_name().split('.')[0]==MAP,w.get_path_name()
    gm=_build('river_bend_pass','ground_material','M_IncisedRiverSediment','M_ConceptDampSediment',GROUND,_scans=_scans)
    extra=[
        ("'/Game/RiverNative/Daylight/T_RiverPartlyCloudy'","'/Game/RiverConcept/Sky/T_Clouds4096'",1),
        ('0.058, 0.078, 0.052','0.020, 0.024, 0.011',1),
        ('0.16, 0.15, 0.085','0.16, 0.13, 0.07',1),
        ('float3(-r.y,r.x,max(.04,r.z*.96+.07))','float3(-r.y*.9063-r.x*.4226,r.x*.9063-r.y*.4226,max(abs(r.z),.04))',1),
        ('return min(S.rgb,float3(2.4,2.4,2.4))*float3(1700,1750,1500)*f;',
         'float3 c=S.rgb*float3(1.03,1.,.84);float l=dot(c,float3(.3,.59,.11));c=lerp(float3(l,l,l),c,.7);float g=smoothstep(.3,1.5,l);return c*lerp(1300.,5200.,g*g)*(.02+.98*pow(1.-saturate(dot(normalize(V),normalize(N))),5.));',1)]
    wave="float2 p=P.xy*.01;float2 g=0;float a=.5,f=1.3;for(int i=0;i<5;i++){float2 d=float2(cos(i*2.4),sin(i*2.4));float w=dot(p,d)*f+T*(1.1+.35*i);g+=d*a*cos(w+sin(w*.7));a*=.8;f*=1.9;}float m=.3+.7*smoothstep(-.2,.6,sin(p.x*.37+T*.2)*sin(p.y*.29-T*.15));return normalize(float3(-g*m*.2,1));"
    wm=_build('riparian_banks','_material','M_RiverBendSurface','M_ConceptOliveCurrent',WATER+extra,MAT_DIR=D,MAT_NAME='M_ConceptOliveCurrent',HLSL=wave)
    actors=u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors();out={'map':MAP,'bound':{},'levelSaved':False}
    for label,mat in (('RB_IncisedValley',gm),('RB_ContinuousCurrent',wm)):
        cs=[c for a in actors if a.get_actor_label()==label for c in a.get_components_by_class(u.ProceduralMeshComponent)]
        assert cs,label
        for c in cs:
            c.modify();c.set_material(0,mat);assert c.get_material(0)==mat,label
        out['bound'][label]={'components':len(cs),'material':mat.get_path_name()}
    u.log('RIVER_CONCEPT_MATERIALS '+str(out));return out

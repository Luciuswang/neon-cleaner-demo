"""Concept sky: 4k HDR, true projection, +25deg azimuth, neutral whites, soft highlight rolloff."""
import inspect, os, re, sys
from pathlib import Path
import unreal as u
H = Path(__file__).resolve()
sys.path[:0] = [str(H.parents[0]), str(H.parents[1])]
import daylight_backdrop as base

D = '/Game/RiverConcept/Sky'; T = 'T_Clouds4096'; M = 'M_ConceptSky'
DIR = ('float3 d=normalize(-V);return normalize(float3(-d.y*.9063-d.x*.4226,'
       'd.x*.9063-d.y*.4226,max(.01,d.z)));')
LIT = ('float l=dot(S,float3(.2126,.7152,.0722));float3 c=max(lerp(float3(l,l,l),S,1.35),0.);'
       'return c/(1.+l/8.)*9500.;')

def apply():
    assert u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world().get_path_name().split('.')[0]=='/Game/RiverConcept/L_RiverVillage_Concept'
    s = inspect.getsource(base.run)
    for a, b in (("'/Game/RiverNative/Daylight'", repr(D)), ("'T_RiverPartlyCloudy'", repr(T)),
                 ("'M_RiverScatteredClouds'", repr(M)),
                 ("'float3 d=normalize(-V);return normalize(float3(-d.y,d.x,max(.09,d.z*.96+.07)));'", repr(DIR)),
                 ("'return min(S,float3(3.6,3.6,3.6))*float3(8300.,9400.,11000.);'", repr(LIT))):
        assert a in s, a
        s = s.replace(a, b)
    s, n = re.subn(r"src=Path\(__file__\).*", "src=Path(os.environ['CONCEPT_HDR'])", s)
    assert n == 1
    g = {'u': u, 'Path': Path, 'os': os}
    exec(s, g)
    r = g['run']()
    e = u.EditorAssetLibrary
    t = e.load_asset(D + '/' + T)
    try:
        t.set_editor_property('max_texture_size', 1024)
        t.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_HDR)
        t.set_editor_property('filter', u.TextureFilter.TF_TRILINEAR)
        e.save_loaded_asset(t, False)
    except Exception as x:
        u.log_warning('sky texture settings skipped: %s' % x)
    r.update(skyTexture=D + '/' + T, skyMaterialPath=D + '/' + M, azimuthDeg=25)
    return r

"""Village stem surfaces. run() creates only owned materials; main owns the level save.

Gateway receipt: trunk-surface-1211, requested/returned claude-fable-5-2, success,
2026-12-11T09:44:21Z, input 2 / cache write 5565 / cache read 3247 / output 20286,
provider-reported USD 0.8677554 (not independently verified upstream billing).

Revision trunk-barkscan-1211-v2: requested/returned claude-fable-5-2, success,
2026-12-11T09:53:47Z; provider-reported USD 1.1494354 (not upstream-verified).
Scan: Poly Haven, Palm Tree Bark, photographed by Dimitrios Savva, processed by
Rico Cilliers. Asset: https://polyhaven.com/a/palm_tree_bark
CC0 1.0: https://polyhaven.com/license / https://creativecommons.org/publicdomain/zero/1.0/
Original files: https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/palm_tree_bark/
Manifest: https://api.polyhaven.com/files/palm_tree_bark . Kept as distributed. No runtime network.
"""
import hashlib
import re
from pathlib import Path

MAP, MDIR = '/Game/RiverNative/L_RiverVillage', '/Game/RiverNative/Materials'
ROOT = '/Game/RiverNative/Hero/{0}/{0}/StaticMeshes/{0}'
MARK, TAG = '[PALM_BARK_V2]', 'RiverNativeProcBark'
# U-periodic value noise + footprint fade (cells/pixel -> 0 before Nyquist).
NOISE = '''float hs(float2 p){return frac(sin(dot(p,float2(127.1,311.7)))*43758.5453);}
float n(float2 p,float per){float2 i=floor(p),f=p-i;f=f*f*(3-2*f);
 float a=i.x-per*floor(i.x/per),b=(i.x+1)-per*floor((i.x+1)/per);
 return lerp(lerp(hs(float2(a,i.y)),hs(float2(b,i.y)),f.x),lerp(hs(float2(a,i.y+1)),hs(float2(b,i.y+1)),f.x),f.y);}
float fd(float2 w,float fu,float fv){return 1-smoothstep(.15,.5,max(w.x*fu,w.y*fv));}
'''
# D = relief (metres). Divide by actual stem dimensions to convert UV height differences
# to tangent-space slope. The mesh already supplies the macro scar profile and its normal.
TAIL = '''float2 w=abs(ddx(UV))+abs(ddy(UV));float h0=f.h(UV,s,w);float2 K=D/(e*S);
return float4((h0-f.h(UV+float2(e.x,0),s,w))*K.x,(h0-f.h(UV+float2(0,e.y),s,w))*K.y,h0,m);'''
SCAR = 'float s=saturate((dot(VC.rgb,float3(1,1,1))/3-.65)/.31);'
PALM_F = 'struct PB{' + NOISE + '''float h(float2 p,float s,float2 w){
 float b=n(float2(p.x*7,p.y*40+1.5*sin(6.2831853*p.x)+.6*sin(12.5663706*p.x+2.1)),7);
 float b2=n(float2(p.x*40,p.y*90),40);
 float tr=smoothstep(.45,.9,(1-s)+(b-.5)*.8+(b2-.5)*.3*fd(w,40,90));
 float rim=smoothstep(.55,1,s)*(.4+.6*n(float2(p.x*13+5,p.y*33),13));
 float fib=(n(float2(p.x*64,p.y*30),64)-.5)*fd(w,64,30)+(n(float2(p.x*144,p.y*70),144)-.5)*.6*fd(w,144,70);
 float cr=smoothstep(.86,.98,1-abs(2*n(float2(p.x*20,p.y*16+3),20)-1))*fd(w,160,128);
 return .45*fib-.6*tr-.5*cr+.25*rim;}};
PB f;''' + SCAR + '''float2 e=float2(1./512,1./3072),S=float2(.8,6.);float D=.003;
float m=.6*f.n(float2(UV.x*5,UV.y*9),5)+.4*f.n(float2(UV.x*12+7,UV.y*26),12);
''' + TAIL
PALM_C = SCAR + '''float cav=saturate(-F.z*1.4);float3 c=lerp(float3(.15,.115,.085),float3(.37,.295,.205),F.w);
float g=.5+.5*sin(6.2831853*(UV.x*2+UV.y*3.3)+4*F.w);c=lerp(c,float3(.36,.34,.30),.35*g*g);
return c*lerp(.8,1.1,s)*lerp(1,.32,cav);'''
PALM_R = SCAR + 'return clamp(.8+.14*saturate(-F.z*1.4)-.16*(F.w-.5)-.06*s,.6,.95);'
BAN_F = 'struct BS{' + NOISE + '''float x(float2 p){return frac(p.x*3+p.y*.6+.18*n(float2(p.x*3,p.y*5),3));}
float h(float2 p,float s,float2 w){float q=x(p);float ramp=q*(1-smoothstep(.95,1,q));
 float fib=(n(float2(p.x*40,p.y*2.5),40)-.5)*fd(w,40,3)+(n(float2(p.x*112,p.y*7),112)-.5)*.6*fd(w,112,7);
 return .7*ramp*fd(w,60,12)+.4*fib;}};
BS f;float s=0;float2 e=float2(1./512,1./1024),S=float2(.45,1.9);float D=.0015;
float m=smoothstep(.82,.97,f.x(UV));
''' + TAIL
BAN_C = '''float o=.5+.25*sin(6.2831853*(UV.x*2+UV.y*1.7))+.25*sin(6.2831853*(UV.x*5-UV.y*3.1)+1.3);
float3 c=lerp(float3(.16,.26,.07),float3(.27,.27,.09),o);c=lerp(c,float3(.40,.29,.13),.75*F.w);
return c*lerp(.72,1.12,saturate(F.z+.45))*lerp(.85,1,saturate(dot(VC.rgb,float3(1,1,1))/3));'''
BAN_R = 'return clamp(.52+.24*F.w-.12*F.z,.42,.8);'
NORMAL = 'return normalize(float3(clamp(F.xy,-1.2,1.2),1));'
SPEC = {'palm': dict(mesh=ROOT.format('VillagePalm'), slot='Palm___ring-scarred_bark', mat='M_PalmBarkProc_v1',
                     code=(PALM_F, PALM_C, PALM_R)),
        'banana': dict(mesh=ROOT.format('VillageBanana'), slot='Banana___layered_pseudostems',
                       mat='M_BananaSheathProc_v1', code=(BAN_F, BAN_C, BAN_R))}
for _d in SPEC.values():
    _d['sig'] = 'v1-' + hashlib.sha1('|'.join(_d['code'] + (NORMAL,)).encode()).hexdigest()[:12]

# Source UV0 goes around once and up the stem once. The actual scan raster is
# portrait, 2048 x 4096, not square. At ~0.9 m around x 5.28 m tall use one
# tile around and ~3 vertically for near-isotropic texels on the middle trunk.
SRC = Path(__file__).resolve().parent.parent / 'SourceTextures' / 'BarkScans'
TDIR, TTAG = '/Game/RiverNative/BarkScans', 'RiverNativePalmScanSHA256'
SCAN = (
    ('A', 'palm_tree_bark_diff_2k', '808b70b2b1f94d292b689e71ca761b99e2c1593706883495c041b6bf36b6bab4',
     'TC_DEFAULT', True, 'SAMPLERTYPE_COLOR'),
    ('N', 'palm_tree_bark_nor_dx_2k', 'ce3eeca1617e23851dfd86e541ed0f1fdf2d88bc526efa7fd0f35cf8e9ef58f0',
     'TC_NORMALMAP', False, 'SAMPLERTYPE_NORMAL'),
    ('R', 'palm_tree_bark_rough_2k', '25b7b82a0218df0a3b778004855cf217665fc8b4e6874800819c296907fe7b23',
     'TC_MASKS', False, 'SAMPLERTYPE_MASKS'))
TILE, BLUR_MIP = (1.0, 3.0), 5
# Mesh vertex colours already locate each uneven scar. Screen derivatives
# estimate metres from it; photographic detail gates millimetre-wide broken edges.
PALM2_K = '''float q=(dot(VC.rgb,float3(1,1,1))/3-.65)/.31;
float px=max(length(float2(ddx(UV.y),ddy(UV.y)))*5.28,.0001);
float g=clamp(length(float2(ddx(q),ddy(q)))/px,.001,80.);
float3 l=float3(.2126,.7152,.0722);float h=dot(A,l)/max(dot(B,l),.004);
float wr=max(.004,1.5*px),wc=max(.0025,1.5*px);
float rim=(1-smoothstep(.5*wr,wr,abs(.77-q)/g))*(.004/wr)*smoothstep(1.00,1.24,h)
 *smoothstep(8.,22.,g)*lerp(.35,1.,smoothstep(.25,.65,F.w));
float crk=(1-smoothstep(.5*wc,wc,abs(q-.30)/g))*(.0025/wc)*smoothstep(12.,25.,g)
 *(1-smoothstep(.85,1.2,h))*lerp(.4,1.,1-smoothstep(.35,.7,F.w));
return float3(rim,crk,h);'''
PALM2_C = '''float h=clamp(K.z,.35,2.4);float3 c=A*pow(h,.45)*lerp(.94,1.04,F.w);
c*=1-.18*(1-smoothstep(.48,.82,h));return saturate(c*(1-.38*K.y)*(1+.48*K.x));'''
# N is the already-decoded tangent-space DirectX scan. No second unpack or green inversion.
PALM2_N = SCAR + '''float k=.24*lerp(.20,1.,abs(2.*s-1.));
return normalize(float3(N.xy/max(N.z,.25)*1.12+clamp(F.xy,-1.2,1.2)*k,1.));'''
PALM2_R = 'return clamp(R.g+.055*K.y-.045*K.x,.40,.96);'
_p = SPEC['palm']
_p.update(old=(_p['mat'], _p['sig']), mat='M_PalmBarkScan_v2', v2=(PALM2_K, PALM2_C, PALM2_N, PALM2_R))
_p['sig'] = 'v2-' + hashlib.sha1('|'.join(_p['v2'] + (PALM_F, repr((TILE, BLUR_MIP, SCAN)))).encode()).hexdigest()[:12]


def _norm(s):
    return re.sub(r'[^a-z0-9]+', '', str(s).lower())


def _path(obj):
    return obj.get_path_name() if obj else ''


def run():
    import unreal as u
    E, M, T = u.EditorAssetLibrary, u.MaterialEditingLibrary, u.CustomMaterialOutputType

    def fail(msg):
        u.log_error(f'{MARK} REFUSED {msg}')
        raise RuntimeError(f'{MARK} {msg}')

    textures = {}

    def check_texture(tex, spec):
        _, name, sha, tc, srgb, _ = spec
        if not isinstance(tex, u.Texture2D) or _path(tex) != f'{TDIR}/{name}.{name}' or (
            str(E.get_metadata_tag(tex, TTAG)), tex.get_editor_property('compression_settings'),
            bool(tex.get_editor_property('srgb')), bool(tex.get_editor_property('flip_green_channel'))
        ) != (sha, getattr(u.TextureCompressionSettings, tc), srgb, False):
            fail(f'foreign or misconfigured scan at {TDIR}/{name}')

    def scan_preflight():
        for spec in SCAN:
            key, name, sha, *_ = spec
            file = SRC / (name + '.jpg')
            if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != sha:
                fail(f'{file}: missing or not the verified Poly Haven source')
            if E.does_asset_exist(f'{TDIR}/{name}'):
                textures[key] = E.load_asset(f'{TDIR}/{name}')
                check_texture(textures[key], spec)

    def load_scans():
        for spec in SCAN:
            key, name, sha, tc, srgb, _ = spec
            if key in textures:
                continue
            # Keep the actual filename stem as the asset name (works whether
            # the local Interchange importer honours destination_name or not).
            task = u.AssetImportTask()
            for k, v in dict(filename=str(SRC / (name + '.jpg')), destination_path=TDIR,
                             automated=True, replace_existing=False, save=False).items():
                task.set_editor_property(k, v)
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            tex = E.load_asset(f'{TDIR}/{name}')
            if not isinstance(tex, u.Texture2D):
                fail(f'scan import failed: {TDIR}/{name}')
            tex.set_editor_property('compression_settings', getattr(u.TextureCompressionSettings, tc))
            tex.set_editor_property('srgb', srgb)
            tex.set_editor_property('flip_green_channel', False)
            E.set_metadata_tag(tex, TTAG, sha)
            check_texture(tex, spec)
            if not E.save_loaded_asset(tex, False):
                fail(f'could not save scan: {name}')
            textures[key] = tex

    def scan_outs(mat, cust, uv, vc, fld):
        tc = M.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1100, 500)
        tc.set_editor_property('u_tiling', TILE[0])
        tc.set_editor_property('v_tiling', TILE[1])
        pins = {}
        for i, (key, texkey) in enumerate((('A', 'A'), ('N', 'N'), ('R', 'R'), ('B', 'A'))):
            ts = M.create_material_expression(mat, u.MaterialExpressionTextureSample, -800, 320 + 220*i)
            ts.set_editor_property('texture', textures[texkey])
            sampler = next(s[-1] for s in SCAN if s[0] == texkey)
            ts.set_editor_property('sampler_type', getattr(u.MaterialSamplerType, sampler))
            if key == 'B':  # Only the comparison sample is blurred; the visible photograph uses normal mips.
                ts.set_editor_property('mip_value_mode', u.TextureMipValueMode.TMVM_MIP_BIAS)
                ts.set_editor_property('const_mip_value', BLUR_MIP)
            if not M.connect_material_expressions(tc, '', ts, 'UVs'):
                fail(f'missing scan UVs for {key}')
            pins[key] = ts
        k = cust(PALM2_K, T.CMOT_FLOAT3, [('VC', vc), ('UV', uv), ('F', fld),
                                          ('A', pins['A']), ('B', pins['B'])], -400, 420)
        return ((cust(PALM2_C, T.CMOT_FLOAT3, [('A', pins['A']), ('K', k), ('F', fld)], -100, -200), 'MP_BASE_COLOR'),
                (cust(PALM2_N, T.CMOT_FLOAT3, [('N', pins['N']), ('F', fld), ('VC', vc)], -100, 0), 'MP_NORMAL'),
                (cust(PALM2_R, T.CMOT_FLOAT1, [('R', pins['R']), ('K', k)], -100, 200), 'MP_ROUGHNESS'))

    def build(d, mp):
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(d['mat'], MDIR, u.Material, u.MaterialFactoryNew())
        if not isinstance(mat, u.Material) or _path(mat) != f"{mp}.{d['mat']}":
            fail(f'could not create {mp}')

        def cust(code, ot, ins, x, y):
            expr = M.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
            pins = []
            for nm, _ in ins:
                pin = u.CustomInput()
                pin.set_editor_property('input_name', nm)
                pins.append(pin)
            expr.set_editor_property('inputs', pins)
            expr.set_editor_property('code', code)
            expr.set_editor_property('output_type', ot)
            for nm, src in ins:
                if not M.connect_material_expressions(src, '', expr, nm):
                    fail(f'{mp}: missing pin {nm}')
            return expr

        uv = M.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1100, 0)
        vc = M.create_material_expression(mat, u.MaterialExpressionVertexColor, -1100, 200)
        fld = cust(d['code'][0], T.CMOT_FLOAT4, [('UV', uv), ('VC', vc)], -800, 0)
        outs = scan_outs(mat, cust, uv, vc, fld) if 'v2' in d else (
                (cust(d['code'][1], T.CMOT_FLOAT3, [('F', fld), ('VC', vc), ('UV', uv)], -400, -200), 'MP_BASE_COLOR'),
                (cust(NORMAL, T.CMOT_FLOAT3, [('F', fld)], -400, 0), 'MP_NORMAL'),
                (cust(d['code'][2], T.CMOT_FLOAT1, [('F', fld), ('VC', vc)], -400, 200), 'MP_ROUGHNESS'))
        for expr, prop in outs:
            if not M.connect_material_property(expr, '', getattr(u.MaterialProperty, prop)):
                fail(f'{mp}: missing property {prop}')
        mat.set_editor_property('used_with_instanced_static_meshes', True)
        M.recompile_material(mat)
        E.set_metadata_tag(mat, TAG, d['sig'])
        if not E.save_loaded_asset(mat, False):
            fail(f'{mp}: material save failed')
        return mat

    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if _path(world).split('.')[0] != MAP:
        fail(f'wrong map {_path(world)!r}, need {MAP}')
    scan_preflight()
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    components = [(a, c) for a in actors if a for c in a.get_components_by_class(u.StaticMeshComponent)
                  if c and c.get_editor_property('static_mesh')]
    plan = {}
    for sp, d in SPEC.items():  # Preflight both species, even when materials are cached.
        mesh, key, mp = E.load_asset(d['mesh']), _norm(d['slot']), f"{MDIR}/{d['mat']}"
        if not isinstance(mesh, u.StaticMesh):
            fail(f'{sp}: mesh missing {d["mesh"]}')
        slots = list(mesh.get_editor_property('static_materials'))
        names = [(_norm(m.get_editor_property('material_slot_name')),
                  m.get_editor_property('material_interface')) for m in slots]
        hit = [i for i, (sn, mi) in enumerate(names) if key in (sn, _norm(mi.get_name()) if mi else '')]
        if len(slots) != 5 or len(hit) != 1 or names[hit[0]][0] != key or not names[hit[0]][1] \
                or _norm(names[hit[0]][1].get_name()) != key:
            fail(f'{sp}: ambiguous/missing stem slot (sections={len(slots)} candidates={hit})')
        idx, dpath, own, opath = hit[0], _path(names[hit[0]][1]), None, f"{mp}.{d['mat']}"
        if E.does_asset_exist(mp):
            own = E.load_asset(mp)
            if not isinstance(own, u.Material) or str(E.get_metadata_tag(own, TAG)) != d['sig']:
                fail(f'{sp}: unrelated or stale asset at {mp}; refusing overwrite')
        old = None
        if 'old' in d:
            name, signature = d['old']
            if E.does_asset_exist(f'{MDIR}/{name}'):
                prev = E.load_asset(f'{MDIR}/{name}')
                if isinstance(prev, u.Material) and str(E.get_metadata_tag(prev, TAG)) == signature:
                    old = f'{MDIR}/{name}.{name}'
            if own and len(textures) != len(SCAN):
                fail('cached palm material has missing scan assets; verify its saved references')
        rows, st = [], dict(components=0, instances=0, bound=0, already=0, custom_kept=0)
        for a, c in components:
            if _path(c.get_editor_property('static_mesh')) != _path(mesh):
                continue
            before = [_path(c.get_material(j)) for j in range(c.get_num_materials())]
            if len(before) < len(slots):
                fail(f'{sp}: incomplete component materials on {_path(c)}')
            state = 'already' if before[idx] == opath else 'bound' if before[idx] in (dpath, old) else 'custom_kept'
            if state == 'custom_kept':
                u.log_warning(f'{MARK} {sp}: unexpected stem override kept {_path(c)} -> {before[idx]}')
            st['components'] += 1
            st['instances'] += c.get_instance_count() if isinstance(c, u.InstancedStaticMeshComponent) else 1
            rows.append((c, state, before))
        if not any(s != 'custom_kept' for _, s, _ in rows):
            fail(f'{sp}: zero eligible components ({st})')
        if own is None and any(s == 'already' for _, s, _ in rows):
            fail(f'{sp}: component references missing {mp}')
        plan[sp] = dict(d=d, mp=mp, idx=idx, own=own, rows=rows, st=st, old=old)
    # Build both materials before binding the first. Never edit shared mesh defaults.
    load_scans()
    for p in plan.values():
        p['mat'] = p['own'] or build(p['d'], p['mp'])
    for sp, p in plan.items():
        mat, idx = p['mat'], p['idx']
        for c, state, before in p['rows']:
            if state == 'bound':
                c.modify()
                c.set_material(idx, mat)
            after = [_path(c.get_material(j)) for j in range(c.get_num_materials())]
            want = list(before)
            if state != 'custom_kept':
                want[idx] = _path(mat)
            if after != want:
                fail(f'VERIFY_FAILED {sp} {_path(c)} before={before} after={after}')
            p['st'][state] += 1
        p['st']['material_created'] = p['own'] is None
    res = {sp: p['st'] for sp, p in plan.items()}
    noop = all(not s['bound'] and not s['material_created'] for s in res.values())
    pp = plan['palm']
    migrated = sum(before[pp['idx']] == pp['old'] for _, _, before in pp['rows'])
    u.log(f'{MARK} PHOTO PolyHaven palm_tree_bark color/normalDX/roughness=3 '
          f'UV0 tile={TILE} v1_overrides_rebound={migrated} material={pp["mp"]}')
    for sp, s in res.items():
        u.log(f'{MARK} RESULT species={sp} ' + ' '.join(f'{k}={v}' for k, v in s.items()))
    u.log(f'{MARK} DONE ok=True noop={noop}')
    return res


if __name__ == '__main__':
    run()

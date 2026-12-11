"""Ruin masonry pass for the four ruined houses of L_RiverVillage. Call run() in the Editor.

Run it after heritage_facades.run(); the caller owns the level save. plan(layout)
is pure and testable without Unreal. In the Editor this module writes only its
digest-named material under /Game/RiverNative/RuinMasonry, overrides slot 0 on
the 178 ruin wall components, and owns one tagged non-colliding skin ISM actor.
Pass 19: plan() also bakes the four house centres and the broken-top profiles
into the shader, which classifies outward faces from world P,N and coats them
in aged yellow ochre render with lime-edged losses and chipped broken tops; the
digest covers that generated code. No new silhouette geometry or collision.
"""
import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path

LEVEL = '/Game/RiverNative/L_RiverVillage'
ROOT = '/Game/RiverNative/RuinMasonry'
TAG = 'RF_RuinMasonry'
SKIN = .8      # cm, laid outside the existing heritage ochre outer plane
OCHRE = 3.2    # cm, thickness of the heritage skin already on the wall
EXPECTED = 178

HEAD = '''
struct RMN {
  float h(float2 p){float3 q=frac(float3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return frac((q.x+q.y)*q.z);}
  float n(float2 p){float2 i=floor(p),f=frac(p);f=f*f*(3.-2.*f);
    return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1.),f.x),f.y);}
  float f(float2 p){return .5*n(p)+.27*n(p*2.13+17.)+.15*n(p*4.7+41.)+.08*n(p*9.9+7.);}
} R;
N=normalize(N);
float3 a=abs(N);
bool cap=a.z>.6;
float2 q0=cap?P.xy:float2(a.x>a.y?P.y+5.6:P.x,P.z);
float fw=max(length(ddx(P)),length(ddy(P)));
float far=saturate((fw-1.5)/5.);
float damp=smoothstep(.47,.74,.8*R.f(q0*.008+9.)+.42*saturate(1.-P.z/140.));
'''
COLOR = '''
float2 m=float2(22.5,cap?11.5:7.5);
float row=floor(q0.y/m.y);
float2 q=q0;
q.x+=m.x*(.5*(row-2.*floor(row*.5))+.07*(R.h(float2(row,3.7))-.5));
float2 id=float2(floor(q.x/m.x),row);
float2 c=(frac(q/m)-.5)*m;
float k1=R.h(id),k2=R.h(id+71.3),k3=R.h(id+float2(13.1,47.7)),k4=R.h(id+float2(5.9,91.));
float2 hb=m*.5-.5-float2(.3,.2)*k3;
float rad=.25+1.5*k2*k2;
float2 d2=abs(c)-hb+rad;
float sd=length(max(d2,0.))+min(max(d2.x,d2.y),0.)-rad;
sd+=(R.n(q*.9)-.5)*.45+(R.n(q*.23+id)-.5)*.7*k2;
float2 kc=float2(k1>.5?hb.x:-hb.x,k4>.5?hb.y:-hb.y);
sd=max(sd,3.4*saturate((k2-.5)*2.)*(.55+.9*R.n(q*.6+id))-length(c-kc));
float e=max(.3,fw*.7);
float B=lerp(1.-smoothstep(-e,e,sd),.85,far);
float g=R.n(q*2.3);
float fire=.55*R.n(id*float2(.23,.31)+2.)+.45*k1;
float3 col=lerp(float3(.30,.092,.05),float3(.47,.20,.09),smoothstep(.2,.8,fire));
col=lerp(col,float3(.56,.34,.20),.6*smoothstep(.72,1.,k3));
col=lerp(col,float3(.085,.04,.03),.8*step(.87,k4));
float em=smoothstep(-1.5,-.1,sd)*(1.-far);
col=lerp(col,k3>.45?float3(.60,.39,.25):float3(.12,.055,.04),.5*em);
col*=.86+.28*g;
float3 mc=float3(.30,.265,.205)*(.72+.5*R.n(q0*1.3));
float pit=smoothstep(.7,.9,R.n(q*.8+31.))*(1.-far);
float3 o=lerp(mc,col*(1.-.3*pit),B);
float H=lerp(-.6,(g-.5)*.07-.22*pit-.25*em,B)*(1.-.8*far);
float fld=.72*R.f(q0*.012+3.)+.28*R.f(q0*.07+11.)+(R.n(q0*.9)-.5)*.03-(cap?1.:0.);
float pw=.004+.012*fw;
float th=.60;
float under=smoothstep(th-.024,th-.024+pw,fld);
float coat=smoothstep(th,th+pw,fld);
float fin=smoothstep(th+.05,th+.05+pw,fld+.05*(R.n(q0*.35)-.5));
float3 pc=lerp(float3(.50,.27,.165),float3(.56,.46,.31),coat);
pc=lerp(pc,float3(.69,.64,.53),fin*.85);
pc*=.8+.3*R.n(q0*.17)+.1*(g-.5);
o=lerp(o,pc,under);
H=lerp(H,.3+.12*(B-1.)+.35*coat+.2*fin+.05*(R.n(q0*1.7)-.5),under);
float2 rl=P.xy-hc;
float fs=a.x>a.y?N.x:N.y;
float od=(a.x>a.y?rl.x:rl.y)*sign(fs);
if(!cap&&od>343.){
float2 qs=q0+float2(0.,700.*(4.*hk+(a.x>a.y?0.:2.)+step(0.,fs)));
float ls=R.f(qs*.007)+(R.n(q0*.9)-.5)*.03;
ls+=.55*(1.-smoothstep(4.,12.+26.*R.n(qs*.04+.6*k1),top-P.z));
float li=1.-smoothstep(th-pw,th,ls);
float pa=1.-smoothstep(th-.03-pw,th-.03,ls);
float3 yo=lerp(float3(.50,.31,.085),float3(.61,.42,.15),R.f(qs*.021+7.));
yo*=.86+.2*R.n(float2(qs.x*.11,qs.y*.012))+.06*(g-.5);
o=lerp(o,lerp(float3(.70,.66,.56)*(.85+.25*g),yo,pa),li);
H=lerp(H,.34+.14*pa+.03*(R.n(q0*1.7)-.5),li);
}
float dust=smoothstep(.5,.9,R.n(q0*.05+23.))*(1.-damp);
o=lerp(o,float3(.43,.37,.28),.2*dust);
o*=lerp(float3(1.,1.,1.),float3(.55,.6,.5),damp);
return float4(o,H);
'''
BUMP = HEAD + '''
float3 dx=ddx(P),dy=ddy(P),t1=cross(dy,N),t2=cross(N,dx);
float det=dot(dx,t1),ad=abs(det);
float3 gr=(ddx(H)*t1+ddy(H)*t2)*sign(det)*(1.-far);
gr*=min(1.,1.7*ad/max(length(gr),1e-8));
float3 n=ad>1e-8?normalize(ad*N-gr):N;
float mm=1.-smoothstep(-.5,-.1,H),pm=smoothstep(.12,.3,H);
float ro=lerp(lerp(.85,.96,mm),.93,pm)+.06*(R.n(q0*2.3)-.5)-.3*damp;
return float4(n,saturate(ro));
'''


def plan(layout):
    """Return core label/centre/size targets and exterior skin boxes, all in world cm."""
    ruins = {h['id']: h for h in layout['houses'] if h['ruin'] in (1, 2)}
    if len(ruins) != 4:
        raise ValueError('Expected four ruined houses, found %d' % len(ruins))
    hs = sorted(ruins.values(), key=lambda r: r['id'])
    gen = 'float2 hc=float2(%.1f,%.1f),hd;float hk=0.;\n' % (100*hs[0]['x'], 100*hs[0]['z'])
    for k, r in enumerate(hs[1:], 1):
        gen += ('hd=float2(%.1f,%.1f);if(distance(P.xy,hd)<distance(P.xy,hc)){hc=hd;hk=%d.;}\n'
                % (100*r['x'], 100*r['z'], k))
    tops, vals = '', []
    core, skin, bank, front_n, end_n = [], [], defaultdict(int), 0, 0
    for i, w in enumerate(layout['walls']):
        h = ruins.get(w.get('houseId'))
        if h is None:
            continue
        cx, cy, cz = 100*w['x'], 100*w['z'], 100*w['y']
        sx, sy, sz = 100*w['w'], 100*w['d'], 100*w['h']
        if w.get('profile'):  # continuous broken-top lookup, world cm
            pr, ax = w['profile'], 'x' if w['w'] >= w['d'] else 'y'
            lo, ln, n = (cx-sx/2, sx, len(pr)-1) if ax == 'x' else (cy-sy/2, sy, len(pr)-1)
            tops += ('if(abs(P.x-(%.1f))<%.1f&&abs(P.y-(%.1f))<%.1f){float t=clamp((P.%s-(%.1f))*%.6f,0.,%d.);'
                     'int j=min(int(t),%d);top=min(top,%.1f+%.1f*lerp(RP[%d+j],RP[%d+j+1],t-float(j)));}\n'
                     % (cx, sx/2+(0 if ax == 'x' else 5), cy, sy/2+(5 if ax == 'x' else 0), ax, lo, n/ln, n,
                        n-1, cz-sz/2, sz, len(vals), len(vals)))
            vals += pr
        if 'profile' not in w:
            core.append(('Walls_%03d' % i, (cx, cy, cz), (sx, sy, sz)))
            bank[h['side']] += 1
        else:
            prof = w['profile']
            n, axis = len(prof)-1, 0 if w['w'] >= w['d'] else 1
            long_size = sx if axis == 0 else sy
            for j in range(n):
                sh = sz*.5*(prof[j]+prof[j+1])
                if sh <= 0:
                    continue
                off = long_size*((j+.5)/n-.5)
                size = (long_size/n, sy, sh) if axis == 0 else (sx, long_size/n, sh)
                core.append(('Broken_%03d_%02d' % (i, j),
                             (cx+(off if axis == 0 else 0), cy+(off if axis == 1 else 0),
                              cz+.5*(sh-sz)), size))
                bank[h['side']] += 1
        # Exterior skin: the same faces and subdivisions heritage_facades covers.
        key = w['id'][len(h['id'])+1:]
        sign = -h['side']
        is_front = abs(w['x']-(h['x']-h['side']*3.5)) < .001 and w['w'] < w['d']
        is_end = key.startswith(('end-', 'lintel-'))
        if not (is_front or is_end):
            continue
        prof = w.get('profile', [1, 1])
        n = len(prof)-1
        along = sy if is_front else sx
        for j in range(n):
            off = along*((j+.5)/n-.5)
            height = sz*.5*(prof[j]+prof[j+1])
            if height <= 0:
                continue
            z = cz-sz/2+height/2
            if is_front:
                face = cx+sign*(sx/2+OCHRE)
                skin.append(((face+sign*SKIN/2, cy+off, z), (SKIN, along/n, height)))
                front_n += 1
            else:
                edge = 1 if w['z'] > h['z'] else -1
                face = cy+edge*(sy/2+OCHRE)
                skin.append(((cx+off, face+edge*SKIN/2, z), (along/n, SKIN, height)))
                end_n += 1
    if len(core) != EXPECTED or sorted(bank.values()) != [EXPECTED//2]*2:
        raise ValueError('Ruin wall count changed: %d %s' % (len(core), dict(bank)))
    if len({c[0] for c in core}) != len(core) or not skin:
        raise ValueError('Duplicate source labels or empty exterior skin')
    color = '%s%sstatic const float RP[%d]={%s};\nfloat top=1e6;\n%s%s' % (
        HEAD, gen, max(len(vals), 1), ','.join('%.3f' % v for v in vals) or '0.', tops, COLOR)
    name = 'M_RuinMasonry_' + hashlib.sha1((color + BUMP).encode('ascii')).hexdigest()[:10]
    return {'core': core, 'skin': skin, 'front': front_n, 'end': end_n, 'color': color, 'name': name}


def material(u, name, shader):
    lib, ed = u.EditorAssetLibrary, u.MaterialEditingLibrary
    path = ROOT+'/'+name
    if lib.does_asset_exist(path):
        return lib.load_asset(path)
    m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, ROOT, u.Material, u.MaterialFactoryNew())
    if not m:
        raise RuntimeError('Cannot create ' + path)
    m.set_editor_property('used_with_instanced_static_meshes', True)
    m.set_editor_property('tangent_space_normal', False)
    pos = ed.create_material_expression(m, u.MaterialExpressionWorldPosition, -1100, 0)
    nrm = ed.create_material_expression(m, u.MaterialExpressionVertexNormalWS, -1100, 220)

    def custom(code, names, x, y):
        node = ed.create_material_expression(m, u.MaterialExpressionCustom, x, y)
        pins = []
        for name in names:
            pin = u.CustomInput()
            pin.set_editor_property('input_name', name)
            pins.append(pin)
        node.set_editor_property('inputs', pins)
        node.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT4)
        node.set_editor_property('code', code)
        return node

    def mask(x, y, **channels):
        node = ed.create_material_expression(m, u.MaterialExpressionComponentMask, x, y)
        for k in 'rgba':
            node.set_editor_property(k, bool(channels.get(k)))
        return node

    color = custom(shader, ('P', 'N'), -800, 0)
    bump = custom(BUMP, ('P', 'N', 'H'), -350, 220)
    rgb, height = mask(-560, 0, r=1, g=1, b=1), mask(-560, 120, a=1)
    normal, rough = mask(-140, 220, r=1, g=1, b=1), mask(-140, 340, a=1)
    P = u.MaterialProperty
    if not all((ed.connect_material_expressions(pos, '', color, 'P'),
                ed.connect_material_expressions(nrm, '', color, 'N'),
                ed.connect_material_expressions(color, '', rgb, ''),
                ed.connect_material_expressions(color, '', height, ''),
                ed.connect_material_expressions(pos, '', bump, 'P'),
                ed.connect_material_expressions(nrm, '', bump, 'N'),
                ed.connect_material_expressions(height, '', bump, 'H'),
                ed.connect_material_expressions(bump, '', normal, ''),
                ed.connect_material_expressions(bump, '', rough, ''),
                ed.connect_material_property(rgb, '', P.MP_BASE_COLOR),
                ed.connect_material_property(normal, '', P.MP_NORMAL),
                ed.connect_material_property(rough, '', P.MP_ROUGHNESS))):
        lib.delete_loaded_asset(m)
        raise RuntimeError('Disconnected material graph: ' + path)
    ed.recompile_material(m)
    if not lib.save_loaded_asset(m):
        raise RuntimeError('Material save failed: ' + path)
    try:
        if ed.get_statistics(m).get_editor_property('num_pixel_shader_instructions') <= 0:
            u.log_warning('RF_RUIN_MASONRY shader statistics empty; check the HLSL compile log for ' + path)
    except Exception as exc:
        u.log_warning('RF_RUIN_MASONRY statistics unavailable: %s' % exc)
    return m


def _layout(layout_path):
    path = layout_path or os.environ.get('RIVER_LAYOUT')
    if not path and os.environ.get('NATIVE_RIVER_QA'):
        path = Path(os.environ['NATIVE_RIVER_QA'])/'layout.json'
    if not path:
        path = Path(__file__).resolve().parents[3]/'.local/river-native-village-1211/view01/layout.json'
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def run(layout_path=None):
    import unreal as u
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if not world or world.get_path_name().split('.')[0] != LEVEL:
        raise RuntimeError('Ruin masonry pass requires the open saved map ' + LEVEL)
    p = plan(_layout(layout_path))
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    by_label, old = defaultdict(list), []
    for a in actors.get_all_level_actors():
        by_label[a.get_actor_label()].append(a)
        if a.actor_has_tag(TAG):
            old.append(a)
    # Atomic preflight: every expected source wall must exist exactly once, in place.
    targets, bad = [], []
    for label, centre, _ in p['core']:
        found = by_label.get(label, [])
        if len(found) != 1:
            bad.append('%s x%d' % (label, len(found)))
            continue
        origin, _extent = found[0].get_actor_bounds(False)
        if max(abs(origin.x-centre[0]), abs(origin.y-centre[1]), abs(origin.z-centre[2])) > 2.:
            bad.append(label + ' moved')
            continue
        comps = [c for c in found[0].get_components_by_class(u.StaticMeshComponent)
                 if not isinstance(c, u.InstancedStaticMeshComponent)]
        if len(comps) != 1:
            bad.append('%s components=%d' % (label, len(comps)))
            continue
        targets.append(comps[0])
    if bad or len(targets) != EXPECTED:
        raise RuntimeError('Ruin masonry preflight failed (%d): %s' % (len(bad), ', '.join(bad[:12])))
    cube = u.EditorAssetLibrary.load_asset('/Engine/BasicShapes/Cube')
    mat = material(u, p['name'], p['color'])
    if not cube or not mat:
        raise RuntimeError('Missing cube mesh or ruin masonry material')
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    host, done = None, []
    try:
        host = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator())
        if not host:
            raise RuntimeError('Cannot spawn ruin masonry skin host')
        host.set_actor_enable_collision(False)
        host.set_editor_property('tags', [u.Name(TAG)])
        host.set_folder_path('River Heritage')
        root = sub.k2_gather_subobject_data_for_instance(host)[0]
        sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root,
                              new_class=u.InstancedStaticMeshComponent, blueprint_context=None))
        c, = host.get_components_by_class(u.InstancedStaticMeshComponent)
        c.set_mobility(u.ComponentMobility.STATIC)
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        c.set_editor_property('can_ever_affect_navigation', False)
        c.set_static_mesh(cube)
        c.set_material(0, mat)
        c.add_instances([u.Transform(u.Vector(*pos), u.Rotator(), u.Vector(*(v/100 for v in size)))
                         for pos, size in p['skin']], False, True, False)
        if c.get_instance_count() != len(p['skin']):
            raise RuntimeError('Incomplete ruin masonry skin batch')
        for comp in targets:
            done.append((comp, list(comp.get_editor_property('override_materials'))))
            comp.set_material(0, mat)
            if comp.get_material(0) != mat:
                raise RuntimeError('Slot 0 rejected on ' + comp.get_owner().get_actor_label())
    except Exception:
        for comp, previous in done:
            comp.set_editor_property('override_materials', previous)
        if host:
            actors.destroy_actor(host)
        raise
    for previous in old:
        if not actors.destroy_actor(previous):
            raise RuntimeError('Could not replace previous tagged ruin masonry skin')
    host.set_actor_label('RF_RuinMasonry_Skin')
    counts = {'core': len(targets), 'skin': len(p['skin']), 'front': p['front'], 'end': p['end']}
    u.log('RF_RUIN_MASONRY_READY core=%d skin=%d front=%d end=%d previous_skins=%d material=%s '
          'collision=untouched level_save=caller' %
          (counts['core'], counts['skin'], counts['front'], counts['end'], len(old), p['name']))
    return counts


if __name__ == '__main__':
    run()

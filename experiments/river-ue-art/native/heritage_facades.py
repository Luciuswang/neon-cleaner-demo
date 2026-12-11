"""River-facing heritage art layer. Execute this file in the saved village, or call run().

Only its tagged decorative actors and dedicated material packages are owned here.
The caller owns the level save. Geometry planning is also usable without Unreal.
"""
import json
import math
import os
from collections import defaultdict
from pathlib import Path

LEVEL = '/Game/RiverNative/L_RiverVillage'
ROOT = '/Game/RiverNative/Heritage/Materials'
TAG = 'RF_HeritageFacades'
# Linear base colors: pigment in shadow, sun-bleached finish, roughness.
PALETTE = {
    'Ochre': ((.39, .169, .046), (.74, .445, .145), .91),
    'Lime': ((.54, .46, .32), (.85, .78, .60), .87),
    'Jade': ((.052, .175, .137), (.245, .392, .302), .78),
    'Clay': ((.272, .071, .037), (.535, .195, .083), .85),
    'Fired': ((.186, .049, .027), (.40, .12, .059), .87),
}


def plan(layout):
    pools = defaultdict(list)
    for h in layout['houses']:
        hid, side, ruin = h['id'], h['side'], h['ruin']
        walls = {w['id'][len(hid)+1:]: w for w in layout['walls'] if w.get('houseId') == hid}
        cx, cy = h['x']*100, h['z']*100
        sign = -side
        base = walls['side-base-%d' % sign] if ruin else walls['facade-base']
        face = (base['x'] + sign*base['w']/2)*100

        def part(mat, x, y, z, dx, dy, dz, roll=0., pitch=0., mesh='Cube'):
            if min(dx, dy, dz) <= 0:
                raise ValueError('Invalid dimensions on ' + hid)
            pools[mat, mesh].append(((x, y, z), (roll, pitch, 0.), (dx/100, dy/100, dz/100)))

        def front(mat, out, t, z, depth, width, height, **kw):
            part(mat, face+sign*out, cy+t, z, depth, width, height, **kw)

        # Follow the very same per-course profile average as build_village.py.
        # Apply skins to existing solid faces only, including the two end returns.
        for key, w in walls.items():
            is_front = (abs(w['x']-base['x']) < .001 and w['w'] < w['d'])
            is_end = key.startswith(('end-', 'lintel-'))
            if not (is_front or is_end):
                continue
            profile = w.get('profile', [1, 1])
            count = len(profile)-1
            along = 100*(w['d'] if is_front else w['w'])
            for j in range(count):
                offset = along*((j+.5)/count-.5)
                height = w['h']*50*(profile[j]+profile[j+1])
                z = (w['y']-w['h']/2)*100+height/2
                if is_front:
                    front('Ochre', 1.6, (w['z']-h['z'])*100+offset, z, 3.2, along/count, height)
                else:
                    edge = 1 if w['z'] > h['z'] else -1
                    part('Ochre', w['x']*100+offset, w['z']*100+edge*(w['d']*50+1.6),
                         z, along/count, 3.2, height)
        if ruin == 2:
            continue

        # These are real voids, not painted panes. The recessed wood is an open
        # casement with narrow muntins; retain a clear view through the opening.
        if ruin:
            head = walls['window-head-%d' % sign]
            width = head['d']*100
            bottom = (base['y']+base['h']/2)*100
            top = (head['y']-head['h']/2)*100
        else:
            left, right = walls['facade-jamb--1'], walls['facade-jamb-1']
            width = ((right['z']-right['d']/2)-(left['z']+left['d']/2))*100
            bottom = (base['y']+base['h']/2)*100
            mid = walls['facade-mid']
            top = (mid['y']-mid['h']/2)*100
        height = top-bottom
        for e in (-1, 1):
            front('Lime', 4, e*(width/2+4), (bottom+top)/2, 13, 8, height+10)
            # Shutters fold out against solid masonry, never into a door bay.
            sw = min(width*.46, 44)
            t = e*(width/2+11+sw/2)
            for edge in (-1, 1):
                front('Jade', 9, t+edge*(sw/2-2), (bottom+top)/2, 5, 4, height-4)
                front('Jade', 9, t, (bottom+top)/2+edge*(height/2-5), 5, sw, 6)
            rows = max(6, int((height-14)/8))
            for i in range(rows):
                front('Jade', 9, t, bottom+7+(i+.5)*(height-14)/rows,
                      6, sw-7, 4.4, pitch=sign*28)
        front('Lime', 5, 0, bottom-4, 22, width+25, 8)
        front('Lime', 4, 0, top+5, 15, width+23, 10)
        front('Jade', -8, 0, (bottom+top)/2, 4, 3.5, height)
        front('Jade', -8, 0, bottom+height*.64, 4, width, 3)
        if ruin:
            continue

        # Segmental archivolts finish ABOVE each 230 cm clear side bay.
        # Treads flank the existing central bench, outside the signed openings.
        for e in (-1, 1):
            jamb, end = walls['facade-jamb-%d' % e], walls['facade-end-%d' % e]
            inner = abs(jamb['z']-h['z'])*100+jamb['d']*50
            outer = abs(end['z']-h['z'])*100-end['d']*50
            r = (outer-inner)/2
            t = e*(inner+r)
            spring = (end['y']+end['h']/2)*100+8
            for j in range(11):
                a, b = math.pi*j/11, math.pi*(j+1)/11
                dy, dz = r*(math.cos(b)-math.cos(a)), 37*(math.sin(b)-math.sin(a))
                front('Lime', 6, t+r*(math.cos(a)+math.cos(b))/2,
                      spring+18.5*(math.sin(a)+math.sin(b)), 14,
                      math.hypot(dy, dz)+1, 10, roll=-math.degrees(math.atan2(dz, dy)))
            for i in range(3):
                front('Clay' if i != 1 else 'Fired', 24+22*i, e*105, (3-i)*3,
                      22, 43, (3-i)*6)
        # Roman pan-and-cover roof: overlapping curved cap tiles, grouped by clay.
        # Pitch and overhang follow the actual native roof, not the web roof.
        W, D, H = (h[k]*100 for k in ('w', 'd', 'h'))
        run, slope = D/2+45, .64
        rake = math.degrees(math.atan(slope))
        cols = max(1, round((W+70)/23))
        rows = math.ceil(run/37)
        for e in (-1, 1):
            for i in range(cols):
                x = cx-(W+70)/2+(i+.5)*(W+70)/cols
                for j in range(rows):
                    y = (j+.5)*run/rows
                    dark = (13*i+7*j+side+e)%11 < 3
                    part('Fired' if dark else 'Clay', x, cy+e*y, H+D*.32-slope*y+15,
                         21, 11, run/rows*math.hypot(1, slope)+1.8,
                         roll=e*(90+rake), mesh='Cylinder')
        for i in range(cols):
            part('Clay', cx-(W+70)/2+(i+.5)*(W+70)/cols, cy, H+D*.32+22,
                 27, 25, (W+70)/cols+1, pitch=90, mesh='Cylinder')
    return pools


def material(u, key):
    lib, ed = u.EditorAssetLibrary, u.MaterialEditingLibrary
    name = 'M_Heritage_' + key + '_01'
    path = ROOT+'/'+name
    if lib.does_asset_exist(path):
        return lib.load_asset(path)
    m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, ROOT, u.Material, u.MaterialFactoryNew())
    if not m:
        raise RuntimeError('Cannot create ' + path)
    m.set_editor_property('used_with_instanced_static_meshes', True)
    pos = ed.create_material_expression(m, u.MaterialExpressionWorldPosition, -650, 0)
    node = ed.create_material_expression(m, u.MaterialExpressionCustom, -350, 0)
    pin = u.CustomInput()
    pin.set_editor_property('input_name', 'P')
    node.set_editor_property('inputs', [pin])
    node.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT3)
    low, high, rough = PALETTE[key]
    rgb = lambda c: 'float3(%s)' % ','.join(str(v) for v in c)
    # Continuous broad tide marks, salt bloom, fine flecks and vertical rain streaks;
    # no UVs, texture imports, or per-instance noise seams.
    noise = '''
struct HeritageNoise {
  float h(float2 p) { float3 q=frac(float3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33); return frac((q.x+q.y)*q.z); }
  float n(float2 p) { float2 i=floor(p), f=frac(p); f=f*f*(3.-2.*f);
    return lerp(lerp(h(i),h(i+float2(1,0)),f.x),lerp(h(i+float2(0,1)),h(i+1.),f.x),f.y); }
} N;
float2 uv=float2(P.x+P.y*.91,P.z+.17*P.x);
float cloud=.64*N.n(uv*.012)+.36*N.n(uv*.041);
float grit=N.n(uv*.37);
'''
    color = 'float3 c=lerp(%s,%s,smoothstep(.19,.81,cloud));\n' % (rgb(low), rgb(high))
    if key == 'Ochre':
        color += '''
float tide=1.-smoothstep(13.,79.,P.z-34.*N.n(uv*.021));
float drip=smoothstep(.49,.87,N.n(uv*float2(.087,.008)));
float chips=smoothstep(.59,.72,.57*cloud+.28*N.n(uv*.13)+.15*grit);
c=lerp(c,float3(.59,.515,.377),chips*.89);
c*=1.-.30*tide-.14*drip;'''
    node.set_editor_property('code', noise+color+'\nreturn c*(.95+.1*grit);')
    roughness = ed.create_material_expression(m, u.MaterialExpressionConstant, -350, 190)
    roughness.set_editor_property('r', rough)
    if not all((ed.connect_material_expressions(pos, '', node, 'P'),
                ed.connect_material_property(node, '', u.MaterialProperty.MP_BASE_COLOR),
                ed.connect_material_property(roughness, '', u.MaterialProperty.MP_ROUGHNESS))):
        raise RuntimeError('Disconnected material graph: '+path)
    ed.recompile_material(m)
    if not lib.save_loaded_asset(m):
        raise RuntimeError('Material save failed: '+path)
    return m


def run(layout_path=None):
    import unreal as u
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if not world or world.get_path_name().split('.')[0] != LEVEL:
        raise RuntimeError('Heritage pass requires the open saved map ' + LEVEL)
    path = layout_path or os.environ.get('RIVER_LAYOUT')
    if not path:
        path = (Path(__file__).resolve().parents[3]/'.local/river-native-village-1211/view01/layout.json')
    layout = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if sorted((h['side'], h['ruin'], h['w'], h['d']) for h in layout['houses']) != [
            (side, ruin, 7, 7) for side in (-1, 1) for ruin in (0, 1, 2)]:
        raise RuntimeError('Signed village layout changed; recheck openings before applying')
    pools = plan(layout)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    old = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    meshes = {k: u.EditorAssetLibrary.load_asset('/Engine/BasicShapes/'+k) for _, k in pools}
    mats = {k: material(u, k) for k in sorted({k for k, _ in pools})}
    if not all(meshes.values()) or not all(mats.values()):
        raise RuntimeError('Missing facade mesh or material')
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    made = []
    try:
        for (key, shape), pieces in sorted(pools.items()):
            host = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator())
            if not host:
                raise RuntimeError('Cannot spawn heritage instance host')
            made.append(host)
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
            c.set_static_mesh(meshes[shape])
            c.set_material(0, mats[key])
            transforms = [u.Transform(u.Vector(*p), u.Rotator(roll=r, pitch=t, yaw=y), u.Vector(*s))
                          for p, (r, t, y), s in pieces]
            c.add_instances(transforms, False, True, False)
            if c.get_instance_count() != len(pieces):
                raise RuntimeError('Incomplete heritage batch: '+key)
    except Exception:
        for host in made:
            actors.destroy_actor(host)
        raise
    for host in old:
        if not actors.destroy_actor(host):
            raise RuntimeError('Could not replace previous tagged heritage layer')
    for host, (key, shape) in zip(made, sorted(pools)):
        host.set_actor_label('RF_Heritage_'+key+'_'+shape)
    counts = {k+'_'+s: len(v) for (k, s), v in sorted(pools.items())}
    u.log('RF_HERITAGE_READY houses=6 open_facade_bays=4 window_recesses=4 '
          'huts=untouched previous_batches=%d batches=%d instances=%s level_save=caller' %
          (len(old), len(counts), counts))
    return counts


if __name__ == '__main__':
    run()

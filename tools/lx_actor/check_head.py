"""Validate the UE preview component, not just the editable face parameters.

Blender -b --factory-startup --python-exit-code 1 -P tools/lx_actor/check_head.py -- RUN
RUN is the raw UE output directory. No project writes or image generation.
"""
from pathlib import Path
from itertools import combinations
import json
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def check(run, base):
    state=read(run/'reopened.json')
    if state!=read(run/'applied.json') or len(state['points'])!=85:
        raise ValueError('Unexpected change to the saved shape')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(run/'Head.fbx'),use_image_search=False,use_anim=False)
    head=max((o for o in bpy.context.scene.objects if o.type=='MESH'),key=lambda o:len(o.data.vertices))
    verts=[(head.matrix_world@v.co)*100 for v in head.data.vertices]
    nearest=KDTree(len(verts))
    for i,v in enumerate(verts):
        nearest.insert(v,i)
    nearest.balance()
    # UE's X maps to Blender X. The FBX importer flips Y. Stored accessory
    # geometry is yawed 180 degrees relative to the native MetaHuman frame.
    matches=[nearest.find(Vector((x,-y,z))) for x,y,z in state['points']]
    max_mm=max(m[2] for m in matches)*10
    if len({m[1] for m in matches})!=85 or max_mm>.01:
        raise ValueError(f'Preview geometry diverges from saved face: {max_mm:.6f} mm')
    skin=BVHTree.FromPolygons([Vector((-v.x,v.y,v.z)) for v in verts],
                              [list(f.vertices)[::-1] for f in head.data.polygons])
    parts={}
    for key in ('ear/fitted','braid/braid','fringe/fringe'):
        parts[key]={m['name']:BVHTree.FromPolygons(m['v'],m['f'],all_triangles=True)
                    for m in read(base/(key+'.json'))}
    for a,b in combinations(parts.values(),2):
        for x,ta in a.items():
            for y,tb in b.items():
                if ta.overlap(tb):
                    raise ValueError(f'Intersecting accessories {x} and {y}')
    contacts=sorted(n for n,t in parts['ear/fitted'].items() if t.overlap(skin))
    if not ('SilverCuff' in contacts and 'PivotAxle' in contacts):
        raise ValueError('Ear attachment does not seat on the head')
    if any(n.startswith('Mint') or n=='GunmetalRail' for n in contacts):
        raise ValueError('Lamp or rail embedded in ear')
    return dict(name=state['name'],landmarks=len(matches),face_vertices=len(verts),
                max_error_mm=max_mm,ear_contact=contacts,cross_part_intersections=0)


if __name__=='__main__':
    run=Path(sys.argv[sys.argv.index('--')+1]).resolve()
    base=Path(__file__).resolve().parents[2]/'.local/lx-actor'
    print('Head geometry verified',json.dumps(check(run,base)))

"""Fit local ear.json to Source_Head.fbx. Run with Blender 5.3 -b -P.
Repeat after head edits. World output is centimetres, anatomical left -X.
"""
from pathlib import Path
import json
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[2]/'.local/lx-actor'
HEAD=ROOT/'fit/Latest_Head.fbx'
DEVICE=ROOT/'ear/ear.json'
OUT=ROOT/'ear/fitted.json'
BRAID=ROOT/'braid/braid.json'


def cm(v):
    return Vector((-100*v.x,100*v.y,100*v.z))


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(HEAD),use_image_search=False,use_anim=False)
    objs=bpy.context.scene.objects
    rig=next(o for o in objs if o.type=='ARMATURE' and 'FACIAL_L_Ear4' in o.data.bones)
    mesh=next(o for o in objs if o.type=='MESH' and 'FACIAL_L_Ear4' in o.vertex_groups)
    verts=[cm(mesh.matrix_world@v.co) for v in mesh.data.vertices]
    skin=BVHTree.FromPolygons(verts,[list(f.vertices)[::-1] for f in mesh.data.polygons])
    groups={mesh.vertex_groups['FACIAL_L_Ear'+str(i)].index for i in range(1,5)}
    shell=[verts[v.index] for v in mesh.data.vertices
           if sum(g.weight for g in v.groups if g.group in groups)>.4]
    def landmark(i):
        return cm(rig.matrix_world@rig.data.bones['FACIAL_L_Ear'+str(i)].head_local)
    lobe,helix,mid=landmark(4),landmark(2),landmark(3)
    sz=(helix.z-lobe.z)/4.845
    assert lobe.x<0 and .65<sz<1.4
    y=lobe.y+.087*sz
    z=lobe.z-.464*sz
    hit=skin.ray_cast((-25,y,z),(1,0,0))[0]
    assert hit and abs(hit.x-lobe.x)<1.25
    pin=Vector((hit.x-.152*sz,y,z))
    upper=[v for v in shell if abs(v.z-(z+3.86*sz))<.227*sz and v.x<mid.x+.56*sz]
    side=min(v.x for v in upper)
    rear=max(v.y for v in upper)
    cuff_x=side+.247*sz
    sy=(rear+.173*sz-y)/3.14
    assert .53<sy<1.27
    print('Pivot',pin,'helix limits',side,rear,'scales',sy,sz)
    def position(v):
        x,d,h=v
        # Outward cant follows the plane of the ear. Preserve the round pivot.
        k=max(0,min(1,(-x-.25)/2.53))
        w=k*k*(3-2*k)
        span=sz+(sy-sz)*w
        return [round(pin.x+(cuff_x-pin.x)*w+d*sz,6),
                round(pin.y-x*span,6),round(pin.z+h*sz,6)]
    parts=json.loads(DEVICE.read_text())
    locks=json.loads(BRAID.read_text())
    braid={p['name']:BVHTree.FromPolygons(p['v'],p['f'],all_triangles=True) for p in locks}
    contacts=set()
    for name,tree in braid.items():
        overlap=tree.overlap(skin)
        if overlap:
            src=next(s for s in locks if s['name']==name)
            heights=[src['v'][src['f'][a][0]][2] for a,b in overlap]
            print('Braid vs head',name,len(overlap),min(heights),max(heights))
    for p in parts:
        p['v']=[position(pt) for pt in p['v']]
        obj=BVHTree.FromPolygons(p['v'],p['f'],all_triangles=True)
        for name,tree in braid.items():
            assert not obj.overlap(tree),(p['name'],name)
        contact=obj.overlap(skin)
        if contact:
            contacts.add(p['name'])
            print('Contact',p['name'],len(contact))
    assert contacts.intersection({'SilverCuff','CuffLip_1','CuffLip_2'})
    assert contacts.intersection({'PivotBack','PivotAxle','PivotHousing'})
    assert not any(name.startswith('Mint') or name=='GunmetalRail' for name in contacts)
    print('Ear and braid BVH: clear')
    print('Bounds',[(min(col),max(col)) for col in zip(*(v for p in parts for v in p['v']))])
    OUT.write_text(json.dumps(parts,separators=(',',':')),encoding='ascii')


if __name__=='__main__':
    main()

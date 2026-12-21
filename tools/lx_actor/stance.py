"""Static Lin Xia portrait arm relaxation. Blender 5.3 background only.
All source and output coordinates are cm in the pack.py JSON frame.
No texture writes, rig changes, renders, or edits to the source asset.
"""
from pathlib import Path
import json
import sys
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

assert bpy.app.background
root=Path(__file__).resolve().parents[2]/'.local/lx-actor'
out=root/'stance'
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(root/'probe/Source_Body.fbx'),use_image_search=False,use_anim=False)
obj=next(o for o in bpy.context.scene.objects if o.type=='MESH')
mesh=obj.data
assert len(mesh.materials)==1 and mesh.uv_layers and all(len(f.vertices)==3 for f in mesh.polygons)
src=np.array([obj.matrix_world@v.co for v in mesh.vertices])*[-100,100,100]
faces=np.array([f.vertices[:] for f in mesh.polygons])[:,::-1]
assert np.isfinite(src).all()
uv=np.array([x.uv[:] for x in mesh.uv_layers[0].data])
mat=mesh.materials[0].name
arm=obj.find_armature()
shoulder=np.array(arm.matrix_world@arm.data.bones['upperarm_r'].head_local)*[-100,100,100]
assert shoulder[0]>0
names=[v.name for v in obj.vertex_groups]
wt=np.array([sum(g.weight for g in v.groups if 'arm_' in names[g.group]) for v in mesh.vertices])
rider=json.loads((root/'rider/rider.json').read_text())
tattoo=json.loads((root/'tattoo/tattoo.json').read_text())
jacket=json.loads((root/'garment/jacket.json').read_text())


def tree(v,f):
    return BVHTree.FromPolygons(v.tolist(),f.tolist(),all_triangles=True)


def merged(groups):
    vert,tri=[],[]
    offset=0
    for m in groups:
        vert.extend(m['v'])
        tri.extend(np.array(m['f'])+offset)
        offset=len(vert)
    return np.array(vert),np.array(tri)


def ease(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)


def rotate(v,weight):
    angle=np.deg2rad(21.5)*weight
    c,s=np.cos(angle),np.sin(angle)
    x,y,z=v.T
    u=np.abs(x)-shoulder[0]
    h=z-(shoulder[2]-6.3)
    return np.column_stack((np.sign(x)*(shoulder[0]+u*c+h*s),y,z+h*(c-1)-u*s))


def dress(v):
    return np.where((np.abs(v[:,0])>25)[:,None],rotate(v,1.),v)


x,y,z=src.T
# Retain a stationary shoulder cap under the rigid jacket. Full rigid rotation
# below the biceps; transition only within the upper-arm skin influences.
elbow=np.array(arm.matrix_world@arm.data.bones['lowerarm_r'].head_local)*[-100,100,100]
axis=elbow-shoulder
axis/=np.linalg.norm(axis)
radial=src.copy()
radial[:,0]=np.abs(x)
axial=(radial-shoulder)@axis
weight=ease((axial-1.)/9)*ease((np.abs(x)-12)/4.5)
weight[(np.abs(x)<25)&(wt<.001)]=0
weight[(np.abs(x)<12)|(z<83)]=0
weight[np.abs(x)>25]=1
dst=rotate(src,weight)
dst[weight==0]=src[weight==0]
skin=tree(src,faces)
posed=tree(dst,faces)
coat=tree(*merged(jacket))
v,f=merged(rider)
clothed=tree(dress(v),f)
armfaces=np.any(weight[faces]>.01,axis=1)
original_hits=coat.overlap(skin)
hits=coat.overlap(posed)
print('coat',len(original_hits),len(hits),'moving coat faces',sum(armfaces[i] for _,i in hits))
print('rider overlap',len(clothed.overlap(posed)),'jacket vs rider',len(coat.overlap(clothed)))
print('weight range',np.min(src[weight>0],axis=0),np.max(src[weight>0],axis=0))
armtree=tree(dst,faces[armfaces])
mix=np.where(armfaces)[0]
selfhits=[(i,j) for i,j in armtree.overlap(armtree) if i<j and not set(faces[mix[i]])&set(faces[mix[j]]) and np.linalg.norm(src[faces[mix[i]],None,:]-src[faces[mix[j]]][None,:,:],axis=2).min()>.002]
print("self",len(selfhits),[dst[faces[mix[i]]].mean(0).round(1) for i,j in selfhits[:4]])
def section_metrics(side,distance):
    # Cut original triangles at the specified humerus station. Measure
    # identical material points on the dressed pose in its rotated plane.
    segs=faces[(side*x[faces].mean(1)>12)&(axial[faces].min(1)<=distance)&
               (axial[faces].max(1)>distance)&(wt[faces].mean(1)>.15)]
    edges=np.stack((segs,np.roll(segs,1,axis=1)),axis=2).reshape(-1,2)
    e0,e1=edges.T
    i,j=edges[(axial[e0]<=distance)&(axial[e1]>distance)].T
    t=((distance-axial[i])/(axial[j]-axial[i]))[:,None]
    def shape(pts,tilt):
        tangent=axis*[side,1,1]
        c,s=np.cos(tilt),np.sin(tilt)*side
        tangent=np.array([tangent[0]*c+tangent[2]*s,tangent[1],tangent[2]*c-tangent[0]*s])
        u=np.cross(tangent,[0,1,0])
        u/=np.linalg.norm(u)
        cross=(pts[i]*(1-t)+pts[j]*t)@np.column_stack((u,np.cross(tangent,u)))
        cross-=cross.mean(0)
        cross=cross[np.argsort(np.arctan2(cross[:,1],cross[:,0]))]
        after=np.roll(cross,1,axis=0)
        area=abs(np.sum(cross[:,0]*after[:,1]-cross[:,1]*after[:,0]))*.5
        return np.linalg.norm(after-cross,axis=1).sum(),area
    circ,area=shape(src,0.)
    newcirc,newarea=shape(dst,np.deg2rad(21.5))
    return [side,distance,round(float(circ),3),round(float(newcirc),3),
            round(float(newcirc/circ),4),round(float(newarea/area),4)]
sections=[section_metrics(side,d) for side in (1,-1) for d in range(9,26)]
print('SECTIONS',sections[:3])
assert all(abs(c-1)<.02 and abs(a-1)<.025 for _,_,_,_,c,a in sections)
assert all(c==a==1 for _,t,_,_,c,a in sections if t>=12)
print('left/right hand',[(float(min(abs(p[0]) for p in dst[(abs(x)>39)&(z<99)])),float(max(abs(p[0]) for p in dst[(abs(x)>39)&(z<99)])))])
if '--probe' in sys.argv:
    print('rider hits',[(src[faces[i]].mean(0).round(2),dst[faces[i]].mean(0).round(2)) for _,i in clothed.overlap(posed)][:5])
    print('source intersections',len(coat.overlap(tree(v,f))))
    if hits:
        print('jacket',[(i,j,dst[faces[j]].mean(0).round(2)) for i,j in hits if armfaces[j]][:6])
    raise SystemExit(0)

# Re-embed ink by barycentric coordinates of its original skin triangle
# and signed standoff. The shoulder is a non-rigid part of the pose.
def transfer(points):
    ids=np.array([skin.find_nearest(Vector(p))[2] for p in points])
    tri=faces[ids]
    def basis(p):
        a,b,c=p[tri].transpose(1,0,2)
        n=np.cross(b-a,c-a)
        n/=np.linalg.norm(n,axis=1)[:,None]
        return a,np.stack([b-a,c-a,n],axis=-1)
    a,b=basis(src)
    c,d=basis(dst)
    bary=np.linalg.solve(b,(points-a)[:,:,None])
    return c+(d@bary)[:,:,0]


for g in tattoo:
    g['v']=transfer(np.array(g['v'])).round(6).tolist()
for g in rider:
    g['v']=dress(np.array(g['v'])).round(6).tolist()
ink=tree(*merged(tattoo))
stats=dict(angle_deg=21.5,shoulder_cm=shoulder.tolist(),skin_vertices=len(src),skin_faces=len(faces),
           self_intersection_pairs=len(selfhits),sections=sections,
           section_fields=['side','along_humerus_cm','source_circumference_cm','posed_circumference_cm',
                           'circumference_ratio','area_ratio'],
           uv_name=mesh.uv_layers[0].name,material=mat,
           fixed_vertices=int(sum(weight==0)),new_moving_coat_hits=int(sum(armfaces[i] for _,i in hits)),
           coat_before=len(original_hits),coat_after=len(hits),
           skin_vs_rider=len(posed.overlap(clothed)),jacket_vs_rider=len(coat.overlap(clothed)),
           tattoo_vs_skin=len(ink.overlap(posed)),tattoo_vs_jacket=len(ink.overlap(coat)))
pants=tree(v,f[np.max(np.abs(v[f,0]),axis=1)<25])
glove=dress(v[np.abs(v[:,0])>25])
stats['hands_to_pants_cm']=min(pants.find_nearest(Vector(p))[3] for p in glove)
stats['hand_skin_to_pants_cm']=min(pants.find_nearest(Vector(p))[3] for p in dst[(np.abs(x)>38)&(z<100)])
stats['neck_trunk_static_error']=float(np.abs(src[weight==0]-dst[weight==0]).max())
print(stats,flush=True)

# Imported Blender XY need a half-turn for the chosen FBX axes; its
# determinant is positive, so the source face order and per-loop UVs stand.
new=mesh.copy()
new.name='LX_PosedBody'
new.vertices.foreach_set('co',(dst*[1,-1,1]).astype(np.float32).ravel())
new.update()
norm=np.array([n.vector[:] for n in mesh.corner_normals])
vi=np.array([loop.vertex_index for loop in mesh.loops])
angle=np.deg2rad(25)*np.sign(x[vi])*weight[vi]
a,b,c=(norm*[-1,1,1]).T
norm=np.column_stack((a*np.cos(angle)+c*np.sin(angle),-b,c*np.cos(angle)-a*np.sin(angle)))
new.normals_split_custom_set(norm.tolist())
new.update()
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=.01
bpy.ops.object.select_all(action='DESELECT')
piece=bpy.data.objects.new('SM_LX_PosedBody',new)
scene.collection.objects.link(piece)
piece.select_set(True)
path=out/'posed.fbx'
result=bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'MESH'},axis_forward='Y',
        axis_up='Z',global_scale=1,apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',
        bake_anim=False,add_leaf_bones=False,mesh_smooth_type='EDGE',use_mesh_modifiers=False,
        use_triangles=False,use_custom_props=False)
assert result=={'FINISHED'}
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(path),use_image_search=False,use_anim=False)
only=list(bpy.context.scene.objects)
assert len(only)==1 and only[0].type=='MESH'
ob=only[0]
back=ob.data
assert len(back.materials)==1 and back.materials[0].name==mat
stats['roundtrip_cm']=float(np.max(np.abs(np.array([ob.matrix_world@v.co for v in back.vertices])*[100,-100,100]-dst)))
stats['uv_error']=float(np.max(np.abs(np.array([u.uv[:] for u in back.uv_layers[0].data])-uv)))
assert stats['roundtrip_cm']<.0001 and stats['uv_error']<.00001
for name,groups in [('rider',rider),('tattoo',tattoo)]:
    (out/(name+'.json')).write_text(json.dumps(groups,separators=(',',':'),allow_nan=False))
(out/'check.json').write_text(json.dumps(stats,indent=2))
print('STANCE',stats)

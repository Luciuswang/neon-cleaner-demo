"""Conformal left deltoid ink for Source_Body.fbx, evaluated in Blender 5.3.

Authoring coordinates follow the side view of Turnaround.png (734,216)
at five times scale. Curve widths are radii. Each stroke triangle is clipped
against the actual skin triangles in a cylindrical upper-arm chart.
"""
import bpy
import json
from pathlib import Path
from random import Random
from math import atan2,sin,cos,tau
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from collections import defaultdict

ROOT=Path(__file__).resolve().parents[2]/'.local/lx-actor'
SRC=ROOT/'probe/Source_Body.fbx'
OUT=ROOT/'tattoo/tattoo.json'
RNG=Random(209)
ink=[]
brush_order=0
layers=[]


def tone(name,c):
    layers.append(dict(name=name,color=c,metal=0,rough=.63,glow=0,v=[],f=[]))
    return len(layers)-1


wash=tone('Dragon_Wash',(.084,.052,.039))
base=tone('Dragon_Soot',(.048,.032,.028))
line=tone('Dragon_Outline',(.021,.015,.014))
pale=tone('Dragon_Faded',(.116,.072,.048))
speck=tone('Dragon_Shade',(.034,.024,.023))


def stroke(m,points,steps=5):
    # Non-uniform brush pressure and smooth pointed ends.
    global brush_order
    brush_order+=1
    pts=list(map(V,points))
    q=[]
    for j in range(len(pts)-1):
        a,b,c,d=pts[max(0,j-1)],pts[j],pts[j+1],pts[min(len(pts)-1,j+2)]
        for i in range(steps):
            t=i/steps
            q.append(b+.5*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a))))
    q.append(pts[-1])
    for j,p in enumerate(q):
        dr=q[min(j+1,len(q)-1)]-q[max(0,j-1)]
        width=max(.07,p.z)
        n=V((-dr.y,dr.x)).normalized()*width
        c=p.xy-n
        d=p.xy+n
        if j:
            ink.extend(((m,brush_order,[a,b,c]),(m,brush_order,[b,d,c])))
        a,b=c,d


def dot(m,x,y,r):
    global brush_order
    brush_order+=1
    n=8 if r>2 else 5
    p=[V((x+r*cos(tau*i/n),y+r*1.17*sin(tau*i/n))) for i in range(n)]
    for i in range(2,n):
        ink.append((m,brush_order,[p[0],p[i-1],p[i]]))


def draw():
    # Rear loop and broken barb descending below the open centre.
    loop=[(273,223,8),(321,208,15),(359,236,19),(376,284,16),
          (373,329,18),(345,373,20),(295,403,26),(243,422,28),
          (200,458,23),(160,481,17),(132,469,10),(123,453,0)]
    stroke(line,loop)
    stroke(base,[(x,y,r*.83) for x,y,r in loop])
    stroke(wash,[(350,240,0),(367,294,8),(353,338,9),(321,377,7),(294,387,0)])
    stroke(line,[(228,426,1),(282,423,31),(296,456,24),(277,496,20),
                 (239,529,12),(230,548,7),(236,574,0)])
    stroke(base,[(241,423,2),(278,422,23),(293,457,18),(272,494,15),(239,531,7),(231,556,0)])
    stroke(line,[(236,434,.3),(224,478,5),(196,527,3),(194,555,2.9),(207,596,2),(206,629,0)])
    stroke(line,[(248,444,4),(256,461,3),(254,481,2),(229,486,0)])
    # Main S, broad shoulder of the dragon, and the narrow inner hook.
    coil=[(175,287,0),(193,246,15),(220,224,29),(256,223,37),(282,255,33),
          (282,291,29),(252,335,33),(201,359,33),(165,382,26),
          (152,420,23),(162,452,19),(185,460,13),(209,433,8),(235,407,0)]
    stroke(line,coil)
    stroke(base,[(x,y,r*.88) for x,y,r in coil])
    stroke(wash,[(181,266,0),(213,222,7),(251,211,14),(275,245,15),
                 (278,296,11),(248,329,13),(199,355,16),(161,384,12),(147,424,0)])
    stroke(line,[(172,436,0),(183,403,4),(206,390,5),(236,388,3),(274,360,0)])
    # Split crown, dorsal spines, swept horn and barbed whiskers.
    stroke(line,[(275,278,3),(313,223,19),(345,171,20),(357,133,13),(340,91,5),(335,51,0)])
    stroke(base,[(279,268,1),(316,219,14),(346,171,15),(355,127,8),(343,92,0)])
    stroke(wash,[(283,247,1),(324,191,5),(346,149,4),(341,99,0)])
    stroke(line,[(208,196,6),(203,151,3),(222,102,2.8),(246,80,2),(280,71,0)])
    stroke(line,[(218,190,7),(223,152,4),(243,111,2),(252,82,1),(270,111,0)])
    stroke(line,[(220,220,8),(201,178,5),(182,163,2),(172,142,0)])
    stroke(line,[(191,246,.4),(182,217,2),(165,204,3),(147,218,.5)])
    stroke(line,[(210,255,2),(171,281,4),(150,309,2.6),(123,319,2),(97,339,0)])
    stroke(line,[(184,266,2),(150,276,3),(127,294,0)])
    stroke(line,[(177,288,1),(208,260,11),(230,255,2),(213,248,3),(199,238,0)])
    stroke(line,[(212,230,.1),(234,233,5),(257,216,0)])
    stroke(pale,[(213,226,.1),(225,218,4),(235,218,.1)])
    dot(line,225,219,2.7)
    dot(pale,224,218,.8)
    stroke(line,[(195,240,0),(193,211,7),(203,195,4),(225,187,2),(255,192,0)])
    stroke(line,[(235,210,0),(252,197,5),(264,208,3),(273,226,.2)])
    for x,y,dx,dy in [(188,213,-24,-9),(197,194,-26,-19),(209,182,-9,-24),
                      (220,178,8,-22),(233,177,17,-19),(249,181,21,-7),
                      (264,190,21,1),(282,200,18,-8),(350,194,26,14),
                      (360,176,25,9),(369,154,29,5),(368,141,27,-12),
                      (364,122,21,-13),(358,113,12,-17),(342,104,-17,-18),
                      (336,115,-30,-9),(330,139,-11,-13),(334,367,18,21),
                      (349,352,22,8),(362,336,22,6),(369,315,20,-3),
                      (287,482,14,9),(275,506,8,17),(257,518,-2,24),(245,531,1,22)]:
        stroke(line,[(x,y,5),(x+dx*.6,y+dy*.35,2.9),(x+dx,y+dy,.01)],3)
    # Broken scales following the coil. Allow skin to show between fragments.
    for j in range(25):
        t=j/24
        x=156+120*t+9*sin(5*t)
        y=383-49*t-41*t**4
        width=RNG.uniform(2,5)
        stroke(speck,[(x-4,y-6,0),(x+1,y,width*.46),(x+8,y-1,0)],3)
    for x,y,r in [(220,294,4),(225,317,2),(295,142,5),(313,151,2),
                  (259,44,3),(224,58,2),(334,290,5),(336,315,4),
                  (327,341,1.7),(392,210,2.1),(285,528,3),(166,472,2)]:
        dot(base,x,y,r)
    # Dry-brush arcs with stippling and splinters of ink.
    for x,y,dx,dy in [(313,115,61,-8),(338,404,54,-51),(190,343,58,-27),
                      (241,561,111,-68),(331,489,56,-64),(181,203,63,-45),
                      (284,181,39,-52),(397,309,-12,-80)]:
        for j in range(16):
            t=RNG.random()
            a=x+t*dx+RNG.gauss(0,5)
            b=y+t*dy+RNG.gauss(0,6)
            dot(RNG.choice((wash,base,line)),a,b,RNG.uniform(.46,2.09))
            if j%5==0:
                stroke(base,[(a,b,1.6),(a+RNG.uniform(-4,5),b-RNG.uniform(4,14),0)],3)
    stroke(base,[(360,497,0),(370,465,2),(388,436,3),(399,401,0)])


def clip(poly,a,b):
    result=[]
    diff=b-a
    prev=poly[-1]
    last=diff.cross(prev-a)
    for p in poly:
        d=diff.cross(p-a)
        if (d>=0)!=(last>=0):
            result.append(prev.lerp(p,last/(last-d)))
        if d>=0:
            result.append(p)
        prev,last=p,d
    return result


def cm(v):
    return V((-100*v.x,100*v.y,100*v.z))


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(SRC),use_image_search=False,use_anim=False)
    rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    obj=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    def bone(name):
        return cm(rig.matrix_world@rig.data.bones[name].head_local)
    origin=bone('upperarm_l')
    axis=bone('lowerarm_l')-origin
    length=axis.length
    axis.normalize()
    u=V((0,1,0)).cross(axis).normalized()
    w=axis.cross(u)
    assert origin.x<0 and u.x<0
    mesh=obj.data
    mesh.calc_loop_triangles()
    verts=[cm(obj.matrix_world@v.co) for v in mesh.vertices]
    normals=[cm(obj.matrix_world.to_3x3()@v.normal).normalized() for v in mesh.vertices]
    uv=[]
    for v in verts:
        d=v-origin
        uv.append(V((306+atan2(d.dot(w),d.dot(u))*118,
                     (d.dot(axis)/length-.055)*775)))
    faces=[list(f.vertices)[::-1] for f in mesh.loop_triangles]
    body=BVHTree.FromPolygons(verts,faces,all_triangles=True)
    draw()
    grid=defaultdict(list)
    def tiles(p):
        xs,ys=zip(*p)
        for i in range(int(min(xs)//24),int(max(xs)//24)+1):
            for j in range(int(min(ys)//24),int(max(ys)//24)+1):
                yield i,j
    for tri in faces:
        a,b,c=(uv[i] for i in tri)
        if (b-a).cross(c-a)<=.0001 or max(a.x,b.x,c.x)-min(a.x,b.x,c.x)>120:
            continue
        center=sum((verts[i] for i in tri),V())/3-origin
        if center.x+origin.x>-12 or (center-center.dot(axis)*axis).length>6.6:
            continue
        for key in tiles((a,b,c)):
            grid[key].append(tuple(tri))
    missed=0
    for m,order,poly in ink:
        lift=.011+.00068*min(13,order)+.000008*order
        hit=False
        for tri in sorted({f for key in tiles(poly) for f in grid[key]}):
            a,b,c=(uv[i] for i in tri)
            clipped=poly
            for e,f in [(a,b),(b,c),(c,a)]:
                clipped=clip(clipped,e,f)
                if len(clipped)<3:
                    break
            if len(clipped)<3:
                continue
            hit=True
            area=(b-a).cross(c-a)
            xyz=[]
            for t in clipped:
                s=(t-a).cross(c-a)/area
                r=(b-a).cross(t-a)/area
                # Lift 0.11 to 0.22 mm in drawing order. Shared source normals prevent seam gaps.
                xyz.append(sum(((verts[i]+normals[i]*lift)*weight
                                for i,weight in zip(tri,(1-s-r,s,r))),V()))
            part=layers[m]
            for k in range(2,len(xyz)):
                p,q,r=xyz[0],xyz[k-1],xyz[k]
                n=(q-p).cross(r-p)
                if n.length<.0000001:
                    continue
                if n.dot(normals[tri[0]])<0:
                    q,r=r,q
                idx=len(part['v'])
                part['v'].extend([[round(v,6) for v in pt] for pt in (p,q,r)])
                part['f'].append((idx,idx+1,idx+2))
        missed+=not hit
    print('Left deltoid',origin,axis,'stroke triangles',len(ink),'missed',missed)
    distances=[]
    for part in layers:
        tree=BVHTree.FromPolygons(part['v'],part['f'],all_triangles=True)
        assert not tree.overlap(body),part['name']
        for i,j,k in part['f']:
            a,b,c=[V(part['v'][n]) for n in (i,j,k)]
            loc,normal,face,d=body.find_nearest((a+b+c)/3)
            assert normal.dot((b-a).cross(c-a))>0
            distances.append(d)
    print('Triangles',len(distances),'skin offset mm',10*min(distances),10*max(distances))
    assert missed==0 and .005<min(distances) and max(distances)<.025
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(layers,separators=(',',':')),encoding='ascii')


if __name__=='__main__':
    main()

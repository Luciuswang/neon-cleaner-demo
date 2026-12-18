"""Standalone preparation: python terrain.py [folder with route.json].
Blender: terrain.make_terrain() or terrain.make_terrain(folder).
DataSF Shoreline and Islands https://data.sfgov.org/d/txuc-3kzm (ODC PDDL).
AWS Terrain Tiles https://registry.opendata.aws/terrain-tiles/ (Mapzen).
Elevations are approximate, blended with route elevations near the roadway.
"""
import base64
import json
import sys
import zlib
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2] / '.local/sf2046'


def prepare(root):
    cache = root/'geo'
    cache.mkdir(exist_ok=True, parents=True)
    if (cache/'vendor').exists():
        sys.path.insert(0, str(cache/'vendor'))
    import requests
    import shapely as shp
    from shapely.geometry import shape, Point
    from shapely.affinity import affine_transform
    from scipy.ndimage import map_coordinates
    from scipy.spatial import Delaunay, cKDTree
    from PIL import Image

    def source(name,url):
        file = cache/name
        if not file.exists():
            reply = requests.get(url, timeout=50)
            reply.raise_for_status()
            file.write_bytes(reply.content)
        return file

    r = json.loads((root/'route.json').read_text())
    p = np.array(r['points'])[:,:3]
    kd = cKDTree(p[:,:2])
    lon, lat = r['origin']
    ex, ny = r['scale']
    co, si = np.cos(np.radians(r['rotation'])), np.sin(np.radians(r['rotation']))
    shore = source('shore.json','https://data.sfgov.org/resource/txuc-3kzm.json?%24limit=1000')
    geos = [g for row in json.loads(shore.read_bytes()) for g in shape(row['the_geom']).geoms]
    sf = next(g for g in geos if g.contains(Point(lon,lat)))
    sf = affine_transform(sf,[co*ex,si*ny,-si*ex,co*ny,
                              -co*ex*lon-si*ny*lat,si*ex*lon-co*ny*lat])
    sf = sf.intersection(shp.box(-1600,-2250,3100,1750)).simplify(1.2)
    shp.prepare(sf)

    def grid(step,near):
        y,x = np.mgrid[-2250:1750:step,-1600:3100:step]
        xy = np.column_stack([x.ravel(),y.ravel()])
        xy = xy[shp.contains_xy(sf,*xy.T)]
        d = kd.query(xy,distance_upper_bound=32)[0]
        return xy[(d<=31) if near else (d>31)]

    border = shp.get_coordinates(sf.boundary.segmentize(5))
    xy = np.unique(np.vstack([grid(18,False),grid(3,True),border]).round(3),axis=0)
    tri = Delaunay(xy).simplices
    centers = xy[tri].mean(axis=1)
    tri = tri[shp.contains_xy(sf,*centers.T)]
    # Oriented boundary edges join to a submerged skirt, including piers.
    edges = np.vstack([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]])
    _,ix,count = np.unique(np.sort(edges,axis=1),axis=0,return_index=True,return_counts=True)
    boundary = edges[ix[count==1]]
    x,y = xy.T
    L = lon + (x*co-y*si)/ex
    B = lat + (x*si+y*co)/ny
    u = (180+L)/360*8192
    v = (1-np.arcsinh(np.tan(np.radians(B)))/np.pi)*4096
    x0,y0 = int(u.min()),int(v.min())

    def dem(i,j):
        url = f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/13/{i}/{j}.png'
        a = np.array(Image.open(source(f'terrarium-13-{i}-{j}.png',url)).convert('RGB'),float)
        return a[:,:,0]*256 + a[:,:,1] + a[:,:,2]/256 - 32768

    raster = np.block([[dem(i,j) for i in range(x0,int(u.max())+1)]
                       for j in range(y0,int(v.max())+1)])
    h = map_coordinates(raster,[(v-y0)*256-.5,(u-x0)*256-.5],order=1,mode='nearest')
    d,idx = kd.query(xy)
    w = np.clip((d-20)/32,0,1)
    z = (1-w)*(p[idx,2]-.82) + w*np.maximum(h-.55,1.48)
    # Conservative face bound: include all route samples that could be within
    # 16 m of any point on a triangle plus 1 m for intermediate route points.
    mid = xy[tri].mean(axis=1)
    radius = np.linalg.norm(xy[tri]-mid[:,None,:],axis=2).max(axis=1)
    nearest = kd.query(mid)[0]
    mask = nearest <= radius+17.02
    ids = tri[mask]
    # A closest segment cannot be farther from the face center than the
    # closest sample plus twice the face radius (triangle inequality).
    bound = np.minimum(radius+17.02, nearest+2*radius+1.02)
    nearby = kd.query_ball_point(mid[mask],bound[mask])
    # Lipschitz correction compensates vertical distance to nearest route sample.
    grade = np.max(abs(np.diff(p[:,2]))/np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1))
    assert np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1).max() < 2.02
    cap = np.array([min(p[a,2]) for a in nearby])-.47-grade*1.02
    np.minimum.at(z,ids.ravel(),np.repeat(cap,3))
    z = z.round(3)
    assert (z[ids].max(axis=1) <= cap+.001).all()
    print('road triangles',len(ids),'max grade',grade,'elevation',z.min(),z.max())
    def packed(a,dtype):
        return base64.b64encode(zlib.compress(a.astype(dtype).tobytes(),7)).decode('ascii')
    data = dict(vertices=packed(np.column_stack([xy,z]),'<f4'),tri=packed(tri,'<i4'),
                edges=packed(boundary,'<i4'))
    file = root/'terrain.json'
    file.write_text(json.dumps(data))
    print(file.stat().st_size,'bytes',len(xy),'vertices',len(tri),'faces',len(boundary),'sea wall segments')


def make_terrain(root=ROOT):
    import bpy
    data = json.loads((Path(root)/'terrain.json').read_text())
    def read(key,dtype,width):
        return np.frombuffer(zlib.decompress(base64.b64decode(data[key])),dtype=dtype).reshape(-1,width)
    xyz = read('vertices','<f4',3)
    tri = read('tri','<i4',3)
    edges = read('edges','<i4',2)
    k = len(xyz)
    bottom = xyz[edges.flatten()].copy()
    bottom[:,2] = -5.
    wall = [(int(i),k+2*t,k+2*t+1,int(j)) for t,(i,j) in enumerate(edges)]
    mesh = bpy.data.meshes.new('SF mainland | relief')
    mesh.from_pydata(np.vstack([xyz,bottom]).tolist(),[],tri.tolist()+wall)
    mesh.update()
    obj = bpy.data.objects.new('Mainland and seawall',mesh)
    bpy.context.scene.collection.objects.link(obj)
    for name,c in [('Weathered paving',(.115,.117,.105)),('Quay',(.066,.071,.063))]:
        mat = bpy.data.materials.new(name)
        mat.diffuse_color = (*c,1)
        mat.use_nodes = True
        tree = mat.node_tree
        bs = tree.nodes.get('Principled BSDF')
        bs.inputs['Roughness'].default_value = .77
        tex = tree.nodes.new('ShaderNodeTexCoord')
        noise = tree.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = .15
        noise.inputs['Detail'].default_value = 6
        ramp = tree.nodes.new('ShaderNodeValToRGB')
        for el,s in zip(ramp.color_ramp.elements,(.42,1.35)):
            el.color = tuple(v*s for v in c)+(1,)
        tree.links.new(tex.outputs['Object'],noise.inputs['Vector'])
        tree.links.new(noise.outputs['Fac'],ramp.inputs[0])
        tree.links.new(ramp.outputs[0],bs.inputs['Base Color'])
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index',np.repeat([0,1],[len(tri),len(wall)]).astype(np.int32))
    return obj


if __name__ == '__main__':
    prepare(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT)

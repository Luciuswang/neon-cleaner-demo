"""blender -b city.blend --python-exit-code 1 -P tools/sf2046/check.py -- OUTPUT
Read-only geometric ride audit at the loaded frame. No frame changes or scene writes.
"""
import sys
from pathlib import Path
from collections import Counter
import numpy as np
import bpy


def check(folder):
    scene = bpy.context.scene
    graph = bpy.context.evaluated_depsgraph_get()
    cams = [o for o in scene.objects if o.type=='CAMERA' and o.get('frames') and o.animation_data]
    if len(cams)!=1:
        raise RuntimeError('Expected one animated camera with frames property: '+str(cams))
    cam = cams[0]
    if cam.parent or cam.constraints or any(cam.delta_location):
        raise RuntimeError('Camera requires unconstrained world-space channels')
    anim = cam.animation_data
    fcs = anim.action.layers[0].strips[0].channelbag(anim.action_slot).fcurves
    loc = {fc.array_index:fc for fc in fcs if fc.data_path=='location'}
    frames = np.arange(1,int(cam['frames'])+1)
    route = np.array([[loc[i].evaluate(int(t)) for i in range(3)] for t in frames])
    dist = np.r_[0,np.cumsum(np.linalg.norm(np.diff(route,axis=0),axis=1))]
    if not np.isfinite(dist).all() or np.any(np.diff(dist)<=0):
        raise RuntimeError('Invalid or stationary camera segment')
    q = np.linspace(0,dist[-1],int(np.ceil(dist[-1]*2))+1)
    pos = np.column_stack([np.interp(q,dist,a) for a in route.T])
    frame = np.interp(q,dist,frames)
    heading = np.gradient(pos[:,:2],axis=0)
    norm = heading[:,::-1]*[1,-1]/np.linalg.norm(heading,axis=1)[:,None]
    offsets = (-.75,0.,.75)
    lanes = pos[:,None,:]+np.column_stack((norm,np.zeros(len(q))))[:,None,:]*np.array(offsets)[None,:,None]
    kinds = Counter()
    events = {}
    surfaces = Counter()
    err = []
    misses = 0
    rays = 0
    def cast(origin,vector,length):
        nonlocal rays
        rays += 1
        ok,p,_,ix,obj,_ = scene.ray_cast(graph,origin,vector,distance=float(length))
        if not ok:
            return None,None,None
        mat = '?'
        if obj.type=='MESH' and 0<=ix<len(obj.data.polygons):
            index = obj.data.polygons[ix].material_index
            if index<len(obj.material_slots):
                mat = obj.material_slots[index].name
        return p,obj.name,mat
    def flag(cause,i,lane,label,delta=0):
        kinds[cause] += 1
        key = (cause,lane,label)
        spans = events.setdefault(key,[])
        if not spans or i-spans[-1][1]>2:
            spans.append([i,i,delta])
        else:
            spans[-1][1] = i
            if abs(delta)>abs(spans[-1][2]):
                spans[-1][2] = delta

    floor = ('Patched macadam','Traffic yellow','Lane','Inductive lane','Evacuation lamps')
    for j,lane in enumerate(offsets):
        prev = None
        for i,o in enumerate(lanes[:,j]):
            hit,name,mat = cast(o,(0,0,-1),4)
            if hit is None:
                misses += 1
                flag('NO_GROUND',i,lane,'-')
                prev = None
            else:
                label = name+' / '+mat
                surfaces[label] += 1
                dz = hit.z-(o[2]-1.55)
                err.append(dz)
                street = name.startswith(('Transit','Crossings and zebra'))
                if street and mat.startswith(('Wire','Steel')):
                    flag('RAIL',i,lane,label,dz)
                elif not street or not mat.startswith(floor):
                    flag('NON_ROAD',i,lane,label,dz)
                if abs(dz)>.075:
                    flag('HEIGHT',i,lane,label,dz)
                if prev is not None and abs(dz-prev)>.06:
                    flag('STEP',i,lane,label,dz-prev)
                prev = dz
            # Longitudinal wheel, handlebar and eye sweeps catch narrow posts
            # and vertical faces even where the downward ray misses a roof.
            if i:
                vector = o-lanes[i-1,j]
                span = np.linalg.norm(vector)
                for h in (.22,.95,1.55):
                    start = lanes[i-1,j]+(0,0,h-1.55)
                    contact,n,m = cast(start,vector/span,span+.002)
                    if contact is not None:
                        flag('STRIKE_%.2f'%h,i,lane,n+' / '+m)
            if i%2000==0:
                print('ride audit lane',lane,i,'/',len(q),flush=True)
    verdict = 'BLOCKED' if kinds else 'PASS'
    lines = [verdict, 'Scene '+bpy.data.filepath,
             f'Camera {cam.name} | frames {len(frames)} | static geometry frame {scene.frame_current}',
             f'Actual travel {dist[-1]:.2f} m | {len(q)} stations at {q[1]:.4f} m | offsets -0.75, 0, +0.75 m',
             f'{rays} rays | {len(err)} downward hits | {misses} misses',
             'Ground minus predicted wheel level (m): '+str(np.round(np.percentile(err,[0,50,100]),4) if err else 'n/a'),
             'Flags by sample: '+str(dict(kinds)),
             'Thresholds: ground residual +/-0.075 m, residual step 0.06 m. Forward probes at 0.22/0.95/1.55 m.',
             'Static viewport geometry, first visible hit per ray. Occluded instances, enclosed solids and gaps between probes are not excluded.',
             'Distance measured along the actual rider path from frame 1, not centerline station.',
             '', 'Intervals | distance m | frame | offset m | peak signed deviation m | first XYZ | object/material']
    rows = []
    for (cause,lane,label),spans in events.items():
        for a,b,peak in spans:
            xyz = lanes[a,offsets.index(lane)]
            rows.append((a,f'{cause} | {q[a]:.2f}-{q[b]:.2f} | {frame[a]:.1f}-{frame[b]:.1f} | {lane:+.2f} | {peak:+.3f} | {xyz.round(3)} | {label}'))
    lines.extend(row for _,row in sorted(rows))
    lines += ['', 'Downward first-hit counts']+[f'{n} {label}' for label,n in surfaces.most_common()]
    folder.mkdir(exist_ok=True,parents=True)
    report = folder/'ride-clearance.txt'
    report.write_text('\n'.join(lines)+'\n',encoding='utf8')
    print('\n'.join(lines[:7]),report,flush=True)


if __name__=='__main__':
    check(Path(sys.argv[sys.argv.index('--')+1]))

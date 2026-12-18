"""Continuous rider camera and road alignment. NumPy only outside Blender."""
from pathlib import Path
import json
import numpy as np


def _blur(values, sigma):
    n = int(np.ceil(4*sigma))
    w = np.exp(-.5*(np.arange(-n,n+1)/sigma)**2)
    w /= w.sum()
    def smooth(x):
        return np.convolve(np.pad(x,n,'reflect',reflect_type='odd'),w,'valid')
    if values.ndim == 1:
        return smooth(values)
    return np.column_stack([smooth(v) for v in values.T])


def smooth_xy(points):
    """Resample before smoothing: intersection chainages include near duplicates."""
    p = np.array(points,dtype=float)
    s = p[:,3] if p.shape[1]>3 else np.r_[0,np.cumsum(np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1))]
    u = np.linspace(s[0],s[-1],int(s[-1]-s[0])+1)
    xy = np.column_stack([np.interp(u,s,v) for v in p[:,:2].T])
    for _ in range(26):
        d = np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
        f = np.gradient(xy,axis=0)
        k = np.abs(np.gradient(np.unwrap(np.arctan2(*f.T))))/np.linalg.norm(f,axis=1)
        if k.max() < .079:
            break
        mask = np.clip((k-.048)/.025,0,1)
        mask = np.maximum.reduce([np.roll(mask,i) for i in range(-15,16)])
        u2 = np.linspace(0,d[-1],len(u))
        arc = np.column_stack([np.interp(u2,d,v) for v in xy.T])
        xy2 = np.column_stack([np.interp(d,u2,v) for v in _blur(arc,3.8).T])
        xy += (xy2-xy)*_blur(mask,6)[:,None]
    return np.column_stack([np.interp(s,u,v) for v in _blur(xy,1.3).T])



def _motion(folder):
    route = json.loads((Path(folder)/'route.json').read_text())
    pts = np.asarray(route['points'],float)
    xy = smooth_xy(pts)
    s = pts[:,3]
    along = np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
    u = np.linspace(0,along[-1],int(4*along[-1])+1)
    def sample(t, ref, a):
        return np.column_stack([np.interp(t,ref,v) for v in a.T])
    ctr = _blur(sample(u,along,xy),4)
    f = np.gradient(ctr,axis=0)
    right = f[:,::-1]*[1,-1]/np.linalg.norm(f,axis=1)[:,None]
    lane = _blur(ctr + right*3.42,3)
    height = _blur(np.interp(u,along,pts[:,2]),4)+1.55
    xyz = np.column_stack([lane,height])
    length = np.r_[0,np.cumsum(np.linalg.norm(np.diff(xyz,axis=0),axis=1))]
    chain = np.interp(u,along,s)
    total = np.interp([42.,3931.78],chain,length)
    dist = np.linspace(*total,int(np.diff(total)[0]*4)+1)
    ds = dist[1]-dist[0]
    path = sample(dist,length,xyz)
    station = np.interp(dist,length,chain)
    turns = np.array([leg['start'] for leg in route['legs'][1:]])
    gap = abs(station[:,None]-turns).min(axis=1)
    direction = np.gradient(path,ds,axis=0)
    yaw = np.unwrap(np.arctan2(*direction[:,:2].T))
    bend = _blur(np.gradient(yaw,ds),12)
    base = np.choose(np.searchsorted(turns,station),[10.,13.33,8.89,20.])
    # Limit lateral speed on secondary chicanes and bound braking by distance.
    limit = np.sqrt(7.5/np.maximum(abs(bend),.0001))
    limit[gap<14] = 5.25
    frames = 7494
    target = (frames-1)/30
    low,high = .75,2.5
    for _ in range(28):
        scale = (low+high)/2
        v2 = np.minimum(limit,base*scale)**2
        v2 = np.minimum.accumulate(v2-2*3.8*dist)+2*3.8*dist
        v2 = np.minimum.accumulate((v2+2*4.9*dist)[::-1])[::-1]-2*4.9*dist
        speed = _blur(np.sqrt(v2),12)
        t = np.r_[0,np.cumsum(2*ds/(speed[1:]+speed[:-1]))]
        if t[-1]>target:
            low=scale
        else:
            high=scale
    assert abs(t[-1]-target)<.02,(t[-1],target)
    clock = np.linspace(0,t[-1],frames)
    loc = sample(clock,t,path)
    # Camera looks along local -Z; local Y is up. Smooth heading in time,
    # looking a fraction of a second into the turn. Roll toward the apex.
    heading = _blur(np.interp(clock+.19,t,yaw),9)
    pitch = _blur(np.interp(clock+.16,t,np.arcsin(direction[:,2])),10)
    bank = .122*np.tanh(_blur(np.interp(clock,t,bend*speed**2),10)/5)
    rot = np.column_stack([np.pi/2+pitch-np.radians(5),bank,-heading])
    return loc,rot,np.interp(clock,t,station)


def make_ride(folder):
    import bpy
    location,angles,_ = _motion(folder)
    data = bpy.data.cameras.new('Hyde to Ferry | 30 fps')
    data.lens = 20
    data.sensor_width = 36
    data.clip_start = .05
    data.clip_end = 12000
    camera = bpy.data.objects.new('Rider | 1.55 m',data)
    bpy.context.scene.collection.objects.link(camera)
    camera.rotation_mode = 'YXZ'
    camera['frames'] = len(location)
    camera['fps'] = 30
    camera.location = location[0]
    camera.rotation_euler = angles[0]
    for prop in ['location','rotation_euler']:
        camera.keyframe_insert(data_path=prop,frame=1)
    anim = camera.animation_data
    strip = anim.action.layers[0].strips[0]
    curves = strip.channelbag(anim.action_slot).fcurves
    for fc in curves:
        values = location if fc.data_path=='location' else angles
        keys = fc.keyframe_points
        keys.add(len(values)-1)
        co = np.column_stack((np.arange(1,len(values)+1),values[:,fc.array_index]))
        keys.foreach_set('co',co.astype('f').ravel())
        for key in keys:
            key.interpolation = 'LINEAR'
        fc.update()
    return camera

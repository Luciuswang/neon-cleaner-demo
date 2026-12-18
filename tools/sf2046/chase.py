"""An animated beacon carrier on the waterfront. Visual target only."""
from numpy import sin
import bpy
import numpy as np
import ride


def target(folder, model, kit, place, loc, heading, light, mesh, red, steel):
    bike, _, chain = ride._motion(folder)
    scout=place(kit,model,(0,0,0),0,1.28)
    scout.name='Pursuit   /   signal carrier'
    mesh.box(steel,(0,-.45,.36),(.68,.24,.31))
    for j in (-1,0,1):
        mesh.box(red,(.208*j,-.58,.365),(.165,.048,.118))
    beacon=mesh.finish(kit,'Signal carrier   /   beacon')
    beacon.parent=scout
    pulse=light('Beacon spill',(0,-.66,.28),(1,.012,.055),38,.14)
    pulse.parent=scout
    start=3835
    times=np.array([3835,3895,3915,3949,3977,4005,4040,6950,7040,7081,7119,7156,7199,7230,7290])
    along=[41,26,20,9.4,12,21,26,26,29,23,9.7,12,24,27,46]
    across=[-2,-1,-.6,5.35,3.8,.1,1,1,.4,-2,5.3,1.1,-4,-6.5,-19]
    high=[16,4.2,3.65,3.49,3.23,3.47,3.65,3.5,3.1,3.6,3.44,3.28,4.13,5,18]
    frames=np.arange(start,7291)
    def curve(knots):
        return ride._blur(np.interp(frames,times,knots),7)
    fwd,lat,alt=map(curve,(along,across,high))
    m=(frames>=4040)&(frames<=6950)
    t=(frames[m]-4040)/30
    gain=np.minimum(1,np.minimum(t,97-t)/3)
    # Keep enough vertical separation below inspection beams. Approach in waves.
    fwd[m]+=gain*(7*sin(t*.51)+5*sin(t*.19))
    lat[m]+=gain*(3.37*sin(t*.93)+1.21*sin(t*1.4))
    alt[m]+=gain*.42*sin(t*2.34)
    # Use the street tangent and a restrained bank when changing lanes.
    marks=np.arange(1465.,3929.)
    plan=np.array([tuple(loc(q)) for q in marks])
    length=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(plan,axis=0),axis=1))]
    station=np.interp(np.interp(chain[frames-1],marks,length)+fwd,length,marks)
    positions=np.array([tuple(loc(q,x,z)) for q,x,z in zip(station,lat,alt)])
    rotation=np.column_stack([.085+.028*np.sin(frames*.064),
        -.28*np.tanh(np.gradient(lat)*7),
        np.unwrap([heading(q) for q in station])-.36*np.tanh(np.gradient(lat)*8)])
    for name,values in [('location',positions),('rotation_euler',rotation)]:
        setattr(scout,name,values[0])
        scout.keyframe_insert(data_path=name,frame=int(frames[0]))
    anim=scout.animation_data
    for fc in anim.action.layers[0].strips[0].channelbag(anim.action_slot).fcurves:
        data=positions if fc.data_path=='location' else rotation
        k=fc.keyframe_points
        k.add(len(frames)-1)
        k.foreach_set('co', np.column_stack((frames,data[:,fc.array_index])).astype('f').ravel())
        for pt in k:pt.interpolation='LINEAR'
        fc.update()
    dist=np.linalg.norm(positions-bike[frames-1,:],axis=1)
    print('Target | nearest camera distance',(round(float(dist.min()),2), int(frames[np.argmin(dist)])),'m, station range',station.min(),station.max())
    assert dist.min()>7.5
    for o in [scout,beacon,pulse]:
        for f,v in [(1,True),(start-1,True),(start,False)]:
            o.hide_render=v
            o.keyframe_insert(data_path='hide_render',frame=f)
    return scout

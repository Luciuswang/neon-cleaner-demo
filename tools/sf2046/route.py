"""Local metre approximation in the 4 km corridor. +Y aligned to Hyde."""
from pathlib import Path
from math import *
import json,sys
import numpy as np
from scipy.interpolate import PchipInterpolator
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[2]/'.local/sf2046'
segs=json.loads((root/'segments.json').read_text())[:24]
raw=json.loads((root/'elevations.json').read_text())
lon,lat=segs[0]['ll'][0]
def eastnorth(p):return np.array([(p[0]-lon)*88073.7,(p[1]-lat)*110992.6])
e,n=eastnorth(segs[7]['ll'][0])
a=atan2(-e,n)
def loc(p):
    E,N=eastnorth(p);return [E*cos(a)+N*sin(a),-E*sin(a)+N*cos(a)]
def alt(ll):return float(raw[','.join(map(str,ll))]['value'])
P=[]; switches=[]; nodes=[]
for i,seg in enumerate(segs):
    pts=seg['ll']
    if i in (0,7,13,15):switches.append(len(P))
    nodes.append(dict(name=seg['start'],xy=loc(pts[0]),z=alt(pts[0])))
    if i<7:pts=[pts[0],[(a+b)/2 for a,b in zip(*pts)],pts[-1]]
    z0,z1=alt(pts[0]),alt(pts[-1])
    for k,p in enumerate(pts[:-1]):
        z=alt(p) if i<7 else z0+(z1-z0)*k/(len(pts)-1)
        P.append([*loc(p),z])
P.append([*loc(pts[-1]),alt(pts[-1])])
P=np.array(P); d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P[:,:2],axis=0),axis=1))]
height=PchipInterpolator(d,P[:,2])
samples=[P[0,:2]]; positions=[0.];switch_s=[0]
for i in range(1,len(P)-1):
    l=min(14 if i in switches else 6, (d[i]-d[i-1])*.45,(d[i+1]-d[i])*.45)
    m=P[i,:2]; u=m+(P[i-1,:2]-m)*l/(d[i]-d[i-1]);v=m+(P[i+1,:2]-m)*l/(d[i+1]-d[i])
    if i in switches:switch_s.append(len(samples)+4)
    for t in np.linspace(0.,1.,9):
        samples.append((1-t)**2*u+2*t*(1-t)*m+t*t*v);positions.append(d[i]-l+2*l*t)
samples.append(P[-1,:2]);positions.append(d[-1])
samples=np.column_stack((samples,height(positions)))
S=np.r_[0,np.cumsum(np.linalg.norm(np.diff(samples,axis=0),axis=1))]
s=np.unique(np.r_[np.arange(0,S[-1],2),S[-1],S[switch_s]])
Q=np.stack([np.interp(s,S,v) for v in samples.T],axis=1)
legs=[]
for i,(name,speed) in enumerate(zip(['Hyde St','North Point St','Powell St','The Embarcadero'],[36,48,32,72])):
    start=round(float(S[switch_s[i]]),3)
    end=round(float(S[(switch_s+[-1])[i+1]]),3)
    legs.append(dict(name=name,start=start,end=end,speed=speed))
    print(name,start,end,round((end-start)*3.6/speed,1))
for item in nodes:
    item['s']=round(float(s[np.argmin(np.linalg.norm(Q[:,:2]-np.array(item['xy']),axis=1))]),2)
result=dict(origin=[lon,lat],rotation=degrees(a),scale=[88073.7,110992.6],points=np.column_stack((Q,s)).round(4).tolist(),legs=legs,intersections=nodes,alcatraz=loc([-122.4230,37.8267]),ferry=loc([-122.3933,37.7955]))
print('Alcatraz, ferry',result['alcatraz'],result['ferry'])
print('nodes',[(o['name'],o['s']) for o in nodes])
print('time',sum((x['end']-x['start'])*3.6/x['speed'] for x in legs))
(root/'route.json').write_text(json.dumps(result))

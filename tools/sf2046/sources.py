"""Fetch SF centerlines and federal point elevations. All geo coordinates use lon, lat."""
import json, math, requests, sys, concurrent.futures, time
from pathlib import Path
out=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[2]/'.local/sf2046'
out.mkdir(exist_ok=True, parents=True)
source=out/'streets.json'
if not source.is_file():
    r=requests.get('https://data.sfgov.org/resource/3psu-pn9h.json',params={'$where':"active=true and street in ('HYDE','NORTH POINT','THE EMBARCADERO','BAY','EMBARCADERO','BEACH','POWELL','STOCKTON','COLUMBUS','JEFFERSON')",'$limit':700},timeout=45)
    r.raise_for_status()
    source.write_bytes(r.content)
roads=json.loads(source.read_text())
segs=[]
for street,start,end in [('HYDE','GREENWICH ST','NORTH POINT ST'),('NORTH POINT','HYDE ST','POWELL ST'),('POWELL','NORTH POINT ST','THE EMBARCADERO'),('THE EMBARCADERO','POWELL ST','MISSION ST')]:
    chain=[o for o in roads if o['street']==street and o.get('oneway')!='F' and (street!='THE EMBARCADERO' or o['oneway']=='T')]
    f=start
    while True:
        reverse=street in ('NORTH POINT','THE EMBARCADERO')
        choices=[o for o in chain if o['t_st' if reverse else 'f_st']==f]
        if segs: choices.sort(key=lambda o:math.dist(o['line']['coordinates'][-1 if reverse else 0],segs[-1]['ll'][-1]))
        assert choices,(street,f)
        o=choices[0]
        chain.remove(o)
        t=o['f_st' if reverse else 't_st']
        co=o['line']['coordinates'][::-1 if reverse else 1]
        if segs:assert math.dist(co[0],segs[-1]['ll'][-1])<1e-6,(street,f,co[0])
        segs.append(dict(name=street,start=f,end=t,ll=co,cnn=o['cnn']))
        if t==end:break
        f=t
    assert t==end
pts=[s['ll'][0] for s in segs]+[segs[-1]['ll'][-1]]
pts+=[[(p+q)/2 for p,q in zip(s['ll'][0],s['ll'][-1])] for s in segs if s['name']=='HYDE']
lookup=out/'elevations.json'
cache=json.loads(lookup.read_text()) if lookup.exists() else {}
def epqs(p):
    key=','.join(map(str,p))
    if key in cache:return
    for n in range(3):
        try:
            reply=requests.get('https://epqs.nationalmap.gov/v1/json',params=dict(x=p[0],y=p[1],wkid=4326,units='Meters',includeDate='True'),timeout=12)
            d=reply.json()
            if -10<float(d['value'])<150:
                cache[key]=d
                return
        except (ValueError,KeyError,requests.RequestException):pass
        time.sleep(1)
with concurrent.futures.ThreadPoolExecutor(5) as ex:list(ex.map(epqs,pts))
lookup.write_text(json.dumps(cache,indent=2))
(out/'segments.json').write_text(json.dumps(segs,indent=2))
for i,p in enumerate(pts):print(i,segs[i]['start'] if i<len(segs) else 'extra',cache.get(','.join(map(str,p)),{}).get('value','?'))

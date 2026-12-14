"""Verify the isolated sessions and emit only render evidence, never machine or account identifiers."""
import csv, hashlib, json, os, re, struct, sys, zlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
SOURCE = ROOT / 'experiments/river-ue-art/Content/RiverAstra'
LEVEL = '/Game/RiverAstra/L_RiverVillage_Astra'
def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))
def sha(data):
    return hashlib.sha256(data).hexdigest()
def hashes(folder):
    return {p.relative_to(folder).as_posix():sha(p.read_bytes()) for p in folder.rglob('*') if p.is_file()}
def png(path, size):
    # Preserve every encoded chunk exactly. Exclude unused allocation after IEND.
    blob=path.read_bytes()
    assert blob[:8]==b'\x89PNG\r\n\x1a\n' and list(struct.unpack_from('>II',blob,16))==size
    i=8
    while i<len(blob):
        n=struct.unpack_from('>I',blob,i)[0]
        tag=blob[i+4:i+8]
        block=blob[i+4:i+8+n]
        assert zlib.crc32(block)==struct.unpack_from('>I',blob,i+8+n)[0],(tag,path)
        i+=12+n
        if tag==b'IEND':
            # One legacy export had trailing scratch bytes after the PNG.
            # Keep only the standards-compliant stream ending in this CRC.
            assert n==0 and blob[i-8:i]==b'IEND\xaeB\x60\x82'
            return blob[:i]
    raise ValueError(path)
def time_stats(log):
    match=re.search(r'Capture Ended.*?/(Profile\(\d+_\d+\)\.csv)',log)
    assert match
    file=Path(os.environ['LOCALAPPDATA'])/'UnrealEngine/5.8/Saved/Profiling/CSV'/match[1]
    csv.field_size_limit(8*1024*1024)
    with file.open('r',encoding='utf-8-sig',newline='') as f:
        reader=csv.reader(f)
        keys=next(reader)
        indices={k:keys.index(k) for k in ['FrameTime','GPUTime','GameThreadTime','RenderThreadTime']}
        rows=[r for r in reader if len(r)==len(keys) and re.fullmatch(r'[.0-9]+',r[indices['FrameTime']])]
    assert len(rows)==220,len(rows)
    metrics={}
    for k,idx in indices.items():
        x=[float(r[idx]) for r in rows[60:]]
        y=sorted(x)
        metrics[k]=dict(p50=y[79],p95=y[151],mean=round(sum(x)/len(x),3),maximum=max(x))
    return dict(adapter='RTX 5070' if 'Name: NVIDIA GeForce RTX 5070' in log else 'unknown',
                screen=[1600,900],mode='UnrealEditor -game -RenderOffscreen, stationary, 100% requested',
                rawFrames=220,omitStartup=60,analyzed=160,milliseconds=metrics,sourceSHA256=sha(file.read_bytes()))
def main():
    assert len(sys.argv)==8,'audit.py base author verify motion play probe output'
    base,author,cold,motion,play,probe,out=map(Path,sys.argv[1:])
    def save(key,data):
        (out/key).write_text(json.dumps(data,indent=1,ensure_ascii=False)+'\n',encoding='utf8')
    receipt=load(author/'installed.json')
    pkgs=receipt['packages']
    assert pkgs==hashes(SOURCE)
    assert pkgs==hashes(cold/'session/Content/RiverAstra')==hashes(motion/'session/Content/RiverAstra')==hashes(play/'session/Content/RiverAstra')
    rec=load(cold/'record.json')
    for p in (author,motion,probe):
        before=load(p/'record.json')
        for k in ['layout','level','wallHits','fords','meshes','newMaterials']:
            assert before[k]==rec[k],k
    assert rec['layout']['protectedActorCount']==615 and rec['level']==LEVEL
    assert len(rec['fords'])==14 and all(row[2] is not None for row in rec['fords'])
    assert len(rec['deckHits'])==40 and all(row[2] is not None for row in rec['deckHits'])
    assert len(rec['wallHits'])==12 and all(row[2] for row in rec['wallHits'])
    assert not rec['decorativeBlockers'] and len(rec['schistWalls'])==10
    steps={}
    for route,rows in rec['traverses'].items():
        assert len(rows)==97 and all(row[1] is not None for row in rows)
        steps[route]=round(max(abs(a[1]-b[1]) for a,b in zip(rows,rows[1:])),2)
    assert len(steps)==3
    assert hashes(probe/'session/Content/RiverAstra')==pkgs
    sweep=load(probe/'record.json')['capsule']
    assert set(sweep)==set(steps)
    caps={}
    for route,rows in sweep.items():
        assert len(rows)==97 and all(hit and not hit[2] and not side for x,hit,side in rows)
        delta=max(abs(a[1][0]-b[1][0]) for a,b in zip(rows,rows[1:]))
        assert delta<10.,(route,delta)
        caps[route]=dict(maxRiseOrDropCm=round(delta,2),standing=97,unblockedHorizontalSweeps=96)
    assert sweep['-400'][48][1][1].startswith('Deck_')
    save('capsule.json',sweep)
    logs=[]
    for run in (cold,motion,play,probe):
        log=(run/'runtime.log').read_text(encoding='utf8',errors='replace')
        assert not re.search(r'Fatal error:|Assertion failed:|Failed to compile Material|LogPython: Error:|missing usage flag Nanite|TravelFailure',log)
        logs.append(log)
    assert 'up for play' in logs[2] and 'FEngineLoop::Tick.Benchmarking' in logs[2]
    assert load(play/'complete.json')['exitCode']==0
    timings=load(motion/'complete.json')
    seq=timings['time']
    assert len(seq)==216 and all(abs(b[1]-a[1]-1/24)<1e-4 for a,b in zip(seq,seq[1:]))
    assert seq[0][3:]!=seq[-1][3:] and seq[-1][3:]==seq[-40][3:]
    video=load(out/'river-4k.json')
    assert video['frames']==video['unique']==len(seq) and video['sha256']==sha((out/'river-4k.mp4').read_bytes())
    assert video['meanDeltaOnFinalHold']>0 and video['worstFrameMeanRGBError']<12
    save('motion-timing.json',timings)
    save('installed.json',receipt)
    save('author.json',load(author/'record.json'))
    save('cold.json',rec)
    save('cameras.json',load(cold/'cameras.json'))
    baseline=load(base/'cameras.json')
    cams=load(author/'cameras.json')
    assert all(cams[k]==baseline[k] for k in ['village','eye','reverse','veranda','ford'])
    check=load(cold/'complete.json')
    assert len(check['frames'])==8 and check['kind']=='offscreen-cinematic-v1'
    for p in (base,author,cold):
        for name,size in load(p/'complete.json')['frames'].items():
            blob=png(p/name,size)
            if p==cold:
                assert size in ([4096,2730],[3840,2160])
                check['frames'][name]=dict(size=size,pngSHA256=sha(blob),rawSHA256=sha((p/name).read_bytes()))
                if name!='bend.png':continue
            if p==author and name=='bend.png':name='preview.png'
            if p==base:name='original-'+name
            (out/name).write_bytes(blob)
    save('stills.json',check)
    report=dict(gate='offscreen-cinematic-v1',scope='UE environment only',nativeMap='PASS',
                art='CONDITIONAL PASS',fullGame='not tested',input='not tested',performance='sample only',
                verifiedPackages=len(pkgs),protected=rec['layout'],traverseSamples=291,singleRayDeltaCm=steps,
                capsuleSweeps=caps,capsuleRadiusCm=32,capsuleHalfHeightCm=88,stepSpacingCm=25,clearanceCm=6,
                standalone=load(play/'complete.json'),timing=time_stats(logs[2]),
                motionFrameCount=len(seq),timingColumns=['frame','UE seconds','elapsed wall seconds','X cm','Y cm','Z cm'],
                visualReview='Selected frames only. Numeric checks cover all encoded frames.')
    save('results.json',report)
    print(json.dumps(report))
if __name__=='__main__':main()

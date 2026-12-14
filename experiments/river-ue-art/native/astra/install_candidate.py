"""Install only used assets, never overwrite an older project. Run outside UE."""
from pathlib import Path
import sys, json, hashlib, shutil, re

ROOT=Path(__file__).resolve().parents[4]
ART=ROOT/'experiments/river-ue-art'
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    run=sys.argv[1]
    assert re.fullmatch('[a-z0-9]+',run)
    qa=ROOT/'.local'/('astra-'+run)
    assert json.loads((qa/'complete.json').read_text())['mode']=='Build'
    doc=json.loads((qa/'record.json').read_text())
    assert doc['level']=='/Game/RiverAstra/L_RiverVillage_Astra'
    assert len(doc['wallHits'])==12 and len(doc['fords'])==14
    assert not (qa/'boot_error.log').exists()
    logs=(qa/'runtime.log').read_text(encoding='utf8',errors='replace')
    for token in ['Failed to compile Material','Fatal error:', 'LogPython: Error:', 'Assertion failed:']:
        assert token not in logs,token
    source=qa/'session/Content'
    src=source/'RiverAstra'
    dst=ART/'Content/RiverAstra'
    originals=[a for a in (ART/'Content').rglob('*') if a.suffix in ('.umap','.uasset') and dst not in a.parents]
    assert all(digest(a)==digest(source/a.relative_to(ART/'Content')) for a in originals)
    def package(s):
        assert s.startswith('/Game/RiverAstra/')
        return s.split('.',1)[0].split('/Game/RiverAstra/')[1]+'.uasset'
    keep={package(s) for s in (doc['meshes']+doc['newMaterials'])}
    keep.add('L_RiverVillage_Astra.umap')
    keep.update(p.relative_to(src).as_posix() for p in src.rglob('T_*.uasset'))
    assert len(keep)>39 and all((src/k).is_file() for k in keep)
    assert not dst.exists(), 'Destination already installed'
    hashes={}
    for k in sorted(keep):
        out=dst/k
        out.parent.mkdir(parents=True,exist_ok=True)
        with (src/k).open('rb') as f,out.open('xb') as g:shutil.copyfileobj(f,g)
        hashes[k]=digest(out)
        assert hashes[k]==digest(src/k)
    (qa/'installed.json').write_text(json.dumps(dict(originalsChecked=len(originals),packages=hashes),indent=1))
    print('Installed',len(keep),'packages, original packages matched',len(originals))
if __name__=='__main__':main()

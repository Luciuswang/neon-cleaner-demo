"""Download CC0 sky, stone and tarmac sources from Poly Haven by their public manifests."""
import hashlib
import sys
import requests
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[2]/'.local/sf2046'
(root/'tex').mkdir(exist_ok=True,parents=True)
def fetch(job):
    src,channel,res,ext,name=job
    p=root/'tex'/name
    manifest=requests.get('https://api.polyhaven.com/files/'+src,timeout=45).json()[channel][res][ext]
    if p.exists() and hashlib.md5(p.read_bytes()).hexdigest()==manifest['md5']:return
    resp=requests.get(manifest['url'],timeout=120)
    resp.raise_for_status()
    assert hashlib.md5(resp.content).hexdigest()==manifest['md5']
    p.write_bytes(resp.content)
    print(name,len(resp.content))
with ThreadPoolExecutor(5) as pool:
    list(pool.map(fetch,[('belfast_sunset_puresky','hdri','4k','hdr','sky.hdr')]+
        [(texture,channel,'2k','jpg',name+suffix+'.jpg')
         for texture,name in [('worn_asphalt','road'),('concrete_pavement_02','walk')]
         for channel,suffix in [('Diffuse',''),('nor_gl','_nor')]]))

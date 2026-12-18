"""Encode the four camera excerpts, verify local files and bundle the offline kit."""
import sys, re, subprocess, zipfile, json, hashlib
from pathlib import Path
from xml.etree import ElementTree
import cv2
from imageio_ffmpeg import get_ffmpeg_exe
import numpy as np
d=Path(__file__).resolve().parent
base=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else d.parents[1]/'.local/sf2046'
def png(name):
    f=base/(name+'.png')
    im=cv2.imread(str(f))
    assert im is not None and im.std()>10
    if name not in ['Chase','Concept']:assert im.shape[:2]==(1080,1920)
    return f.name
def encode():
    p=subprocess.Popen([get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y','-f','image2pipe','-framerate','30','-vcodec','mjpeg','-i','-',
          '-c:v','libx264','-pix_fmt','yuv420p','-preset','fast','-crf','15','-movflags','+faststart',str(base/'Preview.mp4')],stdin=subprocess.PIPE)
    for i in range(480):
        f=base/('revised' if i>=270 and '--revised' in sys.argv else 'film')/('%04d.jpg'%i)
        p.stdin.write(f.read_bytes())
    p.stdin.close()
    assert not p.wait()
    vid=cv2.VideoCapture(str(base/'Preview.mp4'))
    assert vid.get(cv2.CAP_PROP_FPS)==30
    diffs=[]
    for k in range(480):
        ok,im=vid.read()
        assert ok and im.shape[:2]==(540,960) and im.std()>10
        frame=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
        if k and k not in (150,270,360):diffs.append((k,float(cv2.absdiff(frame,last).mean())))
        last=frame
    assert not vid.read()[0]
    vid.release()
    assert min(v for i,v in diffs)>0
    print('480 frames at 30fps, mean luma difference extrema',min(diffs,key=lambda t:t[1]),max(diffs,key=lambda t:t[1]))
def pack():
    files=[png(n) for n in ['Concept','Chase','Garage','Quay','Hyde','Aerial','Slope','Pier']]
    files+=['SF2046.blend','Preview.mp4','Route.svg','index.html','ride-clearance.txt']
    files+=[n+'.json' for n in ['footprints','terrain','segments','elevations','route','streets']]
    files+=['tex/sky.hdr','tex/road.jpg','tex/road_nor.jpg','tex/walk.jpg','tex/walk_nor.jpg']
    ElementTree.parse(base/'Route.svg')
    page=(base/'index.html').read_text(encoding='utf8')
    assert all(s in files for s in re.findall(r'(?:src|href)="(?!https?://)([^"]+)"',page))
    assert (base/'ride-clearance.txt').read_text(encoding='utf8').startswith('PASS')
    with zipfile.ZipFile(base/'SF2046.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=4) as out:
        for f in files:out.write(base/f,f)
        for f in d.glob('*.py'):out.write(f,'scripts/'+f.name)
        out.write(d/'README.md','README.md')
    with zipfile.ZipFile(base/'SF2046.zip') as z:
        assert z.testzip() is None
        print(len(z.namelist()),'files', (base/'SF2046.zip').stat().st_size,'bytes',hashlib.sha256((base/'SF2046.zip').read_bytes()).hexdigest())
if __name__=='__main__':
    if '--pack-only' not in sys.argv:encode()
    pack()

"""Render from the packed .blend: -- still | scout | film [start index]"""
import bpy,sys
from pathlib import Path
args=sys.argv[sys.argv.index('--')+1:]
folder=Path(bpy.data.filepath).parent
s=bpy.context.scene
assert s.frame_end==7494 and s.render.fps==30
assert all(img.packed_file for img in bpy.data.images if img.source=='FILE')
s.render.use_persistent_data=True
s.cycles.device='CPU'
try:
    pref=bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='OPTIX'
    pref.get_devices()
    for d in pref.devices:d.use=d.type=='OPTIX'
    if any(d.use for d in pref.devices):s.cycles.device='GPU'
except (AttributeError,TypeError):pass
print('Device',s.cycles.device,flush=True)
def render(file):
    s.render.filepath=str(file)
    bpy.ops.render.render(write_still=True)
if args[0]=='still':
    for name in args[1:] or ['Hyde','Quay','Aerial','Garage','Pier','Slope']:
        s.camera=bpy.data.objects[name]
        s.view_settings.exposure=.48 if name=='Garage' else 0
        render(folder/(name+'.png'))
else:
    s.render.resolution_percentage=50
    s.cycles.samples=3
    s.cycles.max_bounces=3
    s.cycles.diffuse_bounces=1
    s.cycles.glossy_bounces=2
    s.render.image_settings.file_format='JPEG'
    s.render.image_settings.quality=96
    movie=folder/args[0]
    movie.mkdir(exist_ok=True)
    cuts=[(159,150),(1354,120),(3915,90),(7081,120)]
    frames=[f for a,n in cuts for f in range(a,a+n)]
    if args[0]=='scout':
        frames=[1,174,245,283,388,855,1389,1413,1450,1750,2200,3087,3739,3940,5111,6310,7150,7469]
    for i,f in enumerate(frames):
        if args[0]=='corner' and i not in [150,170,191,220,253]:continue
        if len(args)>1 and i<int(args[1]):continue
        if len(args)>2 and i>=int(args[2]):continue
        s.frame_set(f)
        render(movie/('%04d.jpg'%i))

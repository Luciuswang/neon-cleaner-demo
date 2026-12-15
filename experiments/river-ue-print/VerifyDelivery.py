"""Package only a Windows stage, or verify an existing Android package. Private output only."""
import sys, zipfile, hashlib
from pathlib import Path

base = Path(__file__).resolve().parent
platform, source, output, project = sys.argv[1:]
source, output, project = map(Path, (source, output, project))
output.mkdir(exist_ok=True,parents=True)
android = platform == 'Android'
assert platform in ('Android','Win64')
stage, osname = ('Android_ASTC','Android') if android else ('Windows','Win64')
manifest = (project/'Saved/StagedBuilds'/stage/f'Manifest_UFSFiles_{osname}.txt').read_text(encoding='utf-8-sig').replace(chr(92), '/')
surfaces = list((project/'Content/RiverPrint/Surfaces').rglob('*.uasset'))
assert surfaces and len(surfaces) >= 101, 'Missing generated material library'
for surface in surfaces:
    item = surface.relative_to(project/'Content').as_posix()
    assert item in manifest, 'Missing cooked surface '+item
assert 'RiverStudies/L_RiverVillage_Print.umap' not in manifest, 'Do not ship editor-only duplicate geometry'
for item in ['RiverPrint/M_Woodcut.uasset','RiverAstra/L_RiverVillage_Astra.umap'] + [f'LocalRoster/SK_{x}0{i}.uasset' for x in 'RV' for i in (1,2,3)]:
    assert item in manifest, item
if android:
    import shutil
    dest = output/'RiverPrint-Android-arm64.apk'
    if not dest.exists():
        shutil.copyfile(source,dest)
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        assert z.getinfo('lib/arm64-v8a/libUnreal.so').file_size>100*1024**2
        obb=z.getinfo('assets/main.obb.png')
        assert obb.file_size>100*1024**2 and obb.compress_type==0
        with z.open(obb) as data,zipfile.ZipFile(data) as game:
            assert all(any(n.endswith('RiverPrint-Android_ASTC.'+ext) for n in game.namelist()) for ext in ('pak','utoc','ucas'))
else:
    dest=output/'RiverPrint-Windows-x64.zip'
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for file in sorted(source.rglob('*')):
            if not file.is_file(): continue
            rel=file.relative_to(source)
            if 'Saved' in rel.parts or file.name.startswith('Manifest_') or file.suffix.lower() in ('.pdb','.log'): continue
            assert rel.parts[0] in ('Engine','RiverPrint','NOTICES.txt','RiverPrint.exe'),rel
            z.write(file,'Riverfall-Print/'+rel.as_posix())
        z.writestr('Riverfall-Print/内测说明.txt',(base/'Playtest.zh-CN.md').read_text(encoding='utf8').encode('utf-8-sig'))
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        for f in ('RiverPrint.exe','RiverPrint/Binaries/Win64/RiverPrint.exe','RiverPrint/Content/Paks/RiverPrint-Windows.ucas','RiverPrint/Content/Paks/RiverPrint-Windows.utoc','RiverPrint/Content/Paks/RiverPrint-Windows.pak','NOTICES.txt'):
            assert 'Riverfall-Print/'+f in z.namelist(),f
h=hashlib.sha256()
with dest.open('rb') as f:
    while (block:=f.read(2**20)): h.update(block)
print('PASS',dest.name,dest.stat().st_size,h.hexdigest(),len(surfaces),'surface assets + grade + map + 3 bodies + 3 arms + containers + CRC')

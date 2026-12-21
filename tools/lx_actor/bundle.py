"""Create the private portable UE 5.8 Lin Xia evaluation kit from a checked run."""
from pathlib import Path
from hashlib import sha256
import json, shutil, sys, zipfile
from struct import unpack


repo=Path(__file__).resolve().parents[2]
base=repo/'.local/lx-actor'
project=base/'Studio'
review=base/sys.argv[1]
assert review.resolve().parent == base.resolve()
load=lambda f:json.loads(f.read_text(encoding='utf-8-sig'))
frames=load(review/'complete.json')['frames']
assert set(frames)=={s+'.png' for s in ('Key','Front','Portrait','Full','Side','Rear','LeftEar','Profile')}
assets=load(review/'asset_check.json')
assert not any(assets.values())
assert load(review/'assembly.json')['asset']=='/Game/LinXia/LinXia_V03.LinXia_V03'
assert load(review/'reopened.json')['name']=='LinXia_V03'
payload={}
def add(f,name=None):
    assert f.is_file()
    key=name or f.relative_to(repo).as_posix()
    assert key not in payload
    payload[key]=f.read_bytes()
def add_text(name,txt):
    assert name not in payload
    payload[name]=txt.encode('utf-8-sig')
for name in frames:
    add(review/name,'Review/'+name)
    data=payload['Review/'+name]
    assert data.startswith(b'\x89PNG\r\n\x1a\n') and b'IEND' in data[-12:]
    print(name,*unpack('>II',data[16:24]))
assert len({sha256(v).hexdigest() for v in payload.values()})==8
shutil.copyfile(repo/'tools/lx_actor/review.html',review/'index.html')
add(review/'index.html','Review/index.html')
for name in ('Face.png','LeftEar.png','Turnaround.png'):
    ref=review/'Reference'/name
    ref.parent.mkdir(exist_ok=True)
    shutil.copyfile(repo/'.local/lx-turnaround-20261221'/name,ref)
    add(ref,'Review/Reference/'+name)
for f in ('complete.json','asset_check.json','assembly.json','reopened.json'):
    add(review/f,'Review/'+f)
for f in ('garment/audit.json','rider/fit-audit.json','stance/check.json','pack/materials.json','pack/verification.json'):
    add(base/f)
for f in ('probe/Source_Head.fbx','probe/Source_Body.fbx','fit/Latest_Head.fbx',
          'ear/ear.json','ear/fitted.json','fringe/fringe.json','braid/braid.json'):
    add(base/f)
add(project/'LinXia.uproject')
cfg=project/'Config/DefaultEngine.ini'
add_text(cfg.relative_to(repo).as_posix(),cfg.read_text(encoding='utf-8-sig').split('[/Script/AndroidFileServerEditor.')[0].rstrip()+'\n')
for f in (project/'Content/LinXia').rglob('*.uasset'):
    key='/Game/'+f.relative_to(project/'Content').with_suffix('').as_posix()+'.'+f.stem
    if key in assets:add(f)
assert len([k for k in payload if k.endswith('.uasset')])==len(assets)
for f in (repo/'tools/lx_actor').glob('*.py'):add(f)
add(repo/'tools/lx_actor/review.html')
add(repo/'tools/lx_actor/Export-RenderStreams.ps1')
add(repo/'ue/Render-NeonOffscreen.ps1')
add_text('Render.ps1',"""$ErrorActionPreference='Stop'
$output=Join-Path $PSScriptRoot ('Render_'+(Get-Date -Format yyyyMMdd_HHmmss))
& (Join-Path $PSScriptRoot 'ue/Render-NeonOffscreen.ps1') -View LinXia -OutputDirectory $output
& (Join-Path $PSScriptRoot 'tools/lx_actor/Export-RenderStreams.ps1') -Source $output -Destination ($output+'_Review')
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Review/Reference') -Destination ($output+'_Review') -Recurse
Write-Output ($output+'_Review')
""")
add_text('Readme.txt',"""林夏   /   霓虹清道夫   /   静态定妆评审
仅供授权团队内部使用。请保留目录结构，解压到较短的英文路径。

先打开 Review/index.html。八张原始 PNG 均来自 UE 5.8.1 的离屏渲染目标。
按 C 键对照已确认的三张设定，左右键切换视角。参考图仅用于离线评审，不参与渲染。
默认角色位于 .local/lx-actor/Studio/LinXia.uproject 中的 /Game/LinXia/LinXia_V03。
LinXia_V01 和 LinXia_V02 保留了早期脸形，便于对照。保存角色时请使用自己的副本。
该工程使用空白起始关卡。角色编辑器只显示基础角色。外置衣物、头发附件与收臂姿态由脚本组装。
在安装 MetaHuman Creator Core Data 的 UE 5.8.1 机器上，可用 PowerShell 执行根目录的 Render.ps1。
每次重渲会装配角色并在新的 Render_ 日期目录保存 8 张照片，随后关闭该离屏编辑器。
若引擎目录不同，请先将 NEON_UE_ROOT 指向对应 UE 5.8 安装目录。
使用 Blender 5.3 可对原始 Render_ 目录中的 Head.fbx 与面部参数进行校验。
blender -b --factory-startup --python-exit-code 1 -P tools/lx_actor/check_head.py -- Render_实际日期
该步骤核对渲染头模的 85 个标志点及源网格的静态接触，不衡量和原画的相似度。

保留可编辑 MetaHuman 和独立的服饰网格。收臂为静态展示姿势，身体复用 MetaHuman 的皮肤材质。
Profile 特意隐藏了编辫，用于核对侧脸。Look 的渲染不需要重新运行 Blender。
官方 8K 纹理、角色运行时组装、面部表演、布料蒙皮、骑行动作和连续镜头均未验收。
""")
assert not any('Heroine_MetaHuman' in k or 'Saved/' in k or 'Intermediate/' in k for k in payload)
checksums={k:sha256(v).hexdigest() for k,v in sorted(payload.items())}
payload['sha256.json']=json.dumps(checksums,indent=2).encode()
out=base/('LinXia-UE581-'+review.name+'.zip')
with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
    for name,data in payload.items():z.writestr(name,data)
with zipfile.ZipFile(out) as z:
    assert all(sha256(z.read(k)).hexdigest()==digest for k,digest in checksums.items())
print(len(assets),'UE assets;',len(checksums),'files checked;',out.stat().st_size,'bytes',sha256(out.read_bytes()).hexdigest())

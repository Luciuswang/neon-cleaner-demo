# 本机角色接入

在本机授权的 UE 5.8.1 开发工程中使用。仓库只提供工具。不要提交源模型、角色贴图、导出的骨架、生成的角色包、清单、截图或录屏。

## 已有角色包

将自己有权使用的角色资产放在本机 `Content/LocalRoster`。全身从 `SK_R01` 起连续编号，最多 8 个。每套可另配 `SK_V01` 等独立双臂，编号与全身对应。两者都需引用安装模板中的 `SK_Mannequin` 骨架。全身使用 `PA_Mannequin`，骨骼网格的材质必须支持骨骼蒙皮、场景光照和阴影。首个缺号将结束查找。启动前关闭旧的对战窗口，双击上一级的 `Play-Riverfall.cmd`。

## 从源文件制作

以下在仓库根目录执行。需要随 UE 模板安装的角色资源、FBX SDK、VS 2022 构建工具和 Blender 5.x。先用 `Open-Riverfall.ps1 -BuildOnly` 准备独立工程，保留原始美术工程不变。

1. 在忽略的 `.local/river-sc` 中准备自己的 `private.json`。数组顺序决定编号。每项含 `input` 绝对路径、`units` 米制倍率、`parts` 和 `materials`。每一部位对应按源材质索引排列的材质键数组，填 `-` 会跳过该槽。材质表以该键查找 `kind`、必填的 `base` 绝对路径、可选的 `normal`、`spec` 和布尔 `masked`。只给有合适 alpha 通道的头发启用裁切。
2. 适配器选取名称带 `lobby`、部位以两侧下划线分隔的网格。FBX 用原始蒙皮的四肢关节、手指和脊柱分权来拟合目标参考姿态。无骨骼的 OBJ 还需要提供 `joints`，在导入后的坐标系里以米记录头、颈、骨盆及双侧关节。这里的无骨骼权重分区只适合已校准的 A 姿势和比例，其他体型请先在 DCC 修正关节点、分权和手指。
3. 运行下面的转换。脚本在工作目录生成全身及手臂 FBX 和对应清单。原有源文件保持只读。先备份已有的私有工作目录。转换会改写同名中间文件，默认不会覆盖已导入的角色包。

```powershell
$env:RF_STAGE = (Resolve-Path .local/river-sc).Path
$game = (Resolve-Path experiments/river-ue-combat).Path
$editor = 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
function Invoke-RiverRosterEditor([string]$script) {
    & $editor "$game/RiverCombat.uproject" -run=pythonscript "-script=$game/Roster/$script.py" "-EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities" -allowCommandletRendering -RenderOffscreen -unattended -NoLiveCoding -nop4 -nosound
    if ($LASTEXITCODE) { throw "Failed $script" }
}
& "$game/Roster/BuildBinder.ps1"
Invoke-RiverRosterEditor ExportReference
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' --background --factory-startup --disable-autoexec --python-exit-code 1 --python "$game/Roster/Rebind.py"
if ($LASTEXITCODE) { throw 'Binding failed' }
Invoke-RiverRosterEditor ImportRoster
```

4. 用 `RF_ONLY` 指定更新的编号，例如 `R02`。只有确认要重导时设置 `RF_UPDATE=1`，完成后清除这两个环境变量。若已在 DCC 内按参考骨架完成蒙皮，也可跳过骨骼转换，直接提供成对的 `R01.fbx` 与 `R01.json`。此时清单用 FBX 材质槽名映射材质参数对象。`V01.json` 将双臂材质槽名映射到全身材质槽名，直接共用材质实例。
5. 验收时关闭对战窗口。先运行下方离屏检查，再分别跑上级 README 中的 Match、Network 以及 Check。单独查看选角、对战输入、局内光照、跑动与倒地。日光对照为专门摆位，正常比赛和联机测试保留原有出生点。所有图片与日志都应保留在本机。

```powershell
.\ue\Render-NeonOffscreen.ps1 -View RiverCombat -CombatFX Roster -OutputDirectory ".local/river-sc/review-$(Get-Date -Format yyyyMMdd-HHmmss)"
```

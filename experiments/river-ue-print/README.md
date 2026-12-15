# 雨霁河村 · 双画风表面材质版

[试玩说明](Playtest.zh-CN.md) · [验收记录](../../docs/tasks/river-print-surface-20261215.md)

## 在 UE5 里改一块石头

1. 打开本目录的 `RiverPrint.uproject`。默认编辑地图是 `/Game/RiverStudies/L_RiverVillage_Print`。在场景大纲里搜 `Fieldstone_001_2`，按 F 聚焦。
2. 在细节面板展开 Materials，双击 `MI_M_ExposedRiverbed_b23624ef`。在 `01 Print Studio` 组里勾选参数左侧的覆盖框。
3. 试着把 `Print_Mix` 从 1 拖到 0，观察刻纹与分色消退，再恢复。减小 `Print_Chroma` 可降低饱和度，增大 `Print_Steps` 可让色阶更细。检查侧面和背光，满意后保存材质实例。
4. 一个材质实例通常供多个物体共用。只调一块时，先复制实例放到自己的美术目录，再拖到该物体的对应槽。请另存个人工作地图。预览图里的手工分配不会自动进入内测包，未登记的新实例也不会参与 F6 切换。已登记的共享实例在下次重新打包时生效。
5. 查看人物时打开 `/Game/RiverStudies/Characters`，`SK_R01_Print` 至 `SK_R03_Print` 为角色，`SK_V01_Print` 至 `SK_V03_Print` 为第一人称手臂。样件沿用原骨骼，调材质无需重绑。编辑预览资产不进入安装包。

| 参数 | 对画面的作用 |
|---|---|
| `Print_Mix`、`Print_Tint` | 表面版画强度和颜色乘数。精确对照写实材质请在运行中使用 F6。 |
| `Print_Steps`、`Print_Chroma` | 颜色分阶和饱和度。场景比人物更克制。 |
| `Print_Cut`、`Print_Matte` | 控制刻纹深浅和粗糙度目标，保留原材质细节。 |
| `Print_Fill`、`Print_Rim` | 控制阴影补色、人物边光或水面闪光。只在适用类别出现。 |
| `Print_Key` | 版画分面使用的世界空间光向量。已按本关太阳校准，更换主光方向时要同步调整。 |

## 结构

- `SurfacePrint.ush` 由 `BuildSurfaces.py` 写入 UE 表面域母材质的 Custom 节点。角色排线使用 UV，石层、木纹与砖面使用世界坐标，树叶保留裁切和摆动，水面使用原动画法线。原光照、投影、法线、透明方式和位移继续工作。补色采用额外自发光，结合本关日光标定。
- `/Game/RiverPrint/Surfaces` 下按 10 类组织 61 个母材质及其子实例。101 对映射写入 `Source/RiverCombat/RiverSurfacePairs.inl`。两种画风共享原地图、模型、动画、碰撞和玩法。编辑副本内的材质覆盖已保存，打开视口即可预览。
- 运行包使用 `/Game/RiverAstra/L_RiverVillage_Astra`。`RiverStyle.cpp` 在开始游戏、切换和生成物体时按网格槽替换材质，恢复时区分继承和已有覆盖。`RiverSurface.cpp` 按原材质身份判断表面类型。画风只在本机保存，手机用 MENU → STYLE，Windows 按 F6。
- `Woodcut.ush` 只微调纸白和黑位。运行 `RiverPrint.exe -RiverSurfaceOnly` 可关闭此调色。`-RiverInk`、`-RiverOriginal` 可指定启动风格。保留引擎本身的光照、曝光与色调映射。

## 重建和打包

需要 UE 5.8.1、VS 2022 C++ 工具链、Windows SDK 和已获授权的[基础工程内容](../river-ue-combat/README.md)。Android 另需 JDK 21、Android SDK、NDK r27c 及环境变量 JAVA_HOME、ANDROID_HOME、NDKROOT。美术改动先保存并备份，关闭 RiverPrint 编辑器后从本目录运行。Content、编译目录、安装包和原始验收画面不提交公开仓库。

```powershell
.\Prepare-Print.ps1
.\Prepare-Print.ps1 -VerifyOnly
.\Prepare-Print.ps1 -AuditOnly
```

完整准备会核对或只补齐缺失的 534 份基础文件，编译编辑器，生成纸白调色、表面材质、地图副本和角色样件，再执行审计。重复运行会更新带生成标记的母材质代码，保留实例参数覆盖。不要把自定义节点源码仅保存在生成节点内。遇到新资源、手工改过的绑定或不同布局，先核对差异，保留美术版本，按需更新分类、映射和检查基准。映射变化后重编编辑器。`-VerifyOnly` 只核对基础文件，`-AuditOnly` 用已编译的编辑器单独审查表面和槽位。无图形命令行审计不能代替实际渲染。

```powershell
$cook = .\New-PrintCookCopy.ps1
Set-Location -LiteralPath $cook
.\Package-Riverfall.ps1 -Platform Win64 -SkipEditorBuild -OutputDirectory "$cook\..\Desktop"
.\Package-Riverfall.ps1 -Platform Android -SkipEditorBuild -OutputDirectory "$cook\..\Mobile"
$win = (Resolve-Path '..\Desktop\Windows').Path
$apk = (Resolve-Path '..\Mobile\Android_ASTC\RiverPrint-arm64.apk').Path
python VerifyDelivery.py Win64 $win ..\Private .
python VerifyDelivery.py Android $apk ..\Private .
```

隔离脚本在本机 LocalAppData 下新建一次性短路径副本，排除 RiverStudies，通过 `PrepareWindowsCook.py` 给写实和版画树冠设置 Nanite 用途。脚本要求隔离标记，严禁在原工程手工创建该标记。每次归档使用新目录，两个平台依次打包。核对 APK 签名、16 KB 对齐和包名后才能分发。开发包仅供本人私有测试。

## 回归

```powershell
.\Run-Checks.ps1 -Mode Match -Stage $win
.\Run-Checks.ps1 -Mode Network -Stage $win
.\Test-Rooms.ps1 -Exe "$win\RiverPrint.exe"
.\Test-Rooms.ps1 -Exe "$win\RiverPrint.exe" -Discover
.\Test-FullRoom.ps1 -Exe "$win\RiverPrint.exe"
```

从仓库根目录运行离屏验证，每次指定新的私有输出目录。`$binary` 指向解压包内层的 `RiverPrint/Binaries/Win64/RiverPrint.exe`。

```powershell
.\ue\Render-NeonOffscreen.ps1 -View RiverCombat -CombatFX Roster -RiverEdition Switch -RiverPrintExe $binary -OutputDirectory $evidence
.\ue\Render-NeonOffscreen.ps1 -View RiverCombat -CombatFX Roster -RiverEdition Switch -RiverStudy -RiverSurfaceOnly -OutputDirectory $studyEvidence
.\ue\Render-NeonOffscreen.ps1 -View RiverCombat -CombatFX Roster -RiverEdition Switch -RiverTouchPreview -RiverMobilePreview -OutputDirectory $mobileEvidence
```

首项检查 Windows 包，第二项在编辑地图关闭版画后期并核查切换，第三项用 Windows ES3.1 预览触摸操作。人物受光摆位帧只用于看材质。实际移动性能和跨端联机仍需 Android 真机验收。

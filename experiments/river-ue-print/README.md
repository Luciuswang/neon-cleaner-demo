# Riverfall Print · 雨霁河村双画风版

[下载后如何试玩](Playtest.zh-CN.md) · [交接与验收](../../docs/tasks/river-ue-print-20261215.md)

## 工程边界

本目录是从源版本 580e83a 独立出来的 UE 5.8.1 工程，目标名为 RiverPrint，沿用 RiverCombat 模块名以兼容原有资源路径。原工程和原关卡保持独立。两种外观共用同一份关卡、角色骨骼、动画及玩法逻辑，避免为了两种画风重复打包模型。新版 Android 应用标识 com.riverfall.riverprint，与原版可并存。联机请使用同一次打包的客户端。

## 美术调校

- `Woodcut.ush` 定义两套调色和受光分阶。场景分支处理黏土色、草木、远山与天空。角色分支通过可见深度比对单独处理服装、肤色、手臂和手持道具。以最终渲染颜色为输入，受原始光照和纹理影响。没有添加透墙轮廓。桌面邻域采样 8 次，移动路径 4 次。
- `BuildPrint.py` 在编辑器内用材质节点和 Custom HLSL 生成 `/Game/RiverPrint/M_Woodcut`。仅允许更新带本工具标签的材质。调整代码后重新生成并实际渲染，NullRHI 保存成功不能证明 GPU 编译通过。
- `Source/RiverCombat/RiverStyle.cpp` 按游戏世界建立本地后处理组件，在玩家本地配置保存选择。关闭时停用后处理并撤销骨骼网格自定义深度。新生成的角色和第一人称部件在 `RiverLook.cpp` 读取当前设置。多人之间不广播画风。
- 大厅与局内菜单使用 `RiverLobby.cpp` 接收选择，`RiverHUD.cpp` 和 `RiverTouch.cpp` 分开控制两套界面颜色。

## 重建

先在同机按[旧版工程文档](../river-ue-combat/README.md)准备具备授权的本地内容和三套本机角色。本目录的 Content、构建目录和运行图不进入公开仓库。准备脚本只读取旧工程，遇到已存在且内容不同的资源会退出。

在本目录运行下列命令。Windows 需要 UE 5.8.1、VS 2022 C++ 工具链、Windows SDK。Android 另需 JDK 21、Android SDK、NDK r27c，并设置 JAVA_HOME、ANDROID_HOME、NDKROOT。目标包为 Development 内测版。

```powershell
.\Prepare-Print.ps1
.\Prepare-Print.ps1 -VerifyOnly
.\Package-Riverfall.ps1 -Platform Win64 -SkipEditorBuild
.\Package-Riverfall.ps1 -Platform Android -SkipEditorBuild
```

默认构建归档在 Saved/PrivateBuilds 下的新目录。使用较快的本地磁盘。两个 BuildCookRun 需顺序执行。可用下列命令检查打包完成的 Windows 目录及 Android 文件。将变量设为本次归档的 Windows 目录、APK 文件和全新的私有输出目录。

```powershell
.\Run-Checks.ps1 -Mode Match -Stage $win
.\Run-Checks.ps1 -Mode Network -Stage $win
.\Test-Rooms.ps1 -Exe $win
.\Test-Rooms.ps1 -Exe $win -Discover
.\Test-FullRoom.ps1 -Exe $win
python VerifyDelivery.py Win64 $win $privateOutput .
python VerifyDelivery.py Android $apk $privateOutput .
```

离屏验证从仓库根目录运行。每次使用新的证据目录。用解压目录内层的 RiverPrint/Binaries/Win64/RiverPrint.exe 作为 $binary。Switch 会在大厅和预热阶段各切换两次并检查八个角色的渲染标志，实战开始后另行布置灯光检查站位。测试不会写入用户的画风偏好。

```powershell
.\ue\Render-NeonOffscreen.ps1 -View RiverCombat -CombatFX Roster -RiverEdition Switch -RiverPrintExe $binary -OutputDirectory $evidence
.\ue\Render-NeonOffscreen.ps1 -View RiverCombat -CombatFX Roster -RiverEdition Switch -RiverTouchPreview -RiverMobilePreview -OutputDirectory $mobileEvidence
```

第二条使用编辑器的 Windows ES3.1 移动预览。仍需在实际目标机确认亮度、帧率和触摸效果。

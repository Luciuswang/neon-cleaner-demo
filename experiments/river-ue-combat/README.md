# Riverfall 雨霁河村 · UE5 原生 4v4

这是一份独立的 Windows UE 5.8.1 开发工程。原地图保留在 `../river-ue-art`，原网页游戏保留在 `../sunbreak-river-v4`。本工程没有发布公网服务。

## 开一场本地比赛

装有本机角色包时，先在场景里预览全身。房主默认为 1 号，按 **A / D**、**← / →** 或屏幕上的数字键选择，按住 **Tab** 查看双方阵容。其他玩家可以在等待期间各自选择。房主按 **Enter** 后补齐空位，AI 从使用次数最少的外观里随机抽取，角色在本场各回合保持一致。相同外观可能出现在两队，请看队伍标记。

角色包仅保存在本机。两端使用相同版本、相同顺序的本地资源，联网只同步编号。没有安装角色包时沿用 UE 模板。详见[角色接入和验收](Roster/README.md)。

双击 [Play-Riverfall.cmd](Play-Riverfall.cmd)。看到 **RIVERFALL** 后按 **Enter** 开始，空位由 AI 补齐。首局准备 6 秒，后续准备 3 秒，每局最多 75 秒，局间结算 4 秒。先赢 5 局的队伍获胜。结算后房主按 Enter 可再开一场。

| 操作 | 按键 |
| --- | --- |
| 移动、加速、跳跃 | WASD、Shift、空格 |
| 转向、连续开火、拉近视野 | 鼠标移动、按住左键、按住右键 |
| 换弹、查看阵容和分数 | R、按住 Tab |
| 切换全屏、退出窗口 | Alt + Enter、Alt + F4 |

西队为青色，东队为橙色。队友和对手的标识会检查场景遮挡。每局被淘汰后等待下一局，仍有存活队友时切换观战。靠近对手掉落物会自动获得当局护盾。超时时先比较存活人数，再比较剩余生命，均相同则平局。

## 局域网直连

每台电脑需要同一版本的工程和资源。先在房主电脑打开 PowerShell，进入本目录，执行下列命令。

```powershell
.\Open-Riverfall.ps1 -Listen
```

其他电脑使用房主的局域网 IPv4 地址加入。命令里的地址仅供示例。

```powershell
.\Open-Riverfall.ps1 -Connect 192.168.1.23
```

房主等同伴加入，按 Tab 查看两队，再按 Enter 开赛。系统交替分队，最多八个席位。开赛后离线的玩家由 AI 接管，后来者接手已有席位的当前状态。房主退出会结束本场服务。两端可以指定相同的 `-Port`，默认使用 UDP 7777。仅推荐在可信局域网内调试，尚未接入网页邀请、账号服务、匹配或公网穿透。

## 在另一台开发机准备工程

安装 UE 5.8.1 及 Templates and Feature Packs、Visual Studio 2022 C++ 工具链、Windows SDK、Git LFS 和 Python 3.10 以上。检出项目后在本目录执行以下命令。

```powershell
git lfs pull
.\Open-Riverfall.ps1 -BuildOnly
.\Open-Riverfall.ps1 -Editor
```

非默认引擎路径可用 `-UEPath` 指定。脚本从原工程复制四个关卡依赖目录，从本机授权安装复制 Characters、Weapons 两套模板资源。复制后校验散列，遇到不一致的已有文件会停止并保留两边的修改。模板原始资产、编译产物及本地副本不随 Git 提交。首次准备后双击入口会复用本机副本，重新执行 `-BuildOnly` 可全面校验资源。独立工程内手改的地图请自行保留，绝不自动写回原地图。

编辑器中的 Play 默认为直接准备开局。使用双击入口或 PowerShell 默认启动才会先停在等待界面。这里交付的是依赖 UE Editor 的 Development 版本，尚无免安装发行包。

## 回归测试

退出测试工程后运行。现有美术工程可以保留。测试输入由 UE 内部开发验证代码生成，无需桌面操作。

```powershell
.\Run-Checks.ps1 -Mode Match
.\Run-Checks.ps1 -Mode Network
..\..\ue\Render-NeonOffscreen.ps1 -View RiverCombat -OutputDirectory "$PWD\Saved\Review-$(Get-Date -Format yyyyMMdd-HHmmss)"
```

Match 加速执行完整比赛并验证重新开局。Network 在本机回环地址运行主客两个进程，验证等待、开赛和离线接管。离屏入口输出八张 1600 × 900 游戏视口采样与日志。固定步进不代表实时帧率。详见[本次验收记录](../../docs/tasks/river-ue-combat-20261214.md)。

## 战斗反馈验收

[14 秒实机演示](../../docs/qa/river-ue-feedback-20261214/Riverfall-Feedback.mp4)依次展示砖、木、石、泥地、河水和角色倒地。查看[实测数据与限制](../../docs/tasks/river-ue-feedback-20261214.md)。本次扩展了联网特效消息，请先把房主和客户端都更新到同一版。

以下命令在本目录执行。关闭对战窗口，保留美术编辑器即可。Check 采样 42 帧。改为 Sequence 可生成 420 帧，输出目录必须是新目录。特写测试只会在单机离屏验证时固定机位和角色位置。

```powershell
$dst = "$PWD\Saved\FX-$(Get-Date -Format yyyyMMdd-HHmmss)"
..\..\ue\Render-NeonOffscreen.ps1 -View RiverCombat -CombatFX Check -OutputDirectory $dst
```

用 Sequence 生成连续帧后，可用安装了 PyAV 的 Python 执行 `python EncodeFeedback.py "$dst" "$dst.mp4"`。工程通过 Git LFS 提供三份原创 RiverFX 材质，`BuildFeedback.py` 保留了构建材质图的 UE 编辑器脚本。美术地图、角色及道具模板仍使用本机副本。

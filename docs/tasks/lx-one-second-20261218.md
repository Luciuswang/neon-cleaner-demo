# 林夏短片《早一秒》 · 2026-12-18

- Task ID `lx-one-second-20261218` on `codex/character-continuity-pipeline`
- 独立 Blender 作品。制作与整合由主线程负责，另做只读审查。没有 UE 资产、玩法或原人物设定文件变动。
- 创作选择沿用碳硅战争与救援迟到的创伤。六岁的妹妹、七号舱、机头供氧和水上飞行器是本片新写的设定。以字幕呈现对白，原创合成音效与配乐，无语音。片中倒计时为叙事画面，没有交互输入。

## 镜头

| 秒 | 调度 |
|---|---|
| 0–4 | 旧金山湾，黎明。向右横移下降，仰拍硅基监视器 |
| 4–7 | 推向红光闪烁的七号舱，剩余供氧首次出现 |
| 7–10 | 伴飞近拍林夏转头，提起妹妹 |
| 10–14 | 贴水后追，收向飞行器中轴 |
| 14–17 | 掠过机身侧面，展示改装的供氧口 |
| 17–20 | 推近舱体，收到孩子呼叫 |
| 20–23 | 镜头跟进，对准即将接触的两端接口，一、二、三 |
| 23–25 | 对接特写，供氧灯转绿，警报停止 |
| 25–30 | 迎逆光拉远，心跳恢复，片名出现 |

布光采用低角度暖阳，从世界坐标 +X、+Y、+Z 向海湾照射。冷色面光补亮人物和舱体。喷口与舱灯在水面投下局部彩光。

## 复现

在仓库根目录与带 OptiX 的 Windows 工作站执行，使用 Blender 5.3、系统微软雅黑和 Consolas。可用 `--blender` 覆写可执行文件位置，环境变量 `LX_OUT` 指定输出目录。

```powershell
python -m pip install numpy scipy pillow opencv-python imageio-ffmpeg
python tools/one_second.py preview
# Review the entire preview and correct problems before final rendering.
python tools/one_second.py final
```

成片位于 `.local/one-second/One-Second-Early.mp4`。渲染与后期可分开运行，已有完整帧序列时加 `--encode-only`。场景完全由 Python 搭建，帧更新回调在后台渲染期间驱动镜头与物体。无外部图像生成流程。

## QA

首遍 480×270 单样本预览在第 618–627 帧附近被前景桥墩遮挡。移除摄影机路线上的桥墩、修正尾焰收缩锚点后重渲全部 900 帧。复测最明显的八次变化与八个预定切点完全相符。检查采用解码逐帧分析、顺序缩略帧及局部放大，未做全分辨率实时连续审片。项目原有 UE 追车和 AI 影片门槛维持原判。

独立预览评审为 CONDITIONAL PASS。为区分林夏的口令与剩余供氧，终版将字幕口令改为正数。正式版使用 1920×1080、30 fps、16 spp、OptiX 降噪、三次反弹上限与相邻帧近色降噪。完整解码和十处画面抽查通过，结果见[检查记录](../qa/lx-one-second-20261218.json)。下一步可用无字幕版本测试救援和人物动机是否能独立读懂。人物为全盔造型，尚未验证林夏原有面貌连续性。

成片、测试片和脚本已独立归档在项目私有库的 snapshots/9bf1140f4fb8ba4a7ce5468dcf432bb281f8a68b481c8ec59417ab11553bbf14/payload/.local/one-second/。该快照独立于 UE 资源锁。

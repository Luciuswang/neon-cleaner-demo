# Task Packet — river-astra-20261214 · 雨霁河村

- State: Native environment checkpoint. Technical map checks PASS. Art CONDITIONAL PASS. Full-game certification open. Branch: codex/character-continuity-pipeline.
- Gate: offscreen-cinematic-v1, native UE5 environment. Four specialist agents under the 8 h lease. User explicitly selected GPT-6.3 Astra persistent. No further approval for this iteration.
- Objective: match the supplied 3:2 river-village key art in navigable three dimensions. Reference hash 6a257e760225fff37b176b4f75530ab96d15ff026a3985220bacc465693e685b, excluded from game content. No projected scenery, external execution services or paid asset orders.
- Protected: all older maps, original assets and manual transforms, crossings and collisions, public clients and 4v4. Revert by reopening /Game/RiverConcept/L_RiverVillage_Concept at fa5e3a7.
- Write set: experiments/river-ue-art/{native/astra,Content/RiverAstra,Open-Astra.ps1}, ue/Render-NeonOffscreen.ps1, task, QA, handoff, sprint and worklog. One editor writer only. Experts own separate code prefixes astra_stone, astra_village, astra_forest, astra_water. Integration owns surfaces, lighting, authoring and testing.
- Preflight: fetched remote, latest river checkpoint fa5e3a7, same map on disk. UE5.8 editor installed, RTX 5070. Private vault restore halted on existing edits to unrelated cinematic assets. Do not change them. RiverArt has its own complete public LFS source set.
- Acceptance: preserve 615 anchors, 12 wall and 14 ford probes, compare ground, bridge and roofs to art, inspect reverse views and animation, cold-load level at 4K. Separate art, route and performance verdicts. Travel and multiplayer code outside this art project remain unchanged.
- PC: 4K native offscreen high-quality inspection, budget TBD. Phone: existing web game, no native mobile build or budget established.
- First review: foreground is empty in front of straight masonry, trees have stacked crown shapes, translucent surface misses the sky, brick and grass are uniform. Target a visible wet track on the west bank, dry-stone interlock, shallow gravel visible through glints, roof variation, brighter distant air and a broken ridge silhouette.

## 雨霁河村 · 验收记录

[九机位对比页](../qa/river-astra-20261214/compare.html)提供五组相同机位的滑杆对照。左侧为 Concept，右侧为 Astra。可直接查看[主视角原图](../qa/river-astra-20261214/bend.png)或[连续运镜](../qa/river-astra-20261214/river-4k.mp4)。

从仓库根目录执行下列命令，第一条打开 UE 编辑器，第二条进入默认游戏漫游模式。使用 UE 5.8.1 和本仓库 Git LFS 资源。原项目的启动地图保持不变。

```powershell
.\experiments\river-ue-art\Open-Astra.ps1
.\experiments\river-ue-art\Open-Astra.ps1 -Explore
```

在 World Outliner 搜索 `Astra_bend` 可找到主机位，另有 `Astra_eye`、`Astra_reverse`、`Astra_veranda`、`Astra_ford` 和 `Astra_village`。桥板、山林、建筑、溪床、石块和断岸都在同一个三维世界中。天空采用旋转的环境立方体贴图。用户的设定图仅用于审查，没有投射到几何表面或拼入画面。

### 根据实拍反复修改的内容

1. 以 3:2 画幅定位深色架空木屋、黄墙、过水桥、近岸石块和山口。保留原布局和碰撞，独立保存为 `/Game/RiverAstra/L_RiverVillage_Astra`。泥土、砾石、路径积水和草甸共享世界坐标。增加 7,617 片小石、8,535 丛草与莎草。
2. 增加灰瓦、陶瓦、木屋檐廊、架空支撑、门窗过梁、剥落的灰泥和外围十栋小屋。十段石墙按层面咬合，有压顶、楔石和靠脚石。254 处大块河石采用立体岩体网格。
3. 河水采用 UE Single Layer Water，流向随河弯变化。水面位移、法线、吸收、反射、折射、泡沫和水滴共同作用。六段冲刷断岸有 407 条根须。水流使用预计算局部流向和时变着色器，未进行完整流体力学模拟。
4. 按山脊三角形布置 5,605 个远景林冠实例。日光、天空光、冷色补光、Lumen、虚拟阴影和 60 个局部雾体共同形成光照层次。棕榈、芭蕉与草采用时变顶点位移。Poly Haven [天空 HDR](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) 为 8K 源文件，导入上限 4096。[木板](https://polyhaven.com/a/weathered_brown_planks)使用仓库已有贴图。两项均为 CC0。其他复用资源沿用原项目来源记录。
5. F 轮评审后移开遮挡木屋的树干，补过梁、打散白沫、调整远屋朝向。I 轮独立运行发现山体回退到默认材质，在新关卡内改绑 16 个山体实例。J 轮反向机位发现四段旧墙，K 轮统一替换，增加石面地衣、岸根变化和植被风动。

[四位专家的三轮评审](../qa/river-astra-20261214/reviews.json)由本次指定的 GPT-6.3 Astra persistent 子任务完成。记录调度器请求与返回结果。上游计费、主会话模型未经核验。地域风貌为艺术判断，未对具体村落或年代做史实鉴定。

### 验收边界

- [制作清单](../qa/river-astra-20261214/author.json)中子步骤在统一保存之前返回。持久化以[安装哈希](../qa/river-astra-20261214/installed.json)与[冷启动读回](../qa/river-astra-20261214/cold.json)为准。安装时逐一比对 233 个原资源。54 个新资源在安装、运镜、冷启动、游戏模式和碰撞复查时哈希一致。
- [技术检查](../qa/river-astra-20261214/results.json)确认 615 个布局锚点的变换和碰撞摘要未变，12 个墙体点、14 个浅滩点、40 块桥板中心均命中。单线从板缝射到河床时相邻高度差最大达 58.66 厘米。另用半径 32 厘米、半高 88 厘米的[竖直胶囊](../qa/river-astra-20261214/capsule.json)在可见性通道检测。每隔 25 厘米采样，291 点有支撑，抬高 6 厘米检测的 288 段无侧阻，桥面最大相邻高差 2.8 厘米。
- UE GameModeBase 离屏运行 18 秒，正常退出。RTX 5070 按 1600 × 900 静止取样，跳过 60 帧后的 160 帧中位帧时 8.70 毫秒，P95 为 9.80 毫秒。不能推断 4K 实时帧率。编辑器启动与原图基准均有 13 条相同的自动化测试条件日志。新版 MapCheck 汇总零错误、零警告，独立运行不再报告原山体 Nanite 标记缺失。
- [静帧校验值](../qa/river-astra-20261214/stills.json)对应本机 `.local/astra-kcold/` 八张高清原图。仓库收录 4096 × 2730 主视角和 14 张原生 1536 × 1024 对比素材。交付 PNG 保留原始区块至合法 IEND。未做二次调色。
- 镜头从河湾上方下降 4.28 米，水平视场角从 85 度收至 74 度。最后定机观察水面。216 帧均做了解码和像素抽样检查，视觉抽查第 0、46、95、123、169、215 帧。没有逐帧人工审片。
- 美术有条件通过。反向山坡林冠偏软，近景石棱偏利，断墙轮廓仍偏规整，裸根分叉不足。下一步优先细化坡面成片树冠，再重塑断墙与近岸根系，按同机位复测。未验证实际输入、人物行走、完整对战、打包和移动端。没有修改或发布网页版本。既有私有资源库含其他任务中的未提交改动，本次保留原状。

### 复验

从仓库根目录依次运行，输出目录必须全新。无需重新生成关卡。

```powershell
.\ue\Render-NeonOffscreen.ps1 -View RiverAstra -RiverPass Verify -OutputDirectory "$PWD\.local\astra-recheck"
.\ue\Render-NeonOffscreen.ps1 -View RiverAstra -RiverPass Play -OutputDirectory "$PWD\.local\astra-replay"
.\ue\Render-NeonOffscreen.ps1 -View RiverAstra -RiverPass Motion -Frames 216 -OutputDirectory "$PWD\.local\astra-retake"
python experiments/river-ue-art/native/astra/encode_flythrough.py .local/astra-retake .local/astra-retake/river-4k.mp4
```

Build 需要 Node、原项目 LFS 和放在 `.local/concept-input/` 的[天空源文件](https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/8k/kloofendal_48d_partly_cloudy_puresky_8k.hdr)，由 `astra_light.py` 核对 SHA-256。Build 在副本生成，Compare 读取旧关卡。编码使用 PyAV 和 NumPy。安装器仅允许安装到不存在的目录，保护已修改的关卡。

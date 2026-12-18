# 霓虹清道夫 · 2046 旧金山海滨

解压后先打开 index.html。拖动地图下的时间轴可以查看所在街道，也能分别调整四段节奏。Preview.mp4 是 16 秒的无声骑手机位摘录，取自 Blender 的第 159–308、1354–1473、3915–4004、7081–7200 帧。画面为 960 × 540、30 fps 的低样本 Cycles 预演。

直接打开 SF2046.blend 即可检查完整路线。工程以米为单位，已打包所用的五张环境与表面贴图。默认 RIDE 相机有 7,494 帧，30 fps，按空格可播放。镜头从右车道汇入口开始。静帧相机在 06 CAMERAS 集合内。Concept.png 与 Chase.png 是以实渲构图为依据另绘的目标图。Hyde、Garage、Aerial、Slope、Pier、Quay 六张 PNG 来自三维场景，分辨率均为 1920 × 1080。

## 行动和路线

林夏曾迟到一秒。她从修车院出来时，妹妹的信标重新亮起。坡顶能看见海面光柱，真正的出口却藏在右转的横街。海滨的三盏红灯属于携带信号的无人机。玩家必须在追紧目标与留出避障距离之间做决定。这是本轮的关卡提案。

| 相机时间 | 实际路段 | 设计用途 |
| --- | --- | --- |
| 0–5.6 秒 | Hyde 汇入口至第 100 米 | 先让玩家熟悉倾斜和制动 |
| 5.6–47.0 秒 | Hyde 下坡 | 借缆车遮挡避开首轮扫描 |
| 47.0–102.9 秒 | North Point | 让敌人从横街交替出场 |
| 102.9–124.6 秒 | Powell | 停火重整，预告连续转弯 |
| 124.6–240.1 秒 | The Embarcadero | 三波各约 30 秒，两次各约 10 秒空档，余下时间切入战斗 |
| 240.1–249.8 秒 | Don Chee Way 前 | 停火，按信标选择救援方向 |

街道中心线从 Greenwich 起算 3,931.8 米。车库汇入在第 42 米，之后的设计里程为 3,889.8 米。骑手向右偏置 3.42 米，弯道圆顺后实际走 3,802.0 米。最急的路口与原折线有约 20 米偏移。图上匀速对照采用 36、48、32、72 km/h，动画另算进出弯速度。主线按单程设计，允许将来按转向口重试。复用住宅、仓库和道路组件即可，绕圈会让同一座钟楼反复出现，削弱到达的紧迫感。

## 已做和未做

- 真实街网、高程与岸线限定了街道骨架。修车院在下坡右侧，车库退后约 12 米，出口宽约 6 米，车库大门与出口横向错开约 4 米。可在院内调整方向，从右车道下坡，避开中间缆车轨道。镜头没有演出院内起步。
- 住宅凸窗、三处门架转弯、林夏的停放摩托、缆车、滨海棚架、恶魔岛、渡轮大楼、硅晶与母舰均为程序化美术模型。静态场景保留 4,441 组历史建筑轮廓作为远景。局部建筑、街宽、地面补形、夕照方向和战后科技经过设计。坡顶北视正前方为恶魔岛方向。
- 骑行相机和海滨红灯无人机具有关键帧。跟踪目标自第 3835 帧出现，接近、横切后飞向钟楼。其他巡逻机及缆车为场景道具。没有接入可操作角色、物理摩托、武器、动态碰撞或游戏判定。目标图中更密集的街道破损、海雾、人物和水花尚待制作。
- ride-clearance.txt 为静态几何射线检查。沿骑手相机轨迹每半米探测中央及左右 0.75 米。检查仅覆盖这三条采样带和指定高度，不能替代动态接触或全线游戏测试。

## 数据归属

街道取自 [DataSF Streets](https://data.sfgov.org/d/3psu-pn9h)，楼体依据 [DataSF 历史建筑轮廓](https://data.sfgov.org/d/ynuv-fyni)，岸线来自 [DataSF Shoreline](https://data.sfgov.org/d/txuc-3kzm)。坡高来自 [USGS EPQS](https://epqs.nationalmap.gov/) 的 33 个查询点，地表参考 [Mapzen Terrain Tiles on AWS](https://registry.opendata.aws/terrain-tiles/) 第 13 级 Terrarium 数据。缆车参考 [SFMTA Powell/Hyde](https://www.sfmta.com/routes/powellhyde-cable-car)，岛屿参考 [NPS Alcatraz](https://www.nps.gov/alca/index.htm)。城市未来状态是虚构推演，不供导航。

雨后路面、石材和天空使用 Poly Haven 的 CC0 素材 [Worn Asphalt](https://polyhaven.com/a/worn_asphalt)、[Concrete Pavement 02](https://polyhaven.com/a/concrete_pavement_02) 和 [Belfast Sunset Pure Sky](https://polyhaven.com/a/belfast_sunset_puresky)。天空仅用于布光与环境贴图。

## 离线复现

在解压目录执行下列命令。Blender 5.3 含所需 NumPy。普通 Python 另需 numpy，视频导出还需要 imageio-ffmpeg 和 opencv-python。仓库内脚本路径为 tools/sf2046，工作目录为 .local/sf2046。包内已包含处理后的数据，重建不需要查询在线服务。

~~~powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.3/blender.exe'
& $blender -b --factory-startup --python-exit-code 1 -P scripts/build.py -- . save
& $blender -b SF2046.blend --python-exit-code 1 -P scripts/check.py -- .
& $blender -b SF2046.blend --python-exit-code 1 -P scripts/render.py -- still
& $blender -b SF2046.blend --python-exit-code 1 -P scripts/render.py -- film
python scripts/brief.py .
~~~

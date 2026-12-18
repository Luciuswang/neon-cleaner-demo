"""Build a portable location guide and vector plans from the Blender scout manifest."""

from pathlib import Path
import math, json, sys, zipfile, shutil

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
if not (root / "layout.json").is_file() and len(sys.argv) == 1:
    root = Path(__file__).resolve().parents[2] / ".local/sf-sideyard"
j = json.loads((root / "layout.json").read_text())
photos = ["A-Garage.png", "B-Descent.png", "C-Tide.png", "D-Facades.png", "E-Beacon.png", "F-Aerial.png"]
blocks = [f"Block-{i}.png" for i in "ABCF"]
ink = "#e4ebea"
mist = "#9aafb8"
aqua = "#72dece"
gold = "#fbc277"
pink = "#ff779c"
dark = "#0d1922"
s = [
    """<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1060" viewBox="0 0 1600 1060" role="img" aria-label="维修院出车路线与坡道俯视图">
<defs><pattern id="grid" width="36" height="36" patternUnits="userSpaceOnUse"><path d="M36 0H0V36" fill="none" stroke="#20313c" stroke-width="1"/></pattern></defs>
<rect width="1600" height="1060" fill="#0d1922"/><rect width="1600" height="1060" fill="url(#grid)"/>
<g font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif">"""
]


def tag(t, **a):
    return "<" + t + " " + " ".join(f'{k.replace("_","-")}="{v}"' for k, v in a.items())


def txt(x, y, z, size=18, c=ink, align="start", weight=400):
    s.append(
        tag("text", x=x, y=y, fill=c, font_size=size, text_anchor=align, font_weight=weight)
        + ">"
        + str(z)
        + "</text>"
    )


def line(x, y, u, v, c=mist, w=1, dash=""):
    s.append(
        tag("line", x1=x, y1=y, x2=u, y2=v, stroke=c, stroke_width=w, stroke_dasharray=dash or "none") + "/>"
    )


def rect(x, y, w, h, f, stroke="none"):
    s.append(tag("rect", x=x, y=y, width=w, height=h, fill=f, stroke=stroke) + "/>")


def poly(p, f, stroke="none"):
    s.append(tag("polygon", points=" ".join(f"{x},{y}" for x, y in p), fill=f, stroke=stroke) + "/>")


def circle(x, y, r, f):
    s.append(tag("circle", cx=x, cy=y, r=r, fill=f) + "/>")


def measure(x, u, y, t):
    line(x, y, u, y)
    for p in [x, u]:
        line(p, y - 6, p, y + 6)
    txt((x + u) / 2, y - 10, t, 16, ink, "middle")


txt(60, 63, "潮线以上", 36, ink, weight=700)
txt(253, 61, "坡街修车库    /    出车路线", 22, mist)
txt(1530, 58, "NEON CLEANER    /    SF 02     +     m", 17, aqua, "end", 700)
line(60, 92, 1540, 92, "#48606a")
txt(60, 134, "01    局部俯视", 23, aqua, weight=700)
txt(1005, 134, "←   +Y  下坡向海      ·      +X  向上      ·      每格 2 m", 16, mist, "end")
u = 18
X = lambda y: 530 - y * u
Y = lambda x: 823 - x * u


# Coordinates share the same street orientation as the oblique aerial.
def footprint(x0, x1, y0, y1, fill, edge="none"):
    rect(X(y1), Y(x1), (y1 - y0) * u, (x1 - x0) * u, fill, edge)


for h in j["houses"]:
    y = h["y"]
    a, b = max(-26, y - 3.75), min(26, y + 3.75)
    if b <= a:
        continue
    pos = h["x"] > 0
    footprint(8 if pos else -10.5, 18 if pos else -8, a, b, "#2b404b", "#637882")
    if b - a > 3:
        footprint(8 if pos else -9, 9 if pos else -8, a + 0.8, b - 0.8, "#627b83")
footprint(-8, 8, -26, 26, "#414e54")
footprint(-5.5, 5.5, -26, 26, "#202e37")
for v in [-0.7575, 0.7575]:
    line(X(26), Y(v), X(-26), Y(v), "#9aafb8", 3)
for v in [-5.5, 5.5]:
    line(X(26), Y(v), X(-26), Y(v), "#889e9f")
footprint(8, 20, -13, 5, "#304247")
footprint(5.5, 14, -3, 3, "#36585b")
footprint(20, 36, -13, 5, "#1e343e", aqua)
for v in (5, -13):
    line(X(v), Y(20), X(v), Y(8), mist, 4)
for a, b in [(-13, -3), (3, 5)]:
    line(X(a), Y(8), X(b), Y(8), gold, 4)
for v in [-3, 3]:
    circle(X(v), Y(8), 6, gold)
    line(X(v), Y(5.5), X(v), Y(14), gold, 1.5, "5,4")
line(X(2), Y(20), X(-10), Y(20), pink, 6)
for x, y, z in j["yard"]["parking"]:
    footprint(x - 2.4, x + 2.4, y - 1.43, y + 1.43, "#384a52", mist)
    line(X(y - 0.9), Y(19.05), X(y + 0.9), Y(19.05), gold, 4)
    txt(X(y), Y(16.65), "P", 20, mist, "middle", 700)
for n in range(15):
    line(X(-12.4), Y(23.7 + 0.4 * n), X(-10.9), Y(23.7 + 0.4 * n), mist, 2)
for n in range(3):
    footprint(21.5 + n * 3, 24.3 + n * 3, 2.6, 4.3, "#526976")
txt(X(-4), Y(32), "林夏的修车库", 22, ink, "middle", 700)
txt(X(-4), Y(30), "18 × 16 m    /    地坪 +18 m", 16, mist, "middle")
measure(X(5), X(-13), Y(36) - 15, "18 m")
txt(X(-7), Y(21), "库门 12 m", 16, pink, "middle", 700)
txt(X(-8), Y(11.9), "维修前院", 18, ink, "middle")
txt(X(-8), Y(10.1), "进深 12 m", 15, mist, "middle")
txt(X(15), Y(13), "沿 街 住 宅", 18, mist, "middle")
txt(X(-19.5), Y(13), "沿 街 住 宅", 18, mist, "middle")
txt(X(17), Y(6.42), "连续人行道    /    2.5 m", 16, ink, "middle")
txt(X(-17), Y(6.42), "院门净宽 6 m", 16, gold, "middle")
line(X(-13), Y(6.75), X(-3.5), Y(6.75), gold)
txt(X(-18), Y(2.53), "下坡方向    ←", 19, ink, "middle")
txt(X(-18), Y(-3.4), "→    上坡方向", 19, ink, "middle")
txt(X(16), Y(-3.4), "双轨沿主街贯通", 17, mist, "middle")
txt(X(16), Y(-7.06), "连续人行道    /    2.5 m", 16, ink, "middle")
path = j["departure"]["centerline"]
s.append(
    tag(
        "polyline",
        points=" ".join(f"{X(y)},{Y(x)}" for x, y, z in path),
        stroke=aqua,
        stroke_width=6,
        fill="none",
    )
    + "/>"
)
circle(X(-1), Y(24), 8, aqua)
txt(X(-2.3), Y(24) + 5, "摩托", 17, aqua)
for x, y in [(18, -0.35), (10, 0)]:
    poly([(X(y), Y(x) + 9), (X(y) - 9, Y(x) - 8), (X(y) + 9, Y(x) - 8)], aqua)
for y in [8, 20]:
    poly([(X(y) - 9, Y(3)), (X(y) + 8, Y(3) - 9), (X(y) + 8, Y(3) + 9)], aqua)
txt(X(13), Y(3) - 14, "右转入下坡车道", 16, aqua, "middle")
line(1040, 115, 1040, 1012, "#425660")
txt(1080, 144, "02    出车次序", 23, aqua, weight=700)
for idx, (label, hint) in enumerate(
    [
        ("移出库门", "两处停车位留在行车线左侧。"),
        ("通过前院", "院门比库门中心向下坡侧错开 4 m。"),
        ("过人行道", "先减速让行，由降平的路缘进入街道。"),
        ("右转下坡", "以 4.5 m 为试排半径，不横跨轨道。"),
    ]
):
    y = 206 + idx * 89
    txt(1080, y, "0" + str(idx + 1), 18, gold)
    txt(1133, y, label, 21, ink, weight=700)
    txt(1133, y + 35, hint, 17, mist)
line(1080, 558, 1535, 558, "#425660")
txt(1080, 615, "03    通向海湾", 23, aqua, weight=700)
txt(1080, 665, "从院门中心线 Y = 0 起算", 17, ink)
txt(1080, 707, "主街向海延伸 144 m，下降 18 m。", 17, ink)
txt(1080, 748, "门前接坡长 6 m，顺接 12.5% 纵坡。", 17, ink)
txt(1080, 788, "机位 F 位于街道对侧上空。", 17, ink)
txt(1080, 870, "平面比例尺", 16, mist)
for i in range(4):
    rect(1080 + i * 45, 899, 45, 9, ink if i % 2 == 0 else "#56737d")
for i in range(3):
    txt(1080 + i * 90, 935, str(i * 5) + " m", 15, mist)
txt(1080, 989, "绿色曲线为低速出车预演中心线。", 16, aqua)
s.append("</g></svg>")
(root / "Plan.svg").write_text("\n".join(s), encoding="utf8")
views = [
    (
        "隔街亮着灯",
        "01  /  车库",
        "18 × 16 m 的修车库，机车占右侧，左侧留出上夹层的钢梯。门洞宽 12 m、高 5.5 m，库门朝向维修前院和对街住宅，院门在画面右侧。积水只在低处聚集，左侧日光穿过踏步，右边的玫红灯照到氧气瓶上的红绳。",
        "先固定门框、钢梯、操作台和摩托。用 1.70 m 人物检查净空，再补格栅、线缆、压力表、茶壶和一盆活着的绿植。",
    ),
    (
        "一直下坡，直到海水",
        "02  /  坡街",
        "从院门中心线到水线，水平距离 144 m，下降 18 m。幸存者拆下旧电线里的红色编织绳，沿能走的街口打结。右手边有一户没拉窗帘，台灯还亮着。",
        "路基 16 m，车行道 11 m，人行道各 2.5 m。路中保留一对 1.435 m 轨距的旧轨。用窗框重复建立节奏，再用侵入屋面的黑晶打断它。",
    ),
    (
        "水线以外，有人回信",
        "03  /  海湾",
        "左侧电车倾斜，右侧灯标亮起。林夏认出灯上的绳结，那是她过去教妹妹打的。她刚准备下水，断桥上空的光束也跟着灯标闪了三下。",
        "电车中心在左侧 X −4、Y 154。灯标移到右侧人行道 X 6.15、Y 157.5，避开远处光束。按现实尺度制作，远景靠灯光反差和反射提升可读性。",
    ),
]
views.append(
    (
        "坡街旁的维修院",
        "F  /  鸟瞰",
        "车库位于下坡方向的右侧。旧轨沿主街穿过画面下半部。图中左边通往海湾，右边是上坡。",
        "库门与院门中心相差 4 m。用门柱、栏杆和铺装区分院子与人行道，保留 6 m 出口，先确认人行道和车道再右转下坡。",
    )
)
body = []
for i in [3, 0, 1, 2]:
    k = "ABCF"[i]
    photo = photos[5 if k == "F" else i]
    title, scene, story, build = views[i]
    cam = j["cameras"][k]
    eye = " / ".join(map(str, cam["eye"]))
    target = " / ".join(map(str, cam["target"]))
    body.append(f"""<section id="{k}"><small>{scene}　 ·　{cam['lens']} mm</small><h2>{title}</h2>
    <p>{story}</p>
    <div class="toolbar"><button class="active" data-src="{photo}" aria-pressed="true">电影概念图</button>
    <button data-src="{blocks[i]}" aria-pressed="false">Blender 灰模</button><a href="{photo}" target="_blank">打开原图 ↗</a></div>
    <img class="shot" src="{photo}" alt="{title}">
    <div class="grid"><div><small>建模要点</small><p>{build}</p></div><div><small>机位 {k}　·　时间轴第 {i+1} 帧</small>
    <p>位置　{eye} m<br>对准　{target} m<br>36 mm 传感器　·　16 ∶ 9</p></div></div></section>""")
page = (
    """<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>潮线以上 / 霓虹清道夫 · 坡街修车库</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#10191e;color:#f2ece0;font:17px/1.8 "Microsoft YaHei",sans-serif}
main,nav div{margin:auto;width:min(92%,1230px)}nav{position:sticky;top:0;z-index:5;background:#10191ef5;border-bottom:1px solid #38444a}
nav div,.toolbar{display:flex;gap:22px;align-items:center;overflow:auto;white-space:nowrap;padding:14px 0}
nav b{margin-right:auto;color:#ffbd82;letter-spacing:2px}a{color:#b7dad7;text-decoration:none;font-size:15px}a:hover{color:#ffcc90}
section,header{padding:42px 0 36px;scroll-margin-top:48px;border-bottom:1px solid #37464a}
h1,h2{font-weight:600;margin:6px 0 15px;line-height:1.3}h1{font-size:clamp(44px,7vw,82px);letter-spacing:.06em}
h2{font-size:clamp(26px,4vw,39px)}p{max-width:890px;margin:10px 0 22px;color:#c9d5d4}
small{letter-spacing:2px;color:#fbb67c;font-size:14px;font-weight:700}img{display:block;width:100%;height:auto}
.grid{display:grid;grid-template-columns:1.5fr 1fr;gap:5%;margin:24px 0 0}.toolbar{gap:8px}.toolbar a{margin-left:auto}
button{border:1px solid #57706e;cursor:pointer;color:#d1e4df;background:transparent;font:inherit;font-size:15px;padding:6px 15px;border-radius:3px}
.active{color:#10191e;background:#94e0ce;border-color:#94e0ce}footer{padding:32px 0;color:#a3b2b4}
@media(max-width:700px){.grid{display:block}nav div{gap:16px}body{font-size:16px}button{padding:6px 9px}}
</style><nav><div><b>霓虹清道夫</b><a href="#F">鸟瞰</a><a href="#A">车库</a><a href="#B">坡街</a><a href="#C">水线</a><a href="#plan">尺度图</a><a href="#assets">街屋与灯标</a></div></nav>
<main><header><small>NEON CLEANER　 /　SAN FRANCISCO　 /　02</small><h1>坡街修车库</h1>
<p>停火后的第一个雨季，旧金山有两张还在运行的网。人类用红绳标出可以通行的路，硅基生命沿废弃电网长出黑色晶体。今晚，两张网在坡底同时传来讯号。</p>
<p>侧院方案　·　林夏先出院门，右转后第一次看见断桥。四张概念图决定气氛，灰模和坐标决定可搭建的空间。两者的透视与物体比例仍有差异。</p></header>"""
    + "".join(body)
    + """
<section id="plan"><small>04　 /　空间关系</small><h2>从停车位到下坡车道</h2>
<p>库门中心为 (20, −4, 18)，院门中心为 (8, 0, 18)，沿 +Y 轴向海，+X 在画面右侧，Z 轴朝上。街道中心高程 Z = 18 − Y/8。水面 Z = 0。桥塔和悬体为摄影需要压缩了距离和尺度，街区为虚构设计。</p>
<a href="Plan.svg" target="_blank"><img src="Plan.svg" alt="前院出车平面图"></a>
<p><a href="Scout.blend">Blender 5.3 勘景文件 ↗</a>　 <a href="layout.json">米制坐标 ↗</a>　 <a href="Plan.svg">独立尺度图 ↗</a></p>
<p>时间轴第 1、2、3、4 帧依次切换 A、B、C、F。集合 03 是人物比例尺，12 是尺寸、视线与出车曲线，默认隐藏。14 是水面反光的示意几何，进入材质制作时关闭。图中各镜头为静态勘景，已检查路径下方路面，车辆动态接地、碰撞和成片材质待制作。</p></section>
<section id="assets"><small>05　 /　模块原画</small><h2>沿街的三种生活痕迹</h2>
<a href="D-Facades.png"><img src="D-Facades.png" alt="三种临街立面"></a>
<p>左侧为有人照料的木屋，中间是加装风机的临时住处，右侧建筑被斜向晶体切开。每间占地按 7.5 × 10 m 安排，单独拆分凸窗、门廊、檐口、消防铁梯、外露水管和侵蚀件。灰模为视线调整了各栋高度，立面图仅作造型参考。</p>
<h2>还在工作的灯</h2><a href="E-Beacon.png"><img src="E-Beacon.png" alt="灯标前侧及后侧结构参考"></a>
<p>灯标可拆上段高 1.60 m，法兰安装面 Z 1.02 m，灯顶 Z 2.62 m。按灯罩、黄铜笼、红布、抱箍、电池箱、线管、救生圈、底座拆件。灰模简化了配件。两张造型图的螺栓与管线可能不同，以左图为主，右图只补背面结构。</p>
<div class="grid"><div><small>材质与光线</small><p>人类修补的物件留有磨损边缘、氧化铜和手绑绳结。黑晶由多层薄片组成，沿裂隙露出铜色导体。车库用偏冷的天光做底，左侧斜阳照亮空气中的水汽，玫红只留在摩托和修车位。</p></div>
<div><small>第一次搭建</small><p>先做 A 的一跨钢架、楼梯、摩托和门外第一组街屋。测试 B 能否一眼看见桥口，C 能否分清两种信号，再扩建整条街。</p></div></div></section>
<footer>SF 02　 ·　环境概念 / 米制勘景　 ·　Blender 5.3</footer></main>
<script>document.querySelectorAll('button[data-src]').forEach(b=>b.onclick=()=>{
const card=b.closest('section');card.querySelector('img').src=b.dataset.src;
card.querySelector('a').href=b.dataset.src;card.querySelectorAll('button').forEach(c=>{
c.classList.toggle('active',c===b);c.setAttribute('aria-pressed',String(c===b))});});</script></html>"""
)
(root / "index.html").write_text(page, encoding="utf8")
import xml.etree.ElementTree as ET

ET.parse(root / "Plan.svg")
for f in ["build_sideyard.py", "sideyard_guide.py"]:
    if (Path(__file__).parent / f).resolve() != (root / f).resolve():
        shutil.copy2(Path(__file__).parent / f, root / f)
names = (
    photos
    + blocks
    + ["Scout.blend", "layout.json", "index.html", "Plan.svg", "build_sideyard.py", "sideyard_guide.py"]
)
with zipfile.ZipFile(root / "SF-Bay-02.zip", "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for f in names:
        zf.write(root / f, f)
with zipfile.ZipFile(root / "SF-Bay-02.zip") as zf:
    assert not zf.testzip()
    print("Bundle OK", len(zf.namelist()), "files")

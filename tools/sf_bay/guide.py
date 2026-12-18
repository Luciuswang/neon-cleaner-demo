"""Build a portable location guide and vector plans from the Blender scout manifest."""

from pathlib import Path
import math, json, sys, zipfile, shutil

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
if not (root / "layout.json").is_file() and len(sys.argv) == 1:
    root = Path(__file__).resolve().parents[2] / ".local/sf-bay"
j = json.loads((root / "layout.json").read_text())
photos = ["A-Garage.png", "B-Descent.png", "C-Tide.png", "D-Facades.png", "E-Beacon.png"]
blocks = [f"Block-{i}.png" for i in "ABC"]
ink = "#e4ebea"
mist = "#9aafb8"
aqua = "#72dece"
gold = "#fbc277"
pink = "#ff779c"
dark = "#0d1922"
s = [
    """<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1060" viewBox="0 0 1600 1060" role="img" aria-label="林夏车库到海湾的俯视与高程图">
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


txt(66, 64, "潮线以上", 37, ink, weight=700)
txt(268, 61, "旧金山湾    /    车库至水线    ·    空间放样", 22, mist)
txt(1530, 58, "NEON CLEANER    /    SF 01     +     m", 17, aqua, "end", 700)
line(66, 90, 1530, 90, "#48606a")
txt(66, 133, "01   俯视", 23, aqua, weight=700)
txt(240, 133, "+Y  向海  →       +X  街道右侧  ↓       每格 5 m", 17, mist)
txt(1530, 133, "水平距离    /    门槛 Y = 0", 17, mist, "end")
U = 7.2
X = lambda y: 220 + U * y
Y = lambda x: 340 + U * x
for h in j["houses"]:
    x, y = h["x"], h["y"]
    l = X(y - h["width"] / 2)
    rect(l, Y(x if x > 0 else x - h["depth"]), U * h["width"] - 1, U * h["depth"], "#425561", "#78909a")
    rect(l + 9, Y(x if x > 0 else x - 1.1), U * h["width"] - 19, 8, "#9eaaa9")
rect(X(0), Y(-8), X(181) - X(0), 16 * U, "#3d5058")
rect(X(0), Y(-5.5), X(181) - X(0), 11 * U, "#202e37")
for v in [-0.7575, 0.7575]:
    line(X(0), Y(v), X(177), Y(v), "#71838a", 1.6)
rect(X(144), 174, X(181) - X(144), 332, "#164154aa")
for i in range(7):
    line(X(147 + i % 3), 198 + i * 46, X(178), 198 + i * 46, "#245467", 2)
line(X(144), 168, X(144), 515, aqua, 2, "7,6")
rect(X(-16), Y(-9), 16 * U, 18 * U, "#253c46", aqua)
line(X(0), Y(-6), X(0), Y(6), dark, 3)
for v in range(14):
    line(X(-12 + 0.42 * v), Y(-8.4), X(-12 + 0.42 * v), Y(-7), "#98c4c5", 1.8)
rect(X(-10), Y(7), 9 * U, 1.7 * U, "#74949c")
circle(X(-4), Y(3), 5, pink)
txt(160, 222, "林夏车库", 17, ink, "middle")
txt(160, 245, "18 × 16", 16, mist, "middle")
measure(X(0), X(144), 185, "144 m   /   落差 18 m")
txt(X(154), 212, "左侧 · 电车", 16, ink, "middle")
line(X(154), 224, X(154), Y(-4) - 13)
rect(X(150), Y(-4) - 9, 8 * U, 18, "#b65e4a", "#ffc39e")
circle(X(157.5), Y(6.15), 8, gold)
line(X(157.5), Y(6.15) + 10, X(157.5), 463, gold)
txt(X(157.5), 486, "右侧 · 灯标", 16, gold, "middle")
for i, k in enumerate("ABC"):
    c = j["cameras"][k]
    x, y, _ = c["eye"]
    a, b = X(y), Y(x)
    reach = [69, 205, 160][i]
    half = reach * 18 / c["lens"]
    shift = reach * (c["target"][0] - x) / (c["target"][1] - y)
    poly([(a, b), (a + reach, b + shift - half), (a + reach, b + shift + half)], "#65ddcd29", aqua)
    line(a, b + 10, a, 485, aqua, 1, "3,4")
    circle(a, b, 11, aqua)
    txt(a, b + 5, k, 15, dark, "middle", 700)
    txt(a, 507, f'{k}  /  {c["lens"]} mm', 16, aqua, "middle", 700)
txt(
    737,
    508,
    "沿街开间 7.5 m     ·     路基 16 m     ·     车道 11 m     ·     双侧人行道各 2.5 m",
    16,
    mist,
    "middle",
)
line(66, 546, 1530, 546, "#48606a")
txt(66, 594, "02   纵剖", 23, aqua, weight=700)
txt(240, 594, "垂直放大 1.5 倍     /     Z = 0 m 为静水面", 17, mist)
txt(1530, 594, "坡度 12.5%    ·    每前进 8 m 下降 1 m", 17, ink, "end")
Z = lambda z: 884 - z * 10.8
rect(X(-16), Z(24.4), 16 * U, 6.4 * 10.8, "#253c46", aqua)
poly([(X(-16), Z(18)), (X(0), Z(18)), (X(181), Z(18 - 181 / 8)), (X(181), 948), (X(-16), 948)], "#293b45")
line(X(-16), Z(18), X(0), Z(18), ink, 2)
line(X(0), Z(18), X(181), Z(18 - 181 / 8), ink, 2)
poly([(X(144), 884), (X(181), 884), (X(181), Z(18 - 181 / 8))], "#246179")
line(X(-16), 884, X(181), 884, aqua, 1.5, "6,6")
for y in [0, 32, 64, 96, 128, 144, 157.5]:
    z = 18 - y / 8
    line(X(y), Z(z), X(y), 952, "#637d8b", 1, "3,4")
    txt(X(y), 977, f"{y}", 16, ink, "middle")
    if y <= 128:
        txt(X(y) + (79 if y == 0 else 16), Z(z) - 16, f"+{z:g} m", 16, ink)
txt(70, 977, "Y / m", 16, mist)
txt(X(157), 866, "水面  ±0", 16, aqua)
for k in "ABC":
    x, y, z = j["cameras"][k]["eye"]
    circle(X(y), Z(z), 6, aqua)
    txt(X(y), Z(z) - 19 if k != "B" else Z(z) - 49, k, 16, aqua, "middle", 700)
txt(695, 659, "对岸景片    /    Y 940 m", 18, gold)
txt(695, 692, "桥塔间距 390 m，高 145 m。为镜头压缩尺度。", 17, mist)
txt(1175, 659, "硅基悬体    /    Y 1450 m", 18, gold)
txt(1175, 692, "最高点 Z 269 m，光束落海。", 17, mist)
txt(66, 1030, "场景坐标按米给出。道路俯视按比例，机位扇形仅示方向与水平视角，远景不在近场图幅内。", 16, mist)
txt(1530, 1030, "01    /    BLOCKOUT", 16, aqua, "end")
s.append("</g></svg>")
(root / "Plan.svg").write_text("\n".join(s), encoding="utf8")
views = [
    (
        "车库里的最后一盏灯",
        "01  /  车库",
        "18 × 16 m 的修车库，机车占右侧，左侧留出上夹层的钢梯。门洞宽 12 m、高 5.5 m，中央留出发车通道。积水只在低处聚集，左侧日光穿过踏步，右边的玫红灯照到氧气瓶上的红绳。",
        "先固定门框、钢梯、操作台和摩托。用 1.70 m 人物检查净空，再补格栅、线缆、压力表、茶壶和一盆活着的绿植。",
    ),
    (
        "一直下坡，直到海水",
        "02  /  坡街",
        "从车库到水线，水平距离 144 m，下降 18 m。幸存者拆下旧电线里的红色编织绳，沿能走的街口打结。右手边有一户没拉窗帘，台灯还亮着。",
        "路基 16 m，车行道 11 m，人行道各 2.5 m。路中保留一对 1.435 m 轨距的旧轨。用窗框重复建立节奏，再用侵入屋面的黑晶打断它。",
    ),
    (
        "水线以外，有人回信",
        "03  /  海湾",
        "左侧电车倾斜，右侧灯标亮起。林夏认出灯上的绳结，那是她过去教妹妹打的。她刚准备下水，断桥上空的光束也跟着灯标闪了三下。",
        "电车中心在左侧 X −4、Y 154。灯标移到右侧人行道 X 6.15、Y 157.5，避开远处光束。按现实尺度制作，远景靠灯光反差和反射提升可读性。",
    ),
]
body = []
for i, k in enumerate("ABC"):
    title, scene, story, build = views[i]
    cam = j["cameras"][k]
    eye = " / ".join(map(str, cam["eye"]))
    target = " / ".join(map(str, cam["target"]))
    body.append(f"""<section id="{k}"><small>{scene}　 ·　{cam['lens']} mm</small><h2>{title}</h2>
    <p>{story}</p>
    <div class="toolbar"><button class="active" data-src="{photos[i]}" aria-pressed="true">电影概念图</button>
    <button data-src="{blocks[i]}" aria-pressed="false">Blender 灰模</button><a href="{photos[i]}" target="_blank">打开原图 ↗</a></div>
    <img class="shot" src="{photos[i]}" alt="{title}">
    <div class="grid"><div><small>建模要点</small><p>{build}</p></div><div><small>机位 {k}　·　时间轴第 {i+1} 帧</small>
    <p>位置　{eye} m<br>对准　{target} m<br>36 mm 传感器　·　16 ∶ 9</p></div></div></section>""")
page = (
    """<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>潮线以上 / 霓虹清道夫 · 旧金山湾</title>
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
</style><nav><div><b>霓虹清道夫</b><a href="#A">车库</a><a href="#B">坡街</a><a href="#C">水线</a><a href="#plan">尺度图</a><a href="#assets">街屋与灯标</a></div></nav>
<main><header><small>NEON CLEANER　 /　SAN FRANCISCO　 /　01</small><h1>潮线以上</h1>
<p>停火后的第一个雨季，旧金山有两张还在运行的网。人类用红绳标出可以通行的路，硅基生命沿废弃电网长出黑色晶体。今晚，两张网在坡底同时传来讯号。</p>
<p>第一组场景提案　·　雨后傍晚，太阳从画面左侧低角度照入。三张概念图决定气氛，灰模和坐标决定可搭建的空间。两者的透视与物体比例仍有差异。</p></header>"""
    + "".join(body)
    + """
<section id="plan"><small>04　 /　空间关系</small><h2>从坡顶到水线</h2>
<p>门槛中心为 (0, 0, 18)，沿 +Y 轴向海，+X 在画面右侧，Z 轴朝上。街道中心高程 Z = 18 − Y/8。水面 Z = 0。桥塔和悬体为摄影需要压缩了距离和尺度，街区为虚构设计。</p>
<a href="Plan.svg" target="_blank"><img src="Plan.svg" alt="俯视与纵向剖面"></a>
<p><a href="Scout.blend">Blender 5.3 勘景文件 ↗</a>　 <a href="layout.json">米制坐标 ↗</a>　 <a href="Plan.svg">独立尺度图 ↗</a></p>
<p>时间轴第 1、2、3 帧依次切换 A、B、C。集合 03 是人物比例尺，12 是尺寸及视线，默认隐藏。14 是水面反光的示意几何，进入材质制作时关闭。图中各镜头为静态勘景，尚未制作连续镜头或成片材质。</p></section>
<section id="assets"><small>05　 /　模块原画</small><h2>沿街的三种生活痕迹</h2>
<a href="D-Facades.png"><img src="D-Facades.png" alt="三种临街立面"></a>
<p>左侧为有人照料的木屋，中间是加装风机的临时住处，右侧建筑被斜向晶体切开。每间占地按 7.5 × 10 m 安排，单独拆分凸窗、门廊、檐口、消防铁梯、外露水管和侵蚀件。灰模为视线调整了各栋高度，立面图仅作造型参考。</p>
<h2>还在工作的灯</h2><a href="E-Beacon.png"><img src="E-Beacon.png" alt="灯标前侧及后侧结构参考"></a>
<p>灯标可拆上段高 1.60 m，法兰安装面 Z 1.02 m，灯顶 Z 2.62 m。按灯罩、黄铜笼、红布、抱箍、电池箱、线管、救生圈、底座拆件。灰模简化了配件。两张造型图的螺栓与管线可能不同，以左图为主，右图只补背面结构。</p>
<div class="grid"><div><small>材质与光线</small><p>人类修补的物件留有磨损边缘、氧化铜和手绑绳结。黑晶由多层薄片组成，沿裂隙露出铜色导体。车库用偏冷的天光做底，左侧斜阳照亮空气中的水汽，玫红只留在摩托和修车位。</p></div>
<div><small>第一次搭建</small><p>先做 A 的一跨钢架、楼梯、摩托和门外第一组街屋。测试 B 能否一眼看见桥口，C 能否分清两种信号，再扩建整条街。</p></div></div></section>
<footer>SF 01　 ·　环境概念 / 米制勘景　 ·　Blender 5.3</footer></main>
<script>document.querySelectorAll('button[data-src]').forEach(b=>b.onclick=()=>{
const card=b.closest('section');card.querySelector('img').src=b.dataset.src;
card.querySelector('a').href=b.dataset.src;card.querySelectorAll('button').forEach(c=>{
c.classList.toggle('active',c===b);c.setAttribute('aria-pressed',String(c===b))});});</script></html>"""
)
(root / "index.html").write_text(page, encoding="utf8")
import xml.etree.ElementTree as ET

ET.parse(root / "Plan.svg")
for f in ["build_scout.py", "guide.py"]:
    if (Path(__file__).parent / f).resolve() != (root / f).resolve():
        shutil.copy2(Path(__file__).parent / f, root / f)
names = (
    photos + blocks + ["Scout.blend", "layout.json", "index.html", "Plan.svg", "build_scout.py", "guide.py"]
)
with zipfile.ZipFile(root / "SF-Bay-01.zip", "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for f in names:
        zf.write(root / f, f)
with zipfile.ZipFile(root / "SF-Bay-01.zip") as zf:
    assert not zf.testzip()
    print("Bundle OK", len(zf.namelist()), "files")

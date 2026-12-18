"""Generate a self-contained route diagram and offline pacing study."""
import json
import math
from html import escape
from pathlib import Path
from sys import argv

COLORS = ['#ff8170', '#ffce77', '#abdd96', '#61e1de']
NOTES = ['42–100 m 熟悉操作。100–527 m 在缆车前遭遇首次拦截。',
         '527–1,256 m 利用横街组织交叉火力，给玩家留出变道空间。',
         '1,256–1,461 m 收枪通过连续弯，先让玩家看清下一个出口。',
         '1,461–3,732 m 海滨三波交战。最后 200 m 停火，追踪渡轮大楼方向的信标。']


def generate(folder):
    import numpy as np
    if __package__:
        from .ride import _motion
    else:
        from ride import _motion
    loc, _, stations = _motion(folder)
    assert len(stations)==7494 and np.all(np.diff(stations)>0)
    distance = np.linalg.norm(np.diff(loc,axis=0),axis=1).sum()
    data = json.loads((folder/'route.json').read_text(encoding='utf-8-sig'))
    points, legs = data['points'], data['legs']
    total = points[-1][3]
    assert len(legs) == 4 and abs(legs[-1]['end']-total)<1
    assert all(abs(a['end']-b['start'])<.1 for a,b in zip(legs,legs[1:]))
    legs[0]['start'] = 42
    angle = abs(float(data['rotation']))
    if angle < 1:
        angle = math.degrees(angle)
    xs,ys = zip(*[p[:2] for p in points])
    scale = min(870/(max(xs)-min(xs)),515/(max(ys)-min(ys)))

    def xy(p):
        return 100+(p[0]-min(xs))*scale,146+(max(ys)-p[1])*scale

    def span(a,b):
        def at(s):
            for p,q in zip(points,points[1:]):
                if p[3]<=s<=q[3] and q[3]>p[3]:
                    r = (s-p[3])/(q[3]-p[3])
                    return xy([x+r*(y-x) for x,y in zip(p,q)])
            return xy(points[-1 if s>0 else 0])
        return [at(a)]+[xy(p) for p in points if a<p[3]<b]+[at(b)]

    def line(path,color,width,dash='none'):
        d = ' '.join(f'{x:.2f},{y:.2f}' for x,y in path)
        return f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" stroke-dasharray="{dash}"/>'

    def label(x,y,msg,size=20,color='#eff7f3',anchor='start'):
        return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}">{escape(msg)}</text>'

    seconds = sum((l['end']-l['start'])*3.6/l['speed'] for l in legs)
    svg = ['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 810" font-family="Arial,Microsoft YaHei,sans-serif" role="img" aria-label="旧金山四段追逐路线及基准用时">
<defs><pattern id="grid" width="50" height="50" patternUnits="userSpaceOnUse"><path d="M50 0H0V50" stroke="#25343b" fill="none"/></pattern></defs>
<rect width="1100" height="810" fill="#0c1921"/><rect width="1100" height="810" fill="url(#grid)"/>''',
           label(52,59,'旧金山   /   海滨追逐路线',32),
           label(1048,56,f'{(total-42)/1000:.3f} km    ·    {seconds:.1f} s    /    1.00×',25,COLORS[-1],'end'),
           f'<g transform="translate(1013 153) rotate({angle})"><path fill="#f5eee1" d="M0 -26L-12 17L0 8L12 17Z"/>{label(0,-34,"N",18,"white","middle")}</g>',
           line(span(0,total),'#081116',16)]
    rows = []
    table = []
    for i,(l,c) in enumerate(zip(legs,COLORS)):
        a,b,speed = l['start'],l['end'],l['speed']
        m = b-a
        t = m*3.6/speed
        name = l['name']
        path = span(a,b)
        x,y = span((a+b)/2,b)[0]
        dx,dy = [(-41,8),(0,42),(-37,6),(35,-14)][i]
        sy = 493+45*i
        svg += [line(path,c,8),label(x+dx,y+dy,f'0{i+1}',22,c,'middle')]
        table += [label(66,sy,f'0{i+1}   {name}',21,c),
                label(394,sy,f'{m:.1f}',20,'white','end'),
                label(489,sy,f'{speed:g}',20,'white','end'),
                label(581,sy,f'{t:.1f}',20,'white','end')]
        rows.append(f'''<article style="--tone:{c}"><h3>0{i+1}　{escape(name)}</h3>
<p>{NOTES[i]}</p><b>{m:.1f} m</b>　<span id="v{i}"></span> km/h　<span id="t{i}"></span> 秒
<label style="display:block;margin-top:12px" for="rate{i}">路段倍率 <output id="ratio{i}"></output></label>
<input type="range" min="50" max="180" value="100" step="5" id="rate{i}"></article>''')
    ax,ay = data['alcatraz']
    svg += [line(span(0,42),'#697980',8),
            label(99,133,f'↑ 恶魔岛  {math.hypot(ax,ay)/1000:.2f} km',17,'#a9bec6'),
            label(125,325,'车库汇入  +42 m',18,COLORS[0])]
    for a,b in [(42,100),(total-200,total)]:
        svg.append(line(span(a,b),'#fff',4,'7 6'))
    for p,msg in [(points[0],'零点   Hyde × Greenwich'),(points[-1],'终点   Don Chee Way')]:
        x,y = xy(p)
        svg += [f'<circle cx="{x}" cy="{y}" r="9" stroke="white" stroke-width="4" fill="#10212a"/>',
                label(min(830,x+22),y+7,msg)]
    svg += ['<g transform="translate(9 0) scale(.78 1)"><rect x="45" y="400" width="560" height="262" rx="8" fill="#11252e"/>',
            label(66,448,'路段',18),label(394,448,'距离 m',18,'white','end'),
            label(489,448,'km/h',18,'white','end'),label(581,448,'秒',18,'white','end'),
            *table,'</g>',label(52,722,'白色虚线为引入与收尾　里程 42–100 m 及终点前 200 m',20),
            label(52,766,f'全线 {total:.1f} m，计时从车库汇入处开始。按三维里程匀速估算，仅用于关卡设计。',17,'#9ab6bf'),
            line([(1020-500*scale,747),(1020,747)],'white',4),
            label(1020,731,'500 m',18,'white','end'),'</svg>']
    diagram = ''.join(svg)
    (folder/'Route.svg').write_text(diagram,encoding='utf-8')
    gallery = ''.join(f'<a href="{f}.png" target="_blank"><img loading="lazy" src="{f}.png" alt="{s}"/>{s}</a>'
                      for f,s in [('Concept','海德街下坡 · 概念图'),('Chase','渡轮大楼追击 · 概念图'),('Hyde','海德街 · Blender 实渲'),
                                  ('Garage','林夏的车库 · Blender 实渲'),('Quay','海滨 · Blender 实渲'),
                                  ('Slope','坡道 · Blender 实渲'),('Pier','码头 · Blender 实渲'),
                                  ('Aerial','区域俯瞰 · Blender 实渲')])
    model = [{k:l[k] for k in ('name','start','end','speed')} for l in legs]
    page = HTML.replace('@model',json.dumps(model)).replace('@svg',diagram).replace('@rows',''.join(rows)).replace('@gallery',gallery)
    pts=np.array(points)
    track=np.column_stack((stations,100+(np.interp(stations,pts[:,3],pts[:,0])-min(xs))*scale,
                           146+(max(ys)-np.interp(stations,pts[:,3],pts[:,1]))*scale))
    timeline=[[s,round(x,3),round(y,3)] for s,x,y in track.tolist()]
    page=page.replace('@track',json.dumps(timeline,separators=(',',':'))).replace('@distance',f'{distance:,.1f}')
    (folder/'index.html').write_text(page,encoding='utf-8')

HTML = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>霓虹清道夫 · 海滨追逐 | 2046</title>
<style>
*{box-sizing:border-box}body{background:#081317;color:#eff7f3;font:16px/1.68 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums;margin:auto;max-width:1280px;padding:4vw}
h1{font-size:clamp(32px,5vw,66px);margin:12px 0;line-height:1.2}h2{margin:2em 0 .6em}h3{color:var(--tone);margin:0}header{border-top:2px solid #61e1de;padding-top:22px}
a,output,small{color:#61e1de}small{letter-spacing:3px}a{text-underline-offset:5px}p{color:#b4c9cf;margin:.6em 0 1em}
svg,img{width:100%;height:auto;display:block}svg{border-radius:12px;margin-top:24px;max-height:65vh}#player{background:#10212a;padding:14px;border-radius:10px}#player button{margin:0 12px 0 0;padding:8px 16px}#scrub{margin:12px 0}#phase{color:#ffce77}#counter{display:inline-block}article.active{outline:1px solid var(--tone)}img{margin-bottom:9px;background:#18272b}
section,aside{display:grid;grid-template-columns:1fr 1fr;gap:18px}aside a:nth-child(-n+2){grid-column:1/-1}video{width:100%;display:block;border-radius:10px;margin:12px 0 22px}
article,main{background:#11252e;padding:22px;border-left:3px solid var(--tone,#61e1de)}
main{margin-bottom:18px}input{width:100%;accent-color:#61e1de;cursor:pointer;margin:1.3em 0}output{float:right;font-weight:bold}
strong{font-size:clamp(23px,3vw,36px)}button{border:1px solid #527682;border-radius:4px;color:white;background:none;padding:6px 10px;cursor:pointer;margin-left:14px}
footer{border-top:1px solid #375058;margin-top:44px;padding:24px 0;font-size:14px}footer a{display:inline-block;margin-right:18px}
@media(max-width:690px){section,aside{grid-template-columns:1fr}article,main{padding:15px}}
</style>
<header><small>NEON CLEANER　 /　 SAN FRANCISCO　 2046</small>
<h1>从海德街到渡轮大楼</h1>
<p>林夏从山坡驶向海湾，穿过北角街和鲍威尔街，最后沿海滨抵达渡轮大楼附近的 Don Chee Way。主线单程结束。林夏上一次晚到了一秒，这一次，玩家能不能在信号熄灭前找到妹妹？</p></header>
@svg
<div id="player"><button id="play">播放</button><button id="rewind">回到起点</button><span id="counter"></span>
<input type="range" id="scrub" min="0" step="any" value="0" aria-label="相机时间轴">
<div id="phase"></div></div>
<a href="Route.svg" target="_blank">打开独立路线图 ↗</a>　图内表格为匀速基准，圆点按相机帧定位。
<h2>这一趟要跑多久？</h2>
<p>默认播放对应 Blender 的 7,494 帧相机动画，每秒 30 帧。圆点投影到街道中心线，计时段沿中心线长 3,889.8 米。相机沿平滑后的偏置车道行驶，实际轨迹长 @distance 米，入弯减速、出弯加速。调速后仅改变路线册的播放时间。</p>
<p>Greenwich 是里程零点，前 42 米保留在街区模型中。下方距离和用时从车库汇入主路时算起，至第 100 米还有 58 米可熟悉操控。</p><main><label for="speed">全线速度倍率</label><button id="reset">恢复基准</button><output id="factor" for="speed"></output>
<input type="range" id="speed" min="50" max="180" value="100" step="5">
<div aria-live="polite"><strong id="summary"></strong><p id="zones"></p></div>
<p>下方滑块与全线倍率相乘，显示调整后的相机用时。静态图采用分段匀速估算，未计加减速、避障、停留与重试。作为对照，144 米按 60 km/h 匀速通过只需 8.64 秒。</p></main>
<h2>交战节奏建议 · 尚未实装</h2>
<p>按图中基准速度估算，约 234 秒是包含转弯和停火的窗口，不代表持续开火。海滨段可安排三波，每波约 30 秒，两次间隔各 10 秒供换位和补给，余下时间过渡到信标追踪。</p>
<section>@rows</section>
<p>以上为分段节奏建议。建议在三个转向口设重试点，失败后只重跑最近一段。游戏规则尚未实装。</p>
<h2>路线预演与工程</h2>
<video id="film" controls playsinline preload="metadata" poster="Hyde.png" src="Preview.mp4"></video>
<a href="Preview.mp4">观看取样预演 ↗</a>　<a href="SF2046.blend" download>下载 Blender 场景 ↗</a>
<p>16 秒取样涵盖下坡、转入北角街、码头横切与渡轮大楼。骑手视角来自 Blender，红色尾灯标示追踪目标。没有实装操控与射击。完整相机动画请在工程中查看。</p>
<h2>沿途场景</h2><p>前两张展示美术方向，后六张均为 Blender 场景实渲。点图查看原尺寸。</p>
<aside>@gallery</aside>
<footer>资料来源　<a href="https://data.sfgov.org/d/3psu-pn9h">DataSF 街道中心线</a>
<a href="https://data.sfgov.org/d/ynuv-fyni">DataSF 历史建筑轮廓</a>
<a href="https://epqs.nationalmap.gov/">USGS 高程查询</a>
<a href="https://www.sfmta.com/routes/powellhyde-cable-car">SFMTA 缆车线路</a>
<p>地图上方沿海德街朝北偏西，箭头指向正北。里程按路线三维弧长计算。场景和交通规则为虚构设计，不供道路导航。外部资料链接需联网。</p></footer>
<script>
const legs=@model, track=@track, el=id=>document.getElementById(id), total=legs.at(-1).end;
const last=track.length-1, play=el('play'), scrub=el('scrub'), fmt=n=>n.toFixed(1);
const circle=document.createElementNS('http://www.w3.org/2000/svg','circle');
circle.setAttribute('fill','#ff3c63');circle.setAttribute('stroke','#fff');
circle.setAttribute('stroke-width',4);circle.setAttribute('r',12);
document.querySelector('svg').appendChild(circle);
const cards=document.querySelectorAll('article');
const clock=new Float64Array(track.length);
let current=0, handle=null, stamp=0;
function segment(s){return Math.min(3,legs.filter(l=>l.end<=s).length)}
function indexFor(t){
 let a=0,b=last;
 while(a<b){const m=Math.ceil((a+b)/2);if(clock[m]<=t+1e-8)a=m;else b=m-1}
 return a;
}
function draw(t){
 current=Math.min(clock[last],Math.max(0,t));scrub.value=current;
 const i=indexFor(current), [s,x,y]=track[i], part=segment(s);
 circle.setAttribute('cx',x);circle.setAttribute('cy',y);
 el('counter').textContent=fmt(current)+' / '+fmt(clock[last])+' 秒　·　第 '+(i+1)+' 帧';
 const cue=s<100?'熟悉操作':s<527?'缆车前拦截':s<1256?'横街交叉火力':s<1461?'收枪过弯':s<total-200?'海滨三波交战与间歇':'追踪信标';
 el('phase').textContent=legs[part].name+'　里程 '+fmt(s)+' m　·　设计建议 / '+cue;
 cards.forEach((card,j)=>card.classList.toggle('active',j===part));
}
function refresh(){
 const idx=indexFor(current), k=el('speed').value/100;
 const rates=legs.map((l,j)=>el('rate'+j).value/100*k);
 const time=(a,b)=>legs.reduce((v,l,j)=>v+Math.max(0,Math.min(b,l.end)-Math.max(a,l.start))*3.6/(rates[j]*l.speed),0);
 for(let i=1;i<=last;i++){
   const a=track[i-1][0], b=track[i][0];
   let dt=0;
   for(let j=0;j<4;j++)dt+=Math.max(0,Math.min(b,legs[j].end)-Math.max(a,legs[j].start))/(b-a)/rates[j];
   clock[i]=clock[i-1]+dt/30;
 }
 function at(s){
   const i=track.findIndex(p=>p[0]>=s);
   if(i<0)return clock[last];
   if(i===0)return 0;
   return clock[i-1]+(clock[i]-clock[i-1])*(s-track[i-1][0])/(track[i][0]-track[i-1][0]);
 }
 scrub.max=clock[last];
 el('factor').textContent=k.toFixed(2)+'×';
 el('summary').textContent=fmt(total-42)+' 米　相机 '+fmt(clock[last])+' 秒';
 el('zones').textContent='匀速估算 '+fmt(time(42,total))+' 秒　·　引入 '+fmt(time(42,100))+' 秒　·　交战窗口 '+fmt(time(100,total-200))+' 秒　·　收尾 '+fmt(time(total-200,total))+' 秒';
 legs.forEach((l,i)=>{
   el('ratio'+i).textContent=(rates[i]/k).toFixed(2)+'×';
   const duration=at(l.end)-at(l.start);
   el('v'+i).textContent='中心线均速 '+fmt((l.end-l.start)*3.6/duration);
   el('t'+i).textContent=fmt(duration);
 });
 draw(clock[idx]);stamp=performance.now();
}
function pause(){
 if(handle!==null)cancelAnimationFrame(handle);
 handle=null;play.textContent='播放';
}
function tick(now){
 draw(current+Math.max(0,now-stamp)/1000);stamp=now;
 if(current>=clock[last])pause();else handle=requestAnimationFrame(tick);
}
play.onclick=()=>{
 if(handle!==null){pause();return}
 if(current>=clock[last])draw(0);
 stamp=performance.now();play.textContent='暂停';handle=requestAnimationFrame(tick);
};
el('rewind').onclick=()=>{pause();draw(0)};
scrub.oninput=()=>{pause();draw(Number(scrub.value))};
const sliders=[el('speed'),...legs.map((l,i)=>el('rate'+i))];
sliders.forEach(control=>control.oninput=refresh);
el('reset').onclick=()=>{sliders.forEach(control=>control.value=100);refresh()};
refresh();
</script></html>"""

if __name__ == '__main__':
    generate(Path(argv[1]) if len(argv)>1 else Path(__file__).resolve().parents[2]/'.local/sf2046')

"""Rooted Z-up broadleaf with closed, smooth crown lobes. Gateway: concept1211-closed-crowns-author."""
import math
import random


def norm(v):
    s = math.sqrt(sum(c*c for c in v)) or 1.
    return tuple(c/s for c in v)


def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def move(p,*deltas):
    return tuple(p[i]+sum(d[i]*s for d,s in deltas) for i in range(3))


# Measured local source bounds (cm) of the four approved rooted pass-06 trees.
# Preserve every clearance radius, root and crown tip when the planner runs fresh.
ENVELOPES={
    1221:((-543.13674704712,453.190583103),(-419.6740969576092,536.6847485890403),957.1110470370247),
    1222:((-485.15859162777014,465.75633769752153),(-532.6029119269753,489.3743971187324),1054.6265751659812),
    1223:((-503.39693268690957,582.7403279341063),(-706.9625382231053,467.9953557260485),1121.7129715661863),
    1224:((-633.3666258888095,445.70101866578193),(-476.7468747779238,642.1102233968884),981.2629676929745)}


def shape(seed):
    """Centimetres, Z up; every leaf-mass surface is a closed, outward-wound shell."""
    r=random.Random(seed)
    verts,tris,uv,groups,tones=[],[],[],[],[]

    def vertex(p,t,v):
        # The native baker adds (3.2*t,5.4*t) to UV0: encode the bark/leaf
        # discriminator redundantly in final UV.x even if an importer drops COLOR_0.
        uv.append((t-3.2*t,v-5.4*t))
        verts.append(tuple(p)); tones.append(t)
        return len(verts)-1

    def tri(a,b,c,g):
        tris.append((a,b,c)); groups.append(g)

    def tube(path,k,flared=False):
        start=len(verts)
        ph=r.uniform(0,math.tau)
        for i,(p,rad) in enumerate(path):
            q0=path[max(i-1,0)][0]; q1=path[min(i+1,len(path)-1)][0]
            d=norm(move(q1,(q0,-1))); a=norm(cross((.31,.95,.07),d)); b=cross(d,a)
            for j in range(k):
                th=math.tau*j/k
                rr=rad*(1+(.26*math.sin(3*th+ph) if flared and i<2 else 0))
                v=move(p,(a,rr*math.cos(th)),(b,rr*math.sin(th)))
                vertex((v[0],v[1],0. if flared and i==0 else v[2]),0.,i*.2)
        for i in range(len(path)-1):
            for j in range(k):
                a=start+i*k+j; b=start+i*k+(j+1)%k
                tri(a,b,a+k,0); tri(b,b+k,a+k,0)

    def lobe(center,radii,yaw,tone,rings=7,segs=12,lump=.24,notch=.30):
        ph=[r.uniform(0,math.tau) for _ in range(3)]
        na=r.uniform(0,math.tau); ne=r.uniform(-.5,.7); sk=r.uniform(-.22,.22)
        nd=(math.cos(na)*math.cos(ne),math.sin(na)*math.cos(ne),math.sin(ne))
        cy,sy=math.cos(yaw),math.sin(yaw)
        def put(x,y,z,v):
            f=1+lump*(.50*math.sin(2.3*x+1.7*y+ph[0])+.35*math.sin(3.1*y-2.2*z+ph[1])
                      +.25*math.sin(4.3*z+2.9*x+ph[2]))
            f-=notch*math.exp(-5*(1-x*nd[0]-y*nd[1]-z*nd[2]))
            f=max(.42,f)*(1 if z>0 else 1-.36*z*z)
            lx=radii[0]*f*(x+sk*z); ly=radii[1]*f*y
            p=(center[0]+cy*lx-sy*ly,center[1]+sy*lx+cy*ly,center[2]+radii[2]*f*z)
            return vertex(p,max(.16,min(.96,tone+.22*z+.5*(f-1))),v)
        top=put(0,0,1,0.); ring=[]
        for i in range(1,rings):
            el=math.pi*i/rings
            ring.append([put(math.sin(el)*math.cos(math.tau*j/segs),
                             math.sin(el)*math.sin(math.tau*j/segs),math.cos(el),i/rings)
                         for j in range(segs)])
        bot=put(0,0,-1,1.)
        for j in range(segs):
            k=(j+1)%segs
            tri(top,ring[0][j],ring[0][k],1); tri(bot,ring[-1][k],ring[-1][j],1)
            for high,low in zip(ring,ring[1:]):
                tri(high[j],low[j],low[k],1); tri(high[j],low[k],high[k],1)

    h=r.uniform(950,1110); reach=r.uniform(415,550)
    lean=(r.uniform(-80,80),r.uniform(-55,55))
    stem=[]
    for z,rad in ((0,46),(45,34),(165,26),(.32*h,22),(.52*h,16),(.69*h,10),(.85*h,4)):
        w=0 if z<50 else 13
        stem.append(((lean[0]*(z/h)**1.5+r.uniform(-w,w),lean[1]*(z/h)**1.5+r.uniform(-w,w),z),rad))
    tube(stem,8,True)

    def at(z):
        for (p,_),(q,_) in zip(stem,stem[1:]):
            if z<=q[2]: break
        f=min(1,max(0,(z-p[2])/(q[2]-p[2])))
        return tuple(p[i]+f*(q[i]-p[i]) for i in range(3))

    a0=r.uniform(0,math.tau)
    ex,ey,n=((1.25,.80,5),(1.,1.,6),(.85,1.20,5),(1.12,.90,6))[seed%4]
    core=move(at(.69*h),((math.cos(a0),math.sin(a0),0),r.uniform(35,85)))
    lobe(core,(reach*.60*ex,reach*.50*ey,.27*h),a0,.50,10,16,.27,.34)
    cap=move(core,((math.cos(a0+2.),math.sin(a0+2.),0),reach*.22),((0,0,1),.17*h))
    lobe(cap,(reach*.34,reach*.28,.13*h),a0+1.,.66,7,12,.25,.20)
    for c in range(n):
        a=a0+.5+math.tau*.84*(c+r.uniform(-.25,.25))/n
        zf=r.uniform(.53,.80)
        cen=move(at(zf*h),((math.cos(a),math.sin(a),0),reach*r.uniform(.42,.64)*(1+.2*math.cos(a-a0))))
        root=at(zf*h-170); mid=tuple((root[i]+cen[i])*.5 for i in range(3))
        tube([(root,9),((mid[0],mid[1],mid[2]-24),6),(cen,3)],4)
        rad=reach*r.uniform(.27,.38); tone=.30+.75*(zf-.45)
        lobe(cen,(rad*1.2,rad*.9,rad*r.uniform(.60,.85)),a+r.uniform(-.5,.5),tone)
        for side in (-1,1):
            b=a+side*r.uniform(.35,.90); e=r.uniform(-.35,.60); tr=r.uniform(62,105)
            tc=move(cen,((math.cos(b)*math.cos(e),math.sin(b)*math.cos(e),math.sin(e)),rad*.85))
            lobe(tc,(tr*1.25,tr,tr*.75),b,tone+.06,5,8,.30,.25)
    if seed in ENVELOPES:
        xlim,ylim,ztop=ENVELOPES[seed]
        xs,ys,zs=zip(*verts)
        fx=(xlim[0]/min(xs),xlim[1]/max(xs)); fy=(ylim[0]/min(ys),ylim[1]/max(ys))
        fz=ztop/max(zs)
        verts=[(x*fx[x>=0],y*fy[y>=0],z*fz) for x,y,z in verts]
    return verts,tris,uv,groups,tones


NOISE=r"""struct ForestNoise {
float hash3(float3 p){p=frac(p*.3183099+.1);p*=17.;return frac(p.x*p.y*p.z*(p.x+p.y+p.z));}
float n(float3 x){float3 i=floor(x),f=frac(x);f=f*f*(3.-2.*f);
return lerp(lerp(lerp(hash3(i),hash3(i+float3(1,0,0)),f.x),
lerp(hash3(i+float3(0,1,0)),hash3(i+float3(1,1,0)),f.x),f.y),
lerp(lerp(hash3(i+float3(0,0,1)),hash3(i+float3(1,0,1)),f.x),
lerp(hash3(i+float3(0,1,1)),hash3(i+float3(1,1,1)),f.x),f.y),f.z);}}; ForestNoise q;
"""
CANOPY=NOISE+r"""
float t=saturate(T.x);
float a=q.n(W/170.),b=q.n(W/41.+7.3),c=q.n(W/13.+3.1),d=q.n(W/5.2+11.);
float leafy=1.-abs(2.*c-1.);
float s=saturate(t*.62+.18*a+.24*b+.20*leafy+.12*d-.24);
float3 leaf=lerp(float3(.007,.013,.006),float3(.058,.076,.031),s);
leaf=lerp(leaf,float3(.100,.128,.058),smoothstep(.62,.95,s)*(.45+.55*d));
leaf*=.55+.45*smoothstep(.18,.62,b*.6+c*.4);
return t<.08?float3(.042,.030,.020)*(.62+.70*b):leaf;"""
SLOPE=NOISE+r"""
float c=q.n(W/420.),d=q.n(W/96.+5.),e=q.n(W/31.+2.),f=q.n(W/11.+3.);
float tuft=1.-abs(2.*e-1.);
float m=smoothstep(.24,.80,.16*c+.34*d+.28*tuft+.22*f);
float3 col=lerp(float3(.008,.015,.007),float3(.050,.068,.029),m);
col=lerp(col,float3(.092,.120,.056),smoothstep(.60,.96,m*(.70+.30*f)));
return col*(.80+.26*d);"""
# Project the 3-D forest-height gradient onto the geometric tangent plane. This
# is a world normal, including on cliffs; no screen derivatives or UV projection.
SLOPE_NORMAL=NOISE+r"""
float3 p=W/95.+1.,r=W/27.+4.;float e=.1,k=.35,f=q.n(p)+.5*q.n(r);
float3 g=float3(q.n(p+float3(e,0,0))+.5*q.n(r+float3(k,0,0)),
q.n(p+float3(0,e,0))+.5*q.n(r+float3(0,k,0)),
q.n(p+float3(0,0,e))+.5*q.n(r+float3(0,0,k)))-f;
float3 n=normalize(Parameters.TangentToWorld[2]);
return normalize(n-(g-dot(g,n)*n)*2.2);"""

"""Astra village finish. Static, nonblocking mesh batches in the open copy only.
All dimensions in cm. No import-time UE calls or dependence on a local layout file.
"""
import hashlib
import math
import random

WORLD = '/Game/RiverAstra/L_RiverVillage_Astra'
ROOT = '/Game/RiverAstra/AV_Village'
TAG = 'AV_VillageFinish'
WOOD = (.104, .069, .045)
TEAK = (.063, .041, .028)
GREY = (.154, .119, .084)
CLAY = (.243, .079, .039)
IRON = (.038, .030, .024)
UP = (0, 0, 1)


def add(p, q):
    return tuple(a+b for a, b in zip(p, q))


def sub(p, q):
    return tuple(a-b for a, b in zip(p, q))


def mul(p, t):
    return tuple(a*t for a in p)


def cross(p, q):
    x, y, z = p
    a, b, c = q
    return y*c-z*b, z*a-x*c, x*b-y*a


def unit(p):
    return mul(p, 1/math.hypot(*p))


class Batch:
    """Clockwise faces, real dimensions in UV0, finish and fracture height in UV1."""
    def __init__(self, seed):
        self.r = random.Random(seed)
        self.v, self.n, self.tri, self.uv, self.id, self.rgb = [], [], [], [], [], []

    def face(self, pts, color, kind=0, crown=0):
        a, b, d = pts[0], pts[1], pts[-1]
        ab, ad = sub(b, a), sub(d, a)
        normal = unit(cross(ab, ad))
        off = len(self.v)
        w, h = math.hypot(*ab), math.hypot(*ad)
        self.uv.extend(((0, 0), (w, 0), (w, h), (0, h))[:len(pts)])
        self.v.extend(pts)
        self.n.extend([normal]*len(pts))
        self.id.extend([(kind, crown)]*len(pts))
        self.rgb.extend([color]*len(pts))
        for j in range(2, len(pts)):
            self.tri.extend((off, off+j, off+j-1))

    def beam(self, a, b, width, depth, col=WOOD, kind=0, sides=4, crown=0):
        axis = unit(sub(b, a))
        right = unit(cross(UP if abs(axis[2]) < .98 else (1, 0, 0), axis))
        top = cross(axis, right)
        ring = [(-1,-1),(1,-1),(1,1),(-1,1)] if sides == 4 else [
            (math.cos(i*math.tau/sides), math.sin(i*math.tau/sides)) for i in range(sides)]
        offsets = [add(mul(right, u*width/2), mul(top, v*depth/2)) for u,v in ring]
        lo, hi = ([add(p, k) for k in offsets] for p in (a,b))
        for i in range(sides):
            j = (i+1) % sides
            self.face((lo[i],lo[j],hi[j],hi[i]), col, kind, crown)
        for cap in (lo[::-1],hi):
            if sides == 4:
                self.face(cap, mul(col,.85), kind, crown)
            else:
                for i in range(2,sides):
                    self.face((cap[0],cap[i-1],cap[i]), mul(col,.83), kind, crown)


def fragment(m, centre, along_x, width, depth, height, col):
    """Fractured fired brick. Two opposing corners lost, sloping crown,
    bottom embedded in the mortar. Keep the footprint convex."""
    r = m.r
    x,y,z = centre
    a,b = (width/2,depth/2) if along_x else (depth/2,width/2)
    ring = [(-a,-b),(a-r.uniform(.13,.67)*a,-b),(a,-r.uniform(.27,.92)*b),
            (a,b),(-a+r.uniform(.22,.88)*a,b),(-a,r.uniform(.04,.79)*b)]
    angle = r.uniform(-.084,.084)
    sx, sy = r.uniform(-.33,.33),r.uniform(-.21,.21)
    base,top = [],[]
    for u,v in ring:
        du,dv = u-v*angle,v+u*angle
        base.append((x+du,y+dv,z-.7))
        h = height*(1+sx*u/a+sy*v/b)
        top.append((x+.94*du,y+.94*dv,z+h))
    for i in range(6):
        j = (i+1)%6
        m.face((base[i],base[j],top[j],top[i]),col,2)
    for j in range(2,6):
        m.face((top[0],top[j-1],top[j]),mul(col,1.09),2)


def walls(boxes):
    """Wrap individual intact piers and stair-stepped ruins. Never span a void."""
    m = Batch(613)
    r = m.r
    for label, (x,y,z), (dx,dy,dz) in sorted(boxes):
        idx = int(label.split('_')[1])
        ruin = 22 <= idx <= 40 or 63 <= idx <= 81
        along_x = dx > dy
        length, thick = (dx,dy) if along_x else (dy,dx)
        top = z+dz/2
        fractured = label.startswith('Broken_') or (ruin and top > 325)
        tone = (.384,.241,.092) if x < 0 else (.353,.219,.092)
        # Slight discrepancies in hand rendering break coplanar joins at returns.
        pad = r.uniform(4.45,5.15) if ruin else r.uniform(3.65,4.25)

        def pt(t, n, h):
            return (x+t,y+n,h) if along_x else (x+n,y+t,h)

        # Encase the old exposed faces and the two short reveals. The top only
        # carries a chipped course where the masonry actually terminates.
        h = dz + (r.uniform(.7,1.7) if fractured else .17)
        a = length/2+.27
        m.beam(pt(-a,0,z),pt(a,0,z),thick+pad*2,h,tone,1,
               crown=top if fractured else 1200)
        # Continuous hardwood lintel with real bearing on both jambs.
        if ruin and z-dz/2>125 and length>65:
            heel=z-dz/2+4.5
            m.beam(pt(-a-14,0,heel),pt(a+14,0,heel),thick+pad*2+3.,8.4,TEAK,0)
        if not fractured:
            continue
        count = max(1, round(length/21))
        for j in range(count):
            mid = length*((j+.5)/count-.5)
            w = length/count-r.uniform(.45,2)
            offset = r.uniform(-2.4,2.4)
            ht = r.uniform(2.1,9.5) + 6.2*(.5+.5*math.sin(idx+mid*.056))**2
            # Broken wythes partly buried in the remains of the lime bed.
            # Interrupt long stepped runs with patches of exposed aggregate.
            if r.random()<.33:
                fragment(m,pt(mid,offset,top),along_x,w*1.09,
                         thick+r.uniform(3,8),r.uniform(2.3,5.7),
                         r.choice(((.237,.191,.134),(.268,.213,.153),(.181,.113,.071))))
                continue
            for s in (-1,1):
                if r.random() < .23:
                    continue
                col = mul(r.choice(((.224,.093,.052),(.181,.082,.048),(.268,.154,.096))),r.uniform(.74,1.18))
                hh = top+ht+r.uniform(-.9,1.7)
                mid_n = s*(thick/4+1.7)+offset
                fragment(m,pt(mid+r.uniform(-1.5,1.5),mid_n,top),along_x,w*r.uniform(.56,1.04),
                         thick/2+r.uniform(1.6,4.5),hh-top,col)
            if r.random() < .42:
                s = 1 if r.random() < .5 else -1
                n = s*(thick/2+pad-.45)
                zz = top-r.uniform(4,13)
                m.beam(pt(mid-w*.45,n,zz),pt(mid+w*.41,n,zz+r.uniform(-1,1)),
                       4.6,5.9,mul(CLAY,r.uniform(.56,1.04)),2)
    return m


def roofs(cx):
    """Small fired pan tiles with raised seams, hanging lips and lapped ridge."""
    m = Batch(185+cx)
    r = m.r
    cy = -2300
    for s in (-1,1):
        for i in range(36):
            x = cx-396+22*i
            sway = r.uniform(-.85,.85)
            for row in range(12):
                t0 = row*33.5
                t1 = t0+36+r.uniform(-.9,.9)
                c = mul(r.choice((CLAY,(.255,.107,.055),(.213,.074,.04))),r.uniform(.7,1.23))
                def p(j,t,drop=0):
                    rise = (4.2,7.3,2.4,0,1.6)[j]
                    return (x+(0,3.8,7.5,15,24.2)[j]+sway*t/405,
                            cy+s*t,572-.64*t+rise+(t-t0)*.092+sway-drop)
                for j in range(4):
                    quad = (p(j,t0),p(j+1,t0),p(j+1,t1),p(j,t1))
                    m.face(quad[::s],c,2)
                    edge = (p(j,t1),p(j+1,t1),p(j+1,t1,4.5),p(j,t1,4.5))
                    m.face(edge[::s],mul(c,.69),2)
        y = cy+s*398
        m.beam((cx-397,y,305),(cx+397,y,305),10,18,TEAK)
        for i in range(13):
            x = cx-374+i*62
            m.beam((x,cy+s*325,343),(x,y+s*4,296),10,13,mul(WOOD,r.uniform(.68,1)))
        # Gable bargeboards on both ends, tied into the collar beam.
        for e in (-1,1):
            x = cx+e*389
            m.beam((x,cy,553),(x,cy+s*407,293),12,21,TEAK)
            m.beam((x,cy,335),(x,cy+s*346,335),13,14,TEAK)
            m.beam((x,cy+s*245,336),(x,cy+s*168,445),10,10,WOOD)
    for i in range(24):
        x = cx-400+i*33.33
        m.beam((x,cy,579),(x+35,cy,578),30,22,mul(CLAY,r.uniform(.61,.9)),2,8)
    # End walls in the original have a rectangular notch above the doorway.
    for s in (-1,1):
        for off in (-220,220):
            m.beam((cx+off-130,cy+s*350,310),(cx+off+130,cy+s*350,310),
                   35,40,(.317,.201,.081),1,crown=1200)
        m.beam((cx-117,cy+s*369,253),(cx+117,cy+s*369,253),13,14,TEAK)
        for e in (-1,1):
            x = cx+e*97
            m.beam((x,cy+s*369,0),(x,cy+s*369,249),11,13,WOOD)
            m.beam((x,cy+s*369,207),(x+e*43,cy+s*369,251),8,8,WOOD)
    if cx<0:
        gallery(m)
    return m


def gallery(m):
    """The original west upper room has deep open arches to +X. Stop the
    repaired render at the jambs, retaining the 125 cm arcade recess."""
    ochre = (.285,.164,.055)
    chalk = (.332,.284,.193)
    for s in (-1,1):
        y = -2300+250*s
        # Original apron steps from y=240 to 282 at 470 cm up, then to 266.
        m.beam((-1840,y,527),(-1380,y,527),6,116,ochre,1,crown=1200)
        m.beam((-1840,y,712),(-1505,y,712),6.5,225,ochre,1,crown=915)
        m.beam((-1849,y+8*s,592),(-1371,y+8*s,592),4,16, chalk,2)
        m.beam((-1852,y+8*s,831),(-1368,y+8*s,831),6,13,WOOD)
        # Bedded rafters extend just below the short upper roof.
        for i in range(10):
            x = -1830+49*i
            m.beam((x,y-11*s,822),(x,y+23*s,818),9,11,TEAK)
    # A closed pair of hinged timber shutters on the previously blank north
    # wall. A projecting drip hood and worn stone sill throw real shadows.
    x,y = -1660,-2044
    jade = (.051,.088,.063)
    for s in (-1,1):
        m.beam((x+s*61,y,649),(x+s*61,y,791),10,9,TEAK)
        for i in range(6):
            xx = x+s*(5+9.1*i)
            m.beam((xx,y+2,655),(xx,y+2,782),5,8.8,mul(jade,m.r.uniform(.73,1.35)))
        for z in (670,762):
            m.beam((x+s*2,y+6,z),(x+s*56,y+6,z),5,8,WOOD)
            m.beam((x+s*43,y+9,z),(x+s*63,y+9,z),3,5,IRON,2)
        m.beam((x+s*53,y,762),(x+s*53,y+36,788),6,7,TEAK)
    m.beam((x-71,y+2,648),(x+71,y+2,648),21,10,chalk,2)
    m.beam((x-72,y+1,788),(x+72,y+1,788),13,10,WOOD)
    for i in range(9):
        xx = x-72+18*i
        m.beam((xx,y-7,808),(xx,y+46,790),17.7,5,mul(CLAY,m.r.uniform(.72,1.12)),2)
    # Small fired ridge sections follow both levels of the existing uneven roof.
    for lo,hi,z in ((-2572,-2204,870),(-2204,-2028,856)):
        n = round((hi-lo)/29)
        for i in range(n):
            yy = lo+i*(hi-lo)/n
            m.beam((-1610,yy,z),(-1610,yy+(hi-lo)/n+1,z-1),31,21,
                   mul(CLAY,m.r.uniform(.55,.82)),2,8)


def jar(m, x, y, z, scale, col):
    """Wheel-thrown storage jar, rolled rim returning into an open neck."""
    profile = ((14,0),(17,3),(23,19),(24,32),(20,41),(14,46),
               (14,49),(16,50),(16,53),(12,53),(12,46),(17,39),(19,30),(13,6))
    def p(j,i):
        r,h = profile[j]
        t = math.tau*i/16
        return (x+scale*r*math.cos(t), y+scale*r*math.sin(t), z+scale*h)
    for j in range(len(profile)-1):
        for i in range(16):
            m.face((p(j,i),p(j,i+1),p(j+1,i+1),p(j+1,i)),
                   mul(col,.48 if j>=9 else .71 if j in (1,4,6) else 1),2)
    for i in range(16):
        m.face(((x,y,z+6*scale),p(-1,i),p(-1,i+1)),mul(col,.37),2)


def hut(west):
    """Fit local siding and window shades to the imported hut's actual openings."""
    m = Batch(134 if west else 289)
    r = m.r
    hut_roof(m)
    # Local +X gable, top of the red foundation at 64, window openings
    # centred at -250 and +75. Leave the original trim and upper vent exposed.
    for y in (-391,-204,-17,155,197):
        m.beam((412,y,-5),(412,y,75),18,17,TEAK)
        m.beam((412,y,12),(412,y+38,60),9,9,WOOD)
    m.beam((409,-408,55),(409,248,55),21,21,TEAK)
    m.beam((-404,243,43),(404,243,43),13,42,TEAK)
    m.beam((-404,243,11),(404,243,11),12,20,mul(TEAK,.72))
    m.beam((-404,-404,33),(404,-404,33),14,63,TEAK)
    for j in range(3):
        m.beam((402,-402,8+j*14),(402,242,8+j*14),8,13.8,mul(TEAK,.73+j*.11))
    # Lapped boards stop either side of each existing glazed opening.
    for j in range(21):
        z = 75+j*18.5
        spans = [(-398,239)] if z+10 < 193 or z-10 > 377 else [
            (-398,-325),(-175,0),(150,239)]
        for lo,hi in spans:
            x = r.uniform(411.4,412.2)
            col = mul(r.choice((WOOD,WOOD,GREY)),r.uniform(.74,1.03))
            m.beam((x,lo,z),(x,hi,z+r.uniform(-.55,.55)),4.5,18.15,col)
    for y in (-400,240):
        m.beam((415,y,57),(415,y,453),13,15,TEAK)
    for y in (-250,75):
        m.beam((417,y-82,192),(417,y+82,192),17,7,GREY)
        m.beam((415,y-79,380),(415,y+79,380),11,10,TEAK)
        # Shallow rain hoods with paired knee struts.
        for k in (-68,68):
            m.beam((416,y+k,357),(452,y+k,376),5,6,WOOD)
            m.beam((410,y+k,391),(458,y+k,374),6,7,WOOD)
        for i in range(10):
            m.beam((410,y-83+i*18.4,396),(462,y-83+i*18.4,378),
                   18.1,3.8,mul(GREY,r.uniform(.64,.95)))
    for s in (-1,1):
        m.beam((431,-80,683),(431,-80+s*359,443),12,16,TEAK)
        for k in range(1,6):
            y = -80+s*k*58
            z = 675-.67*abs(y+80)
            m.beam((398,y,z),(434,y,z),12,14,WOOD)
    if west:
        for y in (380,397,414,431):
            m.beam((376,y,101),(376,y,154),4.6,4.6,WOOD)
        jar(m,227,314,69.3,1.24,(.117,.078,.049))
        jar(m,281,326,69.3,.83,(.167,.072,.036))
        jar(m,344,293,69.3,1.18,(.067,.087,.061))
        # Work surface mounted just inside the drying bay.
        for x in (192,374):
            m.beam((x,447,172),(x,421,198),5,6,TEAK)
        m.beam((184,431,200),(388,431,200),25,4,WOOD)
        jar(m,213,431,202,.39,CLAY)
    return m


def hut_roof(m):
    """Overlapping high-fired grey clay, on the measured 34 degree slopes.
    Cover the glossy imported slates without touching any shared mesh slots."""
    r = m.r
    for s in (-1,1):
        for row in range(12):
            start = row*30.6
            end = start+35.4
            # Lap the course below and stagger the joints on every other row.
            stops = [-443]+[x+13*(row%2) for x in range(-417,429,26)]+[443]
            for left,right in zip(stops,stops[1:]):
                col = mul(r.choice(((.069,.071,.072),(.078,.083,.085),(.089,.083,.072))),
                          r.uniform(.81,1.12))
                dz = r.uniform(-.54,.54)
                def p(k,t,h=0):
                    x = left+(right-left)*k
                    return x,-80+s*t,707-.677*t+(t-start)*.105+dz+h
                t = end+r.uniform(-.68,.68)
                for a,b,h1,h2 in [(0,.23,3.4,0),(.23,1,0,3.4)]:
                    m.face((p(a,start,h1),p(b,start,h2),p(b,t,h2),p(a,t,h1))[::s],col,3)
                    m.face((p(a,t,h1),p(b,t,h2),p(b,t,h2-4.4),p(a,t,h1-4.4))[::s],
                           mul(col,.74),3)
        for x in (-439,439):
            m.beam((x,-80,693),(x,-80+s*374,440),12,29,WOOD)
        y=-80+s*368
        m.beam((-446,y,447),(446,y,447),12,21,TEAK)
    for i in range(24):
        x=-446+i*37.2
        m.beam((x,-80,709),(x+38,-80,707),31,20,(.065,.067,.067),3,8)


# All sites sit outside the signed Y interval [-3400,2600]. Use the actual
# incised channel rows, including the two reversals of the upstream bend.
# x, y, yaw, half-width, half-depth, wall height, raised timber construction.
SITES = (
    (-2060,-4040,-23,275,182,254,False),
    (-1250,-4710,18,375,227,275,True),
    (-1700,-5640,-8,268,198,249,True),
    (1780,-5280,13,297,195,271,True),
    (1320,-6250,-20,365,241,307,False),
    (529,-7400,31,251,202,244,True),
    (1780,-7340,29,283,190,251,True),
    (-225,4960,164,349,212,281,True),
    (-1360,5320,193,307,220,269,False),
    (1180,6850,211,365,227,297,False),
)


def outskirts(sites):
    """Three-bay dwellings. Floors on piers, open doors and real gable ends."""
    from meander_creek import height_at, edges
    m = Batch(837)
    r = m.r
    for cx,cy,yaw,w,d,h,raised in sites:
        a = math.radians(yaw)
        co,si = math.cos(a),math.sin(a)
        def place(x,y,z=0):
            return cx+x*co-y*si,cy+x*si+y*co,z
        zs=[]
        for i in range(9):
            for j in range(9):
                x,y,_=place((w+45)*(i/4-1),-d-50+(2*d+201)*j/8)
                lft,rgt=edges(y)
                if lft-40<x<rgt+40 or -3400<y<2600 or abs(x)>2490:
                    raise ValueError('Unsafe village footprint %s' % ((cx,cy,x,y),))
                zs.append(height_at(x,y))
        # Bed every post below local grade and take the highest sample for
        # the horizontal floor. The setback front provides a covered gallery.
        floor=max(zs)+(93 if raised else 19)
        base=min(zs)-38
        def p(x,y,z):
            return place(x,y,z+floor)
        def beam(a,b,breadth,depth,color=WOOD,kind=0):
            m.beam(p(*a),p(*b),breadth,depth,color,kind,crown=1200)
        wall = (r.choice((GREY,(.133,.088,.055))) if raised else
                r.choice(((.355,.24,.108),(.375,.295,.181),(.302,.184,.069))))
        kind=0 if raised else 1
        roof = r.choice(((.116,.105,.092),(.17,.073,.04),(.236,.106,.057)))
        if not raised:
            beam((-w,0,(base-floor)/2),(w,0,(base-floor)/2),2*d,floor-base,(.131,.119,.101),2)
        beam((-w,51,-6),(w,51,-6),2*d+114,13,WOOD)
        for x in [-w,-w/3,w/3,w]:
            for y in (-d,d,d+102):
                beam((x,y,base-floor),(x,y,h if y<=d else h-45),15,15,TEAK)
            beam((x,d+102,h-111),(x,d+46,h-48),8,9,GREY)
            if raised:
                beam((x,-d,-15),(x,d+111,-15),14,19,WOOD)
        # Central entry cut all the way through the front wall. Hinged leaves
        # fold onto the adjacent wall, under a shadowed projecting eave.
        beam((-w,-d,h/2),(w,-d,h/2),16,h,wall,kind)
        for s in (-1,1):
            beam((w*s,-d,h/2),(w*s,d,h/2),18,h,wall,kind)
            beam((s*65,d,h/2),(s*w,d,h/2),16,h,wall,kind)
            beam((s*68,d+13,104),(s*123,d+13,104),6,207,WOOD)
            x=s*w*.68
            for i in range(7):
                xx=x+i*14-42
                beam((xx,d+12,92),(xx,d+12,215),8,13.5,(.052,.067,.053))
            for z in (92,215):
                beam((x-58,d+14,z),(x+58,d+14,z),15,9,TEAK)
            beam((w*s,d+102,83),(w*s*.36,d+102,83),8,9,GREY)
            for i in range(1,6):
                xx=s*w*(.36+.64*i/6)
                beam((xx,d+102,0),(xx,d+102,82),5,5,WOOD)
        beam((-65,d,(h+210)/2),(65,d,(h+210)/2),16,h-210,wall,kind)
        beam((-w-20,d+103,h-52),(w+20,d+103,h-52),15,15,TEAK)
        pitch = r.uniform(.57,.76)
        ridge=h+d*pitch
        run=d+51
        hip = raised and w>300
        crest = w+45-min(run*.79,w*.62) if hip else w+45
        for s in (-1,1):
            x=s*w
            if hip:
                # Four sloping leaves meet at a shortened ridge. The end
                # rafters and hip poles are independent of the porch canopy.
                low=ridge-run*pitch+15
                top=ridge+15
                m.face((p(-crest,0,top),p(crest,0,top),
                        p(w+45,s*run,low),p(-w-45,s*run,low))[::s],roof,2)
                m.face((p(s*crest,0,top),p(s*(w+45),-run,low),
                        p(s*(w+45),run,low))[::s],mul(roof,.87),2)
                for e in (-1,1):
                    beam((s*crest,0,top),(s*(w+45),e*run,low),12,12,TEAK)
                beam((s*(w+45),-run,low-6),(s*(w+45),run,low-6),11,15,TEAK)
                beam((-w-45,s*run,low-6),(w+45,s*run,low-6),11,15,TEAK)
                for z in range(23,h-12,31):
                    beam((x+s*9,-d,z),(x+s*9,d,z),5,4,mul(GREY,.86))
            else:
                m.face((p(x,-d,h),p(x,d,h),p(x,0,ridge))[::s],wall,kind,1200)
                beam((0,0,ridge+8),(0,s*run,ridge+8-run*pitch),2*w+90,16,roof,2)
                for x in (-w-42,w+42):
                    beam((x,0,ridge),(x,s*run,ridge-run*pitch),10,20,TEAK)
            for j in range(1,10):
                t=s*run*j/9
                z=ridge+(16 if hip else 19)-abs(t)*pitch
                span=crest+(w+44-crest)*j/9
                beam((-span,t,z),(span,t,z),9,6,mul(roof,r.uniform(.73,1.06)),2)
        beam((-crest-6,0,ridge+21),(crest+6,0,ridge+21),24,20,mul(roof,.71),2)
        beam((0,d-8,h+5),(0,d+143,h-49),2*w+55,12,mul(roof,.85),2)
        if raised:
            run=191
            drop=floor-height_at(*place(0,d+100+run)[:2])+15
            for x in (-60,60):
                beam((x,d+100,0),(x,d+100+run,-drop),10,15,WOOD)
            n=max(5,math.ceil(drop/20))
            for i in range(n):
                y=d+105+i*run/n
                beam((-64,y,-drop*i/n),(64,y,-drop*i/n),run/n,7,GREY)
        else:
            for i in range(2):
                y=d+127+i*29
                beam((-79,y,-10-i*13),(79,y,-10-i*13),30,22,GREY,2)
    return m


def bridge(planks):
    m = Batch(211)
    r = m.r
    for y in (-497,-400,-303):
        m.beam((-597,y,-16),(597,y,-16),19,19,TEAK)
    for x in (-468,-120,220,476):
        m.beam((x,-524,-32),(x,-274,-32),21,16,TEAK)
        for y in (-499,-298):
            m.beam((x+5,y,-119),(x,y,-31),23,23,mul(TEAK,.74),0,8)
        # Heavier rough-cut outer piles and lashings outside the walking deck.
        z = r.uniform(13,25)
        m.beam((x+3,-270,-95),(x,-270,z),17,18,mul(WOOD,.79),0,8)
        for j in range(4):
            h = z-7-j*2.35
            m.beam((x,-270,h),(x,-270,h+2.18),19,20,(.184,.132,.072),0,8)
        m.beam((x-26,-292,-21),(x+26,-292,-21),19,25,WOOD)
    for a,b in ((-590,-468),(-468,-120),(-120,220),(220,476),(476,590)):
        m.beam((a,-287,-14),(b,-287,-13),14,17,mul(GREY,r.uniform(.57,.86)))
    for (x,y,z),(w,d,h),angle in sorted(planks):
        a = math.radians(angle)
        def p(u,v,dz):
            return x+u*math.cos(a)-v*math.sin(a),y+v*math.cos(a)+u*math.sin(a),z+h/2+dz
        col = mul(r.choice((GREY,WOOD,(.166,.136,.097))),r.uniform(.68,1.19))
        m.beam(p(0,-d/2-r.uniform(.5,8),-.32),p(0,d/2+r.uniform(.5,11),-.42),
               w+.22,2.25,col)
        if r.random()<.41:
            # Narrow replacement strips along a split plank, flush with pegs.
            off=r.choice((-1,1))*r.uniform(6,10)
            m.beam(p(off,-101,.81),p(off,97,.79),r.uniform(4,7),.69,
                   mul(col,r.choice((.54,1.42))))
        for t in (-97,97):
            off = r.uniform(-5,5)
            m.beam(p(off,t,.37),p(off,t,1.24),2.8,2.8,IRON,2,6)
    return m


# Albedo in linear light. Return a small relief in centimetres for screen-space
# surface derivatives, leaving all large changes in profile to the geometry.
FINISH = r"""
struct AVNoise {
    float h(float2 p) {
        float3 q=frac(p.xyx*float3(.1031,.1030,.0973));
        q+=dot(q,q.yzx+33.33);
        return frac((q.x+q.y)*q.z);
    }
    float n(float2 p) {
        float2 i=floor(p),f=frac(p);
        f=f*f*(3.-2.*f);
        return lerp(lerp(h(i),h(i+float2(1,0)),f.x),
                    lerp(h(i+float2(0,1)),h(i+1.),f.x),f.y);
    }
    float cloud(float2 p) {
        return .52*n(p)+.27*n(p*2.19+13.3)+.14*n(p*5.03-4.)+.07*n(p*11.4);
    }
} g;
float3 col=Dye.rgb;
float2 wp=float2(P.x+P.y,P.z);
float fw=max(.08,max(length(ddx(P)),length(ddy(P))));
float detail=1.-smoothstep(1.,7.,fw);
float2 sp=P.xy+P.z*float2(.61,.82);
float grain=g.n(sp*.84);
float height=0.;
if(Kind.x<.5){
    float2 f=Board*float2(.39,.013)+.003*sp;
    float ring=g.n(f*.31);
    float fibre=g.n(f+ring*2.);
    float sun=g.cloud(sp*.021);
    float check=smoothstep(.78,.92,g.n(f*float2(2.3,.7)+ring))*detail;
    col=lerp(col,float3(.176,.15,.119),.36*smoothstep(.43,.76,sun));
    col*=.62+.35*ring+.34*fibre+.14*(grain-.5)-.27*check;
    height=detail*(fibre*.074-.21*check);
} else if(Kind.x<1.5){
    bool cap=abs(N.z)>.62;
    float2 q=cap?P.xy:wp;
    float2 v=q+float2(P.x*.023-P.y*.015,0.);
    float run=g.n(v*float2(.089,.009));
    float cloud=g.cloud(v*.012);
    float pit=lerp(g.n(v*.31),.5,smoothstep(.65,2.4,fw));
    float tide=1.-smoothstep(7.,83.,P.z-27.*(run+cloud-.8));
    float loss=.59*g.cloud(v*.014+43.)+.31*g.cloud(v*.053)+.10*pit;
    float lip=1.-smoothstep(4.,39.+run*19.,Kind.y-P.z);
    loss+=.26*lip+.086*tide+.062*(run-.5);
    float th=Kind.y<800. ? .505 : .604;
    float aa=clamp(.016+.016*fw,.019,.056);
    float reveal=cap?1.:smoothstep(th-aa,th+aa,loss);
    float lime=smoothstep(th-.048-aa,th-.041+aa,loss);
    float3 plaster=col*(.66+.5*cloud+.20*(run-.35));
    plaster=lerp(plaster,float3(.422,.361,.253)*(.71+.43*pit),lime);
    // Running bond on the undercoat, with varying bed offsets, chipped arrises
    // and a darker aggregate. Filter away unresolved mortar at a distance.
    float2 bc=q+float2(1.13*(cloud-.5),.74*(pit-.5)+1.9*(cloud-.5));
    float stepY=cap?11.3:7.1;
    float row=floor(bc.y/stepY);
    float rnd=g.h(float2(row,floor((P.y+600.)/1400.)));
    float2 cell=float2(21.6+1.25*rnd,stepY);
    bc.x+=11.*frac(row*.5)*2.+4.*rnd;
    float2 key=floor(bc/cell);
    float fire=g.h(key);
    float2 df=abs((frac(bc/cell)-.5)*cell)-cell*.5+.59;
    float rim=.45+1.25*fire;
    float sd=length(max(df+rim,0.))+min(max(df.x,df.y)+rim,0.)-rim;
    sd+=.63*(grain-.5)+.42*(pit-.5);
    float edge=min(2.,.22+.5*fw);
    float brick=lerp(.79,1.-smoothstep(-edge,edge,sd),detail);
    float3 clay=lerp(float3(.131,.054,.032),float3(.324,.142,.079),.7*fire+.3*cloud);
    clay=lerp(clay,float3(.28,.183,.115),.58*smoothstep(.54,.8,g.n(v*.047+18.)));
    float3 mortar=float3(.275,.228,.167)*(.82+.37*pit);
    col=lerp(plaster,lerp(mortar,clay,brick),reveal);
    col*=.84+.21*pit+.15*(grain-.5);
    float seep=smoothstep(.5,.92,run)*(.32+.68*cloud);
    col*=1.-.26*seep;
    col=lerp(col,col*float3(.42,.51,.44),tide);
    height=lerp(.49-.135*lime,.04-.29*(1.-brick),reveal)+.048*pit+.022*grain;
} else {
    float kiln=g.cloud(sp*.038);
    col*=.61+.64*kiln+.15*grain;
    col=lerp(col,float3(.099,.085,.066),.55*smoothstep(.61,.83,kiln));
    if(Kind.x>2.5) col*=.89+.24*g.n(P.xy*.016);
    height=.12*grain+.26*kiln;
}
return float4(col,height);
"""

RELIEF = r"""
float3 nn=normalize(N);
float3 dx=ddx(P),dy=ddy(P);
float3 a=cross(dy,nn),b=cross(nn,dx);
float det=dot(dx,a);
float3 grad=sign(det)*(a*ddx(H)+b*ddy(H));
grad*=min(1.,.78*abs(det)/max(length(grad),.000001));
float3 result=abs(det)>.000001?normalize(nn*abs(det)-grad):nn;
float rough=Kind.x<.5 ? .79 : (Kind.x<1.5 ? .925 : (Kind.x>2.5 ? .947 : .844));
return float4(result,rough-.103*(1.-smoothstep(-8.,34.,P.z))+.027*saturate(H));
"""


def material(u):
    lib, ed = u.EditorAssetLibrary, u.MaterialEditingLibrary
    name = 'AV_Finishes_'+hashlib.sha1((FINISH+RELIEF).encode()).hexdigest()[:12]
    path = ROOT+'/'+name
    if lib.does_asset_exist(path):
        saved = lib.load_asset(path)
        if not saved:
            raise RuntimeError('Cannot load '+path)
        return saved
    m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, ROOT, u.Material, u.MaterialFactoryNew())
    if not m:
        raise RuntimeError('Cannot create '+path)
    m.set_editor_property('tangent_space_normal',False)
    m.set_editor_property('two_sided',True)

    def expr(cls,x,y):
        return ed.create_material_expression(m,cls,x,y)

    def wire(a,b,name=''):
        if not ed.connect_material_expressions(a,'',b,name):
            raise RuntimeError('AV material connection failed '+name)

    def custom(code,inputs,x,y):
        node = expr(u.MaterialExpressionCustom,x,y)
        pins = []
        for key in inputs:
            pin = u.CustomInput()
            pin.set_editor_property('input_name',key)
            pins.append(pin)
        node.set_editor_property('inputs',pins)
        node.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT4)
        node.set_editor_property('code',code)
        for key,src in inputs.items():
            wire(src,node,key)
        return node

    def split(node,x,y,alpha=False):
        mask = expr(u.MaterialExpressionComponentMask,x,y)
        for k in 'rgba':
            mask.set_editor_property(k,(k=='a')==alpha)
        wire(node,mask)
        return mask

    pos = expr(u.MaterialExpressionWorldPosition,-1270,0)
    normal = expr(u.MaterialExpressionVertexNormalWS,-1270,180)
    color = expr(u.MaterialExpressionVertexColor,-1270,365)
    uv = expr(u.MaterialExpressionTextureCoordinate,-1270,510)
    kind = expr(u.MaterialExpressionTextureCoordinate,-1270,650)
    kind.set_editor_property('coordinate_index',1)
    surface = custom(FINISH,dict(P=pos,N=normal,Dye=color,Board=uv,Kind=kind),-990,0)
    height = split(surface,-730,160,True)
    relief = custom(RELIEF,dict(P=pos,N=normal,H=height,Kind=kind),-490,260)
    prop = u.MaterialProperty
    for src,dest in ((split(surface,-720,-60),prop.MP_BASE_COLOR),
                     (split(relief,-220,200),prop.MP_NORMAL),
                     (split(relief,-220,365,True),prop.MP_ROUGHNESS)):
        if not ed.connect_material_property(src,'',dest):
            raise RuntimeError('AV material output disconnected')
    ed.recompile_material(m)
    if not lib.save_loaded_asset(m,False):
        raise RuntimeError('Cannot save '+path)
    return m


def xyz(v):
    return v.x,v.y,v.z


def collect(scene):
    boxes, planks, huts = [], [], {}
    for a in scene:
        label = a.get_actor_label()
        if label.startswith(('Walls_','Broken_')):
            idx = int(label.split('_')[1])
            if idx > 81 or idx % 41 in (6,7,14,15,21):
                continue
            p, extent = a.get_actor_bounds(False)
            boxes.append((label,xyz(p),mul(xyz(extent),2)))
        elif label.startswith('Deck_0_Plank'):
            planks.append((xyz(a.get_actor_location()),mul(xyz(a.get_actor_scale3d()),100),
                           a.get_actor_rotation().yaw))
        elif label.startswith('RF4_TimberHut'):
            x,y,z = xyz(a.get_actor_location())
            west = x<0
            if math.dist((x,y,z),(-2600,900,5) if west else (2600,-1700,5)) < 3:
                huts[west] = a
    if len(boxes)!=212 or len(planks)!=40 or len(huts)!=2:
        raise RuntimeError('AV unexpected baseline counts %s' % ((len(boxes),len(planks),len(huts)),))
    return boxes,planks,huts


def apply():
    import unreal as u
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if not world or world.get_path_name().split('.')[0] != WORLD:
        raise RuntimeError('AV requires the open Astra copy')
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    scene = actors.get_all_level_actors()
    boxes,planks,huts = collect(scene)
    batches = [('Limewash',walls(boxes),None),('Crossing',bridge(planks),None)]
    for west,name in ((True,'West'),(False,'East')):
        batches.append(('Tiles'+name,roofs(-1700 if west else 1700),None))
        batches.append(('Hut'+name,hut(west),huts[west]))
    batches.append(('UpperBend',outskirts([s for s in SITES if s[1]<0]),None))
    batches.append(('LowerBend',outskirts([s for s in SITES if s[1]>0]),None))
    mat = material(u)
    previous = [a for a in scene if a.actor_has_tag(TAG) and a.get_actor_label().startswith('AV_')]
    subsystem = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    made, hidden, stats = [], [], {}
    try:
        for key,b,anchor in batches:
            origin,rotation = ((anchor.get_actor_location(),anchor.get_actor_rotation())
                               if anchor else (u.Vector(0,0,0),u.Rotator()))
            actor = actors.spawn_actor_from_class(u.StaticMeshActor,origin,rotation)
            if not actor:
                raise RuntimeError('AV spawn '+key)
            made.append(actor)
            actor.set_actor_enable_collision(False)
            actor.set_editor_property('tags',[u.Name(TAG)])
            actor.set_folder_path('River Astra/Village')
            if anchor:
                actor.set_actor_scale3d(anchor.get_actor_scale3d())
            root = subsystem.k2_gather_subobject_data_for_instance(actor)[0]
            subsystem.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root,
                new_class=u.ProceduralMeshComponent,blueprint_context=None))
            comp, = actor.get_components_by_class(u.ProceduralMeshComponent)
            comp.set_relative_transform(u.Transform(),False,False)
            comp.set_mobility(u.ComponentMobility.STATIC)
            comp.set_collision_profile_name('NoCollision')
            comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            comp.set_editor_property('can_ever_affect_navigation',False)
            comp.set_editor_property('generate_overlap_events',False)
            comp.create_mesh_section_linear_color(0,[u.Vector(*v) for v in b.v],b.tri,
                [u.Vector(*v) for v in b.n],[u.Vector2D(*v) for v in b.uv],
                [u.Vector2D(*v) for v in b.id],[],[],[u.LinearColor(*v,1) for v in b.rgb],
                [],False,False)
            comp.set_material(0,mat)
            if comp.get_num_sections()!=1 or comp.get_collision_enabled()!=u.CollisionEnabled.NO_COLLISION:
                raise RuntimeError('AV invalid mesh '+key)
            stats[key] = len(b.tri)//3
        # Only replace the pair of nonblocking decorative tile cylinder batches.
        for a in scene:
            if a.get_actor_label() in ('RF_Heritage_Clay_Cylinder','RF_Heritage_Fired_Cylinder'):
                for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
                    if c.get_collision_enabled()==u.CollisionEnabled.NO_COLLISION and c.is_visible():
                        c.modify()
                        hidden.append(c)
                        c.set_visibility(False)
    except Exception:
        for c in hidden:
            c.set_visibility(True)
        for a in made:
            actors.destroy_actor(a)
        raise
    for a in previous:
        if not actors.destroy_actor(a):
            raise RuntimeError('AV could not retire old detail batch')
    for actor,(key,_,_) in zip(made,batches):
        actor.set_actor_label('AV_'+key)
    return dict(ok=True,material=mat.get_path_name(),walls=len(boxes),deck=len(planks),
                hidden_tile_batches=len(hidden),triangles=stats,total=sum(stats.values()),
                batches=len(made),prior_batches=len(previous),background_houses=len(SITES),
                background_centres_cm=[list(s[:2]) for s in SITES])

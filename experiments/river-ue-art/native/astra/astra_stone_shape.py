"""Dry-laid schist and jointed creek blocks. All dimensions in centimetres."""
import math
import random
from collections import Counter

from meander_creek import height_at


class Quarry:
    def __init__(self, seed):
        self.r = random.Random(seed)
        self.p, self.f, self.uv, self.color = [], [], [], []
        self.count = Counter()

    def block(self, kind, deform, tone=None):
        """Cut angular shoulders and a receding split into a solid, then fit the
        closed volume to the selected bed. Keep hard rims and soft broken faces.
        RGB stores mineral tone, recess exposure and bedding coordinate.
        """
        self.count[kind] += 1
        r, u = self.r, self.r.uniform
        large = kind in ('outcrop', 'talus')
        coping = kind in ('cap','cap_wedge')
        chip = kind in ('grit', 'pin', 'hearting')
        if tone is None:
            tone = u(.15, .89)
        phase = u(.05, .31)
        slope = u(-.085, .085)
        start = u(0, 3)
        # Each edge is a span between two diagonal cuts of unequal width.
        # Subdivisions are ordered around the perimeter, seen from above.
        corners = [(-1,-1), (1,-1), (1,1), (-1,1)]
        edge = []
        for k, (x,y) in enumerate(corners):
            dx, dy = corners[(k+1)%4]
            a, b = u(.045,.21), 1-u(.045,.23)
            if k == int(start) and not chip:
                a += .09
            n = 1 if chip else (5 if large else 3 if coping else 2)
            for j in range(n+1):
                f = a+(b-a)*(j+(u(-.21,.21) if 0<j<n else 0))/n
                s = u(.92,1.045)
                edge.append(((x+(dx-x)*f)*s, (y+(dy-y)*f)*s,
                             u(.55,1.55), u(.55,1.55), u(-.09,.09)))
        m = len(edge)
        split = u(-.32,.26)
        if chip:
            layers = [(-1,.27,.56), (.09,0,.87), (1,.23,1.)]
        else:
            layers = [(-1,.17,.52), (-.68,.024,.87)]
            if large or (not coping and r.random() < .34):
                layers.extend([(split-.13,0,.98), (split,.14,.56), (split+.09,0,.92)])
            layers.extend([(.66,.014,.97), (1,.15,1.)])
        rings = []
        lo, hi = u(-.08,.08), u(-.1,.1)
        cleft = u(0, math.tau)
        for h, bevel, ao in layers:
            ring = []
            for i, (x,y,bot,top,rake) in enumerate(edge):
                factor = top if h>0 else bot
                if h == split:
                    # Splits peter out rather than running around every side.
                    factor = .1+1.08*max(0., math.cos(math.tau*i/m+cleft))
                # Flakes broken from just one shoulder, never a continuous lip.
                bite = max(0.,math.cos(math.tau*i/m+cleft+.7))**9
                d = 1-bevel*factor+u(-.032,.032)
                if h>.55 and (coping or large):
                    d -= bite*(.18 if h>.92 else .08)
                z = h+rake*(1 if abs(h)<.95 else .46)+u(-.021,.021)
                xx, yy = x*d+lo*z, y*d+hi*z
                ring.append((xx,yy,z,ao if h!=split else 1-.38*factor))
            rings.append(ring)

        # Separate tangent charts on the major faces and bevels. The normals
        # within each chart are generated from shared indices by the GLB baker.
        cache = {}
        def emit(p, chart):
            key = (p,chart)
            if key in cache:
                return cache[key]
            x,y,z,ao = p
            pt = deform(x,y,z)
            a,b = ((1,2),(0,2),(0,1))[chart[0]]
            k = len(self.p)
            self.p.append(pt)
            scale = 1.41 if kind=='outcrop' else 1./49.
            # Keep scanner grain off the axes of the cut faces.
            self.uv.append(((pt[a]*.88+pt[b]*.47)*scale+phase*9,
                            (pt[b]*.88-pt[a]*.47)*scale+phase*7))
            exposure = ao*.48 if kind=='hearting' else ao
            self.color.append((tone,exposure,min(1.,max(0.,phase+.39+.25*z+slope*x+.03*y))))
            cache[key] = k
            return k

        for j, (lower,upper) in enumerate(zip(rings,rings[1:])):
            for i in range(m):
                k = (i+1)%m
                dx,dy = (edge[k][a]-edge[i][a] for a in (0,1))
                facet = i//(n+1) if i%(n+1)!=n else i+10
                chart = (int(abs(dx)>abs(dy)),facet,j)
                a,b,c,d = (emit(p,chart) for p in (lower[i],lower[k],upper[k],upper[i]))
                if (j+i)%2:
                    self.f.extend(((a,b,d),(b,c,d)))
                else:
                    self.f.extend(((a,b,c),(a,c,d)))
        for sign,ring in ((-1,rings[0]),(1,rings[-1])):
            chart = (2,sign,0)
            hub = emit((u(-.27,.27),u(-.2,.2),sign*1.04,1 if sign>0 else .5),chart)
            outer = [emit(p,chart) for p in ring]
            if (large or coping) and sign>0:
                inner = [emit((x*.61,y*.61,z+u(-.045,.14),1.),chart) for x,y,z,_ in ring]
                for i in range(m):
                    a,b,c,d = outer[i-1],outer[i],inner[i],inner[i-1]
                    self.f.extend(((a,b,c),(a,c,d)))
                outer = inner
            for i in range(m):
                a,b = outer[i-1],outer[i]
                self.f.append((hub,a,b) if sign>0 else (hub,b,a))


def wall(seed, dims, origin, yaw):
    L,D,H = dims
    q = Quarry(seed+14671)
    u,r = q.r.uniform,q.r
    x0,y0,z0 = origin
    ca,sa = math.cos(math.radians(yaw)),math.sin(math.radians(yaw))
    def ground(x,y):
        # Our GLB baker and Interchange together map (x,y,z) to (x,-y,z).
        return height_at(x0+x*ca+y*sa,y0+x*sa-y*ca)-z0

    # Heavy foundation, then irregular coursing under overlapping coping.
    # All masonry shares the same bed deformation, including the two faces.
    rows = 4 if H<150 else 6
    weights = [1.26]+[u(.81,1.16) for _ in range(rows-1)]
    beds = [-7.]
    for w in weights:
        beds.append(beds[-1]+(H-13)*w/sum(weights))
    beds.append(H)
    def warp(x,y,z):
        t = max(0.,z/H)
        return (x*(1-.012*t)+1.25*math.sin(.065*z+.14*y),
                y*(1-.12*t)+2.65*math.sin(.023*x+seed)+1.4*math.sin(.095*z),
                z+3.7*math.sin(.032*x+.034*z+seed)+2.25*math.sin(.085*x-.051*z+.036*y))

    sockets = []
    for j,(bottom,top) in enumerate(zip(beds[:rows],beds[1:])):
        n = max(3,round(L/u(48,70)))
        cuts = [-L/2]+[L*((i+u(-.24,.24))/n-.5) for i in range(1,n)]+[L/2]
        rake = [u(-.6,.6)]+[u(-6.,6.) for _ in range(n-1)]+[u(-.6,.6)]
        for idx,(left,right) in enumerate(zip(cuts,cuts[1:])):
            end = idx in (0,n-1)
            through = (end and j%2==0) or r.random()<.16
            for face in ([0] if through else [-1,1]):
                split = face and top-bottom>25 and r.random()<.28
                # A common cleavage plane cuts the pair into two interlocking
                # wedges. The ends of the thinner fragment still carry load.
                bevel = r.choice((-1,1))*u(.15,.32) if split else 0.
                for half in ([-1,1] if split else [0]):
                    d = D*.5+u(-3.6,2.8)
                    offset = u(-1.7,1.7)
                    incline = u(-.039,.039)
                    def fit(a,b,c):
                        joint = bottom+(top-bottom)*(.5+bevel*max(-1.,min(1.,a)))
                        low = joint if half==1 else bottom
                        high = joint if half==-1 else top
                        z = (low+high)/2+c*((high-low)/2+(.20 if split else .55))
                        shear = ((z-bottom)/(top-bottom)-.5)*2
                        x = (left+right)/2+a*((right-left)/2-.48)
                        x += shear*(rake[idx]*(1-a)+rake[idx+1]*(1+a))*.5
                        y = (b*d if not face else (face+b)*d*.5+b*1.4)+offset
                        px,py,pz = warp(x,y,z+incline*(x-(left+right)/2))
                        if j==0 and half!=1 and c<0:
                            pz += min(0.,ground(px,py)-10.)*min(1.,-c)
                        return px,py,pz
                    q.block('header' if through else 'course',fit)
            if idx>0:
                sockets.append((left, (bottom+top)*.5, rake[idx], (top-bottom)*.55))
                for side in (-1,1):
                    if r.random()<.47:
                        width = u(5.5,12.)
                        # A visible flake has a broad buried heel that keys into
                        # the lower course. Avoid isolated faces in the joint.
                        q.block('pin',lambda x,y,z: warp(left+rake[idx]+x*width+z*2,
                                side*D*.338+y*D*.147,top-1.2+z*width*.53),u(.12,.61))

    # Coping consists of headers and complementary diagonal fractures. Each
    # cross-joint has the same plan on both stones. Only the upper surfaces
    # are free to pitch, slide or lose a corner, so the bed stays seated.
    n = round(L/58.)
    cuts = [-L/2]+[L*((i+u(-.22,.22))/n-.5) for i in range(1,n)]+[L/2]
    skew = [u(-2.,2.)]+[u(-9.,9.) for _ in range(n-1)]+[u(-2.,2.)]
    for idx,(left,right) in enumerate(zip(cuts,cuts[1:])):
        pair = (idx+seed)%4 in (0,1)
        turn = r.choice((-1,1))
        ridge = turn*u(.64,.79)
        d = D*.5+u(-1.,5.)
        slide = u(-4.,4.)
        for side in ([-1,1] if pair else [0]):
            thick = u(13.,28.) if pair else u(16.,26.)
            pitch = u(-5.8,5.8)
            roll = u(-4.6,4.6)
            shift = u(-2.7,2.7)
            tone = u(.19,.91)
            def crown(a,b,c):
                seam = ridge*max(-1.,min(1.,a))
                across = b if not side else .5*(seam+side+b*(1.-side*seam))
                h = (c+1.)*.5
                x = .5*(left+right)+a*((right-left)*.5-.84)
                x += across*(skew[idx]*(1.-a)+skew[idx+1]*(1.+a))*.5
                y = d*across+slide+shift*h
                # Oblique chipped noses and a genuine change of slope at the
                # crest. Minimum toe thickness prevents razor-thin splinters.
                loss = 7.8*max(0.,turn*a+.44*b-.55)
                relief = max(9.,thick+pitch*a+roll*b-loss-2.9*abs(a-.31*b))
                return warp(x+shift*.45*h,y,beds[-2]-2.25+h*relief)
            q.block('cap_wedge' if side else 'cap',crown,tone)
        if idx:
            sockets.append((left,beds[-2]+3.,0.,7.5))

    # Broken slabs dropped at the exposed returns. Tilt the long axis up and
    # into the wall. The toe is keyed below the actual sampled bank profile.
    for end in (-1,1):
        hero = end==1 and L>=600
        long = u(119,142) if hero else u(63,94)
        angle = math.radians(u(46,58))
        dx,dz = math.cos(angle),math.sin(angle)
        x = end*(L/2+long*dx*.39)
        y = u(-.23,.23)*D
        z = ground(x+end*long*dx*.33,y)+long*dz*.27
        width,thick = long*u(.26,.35),long*u(.16,.22)
        def lean(a,b,c):
            t = a*long*.5
            v = c*thick*(1-.20*a*end)-thick*.36*max(0.,b+.62*a-.32)
            return x+t*dx+end*v*dz, y+width*b*(1+.32*a*end)+.29*t, z-end*t*dz+v*dx
        q.block('talus',lean,u(.37,.77))
        # Flaked-off shingle on either side of the toe, graded into the grit.
        for s in (-1,1):
            for i in range(3):
                px = x+end*u(-15.,24.)
                py = y+s*(width+u(-7.,12.))
                w = u(12.,23.) if i==0 else u(5.,12.)
                foot = ground(px,py)
                q.block('grit',lambda a,b,c:(px+w*(a+.28*b),py+w*.61*b,
                        foot+w*(c*.62+.26*a-.18*b)),u(.16,.61))
    for side in (-1,1):
        for _ in range(int(L/43)):
            x = u(-L/2-22,L/2+22)
            y = side*(D/2+u(-2,18))
            for j in range(r.randint(3,6)):
                a,b = x+u(-21,21), y+u(-9,16)*side
                h = ground(a,b)
                w = u(6,16) if not j else u(1.8,6.5)
                q.block('grit',lambda i,k,t:(a+w*(i+.23*k),b+w*.68*k,h+w*(.52*t+.15*i)),u(.11,.74))
    # Small, dark wedge stones bridge the open joints behind the two outer
    # faces. They sit inside the wall, out of sight except through true gaps.
    for x,z,rake,h in sockets:
        w = u(8.,16.)
        q.block('hearting',lambda a,b,c:warp(x+a*w+c*rake,b*D*.16,z+c*h),u(.06,.27))
    # Hold soil pigmentation to the local slope even where ground level
    # differs greatly between the two sides of one return.
    for i,(x,y,z) in enumerate(q.p):
        if z<64.:
            tone,exposure,bed = q.color[i]
            damp = max(0.,min(1.,(18.+3.*math.sin(x*.22+y*.17)-z+ground(x,y))/19.))
            q.color[i] = (tone*(1.-damp*.22),exposure*(1.-.50*damp),bed)
    return q


def outcrop(variant):
    """A dipping rock mass broken by cross-joints into offset spurs."""
    q = Quarry(9071+variant)
    u = q.r.uniform
    dip = (.45,-.32,.27,-.56)[variant]
    strike = (.21,.43,-.38,-.17)[variant]
    widths = ((.55,.31,.14),(.23,.77),(.37,.48,.15),(.72,.17,.11))[variant]
    a = -1.
    tone = u(.32,.74)
    for j,w in enumerate(widths):
        center = a+w
        reach = 1. if w==max(widths) else u(.63,.94)
        ledge = u(.64,1.) if w==max(widths) else u(.06,.62)
        def joint(x,y,z):
            tx = center+w*.993*x
            # The open cleft closes into a shared buried root. On a sloping
            # bank an outer flake can overhang the soil, but must remain keyed
            # to the mass on its inner side, even for the narrowest variant.
            bearing = min(1.,max(0.,(.43-z)*1.32))
            if (x<0 and j>0) or (x>0 and j<len(widths)-1):
                tx += .073*x*bearing
            ty = y*reach*(1.-.13*z)+.13*tx
            tz = -.97+(z+1)*.5*(1+ledge)
            # Shallow diagonal break through the top of the joint set.
            scarp = max(0.,.62*tx-ty-.23)
            tz -= (.37*scarp+.11*abs(ty+.46*tx))*max(0.,z)
            # One common strike and dip through the entire formation.
            return (tx+.24*tz-.13*ty,ty+.18*tz,
                    tz+dip*tx+strike*ty-.33*max(0.,ty+.42*tx)+.08*math.sin(4*tx+ty))
        q.block('outcrop',joint,tone+u(-.09,.09))
        a += 2*w
    axes = list(zip(*q.p))
    bounds = [(min(v),max(v)) for v in axes]
    q.p = [tuple(100*(v-lo)/(hi-lo)-50 for v,(lo,hi) in zip(p,bounds)) for p in q.p]
    return q

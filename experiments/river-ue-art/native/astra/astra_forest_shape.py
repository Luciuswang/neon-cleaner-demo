"""Original rooted evergreen trees and two eroded watersheds. Z up, in cm.

No camera transform enters the generator. UV0 encodes the leaf venation domain
and a tint band. The native GLB baker adds nothing when its tone is zero.
"""
import math
import random
from math import cos, sin, tau

from concept_canopy_shape import ENVELOPES, cross, norm


def offset(p, a, r, dz):
    return p[0] + r*cos(a), p[1] + r*sin(a), p[2] + dz


def lerp(a, b, t):
    return tuple(x + (y-x)*t for x, y in zip(a, b))


class Geometry:
    def __init__(self):
        self.p, self.uv, self.f = [], [], []

    def vertex(self, p, u, v):
        self.p.append(p)
        self.uv.append((u, v))
        return len(self.p)-1

    def quad(self, a, b, c, d):
        self.f.extend(((a, b, c), (a, c, d)))

    def parts(self):
        return self.p, self.f, self.uv, [0]*len(self.f), [0.0]*len(self.p)

    def branch(self, path, radii, sides):
        # Parallel transport, including the flared root and all fork junctions.
        axis = (.853, .521, .02)
        first = len(self.p)
        for i, (p, r) in enumerate(zip(path, radii)):
            delta = tuple(b-a for a, b in zip(path[max(i-1, 0)], path[min(i+1, len(path)-1)]))
            d = norm(delta)
            basis = norm(cross(d, axis))
            axis = cross(basis, d)
            for j in range(sides):
                a = tau*j/sides
                rr = r*(1+.21*cos(5*a+.1*i)) if r > 20 else r
                pos = tuple(x+rr*(y*cos(a)+z*sin(a)) for x, y, z in zip(p, axis, basis))
                if i == 0 and p[2] == 0:
                    pos = pos[:2]+(0.,)
                self.vertex(pos, -2+j/sides, i*.25)
                if i:
                    k = first+(i-1)*sides
                    x, y = k+j, k+(j+1)%sides
                    self.quad(x, y, y+sides, x+sides)
        for j in range(1, sides-1):
            self.f.append((first, first+j+1, first+j))
            end = first+(len(path)-1)*sides
            self.f.append((end, end+j, end+j+1))

    def spray(self, p, a, length, reach, rise, droop, halfwidth, twist, band):
        # Three-dimensional, arching pinnate frond with a raised midrib. Each
        # half twists around the rachis. Leaflet margins are cut in the shader.
        b = len(self.p)
        for i, t in enumerate((0., .5, 1.)):
            spine = offset(p, a, reach*t, length*(rise*t-droop*t*t))
            w = halfwidth*(.58 if i == 0 else .43 if i == 2 else 1.)
            for j in (-1, 0, 1):
                q = offset(spine, a+math.pi/2, j*w,
                           w*(j*twist*(.35+t)-abs(j)*(.23+.21*t)))
                self.vertex(q, band+.5+.49*j, t)
            if i:
                k = b+(i-1)*3
                for x in (k, k+1):
                    self.quad(x, x+3, x+4, x+1)

    def lance(self, p, a, length, dz, band):
        # A separate folded leaf, with real edge and tip geometry, on exposed shoots.
        k = self.vertex(p, band+.5, 2.)
        mid = offset(p, a, length*.45, length*(.15+.45*dz))
        for j in (-1, 0, 1):
            self.vertex(offset(mid, a+math.pi/2, j*length*.21, -abs(j)*length*.061),
                        band+.5+.49*j, 2.45)
        self.vertex(offset(p, a, length, length*dz), band+.5, 3.)
        self.f.extend(((k, k+2, k+1), (k, k+3, k+2),
                       (k+1, k+2, k+4), (k+2, k+3, k+4)))


def tree(seed, coarse=False):
    r = random.Random(331*seed)
    g = Geometry()
    golden = 2.39996323
    size, breadth, count = {1221:(1., 1., 13), 1222:(.91, .89, 11),
                            1223:(.92, 1.14, 14), 1224:(1.12, .77, 12)}[seed]
    phase = r.random()*tau
    lean = r.uniform(60, 125)
    trunk = [offset((0, 0, 0), phase+.42*sin(z*.013), lean*(z/835)**1.6, z*size)
             for z in (0, 46, 174, 316, 445, 572, 707, 835)]
    g.branch(trunk, (41, 31, 23, 20, 16, 12, 8, 2), 6 if coarse else 10)
    for i in range(count):
        progress = (i+r.uniform(.08, .88))/count
        a = phase+i*golden+r.uniform(-.32, .32)
        z = 2.7+progress*4.15
        root = lerp(trunk[int(z)], trunk[int(z)+1], z % 1)
        spread = breadth*r.uniform(185, 312)*(1-.63*progress**2)
        lift = r.uniform(94, 217)*(1-.46*progress)
        fork = offset(root, a+r.uniform(-.33, .33), spread*.54, lift*.37)
        tip = offset(root, a, spread, lift)
        g.branch([root, fork, tip], (10-5*progress, 6-3*progress, 2), 3 if coarse else 5)
        tint = r.uniform(.05, .36)+.35*progress
        shoots = 4 if coarse else 6
        for j in range(shoots):
            turn = a+(-1 if j%2 else 1)*(1.98-1.92*j/shoots)+r.uniform(-.38, .38)
            start = lerp(fork, tip, (j+.5)/shoots)
            end = offset(start, turn, r.uniform(73, 147), r.uniform(15, 142))
            g.branch((start, end), (3.6, 1.1), 3)
            for k in range(shoots):
                direction = turn+k*golden+r.uniform(-.5, .5)
                node = lerp(start, end, min(1, .22+1.02*k/shoots))
                length = r.uniform(97, 147)*(1.45 if coarse else 1.)
                lift2 = r.uniform(.12, .87)+.49*k/shoots
                droop = r.uniform(.31, .79)
                reach = length*r.uniform(.7, 1.)
                band = max(0, min(9, int((tint+r.uniform(-.18, .27)+.05*k)*9)))
                g.spray(node, direction, length, reach, lift2, droop, length*r.uniform(.33, .45),
                        r.uniform(-.61, .61), band)
                if not coarse and k % 2:
                    # A smaller secondary shoot grows from the actual midrib joint.
                    joint = offset(node, direction, .5*reach, length*(.5*lift2-.25*droop))
                    b = direction+r.choice((-1, 1))*r.uniform(.63, 1.32)
                    g.spray(joint, b, 82, r.uniform(55, 93), r.uniform(.39, 1.12),
                            r.uniform(.25, .76), r.uniform(22, 36), r.uniform(-.7, .7), band)
                    g.lance(joint, b+1.8, r.uniform(18, 32), r.uniform(-.7, 1.), band)
    # Retain the original ground pivot and stay inside the measured source
    # clearance box in all directions. Never move an existing instance.
    xl, yl, top = ENVELOPES[seed]
    xs, ys, zs = zip(*g.p)
    sx = (xl[0]/min(xs), xl[1]/max(xs))
    sy = (yl[0]/min(ys), yl[1]/max(ys))
    sz = top/max(zs)
    g.p = [(x*sx[x>=0]*.995, y*sy[y>=0]*.995, z*sz) for x, y, z in g.p]
    return g.parts()


def scrub(seed, high=False):
    """Low fan-shaped coppice or a wind-pruned, multi-leader highland tree."""
    g = Geometry()
    r = random.Random(seed)
    phase = r.random()*tau
    origin = (0.,0.,0.)
    h = 550. if high else 230.
    for i in range(6 if high else 8):
        a = phase+2.399963*i+r.uniform(-.33,.33)
        radius = r.uniform(.17,.43)*h if i else .065*h
        end = offset(origin, a, radius, h*(.77 if not i else r.uniform(.31,.67)))
        g.branch([origin, end], (h*.034, h*.008), 3)
        for j in range(5 if high else 8):
            node = lerp(origin,end, min(1., .61+.10*j))
            direction = a+2.399963*j
            scale = h*r.uniform(.26,.45)
            g.spray(node, direction, scale, scale*.94, r.uniform(.31,1.31), r.uniform(.19,.72),
                    scale*r.uniform(.43,.69), r.uniform(-.7,.7), r.randrange(1,9))
    return g.parts()


def palm_flush():
    """Additional coconut fronds. Local origin is the centre of the leaf scars."""
    r = random.Random(71402)
    g = Geometry()
    for i in range(8):
        a = i*2.399963+r.uniform(-.22,.22)
        age = i/7
        span = r.uniform(269,342)*(1-.55*age)
        rise = r.uniform(83,124)+62*age
        fall = -141+age*292
        curve = r.uniform(-55,55)
        def at(t):
            p = offset((0.,0.,-9.), a, span*t, rise*sin(3.03*t)+fall*t)
            return offset(p, a+math.pi/2, curve*t*t, 0.)
        path = [at(j/16) for j in range(17)]
        g.branch(path, [4.5*(1-j/16)+.48 for j in range(17)], 4)
        for side in (-1,1):
            for j in range(27):
                t = (.09+.89*(j+(.45 if side>0 else .02))/27)
                b = a+side*(1.37-.7*t)+r.uniform(-.11,.11)
                u = t*16
                start = lerp(path[int(u)],path[int(u)+1],u%1)
                length = (26+61*sin(math.pi*t))*r.uniform(.85,1.1)
                drop = r.uniform(.41,.83)-.29*age
                w = r.uniform(4.6,6.8)*(1-.28*t)
                k = len(g.p)
                for v in (0.,.35,.72):
                    p = offset(start,b,length*v,length*(.13*sin(v*math.pi)-drop*v*v))
                    for s in (-1,0,1):
                        edge = w*(.44 if v==0 else 1.)
                        g.vertex(offset(p,b+math.pi/2,s*edge,-abs(s)*edge*.4), .5+s*.49,v)
                tip = g.vertex(offset(start,b,length,-length*drop),.5,1.)
                for idx in (k,k+1,k+3,k+4):
                    g.quad(idx,idx+3,idx+4,idx+1)
                g.f.extend(((k+6,tip,k+7),(k+7,tip,k+8)))
    return g.parts()


def _noise(x, y):
    # Smooth lattice, evaluated in absolute XY. Continuous across the polar seam.
    i, j = math.floor(x), math.floor(y)
    x, y = x-i, y-j
    x, y = x*x*(3-2*x), y*y*(3-2*y)
    def h(i, j):
        v = (i*17939+j*49157) & 0xffffffff
        v = ((v ^ (v >> 13))*0x45d9f3b) & 0xffffffff
        return ((v ^ (v >> 16)) & 65535)/32768.-1
    return ((1-x)*h(i, j)+x*h(i+1, j))*(1-y)+((1-x)*h(i, j+1)+x*h(i+1, j+1))*y


def watershed():
    """Two real receding ridge systems with asymmetric spurs and reverse slopes."""
    g = Geometry()
    for layer, (lo, peak, hi, height, n, rows) in enumerate((
            (15700, 38700, 60600, 7330, 1216, 46),
            (41100, 75400, 109000, 13800, 1024, 38))):
        base = len(g.p)
        for i in range(n):
            a = tau*i/n
            phi = a+layer*1.67
            ridge = peak*(1+.068*sin(4*phi)+.046*sin(9*phi+.76)+.025*cos(14*phi))
            relief = (1+.102*sin(7*phi+.27)+.113*cos(13*phi+1.29)
                      +.049*sin(18*phi)+.032*cos(31*phi+.54))
            # Broader saddles reveal the second ridge through the first.
            relief *= .91+.155*sin(6*phi-.85)+.067*sin(10*phi+.37)
            for j in range(rows+1):
                # Pack detail into the high shoulders, with a broader apron below.
                t = j/rows+.064*sin(tau*j/rows)
                rad = lo+(hi-lo)*t
                x, y = rad*cos(a), rad*sin(a)
                s = 1.+.87*layer
                u, v = x/(4900*s), y/(4900*s)
                warp = _noise(u, v)
                d = (rad-ridge-1460*s*warp)/(ridge-lo if rad<ridge else hi-ridge)
                body = max(0., 1-abs(d)**1.52)**1.65
                ribs = _noise(u*1.67+.43*warp, v*1.67+.61*warp)
                channels = 1-abs(_noise(u*3.6+.31*ribs, v*3.6))
                fine = .021*_noise(u*8, v*8)+.012*_noise(u*15, v*15)+.008*_noise(u*24, v*24)
                z = height*(body*(relief+.128*warp+.073*ribs+.060*channels+fine)-.087)
                if j in (0, rows):
                    z = -height*.087
                g.vertex((x, y, z), x/10000, y/10000)
        for i in range(n):
            a = base+i*(rows+1)
            b = base+((i+1)%n)*(rows+1)
            for j in range(rows):
                g.quad(a+j, a+j+1, b+j+1, b+j)
    return g.parts()

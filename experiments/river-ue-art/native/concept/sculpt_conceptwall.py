"""Two independently bonded faces of battered split fieldstone. Distances in cm."""
import math
import random


def shape(seed, L=360., D=65., H=130.):
    rng = random.Random(seed)
    u = rng.uniform
    V, T, U, G, C = [], [], [], [], []
    hl, hd, batter = L / 2, D / 2, .10 * D

    def cut(poly, a, b, c):
        """Keep a*x+b*z <= c; clipping a common partition makes the stones bear."""
        out = []
        for i, q in enumerate(poly):
            p = poly[i - 1]
            dp, dq = a*p[0] + b*p[1] - c, a*q[0] + b*q[1] - c
            if dp <= 0:
                out.append(p)
            if dp*dq < 0:
                t = dp / (dp-dq)
                out.append((p[0]+t*(q[0]-p[0]), p[1]+t*(q[1]-p[1])))
        return out

    def normal(a, b, c):
        x, y, z = (b[i]-a[i] for i in range(3))
        X, Y, Z = (c[i]-a[i] for i in range(3))
        return y*Z-z*Y, z*X-x*Z, x*Y-y*X

    def side(n, p, a):
        return sum(n[i]*(p[i]-a[i]) for i in range(3))

    def blob(x, z, rx, rz):
        n = rng.randint(5, 6)
        start = u(0, math.tau)
        angles = [start + (i+u(-.29, .29))*math.tau/n for i in range(n)]
        return cut([(x+rx*math.cos(a), z+rz*math.sin(a)) for a in angles], 0, -1, 0)

    def stone(poly, s, setback, group):
        P = []
        for p in poly:
            if not P or math.dist(p, P[-1]) > 1.0:
                P.append(p)
        if len(P) > 1 and math.dist(P[0], P[-1]) <= 1.0:
            P.pop()
        n = len(P)
        if n < 3 or sum(P[i-1][0]*P[i][1]-P[i][0]*P[i-1][1] for i in range(n)) < 38:
            return
        cx, cz = (sum(p[i] for p in P)/n for i in (0, 1))
        q = rng.choice(P)
        px, pz = cx+.30*(q[0]-cx), cz+.30*(q[1]-cz)
        f, a, b = u(.69, .92), u(-.13, .13), u(-.16, .16)
        tone, offset = u(.33, .95), u(0, 9)
        fp = [(px+f*(x-px), pz+f*(z-pz)) for x, z in P]
        # A cleavage direction changes slope over the broad face, without rounding the rim.
        slope = u(-.29, .29)
        ts = [a*(x-cx)+b*(z-cz)+.16*max(0., z-pz+slope*(x-px)) for x, z in fp]
        r = setback-min(ts)
        shoulder = r+max(ts)+u(.05, .105)*D
        face = [(x, s*(hd-batter*z/H-r-t), z) for (x, z), t in zip(fp, ts)]
        mid = [(x, s*(hd-batter*z/H-shoulder), z) for x, z in P]
        # Opposite wythes meet behind their irregular cheeks. Pocket wedges have
        # shallow buried tails, not long spikes through the wall.
        tail = (-u(.025, .07)*D if group.startswith('course')
                else min(s*p[1] for p in mid) - u(3., 6.))
        back = [(cx+.91*(x-cx), s*tail, cz+.91*(z-cz)) for x, z in P]
        inside = (cx, .5*(sum(p[1] for p in mid)/n+s*tail), cz)

        def tri(p, q, v):
            nn = normal(p, q, v)
            if side(nn, p, inside) < 0:
                q, v = v, q
            omit = max(range(3), key=lambda i: abs(nn[i]))
            k = len(V)
            for pt in (p, q, v):
                V.append(pt)
                # Per-stone phase, never per-corner: keep colour + tangent-space
                # normal scan undistorted at an 80 cm repeat across the large faces.
                U.append(tuple(pt[i]/80.+offset for i in range(3) if i != omit))
                C.append(tone)
            T.append((k, k+1, k+2))
            G.append(group)

        for ring in (face, back):
            hub = tuple(sum(p[i] for p in ring)/n for i in range(3))
            for i in range(n):
                tri(hub, ring[i-1], ring[i])
        for A, B in ((face, mid), (mid, back)):
            for i in range(n):
                p0, p1, p2, p3 = A[i-1], A[i], B[i], B[i-1]
                nn = normal(p0, p1, p2)
                if side(nn, p3, p0)*side(nn, inside, p0) >= 0:
                    tri(p0, p1, p2); tri(p0, p2, p3)
                else:
                    tri(p0, p1, p3); tri(p1, p2, p3)

    for s in (-1, 1):
        sites = []
        z, k = 0., 0
        while z < H-9:
            h = u(19., 35.)
            x = -hl + u(5., 24.)
            while x < hl:
                sites.append((x, min(z+h*u(.16, .84), H-4), k))
                x += u(32., 68.)
            z += h
            k += 1
        for i, (x, z, k) in enumerate(sites):
            P = [(-hl, 0.), (hl, 0.), (hl, H), (-hl, H)]
            for j, (X, Z, _) in enumerate(sites):
                dx, dz = X-x, Z-z
                d = math.sqrt(dx*dx+1.65*dz*dz)
                if j != i and d < 175:
                    P = cut(P, dx, 1.65*dz, dx*x+1.65*dz*z+d*d*.5-.29*d)
            a = u(-.23, .23)
            P = cut(P, a, 1, a*x + H-rng.choice((0., u(1., .075*H))))
            for sign in (-1, 1):
                P = cut(P, sign, u(.023, .084), hl-rng.choice((0., u(0., 5.5))))
            stone(P, s, u(.018, .075)*D, 'course_%02d' % k)
            for xj, zj in P:
                if rng.random() < .081 and 6 < zj < H-12 and abs(xj) < hl-12:
                    stone(blob(xj, zj, u(4., 7.), u(3., 5.5)), s, u(.065, .105)*D, 'chock')
        x = -hl + u(14., 34.)
        while x < hl-14.:
            stone(blob(x, 1., u(7., 14.), u(7., 15.)), s, 0., 'footstone')
            x += u(37., 72.)
    return V, T, U, G, C

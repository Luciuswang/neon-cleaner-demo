"""Seeded fieldstone cutting. Gateway authored the cell/stone construction;
integration supplies bedding anisotropy, seam tint identifiers and closed skyline."""
def build_wall(length, depth, height, seed, style='baseline'):
    # Returns 0-based triangle indices (add 1 when writing OBJ f-lines).
    import math, random
    R = random.Random(seed); U = R.uniform
    if style not in ('baseline', 'fitted', 'rubble'):
        raise ValueError(style)
    sample, rubble = style != 'baseline', style == 'rubble'
    L, D, H = length / 2.0, depth / 2.0, float(height)-(0. if rubble else 15.)
    V, T, tones = [], [], []

    def clip(P, mx, mz, nx, nz):  # keep the side where (p-m).n <= 0
        o = []
        for i in range(len(P)):
            a, b = P[i - 1], P[i]
            da = (a[0] - mx) * nx + (a[1] - mz) * nz
            db = (b[0] - mx) * nx + (b[1] - mz) * nz
            if (da <= 0) != (db <= 0):
                t = da / (da - db)
                o.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            if db <= 0: o.append(b)
        return o

    def baseline_stone(P, prof):  # keep cached C wall reproductions intact
        m = len(P); b0 = len(V)
        tone=R.random()
        cx = sum(p[0] for p in P) / m; cz = sum(p[1] for p in P) / m
        for y, k, j in prof:
            for p in P:
                q = k * (1 + U(-.025, .025)) if k < 1 else 1.0
                V.append((cx + (p[0] - cx) * q, y + j * R.random(), cz + (p[1] - cz) * q))
        for r in range(len(prof) - 1):
            for i in range(m):
                a = b0 + r * m + i; a2 = b0 + r * m + (i + 1) % m
                T.extend([(a, a + m, a2 + m), (a, a2 + m, a2)])
        c0 = len(V); e = b0 + (len(prof) - 1) * m
        V.append((cx, prof[0][0], cz)); V.append((cx, prof[-1][0], cz))
        tones.extend([tone]*(len(V)-b0))
        for i in range(m):
            i2 = (i + 1) % m
            T.extend([(c0, b0 + i, b0 + i2), (c0 + 1, e + i2, e + i)])

    def stone(P, prof):  # Fable: split faces, tight arrises; see reference-fieldstone-stone-sample-1211
        m = len(P); n = len(prof); tone = R.random()
        cx = sum(p[0] for p in P) / m; cz = sum(p[1] for p in P) / m
        dx = U(-1, 1); dz = U(-1, 1)
        s = [(p[0] - cx) * dx + (p[1] - cz) * dz for p in P]
        lo = min(s); w = (max(s) - lo) or 1.0
        f = R.randrange(m); g = R.randrange(m)
        G = []
        for r, (y, k, j) in enumerate(prof):
            q = min(1.0, k * (1 + U(-.025, .025))) if k < 1 else 1.0
            a = U(.3, 1); fl = R.random() < .5; c = 0.0
            if n > 1 and r in (0, n - 1) and R.random() < .6:
                c = U(.15, .4) * ((prof[1][0] if r == 0 else prof[-2][0]) - y)
            ci = f if r == 0 else g
            ring = []
            for i, p in enumerate(P):
                t = (s[i] - lo) / w
                if fl: t = 1 - t
                ring.append((cx + (p[0] - cx) * q, y + j * a * t + (c if i == ci else 0.0), cz + (p[1] - cz) * q))
            t = -lo / w
            if fl: t = 1 - t
            G.append((ring, (cx, y + j * a * t, cz)))
        def E(*vs):
            b = len(V); V.extend(vs); tones.extend([tone] * len(vs)); return b
        for r in range(n - 1):
            A = G[r][0]; B = G[r + 1][0]
            for i in range(m):
                i2 = (i + 1) % m
                b = E(A[i], B[i], B[i2], A[i2])
                T.extend([(b, b + 1, b + 2), (b, b + 2, b + 3)])
        A, h = G[0]; B, h2 = G[-1]
        for i in range(m):
            i2 = (i + 1) % m
            b = E(h, A[i], A[i2], h2, B[i2], B[i])
            T.extend([(b, b + 1, b + 2), (b + 3, b + 4, b + 5)])

    if not sample: stone = baseline_stone
    # Fable's sample dimensions in cm: 34 cm coursing for the fitted wall;
    # 15 cm rubble with two-course long/short quoins through the ends.
    n = max(2, int(round(H / (15. if rubble else 34. if sample else 27.))))
    w = [U(.7, 1.4) for _ in range(n)]; sw = sum(w)
    S = []; z = 0.0; rh = H
    for r in range(n):
        rh = H * w[r] / sw; x = -L - U(0, .5) * rh
        while x < L:
            st = rh * (U(1.8, 2.4) if style == 'fitted' else
                       min(2.45, .85 + R.expovariate(1.75)) if rubble else
                       min(3.7, 1.05 + R.expovariate(1.15)))
            big = r < n - 1 and R.random() < .13
            S.append((x + st / 2 + U(-.1, .1) * st,
                      z + rh if big else z + rh * U(.3, .7), st, rh, big))
            x += st
        z += rh
    ctop = z - rh * .75
    S = [s for s in S if s[4] or not any(
        b[4] and abs(s[0] - b[0]) < b[2] * .55 and abs(s[1] - b[1]) < b[3] * 1.3
        for b in S)]
    if rubble:
        S = [s for s in S if abs(s[0]) < L-30.]
        courses = max(2, round(H / 30.))
        for side in (-1, 1):
            for row in range(courses):
                width = 45. if (row + (side > 0)) % 2 else 25.
                S.append((side*(L-width/2), (row+.5)*H/courses, width, H/courses, True))

    for s in S:
        P = [(-L, 0.0), (L, 0.0), (L, H), (-L, H)]
        for q in S:
            if q is not s and P:
                P = clip(P, (s[0] + q[0]) / 2, (s[1] + q[1]) / 2, q[0] - s[0], (1.8 if rubble else 4.4)*(q[1] - s[1]))
        if not P: continue
        top = max(p[1] for p in P) > H - .5
        if top:
            if not sample and R.random() < .04: continue
            P = clip(P, 0, H - U(0, .3 if rubble else .05 if sample else .45) * s[3], 0, 1)
        end = any(abs(p[0]) > L - .5 for p in P)
        Q = []
        for p in P:
            if all(math.dist(p, q) > 5 for q in Q): Q.append(p)
        m = len(Q)
        if m < 3: continue
        if sum(Q[i - 1][0] * Q[i][1] - Q[i][0] * Q[i - 1][1] for i in range(m)) < 160:
            continue
        sm = U(.32, .72) if sample else U(.5, 1.1); I = []
        for i in range(m):
            a, p, c = Q[i - 1], Q[i], Q[(i + 1) % m]
            l1 = math.dist(a, p); l2 = math.dist(p, c)
            n1 = (-(p[1] - a[1]) / l1, (p[0] - a[0]) / l1)
            n2 = (-(c[1] - p[1]) / l2, (c[0] - p[0]) / l2)
            f = sm / max(.3, 1 + n1[0] * n2[0] + n1[1] * n2[1])
            I.append((p[0] + (n1[0] + n2[0]) * f, p[1] + (n1[1] + n2[1]) * f))
        cx = sum(p[0] for p in I) / m; cz = sum(p[1] for p in I) / m
        C = []                                     # cracked rim: inward-chipped edge points
        for i in range(m):
            p, c = I[i], I[(i + 1) % m]; t = U(.3, .7); g = U(0, .1)
            mx = p[0] + (c[0] - p[0]) * t; mz = p[1] + (c[1] - p[1]) * t
            C += [p, (mx + (cx - mx) * g, mz + (cz - mz) * g)]

        def face():
            b = min(D * .23, U(2.2, 5.5)); o = U(0, min(4.3, .13 * D))
            k1 = U(.91, .96); k2 = k1 - U(.05, .16)
            return b, o, k1, k2
        b, o, k1, k2 = face(); f = -D + o
        front = [(f, k2, .3 * b), (f + .45 * b, k1, 0), (f + b, 1, 0)]
        b, o, k1, k2 = face(); g = D - o
        back = [(g - b, 1, 0), (g - .45 * b, k1, 0), (g, k2, -.3 * b)]
        if top or end or R.random() < .12:
            stone(C, front + back)                 # through-stone / cope / quoin
        else:
            stone(C, front + [(-D + U(.6, .92) * D, 1, 0)])
            stone(C, [(D - U(.6, .92) * D, 1, 0)] + back)

    G = ['stone'] * len(T)
    # Buried recessed mortar/rubble core
    a = max(1.0, L - 4); c = D - min(.4 * D, 10.0); b0 = len(V)
    for x in (-a, a):
        for y in (-c, c):
            for zz in (0.0, ctop): V.append((x, y, zz))
    tones.extend([.14]*8)
    for q in ((0, 4, 5, 1), (2, 3, 7, 6), (0, 1, 3, 2), (4, 6, 7, 5), (0, 2, 6, 4), (1, 5, 7, 3)):
        T.extend([(b0 + q[0], b0 + q[1], b0 + q[2]), (b0 + q[0], b0 + q[2], b0 + q[3])])
        G += ['core', 'core']
    # Subsided courses: one continuous distortion, therefore blocks still mate.
    # Back-batter into the wall and lower the ends slightly; don't enlarge its footprint.
    phase=seed*.17
    def weather(x,y,z):
        t=max(0.,min(1.,z/H));end=abs(x/L)**4
        crest=3.+5.*(1+math.sin(x*.025+phase))+9.*end
        sag=(3.1*math.sin(x*.021+phase)+2.*math.sin(x*.039+z*.017))*math.sin(math.pi*t)
        return (x,y*(1.-.092*t-.03*end),max(0,z-t**3*crest*.48+sag))
    V=[weather(*p) for p in V]
    # Irregular long capstones bear across the wall, like the near parapet in the reference.
    x=-L;first=len(T)
    while not rubble and x<L-3:
        width=min(U(38,89) if sample else U(51,94),L-x);a=x+.7;b=x+width-.7
        if b-a<4:break
        def top(t):return weather(t,0,H)[2]
        za,zb=top(a)-U(4,8),top(b)-U(4,8)
        outline=[(a,za+3),(a+4,za),(b-3,zb),(b,zb+3),(b-1,zb+U(11,15)),(b-6,zb+16),
                 (a+5,za+U(15,18)),(a+1,za+12)]
        stone(outline,[(-D+1,.93 if sample else .90,1),(-D+3,.98,1),(-D+5,1,0),(D-5,1,0),(D-2,.96,0),(D-1,.93 if sample else .87,-1)])
        x+=width
    G+=['stone']*(len(T)-first)
    uvs = [((x + .5 * y) / 110.0, (z + .5 * y) / 110.0) for x, y, z in V]
    return V, T, uvs, G, tones

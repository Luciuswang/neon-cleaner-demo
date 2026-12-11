"""Fable-authored streamstone for bake_fieldstone.glb(path, name, shape()).

Source: gateway phase fractured-streamstone-shape-1211, claude-fable-5-2.
The baker consumes a tone per vertex; repeat the authored face tone at its three corners.
No engine dependency, file creation, material binding or scene action.
"""


def shape():
    R = [
        [(-30,-22,0),(8,-30,0),(34,-14,2),(38,12,0),(14,30,0),(-18,28,1),(-38,6,0)],
        [(-44,-30,16),(10,-42,14),(46,-22,20),(52,14,18),(20,40,15),(-24,38,19),(-50,8,17)],
        [(-40,-28,44),(12,-38,40),(44,-20,50),(40,10,34),(16,36,46),(-22,34,52),(-46,6,48)],
        [(-30,-20,70),(6,-26,58),(24,-12,56),(18,4,54),(6,24,66),(-18,26,78),(-36,4,80)],
    ]
    caps = [(0, 2, 0), (-6, 0, 68)]
    P = [p for r in R for p in r] + caps
    lo = [min(p[a] for p in P) for a in range(3)]
    hi = [max(p[a] for p in P) for a in range(3)]
    f = lambda p: tuple((p[a] - lo[a]) / (hi[a] - lo[a]) * 100.0 - 50.0 for a in range(3))
    R = [[f(p) for p in r] for r in R]
    cb, ct = f(caps[0]), f(caps[1])
    n = len(R[0])
    F = []
    for k in range(len(R) - 1):
        for i in range(n):
            j = (i + 1) % n
            a, b, c, d = R[k][i], R[k][j], R[k + 1][j], R[k + 1][i]
            F += [(a, b, c), (a, c, d)]
    for i in range(n):
        j = (i + 1) % n
        F += [(cb, R[0][j], R[0][i]), (ct, R[-1][i], R[-1][j])]
    verts, tris, uv0, tones = [], [], [], []
    for t, (a, b, c) in enumerate(F):
        u = [b[x] - a[x] for x in range(3)]
        v = [c[x] - a[x] for x in range(3)]
        nrm = (u[1]*v[2] - u[2]*v[1], u[2]*v[0] - u[0]*v[2], u[0]*v[1] - u[1]*v[0])
        ln = (nrm[0]**2 + nrm[1]**2 + nrm[2]**2) ** 0.5 or 1.0
        m = max(range(3), key=lambda x: abs(nrm[x]))
        s, w = [x for x in range(3) if x != m]
        base = len(verts)
        for p in (a, b, c):
            verts.append(p)
            uv0.append((p[s] / 100.0 + 0.5, p[w] / 100.0 + 0.5))
        tris.append((base, base + 1, base + 2))
        tone = 0.5 + 0.22 * nrm[2] / ln + 0.06 * ((t * 37) % 7 / 6.0 - 0.5)
        tones.extend([max(0.0, min(1.0, tone))] * 3)
    return verts, tris, uv0, [], tones

def refine(shape):
    """Weld authored faces and spall edges in two levels, retaining broad planes."""
    from math import sin
    v,t,_,_,tones=shape
    P=[];ix={};m=[]
    for p in v:
        if p not in ix:ix[p]=len(P);P.append(p)
        m.append(ix[p])
    T=[tuple(m[i] for i in tr) for tr in t]
    mix=lambda a,b,s=.5:tuple(x+s*(y-x) for x,y in zip(a,b))
    for _ in range(2):
        edges={};norm=[]
        for f,(a,b,c) in enumerate(T):
            u=[P[b][i]-P[a][i] for i in range(3)];v=[P[c][i]-P[a][i] for i in range(3)]
            w=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
            length=sum(x*x for x in w)**.5 or 1.
            norm.append([x/length for x in w])
            for i,j,k in ((a,b,c),(b,c,a),(c,a,b)):edges.setdefault(tuple(sorted((i,j))),[]).append((f,k))
        Q=list(P);mid={};neighbors={};crease=set()
        for edge,adj in edges.items():
            a,b=edge;p=mix(P[a],P[b]);neighbors.setdefault(a,[]).append(b);neighbors.setdefault(b,[]).append(a)
            if len(adj)==2 and sum(x*y for x,y in zip(norm[adj[0][0]],norm[adj[1][0]]))<.95:
                s=.14+.06*sin(p[0]*.11+p[1]*.17+p[2]*.13)
                p=mix(p,mix(P[adj[0][1]],P[adj[1][1]]),s);crease.update(edge)
            mid[edge]=len(Q);Q.append(p)
        for a in crease:
            ns=neighbors[a];p=P[a]
            Q[a]=mix(p,[sum(P[b][i] for b in ns)/len(ns) for i in range(3)],.14+.06*sin(p[0]*.11+p[1]*.17+p[2]*.13))
        nxt=[]
        for a,b,c in T:
            x,y,z=[mid[tuple(sorted(e))] for e in ((a,b),(b,c),(c,a))]
            nxt.extend([(a,x,z),(x,b,y),(z,y,c),(x,y,z)])
        P,T=Q,nxt
    lo=list(map(min,zip(*P)));hi=list(map(max,zip(*P)))
    P=[tuple(100.*(x-lo[i])/(hi[i]-lo[i])-50. for i,x in enumerate(p)) for p in P]
    uv=[((x+.43*y)/83.,(z-.28*y)/83.) for x,y,z in P]
    return P,T,uv,[],[.5]*len(P)

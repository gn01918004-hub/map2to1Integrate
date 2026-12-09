import sys, os, glob, json, re
from shapely.geometry import Polygon, Point, MultiPoint
from shapely.ops import unary_union
D = sys.argv[1]
def coa(p):
    pts = {}
    for l in open(p, encoding='ascii').read().splitlines()[1:]:
        if len(l) < 38: continue
        pts[int(l[0:5])] = (float(l[22:38]), float(l[6:22]))  # (E, N)
    return pts
def bnp(p):
    par = {}
    for l in open(p, encoding='ascii').read().splitlines()[1:]:
        key = l[0:8]
        for t in re.findall(r'-?\d+', l[16:]):
            par.setdefault(key, []).append(int(t))
    return par
out = {}
for s in ['KC0306','KC0314','KC0324','KC0337','KC0338']:
    pts = coa(f'{D}/{s}.COA'); par = bnp(f'{D}/{s}.BNP')
    polys = []; bad = 0
    for k, seq in par.items():
        rings=[[]]
        for n in seq:
            if n<0: rings.append([])
            rings[-1].append(abs(n))
        ok=False
        for r in rings:
            c=[pts[n] for n in r if n in pts]
            if len(c)<3: continue
            pg=Polygon(c).buffer(0)
            if not pg.is_empty: polys.append(pg); ok=True
        if not ok: bad+=1
    u = unary_union(polys)
    out[s] = u
    e = u.bounds
    print(s, 'pts', len(pts), 'parcels', len(par), 'bad', bad, 'area(ha)', round(u.area/1e4,1), 'bbox E', round(e[0]),round(e[2]),'N',round(e[1]),round(e[3]))
import pickle; pickle.dump(out, open(sys.argv[2],'wb'))

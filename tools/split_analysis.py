"""分割圖（DXF 範圍）對地籍圖分析：碰到哪些段、哪些地號，扣除範圍後剩餘 <= 門檻 的土地。
用法: python3 split_analysis.py 分割圖.dxf 地籍圖資料夾 輸出資料夾 [門檻m2=10] [dx dy(測試平移)]
地籍圖資料夾內放 KCxxxx.COA/.BNP/.PAR（或 CUN/BUN/PUN）"""
import sys, os, re, glob, csv
import ezdxf
from shapely.geometry import LineString, Polygon
from shapely.ops import linemerge, unary_union, polygonize
from shapely import affinity
DXF, CAD, OUT = sys.argv[1:4]
TH = float(sys.argv[4]) if len(sys.argv) > 4 else 10.0
DX, DY = (float(sys.argv[5]), float(sys.argv[6])) if len(sys.argv) > 6 else (0, 0)
NOISE = 0.01  # m2，小於此值視為坐標誤差碎片
os.makedirs(OUT, exist_ok=True)
note = []
# ---- 分割範圍 ----
doc = ezdxf.readfile(DXF)
segs = []
for e in doc.modelspace():
    t = e.dxftype()
    if t == 'LINE': segs.append([(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)])
    elif t == 'LWPOLYLINE':
        p = [(x, y) for x, y, *_ in e.get_points()]
        if e.closed: p.append(p[0])
        segs.append(p)
    elif t == 'POLYLINE':
        p = [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices]
        if e.is_closed: p.append(p[0])
        segs.append(p)
lines = [LineString(s) for s in segs if len(s) > 1]
merged = linemerge(unary_union(lines))
polys = list(polygonize(merged))
if not polys:  # 未閉合，接起端點
    g = merged if merged.geom_type == 'LineString' else max(merged.geoms, key=lambda x: x.length)
    a, b = g.coords[0], g.coords[-1]
    gap = ((a[0]-b[0])**2 + (a[1]-b[1])**2) ** .5
    note.append(f'分割範圍線未閉合，缺口 {gap:.3f} m，位於 ({b[0]:.3f}, {b[1]:.3f}) 與 ({a[0]:.3f}, {a[1]:.3f}) 之間，分析時直接連接。')
    polys = [Polygon(g.coords)]
AREA = unary_union(polys)
AREA = affinity.translate(AREA, DX, DY)
# ---- 地籍圖 ----
def find(s, exts):
    for e in exts:
        f = os.path.join(CAD, f'{s}.{e}')
        if os.path.exists(f): return f
def load(s):
    pts = {}
    for l in open(find(s, ['COA', 'CUN']), encoding='cp950').read().splitlines()[1:]:
        if len(l) >= 38: pts[int(l[0:5])] = (float(l[22:38]), float(l[6:22]))
    seqs = {}
    for l in open(find(s, ['BNP', 'BUN']), encoding='cp950').read().splitlines()[1:]:
        for t in re.findall(r'-?\d+', l[15:]): seqs.setdefault(l[0:8], []).append(int(t))
    par = {}
    for l in open(find(s, ['PAR', 'PUN']), encoding='cp950').read().splitlines()[1:]:
        if len(l) < 46: continue
        par[l[0:8]] = dict(reg=float(l[12:22]), calc=float(l[30:40]), cat=l[40:42].strip())
    geo = {}
    for k, seq in seqs.items():
        rings = [[]]
        for n in seq:
            if n < 0: rings.append([])
            rings[-1].append(abs(n))
        g = None
        for r in rings:
            c = [pts[n] for n in r if n in pts]
            if len(c) < 3: continue
            p = Polygon(c).buffer(0)
            if g is None: g = p
            elif g.contains(p): g = g.difference(p)   # 內環（挖空）
            else: g = g.union(p)
        if g is not None and not g.is_empty: geo[k] = g
    return geo, par
def lotno(k): 
    m, s = int(k[:4]), int(k[4:])
    return f'{m}' if s == 0 else f'{m}-{s}'
secs = sorted({os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(CAD, '*.[CcPp][OoUu][AaNn]'))})
rows, touched, outline = [], [], {}
for s in secs:
    geo, par = load(s)
    ext = unary_union(list(geo.values()))
    outline[s] = ext
    inter_sec = ext.intersection(AREA).area
    if inter_sec < NOISE: continue
    touched.append((s, inter_sec))
    for k, g in geo.items():
        ia = g.intersection(AREA).area
        if ia < NOISE: continue
        p = par.get(k, {})
        ratio = p['reg'] / p['calc'] if p.get('calc') and p.get('reg') else 1.0
        rest = g.difference(AREA)
        pieces = [x for x in getattr(rest, 'geoms', [rest]) if x.area >= NOISE] if not rest.is_empty else []
        rest_c = sum(x.area for x in pieces)
        row = dict(段別=s, 地號=lotno(k), 地目=p.get('cat', ''), 登記面積=(p.get('reg') or '未登記/0'), 坐標面積=round(g.area, 2),
                   範圍內面積=round(ia * ratio, 2), 剩餘面積=round(rest_c * ratio, 2), 剩餘塊數=len(pieces),
                   各塊剩餘面積='、'.join(f'{x.area*ratio:.2f}' for x in sorted(pieces, key=lambda x: x.area)),
                   _geo=g, _pieces=pieces)
        small = [x for x in pieces if x.area * ratio <= TH]
        if not pieces: row['判定'] = '全部在範圍內（無剩餘）'
        elif len(small) == len(pieces): row['判定'] = f'剩餘 ≤{TH:g} m²'
        elif small: row['判定'] = f'部分剩餘塊 ≤{TH:g} m²'
        else: row['判定'] = ''
        rows.append(row)
# ---- 輸出 ----
cols = ['段別', '地號', '地目', '登記面積', '坐標面積', '範圍內面積', '剩餘面積', '剩餘塊數', '各塊剩餘面積', '判定']
with open(os.path.join(OUT, '分割影響地號清單.csv'), 'w', encoding='utf-8-sig', newline='') as fh:
    w = csv.writer(fh); w.writerow(cols)
    for r in rows: w.writerow([r[c] for c in cols])
flag = [r for r in rows if r['判定'] and '無剩餘' not in r['判定']]
full = [r for r in rows if '無剩餘' in r['判定']]
with open(os.path.join(OUT, '分析報告.md'), 'w', encoding='utf-8') as fh:
    fh.write(f'# 分割圖分析報告\n\n分割範圍面積 {AREA.area:,.2f} m²，範圍 E {AREA.bounds[0]:.0f}~{AREA.bounds[2]:.0f}、N {AREA.bounds[1]:.0f}~{AREA.bounds[3]:.0f}\n\n')
    for n in note: fh.write(f'> 注意：{n}\n\n')
    fh.write('## 碰到的段別\n| 段別 | 範圍內面積 (m²) |\n|---|---|\n')
    for s, a in touched: fh.write(f'| {s} | {a:,.2f} |\n')
    fh.write(f'\n共影響 {len(rows)} 筆地號，完整清單見 `分割影響地號清單.csv`。\n\n')
    fh.write(f'## 扣除分割範圍後剩餘 ≤ {TH:g} m² 的土地（{len(flag)} 筆）\n')
    fh.write('| 段別 | 地號 | 地目 | 登記面積 | 範圍內面積 | 剩餘面積 | 各塊剩餘面積 | 判定 |\n|---|---|---|---|---|---|---|---|\n')
    for r in flag: fh.write(f"| {r['段別']} | {r['地號']} | {r['地目']} | {r['登記面積']} | {r['範圍內面積']} | {r['剩餘面積']} | {r['各塊剩餘面積']} | {r['判定']} |\n")
    near = sorted([r for r in rows if r['剩餘塊數'] and not r['判定'] and min(float(x) for x in r['各塊剩餘面積'].split('、')) <= TH * 10], key=lambda r: r['剩餘面積'])
    if near:
        fh.write(f'\n## 參考：剩餘塊 ≤ {TH*10:g} m²（接近門檻，{len(near)} 筆）\n| 段別 | 地號 | 登記面積 | 範圍內面積 | 各塊剩餘面積 |\n|---|---|---|---|---|\n')
        for r in near: fh.write(f"| {r['段別']} | {r['地號']} | {r['登記面積']} | {r['範圍內面積']} | {r['各塊剩餘面積']} |\n")
    graze = [r for r in rows if r['範圍內面積'] < 5]
    if graze:
        fh.write(f'\n## 參考：只被範圍擦到 < 5 m²（{len(graze)} 筆，可能是線位誤差，請確認是否真的要分割）\n| 段別 | 地號 | 範圍內面積 |\n|---|---|---|\n')
        for r in graze: fh.write(f"| {r['段別']} | {r['地號']} | {r['範圍內面積']} |\n")
    if full:
        fh.write(f'\n## 整筆落在範圍內（無剩餘，{len(full)} 筆）\n' + '、'.join(f"{r['段別']} {r['地號']}" for r in full) + '\n')
    fh.write(f'\n## 計算方式\n- 地號範圍用 COA 坐標加 BNP 邊界組成；面積依 PAR「登記面積 ÷ 坐標計算面積」比例修正。\n'
             f'- 剩餘面積＝地號扣掉分割範圍後留下的部分；被切成兩塊以上時分塊計算，任一塊 ≤ {TH:g} m² 就列出。\n'
             f'- 小於 {NOISE} m² 的碎片視為坐標誤差不計。\n')
# 圖
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(16, 9))
b = AREA.buffer(60).bounds
for s, ext in outline.items():
    for r in rows:
        if r['段別'] != s: continue
        for pg in getattr(r['_geo'], 'geoms', [r['_geo']]):
            x, y = pg.exterior.xy; ax.plot(x, y, color='gray', lw=.5)
        c = r['_geo'].representative_point(); ax.text(c.x, c.y, r['地號'], fontsize=6, ha='center')
        for pc in r['_pieces']:
            if pc.area <= TH * 2 and r['判定']:
                for pg in getattr(pc, 'geoms', [pc]):
                    x, y = pg.exterior.xy; ax.fill(x, y, color='red', alpha=.8)
for pg in getattr(AREA, 'geoms', [AREA]):
    x, y = pg.exterior.xy; ax.fill(x, y, color='tab:blue', alpha=.25); ax.plot(x, y, color='tab:blue', lw=1.2)
ax.set_xlim(b[0], b[2]); ax.set_ylim(b[1], b[3]); ax.set_aspect('equal'); ax.ticklabel_format(useOffset=False, style='plain')
ax.set_title('blue = split area, red = remaining piece <= threshold'); fig.savefig(os.path.join(OUT, '分析檢核圖.png'), dpi=110, bbox_inches='tight')
print('touched', touched, 'rows', len(rows), 'flag', len(flag), 'full', len(full)); [print(n) for n in note]

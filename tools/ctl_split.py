"""控制點檔依各段地籍圖範圍分類（範圍外擴 MARGIN m 內都放，可跨段；都不在範圍內的放最近一段）。
用法: ctl_split.py 控制點.CTL 地籍圖根目錄(內含 KCxxxx 資料夾) 輸出資料夾 [MARGIN=500] [成果表.xlsx]"""
import sys, os, re, glob, csv
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union
from shapely.prepared import prep
CTL, ROOT, OUT = sys.argv[1:4]
MARGIN = float(sys.argv[4]) if len(sys.argv) > 4 else 500.0
XLSX = sys.argv[5] if len(sys.argv) > 5 else None
def pick(d, s, ext):
    fs = os.listdir(d)
    for pat in [rf'^{s}\.{ext}$', rf'^{s}-\d+\.{ext}$']:   # 優先用正式檔，沒有才用 -0924 這類版本
        m = [f for f in fs if re.match(pat, f, re.I)]
        if m: return os.path.join(d, m[0])
def region(d, s):
    coa, bnp = pick(d, s, 'COA'), pick(d, s, 'BNP')
    if not coa or not bnp: return None, None
    pts = {}
    for l in open(coa, encoding='cp950').read().splitlines()[1:]:
        if len(l) >= 38: pts[int(l[0:5])] = (float(l[22:38]), float(l[6:22]))
    seqs = {}
    for l in open(bnp, encoding='cp950').read().splitlines()[1:]:
        for t in re.findall(r'-?\d+', l[15:]): seqs.setdefault(l[0:8], []).append(int(t))
    polys = []
    for seq in seqs.values():
        rings = [[]]
        for n in seq:
            if n < 0: rings.append([])
            rings[-1].append(abs(n))
        for r in rings:
            c = [pts[n] for n in r if n in pts]
            if len(c) >= 3:
                p = Polygon(c).buffer(0)
                if not p.is_empty: polys.append(p)
    return unary_union(polys), (os.path.basename(coa), os.path.basename(bnp))
R, used = {}, {}
for d in sorted(glob.glob(os.path.join(ROOT, 'KC*'))):
    if not os.path.isdir(d): continue
    s = os.path.basename(d)
    g, f = region(d, s)
    if g is None: print('略過（無 COA/BNP）', s); continue
    R[s], used[s] = g, f
SECS = sorted(R)
BUF = {s: prep(R[s].buffer(MARGIN)) for s in SECS}
rx = re.compile(r'^(\S+)\s+(2[67]\d{5}\.\d+?)\s*(\d{6}\.\d{3})')
lines = open(CTL, encoding='cp950').read().splitlines()
remark = {}
if XLSX:
    import openpyxl
    for r in openpyxl.load_workbook(XLSX, read_only=True).active.iter_rows(values_only=True):
        if r and isinstance(r[2], (int, float)): remark[str(r[1]).strip()] = (r[2], r[3], r[4] or '')
res = {s: [] for s in SECS}; log = []; bad = []
for l in lines[1:]:
    if not l.strip(): continue
    m = rx.match(l.strip())
    if not m: bad.append(l); continue
    name, N, E = m.group(1), float(m.group(2)), float(m.group(3))
    p = Point(E, N)
    d = {s: R[s].distance(p) for s in SECS}
    hit = [s for s in SECS if BUF[s].contains(p)]
    near = min(d, key=d.get)
    secs = hit or [near]
    for s in secs: res[s].append(l)
    rk = remark.get(name)
    chk = '' if not rk else ('一致' if abs(rk[0]-N) <= 0.0006 and abs(rk[1]-E) <= 0.0006 else f'不一致(表 {rk[0]} {rk[1]})')
    log.append([name, f'{N:.3f}', f'{E:.3f}', '、'.join(secs), round(d[near], 1), '範圍內' if d[near] == 0 else ('500m內' if hit else '超過500m，放最近段'), rk[2] if rk else '', chk])
os.makedirs(OUT, exist_ok=True)
for s in SECS:
    os.makedirs(os.path.join(OUT, s), exist_ok=True)
    with open(os.path.join(OUT, s, f'{s}C.ctl'), 'w', encoding='cp950', newline='\r\n') as fh:
        fh.write('\n'.join([s + 'C'] + res[s]) + '\n')
    print(s, len(res[s]), used[s])
with open(os.path.join(OUT, '控制點分段紀錄.csv'), 'w', encoding='utf-8-sig', newline='') as fh:
    w = csv.writer(fh); w.writerow(['點名', 'N', 'E', '分到段別', '距最近段地籍圖邊界(m)', '位置', '點位類別(成果表備考)', '與成果表核對'])
    w.writerows(log)
if XLSX:
    names = {r[0] for r in log}
    print('成果表有但CTL沒有:', [k for k in remark if k not in names][:20], '不一致:', sum(1 for r in log if r[7].startswith('不一致')))
print('無法解析行', len(bad), bad[:5])
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(14, 14)); cm = plt.get_cmap('tab20')
for i, s in enumerate(SECS):
    for pg in getattr(R[s], 'geoms', [R[s]]):
        x, y = pg.exterior.xy; ax.fill(x, y, color=cm(i % 20), alpha=.3)
    c = R[s].representative_point(); ax.text(c.x, c.y, s, fontsize=11, weight='bold')
xs = [float(r[2]) for r in log]; ys = [float(r[1]) for r in log]
ax.scatter(xs, ys, s=6, c=['k' if r[5] != '超過500m，放最近段' else 'r' for r in log])
ax.set_aspect('equal'); ax.ticklabel_format(useOffset=False, style='plain'); ax.grid(alpha=.3)
ax.set_title('sections + control points (red = >500 m from every section)')
fig.savefig(os.path.join(OUT, '控制點分段檢核圖.png'), dpi=80, bbox_inches='tight')

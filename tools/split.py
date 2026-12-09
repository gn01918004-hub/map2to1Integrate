import pickle, glob, os, re, sys, shutil, csv
from shapely.geometry import Point
from shapely.prepared import prep
RAW, OUT, M, NEAR = sys.argv[1], sys.argv[2], 50.0, 300.0
R = pickle.load(open('work/regions.pkl','rb'))
SECS = sorted(R)
BUF = {s: prep(g.buffer(M)) for s,g in R.items()}
rx = re.compile(r'^(.*?)\s*(2[67]\d{5}\.\d+)\s+(2\d{5}\.\d+)')
def parse(l):
    m = rx.match(l.strip())
    if not m: return None
    return m.group(1).strip(), float(m.group(3)), float(m.group(2))  # name,E,N
def assign(x,y,own=None):
    p=Point(x,y); hit=[s for s in SECS if BUF[s].contains(p)]
    d={s:R[s].distance(p) for s in SECS}; near=min(d,key=d.get)
    if hit:
        if own and own not in hit and d[own]<=NEAR: hit=hit+[own]
        return hit, d[near], 'in'
    out=set()
    if own: out.add(own)
    if d[near]<=NEAR or not own: out.add(near)
    return sorted(out), d[near], 'out'
os.makedirs(OUT,exist_ok=True)
res={s:{'ctl':[], 'cnt':[]} for s in SECS}
log=[]
cad=glob.glob(RAW+'/09*')[0]
for s in SECS:
    os.makedirs(f'{OUT}/{s}',exist_ok=True)
    for e in ['BNP','BUN','COA','CUN','PAR','PUN']: shutil.copy2(f'{cad}/{s}.{e}', f'{OUT}/{s}/{s}.{e}')
def lines(f): return open(f,encoding='cp950').read().splitlines()
# control
for f, own in [(glob.glob(RAW+'/06*/KC0324C.ctl')[0],'KC0324'), (glob.glob(RAW+'/06*/KC2026cC.ctl')[0],None)]:
    for l in lines(f)[1:]:
        p=parse(l)
        if not p: log.append((os.path.basename(f),l,'無法解析','','')); continue
        secs,d,st=assign(p[1],p[2],own)
        for s in secs: res[s]['ctl'].append((p[0],l))
        log.append((os.path.basename(f),p[0],'、'.join(secs),round(d,1),st))
# cnt
for f in sorted(glob.glob(RAW+'/07*/通霄所-*')):
    if f.lower().endswith('.lin'): continue
    own=re.search(r'KC\d{4}',f).group(0)
    for l in lines(f):
        if not l.strip(): continue
        p=parse(l)
        if not p: log.append((os.path.basename(f),l,'無法解析','','')); continue
        secs,d,st=assign(p[1],p[2],own)
        for s in secs: res[s]['cnt'].append((p[0],l,os.path.basename(f)))
        log.append((os.path.basename(f),p[0],'、'.join(secs),round(d,1),st))
for s in SECS:
    # de-dup identical lines (same point from two files)
    seen=set(); ctl=[]
    for n,l in res[s]['ctl']:
        if n in seen: continue
        seen.add(n); ctl.append(l)
    open(f'{OUT}/{s}/{s}C.ctl','w',encoding='cp950',newline='\r\n').write('\n'.join([s+'C']+ctl)+'\n')
    open(f'{OUT}/{s}/{s}.cnt','w',encoding='cp950',newline='\r\n').write('\n'.join(l for n,l,f in res[s]['cnt'])+'\n')
    src={}
    for n,l,f in res[s]['cnt']: src[f]=src.get(f,0)+1
    print(s,'ctl',len(ctl),'cnt',len(res[s]['cnt']),src)
lin=glob.glob(RAW+'/07*/通霄所-KC0324.lin')[0]
shutil.copy2(lin, f'{OUT}/KC0324/KC0324.lin')
with open(f'{OUT}/分段紀錄.csv','w',encoding='utf-8-sig',newline='') as fh:
    w=csv.writer(fh); w.writerow(['來源檔','點名','分到段別','距最近段地籍圖邊界(m)','位置(in=段界50m內/out=段界外)']); w.writerows(log)

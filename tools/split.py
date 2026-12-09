import pickle, glob, os, re, sys, shutil, csv
from shapely.geometry import Point
from shapely.prepared import prep
RAW, OUT, M, NEAR = sys.argv[1], sys.argv[2], 50.0, 300.0
R = pickle.load(open('work/regions.pkl','rb'))
SECS = sorted(R)
BUF = {s: prep(g.buffer(M)) for s,g in R.items()}
CM = 500.0  # control points: shared by every section within 500 m
CBUF = {s: prep(g.buffer(CM)) for s,g in R.items()}
rx = re.compile(r'^(.*?)\s*(2[67]\d{5}\.\d+)\s+(2\d{5}\.\d+)')
def parse(l):
    m = rx.match(l.strip())
    if not m: return None
    return m.group(1).strip(), float(m.group(3)), float(m.group(2))  # name,E,N
def assign(x,y,own=None,buf=None):
    buf=buf or BUF
    p=Point(x,y); hit=[s for s in SECS if buf[s].contains(p)]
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
        secs,d,st=assign(p[1],p[2],own,CBUF)
        for s in secs: res[s]['ctl'].append((p[0],l))
        log.append((os.path.basename(f),p[0],'、'.join(secs),round(d,1),st))
# cnt
def fmt(name,N,E,style):
    if style=='tab': return f'{name}\t{N:.3f} \t{E:.3f} '
    return f'{name:<8} {N:.3f} {E:.3f}'
NAMEFIX = {'1049.1820':'1049.18','1050.1820':'1050.18'}  # 使用者確認
recs=[]   # dict per point
for f in sorted(glob.glob(RAW+'/07*/通霄所-*')):
    if f.lower().endswith('.lin'): continue
    own=re.search(r'KC\d{4}',f).group(0); fn=os.path.basename(f)
    for l in lines(f):
        if not l.strip(): continue
        p=parse(l)
        if not p: log.append((fn,l,'無法解析','','')); continue
        name,E,N=p
        style='tab' if '\t' in l else 'sp'
        r=dict(src=fn,name=name,new=name,E=E,N=N,line=l,style=style,act=None)
        toks=l.split()
        if toks[0]!=name or len(toks) not in (3,4):
            r['new']=NAMEFIX.get(name, re.sub(r'\s+','',name)); r['line']=fmt(r['new'],N,E,style); r['act']=('格式修正',f'原始行：{l.strip()}')
        secs,d,st=assign(E,N,own); r['secs']=secs
        recs.append(r); log.append((fn,name,'、'.join(secs),round(d,1),st))
def ipart(n):
    m=re.match(r'(\d+)',n); return int(m.group(1)) if m else -1
# duplicates / conflicts (point names must be unique within each section)
seen={}; table=[]
def secmax(r):
    scope=set(r['secs'])
    return max(ipart(x['new']) for x in recs if not x.get('drop') and (x['src']==r['src'] or set(x['secs'])&scope))
for r in recs:
    k=r['new']; prev=[seen[(s,k)] for s in r['secs'] if (s,k) in seen]
    if prev:
        a=prev[0]; dd=((a['N']-r['N'])**2+(a['E']-r['E'])**2)**.5
        if dd<0.05:
            r['act']=('重複觀測刪除',f'與保留點 {k}（{a["src"]}，N {a["N"]:.3f} E {a["E"]:.3f}）相距 {dd*100:.1f} cm'); r['drop']=True; continue
        suf=r['name'][len(str(ipart(r['name']))):]
        r['new']=f'{secmax(r)+1}{suf}'; r['line']=fmt(r['new'],r['N'],r['E'],r['style'])
        r['act']=('點名重複_重新編號',f'與 {k}（{a["src"]}，N {a["N"]:.3f} E {a["E"]:.3f}）同名但相距 {dd:.1f} m；改用該段最大號+1')
    for s in r['secs']: seen[(s,r['new'])]=r
for r in recs:
    if r['act']: table.append(r)
    if r.get('drop'): continue
    for s in r['secs']: res[s]['cnt'].append((r['new'],r['line'],r['src']))
names=[(s,n) for s in SECS for n,l,f in res[s]['cnt']]
assert len(names)==len(set(names)), 'name collision'
HDR=['段別','處理方式','原點名','新點名','N','E','來源檔','說明']
def trow(s,r): return [s,r['act'][0],r['name'],'(刪除)' if r.get('drop') else r['new'],f"{r['N']:.3f}",f"{r['E']:.3f}",r['src'],r['act'][1]]
for s in SECS:
    with open(f'{OUT}/{s}/{s}_對照表.csv','w',encoding='utf-8-sig',newline='') as fh:
        w=csv.writer(fh); w.writerow(HDR)
        for r in table:
            if s in r['secs']: w.writerow(trow(s,r))
with open(f'{OUT}/對照表_全部.csv','w',encoding='utf-8-sig',newline='') as fh:
    w=csv.writer(fh); w.writerow(HDR)
    for r in table: w.writerow(trow('、'.join(r['secs']),r))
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

"""把 .lin 現況連線檔轉成 WNECCAD 現況線匯入格式（同重劃二圖 kc0308.txt）：
   兩點線  起點  @   終點 層      三點線  起點  中點  終點 層
用法: lin2txt.py 輸入.lin 對應.cnt 輸出.txt"""
import sys
lin, cnt, out = sys.argv[1:4]
names = {l.split()[0] for l in open(cnt, encoding='cp950') if l.split()}
rows, miss = [], []
for l in open(lin, encoding='cp950'):
    t = l.split()
    if not t: continue
    pts, lay = t[:-1], t[-1].lstrip('/')
    miss += [p for p in pts if p not in names]
    if len(pts) == 2: rows.append(f'{pts[0]:<8} @   {pts[1]} {lay}')
    elif len(pts) == 3: rows.append(f'{pts[0]:<8} {pts[1]:<8} {pts[2]} {lay}')
    else: print('略過', l.strip())
open(out, 'w', encoding='cp950', newline='\r\n').write('\n'.join(rows) + '\n')
print(len(rows), 'lines; 點名不在cnt:', len(miss), sorted(set(miss))[:10])

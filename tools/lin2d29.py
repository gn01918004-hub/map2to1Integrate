"""把 .lin 現況連線寫入 WNECCAD 的 D29（現況線 dBase 檔），沿用原 D29 的欄位結構。
用法: lin2d29.py 原D29 輸入.lin 輸出D29"""
import sys, struct, datetime
src, lin, out = sys.argv[1:4]
d = open(src, 'rb').read()
hl, rl = struct.unpack('<HH', d[8:12])
fields, p = [], 32
while d[p] != 0x0D:
    f = d[p:p+32]; fields.append((f[:11].split(b'\0')[0].decode(), chr(f[11]), f[16])); p += 32
assert [x[0] for x in fields] == ['LIN_TOP', 'LIN_MID', 'LIN_BOT', 'LIN_MODE'], fields
w = [x[2] for x in fields]
recs = []
for l in open(lin, encoding='cp950'):
    t = l.split()
    if not t: continue
    pts, mode = t[:-1], t[-1].lstrip('/')
    top, mid, bot = (pts[0], '', pts[1]) if len(pts) == 2 else (pts[0], pts[1], pts[2])
    assert len(mode) <= w[3] and max(len(top), len(mid), len(bot)) <= w[0]
    recs.append(b' ' + top.ljust(w[0]).encode() + mid.ljust(w[1]).encode() + bot.ljust(w[2]).encode() + mode.rjust(w[3]).encode())
assert all(len(r) == rl for r in recs)
today = datetime.date.today()
hdr = bytearray(d[:hl])
hdr[1:4] = bytes([today.year - 1900, today.month, today.day])
hdr[4:8] = struct.pack('<I', len(recs))
open(out, 'wb').write(bytes(hdr) + b''.join(recs))
print('寫入', len(recs), '筆')

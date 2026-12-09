"""打包資料夾為 zip（中文檔名加 UTF-8 標記，Windows 可正確解壓）。用法: mkzip.py 輸出.zip 資料夾"""
import sys, os, zipfile
out, src = sys.argv[1], sys.argv[2]
base = os.path.dirname(os.path.abspath(src))
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(src):
        for f in sorted(files):
            p = os.path.join(root, f)
            z.write(p, os.path.relpath(p, base))

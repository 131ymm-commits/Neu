import re,zlib,zipfile,io,hashlib,sys,json
from pathlib import Path
B=Path("/home/user/Neu/gha_out/onion10_again1_deckcraft/odd")
a,b=[(B/k/"доклад_папка_q3.pdf").read_bytes() for k in ("Р","обычная")]
print(len(a),len(b),(len(b)/len(a)-1)*100)
def streams(x):
    out=[]
    for m in re.finditer(rb"(\d+) 0 obj(.*?)endobj",x,re.S):
        body=m[2]; s=re.search(rb"stream\r?\n(.*?)\r?\n?endstream",body,re.S)
        head=body[:s.start()] if s else body
        dat=None
        if s:
            raw=s[1]
            try: d=zlib.decompressobj(); dat=d.decompress(raw); dat=(len(raw),hashlib.sha256(dat).hexdigest()[:12],len(dat),len(d.unused_data))
            except zlib.error as e: dat=("raw",len(raw),hashlib.sha256(raw).hexdigest()[:12],str(e)[:40])
        out.append((m[1],head,dat))
    return out
sa,sb=streams(a),streams(b); print(len(sa),len(sb))
diff=0
for x,y in zip(sa,sb):
    hx=re.sub(rb"/Length \d+",b"/Length",x[1]); hy=re.sub(rb"/Length \d+",b"/Length",y[1])
    same=x[0]==y[0] and hx==hy and (x[2] is None and y[2] is None or x[2] and y[2] and x[2][1:3]==y[2][1:3])
    if not same or (x[2]!=y[2]): 
        print(x[0],"head same",hx==hy,"P",x[2],"X",y[2], "" if hx==hy else (x[1][:200],y[1][:200]))
# trailer
print(a[-300:]); print(b[-300:])
for n in ("доклад_папка_q3.pptx","доклад_папка_q3.deckcraft","доклад_папка_back.deckcraft"):
    p,q=[(B/k/n).read_bytes() for k in ("Р","обычная")]
    zp,zq=zipfile.ZipFile(io.BytesIO(p)),zipfile.ZipFile(io.BytesIO(q)); print(n,len(p),len(q),round((len(q)/len(p)-1)*100,2),"names same",zp.namelist()==zq.namelist(),"content same",all(zp.read(i)==zq.read(i) for i in zp.namelist()))

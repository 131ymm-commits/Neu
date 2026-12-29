from pathlib import Path
import subprocess,json
B=Path("/home/user/Neu/gha_out")
for c,n in (("photocraft","снимок_папка_drawing.pcraft"),("vectorcraft","рисунок_папка_in.ai")):
    f=[(B/f"onion10_again1_{c}/odd/{k}/{n}").read_bytes() for k in ("Р","обычная","О")]
    print(c,[len(x) for x in f],"О==Х",f[1]==f[2],f[0][:16],f[0].count(b"\x28\xb5\x2f\xfd"),f[1].count(b"\x28\xb5\x2f\xfd"))
    a,b=f[:2]; i=next(i for i,(x,y) in enumerate(zip(a,b)) if x!=y); print("first diff",i,a[i-8:i+24].hex(),b[i-8:i+24].hex())
    # walk zstd frames
    def frames(x):
        out=[];p=0
        while (p:=x.find(b"\x28\xb5\x2f\xfd",p))>=0: out.append(p); p+=4
        return out
    fa,fb=frames(a),frames(b); print(fa[:12],fb[:12])
    for name,x,fr in (("P",a,fa),("X",b,fb)):
        for p in fr:
            d=x[p:]; r=subprocess.run(["zstd","-dc"],input=d,capture_output=True); fhd=d[4]; print(name,p,"FHD",bin(fhd),"checksum bit",(fhd>>2)&1,"out",len(r.stdout),__import__("hashlib").sha256(r.stdout).hexdigest()[:12],r.stderr.decode()[:80].strip())

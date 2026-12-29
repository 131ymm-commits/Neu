import json
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
c=R("chimera","measure")["карта"]; u={int(k):v for k,v in c["скольким нужен → [кусков, байт]"].items()}; U=c["объединение, байт"]; S=c["сумма по программам, байт"]; X=982763632
print({k:round(v[1]/1e6,2) for k,v in u.items()}); print("sum",sum(v[1] for v in u.values()),U); print("1:",u[1][1]/U,u[1][1]/X,"3-17",sum(u[i][1] for i in range(3,18))/1e6,"≥2",sum(u[i][1] for i in range(2,19))/1e6)
print("base saves",(S-U)/1e6, "S",S/1e6,"U",U/1e6)
o=c["то же в среднем по 30 порядкам"]; print("MC first/last",o[0]/1e6,o[-1]/1e6,"exact first",S/18/1e6,"exact last",u[1][1]/18/1e6); print([round(x/1e6,1) for x in o],sum(o)/1e6)
only=c["только у неё, байт"]; print(sum(only.values()))
# точная кривая: прибавка на j-м месте = sum_n bytes_n * P(кусок с n владельцами впервые на j-м месте) 
from math import comb
N=18; ex=[]
for j in range(1,N+1):
    t=0
    for n,(cnt,b) in u.items():
        # вероятность, что первый из n владельцев стоит на месте j: C(N-j,n-1)/C(N,n)
        t+=b*(comb(N-j,n-1)/comb(N,n) if N-j>=n-1 else 0)
    ex.append(t)
print("exact curve",[round(x/1e6,1) for x in ex],sum(ex)/1e6)
w=c["чей → [кусков, байт, повторов убрано байт]"]; print({k:[round(v[1]/1e6,1),round(v[2]/1e6,1)] for k,v in w.items()}); print("sum",sum(v[1] for v in w.values())/1e6,sum(v[2] for v in w.values())/1e6)
f=R("chimera","measure")["части файла"]["chimera"]; print(f); nl=X-c["куски химеры, байт"]; tb=sum(f[s] for s in (".eh_frame",".eh_frame_hdr",".gcc_except_table",".rela.dyn",".got")); print("nameless",nl/1e6,"tables",tb/1e6,"rest",(nl-tb)/1e6)
print("sections w/o bss",sum(v for k,v in f.items() if k!=".bss")/1e6)

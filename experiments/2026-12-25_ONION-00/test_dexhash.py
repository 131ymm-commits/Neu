#!/usr/bin/env python3
"""ONION-00: проверка отпечатков на испорченных копиях DEX. Вызов: test_dexhash.py <dexhash> <файл.dex> <выход.json>
Каждая порча имеет заранее известный ответ; хотя бы одно расхождение — код выхода 1.
 К1 точная копия: ни один отпечаток не меняется.
 К2 одна правка литерала в одном методе: меняются A и B ровно у этого метода.
 К3 переименован класс библиотеки (не платформы): B не меняется нигде, A меняется хотя бы у одного метода.
 К4 переименован метод платформы: B меняется у методов, которые его зовут, и только у них.
 К5 изменена строка-константа: B меняется ровно у методов, где есть эта строка.
 К6, К7 переименован метод (поле) библиотеки: B не меняется нигде, A меняется хотя бы у одного метода.
 К8 изменён номер регистра или малый литерал в первом слове инструкции const/4: меняются A и B ровно у этого метода.
 К9 переименован класс библиотеки, названный в методе только инструкцией с прямой ссылкой на тип: B не меняется, A у этого метода меняется.
 К10 отпечаток имени M: одинаков ровно у методов с одинаковым полным именем (имена собраны здесь, вторым кодом); правка литерала его не меняет.
 К11 переименован класс: M меняется ровно у методов, в полном имени которых есть этот класс.
"""
import json, os, struct, subprocess, sys, tempfile
from collections import Counter

DX, SRC, OUT = sys.argv[1:4]
D0 = open(SRC, 'rb').read()
u16 = lambda b, o: struct.unpack_from('<H', b, o)[0]
u32 = lambda b, o: struct.unpack_from('<I', b, o)[0]

def uleb(b, o):
    r = s = 0
    while True:
        x = b[o]; o += 1; r |= (x & 127) << s; s += 7
        if not x & 128: return r, o

def hashes(buf):
    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, 'x.dex'); open(p, 'wb').write(buf)
        subprocess.run([DX, os.path.join(t, 'o'), p], check=True, stdout=subprocess.DEVNULL)
        r = open(os.path.join(t, 'o.bin'), 'rb').read()
    return [struct.unpack_from('<IIQQQ', r, i) for i in range(0, len(r), 32)]

nstr, ostr, ntyp, otyp = u32(D0, 56), u32(D0, 60), u32(D0, 64), u32(D0, 68)
nmth, omth, ncls, ocls = u32(D0, 88), u32(D0, 92), u32(D0, 96), u32(D0, 100)
def s_at(i):
    o = u32(D0, ostr + 4 * i); _, p = uleb(D0, o); return p, D0[p:D0.index(0, p)]
S = [s_at(i) for i in range(nstr)]
T = [S[u32(D0, otyp + 4 * i)][1] for i in range(ntyp)]
def methods():
    """порядок — как у dexhash: по классам, прямые, затем виртуальные; отдаёт смещение кода"""
    for i in range(ncls):
        p = u32(D0, ocls + 32 * i + 24)
        if not p: continue
        a, p = uleb(D0, p); b, p = uleb(D0, p); c, p = uleb(D0, p); d, p = uleb(D0, p)
        for _ in range(a + b): _, p = uleb(D0, p); _, p = uleb(D0, p)
        for n in (c, d):
            for _ in range(n):
                _, p = uleb(D0, p); _, p = uleb(D0, p); co, p = uleb(D0, p)
                if co: yield co
CO = list(methods())
H0 = hashes(D0)
assert len(CO) == len(H0)
PLAT = (b'Landroid/', b'Ljava/', b'Ldalvik/', b'Lorg/json/')
res, ok = {}, True
def rec(k, good, **kw):
    global ok
    ok &= bool(good); res[k] = dict(верно=bool(good), **kw); print(k, 'верно' if good else 'НЕВЕРНО', kw)
def diff(buf):
    h = hashes(buf)
    return [i for i in range(len(H0)) if h[i][2] != H0[i][2]], [i for i in range(len(H0)) if h[i][3] != H0[i][3]]

a, b = diff(D0); rec('К1 точная копия', not a and not b, A=len(a), B=len(b))

# К2: любая инструкция const/16 (0x13), найденная обходом инструкций: меняем литерал
LNSRC = r'''
import json
L=[1]*256
def s(r,v):
    for i in r: L[i]=v
s([2,5,8,0x13,0x15,0x16,0x19,0x1a,0x1c,0x1f,0x20,0x22,0x23,0x29],2); s([3,6,9,0x14,0x17,0x1b,0x24,0x25,0x26,0x2a,0x2b,0x2c],3); L[0x18]=5
s(range(0x2d,0x3e),2); s(range(0x44,0x6e),2); s(range(0x6e,0x73),3); s(range(0x74,0x79),3); s(range(0x90,0xb0),2); s(range(0xd0,0xe3),2)
L[0xfa]=L[0xfb]=4; L[0xfc]=L[0xfd]=3; L[0xfe]=L[0xff]=2
print(json.dumps(L))'''
LN = json.loads(subprocess.run([sys.executable, '-c', LNSRC], capture_output=True, text=True, check=True).stdout)
def walk(co):
    """смещения (в единицах) и опкоды инструкций метода; таблицы переключателей и массивов пропускаются"""
    n = u32(D0, co + 12); p = 0
    while p < n:
        w = u16(D0, co + 16 + 2 * p); op = w & 255; hi = w >> 8
        if op == 0 and hi in (1, 2, 3):
            z = u16(D0, co + 18 + 2 * p); p += z * 2 + 4 if hi == 1 else z * 4 + 2 if hi == 2 else (z * u32(D0, co + 20 + 2 * p) + 1) // 2 + 4; continue
        yield p, op; p += LN[op]
def find_k2():
    for i, co in enumerate(CO):
        for p, op in walk(co):
            if op == 0x13: return i, co + 18 + 2 * p
k2 = find_k2()
if k2: x = bytearray(D0); x[k2[1]] ^= 1; a, b = diff(bytes(x)); rec('К2 правка литерала', a == [k2[0]] and b == [k2[0]], метод=k2[0], A=len(a), B=len(b))
else: rec('К2 правка литерала', False, причина='нет подходящего метода')

def patch(si, pos):
    o, s = S[si]; x = bytearray(D0); c = x[o + pos]; x[o + pos] = ord('q') if c != ord('q') else ord('z'); return bytes(x)

# К3: имя класса, на который ссылаются из кода и который не принадлежит платформе
best = None
for t in range(ntyp):
    d = T[t]
    if d.startswith(b'L') and not d.startswith(PLAT) and not d.startswith((b'Ljavax/', b'Lorg/')) and d.count(b'/') >= 2 and len(d) > 12:
        si = u32(D0, otyp + 4 * t); a, b = diff(patch(si, len(d) - 3))
        if a: best = (d, a, b); break
rec('К3 переименован класс библиотеки', best and len(best[1]) >= 1 and not best[2], класс=best and best[0].decode('utf8', 'replace'), A=best and len(best[1]), B=best and len(best[2]))

# К4: имя метода, который есть только у платформы
users = Counter(); plat_only = {}
for m in range(nmth):
    o = omth + 8 * m; c = T[u16(D0, o)]; n = u32(D0, o + 4); plat_only[n] = plat_only.get(n, True) and c.startswith(PLAT)
fname = set(); nf, of = u32(D0, 80), u32(D0, 84)
for f in range(nf): fname.add(u32(D0, of + 8 * f + 4))
tstr = {u32(D0, otyp + 4 * t) for t in range(ntyp)}
got = None
for n, only in plat_only.items():
    if only and n not in fname and n not in tstr and len(S[n][1]) >= 6 and not S[n][1].startswith(b'<'):
        a, b = diff(patch(n, 2))
        if 1 <= len(b) <= 50: got = (S[n][1], a, b); break
# независимая сверка: какие методы зовут это имя — по инструкциям вызова, найденным прямым поиском номеров методов
def callers(name):
    ids = {m for m in range(nmth) if S[u32(D0, omth + 8 * m + 4)][1] == name}
    return [i for i, co in enumerate(CO) if any((0x6e <= op <= 0x72 or 0x74 <= op <= 0x78) and u16(D0, co + 18 + 2 * p) in ids for p, op in walk(co))]
if got: cl = callers(got[0]); rec('К4 переименован метод платформы', got[2] == cl and got[1] == cl, метод=got[0].decode('utf8', 'replace'), B=len(got[2]), зовут=len(cl))
else: rec('К4 переименован метод платформы', False, причина='не нашлось')

# К5: строка, на которую есть const-string и которая больше нигде не служит именем
names = {u32(D0, omth + 8 * m + 4) for m in range(nmth)} | fname | tstr
cnt = {}
for i, co in enumerate(CO):
    n = u32(D0, co + 12)
    if n >= 2 and D0[co + 16] == 0x1a: cnt.setdefault(u16(D0, co + 18), set()).add(i)
got = None
for si in cnt:
    if si not in names and len(S[si][1]) >= 4:
        a, b = diff(patch(si, 1)); got = (S[si][1], a, b, cnt[si]); break
rec('К5 изменена строка', got and set(got[3]) <= set(got[2]) and got[1] == got[2] and 1 <= len(got[2]) <= 50, B=got and len(got[2]), строка=got and got[0][:40].decode('utf8', 'replace'))
# К6, К7: имя метода и имя поля, которые есть только у классов не из платформы и не служат строкой или типом
const = {u32(D0, co + 18 + 2 * p) if op == 0x1b else u16(D0, co + 18 + 2 * p) for co in CO for p, op in walk(co) if op in (0x1a, 0x1b)}
mlib, flib = {}, {}
for m in range(nmth): o = omth + 8 * m; n = u32(D0, o + 4); mlib[n] = mlib.get(n, True) and not T[u16(D0, o)].startswith(PLAT + (b'Ljavax/', b'Lorg/', b'['))
for f in range(nf): o = of + 8 * f; n = u32(D0, o + 4); flib[n] = flib.get(n, True) and not T[u16(D0, o)].startswith(PLAT + (b'Ljavax/', b'Lorg/', b'['))
for key, own, other in (('К6 переименован метод библиотеки', mlib, set(flib)), ('К7 переименовано поле библиотеки', flib, set(mlib))):
    got = None
    for n, only in own.items():
        if only and n not in other and n not in const and n not in tstr and len(S[n][1]) >= 4 and not S[n][1].startswith(b'<'):
            a, b = diff(patch(n, 1))
            if a: got = (S[n][1], a, b); break
    rec(key, got and not got[2], имя=got and got[0].decode('utf8', 'replace'), A=got and len(got[1]), B=got and len(got[2]))
# К8: старший байт первого слова const/4 (0x12): регистр и литерал
k8 = next(((i, co + 17 + 2 * p) for i, co in enumerate(CO) for p, op in walk(co) if op == 0x12), None)
if k8: x = bytearray(D0); x[k8[1]] ^= 1; a, b = diff(bytes(x)); rec('К8 изменён регистр', a == [k8[0]] and b == [k8[0]], метод=k8[0], A=len(a), B=len(b))
else: rec('К8 изменён регистр', False, причина='нет подходящего метода')
# К9: класс назван только в инструкции с прямой ссылкой на тип (в этом методе нет его методов, полей и прототипов с ним)
def proto_types(pi):
    o = u32(D0, 76) + 12 * pi; r = {u32(D0, o + 4)}; po = u32(D0, o + 8)
    if po: r |= {u16(D0, po + 4 + 2 * k) for k in range(u32(D0, po))}
    return r
got = None
for i, co in enumerate(CO):
    direct, via = set(), set()
    for p, op in walk(co):
        x = u16(D0, co + 18 + 2 * p) if LN[op] > 1 else 0
        if op in (0x1c, 0x1f, 0x20, 0x22, 0x23): direct.add(x)
        elif 0x52 <= op <= 0x6d: via |= {u16(D0, of + 8 * x), u16(D0, of + 8 * x + 2)}
        elif 0x6e <= op <= 0x72 or 0x74 <= op <= 0x78: via |= {u16(D0, omth + 8 * x)} | proto_types(u16(D0, omth + 8 * x + 2))
    for t in sorted(direct - via):
        d = T[t]
        if d.startswith(b'L') and not d.startswith(PLAT + (b'Ljavax/', b'Lorg/')) and len(d) > 8:
            a, b = diff(patch(u32(D0, otyp + 4 * t), len(d) - 3)); got = (d, i in a, len(a), b); break
    if got: break
rec('К9 класс библиотеки в инструкции', got and got[1] and not got[3], класс=got and got[0].decode('utf8', 'replace'), A=got and got[2], B=got and len(got[3]))
# К10, К11: полное имя собирается вторым кодом
def names():
    for i in range(ncls):
        p = u32(D0, ocls + 32 * i + 24)
        if not p: continue
        a, p = uleb(D0, p); b, p = uleb(D0, p); c, p = uleb(D0, p); d, p = uleb(D0, p)
        for _ in range(a + b): _, p = uleb(D0, p); _, p = uleb(D0, p)
        for n in (c, d):
            m = 0
            for _ in range(n):
                x, p = uleb(D0, p); m += x; _, p = uleb(D0, p); co, p = uleb(D0, p)
                if co:
                    o = omth + 8 * m; q = u32(D0, 76) + 12 * u16(D0, o + 2); po = u32(D0, q + 8)
                    yield (u16(D0, o), S[u32(D0, o + 4)][1], u32(D0, q + 4)) + tuple(u16(D0, po + 4 + 2 * k) for k in range(u32(D0, po) if po else 0))
NM = list(names()); m0 = [h[4] for h in H0]; one = len(set(NM)) == len(set(m0)) == len(set(zip(NM, m0)))
k2 = next(((i, co + 16 + 2 * (p + 1)) for i, co in enumerate(CO) for p, op in walk(co) if op == 0x13), None)
if k2: x = bytearray(D0); x[k2[1]] ^= 1; same = [h[4] for h in hashes(bytes(x))] == m0
rec('К10 имя метода', one and len(NM) == len(m0) and k2 and same, имён=len(set(NM)))
cnt = Counter(t for nm in NM for t in {nm[0], *nm[2:]}); arr = {x.lstrip(b'[') for x in T if x.startswith(b'[')}
got = None
for t, k in cnt.items():
    d = T[t]
    if d.startswith(b'L') and not d.startswith(PLAT) and len(d) > 8 and 1 < k < len(NM) and d not in arr:
        h = hashes(patch(u32(D0, otyp + 4 * t), len(d) - 3)); want = [i for i, nm in enumerate(NM) if t in (nm[0], *nm[2:])]; got = (d, [i for i in range(len(H0)) if h[i][4] != m0[i]] == want, len(want)); break
rec('К11 класс в имени', got and got[1], класс=got and got[0].decode('utf8', 'replace'), методов=got and got[2])
json.dump(dict(файл=os.path.basename(SRC), методов=len(H0), проверки=res, все_верны=ok), open(OUT, 'w'), ensure_ascii=False, indent=1)
sys.exit(0 if ok else 1)

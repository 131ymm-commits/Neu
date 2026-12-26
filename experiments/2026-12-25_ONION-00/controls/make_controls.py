#!/usr/bin/env python3
"""ONION-00: положительные и отрицательные контроли на настоящем компиляторе. Вызов: make_controls.py <d8> <dexhash> <рабочая папка> <выход.json>
Один и тот же метод Java собирается javac + d8 в разных условиях; ожидаемый ответ отпечатков известен заранее. Код выхода 1 при расхождении."""
import json, os, struct, subprocess, sys
D8, DX, W, OUT = sys.argv[1:5]
SRC = '''package {pkg};
public class {cls} {{
  int {fld} = 3;
  public int {m1}(int[] x, int k) {{
    int s = {c0};
    for (int i = 0; i < x.length; i++) {{ s = s * 31 {op} Math.{fn}(x[i], k) + {fld}; if (s > {c1}) s -= {c1}; }}
    return s;
  }}
  public String {m2}(String[] p, String sep) {{
    StringBuilder b = new StringBuilder("{st}");
    for (String t : p) {{ if (b.length() > 7) b.append(sep); b.append(t.trim()); }}
    return b.toString();
  }}
  public {cls} {m3}({cls} o, int n) {{ if (o == null || n > 40) return new {cls}(); o.{fld} += {m1}(new int[] {{n, n + 1, n + 2}}, 5); return o; }}
}}
'''
BASE = dict(pkg='lib.shared', cls='Shared', fld='bias', m1='mixSum', m2='joinAll', m3='step', c0=17, c1=100000, op='+', fn='max', st='<list>')
V = {'та же библиотека в другой программе': ({}, 'ABM', 'ABM', 'ABM'), 'переименованы пакет, класс, методы и поле': (dict(pkg='q.z', cls='A', fld='a', m1='a', m2='b', m3='c'), 'B', 'AB', 'B'),
     'другая константа': (dict(c0=18), 'M', 'ABM', 'ABM'), 'другая функция платформы': (dict(fn='min'), 'M', 'ABM', 'ABM'), 'другой знак действия': (dict(op='-'), 'M', 'ABM', 'ABM'), 'другая строка': (dict(st='<list]'), 'ABM', 'M', 'ABM')}
def build(name, kw, extra):
    d = os.path.join(W, name); src = os.path.join(d, 'src'); out = os.path.join(d, 'cls'); os.makedirs(src, exist_ok=True); os.makedirs(out, exist_ok=True); p = {**BASE, **kw}
    open(os.path.join(src, p['cls'] + '.java'), 'w').write(SRC.format(**p))
    open(os.path.join(src, 'Own.java'), 'w').write('package own.%s; public class Own { %s }' % (name, extra))
    subprocess.run(['javac', '--release', '8', '-nowarn', '-d', out] + [os.path.join(src, f) for f in os.listdir(src)], check=True, stderr=subprocess.DEVNULL)
    cl = [os.path.join(r, f) for r, _, fs in os.walk(out) for f in fs]; subprocess.run([D8, '--release', '--min-api', '24', '--output', d] + cl, check=True, stderr=subprocess.DEVNULL)
    pre = os.path.join(d, 'h'); dex = os.path.join(d, 'classes.dex'); subprocess.run([DX, pre, dex], check=True, stdout=subprocess.DEVNULL)
    raw = open(pre + '.bin', 'rb').read(); allb = {f'{struct.unpack_from("<IIQQQ", raw, i)[3]:016x}': struct.unpack_from('<IIQQQ', raw, i) for i in range(0, len(raw), 32)}
    open(os.path.join(d, 'want'), 'w').write('\n'.join(allb)); r = subprocess.run([DX, '--find', os.path.join(d, 'want'), dex], check=True, capture_output=True, text=True).stdout
    return {l.split('\t')[1].split('->')[1]: allb[l.split('\t')[0]] for l in r.splitlines() if '/' + p['cls'] + ';' in l}, p
extra0 = 'public static int f(int a) { return a * 3 + 1; }'
extra1 = ' '.join('public static String g%d(java.util.List<String> x) { return x.get(%d) + "s%d" + x.size(); }' % (i, i, i) for i in range(60))
b, p0 = build('v0', {}, extra0); rows, ok = [], True
for i, (nm, (kw, *want)) in enumerate(V.items(), 1):
    h, p = build(f'v{i}', kw, extra1)
    for key, w in zip(('m1', 'm2', 'm3'), want):
        x, y = b[p0[key]], h[p[key]]; got = ('A' if x[2] == y[2] else '') + ('B' if x[3] == y[3] else '') + ('M' if x[4] == y[4] else ''); good = got == w; ok &= good
        rows.append(dict(случай=nm, метод=BASE[key], единиц=x[1], совпали=got, ожидали=w, верно=good)); print(('верно   ' if good else 'НЕВЕРНО '), nm, BASE[key], 'совпали', got or 'никакие', 'ожидали', w or 'никакие')
json.dump(dict(строки=rows, все_верны=ok), open(OUT, 'w'), ensure_ascii=False, indent=1); sys.exit(0 if ok else 1)

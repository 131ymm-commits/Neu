"""ONION-01B: ловят ли проверки ошибки счёта. Каждая строка - одна правка программы; проверка test_count.py обязана на ней упасть. Запуск: python3 mutants_count.py"""
import os, sys, types

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_count as X                                         # noqa: E402

M = {'count': [
    ("if len(p) >= 2}", "if len(p) >= 1}"), ("defs if s[0] <= i <= s[1]]\n", "defs if s[0] < i <= s[1]]\n"), ("rows[at[-1][:1]]", "rows[at[0][:1]]"), ("next(d[0] for d in defs", "next(d[0] for d in defs[::-1]"), ("size(mine) - max(", "size(mine) - min("), ("- max(each.values(), default=0)", "- sum(each.values())"),
    ("(po - pe) / (1 - pe)", "(po - pe) / (1 + pe)"), ("a[j] * b[j] for j in a) / n ** 2", "a[j] * a[j] for j in a) / n ** 2"), ("if t == g) / sum(", "if t != g) / sum("), ("for s in seen.values()) >= 2}", "for s in seen.values()) >= 1}"), ("not f.endswith('/runpy.py')", "f"), ("if len(who[x]) >= 2)", "if len(who[x]) >= 1)"), ("if x['разбор'] or k[0] in keys", "if x['разбор']"), (" or f'{k[0]}:{x[\"имя\"]}' in keys}", "}"),
    ("not in parse]", "]"), ("if len(goes[x['файл'], x['строка']]) >= 2])", "if len(goes[x['файл'], x['строка']]) >= 1])"), ("d[x['файл'], x['внешняя']]\n        q = r['читатели'][who] = {'дела': dict(", "d.get((x['файл'], x['строка']), 'other')\n        q = r['читатели'][who] = {'дела': dict("), ("low = min(mean(", "low = max(mean("), (">= NEED}", "> 0}"), ("startswith('haiku-yaml')", "endswith('r1')"), ("lambda x: [T.owner(x['файл'])]", "lambda x: ['x']"), ("(x['файл'], x['строка']) not in parse", "x['файл'] not in parse")],
 'needs': [("float(x['share']) / sum(float(y['share']) for y in v)\n    return by", "1\n    return by"), ("part(CARE) / total", "part(CARE) / src"), ("n - size.get('args', 0)) / total", "n) / total"), ("max(v, key", "min(v, key"), ("if x['code'] not in CARE]", "]"), ("for x in real}) >= 2: took", "for x in real}) >= 1: took"), ("startswith(('пересказ', 'чужая'))]", "startswith('пересказ')]"), ("bool(where[t] & where[t.split(' ')[1]])", "bool(where[t])"), ("n += index[i][4] * float(v[int(k) - 1]['share']) / sum(float(y['share']) for y in v)", "n += index[i][4]"), ("index[i][0] == group and index[i][4]])", "index[i][4]])"), ("said[q]['holds'] + said[q]['unsure']", "said[q]['holds']"), ("if v[0] == 'группа'}", "}"), ("sum(two(said[q]['holds']) for q in dec)", "len(dec)"), ("for n in m}) >= 2; prop", "for n in m}) >= 1; prop")],
 'history': [("and (path in extra or H.kind(path) == 'own')", "and H.kind(path) == 'own'"), ("if re.match(rb'#!.*python'", "if not re.match(rb'#!.*python'")]}


def main():
    alive, n = [], 0
    for mod, pairs in M.items():
        path = f'{HERE}/{mod}.py'; src = open(path, encoding='utf-8').read()
        for old, new in pairs:
            if src.count(old) != 1: raise SystemExit(f'правка {mod}: строк «{old}» не одна, а {src.count(old)}')
            m = types.ModuleType(mod); m.__file__ = path; m.__name__ = mod; exec(compile(src.replace(old, new), path, 'exec'), m.__dict__); sys.modules[mod] = m; keep = X.Hs; X.Hs = m if mod == 'history' else keep; n += 1
            try:
                if mod == 'count': X.labels()
                elif mod == 'needs': X.needs()
                else: X.history(); X.script()
                alive.append((mod, old, new))
            except (SystemExit, Exception): pass
            finally: X.Hs = keep; sys.modules.pop(mod, None)
    print(f'правок {n}, поймано {n - len(alive)}'); [print('ЖИВА', x) for x in alive]; sys.exit(bool(alive))


if __name__ == '__main__': main()

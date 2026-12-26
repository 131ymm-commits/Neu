"""ONION-01B: чем ответы эталона второй ветви отличаются от исходных. Читает one.json.xz с раннера, чужой код не исполняет.
Каждый изменившийся ответ: отказ стал ответом, ответ стал отказом, изменился смысл или изменился вид (прочитанные обратно данные те же).
Запуск: python3 one_read.py one.json.xz [показать ПРОГРАММА ПРАВИЛО СКОЛЬКО]"""
import base64, collections, json, lzma, os, re, sys

import yaml


class Any(yaml.SafeLoader):
    """Читает любые метки, повтор ключа не прячет: словарь - список пар."""
def _any(l, node):
    v = l.construct_scalar(node) if isinstance(node, yaml.ScalarNode) else [l.construct_object(x, deep=True) for x in node.value] if isinstance(node, yaml.SequenceNode) else [(l.construct_object(k, deep=True), l.construct_object(x, deep=True)) for k, x in node.value]
    return (str(node.tag), v)
Any.add_constructor(None, _any); Any.add_constructor('tag:yaml.org,2002:map', _any)
class New(Any):
    """То же по YAML 1.2, как читает remarshal: yes - слово, 010 - десять, 0o10 - восемь, 1e3 - число."""
New.yaml_implicit_resolvers = {}
for tag, rx, first in (('bool', r'^(?:true|True|TRUE|false|False|FALSE)$', 'tTfF'), ('float', r'^(?:[-+]?(?:[0-9][0-9_]*)\.[0-9_]*(?:[eE][-+]?[0-9]+)?|[-+]?(?:[0-9][0-9_]*)(?:[eE][-+]?[0-9]+)|\.[0-9_]+(?:[eE][-+][0-9]+)?|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN))$', '-+0123456789.'),
                       ('int', r'^(?:[-+]?0b[0-1_]+|[-+]?0o?[0-7_]+|[-+]?[0-9_]+|[-+]?0x[0-9a-fA-F_]+)$', '-+0123456789'), ('null', r'^(?:~|null|Null|NULL|)$', ['~', 'n', 'N', '']), ('merge', r'^(?:<<)$', '<')): New.add_implicit_resolver('tag:yaml.org,2002:' + tag, re.compile(rx), list(first))
for ch, rows in yaml.SafeLoader.yaml_implicit_resolvers.items():
    for tag, rx in rows:
        if tag.endswith('timestamp'): New.yaml_implicit_resolvers.setdefault(ch, []).append((tag, rx))
New.add_constructor('tag:yaml.org,2002:int', lambda l, n: (lambda s: int(s, 8) if s.lstrip('+-').startswith('0o') else int(s, 16) if 'x' in s else int(s, 2) if 'b' in s else int(s))(l.construct_scalar(n).replace('_', '')))
New.add_constructor('tag:yaml.org,2002:float', lambda l, n: (lambda s: float(s.replace('.inf', 'inf').replace('.nan', 'nan')))(l.construct_scalar(n).replace('_', '').lower()))


def mean(text, loader):
    """Данные ответа словами или None, если это не YAML и не JSON."""
    try: return repr([d for d in yaml.load_all(text, Loader=loader)])
    except Exception: return None


def kind(p, x):
    a, b = (base64.b64decode(x[k]).decode('utf-8', 'replace') for k in ('было', 'стало'))
    if x['код был'] != x['код стал']: return 'отказ стал ответом' if x['код был'] else 'ответ стал отказом'
    if p == 'yamale' or x['код стал']: return 'другие слова'
    old = New if p == 'remarshal' and '%YAML 1.1' not in a else Any; m, n = mean(a, old), mean(b, Any)
    return 'вид' if m is not None and m == n else 'смысл' if m is not None and n is not None else 'не разобрано'


def show(p, x):
    text = lambda b: base64.b64decode(b or '').decode('utf-8', 'backslashreplace'); print(f'--- {p} {x["id"]} {x["часть"]} {x["args"]} правила {x["правила"]} | {kind(p, x)} | код {x["код был"]} -> {x["код стал"]}')
    src = text(x['stdin']) if x['stdin'] else ' | '.join(f'{f}: {text(v)}' for f, v in x['files'].items()); print('  вход :', repr(src[:260])); a, b = text(x['было']).split('\n'), text(x['стало']).split('\n')
    import difflib; print('\n'.join('  ' + l[:150] for l in list(difflib.unified_diff(a, b, lineterm='', n=0))[2:16]))


def main(path, *rest):
    d = json.loads(lzma.open(path).read())
    if rest:
        rows = [x for x in d[rest[1]]['ответы'] if rest[2] in ' '.join(x['правила']) + ' ' + kind(rest[1], x)]; [show(rest[1], x) for x in rows[:int(rest[3])]]; print('всего таких', len(rows)); return
    out = {}
    for p, v in d.items():
        main_rows = [x for x in v['ответы'] if x['часть'] != 'запас']; out[p] = {'случаев': v['счёт']['случаев'], 'изменилось': len(main_rows), 'как': dict(collections.Counter(kind(p, x) for x in main_rows)), 'по правилам': {k: n[0] for k, n in v['счёт']['изменилось'].items()}, 'правило и как': {f'{r} / {k}': n for (r, k), n in sorted(collections.Counter((r, kind(p, x)) for x in main_rows for r in x['правила']).items())}}
        print(p, json.dumps(out[p], ensure_ascii=False))
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'labels', f'read-{os.path.basename(path)[:-8]}.json'), 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__': main(*sys.argv[1:])

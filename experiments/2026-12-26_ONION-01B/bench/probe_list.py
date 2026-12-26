"""ONION-01B, шаг 2: примеры и оговорки списка отличий - из настоящих запусков, а не из головы. Один и тот же вход получают исходная программа (образ orig) и она же с едиными правилами YAML (образ one).
Запуск на раннере: python3 probe_list.py ВЫХОД.json. Что из этого стоит в плане, проверяет make_plan.py."""
import base64, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '../../2026-12-25_ONION-01/bench')]

# имя: (программа, ключи, вход, файлы)
PROBE = {
 'буквы': ('shyaml', ['-y', 'get-value'], 'a: да\n'),
 'переносы': ('shyaml', ['-y', 'get-value'], '{"a": "one\\ntwo\\n"}'),
 'переносы, без ключа -y': ('shyaml', ['get-value'], '{"a": "one\\ntwo\\n"}'),
 'одно значение': ('shyaml', ['-y', 'get-value', 'a'], 'a: x\n'),
 'одно значение, без ключа -y': ('shyaml', ['get-value', 'a'], 'a: x\n'),
 'ключи': ('shyaml', ['-y', 'keys'], 'a: 1\nb: 2\n'),
 'ключи, без ключа -y': ('shyaml', ['keys'], 'a: 1\nb: 2\n'),
 'значения': ('shyaml', ['-y', 'get-values'], '- 1\n- x\n'),
 'слово под меткой': ('shyaml', ['-y', 'get-value'], 'a: !secret pw\n'),
 'список': ('cfn-flip', ['-y'], '{"b": [1, 2]}'),
 'общий блок': ('cfn-flip', [], 'a: &x {k: 1}\nb:\n  <<: *x\n'),
 'слова': ('remarshal', ['-f', 'json', '-t', 'yaml'], '["yes", "on", "010", "1:30", "no way"]'),
 'число под меткой': ('remarshal', ['-f', 'yaml', '-t', 'yaml'], 'a: !x 5\n'),
 'отступ': ('remarshal', ['-f', 'json', '-t', 'yaml', '--indent', '4'], '{"a": [1, {"b": 2, "c": 3}]}'),
 'длинный текст': ('remarshal', ['-f', 'json', '-t', 'yaml'], json.dumps({'a': 'word ' * 20 + 'end'})),
 'одно слово': ('remarshal', ['-f', 'json', '-t', 'yaml'], '"x"'),
 'да, числа, время': ('remarshal', ['-f', 'yaml', '-t', 'json'], 'a: on\nb: 010\nc: 1:30\nd: 1e3\ne: 0o17\nf: 0888\n'),
 'пометка 1.2 в самом файле': ('remarshal', ['-f', 'yaml', '-t', 'json'], '%YAML 1.2\n---\na: yes\n'),
 'ключи yes и true': ('remarshal', ['-f', 'yaml', '-t', 'yaml'], 'yes: 1\ntrue: 2\n'),
 'ключ on': ('remarshal', ['-f', 'yaml', '-t', 'json'], 'on: push\n'),
 'повтор ключа': ('remarshal', ['-f', 'yaml', '-t', 'json'], 'a: 1\na: 2\n'),
 'читает yaml-1.2': ('remarshal', ['-f', 'yaml-1.2', '-t', 'json'], 'a: yes\nb: 010\n'),
 'повтор ключа, yaml-1.2': ('remarshal', ['-f', 'yaml-1.2', '-t', 'json'], 'a: 1\na: 2\n'),
 'пишет yaml-1.2': ('remarshal', ['-f', 'json', '-t', 'yaml-1.2'], '["yes"]'),
 'метка': ('yamale', ['data.yaml'], None, {'data.yaml': 'a: !secret pw\n', 'schema.yaml': 'a: str()\n'}),
 'метка у числа': ('yamale', ['data.yaml'], None, {'data.yaml': 'a: !x 5\n', 'schema.yaml': 'a: int()\n'}),
 'метка, -p ruamel': ('yamale', ['-p', 'ruamel', 'data.yaml'], None, {'data.yaml': 'a: !secret pw\n', 'schema.yaml': 'a: str()\n'}),
}
enc = lambda x: None if x is None else base64.b64encode(x.encode()).decode()


def main(out, box=None):
    import box as B
    box = box or B.Docker(); res = {k: {'программа': v[0], 'ключи': v[1], 'вход': v[2], 'файлы': v[3] if len(v) > 3 else {}} for k, v in PROBE.items()}
    for word, image in (('было', 'orig'), ('стало', 'one')):
        for p in dict.fromkeys(v[0] for v in PROBE.values()):
            names = [k for k, v in PROBE.items() if v[0] == p]
            for r in box.cases(image, None, {'cmd': [p], 'env': {'PYTHONHASHSEED': '0'}, 'procs': 4, 'timeout': 20, 'cases': [{'id': str(i), 'args': res[k]['ключи'], 'stdin': enc(res[k]['вход']), 'files': {f: enc(t) for f, t in res[k]['файлы'].items()}} for i, k in enumerate(names)]}):
                res[names[int(r['id'])]][word] = {'вывод': base64.b64decode(r['out']).decode('utf-8', 'backslashreplace'), 'код': r['code'], 'ошибка': ' '.join(r['err'].split())[-200:]}
    json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)
    for k, x in res.items(): print(k, '|', x['программа'], x['ключи'], '|', repr(x['было']['вывод'][:120]), x['было']['код'], '->', repr(x['стало']['вывод'][:120]), x['стало']['код'], '' if x['было'] != x['стало'] else '(то же)')


if __name__ == '__main__': main(sys.argv[1])
